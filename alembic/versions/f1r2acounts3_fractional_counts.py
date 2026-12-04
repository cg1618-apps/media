"""H-Comic chapters behind and an order step's episode range take a fraction

h_comic.ch_behind and order_item.ep_start / ep_end become double precision,
as every other progress count and total already is. Every existing integer
converts exactly.

The downgrade floors each value back to an integer: a partial unit is not a
finished one, so 2.5 reads as 2.

Revision ID: f1r2acounts3
Revises: a1l2iasetup3
Create Date: 2026-12-04 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "f1r2acounts3"
down_revision: Union[str, Sequence[str], None] = "a1l2iasetup3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = (
    ("h_comic", "ch_behind"),
    ("order_item", "ep_start"),
    ("order_item", "ep_end"),
)


def upgrade() -> None:
    for table, column in COLUMNS:
        op.alter_column(table, column, type_=sa.Float(), existing_nullable=True)


def downgrade() -> None:
    for table, column in COLUMNS:
        op.alter_column(
            table,
            column,
            type_=sa.Integer(),
            existing_nullable=True,
            postgresql_using=f"floor({column})::integer",
        )
