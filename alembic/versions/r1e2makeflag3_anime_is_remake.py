"""anime.original_or_remake becomes the boolean anime.is_remake

The column only ever said yes or no, and "Original" reads as "has no
adaptation source", which is a different question. is_remake is NOT NULL with
a server default of false, so the add fills every row with false; the rows
that said `Remake` are then set true and the text column is dropped.

Downgrade restores the text column, `Remake` where is_remake is true and
`Original` everywhere else, which is every value the text column allowed.

Revision ID: r1e2makeflag3
Revises: a1u2thorkeep3
Create Date: 2026-12-09 00:00:00.000000

"""

from typing import Sequence, Union

from alembic import op

revision: str = "r1e2makeflag3"
down_revision: Union[str, Sequence[str], None] = "a1u2thorkeep3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("ALTER TABLE anime ADD COLUMN is_remake BOOLEAN NOT NULL DEFAULT false")
    op.execute("UPDATE anime SET is_remake = true WHERE original_or_remake = 'Remake'")
    op.execute("ALTER TABLE anime DROP COLUMN original_or_remake")


def downgrade() -> None:
    op.execute(
        "ALTER TABLE anime ADD COLUMN original_or_remake VARCHAR "
        "NOT NULL DEFAULT 'Original'"
    )
    op.execute("UPDATE anime SET original_or_remake = 'Remake' WHERE is_remake")
    op.execute("ALTER TABLE anime DROP COLUMN is_remake")
