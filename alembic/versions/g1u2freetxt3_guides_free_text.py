"""Guides and Notes: names are free text, in two buckets

A `main` guide row (`media_source`, kind `guide`) cited a `Guide Source` value
by `option_id`. A guide's name is free text now, so each becomes an `other`
row holding that value as its `name`, its link and place kept. An entry that
already has an `other` guide of the same name keeps both when their links
differ, the moved one as `name (2)`; otherwise the two become one row, with
whichever link there is.

The stored form defaults of game and h-game move the same way, and every
`Guide Source` value is scoped to game and h-game, as the common option
category it now belongs to scopes its values.

The downgrade changes nothing: an `other` guide row is one the older code
reads and writes as it is, and nothing records which rows were `main`.

Revision ID: g1u2freetxt3
Revises: n1s2notneed3
Create Date: 2026-12-16 00:00:00.000000

"""

import json
import logging
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "g1u2freetxt3"
down_revision: Union[str, Sequence[str], None] = "n1s2notneed3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

logger = logging.getLogger(f"alembic.runtime.migration.{revision}")

CATEGORY = "Guide Source"
SCOPES = ("game", "h-game")
CONFIG_KEYS = ("form_defaults:game", "form_defaults:h-game")


def move_main_guides(bind) -> int:
    """Every `main` guide row as an `other` one named by its value. Returns
    how many there were.

    Split out, as the two below are, so a test can run the SHIPPED statements
    against its own session rather than restating them."""
    rows = bind.execute(
        sa.text(
            "SELECT s.system_id, s.media_id, s.url, o.value "
            "FROM media_source s JOIN system_option o ON o.system_id = s.option_id "
            "WHERE s.kind = 'guide' AND s.bucket = 'main' "
            "ORDER BY s.media_id, s.position, s.system_id"
        )
    ).all()
    for system_id, media_id, url, value in rows:
        taken = {
            name: (other_id, other_url)
            for name, other_id, other_url in bind.execute(
                sa.text(
                    "SELECT name, system_id, url FROM media_source "
                    "WHERE media_id = :media_id AND kind = 'guide' AND bucket = 'other'"
                ),
                {"media_id": media_id},
            )
        }
        name = value
        if name in taken:
            other_id, other_url = taken[name]
            if not url or not other_url or url == other_url:
                bind.execute(
                    sa.text("DELETE FROM media_source WHERE system_id = :id"),
                    {"id": system_id},
                )
                bind.execute(
                    sa.text("UPDATE media_source SET url = :url WHERE system_id = :id"),
                    {"url": other_url or url, "id": other_id},
                )
                continue
            n = 2
            while name in taken:
                name = f"{value} ({n})"
                n += 1
        bind.execute(
            sa.text(
                "UPDATE media_source SET bucket = 'other', name = :name, option_id = NULL "
                "WHERE system_id = :id"
            ),
            {"name": name, "id": system_id},
        )
    return len(rows)


def move_default_guides(bind) -> None:
    """The same, in the two types' stored form defaults, whose rows already
    carry the name. A value that is not the expected JSON is left alone."""
    for key in CONFIG_KEYS:
        stored = bind.execute(
            sa.text("SELECT config_value FROM system_configs WHERE config_key = :key"),
            {"key": key},
        ).scalar()
        try:
            value = json.loads(stored or "")
            rows = value["defaults"]["sources"]
            moved = [r for r in rows if r.get("kind") == "guide" and r.get("bucket") == "main"]
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if not moved:
            continue
        for row in moved:
            row["bucket"] = "other"
        bind.execute(
            sa.text("UPDATE system_configs SET config_value = :value WHERE config_key = :key"),
            {"value": json.dumps(value, ensure_ascii=False), "key": key},
        )


def scope_guide_values(bind) -> None:
    """Every Guide Source value offered on game and h-game, and nowhere else."""
    bind.execute(
        sa.text(
            "DELETE FROM system_option_scope WHERE option_id IN "
            "(SELECT system_id FROM system_option WHERE category = :category)"
        ),
        {"category": CATEGORY},
    )
    for scope in SCOPES:
        bind.execute(
            sa.text(
                "INSERT INTO system_option_scope (option_id, scope) "
                "SELECT system_id, :scope FROM system_option WHERE category = :category"
            ),
            {"scope": scope, "category": CATEGORY},
        )


def upgrade() -> None:
    bind = op.get_bind()
    moved = move_main_guides(bind)
    move_default_guides(bind)
    scope_guide_values(bind)
    logger.info("moved %d guide row(s) to free-text names", moved)


def downgrade() -> None:
    pass
