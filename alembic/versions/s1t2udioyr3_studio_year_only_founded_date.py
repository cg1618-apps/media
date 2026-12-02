"""A studio founded on MAL's YYYY-01-01 is founded in YYYY

MAL's producer record carries `established` as a full timestamp even when MAL
knows only the year, which it pads to January 1st. The studio autofill now
stores such a date as the year alone; this converts the dates it already
stored the old way. Every studio.founded_date equal to 'YYYY-01-01' becomes
'YYYY'. A studio really founded on a January 1st loses its day - the same
reading the autofill makes, since nothing tells the two apart.

Reversible: the downgrade is a no-op. A year-only founded_date is valid to
the code before this revision (ck_studio_founded_date accepts YYYY), and
which rows were padded is not recorded, so nothing is put back.

Revision ID: s1t2udioyr3
Revises: e1h2entairm3
Create Date: 2026-12-01 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

revision: str = "s1t2udioyr3"
down_revision: Union[str, Sequence[str], None] = "e1h2entairm3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

YEAR_ONLY = r"""
    UPDATE studio
    SET founded_date = substr(founded_date, 1, 4)
    WHERE founded_date ~ '^\d{4}-01-01$'
"""


def upgrade() -> None:
    op.execute(YEAR_ONLY)


def downgrade() -> None:
    # See the docstring: a YYYY value is valid to the older code.
    pass
