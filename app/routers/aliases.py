"""
routers/aliases.py
The Alias Review page: the pending source values, the nav badge's count, and
the three actions - map, new option, block - each with a `preview` that
returns what it would change for the confirm dialog without writing.

Every route asks manage.options, the key of the Note pages (System Options,
Alias Conversion) that held by the admin and the super role alike. The rules
are docs/systems/aliases.md; the work is app/services/domain/alias_review.py.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.schemas.alias_review import (
    BlockedAlias,
    BlockRequest,
    MapRequest,
    NewOptionRequest,
    PendingCount,
    PendingValue,
    ReviewResult,
    UnblockRequest,
    UnblockResult,
)
from app.services.domain import alias_review
from app.services.domain.alias_review import AliasReviewError
from app.services.rbac.resolver import Viewer, require_manage_options

router = APIRouter(prefix="/api/aliases", tags=["Alias Review"])


def _run(db: Session, action, preview: bool):
    """
    Run one action: a refusal is a 422 naming its reason, and anything else
    is committed unless it is a preview. Every refusal is raised before the
    action writes, and a preview writes nothing, so neither has anything to
    roll back.
    """
    try:
        result = action()
    except AliasReviewError as e:
        raise HTTPException(status_code=422, detail=str(e))
    if not preview:
        db.commit()
    return result


@router.get("/pending", response_model=list[PendingValue], summary="Pending source values")
def list_pending(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_options),
):
    return alias_review.pending_groups(db)


@router.get("/pending/count", response_model=PendingCount, summary="Pending value count")
def count_pending(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_options),
):
    return {"count": alias_review.pending_count(db)}


@router.get("/blocked", response_model=list[BlockedAlias], summary="Blocked source values")
def list_blocked(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_options),
):
    return alias_review.blocked_rows(db)


@router.post("/map", response_model=ReviewResult, summary="Map a value to options")
def map_value(
    payload: MapRequest,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_options),
):
    return _run(
        db,
        lambda: alias_review.map_value(
            db,
            payload.source,
            payload.kind,
            payload.value,
            payload.option_ids,
            payload.media_types,
            preview=payload.preview,
        ),
        payload.preview,
    )


@router.post("/new-option", response_model=ReviewResult, summary="Map a value to a new option")
def new_option(
    payload: NewOptionRequest,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_options),
):
    return _run(
        db,
        lambda: alias_review.new_option(
            db,
            payload.source,
            payload.kind,
            payload.value,
            payload.category,
            payload.option_value,
            payload.media_types,
            preview=payload.preview,
        ),
        payload.preview,
    )


@router.post("/block", response_model=ReviewResult, summary="Block a value on some types")
def block_value(
    payload: BlockRequest,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_options),
):
    return _run(
        db,
        lambda: alias_review.block_value(
            db, payload.source, payload.value, payload.media_types, preview=payload.preview
        ),
        payload.preview,
    )


@router.post("/unblock", response_model=UnblockResult, summary="Unblock a value on some types")
def unblock_value(
    payload: UnblockRequest,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_options),
):
    return _run(
        db,
        lambda: alias_review.unblock_value(
            db, payload.source, payload.value, payload.media_types
        ),
        False,
    )
