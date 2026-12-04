"""Drop person_content_label: a person carries no content labels

A person is hidden by their content rating and by the connection rule; labels
of their own added nothing those two do not already do. The table goes with
its rows; they are not moved anywhere.

Revision ID: p1l2abelrm3
Revises: f1r2acounts3
Create Date: 2026-12-04 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "p1l2abelrm3"
down_revision: Union[str, Sequence[str], None] = "f1r2acounts3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The dropped labels are gone; a downgrade could restore the table but not
# what it held.
irreversible = True


def upgrade() -> None:
    op.drop_table("person_content_label")


def downgrade() -> None:
    # See `irreversible` above: the table comes back empty.
    op.create_table(
        "person_content_label",
        sa.Column(
            "system_id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("person_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("label_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("position", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["person_id"], ["person.system_id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["label_id"], ["content_label.system_id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("system_id"),
        sa.UniqueConstraint(
            "person_id", "label_id", name="uq_person_content_label_row"
        ),
    )
    op.create_index(
        "ix_person_content_label_person", "person_content_label", ["person_id"]
    )
    op.create_index(
        op.f("ix_person_content_label_label_id"),
        "person_content_label",
        ["label_id"],
    )
    op.create_index(
        op.f("ix_person_content_label_system_id"),
        "person_content_label",
        ["system_id"],
    )
