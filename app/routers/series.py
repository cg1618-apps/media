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
from app.database import get_taipei_now
from app.dependencies import get_db
from app.routers._group_save import group_save_body, write_group_extras
from app.routers._patching import apply_column_patch
from app.schemas.duplicates import GroupNameMatch, NameMatchRequest
from app.schemas.record_save import GroupSaveExtras, take_extras
from app.services.domain.built_in_orders import sync_built_in_orders
from app.services.domain.content_labels import attach_group_content_labels
from app.services.domain.display_name import group_nameless_message, has_a_name_after_write
from app.services.domain.duplicates import find_group_name_matches
from app.services.domain.group_counts import attach_entry_counts
from app.services.domain.group_delete import delete_group_request
from app.services.domain.hierarchy import SERIES_ALL_NAME_FIELDS, series_name_clash
from app.services.domain.peer_relation import SERIES_RELATIONS
from app.services.domain.record_merge import merge_group_request
from app.services.domain.user_rating import attach_ratings
from app.services.rbac.enforcement import apply_series_visibility, series_visible
from app.services.rbac.resolver import Viewer, get_viewer, require_manage_catalog
from app.utils.entity_ref import find_entity
from app.utils.name_order import sort_name_expression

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
        query.order_by(sort_name_expression(models.Series), models.Series.system_id).limit(limit).offset(offset).all()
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


def _check_series_write(db: Session, data: dict, stored=None) -> None:
    """
    422 unless the series, as the write will leave it - `data` over the
    `stored` row's values - keeps at least one name, sits in a franchise that
    exists and shares no name with another series of that franchise
    (hierarchy.series_name_clash).
    Judged on the result, so a PATCH that leaves a franchise-less series
    without one is refused too. Checked before anything is applied, so a
    refusal leaves the row untouched.

    The franchise is named by its id; a series is never given a franchise by
    name. A PATCH body is not validated, so an id arrives as a string: it is
    parsed here, in `data`, and anything that is not an id is refused.
    """
    if not has_a_name_after_write(models.Series, data, stored):
        raise HTTPException(status_code=422, detail=group_nameless_message("series"))
    raw = data["franchise_id"] if "franchise_id" in data else getattr(stored, "franchise_id", None)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        raise HTTPException(status_code=422, detail="A series needs a franchise.")
    try:
        franchise_id = raw if isinstance(raw, uuid.UUID) else uuid.UUID(str(raw))
    except ValueError:
        raise HTTPException(
            status_code=422, detail="A series names its franchise by the franchise's id."
        )
    if db.get(models.Franchise, franchise_id) is None:
        raise HTTPException(status_code=422, detail="Franchise not found.")
    if "franchise_id" in data:
        data["franchise_id"] = franchise_id
    after = {
        field: data[field] if field in data else getattr(stored, field, None)
        for field in SERIES_ALL_NAME_FIELDS
    }
    after["franchise_id"] = franchise_id
    after["system_id"] = getattr(stored, "system_id", None)
    clash = series_name_clash(db, after)
    if clash:
        raise HTTPException(status_code=422, detail=clash)


SeriesSave = group_save_body(schemas.SeriesCreate)
SeriesUpdateSave = group_save_body(schemas.SeriesUpdate)


@router.post(
    "/name-matches",
    response_model=List[GroupNameMatch],
    summary="Series Sharing a Name",
)
def series_name_matches(
    payload: NameMatchRequest,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """The Add and Modify pages' duplicate warning: read-only, refuses
    nothing, compares names alone (duplicates.find_group_name_matches)."""
    return find_group_name_matches(
        db, "series", payload.names, admin, exclude_id=payload.exclude_id
    )


@router.post(
    "/", response_model=schemas.SeriesResponse, status_code=201, summary="Create Series"
)
def create_series(
    series_in: SeriesSave,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Add: the series under the franchise it names (required), the editor's
    rating and expectation, its 待補充 mark and its content labels (last),
    in one request and one commit (D5).
    """
    payload, extras = take_extras(series_in, GroupSaveExtras)
    _check_series_write(db, payload)
    now = get_taipei_now()
    new_series = models.Series(**payload, created_at=now, updated_at=now)
    new_series.system_id = uuid.uuid4()

    db.add(new_series)
    db.flush()
    write_group_extras(db, viewer, "series", new_series, extras)
    db.commit()
    db.refresh(new_series)

    attach_group_content_labels(db, "series", new_series)
    attach_ratings(db, "series", new_series, viewer.user_id)

    return new_series


def _rebuild_built_ins(db: Session, series, franchise_before) -> None:
    """A series moved to another franchise: its built-in orders and those of
    the franchise it left and the one it joined are rebuilt in the same
    save."""
    if series.franchise_id == franchise_before:
        return
    db.flush()
    sync_built_in_orders(
        db,
        series_ids=[series.system_id],
        franchise_ids=[franchise_before, series.franchise_id],
    )


@router.put(
    "/{system_id}", response_model=schemas.SeriesResponse, summary="Update Series"
)
def update_series(
    system_id: str,
    series_in: SeriesUpdateSave,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Modify's Save: the whole series - it must keep a franchise - the
    editor's rating and expectation and its content labels (last), in one
    request and one commit (D5), its last-modified time stamped.
    """
    db_series = (
        db.query(models.Series).filter(models.Series.system_id == system_id).first()
    )
    if not db_series or not series_visible(db, viewer, db_series.system_id):
        raise HTTPException(status_code=404, detail="Series not found.")

    update_data, extras = take_extras(series_in, GroupSaveExtras, exclude_unset=True)
    _check_series_write(db, update_data, db_series)
    franchise_before = db_series.franchise_id
    for key, value in update_data.items():
        setattr(db_series, key, value)

    db_series.updated_at = get_taipei_now()
    _rebuild_built_ins(db, db_series, franchise_before)
    write_group_extras(db, viewer, "series", db_series, extras)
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

    _check_series_write(db, payload, db_series)
    franchise_before = db_series.franchise_id
    apply_column_patch(db_series, payload)

    db_series.updated_at = get_taipei_now()
    _rebuild_built_ins(db, db_series, franchise_before)
    db.commit()
    db.refresh(db_series)

    attach_group_content_labels(db, "series", db_series)

    attach_ratings(db, "series", db_series, viewer.user_id)

    return db_series


@router.delete("/{system_id}", summary="Delete Series")
def delete_series(
    system_id: str,
    cascade: bool = Query(False),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Permanently deletes a Series.

    Without `cascade`, its media entries are kept with series_id NULL (ON
    DELETE SET NULL). With it, every media entry of the series the editor can
    see goes too, in one request: all or nothing
    (app/services/domain/group_delete.py).
    """
    db_series = (
        db.query(models.Series).filter(models.Series.system_id == system_id).first()
    )
    if not db_series or not series_visible(db, admin, db_series.system_id):
        raise HTTPException(status_code=404, detail="Series not found")

    # fk_plan_next_series cascades the series' plan rows away.
    return delete_group_request(db, admin, "series", db_series, cascade)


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
