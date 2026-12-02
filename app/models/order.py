"""Order ORM models — named, ordered, cross-media-type viewing guides."""

import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Sequence,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship

from app.database import Base, get_taipei_now


class OrderList(Base):
    """
    One named viewing order belonging to exactly one Franchise or Collection.

    Distinct from the per-entry `watch_order` Float column on anime/tv_show/
    cartoon/movie/manga: that field numbers entries within a single table and
    still drives prequel/sequel derivation and the sort dropdowns. This table
    exists because that field cannot span media types, cannot hold more than
    one order per franchise, and cannot express a guide that splits an entry
    (A ep 1-10 -> B -> A ep 11-12).
    """

    __tablename__ = "order_list"
    __table_args__ = (
        # Exactly one owner. An ownerless order has nothing to be an order of,
        # and a doubly-owned one would show up in two places with no rule for
        # which entries are eligible.
        CheckConstraint(
            "(CASE WHEN franchise_id IS NULL THEN 0 ELSE 1 END"
            " + CASE WHEN collection_id IS NULL THEN 0 ELSE 1 END"
            " + CASE WHEN series_id IS NULL THEN 0 ELSE 1 END) = 1",
            name="ck_order_list_single_owner",
        ),
        UniqueConstraint(
            "public_id",
            name="uq_order_list_public_id",
            # Deferred so a Pull can permute public_id across rows inside
            # one transaction: the sheet can hand row A an id row B still
            # holds until the restore reaches B. Only the end state has to
            # be unique, and it is still checked, at COMMIT.
            deferrable=True,
            initially="DEFERRED",
        ),
    )

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    # Short, stable, per-table id shown in SPA URLs; system_id remains the
    # join key and never leaves the API.
    public_id = Column(
        Integer,
        Sequence("order_list_public_id_seq"),
        # server_default as well as the Sequence: the sequence lets
        # SQLAlchemy fill this in, the DEFAULT lets a raw INSERT do it too.
        server_default=text("nextval('order_list_public_id_seq'::regclass)"),
        nullable=False,
    )
    # CASCADE, not SET NULL as Collection uses: the single-owner check
    # constraint means a nulled owner would leave an unsavable orphan row.
    franchise_id = Column(
        UUID(as_uuid=True),
        ForeignKey("franchise.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    collection_id = Column(
        UUID(as_uuid=True),
        ForeignKey("collection.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    # The middle tier. Note anime_movies carries no series_id, so a
    # series-owned cross-type order cannot contain anime movies.
    series_id = Column(
        UUID(as_uuid=True),
        ForeignKey("series.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    list_name = Column(String, nullable=True)
    list_type = Column(String, default="Custom", nullable=True)
    is_default = Column(Boolean, default=False, nullable=True)
    # Separate from is_default on purpose. Several lists can be recommended
    # (list_type == "Recommended"); this marks the single one to follow, and
    # it need not be the one that opens first.
    is_most_recommended = Column(Boolean, default=False, nullable=True)
    # NULL for an ordinary list. "release" means the steps are generated from
    # the entries' release dates on every read - there are no order_item
    # rows behind them, and the item endpoints refuse to write to such a list.
    auto_source = Column(String, nullable=True)
    sort_index = Column(Float, nullable=True)
    remark = Column(Text, nullable=True)

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)

    # Relationships
    items = relationship(
        "OrderItem",
        back_populates="parent_list",
        cascade="all, delete-orphan",
        order_by="OrderItem.position",
    )
    sections = relationship(
        "OrderSection",
        back_populates="parent_list",
        cascade="all, delete-orphan",
        order_by="OrderSection.position",
    )
    franchise = relationship("Franchise", foreign_keys=[franchise_id])
    collection = relationship("Collection", foreign_keys=[collection_id])
    series = relationship("Series", foreign_keys=[series_id])

    @property
    def display_name(self) -> str:
        return self.list_name or "Untitled Order"


class OrderItem(Base):
    """
    One step in an OrderList.

    `media_id` is a foreign key to the `media` supertable, ON DELETE CASCADE,
    so deleting a media entry deletes its steps (see the column's comment).
    The API reads it as the (media_type, entry_id) pair, both derived from
    `media_id` in app/models/__init__.py. A step with no entry, or one the
    resolver cannot find, is flagged as missing rather than silently dropped.

    The same entry may appear in several items of one list - that is how a
    split run (A ep 1-10 -> B -> A ep 11-12) is expressed.
    """

    __tablename__ = "order_item"

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    list_id = Column(
        UUID(as_uuid=True),
        ForeignKey("order_list.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Float, matching the old per-entry watch_order convention, so an item can be
    # slotted between two others without renumbering the whole list.
    position = Column(Float, nullable=True)

    # CASCADE, unlike quote's SET NULL, and for the opposite reason: a step is
    # almost pure pointer - ep_start, ep_end, position and section_id only mean
    # something relative to an entry - so a step left pointing at nothing is a
    # blank row in a curated list. Nullable all the same: a step may be written
    # without an entry, and pre-existing orphans were left unattached rather
    # than deleted by the migration.
    media_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media.system_id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )

    # The optional grouping tier this step belongs to. SET NULL, not CASCADE:
    # deleting a section must leave its steps in the list and simply
    # unsectioned, exactly as a deleted Collection leaves its franchises
    # uncollected. A step with no section is not an error - it is the state
    # every step in every list was in before sections existed, and an unfiled
    # step may sit anywhere: before, between or after parts.
    section_id = Column(
        UUID(as_uuid=True),
        ForeignKey("order_section.system_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # Both null = the whole entry.
    ep_start = Column(Integer, nullable=True)
    ep_end = Column(Integer, nullable=True)

    # Exactly one of "Essential" / "Recommended" / "Normal" / "Optional" - a
    # step sits on one rung of the ladder, never two, which is why this is one
    # column and not a set of booleans. Replaces the older is_optional flag;
    # "Optional" carries that meaning forward unchanged.
    importance = Column(String, default="Normal", nullable=True)
    note = Column(Text, nullable=True)

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)

    # Relationships
    parent_list = relationship("OrderList", back_populates="items")
    section = relationship("OrderSection", back_populates="items")


class OrderSection(Base):
    """
    Optional grouping tier between an OrderList and its items.

    Stands to OrderItem as Collection stands to Franchise: a tier with its
    own identity, name and ordering - not a label carried on the step. A long
    guide is authored in parts ("Part 3 - X of Swords"), and those parts are
    the unit an admin reorders, renames and annotates.

    Ownership differs from Collection in one way, on purpose. A Collection is
    standalone and a Franchise may belong to none; a section has no meaning
    outside its list, so `list_id` is CASCADE - deleting the order deletes its
    parts with it. The item side keeps the Collection semantics: SET NULL, so
    dropping a part leaves its steps behind rather than taking them with it.

    ORDERING. A section does not sort the guide. Reading order is the item's
    own `position` and nothing else; a part is drawn around whichever run of
    adjacent items shares a `section_id`, so a part reads wherever its steps
    read. That is what lets an unfiled step sit between two parts - under the
    older rule, which ranked items by section and read every unfiled item
    first, that position could not be expressed at all.

    CONTIGUITY. A part owns one unbroken run: its steps are always adjacent, so
    one part is always one box on the page and "move this part" always has a
    single block to move. The reorder endpoint refuses an order that would
    split one.

    `position` therefore matters only while a part has no steps yet. It anchors
    the empty part in the item stream - measured against the items, not the
    other sections - so a part created and not yet filled still appears where
    the admin made it.
    """

    __tablename__ = "order_section"

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    list_id = Column(
        UUID(as_uuid=True),
        ForeignKey("order_list.system_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # Float, matching the item convention, so a part can be slotted between two
    # others without renumbering the whole guide.
    position = Column(Float, nullable=True)

    section_name = Column(String, nullable=True)
    # The part's own commentary - what the guide prints under its heading,
    # separate from any one step's note.
    remark = Column(Text, nullable=True)

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)

    # Relationships
    parent_list = relationship("OrderList", back_populates="sections")
    items = relationship(
        "OrderItem",
        back_populates="section",
        order_by="OrderItem.position",
    )

    @property
    def display_name(self) -> str:
        return self.section_name or "Untitled Section"


class OrderFollow(Base):
    """
    One user following one order.

    The row's existence is the follow; unfollowing deletes it. A user follows
    at most ONE order per group (the franchise, series or collection that owns
    the order), and following another order of the same group replaces the
    first.

    The owner is COPIED onto the row - exactly one of franchise_id, series_id
    and collection_id, the same disjoint set the list carries - so that rule
    is a database constraint rather than a check in the router:
    uq_order_follow_group is UNIQUE NULLS NOT DISTINCT over the user and
    the three owner columns. NULLS NOT DISTINCT because two of the three are
    NULL on every row, and the default would make every row unique.

    The copy is sound because a list's owner never changes: the list
    endpoints refuse an owner change (see _reject_owner_change in
    routers/order.py), so the owner written here at follow time stays
    the list's owner for as long as both rows exist. Every foreign key
    cascades: deleting the user, the order or its owner takes the follow
    with it.

    `importance` is the lowest rung the follower wants to be shown next: a
    follow at "Recommended" passes over Normal and Optional steps. The steps
    the follower has marked to skip are OrderFollowSkip rows, which go with
    the follow.
    """

    __tablename__ = "order_follow"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(franchise_id, series_id, collection_id) = 1",
            name="ck_order_follow_one_owner",
        ),
        UniqueConstraint(
            "user_id",
            "franchise_id",
            "series_id",
            "collection_id",
            name="uq_order_follow_group",
            postgresql_nulls_not_distinct=True,
        ),
    )

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE", name="fk_order_follow_user"),
        nullable=False,
        index=True,
    )
    list_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "order_list.system_id",
            ondelete="CASCADE",
            name="fk_order_follow_list",
        ),
        nullable=False,
        index=True,
    )
    franchise_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "franchise.system_id",
            ondelete="CASCADE",
            name="fk_order_follow_franchise",
        ),
        nullable=True,
    )
    series_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "series.system_id",
            ondelete="CASCADE",
            name="fk_order_follow_series",
        ),
        nullable=True,
    )
    collection_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "collection.system_id",
            ondelete="CASCADE",
            name="fk_order_follow_collection",
        ),
        nullable=True,
    )
    # One of ITEM_IMPORTANCE (app/services/domain/order.py), the same four
    # rungs a step carries. NOT NULL with a server default, so a row written
    # before the column existed, or restored from a sheet without it, reads
    # as "Normal" - every step but Optional, what a follow always meant.
    importance = Column(
        String, nullable=False, default="Normal", server_default="Normal"
    )

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)

    skips = relationship(
        "OrderFollowSkip",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class OrderFollowSkip(Base):
    """
    One step a follower has marked to skip in an order they follow.

    A skipped step is never "next" for that follow. The row hangs off the
    follow, not the user: unfollowing deletes the follow and its skips with
    it, and so does following another order of the same group, because the
    group's follow row is repointed and its skips named the old order's steps.

    Exactly one of `item_id` and `media_id` names the step. A hand-built
    order's step is an order_item row and is named by it; a built-in order's
    steps are generated on read and have no row, so such a step is named by
    the entry it stands for - a generated order names each entry once. Both
    cascade, so deleting the step or the entry takes the skip with it.

    uq_order_follow_skip_step is NULLS NOT DISTINCT for the reason
    uq_order_follow_group is: one of the two step columns is NULL on every
    row, and the default would let a step be skipped twice.
    """

    __tablename__ = "order_follow_skip"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(item_id, media_id) = 1",
            name="ck_order_follow_skip_one_step",
        ),
        UniqueConstraint(
            "follow_id",
            "item_id",
            "media_id",
            name="uq_order_follow_skip_step",
            postgresql_nulls_not_distinct=True,
        ),
    )

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    follow_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "order_follow.system_id",
            ondelete="CASCADE",
            name="fk_order_follow_skip_follow",
        ),
        nullable=False,
        index=True,
    )
    item_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "order_item.system_id",
            ondelete="CASCADE",
            name="fk_order_follow_skip_item",
        ),
        nullable=True,
    )
    media_id = Column(
        UUID(as_uuid=True),
        ForeignKey(
            "media.system_id",
            ondelete="CASCADE",
            name="fk_order_follow_skip_media",
        ),
        nullable=True,
    )

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)

    @property
    def step_id(self):
        """The id the step travels under in the API: the item's, else the entry's."""
        return self.item_id or self.media_id
