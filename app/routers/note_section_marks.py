"""
routers/note_section_marks.py
A game's or h-game's note sections marked Not needed.

The marks live on the media entry (`note_section_marks`) and ride on its
response, which is how the detail page reads them; these routes are how the
Modify page writes them. PUT replaces the set; POST .../mark-empty marks every
section that holds no rows, decided here over every row. The Control Center's
list of marked sections that still hold rows is
/api/data-control/check/not-needed-note-sections.
"""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.services.domain import note_section_marks as marks
from app.services.rbac.enforcement import entry_visible
from app.services.rbac.resolver import Viewer, require_manage_catalog
from app.utils.media_resolver import MEDIA_TABLES

router = APIRouter(prefix="/api/note-section-marks", tags=["Note Section Marks"])


class MarksBody(BaseModel):
    sections: List[str] = []


def _resolve_entry(db: Session, media_type: str, entry_id: UUID, viewer):
    """A type that takes no marks is a 400; an entry the viewer cannot read is
    a 404, with the message a missing one gets (routers/credits.py's rule)."""
    if media_type not in marks.MARKABLE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Note sections are marked on games and h-games only, not {media_type}.",
        )
    entry = db.get(MEDIA_TABLES[media_type].model, entry_id)
    if entry is None or not entry_visible(db, viewer, media_type, entry_id):
        raise HTTPException(status_code=404, detail="Media entry not found.")
    return entry


@router.put("/{media_type}/{entry_id}", summary="Replace a game's Not needed note sections")
def put_marks(
    media_type: str,
    entry_id: UUID,
    body: MarksBody,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_catalog),
):
    """
    The whole set: a section left out is unmarked. A section the type's
    detail page does not show refuses the request (422). A section holding
    rows may be marked; the Control Center's check lists it.
    """
    entry = _resolve_entry(db, media_type, entry_id, viewer)
    try:
        marks.set_marks(media_type, entry, body.sections)
    except marks.UnknownNoteSection as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    db.commit()
    return {"note_section_marks": entry.note_section_marks}


@router.post(
    "/{media_type}/{entry_id}/mark-empty",
    summary="Mark every empty note section of a game Not needed",
)
def mark_empty(
    media_type: str,
    entry_id: UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_catalog),
):
    """
    Marks every section holding no rows - no catalogue row, no account's
    personal row, no quote or meme for the two external sections - beside the
    marks already there. `marked` lists the sections it newly marked.
    """
    entry = _resolve_entry(db, media_type, entry_id, viewer)
    added = marks.mark_empty_sections(db, media_type, entry)
    db.commit()
    return {"note_section_marks": entry.note_section_marks, "marked": added}
