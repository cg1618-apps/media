"""H-Comic highlight Label: free text in `kind` becomes tags of a category

An `h_comic_highlights` row's Label was free text in `note.kind`. It is now a
list of tags under `note.fields["label"]`, each a value of the new
`H-Comic Highlight Label` system_option category. Every distinct label a row
holds becomes a value of the category - spellings that differ only in width,
case or interior whitespace fold to one, spelled as most rows spell it - and
each row's text moves to `fields["label"]` as its one tag, as the category
spells it, with `kind` cleared. A blank `kind` is cleared and gives no tag. `h_game_highlights`
keeps its free-text Label and is not touched.

The downgrade puts each row's labels back in `kind`, joined by ", ", drops
`fields["label"]`, and deletes the category's values. A row with one label
round-trips exactly; one given several since reads them as one text.

Revision ID: h1l2labeltag3
Revises: m1a2lunmatch3
Create Date: 2026-12-09 00:00:00.000000

"""

import logging
import re
import unicodedata
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "h1l2labeltag3"
down_revision: Union[str, Sequence[str], None] = "m1a2lunmatch3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

logger = logging.getLogger(f"alembic.runtime.migration.{revision}")

# Frozen copies, not imports: a migration that imports app code breaks the day
# a later revision changes it.
SECTION = "h_comic_highlights"
CATEGORY = "H-Comic Highlight Label"
_WHITESPACE = re.compile(r"\s+")


def _fold(value: str) -> str:
    """app/utils/name_normalize.normalize_name as it stands at this revision."""
    return _WHITESPACE.sub("", unicodedata.normalize("NFKC", value)).casefold()


def move_labels_to_tags(bind) -> int:
    """Seed the category from the stored labels and move every row's label
    into `fields["label"]`. Returns how many rows gained a tag.

    Split out so a test can run the SHIPPED statements against its own
    session rather than restating them."""
    spelled = {
        _fold(value): value
        for value in bind.execute(
            sa.text("SELECT value FROM system_option WHERE category = :category"),
            {"category": CATEGORY},
        ).scalars()
    }
    counted = bind.execute(
        sa.text(
            "SELECT btrim(kind), count(*) FROM note "
            "WHERE section = :section AND btrim(coalesce(kind, '')) <> '' "
            "GROUP BY 1"
        ),
        {"section": SECTION},
    ).all()
    # The spelling most rows use names the value; a tie goes to the one first
    # in code-point order, so the outcome does not hang on the collation.
    labels = [label for label, count in sorted(counted, key=lambda r: (-r[1], r[0]))]
    moved = 0
    for label in labels:
        key = _fold(label)
        if key not in spelled:
            bind.execute(
                sa.text(
                    "INSERT INTO system_option "
                    "(system_id, category, value, sort_order, created_at, updated_at) "
                    "VALUES (gen_random_uuid(), :category, :value, 0, now(), now())"
                ),
                {"category": CATEGORY, "value": label},
            )
            spelled[key] = label
        moved += bind.execute(
            sa.text(
                "UPDATE note SET "
                "fields = coalesce(fields, '{}'::jsonb) "
                "|| jsonb_build_object('label', jsonb_build_array(CAST(:tag AS text))), "
                "kind = NULL "
                "WHERE section = :section AND btrim(kind) = :label"
            ),
            {"tag": spelled[key], "section": SECTION, "label": label},
        ).rowcount
    bind.execute(
        sa.text("UPDATE note SET kind = NULL WHERE section = :section AND kind IS NOT NULL"),
        {"section": SECTION},
    )
    return moved


def move_tags_to_labels(bind) -> None:
    """The downgrade's statements, split out for the same reason."""
    bind.execute(
        sa.text(
            "UPDATE note SET "
            "kind = NULLIF(("
            "  SELECT string_agg(label, ', ') "
            "  FROM jsonb_array_elements_text(fields -> 'label') AS label"
            "), ''), "
            "fields = fields - 'label' "
            "WHERE section = :section AND jsonb_typeof(fields -> 'label') = 'array'"
        ),
        {"section": SECTION},
    )
    bind.execute(
        sa.text("DELETE FROM system_option WHERE category = :category"),
        {"category": CATEGORY},
    )


def upgrade() -> None:
    moved = move_labels_to_tags(op.get_bind())
    logger.info("moved %d h-comic highlight label(s) to tags", moved)


def downgrade() -> None:
    move_tags_to_labels(op.get_bind())
