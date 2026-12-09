"""
routers/collection.py
Handles all operations for Collections (the optional umbrella tier above Franchise).
Includes public lookups with multi-language search and secure administrative CRUD lifecycle.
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
from app.services.domain.built_in_orders import sync_built_in_orders_under
from app.services.domain.content_labels import attach_group_content_labels
from app.services.domain.display_name import group_nameless_message, has_a_name_after_write
from app.services.domain.duplicates import find_group_name_matches
from app.services.domain.record_merge import merge_group_request
from app.services.domain.user_rating import attach_ratings
from app.services.rbac.enforcement import (
    apply_collection_visibility,
    collection_visible,
)
from app.services.rbac.resolver import Viewer, get_viewer, require_manage_catalog
from app.utils.data_control_utils import log_deleted_record
from app.utils.entity_ref import find_entity
from app.utils.name_order import sort_name_expression

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/collection", tags=["Collection Management"])


# ==========================================
# PUBLIC READ OPERATIONS (Unprotected)
# ==========================================


@router.get(
    "/", response_model=List[schemas.CollectionResponse], summary="Get All Collections"
)
def get_all_collections(
    search_query: Optional[str] = None,
    limit: int = Query(default=500, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Retrieves all Collections from the database.
    If 'search_query' is provided, it searches across EN, CN, roman, JP, and Alt names.
    Used by the frontend to populate the Collection library and form dropdowns.
    """
    # Before any other filter: a collection carrying a label this session's
    # mode lacks is absent from a list, a search and an autocomplete alike.
    query = apply_collection_visibility(db.query(models.Collection), db, viewer)

    if search_query:
        search_term = f"%{search_query}%"
        query = query.filter(
            or_(
                models.Collection.collection_name_en.ilike(search_term),
                models.Collection.collection_name_cn.ilike(search_term),
                models.Collection.collection_name_roman.ilike(search_term),
                models.Collection.collection_name_jp.ilike(search_term),
                models.Collection.collection_name_alt.ilike(search_term),
            )
        )

    rows = (
        query.order_by(sort_name_expression(models.Collection), models.Collection.system_id)
        .limit(limit)
        .offset(offset)
        .all()
    )
    attach_group_content_labels(db, "collection", rows)
    attach_ratings(db, "collection", rows, viewer.user_id)
    return rows


