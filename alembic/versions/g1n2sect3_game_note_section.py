"""game_note_section: the note sections one game defines for itself

Its rows are `note` rows whose `section` is `custom:<system_id>`, so `note`
does not change. The downgrade deletes those rows with the table: without the
definitions nothing can name or show them.

Revision ID: g1n2sect3
Revises: b1l2oadout3
Create Date: 2026-12-30 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

from alembic import op

revision: str = "g1n2sect3"
down_revision: Union[str, Sequence[str], None] = "b1l2oadout3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLE = "game_note_section"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("system_id", UUID(as_uuid=True), nullable=False),
        sa.Column("game_id", UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("fields", JSONB(), server_default="[]", nullable=False),
        sa.Column("sort_index", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint("btrim(title) <> ''", name="ck_game_note_section_title"),
        sa.ForeignKeyConstraint(["game_id"], ["media.system_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("system_id"),
    )
    op.create_index("ix_game_note_section_game", TABLE, ["game_id"])
    op.create_index(op.f("ix_game_note_section_system_id"), TABLE, ["system_id"])


def downgrade() -> None:
    op.execute("DELETE FROM note WHERE section LIKE 'custom:%'")
    op.drop_table(TABLE)
