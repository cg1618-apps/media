"""OMDb's daily quota is counted in the database; ratings carry their refresh time

Two additions for the TMDB / OMDb rules:

- `external_api_usage`: one row per (source, Taipei day) - the requests this
  database has made to a source with a daily quota, and whether the source
  said the day is spent. OMDb is the only source counted. Per-machine state,
  never a sheet tab.
- `ratings_refreshed_at` on movies, tv_shows and cartoons: when OMDb last
  answered for the entry. Nullable - every existing row starts as never
  refreshed, which the bulk Replace takes first. A naive timestamp in Taipei
  time, like the tables' created_at and updated_at.

Reversible: the downgrade drops the table and the three columns. What they
held is a request count and three timestamps, none of which the code before
this revision reads.

Revision ID: o1m2dbquota3
Revises: s1t2udioyr3
Create Date: 2026-12-01 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "o1m2dbquota3"
down_revision: Union[str, Sequence[str], None] = "s1t2udioyr3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

RATED_TABLES = ("movies", "tv_shows", "cartoons")


def upgrade() -> None:
    op.create_table(
        "external_api_usage",
        sa.Column("source", sa.String(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("spent", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.PrimaryKeyConstraint("source", "day"),
    )
    for table in RATED_TABLES:
        op.add_column(table, sa.Column("ratings_refreshed_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    for table in RATED_TABLES:
        op.drop_column(table, "ratings_refreshed_at")
    op.drop_table("external_api_usage")
