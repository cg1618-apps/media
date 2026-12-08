"""MAL names not matched: the credit names a MAL fetch held for review

A studio, author or illustrator a MAL fetch named that matched no studio or
person, or several by name, is held here rather than created. Local only:
not a sheet tab, so Backup and Pull never carry it.

Revision ID: m1a2lunmatch3
Revises: c1o2igdblink3
Create Date: 2026-12-08 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "m1a2lunmatch3"
down_revision: Union[str, Sequence[str], None] = "c1o2igdblink3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "mal_unmatched_name",
        sa.Column("system_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("media_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("kind", sa.String(), nullable=False),
        sa.Column("mal_id", sa.Integer(), nullable=True),
        sa.Column("mal_name", sa.String(), nullable=False),
        sa.Column("mal_link", sa.String(), nullable=True),
        sa.Column("candidate_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint("kind IN ('none', 'several')", name="ck_mal_unmatched_name_kind"),
        sa.ForeignKeyConstraint(["media_id"], ["media.system_id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("system_id"),
        sa.UniqueConstraint("media_id", "role", "mal_name", name="uq_mal_unmatched_name"),
    )
    op.create_index(
        op.f("ix_mal_unmatched_name_media_id"), "mal_unmatched_name", ["media_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_mal_unmatched_name_media_id"), table_name="mal_unmatched_name")
    op.drop_table("mal_unmatched_name")
