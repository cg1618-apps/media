"""
routers/note_section_marks.py
Which note sections of a game or h-game hold no rows.

The Modify page's Mark empty sections asks this, because the answer counts
every account's personal rows and a browser sees only its viewer's own. It
writes nothing: the page marks what is returned, and the media entry's Save
carries the marks (`not_needed_sections`,
app/services/domain/note_section_marks.py). The Control Center's list of
marked sections that still hold rows is
/api/data-control/check/not-needed-note-sections.
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.services.domain import note_section_marks as marks
from app.services.rbac.enforcement import entry_visible
from app.services.rbac.resolver import Viewer, require_manage_catalog
from app.utils.media_resolver import MEDIA_TABLES

router = APIRouter(prefix="/api/note-section-marks", tags=["Note Section Marks"])


@router.get(
    "/{media_type}/{entry_id}/empty",
    summary="List the note sections of a game that hold no rows",
)
def list_empty_sections(
    media_type: str,
    entry_id: UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_catalog),
):
    """
    Every section holding no rows - no catalogue row, no account's personal
    row, no quote or meme for the two external sections - marked or not. A
    type that takes no marks is a 400; an entry the viewer cannot read is a
    404, with the message a missing one gets (routers/credits.py's rule).
    """
    if media_type not in marks.MARKABLE_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Note sections are marked on games and h-games only, not {media_type}.",
        )
    entry = db.get(MEDIA_TABLES[media_type].model, entry_id)
    if entry is None or not entry_visible(db, viewer, media_type, entry_id):
        raise HTTPException(status_code=404, detail="Media entry not found.")
    return {"sections": marks.empty_sections(db, media_type, entry)}
