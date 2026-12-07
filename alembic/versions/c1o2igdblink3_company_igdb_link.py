"""Studio and publisher carry an IGDB link and id

`igdb_id` is the key the IGDB game fill finds a company by, before its name;
`igdb_link` is the company's IGDB page, from which the id is derived. Neither
is unique in the database: the code that writes an id never gives one row an
id another holds, as with `mal_id`.

Revision ID: c1o2igdblink3
Revises: i1m2dbfloat3
Create Date: 2026-12-07 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "c1o2igdblink3"
down_revision: Union[str, Sequence[str], None] = "i1m2dbfloat3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("studio", "publisher")


def upgrade() -> None:
    for table in TABLES:
        op.add_column(table, sa.Column("igdb_id", sa.Integer(), nullable=True))
        op.add_column(table, sa.Column("igdb_link", sa.String(), nullable=True))


def downgrade() -> None:
    for table in TABLES:
        op.drop_column(table, "igdb_link")
        op.drop_column(table, "igdb_id")
