"""Every media entry table gains field_marks, the Does not exist marks

  <type>.field_marks
          new, JSONB, nullable, on each of the twelve media entry tables
          (anime, anime_movies, movies, tv_shows, cartoons, manga, book,
          comic, games, h_comic, h_game, hentai). Holds only the fields
          marked Does not exist - {"mal_link": "does_not_exist"} - and NULL
          for a media entry with none. Every existing row is NULL.

The column sits on each type's own table rather than on `media` so that
Backup and Pull carry it as one more column of each type's tab, beside the
columns it marks.

The downgrade drops the twelve columns. What it loses is the marks, which
this revision introduced, and nothing that existed before it, so it is not
marked irreversible.

Revision ID: f1m2fieldmark3
Revises: u1q2relaxed3
Create Date: 2026-12-02 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "f1m2fieldmark3"
down_revision: Union[str, Sequence[str], None] = "u1q2relaxed3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = (
    "anime",
    "anime_movies",
    "movies",
    "tv_shows",
    "cartoons",
    "manga",
    "book",
    "comic",
    "games",
    "h_comic",
    "h_game",
    "hentai",
)


def upgrade() -> None:
    for table in TABLES:
        op.add_column(
            table,
            sa.Column("field_marks", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        )


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_column(table, "field_marks")
