"""collection: alone_reviewed_franchise_id

Single-Entry Groups lists every collection holding exactly one franchise.
Some are single on purpose, so a collection can be marked reviewed: the
column holds the id of the lone franchise that was reviewed, and the
collection is listed again as soon as its lone franchise is a different one.

A plain uuid with no foreign key, like franchise and series
`alone_reviewed_media_id`: a stale id simply matches nothing, and the
collection is listed again.

Revision ID: c1o2lonefr3
Revises: c1o2igdblink3
Create Date: 2026-12-08 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "c1o2lonefr3"
down_revision: Union[str, Sequence[str], None] = "c1o2igdblink3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "collection",
        sa.Column("alone_reviewed_franchise_id", postgresql.UUID(as_uuid=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("collection", "alone_reviewed_franchise_id")
