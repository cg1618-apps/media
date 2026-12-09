"""
routers/franchise.py
Handles all operations for Franchises (the top-level V2 database entity).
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
from app.services.domain.built_in_orders import (
    sync_built_in_orders,
    sync_built_in_orders_under,
)
from app.services.domain.content_labels import attach_franchise_content_labels
from app.services.domain.display_name import group_nameless_message, has_a_name_after_write
from app.services.domain.duplicates import find_group_name_matches
from app.services.domain.fixed_choices import (
    RECORD_CHOICES,
    check_changed_or_422,
    stored_on,
)
from app.services.domain.gated_labels import ensure_franchise_labels
from app.services.domain.group_counts import attach_entry_counts
from app.services.domain.hierarchy import (
    FRANCHISE_TYPE_VALUES,
    check_franchise_entries_family,
    check_franchise_types,
    franchise_type_tokens,
)
from app.services.domain.peer_relation import FRANCHISE_RELATIONS
from app.services.domain.record_merge import merge_group_request
from app.services.domain.user_rating import attach_ratings
from app.services.rbac.enforcement import (
    apply_franchise_visibility,
    franchise_visible,
)
from app.services.rbac.resolver import Viewer, get_viewer, require_manage_catalog
from app.utils.data_control_utils import log_deleted_record
from app.utils.entity_ref import find_entity
from app.utils.name_order import sort_name_expression

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/franchise", tags=["Franchise Management"])


def _check_type_family(db: Session, franchise, data: dict) -> None:
    """
    422 unless the franchise_type the write leaves - the body's when it
    carries one, else the stored one - names at least one type, each of the
    twelve franchise types or a token already stored, all of one family,
    and - for an existing franchise - the family of every entry it holds.
    Checked before the payload is applied. See check_franchise_types and
    FRANCHISE_FAMILY_FOR_TYPE.
    """
    stored = getattr(franchise, "franchise_type", None)
    if "franchise_type" in data:
        franchise_type = data["franchise_type"]
        # Each type token the save adds must be on the list; a stored token
        # it keeps - a retired type a Pull restored - passes
        # (fixed_choices.py).
        check_changed_or_422(
            RECORD_CHOICES["franchise"],
            {"franchise_type": franchise_type},
            stored_on(franchise) if franchise is not None else None,
        )
    else:
        franchise_type = stored
    kept = set(franchise_type_tokens(stored))
    try:
        check_franchise_types(franchise_type, allowed=FRANCHISE_TYPE_VALUES | kept)
        if franchise is not None and "franchise_type" in data:
            check_franchise_entries_family(db, franchise.system_id, franchise_type)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


# ==========================================
# PUBLIC READ OPERATIONS (Unprotected)
# ==========================================


@router.get(
    "/", response_model=List[schemas.FranchiseResponse], summary="Get All Franchises"
)
def get_all_franchises(
    collection_id: Optional[str] = None,
    search_query: Optional[str] = None,
    limit: int = Query(default=500, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Retrieves all high-level Franchises from the database.
    - If 'collection_id' is provided, filters strictly to that parent collection.
      Used by the Collection hub to list its member franchises.
    - If 'search_query' is provided, it intelligently searches across EN, CN, roman, JP, and Alt names.
    Used by the frontend to populate autocomplete search dropdowns.
    """
    # Before any other filter: a franchise carrying a label this session's
    # mode lacks must not appear in a list, a search or an autocomplete, the
    # same way a labelled entry does not.
    query = apply_franchise_visibility(db.query(models.Franchise), db, viewer)

    if collection_id:
        query = query.filter(models.Franchise.collection_id == collection_id)

    if search_query:
        search_term = f"%{search_query}%"
        query = query.filter(
            or_(
                models.Franchise.franchise_name_en.ilike(search_term),
                models.Franchise.franchise_name_cn.ilike(search_term),
                models.Franchise.franchise_name_roman.ilike(search_term),
                models.Franchise.franchise_name_jp.ilike(search_term),
                models.Franchise.franchise_name_alt.ilike(search_term),
            )
        )

    rows = (
        query.order_by(sort_name_expression(models.Franchise), models.Franchise.system_id)
        .limit(limit)
        .offset(offset)
        .all()
    )
    attach_franchise_content_labels(db, rows)
    attach_entry_counts(db, rows, models.Media.franchise_id, viewer)
    attach_ratings(db, "franchise", rows, viewer.user_id)
    FRANCHISE_RELATIONS.attach_has_relations(db, viewer, "franchise", rows)
    return rows


