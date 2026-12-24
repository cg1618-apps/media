"""note: 武器&裝備 Weapons & Gear splits into 裝備 Gear, 武器 Weapons and 飾品 Accessories

A `weapons_and_gear` row whose type is one of GEAR_KINDS becomes an
`equipment` row and every other one a `weapons` row; `accessories` starts
empty. A viewer's marks hang off the row's id and follow it. `Weapon & Gear Type`
option values become `Weapon Type` ones. A game that marked the old section
Not needed has all three marked.

Downgrade puts the three back in one section, so which of them a row was in
is lost.

Revision ID: w1e2apgear3
Revises: g1u2freetxt3
Create Date: 2026-12-24 00:00:00.000000

"""

import logging
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "w1e2apgear3"
down_revision: Union[str, Sequence[str], None] = "g1u2freetxt3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

logger = logging.getLogger("alembic.runtime.migration")

MARK_TABLES = ("games", "h_game")

# The types stored in the old section that are worn, as the owner sorted them.
GEAR_KINDS = ("服裝", "面具", "鞋子", "手套", "頭飾", "護臂")


def split_rows(bind) -> tuple[int, int]:
    """File every old row; returns how many became gear, and weapons."""
    gear = bind.execute(
        sa.text(
            "UPDATE note SET section = 'equipment' "
            "WHERE section = 'weapons_and_gear' AND btrim(kind) = ANY(:kinds)"
        ),
        {"kinds": list(GEAR_KINDS)},
    ).rowcount
    weapons = bind.execute(
        sa.text("UPDATE note SET section = 'weapons' WHERE section = 'weapons_and_gear'")
    ).rowcount
    return gear, weapons


def split_options(bind) -> None:
    bind.execute(
        sa.text(
            "UPDATE system_option SET category = 'Weapon Type' "
            "WHERE category = 'Weapon & Gear Type'"
        )
    )


def split_marks(bind) -> None:
    """A Not needed mark on the old section becomes one on each new section."""
    for table in MARK_TABLES:
        bind.execute(
            sa.text(
                f"UPDATE {table} SET note_section_marks = "
                "(note_section_marks - 'weapons_and_gear') || jsonb_build_object("
                "'equipment', note_section_marks -> 'weapons_and_gear', "
                "'weapons', note_section_marks -> 'weapons_and_gear', "
                "'accessories', note_section_marks -> 'weapons_and_gear') "
                "WHERE jsonb_exists(note_section_marks, 'weapons_and_gear')"
            )
        )


def join_rows(bind) -> None:
    bind.execute(
        sa.text(
            "UPDATE note SET section = 'weapons_and_gear' "
            "WHERE section IN ('equipment', 'weapons', 'accessories')"
        )
    )


def join_options(bind) -> None:
    """One category again; a value two of them hold is kept once."""
    bind.execute(
        sa.text(
            "DELETE FROM system_option a USING system_option b "
            "WHERE a.category IN ('Gear Type', 'Weapon Type', 'Accessory Type') "
            "AND b.category IN ('Gear Type', 'Weapon Type', 'Accessory Type') "
            "AND lower(btrim(a.value)) = lower(btrim(b.value)) "
            "AND a.category < b.category"
        )
    )
    bind.execute(
        sa.text(
            "UPDATE system_option SET category = 'Weapon & Gear Type' "
            "WHERE category IN ('Gear Type', 'Weapon Type', 'Accessory Type')"
        )
    )


def join_marks(bind) -> None:
    """The one section is Not needed only where all three were."""
    for table in MARK_TABLES:
        bind.execute(
            sa.text(
                f"UPDATE {table} SET note_section_marks = NULLIF("
                "(note_section_marks - 'equipment' - 'weapons' - 'accessories') || "
                "CASE WHEN jsonb_exists_all(note_section_marks, "
                "ARRAY['equipment', 'weapons', 'accessories']) "
                "THEN jsonb_build_object('weapons_and_gear', 'not_needed') "
                "ELSE '{}'::jsonb END, '{}'::jsonb) "
                "WHERE jsonb_exists_any(note_section_marks, "
                "ARRAY['equipment', 'weapons', 'accessories'])"
            )
        )


def upgrade() -> None:
    bind = op.get_bind()
    gear, weapons = split_rows(bind)
    split_options(bind)
    split_marks(bind)
    logger.info("weapons_and_gear: %d row(s) to equipment, %d to weapons", gear, weapons)


def downgrade() -> None:
    bind = op.get_bind()
    join_rows(bind)
    join_options(bind)
    join_marks(bind)
