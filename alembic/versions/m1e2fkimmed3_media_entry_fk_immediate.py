"""The twelve media entry FKs onto media are checked at each statement

fk_<table>_media pairs a media entry row with its `media` row on
(system_id, media_type). media_sync inserts the `media` row first, so nothing
needs the check held until COMMIT. ALTER CONSTRAINT changes only the timing:
no constraint is dropped and no row is rechecked.

Downgrade restores DEFERRABLE INITIALLY DEFERRED on all twelve.

Revision ID: m1e2fkimmed3
Revises: r1e2makeflag3
Create Date: 2026-12-10 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

revision: str = "m1e2fkimmed3"
down_revision: Union[str, Sequence[str], None] = "r1e2makeflag3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Written out rather than read from the registry: a revision must keep
# meaning what it meant when it was written.
ENTRY_TABLES = (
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
    "hentai",
    "h_game",
)


def upgrade() -> None:
    for table in ENTRY_TABLES:
        op.execute(
            f"ALTER TABLE {table} ALTER CONSTRAINT fk_{table}_media NOT DEFERRABLE"
        )


def downgrade() -> None:
    for table in ENTRY_TABLES:
        op.execute(
            f"ALTER TABLE {table} ALTER CONSTRAINT fk_{table}_media "
            "DEFERRABLE INITIALLY DEFERRED"
        )
