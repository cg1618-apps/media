"""Drop hltb_missed_at: HowLongToBeat is no longer searched

The app no longer searches HowLongToBeat (its search now answers automated
clients with a challenge page), so nothing stamps or reads `hltb_missed_at`
on games and h_game. The three time columns and the HowLongToBeat reference
row stay, typed by hand.

Reversible: the downgrade adds the two columns back, empty. What they held
was only when a search last missed, which no code reads any more.

Revision ID: h1l2tbdrop3
Revises: m1e2fkimmed3
Create Date: 2026-12-10 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "h1l2tbdrop3"
down_revision: Union[str, Sequence[str], None] = "m1e2fkimmed3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("games", "h_game")


def upgrade() -> None:
    for table in TABLES:
        op.drop_column(table, "hltb_missed_at")


def downgrade() -> None:
    for table in TABLES:
        op.add_column(table, sa.Column("hltb_missed_at", sa.DateTime(), nullable=True))
