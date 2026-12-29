"""note: the lists of a 配裝&流派 build become type / name / remark

`fields` of a `builds_and_styles` row: an armor piece's `body_part` becomes
`type`, `special` becomes `remark`, a weapon's `range_type` and an item's
`amount` go, and `items` becomes `consumables`. A list row left with nothing
in it goes too.

Downgrade puts the old keys back; a build's style, accessories, talents, and
the remarks of its consumables and skills are lost.

Revision ID: b1l2oadout3
Revises: w1e2apgear3
Create Date: 2026-12-29 00:00:00.000000

"""

import json
import logging
from typing import Callable, Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "b1l2oadout3"
down_revision: Union[str, Sequence[str], None] = "w1e2apgear3"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

logger = logging.getLogger("alembic.runtime.migration")

# {old list: (new list, {old key: new key, or None to drop it})}
FORWARD = {
    "armor": ("armor", {"body_part": "type", "special": "remark"}),
    "weapons": ("weapons", {"range_type": None, "special": "remark"}),
    "items": ("consumables", {"amount": None}),
}
BACKWARD = {
    "armor": ("armor", {"type": "body_part", "remark": "special"}),
    "weapons": ("weapons", {"remark": "special"}),
    "consumables": ("items", {"remark": None}),
    "skills": ("skills", {"remark": None}),
    "accessories": (None, {}),
    "talents": (None, {}),
}


def _rekeyed(fields: dict, spec: dict) -> dict:
    out = {}
    for key, value in fields.items():
        target, keys = spec.get(key, (key, None))
        if target is None:
            continue
        if keys is None or not isinstance(value, list):
            out[target] = value
            continue
        rows = [
            {keys.get(k, k): v for k, v in row.items() if keys.get(k, k)}
            for row in value
        ]
        rows = [row for row in rows if any(row.values())]
        if rows:
            out[target] = rows
    return out


def new_fields(fields: dict) -> dict:
    return _rekeyed(fields, FORWARD)


def old_fields(fields: dict) -> dict:
    return _rekeyed(fields, BACKWARD)


def convert(bind, rekey: Callable[[dict], dict]) -> int:
    """Rewrite every build's `fields`; returns how many changed."""
    rows = bind.execute(
        sa.text(
            "SELECT system_id, fields FROM note WHERE section = 'builds_and_styles' "
            "AND jsonb_typeof(fields) = 'object'"
        )
    ).all()
    changed = 0
    for system_id, fields in rows:
        rekeyed = rekey(fields)
        if rekeyed == fields:
            continue
        bind.execute(
            sa.text(
                "UPDATE note SET fields = CAST(:fields AS jsonb) WHERE system_id = :id"
            ),
            {"fields": json.dumps(rekeyed) if rekeyed else None, "id": system_id},
        )
        changed += 1
    return changed


def restore(bind) -> None:
    convert(bind, old_fields)
    bind.execute(
        sa.text("UPDATE note SET kind = NULL WHERE section = 'builds_and_styles'")
    )


def upgrade() -> None:
    changed = convert(op.get_bind(), new_fields)
    logger.info("builds_and_styles: %d build(s) converted", changed)


def downgrade() -> None:
    restore(op.get_bind())
