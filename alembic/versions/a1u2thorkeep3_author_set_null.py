"""Catalogue rows outlive their author: note, quote and meme author_id SET NULL

Deleting an account kept nothing it wrote: author_id was NOT NULL with
ON DELETE CASCADE on all three tables. Now the column is nullable and the
foreign key SET NULL, so a catalogue note, a quote or a meme stays,
unattributed. The account's personal notes are deleted by the delete route
itself (routers/users.py), since a personal row without its author belongs
to nobody.

Downgrade deletes the unattributed rows before restoring NOT NULL - what
deleting their authors did before this revision.

Revision ID: a1u2thorkeep3
Revises: m1a2lunmatch3
Create Date: 2026-12-08 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

revision: str = "a1u2thorkeep3"
down_revision: Union[str, Sequence[str], None] = "m1a2lunmatch3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("note", "quote", "meme")


def upgrade() -> None:
    for table in TABLES:
        op.drop_constraint(f"{table}_author_id_fkey", table, type_="foreignkey")
        op.create_foreign_key(
            f"{table}_author_id_fkey",
            table,
            "users",
            ["author_id"],
            ["id"],
            ondelete="SET NULL",
        )
        op.alter_column(table, "author_id", nullable=True)


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"DELETE FROM {table} WHERE author_id IS NULL")
        op.alter_column(table, "author_id", nullable=False)
        op.drop_constraint(f"{table}_author_id_fkey", table, type_="foreignkey")
        op.create_foreign_key(
            f"{table}_author_id_fkey",
            table,
            "users",
            ["author_id"],
            ["id"],
            ondelete="CASCADE",
        )
