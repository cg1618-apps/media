"""Franchise types and series names - a pre-check, no schema change

Two catalogue-structure rules the code now enforces on every write:

- A franchise's type names only the twelve franchise types (Anime, Anime
  Movie, Movie, TV, Cartoon, Manga, Book, Comic, Game, H-Comic, H-Game,
  Hentai). A franchise typed with anything else is refused by every save,
  and a Pull skips its row, so its entries would not restore either.
- A series shares no name (EN, CN, Roman, JP or one piece of Alt, ignoring
  case) with another series of its franchise.

A database that already breaks either cannot be served by that code, so the
upgrade aborts first, naming each franchise by public id and type, and each
clashing pair of series by public id and the name they share. Retype each
franchise, and rename (or move) one series of each pair, then upgrade again.

Nothing is changed, so the downgrade has nothing to undo.

Revision ID: c1a2tstruct3
Revises: c1a2stcascade3
Create Date: 2026-12-02 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "c1a2tstruct3"
down_revision: Union[str, Sequence[str], None] = "c1a2stcascade3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The twelve franchise types as they stand at this revision. Written out
# rather than imported: a migration must keep meaning what it meant when it
# was written.
FRANCHISE_TYPES = (
    "Anime", "Anime Movie", "Movie", "TV", "Cartoon", "Manga", "Book", "Comic", "Game",
    "H-Comic", "H-Game", "Hentai",
)

_UNKNOWN_TYPES_SQL = """
SELECT 'franchise ' || f.public_id::text || ' (' || f.franchise_type || ')'
FROM franchise f
WHERE EXISTS (
    SELECT 1
    FROM unnest(string_to_array(f.franchise_type, ',')) AS t(token)
    WHERE btrim(t.token) <> '' AND btrim(t.token) <> ALL(:types)
)
ORDER BY f.public_id
"""

_SERIES_CLASH_SQL = """
WITH names AS (
    SELECT s.system_id, s.public_id, s.franchise_id,
           lower(btrim(n.name)) AS name
    FROM series s,
         unnest(
             ARRAY[s.series_name_en, s.series_name_cn,
                   s.series_name_roman, s.series_name_jp]
             || string_to_array(coalesce(s.series_name_alt, ''), ',')
         ) AS n(name)
    WHERE s.franchise_id IS NOT NULL AND btrim(coalesce(n.name, '')) <> ''
)
SELECT DISTINCT 'series ' || a.public_id::text || ' and ' || b.public_id::text
       || ' (' || a.name || ')'
FROM names a
JOIN names b
  ON a.franchise_id = b.franchise_id
 AND a.name = b.name
 AND a.public_id < b.public_id
ORDER BY 1
"""


def catalogue_structure_problems(conn) -> list[str]:
    """Each franchise with a type outside the twelve, and each pair of series
    of one franchise sharing a name."""
    unknown = conn.execute(
        sa.text(_UNKNOWN_TYPES_SQL), {"types": list(FRANCHISE_TYPES)}
    ).scalars().all()
    clashes = conn.execute(sa.text(_SERIES_CLASH_SQL)).scalars().all()
    return [*unknown, *clashes]


def assert_catalogue_structure(conn) -> None:
    """Abort, naming each one, if a franchise type or a series name breaks
    the rules."""
    problems = catalogue_structure_problems(conn)
    if problems:
        raise RuntimeError(
            "A franchise's types must be among "
            + ", ".join(FRANCHISE_TYPES)
            + ", and no two series of one franchise may share a name. Fix these, "
            "then upgrade again - "
            + "; ".join(problems)
            + "."
        )


def upgrade() -> None:
    assert_catalogue_structure(op.get_bind())


def downgrade() -> None:
    pass
