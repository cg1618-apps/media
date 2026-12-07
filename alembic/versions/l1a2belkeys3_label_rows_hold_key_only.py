"""content_label rows hold id and key only

A label's name, description and display order are the code's
(app/services/rbac/labels.py). The row stays as the foreign-key target of the
label assignment tables, so it keeps `system_id` and `key` and nothing else.

Revision ID: l1a2belkeys3
Revises: p1l2abelrm3
Create Date: 2026-12-07 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "l1a2belkeys3"
down_revision: Union[str, Sequence[str], None] = "p1l2abelrm3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The display order the code gave the six labels, for the downgrade.
_ORDER = ("nsfw", "ecchi", "erotica", "hentai", "h-game", "h-comic")


def upgrade() -> None:
    for column in ("label", "description", "sort_order", "created_at", "updated_at"):
        op.drop_column("content_label", column)


def downgrade() -> None:
    # The columns come back filled from the key; the code that reads them
    # rewrites name and description from its own label list on start-up.
    op.add_column("content_label", sa.Column("label", sa.String(), nullable=True))
    op.add_column("content_label", sa.Column("description", sa.Text(), nullable=True))
    op.add_column(
        "content_label",
        sa.Column("sort_order", sa.Integer(), server_default="0", nullable=False),
    )
    op.add_column("content_label", sa.Column("created_at", sa.DateTime(), nullable=True))
    op.add_column("content_label", sa.Column("updated_at", sa.DateTime(), nullable=True))
    op.execute("UPDATE content_label SET label = key")
    for position, key in enumerate(_ORDER):
        op.execute(
            sa.text(
                "UPDATE content_label SET sort_order = :position WHERE key = :key"
            ).bindparams(position=position, key=key)
        )
    op.alter_column("content_label", "label", nullable=False)
