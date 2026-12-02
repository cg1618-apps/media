"""
routers/series.py
Handles all operations for Series (the intermediate V2 database entity).
Includes public lookups with multi-language search, franchise filtering,
and secure administrative CRUD lifecycle.
"""

import logging
import uuid
from typing import List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app import models, schemas
from app.dependencies import get_db
from app.routers._patching import apply_column_patch
from app.services.domain import resolve_series_parent_hierarchy
from app.services.domain.content_labels import attach_group_content_labels
from app.services.domain.group_counts import attach_entry_counts
from app.services.domain.peer_relation import SERIES_RELATIONS
from app.services.domain.record_merge import merge_group_request
from app.services.domain.user_rating import attach_ratings
from app.services.rbac.enforcement import apply_series_visibility, series_visible
from app.services.rbac.resolver import Viewer, get_viewer, require_manage_catalog
from app.utils.data_control_utils import log_deleted_record
from app.utils.entity_ref import find_entity

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/series", tags=["Series Management"])


# ==========================================
# PUBLIC READ OPERATIONS (Unprotected)
# ==========================================


@router.get("/", response_model=List[schemas.SeriesResponse], summary="Get All Series")
def get_all_series(
    franchise_id: Optional[str] = None,
    search_query: Optional[str] = None,
    limit: int = Query(default=500, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Retrieves Series from the database.
    - If 'franchise_id' is provided, filters strictly to that parent franchise.
    - If 'search_query' is provided, searches across EN, CN, and Alt names.
    Used by the frontend to populate autocomplete search and form dropdowns.

    A series carrying a label this session's mode lacks is absent, and so is
    one under a franchise or collection that does.
    """
    query = apply_series_visibility(db.query(models.Series), db, viewer)

    if franchise_id:
        query = query.filter(models.Series.franchise_id == franchise_id)

    if search_query:
        search_term = f"%{search_query}%"
        query = query.filter(
            or_(
                models.Series.series_name_en.ilike(search_term),
                models.Series.series_name_cn.ilike(search_term),
                models.Series.series_name_alt.ilike(search_term),
            )
        )

    rows = (
        query.order_by(models.Series.series_name_en).limit(limit).offset(offset).all()
    )
    attach_entry_counts(db, rows, models.Media.series_id, viewer)
    attach_group_content_labels(db, "series", rows)
    attach_ratings(db, "series", rows, viewer.user_id)
    SERIES_RELATIONS.attach_has_relations(db, viewer, "series", rows)
    return rows


@router.get(
    "/{system_id}",
    response_model=schemas.SeriesResponse,
    summary="Get Series by ID",
)
def get_series_by_id(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """Retrieves a single series by its public_id or its UUID."""
    db_series = find_entity(db, models.Series, system_id)
    # Same message either way: a hidden series must be indistinguishable
    # from one that was never there.
    if not db_series or not series_visible(db, viewer, db_series.system_id):
        raise HTTPException(status_code=404, detail="Series not found.")
    attach_group_content_labels(db, "series", db_series)
    attach_ratings(db, "series", db_series, viewer.user_id)
    SERIES_RELATIONS.attach_has_relations(db, viewer, "series", db_series)
    return db_series


# ==========================================
# RELATED SERIES
# ==========================================
# The franchise's related routes, on series. A relation is mutual, and each
# side carries its own remark. Both routes read through the series label
# rule: the series asked about must be visible (404 otherwise), and the
# related series the viewer may not see are simply left out. A relation is
# not a connection, so it reveals nobody.


def _visible_series_or_404(db: Session, viewer, system_id: str) -> models.Series:
    series = find_entity(db, models.Series, system_id)
    if series is None or not series_visible(db, viewer, series.system_id):
        raise HTTPException(status_code=404, detail="Series not found.")
    return series


@router.get(
    "/{system_id}/related",
    response_model=List[schemas.PeerRelationRef],
    summary="Series Related to This One",
)
def get_related_series(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """The visible related series, ordered by name, each with the remark this
    series' side gives the relation."""
    series = _visible_series_or_404(db, viewer, system_id)
    return SERIES_RELATIONS.related_of(db, viewer, ("series", series.system_id))


@router.put(
    "/{system_id}/related",
    response_model=List[schemas.PeerRelationRef],
    summary="Replace the Series Related to This One",
)
def put_related_series(
    system_id: str,
    payload: schemas.PeerRelationsReplace,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Whole-list replace of this side. Every id must be a visible series other
    than this one (422 otherwise). A new relation appears on the other
    series' page too, with no remark there; a removed one leaves both pages.
    An item's `also_related_to` relates it to other series on the list as
    well, both ways, with no remark. Relations to series the writer cannot
    see are kept.
    """
    series = _visible_series_or_404(db, admin, system_id)
    SERIES_RELATIONS.replace_from_payload(
        db, admin, ("series", series.system_id), payload.relations
    )
    db.commit()
    return SERIES_RELATIONS.related_of(db, admin, ("series", series.system_id))


# ==========================================
# PROTECTED WRITE OPERATIONS (Admin Only)
# ==========================================


@router.post(
    "/", response_model=schemas.SeriesResponse, status_code=201, summary="Create Series"
)
def create_series(
    series_in: schemas.SeriesCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Creates a new Series.
    Smartly resolves or auto-creates its parent Franchise if missing.
    """
    payload = series_in.model_dump()
    new_series = models.Series(**payload)
    new_series.system_id = uuid.uuid4()

    new_series.franchise_id = resolve_series_parent_hierarchy(
        db, new_series.franchise_id, new_series.names_dict
    )

    db.add(new_series)
    db.commit()
    db.refresh(new_series)

    attach_ratings(db, "series", new_series, viewer.user_id)

    return new_series


@router.put(
    "/{system_id}", response_model=schemas.SeriesResponse, summary="Update Series"
)
def update_series(
    system_id: str,
    series_in: schemas.SeriesUpdate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """Fully updates a Series' metadata and smartly resolves hierarchy changes."""
    db_series = (
        db.query(models.Series).filter(models.Series.system_id == system_id).first()
    )
    if not db_series or not series_visible(db, viewer, db_series.system_id):
        raise HTTPException(status_code=404, detail="Series not found.")

    update_data = series_in.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(db_series, key, value)

    db_series.franchise_id = resolve_series_parent_hierarchy(
        db, db_series.franchise_id, db_series.names_dict
    )

    db.commit()
    db.refresh(db_series)

    attach_group_content_labels(db, "series", db_series)

    attach_ratings(db, "series", db_series, viewer.user_id)

    return db_series


@router.patch(
    "/{system_id}", response_model=schemas.SeriesResponse, summary="Patch Series"
)
def patch_series(
    system_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """Partially updates a Series."""
    db_series = (
        db.query(models.Series).filter(models.Series.system_id == system_id).first()
    )
    if not db_series or not series_visible(db, viewer, db_series.system_id):
        raise HTTPException(status_code=404, detail="Series not found.")

    # A PATCH body is not validated, so franchise_id arrives as a string, and
    # the resolver reads a string as a franchise NAME: an id would match no
    # name and create a franchise called after it. Parse it first, as the
    # entry routers do (_factory._apply_owned_links), and resolve only when
    # the body names a franchise, so a PATCH that does not touch it never
    # creates one.
    names_franchise = "franchise_id" in payload
    if isinstance(payload.get("franchise_id"), str):
        try:
            payload["franchise_id"] = uuid.UUID(payload["franchise_id"])
        except ValueError:
            pass

    apply_column_patch(db_series, payload)

    if names_franchise:
        db_series.franchise_id = resolve_series_parent_hierarchy(
            db, db_series.franchise_id, db_series.names_dict
        )

    db.commit()
    db.refresh(db_series)

    attach_group_content_labels(db, "series", db_series)

    attach_ratings(db, "series", db_series, viewer.user_id)

    return db_series


@router.delete("/{system_id}", summary="Delete Series")
def delete_series(
    system_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Permanently deletes a Series.
    Note: Anime entries linked to this Series will simply have their
    series_id set to NULL due to the V2 PostgreSQL ON DELETE SET NULL constraint.
    """
    db_series = (
        db.query(models.Series).filter(models.Series.system_id == system_id).first()
    )
    if not db_series or not series_visible(db, admin, db_series.system_id):
        raise HTTPException(status_code=404, detail="Series not found")

    log_deleted_record(db, db_series, "Series")

    # fk_plan_next_series cascades the series' plan rows away.
    db.delete(db_series)
    db.commit()

    return {"status": "success", "message": "Series deleted successfully."}


@router.post("/{system_id}/merge", summary="Merge Another Series Into This One")
def merge_series(
    system_id: str,
    payload: schemas.MergeRequest,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Merge `source_id` into this series and delete it: the fix for a
    duplicate. What moves, and what is refused, is
    app/services/domain/record_merge.py (merge_groups).
    """
    return merge_group_request(db, admin, "series", system_id, payload.source_id)
