"""Every group has a name; stored search names follow the display order

Two things, neither a schema change.

1. A pre-check. Every collection, franchise and series needs at least one
   name: the write routes refuse a nameless one with a 422, Pull skips a
   nameless row, and the ORM refuses to flush one. A database that already
   holds a nameless group cannot be served by that code - any save of it is
   refused - so the upgrade aborts first, naming each one by tier and public
   id. Give each a name (or delete it) and upgrade again.

2. media.display_name, the stored search name, is recomputed in the display
   order: the first filled of CN, EN, Roman, Alt, JP, KR, and for a Comic of
   EN, Roman, CN, Alt, JP, KR (app/utils/name_order.py). It was CN first and
   then each type's declared column order, so an entry with no CN name and
   both an Alt and a Roman (or JP) name stored a different one.

The downgrade recomputes the stored names in the CN-first order, which is
what the code at the previous revision writes; the pre-check has nothing to
undo.

Revision ID: g1n2amesord3
Revises: c1a2tstruct3
Create Date: 2026-12-03 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "g1n2amesord3"
down_revision: Union[str, Sequence[str], None] = "c1a2tstruct3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Written out rather than imported: a migration must keep meaning what it
# meant when it was written.
GROUP_NAME_COLUMNS = tuple(
    (tier, tuple(f"{tier}_name_{key}" for key in ("en", "cn", "roman", "jp", "alt")))
    for tier in ("collection", "franchise", "series")
)

# (media_type, detail table, its name columns in each model's _name_fields
# order at this revision).
ENTRY_NAME_COLUMNS = (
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

DISPLAY_ORDER = ("cn", "en", "roman", "alt", "jp", "kr")
SORT_ORDER = ("en", "roman", "cn", "alt", "jp", "kr")


def assert_every_group_has_a_name(conn) -> None:
    """Abort, naming them by tier and public id, if any group has no name."""
    query = " UNION ALL ".join(
        f"SELECT '{tier} ' || public_id::text FROM {tier} WHERE "
        + " AND ".join(f"coalesce(btrim({c}), '') = ''" for c in columns)
        for tier, columns in GROUP_NAME_COLUMNS
    )
    nameless = conn.execute(sa.text(f"{query} ORDER BY 1")).scalars().all()
    if nameless:
        raise RuntimeError(
            "Every collection, franchise and series needs at least one name, "
            "and these have none - "
            + ", ".join(nameless)
            + ". Give each a name (or delete it), then upgrade again."
        )


def display_order_columns(media_type: str, columns: Sequence[str]) -> list[str]:
    """The columns in the display order this revision introduces."""
    order = SORT_ORDER if media_type == "comic" else DISPLAY_ORDER
    by_key = {c.rsplit("_", 1)[1]: c for c in columns}
    return [by_key[k] for k in order if k in by_key]


def cn_first_columns(media_type: str, columns: Sequence[str]) -> list[str]:  # noqa: ARG001
    """The previous revision's order: CN, then the declared column order."""
    cn = [c for c in columns if c.endswith("_cn")]
    return cn + [c for c in columns if c not in cn]


def recompute_display_names(conn, ordered) -> None:
    """Store each entry's first filled name, its columns read in
    `ordered(media_type, columns)`. A nameless entry is left as it is."""
    for media_type, table, columns in ENTRY_NAME_COLUMNS:
        order = ordered(media_type, columns)
        rows = conn.execute(
            sa.text(f"SELECT system_id, {', '.join(order)} FROM {table}")
        ).all()
        updates = []
        for row in rows:
            name = next(
                (v.strip() for v in row[1:] if isinstance(v, str) and v.strip()), None
            )
            if name is not None:
                updates.append({"s": row[0], "n": name})
        if updates:
            conn.execute(
                sa.text(
                    "UPDATE media SET display_name = :n "
                    "WHERE system_id = :s AND display_name IS DISTINCT FROM :n"
                ),
                updates,
            )


def upgrade() -> None:
    conn = op.get_bind()
    assert_every_group_has_a_name(conn)
    recompute_display_names(conn, display_order_columns)


def downgrade() -> None:
    recompute_display_names(op.get_bind(), cn_first_columns)
