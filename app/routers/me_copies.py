"""
routers/me_copies.py
The caller's own copies of one game or h-game.

A copy is a purchase record: which storefront the caller owns the game on,
what it paid and when. It belongs to the account that saves it, so it is
written behind `self.list`, as the rest of the tracker is - not behind the
`manage.catalog` the entry endpoints' nested `copies` field sits under. The
detail page's My tracker card saves through here.

The list is read and written whole, with the same reconciliation and checks
as the entry form's `copies` payload (services/domain/game_copies.py): a row
with a system_id updates the caller's row of that id, a row without one is
inserted, a row the list omits is deleted, and [] clears. Only the caller's
rows are ever read, matched or deleted; no route takes a user id.

Writes follow reads: a media entry the caller's GET would answer 404 for is a
404 here too, as is a media entry of any type that keeps no copies.
"""

from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app import models
from app.dependencies import get_db
from app.registry import MEDIA_REGISTRY
from app.schemas.game import GameCopyIO
from app.services.domain.game_copies import COPY_OWNER_TYPES, write_game_copies
from app.services.rbac.enforcement import entry_visible
from app.services.rbac.permissions import PERM_SELF_LIST
from app.services.rbac.resolver import Viewer, require_permission

router = APIRouter(
    prefix="/api/me",
    tags=["My Copies"],
    # Router-level, as in me_list.py: every route here is the caller's own.
    # 401, never 403 - and the admin, whose root flag never passes a self.*
    # permission, is refused too: it keeps no personal data.
    dependencies=[Depends(require_permission(PERM_SELF_LIST))],
)

NOT_FOUND = "Entry not found"


class CopiesWrite(BaseModel):
    """{copies: [...]}. The key is required; [] clears."""

    model_config = ConfigDict(extra="forbid")

    copies: List[GameCopyIO]


class CopiesRead(BaseModel):
    media_id: UUID
    copies: List[GameCopyIO]


def _game_or_404(db: Session, viewer: Viewer, media_id: UUID):
    """
    The game or h-game detail row, if this viewer may reach it. Every other
    case - no such media entry, another media type, a media entry the viewer
    cannot see - is the same 404, so the answer confirms nothing.
    """
    media = db.get(models.Media, media_id)
    if (
        media is None
        or media.media_type not in COPY_OWNER_TYPES
        or not entry_visible(db, viewer, media.media_type, media.system_id)
    ):
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    spec = next(s for s in MEDIA_REGISTRY.values() if s.owner_type == media.media_type)
    entry = db.get(spec.model, media.system_id)
    if entry is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return entry


def _caller_id(viewer: Viewer) -> UUID:
    """A guard, as in me_list.py: a permission held by no account."""
    if viewer.user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials or insufficient permissions",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return viewer.user_id


def _read(db: Session, user_id: UUID, entry) -> CopiesRead:
    rows = (
        db.query(models.GameCopy)
        .filter(
            models.GameCopy.game_id == entry.system_id,
            models.GameCopy.user_id == user_id,
        )
        .order_by(models.GameCopy.position, models.GameCopy.created_at)
        .all()
    )
    return CopiesRead(
        media_id=entry.system_id,
        copies=[GameCopyIO.model_validate(r) for r in rows],
    )


@router.get(
    "/copies/{media_id}", response_model=CopiesRead, summary="Read My Game Copies"
)
def read_my_copies(
    media_id: UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_permission(PERM_SELF_LIST)),
):
    """The caller's copies of one game or h-game, in position order."""
    entry = _game_or_404(db, viewer, media_id)
    return _read(db, _caller_id(viewer), entry)


@router.put(
    "/copies/{media_id}", response_model=CopiesRead, summary="Write My Game Copies"
)
def write_my_copies(
    media_id: UUID,
    payload: CopiesWrite,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_permission(PERM_SELF_LIST)),
):
    """
    Replace the caller's copies of one game or h-game with the list sent.

    422 for a storefront, ownership, format, acquisition or currency off its
    list (when the row is new or the value changed), and for an acquired date
    that is not YYYY, YYYY-MM or YYYY-MM-DD. Nothing is written on a refusal.
    """
    entry = _game_or_404(db, viewer, media_id)
    user_id = _caller_id(viewer)
    try:
        write_game_copies(db, entry, payload.copies, viewer)
    except HTTPException:
        db.rollback()
        raise
    db.commit()
    return _read(db, user_id, entry)
