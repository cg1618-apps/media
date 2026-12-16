"""
Shared PATCH semantics for the free-form ``payload: dict = Body(...)`` handlers.

A PATCH body may only touch real, writable columns of the target row.
``hasattr``-based loops let ``system_id``, ``created_at``, relationship
attributes and SQLAlchemy internals through, so a typo'd or hostile key became
a column write. Protected keys are a 422; keys that are not columns at all
(relationship names, virtual fields a caller forgot to strip) are ignored, so
an older SPA bundle cannot break on a harmless extra key.
"""

import logging

from fastapi import HTTPException

from app.schemas.completed_at_field import coerce_completed_at
from app.schemas.release_date_field import coerce_release_date

logger = logging.getLogger(__name__)

# Server-owned columns no client may set through PATCH.
PROTECTED_COLUMNS = frozenset({"system_id", "id", "created_at", "updated_at"})

# Columns written under another name, skipped like a non-column key: the entry
# response carries them, so a body that sends back what it read must not write
# them unchecked. A game's Not needed note sections are written as
# `not_needed_sections` (marks_writer in services/domain/note_section_marks.py).
OTHER_KEY_COLUMNS = frozenset({"note_section_marks"})


def apply_column_patch(entry, payload: dict) -> None:
    """Sets ``payload`` keys on ``entry`` if they are writable columns.

    Raises 422 for protected columns; silently skips non-column keys.
    """
    columns = {c.name for c in entry.__table__.columns}
    protected = sorted(k for k in payload if k in PROTECTED_COLUMNS)
    if protected:
        raise HTTPException(
            status_code=422,
            detail=f"Field(s) cannot be set through PATCH: {', '.join(protected)}",
        )
    for key, value in payload.items():
        if key in columns and key not in OTHER_KEY_COLUMNS:
            setattr(entry, key, value)
        else:
            logger.debug("PATCH ignored non-column key %r on %s", key, type(entry).__name__)


# The list row's one date: when the row was finished. A date or an ISO
# date-time (app/schemas/completed_at_field.py), not a release date.
LIST_DATETIME_FIELDS = ("completed_at",)


def coerce_patch_dates(
    payload: dict,
    release_dates: tuple[str, ...] = (),
    datetimes: tuple[str, ...] = LIST_DATETIME_FIELDS,
) -> None:
    """
    Check the dates a schemaless body carries, as the write schemas check
    them, and store each as the schema would: a release date in its
    canonical form (coerce_release_date), a completed date parsed
    (coerce_completed_at). 422 for one that is not a date. Keys the body does not carry are not looked at.
    """
    for key in release_dates:
        if key not in payload:
            continue
        try:
            payload[key] = coerce_release_date(payload[key])
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"{key}: {exc}") from exc
    for key in datetimes:
        if key not in payload:
            continue
        try:
            payload[key] = coerce_completed_at(payload[key])
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=f"{key}: {exc}") from exc
