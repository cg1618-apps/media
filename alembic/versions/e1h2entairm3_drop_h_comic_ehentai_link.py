"""Drop h_comic.ehentai_link

E-Hentai is no longer a source: nothing fetches from it, and the h-comic form
no longer offers the link. The column goes with its values; they are not
moved anywhere.

Revision ID: e1h2entairm3
Revises: a1l2iascase3
Create Date: 2026-12-01 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

revision: str = "e1h2entairm3"
down_revision: Union[str, Sequence[str], None] = "a1l2iascase3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The dropped links are gone; a downgrade could restore the column but not
# what it held.
irreversible = True


def upgrade() -> None:
    op.drop_column("h_comic", "ehentai_link")


def downgrade() -> None:
    # See `irreversible` above: the column comes back, its data does not.
    op.add_column("h_comic", sa.Column("ehentai_link", sa.String(), nullable=True))
