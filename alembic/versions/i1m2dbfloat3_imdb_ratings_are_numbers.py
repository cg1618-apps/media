"""IMDb rating and IMDb series rating are numbers

movies.imdb_rating, tv_shows.imdb_rating / imdb_series_rating and
cartoons.imdb_rating / imdb_series_rating become Float. A value that is a
plain decimal is kept as its number; anything else ("N/A", blank) becomes
NULL.

Revision ID: i1m2dbfloat3
Revises: l1a2belkeys3
Create Date: 2026-12-07 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "i1m2dbfloat3"
down_revision: Union[str, Sequence[str], None] = "l1a2belkeys3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COLUMNS = (
    ("movies", "imdb_rating"),
    ("tv_shows", "imdb_rating"),
    ("tv_shows", "imdb_series_rating"),
    ("cartoons", "imdb_rating"),
    ("cartoons", "imdb_series_rating"),
)


def upgrade() -> None:
    for table, column in COLUMNS:
        op.alter_column(
            table,
            column,
            type_=sa.Float(),
            existing_type=sa.String(),
            existing_nullable=True,
            postgresql_using=(
                f"CASE WHEN btrim({column}) ~ '^[0-9]+(\\.[0-9]+)?$' "
                f"THEN btrim({column})::double precision ELSE NULL END"
            ),
        )


def downgrade() -> None:
    # The numbers return as text; a value the upgrade emptied stays empty.
    for table, column in COLUMNS:
        op.alter_column(
            table,
            column,
            type_=sa.String(),
            existing_type=sa.Float(),
            existing_nullable=True,
            postgresql_using=f"{column}::text",
        )
