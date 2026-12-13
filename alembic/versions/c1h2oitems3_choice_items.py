"""game_choice: blocks, choices and conditions are one shape - items

Every item of a game's choice graph is a `game_choice_node` row with a `type`
(`block`, `choice` or `condition`); only a block keeps a `kind` (`start`,
`part`, `ending`). A `game_choice_edge` is a plain connection between two
items - no kind, title or description - and a mark names one item. Items may
sit in a named `game_choice_group` (a side quest); no group is the main
story.

Every branch edge becomes an item under its own uuid, a connection from its
block to it and, when it led somewhere, a connection from it on. A mark on a
branch becomes a mark on that item, which carries the same uuid. Duplicate
links between the same two blocks collapse to one.

Revision ID: c1h2oitems3
Revises: h1l2tbdrop3
Create Date: 2026-12-13 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision: str = "c1h2oitems3"
down_revision: Union[str, Sequence[str], None] = "h1l2tbdrop3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Once a choice is an item it may gain several parents or children, which no
# branch can hold, so there is no way back that keeps the graph.
irreversible = True

GROUP = "game_choice_group"
NODE = "game_choice_node"
EDGE = "game_choice_edge"
MARK = "game_choice_mark"
TO_FK = "game_choice_edge_to_node_id_fkey"
BRANCH = "kind IN ('choice', 'condition')"


def reshape(bind) -> None:
    """
    The data half: branches become items with their connections, marks on
    branches move onto those items, and the branch rows and duplicate links
    go. Runs after the constraints that would refuse the middle state are
    dropped, and before the new ones are added.
    """
    bind.execute(
        sa.text(
            f"""
            INSERT INTO {NODE}
                (system_id, game_id, group_id, type, kind, title, content,
                 sort_index, created_at, updated_at)
            SELECT system_id, game_id, NULL, kind, NULL, title, content,
                   sort_index, created_at, updated_at
            FROM {EDGE} WHERE {BRANCH}
            """
        )
    )
    # Into the item from its block, in the branch's place among the block's
    # edges; and on from the item when the branch led somewhere.
    bind.execute(
        sa.text(
            f"""
            INSERT INTO {EDGE}
                (system_id, game_id, kind, from_node_id, to_node_id,
                 sort_index, created_at, updated_at)
            SELECT gen_random_uuid(), game_id, 'link', from_node_id, system_id,
                   sort_index, created_at, updated_at
            FROM {EDGE} WHERE {BRANCH}
            UNION ALL
            SELECT gen_random_uuid(), game_id, 'link', system_id, to_node_id,
                   0, created_at, updated_at
            FROM {EDGE} WHERE {BRANCH} AND to_node_id IS NOT NULL
            """
        )
    )
    bind.execute(
        sa.text(
            f"DELETE FROM {MARK} m USING {EDGE} e "
            "WHERE m.edge_id = e.system_id AND e.kind = 'link'"
        )
    )
    bind.execute(
        sa.text(
            f"UPDATE {MARK} SET node_id = edge_id, edge_id = NULL "
            "WHERE edge_id IS NOT NULL"
        )
    )
    bind.execute(sa.text(f"DELETE FROM {EDGE} WHERE {BRANCH}"))
    bind.execute(
        sa.text(
            f"""
            DELETE FROM {EDGE} e USING {EDGE} other
            WHERE e.from_node_id = other.from_node_id
              AND e.to_node_id = other.to_node_id
              AND (e.sort_index, e.system_id) > (other.sort_index, other.system_id)
            """
        )
    )


def upgrade() -> None:
    op.create_table(
        GROUP,
        sa.Column("system_id", UUID(as_uuid=True), nullable=False),
        sa.Column("game_id", UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("sort_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["game_id"], ["media.system_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("system_id"),
        sa.CheckConstraint("btrim(name) <> ''", name="ck_game_choice_group_name"),
    )
    op.create_index("ix_game_choice_group_game", GROUP, ["game_id"])
    op.create_index(op.f("ix_game_choice_group_system_id"), GROUP, ["system_id"])

    op.add_column(NODE, sa.Column("group_id", UUID(as_uuid=True), nullable=True))
    op.add_column(
        NODE,
        sa.Column("type", sa.String(), server_default="block", nullable=False),
    )
    op.drop_constraint("ck_game_choice_node_kind", NODE, type_="check")
    op.alter_column(NODE, "kind", nullable=True)

    for name in (
        "ck_game_choice_edge_kind",
        "ck_game_choice_edge_link",
        "ck_game_choice_edge_branch_title",
        "ck_game_choice_edge_no_self",
    ):
        op.drop_constraint(name, EDGE, type_="check")
    op.drop_constraint("ck_game_choice_mark_one_target", MARK, type_="check")

    reshape(op.get_bind())

    # Connections.
    op.drop_constraint(TO_FK, EDGE, type_="foreignkey")
    op.drop_column(EDGE, "kind")
    op.drop_column(EDGE, "title")
    op.drop_column(EDGE, "content")
    op.alter_column(EDGE, "to_node_id", nullable=False)
    op.create_foreign_key(
        TO_FK, EDGE, NODE, ["to_node_id"], ["system_id"], ondelete="CASCADE"
    )
    op.create_check_constraint(
        "ck_game_choice_edge_no_self", EDGE, "to_node_id <> from_node_id"
    )
    op.drop_index("ix_game_choice_edge_from", table_name=EDGE)
    op.create_unique_constraint(
        "uq_game_choice_edge_ends", EDGE, ["from_node_id", "to_node_id"]
    )

    # Marks.
    op.drop_index("uq_game_choice_mark_edge", table_name=MARK)
    op.drop_index("uq_game_choice_mark_node", table_name=MARK)
    op.drop_column(MARK, "edge_id")
    op.alter_column(MARK, "node_id", nullable=False)
    op.create_unique_constraint("uq_game_choice_mark_node", MARK, ["user_id", "node_id"])

    # Items.
    op.create_foreign_key(
        "game_choice_node_group_id_fkey",
        NODE,
        GROUP,
        ["group_id"],
        ["system_id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_game_choice_node_group", NODE, ["group_id"])
    op.create_check_constraint(
        "ck_game_choice_node_type", NODE, "type IN ('block', 'choice', 'condition')"
    )
    op.create_check_constraint(
        "ck_game_choice_node_kind",
        NODE,
        "(type = 'block' AND kind IN ('start', 'part', 'ending')) "
        "OR (type <> 'block' AND kind IS NULL)",
    )


def downgrade() -> None:
    raise RuntimeError(
        "c1h2oitems3 is irreversible: a choice or condition is now an item "
        "that may have several parents and children, which the branch shape "
        "cannot hold. Restore the pre-deploy dump instead."
    )
