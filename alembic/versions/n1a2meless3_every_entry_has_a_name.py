"""Every entry has at least one name - a pre-check, no schema change

Every entry needs at least one name: the write routes refuse a nameless one
with a 422, Pull skips a nameless entry-tab row, and the ORM refuses to flush
one. A database that already holds a nameless entry cannot be served by that
code - its media row carries a placeholder display name nothing writes any
more, and any save of it is refused - so the upgrade aborts first, naming each
nameless entry by type and public id. Give each one a name (or delete it) and
upgrade again.

Nothing is changed, so the downgrade has nothing to undo.

Revision ID: n1a2meless3
Revises: o1m2dbquota3
Create Date: 2026-12-02 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "n1a2meless3"
down_revision: Union[str, Sequence[str], None] = "o1m2dbquota3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (media_type, detail table, its name columns) - each model's _name_fields as
# they stand at this revision. Written out rather than imported: a migration
# must keep meaning what it meant when it was written.
NAME_COLUMNS = (
    ("anime", "anime", ("anime_name_en", "anime_name_cn", "anime_name_roman",
                        "anime_name_jp", "anime_name_alt")),
    ("anime-movie", "anime_movies", ("anime_movie_name_en", "anime_movie_name_cn",
                                     "anime_movie_name_roman", "anime_movie_name_jp",
                                     "anime_movie_name_alt")),
    ("movie", "movies", ("movie_name_en", "movie_name_cn", "movie_name_alt")),
    ("tv-show", "tv_shows", ("tv_name_en", "tv_name_cn", "tv_name_alt")),
    ("cartoon", "cartoons", ("cartoon_name_en", "cartoon_name_cn", "cartoon_name_alt")),
    ("manga", "manga", ("manga_name_en", "manga_name_cn", "manga_name_roman",
                        "manga_name_jp", "manga_name_alt")),
    ("book", "book", ("book_name_en", "book_name_cn", "book_name_roman",
                      "book_name_jp", "book_name_alt")),
    ("comic", "comic", ("comic_name_en", "comic_name_cn", "comic_name_alt")),
    ("game", "games", ("game_name_en", "game_name_cn", "game_name_roman",
                       "game_name_jp", "game_name_alt")),
    ("h-comic", "h_comic", ("h_comic_name_en", "h_comic_name_cn", "h_comic_name_alt",
                            "h_comic_name_jp", "h_comic_name_kr")),
    ("hentai", "hentai", ("hentai_name_en", "hentai_name_cn", "hentai_name_roman",
                          "hentai_name_jp", "hentai_name_alt")),
    ("h-game", "h_game", ("h_game_name_en", "h_game_name_cn", "h_game_name_roman",
                          "h_game_name_jp", "h_game_name_alt")),
)


def _nameless_sql(media_type: str, table: str, columns: Sequence[str]) -> str:
    blank = " AND ".join(f"coalesce(btrim(d.{c}), '') = ''" for c in columns)
    return (
        f"SELECT '{media_type} ' || m.public_id::text "
        f"FROM {table} d JOIN media m ON m.system_id = d.system_id "
        f"WHERE {blank}"
    )


def assert_every_entry_has_a_name(conn) -> None:
    """Abort, naming them by type and public id, if any entry has no name."""
    query = " UNION ALL ".join(_nameless_sql(*spec) for spec in NAME_COLUMNS)
    nameless = conn.execute(sa.text(f"{query} ORDER BY 1")).scalars().all()
    if nameless:
        raise RuntimeError(
            "Every entry needs at least one name, and these have none - "
            + ", ".join(nameless)
            + ". Give each a name (or delete it), then upgrade again."
        )


def upgrade() -> None:
    assert_every_entry_has_a_name(op.get_bind())


def downgrade() -> None:
    pass
