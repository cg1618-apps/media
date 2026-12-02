"""Games and h-games remember a HowLongToBeat search that found nothing

`hltb_missed_at` on games and h_game: when the HowLongToBeat search last
found no result that is this game. Set by the search on a miss and cleared
on a match; Fill skips an entry that has it, while a bulk Replace, the
Autofill button and Save & Replace retry. Nullable - every existing row
starts as never missed, so the first Fill after this revision asks once for
each game it selects. A naive timestamp in Taipei time, like the tables'
created_at and updated_at.

Reversible: the downgrade drops the two columns. What they held is when a
search missed, which the code before this revision kept in memory instead.

Revision ID: h1l2tbmissed3
Revises: n1a2meless3
Create Date: 2026-12-02 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "h1l2tbmissed3"
down_revision: Union[str, Sequence[str], None] = "n1a2meless3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("games", "h_game")


def upgrade() -> None:
    for table in TABLES:
        op.add_column(table, sa.Column("hltb_missed_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    for table in TABLES:
        op.drop_column(table, "hltb_missed_at")