@router.get(
    "/{system_id}",
    response_model=schemas.FranchiseResponse,
    summary="Get Franchise by ID",
)
def get_franchise_by_id(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """Retrieves a single franchise by its public_id or its UUID."""
    db_franchise = find_entity(db, models.Franchise, system_id)
    if not db_franchise:
        raise HTTPException(status_code=404, detail="Franchise not found.")
    # Same message either way: a hidden franchise must be indistinguishable
    # from one that was never there.
    if not franchise_visible(db, viewer, db_franchise.system_id):
        raise HTTPException(status_code=404, detail="Franchise not found.")
    attach_ratings(db, "franchise", db_franchise, viewer.user_id)
    attach_franchise_content_labels(db, db_franchise)
    FRANCHISE_RELATIONS.attach_has_relations(db, viewer, "franchise", db_franchise)
    return db_franchise


# ==========================================
# RELATED FRANCHISES
# ==========================================
# A relation is mutual, and each side carries its own remark. Both routes
# read through the franchise label rule: the franchise asked about must be
# visible (404 otherwise), and the related franchises the viewer may not see
# are simply left out. A relation is not a connection, so it reveals nobody.


def _visible_franchise_or_404(db: Session, viewer, system_id: str) -> models.Franchise:
    franchise = find_entity(db, models.Franchise, system_id)
    if franchise is None or not franchise_visible(db, viewer, franchise.system_id):
        raise HTTPException(status_code=404, detail="Franchise not found.")
    return franchise


@router.get(
    "/{system_id}/related",
    response_model=List[schemas.PeerRelationRef],
    summary="Franchises Related to This One",
)
def get_related_franchises(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """The visible related franchises, ordered by name, each with the remark
    this franchise's side gives the relation."""
    franchise = _visible_franchise_or_404(db, viewer, system_id)
    return FRANCHISE_RELATIONS.related_of(db, viewer, ("franchise", franchise.system_id))


@router.put(
    "/{system_id}/related",
    response_model=List[schemas.PeerRelationRef],
    summary="Replace the Franchises Related to This One",
)
def put_related_franchises(
    system_id: str,
    payload: schemas.PeerRelationsReplace,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Whole-list replace of this side. Every id must be a visible franchise
    other than this one (422 otherwise). A new relation appears on the other
    franchise's page too, with no remark there; a removed one leaves both
    pages. An item's `also_related_to` relates it to other franchises on the
    list as well, both ways, with no remark. Relations to franchises the
    writer cannot see are kept.
    """
    franchise = _visible_franchise_or_404(db, admin, system_id)
    FRANCHISE_RELATIONS.replace_from_payload(
        db, admin, ("franchise", franchise.system_id), payload.relations
    )
    db.commit()
    return FRANCHISE_RELATIONS.related_of(db, admin, ("franchise", franchise.system_id))


# ==========================================
# PROTECTED WRITE OPERATIONS (Admin Only)
# ==========================================


def _check_names(data: dict, stored=None) -> None:
    """422 when the write would leave the franchise with no name - judged
    on the result, `data` over the `stored` row, so a partial update may not
    clear the last name. Checked before anything is applied."""
    if not has_a_name_after_write(models.Franchise, data, stored):
        raise HTTPException(status_code=422, detail=group_nameless_message("franchise"))


FranchiseSave = group_save_body(schemas.FranchiseCreate)
FranchiseUpdateSave = group_save_body(schemas.FranchiseUpdate)


@router.post(
    "/name-matches",
    response_model=List[GroupNameMatch],
    summary="Franchises Sharing a Name",
)
def franchise_name_matches(
    payload: NameMatchRequest,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """The Add and Modify pages' duplicate warning: read-only, refuses
    nothing, compares names alone (duplicates.find_group_name_matches)."""
    return find_group_name_matches(
        db, "franchise", payload.names, admin, exclude_id=payload.exclude_id
    )


@router.post("/", response_model=schemas.FranchiseResponse, summary="Create Franchise")
def create_franchise(
    payload: FranchiseSave,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Add: the franchise, the editor's rating and expectation, its 待補充 mark
    and its content labels (last), in one request and one commit (D5). A
    refusal is a 422 with a plain message and saves nothing; any other
    failure is the plain 500 every route answers, its detail in the log only.
    """
    data, extras = take_extras(payload, GroupSaveExtras, exclude_unset=True)
    _check_type_family(db, None, data)
    _check_names(data)
    now = get_taipei_now()
    new_franchise = models.Franchise(
        **data, system_id=uuid.uuid4(), created_at=now, updated_at=now
    )
    db.add(new_franchise)
    db.flush()
    # A franchise whose type names a gated type's franchise type (H-Comic,
    # Hentai) carries that type's label from its first write.
    ensure_franchise_labels(db, new_franchise)
    db.flush()
    write_group_extras(db, viewer, "franchise", new_franchise, extras)
    db.commit()
    db.refresh(new_franchise)

    attach_ratings(db, "franchise", new_franchise, viewer.user_id)
    attach_franchise_content_labels(db, new_franchise)
    return new_franchise


def _rebuild_built_ins(db: Session, franchise, collection_before) -> None:
    """A franchise moved to another collection: the built-in orders of the
    collection it left, the one it joined, itself and its series are
    rebuilt in the same save."""
    if franchise.collection_id == collection_before:
        return
    db.flush()
    sync_built_in_orders_under(db, franchise_ids=[franchise.system_id])
    sync_built_in_orders(
        db, collection_ids=[collection_before, franchise.collection_id]
    )


@router.put(
    "/{system_id}", response_model=schemas.FranchiseResponse, summary="Update Franchise"
)
def update_franchise(
    system_id: str,
    payload: FranchiseUpdateSave,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Modify's Save: the whole franchise, the editor's rating and expectation
    and its content labels (last), in one request and one commit (D5). A
    move to another collection rebuilds the built-in orders it touches in
    the same save.
    """
    db_franchise = (
        db.query(models.Franchise)
        .filter(models.Franchise.system_id == system_id)
        .first()
    )
    if not db_franchise or not franchise_visible(db, viewer, db_franchise.system_id):
        raise HTTPException(status_code=404, detail="Franchise not found.")

    update_data, extras = take_extras(payload, GroupSaveExtras, exclude_unset=True)
    _check_type_family(db, db_franchise, update_data)
    _check_names(update_data, db_franchise)
    collection_before = db_franchise.collection_id
    for key, value in update_data.items():
        setattr(db_franchise, key, value)

    db_franchise.updated_at = get_taipei_now()
    # A type that GAINS a gated franchise type (H-Comic, Hentai) gains its label.
    ensure_franchise_labels(db, db_franchise)
    _rebuild_built_ins(db, db_franchise, collection_before)
    db.flush()
    write_group_extras(db, viewer, "franchise", db_franchise, extras)
    db.commit()
    db.refresh(db_franchise)

    attach_ratings(db, "franchise", db_franchise, viewer.user_id)
    attach_franchise_content_labels(db, db_franchise)

    return db_franchise


@router.patch(
    "/{system_id}", response_model=schemas.FranchiseResponse, summary="Patch Franchise"
)
def patch_franchise(
    system_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """Partially updates a Franchise (used for quick inline hub edits)."""
    db_franchise = (
        db.query(models.Franchise)
        .filter(models.Franchise.system_id == system_id)
        .first()
    )
    if not db_franchise or not franchise_visible(db, viewer, db_franchise.system_id):
        raise HTTPException(status_code=404, detail="Franchise not found.")

    _check_type_family(db, db_franchise, payload)
    _check_names(payload, db_franchise)
    collection_before = db_franchise.collection_id
    apply_column_patch(db_franchise, payload)

    db_franchise.updated_at = get_taipei_now()
    # A type that GAINS a gated franchise type (H-Comic, Hentai) gains its label.
    ensure_franchise_labels(db, db_franchise)
    _rebuild_built_ins(db, db_franchise, collection_before)
    db.commit()
    db.refresh(db_franchise)

    attach_ratings(db, "franchise", db_franchise, viewer.user_id)

    return db_franchise


@router.delete("/{system_id}", summary="Delete Franchise")
def delete_franchise(
    system_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Permanently deletes a Franchise.
    Note: Series and Anime entries linked to this Franchise will simply have their
    franchise_id set to NULL due to the V2 PostgreSQL ON DELETE SET NULL constraint.
    """
    db_franchise = (
        db.query(models.Franchise)
        .filter(models.Franchise.system_id == system_id)
        .first()
    )
    if not db_franchise or not franchise_visible(db, viewer, db_franchise.system_id):
        raise HTTPException(status_code=404, detail="Franchise not found")

    # Stage the deleted record log before actually deleting
    log_deleted_record(db, db_franchise, "Franchise")

    # fk_plan_next_franchise cascades the franchise's plan rows away.
    db.delete(db_franchise)
    db.commit()

    return {"status": "success", "message": "Franchise deleted successfully."}


@router.post("/{system_id}/merge", summary="Merge Another Franchise Into This One")
def merge_franchise(
    system_id: str,
    payload: schemas.MergeRequest,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Merge `source_id` into this franchise and delete it: the fix for a
    duplicate. What moves, and what is refused, is
    app/services/domain/record_merge.py (merge_groups).
    """
    return merge_group_request(db, admin, "franchise", system_id, payload.source_id)
