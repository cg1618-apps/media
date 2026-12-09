"""
The Control Center check "Order steps beyond their total": every order step
whose episode / issue range ends beyond its media entry's known total.

The order editor and the server refuse such a range (order.step_range_problem),
but a Pull restores a step as it was backed up, and a media entry's total can
be lowered after the step was written - so a stored step can still get there.
A stored step out of range does not block other edits of that step; this
check is where it shows.

Read-only, logs nothing and changes nothing; each row carries what the SPA
needs to link to the order. A step whose media entry the viewer cannot see
(a gated type, a label the mode hides) is left out. A None viewer - not a
request - sees everything.
"""

from typing import Optional

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app import models
from app.services.domain.display_name import title_sort_key
from app.services.domain.order import _TOTAL_FIELDS, RANGE_UNITS
from app.services.rbac.enforcement import apply_media_visibility


def _model(media_type: str):
    # Imported here, as count_checks does: media_resolver imports app.models.
    from app.utils.media_resolver import MEDIA_TABLES

    return MEDIA_TABLES[media_type].model


def _number(value):
    number = float(value)
    return int(number) if number.is_integer() else number


def find_order_steps_beyond_total(db: Session, viewer: Optional[object]) -> dict:
    """
    `{count, steps: [{step_id, order_public_id, order_name, system_id,
    public_id, media_type, name, ep_start, ep_end, total, unit}]}`: every step
    with a range whose start or end passes its media entry's known total, by
    order name, then the step's position.
    """
    found = []
    for media_type, unit in RANGE_UNITS.items():
        model = _model(media_type)
        total = getattr(model, _TOTAL_FIELDS[media_type])
        query = (
            db.query(models.OrderItem, models.OrderList, models.Media, total)
            .join(models.OrderList, models.OrderList.system_id == models.OrderItem.list_id)
            .join(models.Media, models.Media.system_id == models.OrderItem.media_id)
            .join(model, model.system_id == models.Media.system_id)
            .filter(
                total.isnot(None),
                or_(models.OrderItem.ep_start > total, models.OrderItem.ep_end > total),
            )
        )
        for step, order, media, limit in apply_media_visibility(query, db, viewer):
            found.append((step, order, media, limit, unit))

    found.sort(key=lambda f: (title_sort_key(f[1].display_name), f[0].position or 0))
    rows = [
        {
            "step_id": str(step.system_id),
            "order_public_id": order.public_id,
            "order_name": order.display_name,
            "system_id": str(media.system_id),
            "public_id": media.public_id,
            "media_type": media.media_type,
            "name": media.display_name,
            "ep_start": None if step.ep_start is None else _number(step.ep_start),
            "ep_end": None if step.ep_end is None else _number(step.ep_end),
            "total": _number(limit),
            "unit": unit,
        }
        for step, order, media, limit, unit in found
    ]
    return {"count": len(rows), "steps": rows}
