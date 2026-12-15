"""games and h_game gain note_section_marks, the Not needed marks on note sections

  games.note_section_marks, h_game.note_section_marks
          new, JSONB, nullable. Holds only the note sections marked Not
          needed - {"lore": "not_needed"} - and NULL for a game with none.
          Every existing row is NULL.

The column sits on each type's own table, as field_marks does, so Backup and
Pull carry it as one more column of the Game and H-Game tabs.

The downgrade drops both columns, and with them every Not needed mark. What it
loses is the marks, which this revision introduced, and nothing that existed
before it, so it is not marked irreversible.

Revision ID: n1s2notneed3
Revises: c1h2oitems3
Create Date: 2026-12-15 00:00:00.000000

"""

from typing import Sequence, Union

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "n1s2notneed3"
down_revision: Union[str, Sequence[str], None] = "c1h2oitems3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES = ("games", "h_game")


def upgrade() -> None:
    for table in TABLES:
        op.add_column(
            table,
            sa.Column(
                "note_section_marks", postgresql.JSONB(astext_type=sa.Text()), nullable=True
            ),
        )


def downgrade() -> None:
    for table in reversed(TABLES):
        op.drop_column(table, "note_section_marks")