@router.get(
    "/{system_id}",
    response_model=schemas.CollectionResponse,
    summary="Get Collection by ID",
)
def get_collection_by_id(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """Retrieves a single collection by its public_id or its UUID."""
    db_collection = find_entity(db, models.Collection, system_id)
    # Same message either way: a hidden collection must be indistinguishable
    # from one that was never there.
    if not db_collection or not collection_visible(
        db, viewer, db_collection.system_id
    ):
        raise HTTPException(status_code=404, detail="Collection not found.")
    attach_group_content_labels(db, "collection", db_collection)
    attach_ratings(db, "collection", db_collection, viewer.user_id)
    return db_collection


# ==========================================
# PROTECTED WRITE OPERATIONS (Admin Only)
# ==========================================


def _check_names(data: dict, stored=None) -> None:
    """422 when the write would leave the collection with no name - judged
    on the result, `data` over the `stored` row, so a partial update may not
    clear the last name. Checked before anything is applied."""
    if not has_a_name_after_write(models.Collection, data, stored):
        raise HTTPException(status_code=422, detail=group_nameless_message("collection"))


CollectionSave = group_save_body(schemas.CollectionCreate)
CollectionUpdateSave = group_save_body(schemas.CollectionUpdate)


@router.post(
    "/name-matches",
    response_model=List[GroupNameMatch],
    summary="Collections Sharing a Name",
)
def collection_name_matches(
    payload: NameMatchRequest,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """The Add and Modify pages' duplicate warning: read-only, refuses
    nothing, compares names alone (duplicates.find_group_name_matches)."""
    return find_group_name_matches(
        db, "collection", payload.names, admin, exclude_id=payload.exclude_id
    )


@router.post(
    "/", response_model=schemas.CollectionResponse, summary="Create Collection"
)
def create_collection(
    payload: CollectionSave,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Add: the collection, the editor's rating, its 待補充 mark and its
    content labels (last), in one request and one commit (D5). A refusal is
    a 422 with a plain message and saves nothing; any other failure is the
    plain 500 every route answers, its detail in the log only.
    """
    data, extras = take_extras(payload, GroupSaveExtras, exclude_unset=True)
    _check_names(data)
    now = get_taipei_now()
    new_collection = models.Collection(
        **data, system_id=uuid.uuid4(), created_at=now, updated_at=now
    )
    db.add(new_collection)
    db.flush()
    write_group_extras(db, viewer, "collection", new_collection, extras)
    db.commit()
    db.refresh(new_collection)

    attach_group_content_labels(db, "collection", new_collection)
    attach_ratings(db, "collection", new_collection, viewer.user_id)
    return new_collection


def _rebuild_built_ins(db: Session, collection, opted_out_before) -> None:
    """A changed "no built-in orders" reaches the collection, its franchises
    and their series: their built-in orders are rebuilt in the same save."""
    if bool(collection.no_built_in_orders) != bool(opted_out_before):
        db.flush()
        sync_built_in_orders_under(db, collection_ids=[collection.system_id])


@router.put(
    "/{system_id}",
    response_model=schemas.CollectionResponse,
    summary="Update Collection",
)
def update_collection(
    system_id: str,
    payload: CollectionUpdateSave,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Modify's Save: the whole collection, the editor's rating and its content
    labels (last), in one request and one commit (D5). A changed "no
    built-in orders" rebuilds the built-in orders under it in the same save.
    """
    db_collection = (
        db.query(models.Collection)
        .filter(models.Collection.system_id == system_id)
        .first()
    )
    # A write is gated like a read: `manage.catalog` says nothing about which
    # objects this session reaches.
    if not db_collection or not collection_visible(
        db, viewer, db_collection.system_id
    ):
        raise HTTPException(status_code=404, detail="Collection not found.")

    update_data, extras = take_extras(payload, GroupSaveExtras, exclude_unset=True)
    _check_names(update_data, db_collection)
    opted_out_before = db_collection.no_built_in_orders
    for key, value in update_data.items():
        setattr(db_collection, key, value)

    db_collection.updated_at = get_taipei_now()
    _rebuild_built_ins(db, db_collection, opted_out_before)
    write_group_extras(db, viewer, "collection", db_collection, extras)
    db.commit()
    db.refresh(db_collection)

    attach_group_content_labels(db, "collection", db_collection)

    attach_ratings(db, "collection", db_collection, viewer.user_id)

    return db_collection


@router.patch(
    "/{system_id}",
    response_model=schemas.CollectionResponse,
    summary="Patch Collection",
)
def patch_collection(
    system_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """Partially updates a Collection (used for quick inline hub edits)."""
    db_collection = (
        db.query(models.Collection)
        .filter(models.Collection.system_id == system_id)
        .first()
    )
    if not db_collection or not collection_visible(
        db, viewer, db_collection.system_id
    ):
        raise HTTPException(status_code=404, detail="Collection not found.")

    _check_names(payload, db_collection)
    opted_out_before = db_collection.no_built_in_orders
    apply_column_patch(db_collection, payload)

    db_collection.updated_at = get_taipei_now()
    _rebuild_built_ins(db, db_collection, opted_out_before)
    db.commit()
    db.refresh(db_collection)

    attach_group_content_labels(db, "collection", db_collection)

    attach_ratings(db, "collection", db_collection, viewer.user_id)

    return db_collection


@router.delete("/{system_id}", summary="Delete Collection")
def delete_collection(
    system_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Permanently deletes a Collection.
    Note: member Franchises are NOT deleted. Their collection_id is simply set to
    NULL by the ON DELETE SET NULL constraint, leaving them uncollected.
    """
    db_collection = (
        db.query(models.Collection)
        .filter(models.Collection.system_id == system_id)
        .first()
    )
    if not db_collection or not collection_visible(
        db, admin, db_collection.system_id
    ):
        raise HTTPException(status_code=404, detail="Collection not found")

    # Stage the deleted record log before actually deleting
    log_deleted_record(db, db_collection, "Collection")

    db.delete(db_collection)
    db.commit()

    return {"status": "success", "message": "Collection deleted successfully."}


@router.post("/{system_id}/merge", summary="Merge Another Collection Into This One")
def merge_collection(
    system_id: str,
    payload: schemas.MergeRequest,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Merge `source_id` into this collection and delete it: the fix for a
    duplicate. What moves, and what is refused, is
    app/services/domain/record_merge.py (merge_groups).
    """
    return merge_group_request(db, admin, "collection", system_id, payload.source_id)
