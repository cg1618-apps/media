"""Deleting a media entry deletes its cast rows; dangling attachments go;
Data History keeps only the kinds it records

  character_casting
          new foreign key fk_casting_media: (entry_id, media_type) onto
          media(system_id, media_type), ON DELETE CASCADE - the shape
          fk_media_relation_from and fk_plan_next_media_type already have.
          Every media entry's AFTER DELETE trigger removes its `media` row, so
          whichever path deletes a media entry now takes its cast rows, and
          their voices go with them by fk_casting_voice_casting.

A key cannot be added over rows that violate it, so the cast rows that
already name a missing media entry - or an id filed under a type that is not
its own - are deleted first, voices included. Each is a cast row of a media
entry that no longer exists.

Image attachments name their owner without a foreign key (any of ten kinds
of owner), so no key can follow them; the delete code releases them. The
ones a media entry or a book unit already left behind are deleted here, and
a downloaded image that only they held goes too - unless any record's image
column or a cast photo still names its file. An uploaded image they held
stays in the library, listed as unused, where it can be deleted with its
file. No file is touched: the cover tree is a volume this revision does not
own, and the entry's delete already removed its downloaded cover.

  deleted_record
          Data History records groups, media entries and entities only. The
          rows of every other kind it ever recorded - order (and its older
          name, watch order), note, meme, quote, plan next, system option,
          resource, media relation (a canvas Reset included), game choice
          block and link - are deleted.

Reversible: the downgrade drops the key, which is the schema the earlier
code ran on. **The downgrade does not bring any deleted row back** - not the
cast rows, attachments and images, each of which named a media entry that is
gone, and not the Data History rows of the dropped kinds. The earlier code
reads the cleaned tables as it read the old ones, so the revision is not
marked irreversible.

Revision ID: c1a2stcascade3
Revises: f1m2fieldmark3
Create Date: 2026-12-02 00:00:00.000000

"""

import logging
from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "c1a2stcascade3"
down_revision: Union[str, Sequence[str], None] = "f1m2fieldmark3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

logger = logging.getLogger(f"alembic.runtime.migration.{revision}")

# A cast row whose (entry_id, media_type) names no media row. Its voices go by
# fk_casting_voice_casting's ON DELETE CASCADE.
_DELETE_DANGLING_CASTS = sa.text(
    """
    DELETE FROM character_casting c
    WHERE NOT EXISTS (
        SELECT 1 FROM media m
        WHERE m.system_id = c.entry_id AND m.media_type = c.media_type
    )
    """
)

# An attachment owned by a media entry (its owner_type is a media type, i.e.
# some media row's media_type) or a book unit that no longer exists.
# Returns the images they pointed at.
_DELETE_DANGLING_ATTACHMENTS = sa.text(
    """
    DELETE FROM image_attachment a
    WHERE (
        a.owner_type IN (SELECT DISTINCT media_type FROM media)
        AND NOT EXISTS (
            SELECT 1 FROM media m
            WHERE m.system_id = a.owner_id AND m.media_type = a.owner_type
        )
    ) OR (
        a.owner_type = 'book-unit'
        AND NOT EXISTS (SELECT 1 FROM book_unit u WHERE u.system_id = a.owner_id)
    )
    RETURNING a.image_id
    """
)

# A downloaded image, out of `ids`, that nothing uses any more: no attachment,
# no cast photo, no image column naming its file in either spelling.
_DELETE_RELEASED_DOWNLOADS = sa.text(
    """
    DELETE FROM image i
    WHERE i.system_id = ANY(:ids)
      AND i.uploaded_by IS NULL
      AND NOT EXISTS (SELECT 1 FROM image_attachment a WHERE a.image_id = i.system_id)
      AND NOT EXISTS (
          SELECT 1 FROM (
              SELECT cover_image_file AS k FROM media
              UNION ALL SELECT photo_file FROM person
              UNION ALL SELECT photo_file FROM "character"
              UNION ALL SELECT photo_file FROM character_identity
              UNION ALL SELECT logo_file FROM studio
              UNION ALL SELECT logo_file FROM publisher
              UNION ALL SELECT cover_image_file FROM book_unit
              UNION ALL SELECT image_file FROM quote
              UNION ALL SELECT image_file FROM meme
              UNION ALL SELECT photo_file FROM character_casting
          ) named
          WHERE named.k IN (i.storage_key, regexp_replace(i.storage_key, '^covers/', ''))
      )
    """
)


def delete_dangling_rows(bind) -> dict[str, int]:
    """
    The data half of the migration, against any bind; returns how many cast
    rows, attachments and images went.

    Split out so tests can run the SHIPPED statements against the test
    session - the suite has no Alembic harness for data.
    """
    casts = bind.execute(_DELETE_DANGLING_CASTS).rowcount
    released = [row[0] for row in bind.execute(_DELETE_DANGLING_ATTACHMENTS)]
    image_ids = list(set(released))
    images = (
        bind.execute(_DELETE_RELEASED_DOWNLOADS, {"ids": image_ids}).rowcount
        if image_ids
        else 0
    )
    counts = {"cast_rows": casts, "attachments": len(released), "images": images}
    logger.info(
        "deleted %(cast_rows)d cast row(s) naming a missing media entry, "
        "%(attachments)d attachment(s) of a missing owner, and %(images)d "
        "downloaded image(s) nothing else uses",
        counts,
    )
    return counts


# Every type label log_deleted_record has written for a kind Data History no
# longer records.
UNRECORDED_KINDS = (
    "Order",
    "Watch Order",
    "Note",
    "Meme",
    "Quote",
    "Plan Next",
    "System Options",
    "Resource",
    "Media Relation",
    "Game Choice Node",
    "Game Choice Edge",
)

_DELETE_UNRECORDED_HISTORY = sa.text(
    "DELETE FROM deleted_record WHERE type IN :kinds"
).bindparams(sa.bindparam("kinds", expanding=True))


def delete_unrecorded_history(bind) -> int:
    """
    Delete the Data History rows of kinds no longer recorded; returns how
    many went. Split out, like delete_dangling_rows, for its test.
    """
    removed = bind.execute(
        _DELETE_UNRECORDED_HISTORY, {"kinds": list(UNRECORDED_KINDS)}
    ).rowcount
    logger.info("deleted %d Data History row(s) of kinds no longer recorded", removed)
    return removed


def upgrade() -> None:
    delete_dangling_rows(op.get_bind())
    delete_unrecorded_history(op.get_bind())
    op.create_foreign_key(
        "fk_casting_media",
        "character_casting",
        "media",
        ["entry_id", "media_type"],
        ["system_id", "media_type"],
        ondelete="CASCADE",
    )


def downgrade() -> None:
    op.drop_constraint("fk_casting_media", "character_casting", type_="foreignkey")
