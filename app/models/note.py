"""Note ORM model - one item of structured notes on any owner."""

import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    false,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from app.database import Base, get_taipei_now

# An entity owner type -> its note column. The tiers' columns live in the
# note router; the media owner is media_id.
ENTITY_NOTE_COLUMNS: dict[str, str] = {
    "studio": "studio_id",
    "publisher": "publisher_id",
    "person": "person_id",
    "character": "character_id",
    "identity": "identity_id",
}


class Note(Base):
    """
    One note item - one bullet, one linked resource, one episode comment.

    Replaces the `notes` JSONB column that used to sit on each of the seven
    media tables. A blob could not be validated, queried across the library, or
    edited a bullet at a time, and its shape lived in seven frontend config
    files rather than in the backend.

    `section` names an entry in app/utils/note_sections.NOTE_SECTIONS, which
    declares that section's shape - which of the content columns below it uses.
    Columns a shape does not use stay null; this is one table on purpose, so
    adding a section costs a registry entry rather than a migration.

    The owner is nine nullable foreign keys with a CHECK that exactly one is
    set: `media_id` for any of the twelve media types, and one column each for
    collection, franchise, series, studio, publisher, person, character and
    identity. No single FK can span them, because
    `media.system_id` cannot hold a franchise id. `owner_type` and `owner_id`
    survive as read-only Python properties derived from whichever column is
    set, so every existing caller keeps working - and, being properties rather
    than columns, they stay out of the Google Sheets row.

    Column order matters: `format_model_for_sheet` walks __table__.columns in
    declaration order, so this is also the Google Sheets column order. Adding
    or removing a column here reshapes the Note tab, so a change to this list
    is a Backup-before and a Backup-after.
    """

    __tablename__ = "note"

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )

    # --- Linkage ---
    # A note's owner is any of the twenty NOTE_OWNER_TABLES keys - the twelve
    # media types, collection, franchise and series, and studio, publisher,
    # person, character and identity - and media.system_id cannot hold a
    # franchise id, so no single FK can span them. Nine nullable FKs
    # with a CHECK that exactly one is set is what makes every owner cascade;
    # the alternative, an `entity` supertable spanning media and the tiers, was
    # rejected in the design spec because it could hold nothing but an id.
    media_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    collection_id = Column(
        UUID(as_uuid=True),
        ForeignKey("collection.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    franchise_id = Column(
        UUID(as_uuid=True),
        ForeignKey("franchise.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    series_id = Column(
        UUID(as_uuid=True),
        ForeignKey("series.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    # The five entities - each a detail page of its own - own a note too, but
    # only the remark list, personal notes and resources (their sections'
    # `owners`). One column each, as the tiers have, so a deleted entity
    # takes its notes.
    studio_id = Column(
        UUID(as_uuid=True),
        ForeignKey("studio.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    publisher_id = Column(
        UUID(as_uuid=True),
        ForeignKey("publisher.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    person_id = Column(
        UUID(as_uuid=True),
        ForeignKey("person.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    character_id = Column(
        UUID(as_uuid=True),
        ForeignKey("character.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    identity_id = Column(
        UUID(as_uuid=True),
        ForeignKey("character_identity.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    # Who wrote this row. Always set, whatever the section's scope: a catalogue
    # note has an author too, and recording it is the only provenance the
    # catalogue has. What scope changes is who the row is FILTERED for, not
    # whether somebody wrote it - see app/utils/note_sections.py.
    # SET NULL: deleting an account keeps what it wrote, unattributed. Its
    # personal notes the delete route removes itself (routers/users.py).
    author_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # --- Which section this item belongs to ---
    section = Column(String, nullable=True, index=True)
    # A personal row of a mixed section (NoteSection.mixed): one account's
    # own, read and written by its author alone, beside the section's
    # catalogue rows. False on every other row - a catalogue row, and a row
    # of a personal-scope section, which is personal by its section. A row's
    # kind cannot be its section's scope here, because a mixed section holds
    # both. The server sets it on create and nothing ever changes it.
    personal = Column(Boolean, nullable=False, default=False, server_default=false())
    # The row this one nests under, for the sections whose registry entry sets
    # `hierarchical`. Self-referential and unbounded in depth - a Story List
    # entry may have children which have children - with CASCADE so deleting a
    # parent takes its whole subtree rather than orphaning it at the root.
    #
    # Nothing constrains a child to its parent's section at the database
    # level: a CHECK cannot read another row. The router refuses a parent from
    # a different owner or section, which is where that rule lives.
    parent_id = Column(
        UUID(as_uuid=True),
        ForeignKey("note.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # --- Content, per the section's shape ---
    # Where in the work this item points: an episode, a chapter, a scene, a
    # timestamp, or the source a question came from. One free-text column
    # rather than one per medium - the section supplies the label (see
    # `locator_placeholder` in app/utils/note_sections.py) and whether it is
    # required, the way a citation pairs a locator with the kind of locator.
    locator = Column(String, nullable=True)
    # Only populated where the section declares `kinds` or a `kind_category`
    # (free text). On music_status it names the song list the row is about.
    kind = Column(String, nullable=True)
    # The second dropdown: how far the tracking of one song has got on the
    # song lists, of one whole list on music_status. Separate from `kind`
    # because the two answer different questions - `kind` is a property of the
    # song (which cut it is), `status` a property of my work on it - and one
    # row needs both.
    status = Column(String, nullable=True)
    # The name half of a name_links item.
    title = Column(String, nullable=True)
    content = Column(Text, nullable=True)
    # List of titled links, {"text": str|null, "url": str}, on every section
    # that takes links (note_sections.takes_links); `text` is the optional
    # title the link's pill reads. A list even where a shape holds one link,
    # so multi-link support needs no migration.
    links = Column(JSONB, nullable=True)
    # A list of mixed items for the name_entries shape: each is
    # {"type": "text"|"link", "value": str, "label": str|None}, in array order.
    # Distinct from `links`, which holds titled URLs and nothing
    # else - one column meaning two things is how subtle bugs start.
    entries = Column(JSONB, nullable=True)
    # The `structured` shape's registry-declared fields, as a flat object keyed
    # by NoteField.key, plus any nested list a field of type `list` holds.
    #
    # Only the fields the section's spec does NOT map onto a column live here:
    # a structured section's name goes in `title` and its description in
    # `content`, so this blob carries the leftovers - a variant, an alias, four
    # stat values - and the nested lists, which no column could hold. That
    # split is the reason the guide sections cost one column rather than a
    # dozen sparse ones on a table eleven other owner types share.
    #
    # Validated against the section's spec in app/schemas/note.py, never
    # blindly: an unknown key is a 422, not a silently stored one.
    fields = Column(JSONB, nullable=True)

    # --- Ordering within (owner, section) ---
    sort_index = Column(Float, nullable=True)

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)

    media = relationship("Media", lazy="joined")

    # `owner_type` and `owner_id` are no longer stored: they are read back from
    # whichever of the four FK columns is set. Read-only - every write goes
    # through the columns - and Python properties rather than columns, which
    # also keeps them out of the Google Sheets row that
    # format_model_for_sheet builds from __table__.columns.
    @property
    def owner_type(self):
        if self.media_id is not None:
            return self.media.media_type if self.media is not None else None
        if self.collection_id is not None:
            return "collection"
        if self.franchise_id is not None:
            return "franchise"
        if self.series_id is not None:
            return "series"
        for owner_type, column in ENTITY_NOTE_COLUMNS.items():
            if getattr(self, column) is not None:
                return owner_type
        return None

    @property
    def owner_id(self):
        return (
            self.media_id
            or self.collection_id
            or self.franchise_id
            or self.series_id
            or next(
                (getattr(self, c) for c in ENTITY_NOTE_COLUMNS.values() if getattr(self, c)),
                None,
            )
        )

    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(media_id, collection_id, franchise_id, series_id, "
            "studio_id, publisher_id, person_id, character_id, identity_id) = 1",
            name="ck_note_one_owner",
        ),
        # The only read path the notes page uses.
        Index(
            "ix_note_owner_section",
            "media_id",
            "collection_id",
            "franchise_id",
            "series_id",
            "section",
        ),
        # `music_status` is one row per anime per song list, the list named
        # by `kind`. Catalog-scope and anime-only, so media_id is the whole
        # owner. Mirrors revision m1s2ongstat3 - keep the name and the
        # predicate identical.
        Index(
            "ix_note_one_music_status_per_kind",
            "media_id",
            "kind",
            unique=True,
            postgresql_where=text("section = 'music_status'"),
        ),
    )
