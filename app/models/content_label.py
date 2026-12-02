"""Content labels, and the entries that carry them."""

import uuid

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base, get_taipei_now


class ContentLabel(Base):
    """
    One admin-managed reason an entry might be restricted, e.g. "nsfw".

    A label never names a role. A role holds `label.<key>`, and an entry
    carrying a label it does not hold disappears for that viewer. Adding a
    role therefore touches no entries, and labelling an entry touches no roles.

    Separate from system_option even though both are open vocabularies: this
    one decides who can see what, so it must not share a table with values the
    Fill pipeline writes.
    """

    __tablename__ = "content_label"

    system_id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        # Declared as well as the Python default so a raw INSERT gets an id
        # too; every installed database has had this since the migrations.
        server_default=text("gen_random_uuid()"),
        index=True,
    )
    # Becomes the permission `label.<key>`.
    key = Column(String, nullable=False, unique=True, index=True)
    label = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    sort_order = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)


class MediaContentLabel(Base):
    """
    One content label attached to one media entry.

    The entry endpoint is `media_id`, a real foreign key up to the `media`
    supertable, ON DELETE CASCADE - so a deleted entry takes its labels with
    it. It was an FK-less (media_type, entry_id) pair until the `media`
    supertable gave the media tables one shared id space; `media_credit`, `media_tag` and
    `order_item` moved the same way. `media_relation` and
    `character_casting` still carry a (type, id) pair; `media_relation`'s is
    a composite foreign key onto media(system_id, media_type).

    Deliberately NOT stored in media_tag. That table is keyed to system_option
    and is written by the Fill and backfill pipelines; putting access control
    in it would mean a pipeline run could silently change who can see an entry.
    """

    __tablename__ = "media_content_label"
    __table_args__ = (
        UniqueConstraint(
            "media_id", "label_id", name="uq_media_content_label_row"
        ),
        Index("ix_media_content_label_entry", "media_id"),
    )

    system_id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        # Declared as well as the Python default so a raw INSERT gets an id
        # too; every installed database has had this since the migrations.
        server_default=text("gen_random_uuid()"),
        index=True,
    )
    media_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    label_id = Column(
        UUID(as_uuid=True),
        ForeignKey("content_label.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, default=get_taipei_now)


class FranchiseContentLabel(Base):
    """
    One content label attached to one franchise.

    A franchise is not a media entry, so this cannot live in
    media_content_label: that table's `media_id` is a real foreign key up to
    the `media` supertable, and a franchise has no row there. Two tables with
    the same shape is the honest answer - the alternative, a nullable pair of
    owner columns, would let a row name both or neither.

    The label CASCADES DOWN. A franchise carrying a label the viewer's mode
    lacks hides the franchise AND every entry whose media.franchise_id points
    at it, so labelling a franchise is one edit rather than one per entry.
    That is the whole reason the table exists, and it is why enforcement joins
    through `media.franchise_id` rather than reading this table alone.
    """

    __tablename__ = "franchise_content_label"
    __table_args__ = (
        UniqueConstraint(
            "franchise_id", "label_id", name="uq_franchise_content_label_row"
        ),
        Index("ix_franchise_content_label_franchise", "franchise_id"),
    )

    system_id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        # Declared as well as the Python default so a raw INSERT gets an id
        # too, matching MediaContentLabel above.
        server_default=text("gen_random_uuid()"),
        index=True,
    )
    franchise_id = Column(
        UUID(as_uuid=True),
        ForeignKey("franchise.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    label_id = Column(
        UUID(as_uuid=True),
        ForeignKey("content_label.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, default=get_taipei_now)


class CollectionContentLabel(Base):
    """
    One content label attached to one collection.

    The same shape as FranchiseContentLabel, one tier up, and a table of its
    own for the same reason: a nullable owner column per tier would let a row
    name two owners or none.

    The label CASCADES DOWN through the whole tree, at read time: a collection
    carrying a label the viewer's mode lacks hides the collection, every
    franchise whose collection_id points at it, those franchises' series, and
    every entry under them. See app/services/rbac/enforcement.py.
    """

    __tablename__ = "collection_content_label"
    __table_args__ = (
        UniqueConstraint(
            "collection_id", "label_id", name="uq_collection_content_label_row"
        ),
        Index("ix_collection_content_label_collection", "collection_id"),
    )

    system_id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
        index=True,
    )
    collection_id = Column(
        UUID(as_uuid=True),
        ForeignKey("collection.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    label_id = Column(
        UUID(as_uuid=True),
        ForeignKey("content_label.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, default=get_taipei_now)


class SeriesContentLabel(Base):
    """
    One content label attached to one series.

    The label cascades to the series' entries, read-time through
    media.series_id. A series is also hidden by its franchise's labels and its
    franchise's collection's, but those are not stored here either.
    """

    __tablename__ = "series_content_label"
    __table_args__ = (
        UniqueConstraint(
            "series_id", "label_id", name="uq_series_content_label_row"
        ),
        Index("ix_series_content_label_series", "series_id"),
    )

    system_id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
        index=True,
    )
    series_id = Column(
        UUID(as_uuid=True),
        ForeignKey("series.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    label_id = Column(
        UUID(as_uuid=True),
        ForeignKey("content_label.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, default=get_taipei_now)


class PersonContentLabel(Base):
    """
    One content label attached to one person.

    The same shape as FranchiseContentLabel, and a table of its own for the
    same reason: a person is not a media entry and has no row in `media`.

    Unlike a group's label it does NOT cascade. A person carrying a label the
    viewer's mode lacks is hidden exactly where a person rated above that mode
    is (app/services/rbac/shared_visibility.py): their own pages, every list
    and picker, and every page that names them - an entry's credits, a cast's
    seiyuu. The entries they are credited on stay visible.
    """

    __tablename__ = "person_content_label"
    __table_args__ = (
        UniqueConstraint(
            "person_id", "label_id", name="uq_person_content_label_row"
        ),
        Index("ix_person_content_label_person", "person_id"),
    )

    system_id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=text("gen_random_uuid()"),
        index=True,
    )
    person_id = Column(
        UUID(as_uuid=True),
        ForeignKey("person.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    label_id = Column(
        UUID(as_uuid=True),
        ForeignKey("content_label.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime, default=get_taipei_now)
