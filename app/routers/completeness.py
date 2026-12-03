"""
routers/completeness.py
One media entry's data completeness tier, and its Does not exist marks.

The tier and the field tables live in app/services/domain/completeness.py;
these routes are how the edit form reads them, so the browser keeps no copy
of the tables. GET is the stored media entry; POST .../preview is what the
form would save; PUT .../marks replaces the marks. The Control Center's list
of media entries short of a tier is /api/data-control/check/short-of-tier.
"""

from typing import Any, Dict, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.services.domain import completeness
from app.services.rbac.enforcement import entry_visible
from app.services.rbac.resolver import Viewer, require_manage_catalog
from app.utils.media_resolver import MEDIA_TABLES

router = APIRouter(prefix="/api/completeness", tags=["Completeness"])


class PreviewBody(BaseModel):
    # The form's values, keyed as the field table keys them. A key left out
    # keeps the stored value.
    values: Dict[str, Any] = {}
    # The fields the form has marked Does not exist.
    marks: List[str] = []


class MarksBody(BaseModel):
    fields: List[str] = []


def _resolve_entry(db: Session, media_type: str, entry_id: UUID, viewer):
    """An unknown type is a 400; an entry the viewer cannot read is a 404,
    with the message a missing one gets (routers/credits.py's rule)."""
    if media_type not in MEDIA_TABLES:
        raise HTTPException(status_code=400, detail=f"Unknown media type: {media_type}")
    entry = db.get(MEDIA_TABLES[media_type].model, entry_id)
    if entry is None or not entry_visible(db, viewer, media_type, entry_id):
        raise HTTPException(status_code=404, detail="Media entry not found.")
    return entry


@router.get("/{media_type}/{entry_id}", summary="A media entry's completeness tier")
def get_completeness(
    media_type: str,
    entry_id: UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_catalog),
):
    entry = _resolve_entry(db, media_type, entry_id, viewer)
    return completeness.entry_completeness(db, media_type, entry).as_dict()


@router.post(
    "/{media_type}/{entry_id}/preview",
    summary="The tier a media entry would reach on Save",
)
def preview_completeness(
    media_type: str,
    entry_id: UUID,
    body: PreviewBody,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_catalog),
):
    entry = _resolve_entry(db, media_type, entry_id, viewer)
    try:
        marks = completeness.checked_marks(media_type, body.marks)
    except completeness.UnknownMarkField as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return completeness.preview_completeness(
        db, media_type, entry, body.values, marks
    ).as_dict()


@router.put("/{media_type}/{entry_id}/marks", summary="Replace a media entry's marks")
def put_marks(
    media_type: str,
    entry_id: UUID,
    body: MarksBody,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_catalog),
):
    """
    The whole set, as the form holds it: a field left out is unmarked. A
    field that holds a value is not marked - a value clears its mark - and a
    field the type's table does not have refuses the request (422).
    """
    entry = _resolve_entry(db, media_type, entry_id, viewer)
    try:
        result = completeness.set_marks(db, media_type, entry, body.fields)
    except completeness.UnknownMarkField as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    db.commit()
    return result.as_dict()
