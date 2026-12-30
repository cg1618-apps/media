"""
routers/game_note_section.py
The editor of 專屬系統 Unique Systems: the note sections one game defines for
itself. Definitions only - the rows are notes, and go through routers/note.py,
as does the page's own read of the sections (GET /api/notes/sections).

Every route needs manage.catalog, the read included: it is what the editor
opens on, removed fields and all.
"""

import uuid
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session

from app import models, schemas
from app.dependencies import get_db
from app.services.domain.game_note_sections import (
    CUSTOM_SECTION_OWNERS,
    SectionRefused,
    checked_fields,
    checked_title,
    delete_section,
    rows_of,
    sections_of_game,
)
from app.services.rbac.enforcement import require_visible_media
from app.services.rbac.resolver import Viewer, get_viewer, require_manage_catalog

router = APIRouter(
    prefix="/api/game-note-sections",
    tags=["Game Note Sections"],
    dependencies=[Depends(require_manage_catalog)],
)

GAME_NOT_FOUND = "Game not found."
SECTION_NOT_FOUND = "Section not found."


def _require_game(db: Session, viewer: Viewer, game_id) -> None:
    """404 for a missing or hidden game, 422 for another media type."""
    media_type = require_visible_media(
        db, viewer, game_id, GAME_NOT_FOUND, require_media_row=True
    )
    if media_type not in CUSTOM_SECTION_OWNERS:
        raise HTTPException(
            status_code=422,
            detail=f"Only a game has sections of its own, not '{media_type}'.",
        )


def _get_or_404(db: Session, viewer: Viewer, section_id) -> models.GameNoteSection:
    row = db.get(models.GameNoteSection, section_id)
    if row is None:
        raise HTTPException(status_code=404, detail=SECTION_NOT_FOUND)
    require_visible_media(db, viewer, row.game_id, SECTION_NOT_FOUND)
    return row


def _out(db: Session, row: models.GameNoteSection) -> schemas.GameNoteSectionResponse:
    out = schemas.GameNoteSectionResponse.model_validate(row)
    out.row_count = rows_of(db, row).count()
    return out


def _refused(exc: SectionRefused) -> HTTPException:
    return HTTPException(status_code=422, detail=str(exc))


@router.get("", response_model=List[schemas.GameNoteSectionResponse])
def list_sections(
    game_id: uuid.UUID = Query(...),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """One game's sections, in order, with their removed fields."""
    _require_game(db, viewer, game_id)
    return [_out(db, row) for row in sections_of_game(db, game_id)]


@router.post("", response_model=schemas.GameNoteSectionResponse, status_code=201)
def create_section(
    payload: schemas.GameNoteSectionCreate,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """A new section, after the game's others."""
    _require_game(db, viewer, payload.game_id)
    held = sections_of_game(db, payload.game_id)
    try:
        row = models.GameNoteSection(
            system_id=uuid.uuid4(),
            game_id=payload.game_id,
            title=checked_title(payload.title),
            fields=checked_fields(payload.fields),
            sort_index=max((s.sort_index for s in held), default=-1) + 1,
        )
    except SectionRefused as exc:
        raise _refused(exc)
    db.add(row)
    db.commit()
    db.refresh(row)
    return _out(db, row)


# Declared before "/{section_id}", which would take "reorder" for an id.
@router.patch("/reorder")
def reorder_sections(
    payload: schemas.GameNoteSectionReorder,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """Every section of one game, in its new order."""
    _require_game(db, viewer, payload.game_id)
    by_id = {s.system_id: s for s in sections_of_game(db, payload.game_id)}
    if sorted(payload.ordered_ids) != sorted(by_id):
        raise HTTPException(
            status_code=400,
            detail="ordered_ids must name each section of the game once.",
        )
    for position, section_id in enumerate(payload.ordered_ids):
        by_id[section_id].sort_index = position
    db.commit()
    return {"status": "success", "reordered": len(by_id)}


@router.patch("/{section_id}", response_model=schemas.GameNoteSectionResponse)
def update_section(
    section_id: uuid.UUID,
    payload: schemas.GameNoteSectionUpdate,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """Rename the section, or change its fields. No row is touched."""
    row = _get_or_404(db, viewer, section_id)
    try:
        if "title" in payload.model_fields_set:
            row.title = checked_title(payload.title)
        if payload.fields is not None:
            row.fields = checked_fields(payload.fields, row.fields)
    except SectionRefused as exc:
        db.rollback()
        raise _refused(exc)
    db.commit()
    db.refresh(row)
    return _out(db, row)


@router.delete("/{section_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_section(
    section_id: uuid.UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """The section, its rows and every account's values on them."""
    delete_section(db, _get_or_404(db, viewer, section_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
