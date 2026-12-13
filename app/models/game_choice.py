"""Game choice graph ORM models - the groups, items, connections and personal marks of one game's branching story."""

import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID

from app.database import Base, get_taipei_now

# The three types of item. A block is a part of the story; a choice is
# something the player picks; a condition something the game decides. All
# three are the same shape - the type is for the reader.
NODE_TYPES: tuple[str, ...] = ("block", "choice", "condition")
BLOCK_TYPE = "block"

# The three kinds of block, set on a block and on nothing else.
NODE_KINDS: tuple[str, ...] = ("start", "part", "ending")


class GameChoiceGroup(Base):
    """
    One named group of a game's choice graph - a side quest, say - drawn on
    its own tab. The main story is no group (an item's group_id is NULL).
    Deleting a group deletes its items.
    """

    __tablename__ = "game_choice_group"
    __table_args__ = (
        CheckConstraint("btrim(name) <> ''", name="ck_game_choice_group_name"),
        Index("ix_game_choice_group_game", "game_id"),
    )

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    game_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    name = Column(String, nullable=False)
    sort_index = Column(Integer, nullable=False, default=0, server_default="0")

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)


class GameChoiceNode(Base):
    """
    One item of a game's choice graph: a block (a part of the story, with
    its kind - start, part or ending), a choice or a condition. Every type is
    the same shape and connects the same way; only a block has a kind.

    One shared graph per game, written by catalogue admins. game_id is a real
    foreign key onto `media.system_id`, as `game_copy`'s is, so one table
    covers game and h-game alike. group_id names the item's group, NULL for
    the main story. Positions are not stored: the page lays the graph out from
    the rows, and `sort_index` only breaks ties within a layer.

    Column order matters: `format_model_for_sheet` walks __table__.columns in
    declaration order, so this is also the Google Sheets column order.
    """

    __tablename__ = "game_choice_node"
    __table_args__ = (
        CheckConstraint(
            "type IN ('block', 'choice', 'condition')",
            name="ck_game_choice_node_type",
        ),
        CheckConstraint(
            "(type = 'block' AND kind IN ('start', 'part', 'ending')) "
            "OR (type <> 'block' AND kind IS NULL)",
            name="ck_game_choice_node_kind",
        ),
        CheckConstraint(
            "btrim(title) <> ''", name="ck_game_choice_node_title"
        ),
        Index("ix_game_choice_node_game", "game_id"),
        Index("ix_game_choice_node_group", "group_id"),
    )

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    game_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    group_id = Column(
        UUID(as_uuid=True),
        ForeignKey("game_choice_group.system_id", ondelete="CASCADE"),
        nullable=True,
    )
    type = Column(String, nullable=False, default=BLOCK_TYPE, server_default=BLOCK_TYPE)
    # A block's kind; NULL on a choice or a condition.
    kind = Column(String, nullable=True)
    title = Column(String, nullable=False)
    # The item's shared description.
    content = Column(Text, nullable=True)
    sort_index = Column(Integer, nullable=False, default=0, server_default="0")

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)


class GameChoiceEdge(Base):
    """
    One connection: an arrow from one item to another, carrying nothing.

    Items may rejoin and the graph may cycle, but an item never connects to
    itself and two items connect at most once. game_id is denormalised so a
    whole graph is one indexed query per table; a CHECK cannot see across
    rows, so the router refuses a connection whose items belong to another
    game or another group. Deleting either item deletes the connection.

    Column order is the Sheets column order, as on the item.
    """

    __tablename__ = "game_choice_edge"
    __table_args__ = (
        CheckConstraint(
            "to_node_id <> from_node_id", name="ck_game_choice_edge_no_self"
        ),
        UniqueConstraint(
            "from_node_id", "to_node_id", name="uq_game_choice_edge_ends"
        ),
        Index("ix_game_choice_edge_game", "game_id"),
        Index("ix_game_choice_edge_to", "to_node_id"),
    )

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    game_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    from_node_id = Column(
        UUID(as_uuid=True),
        ForeignKey("game_choice_node.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    to_node_id = Column(
        UUID(as_uuid=True),
        ForeignKey("game_choice_node.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    # The order of the connections out of one item.
    sort_index = Column(Integer, nullable=False, default=0, server_default="0")

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)


class GameChoiceMark(Base):
    """
    One person's mark on one item: whether they have done it, and a note of
    their own.

    Personal, unlike the graph it marks: each user holds their own row, at
    most one per item, and a read returns only the viewer's. Deleting the
    item takes its marks with it. game_id is denormalised, as on the
    connection, so a graph's marks are one query.
    """

    __tablename__ = "game_choice_mark"
    __table_args__ = (
        UniqueConstraint("user_id", "node_id", name="uq_game_choice_mark_node"),
        Index("ix_game_choice_mark_game_user", "game_id", "user_id"),
    )

    system_id = Column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    game_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    node_id = Column(
        UUID(as_uuid=True),
        ForeignKey("game_choice_node.system_id", ondelete="CASCADE"),
        nullable=False,
    )
    done = Column(Boolean, nullable=False, default=False, server_default="false")
    note = Column(Text, nullable=True)

    created_at = Column(DateTime, default=get_taipei_now)
    updated_at = Column(DateTime, default=get_taipei_now, onupdate=get_taipei_now)
