"""
routers/options.py
Handles the CRUD lifecycle for System Options (Reference Data).
Used dynamically by the frontend to populate dropdowns like Studios, Genres, etc.
Strictly handles database updates. Backups to Google Sheets are handled manually via Data Control.
"""

import logging
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import false, or_
from sqlalchemy.orm import Session

from app import models, schemas
from app.dependencies import get_db
from app.services.domain.aliases import alias_conflicts, sync_option_aliases
from app.services.domain.credit_counts import entity_count, person_role_counts, studio_count
from app.services.rbac.resolver import (
    Viewer,
    get_viewer,
    require_manage_catalog,
    require_manage_options,
)
from app.services.rbac.shared_visibility import (
    apply_shared_visibility,
    hidden_scopes,
    require_visible_shared,
)
from app.utils.credit_roles import COMMON_OPTION_SCOPES
from app.utils.data_control_utils import log_deleted_record

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/options", tags=["System Options"])


def _filter_by_child(query, relation, column, value):
    """
    Narrow to options that either declare no child rows at all, or declare one
    matching `value`. Used for both scope and usage: an option that names
    neither is offered everywhere, for everything.
    """
    if not value:
        return query
    return query.filter(or_(~relation.any(), relation.any(column == value)))


def _visible_options(query, db: Session, viewer: Viewer, scope: Optional[str]):
    """
    Narrow an option query to the values this viewer may see, or to nothing
    when `scope` names a gated type the viewer cannot see.

    A value is a shared record (app/services/rbac/shared_visibility.py): its
    connections are the entries tagged with it and the gated types it is
    scoped to, and it is hidden when every one of them is. A value nobody
    has used and that is scoped to no gated type has no connections and
    stays visible.
    """
    if scope and scope in hidden_scopes(db, viewer):
        return query.filter(false())
    return apply_shared_visibility(query, models.SystemOption, db, viewer)


def _omit_hidden_scopes(options: list, db: Session, viewer: Viewer) -> list:
    """
    Serialise options with their hidden scopes left out, so a visible value
    does not name the gated type it is also offered on.
    """
    hidden = hidden_scopes(db, viewer)
    if not hidden:
        return options
    out = []
    for option in options:
        response = schemas.SystemOptionResponse.model_validate(option)
        out.append(
            response.model_copy(
                update={"scopes": [s for s in response.scopes if s not in hidden]}
            )
        )
    return out


# ==========================================
# READ OPERATIONS (public, but for the manage.options counts)
# ==========================================


@router.get(
    "/",
    response_model=List[schemas.SystemOptionResponse],
    summary="Get All System Options",
)
def get_all_system_options(
    scope: Optional[str] = Query(default=None),
    usage: Optional[str] = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Fetches all system options across all categories.
    Used by the frontend UI to populate all dropdowns dynamically at once.
    Values hidden from this viewer are absent (see _visible_options).
    """
    query = _visible_options(db.query(models.SystemOption), db, viewer, scope)
    query = _filter_by_child(
        query, models.SystemOption.scopes, models.SystemOptionScope.scope, scope
    )
    query = _filter_by_child(
        query, models.SystemOption.usages, models.SystemOptionUsage.usage, usage
    )
    options = (
        query.order_by(
            models.SystemOption.category,
            models.SystemOption.sort_order,
            models.SystemOption.value,
        )
        .limit(limit)
        .offset(offset)
        .all()
    )
    return _omit_hidden_scopes(options, db, viewer)


@router.get(
    "/record-counts",
    response_model=schemas.OptionRecordCounts,
    summary="Count the Entity Records System Options Lists",
)
def get_record_counts(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_manage_options),
):
    """
    How many people hold each person role, and how many studios, publishers
    and characters exist: the counts System Options' Entities table shows.

    `manage.options` rather than `view.person` / `view.studio`, because it is
    the page's own key - the admin reaches System Options holding neither
    view key. Numbers only, never a name, and counted as the viewer may see
    them, the same tally /api/person/role-counts heads its list with.

    Declared BEFORE /{category}, which would otherwise take "record-counts"
    as a category name and answer an empty list.
    """
    return {
        "person_roles": person_role_counts(db, viewer),
        "studios": studio_count(db, viewer),
        "publishers": entity_count(db, viewer, models.Publisher),
        "characters": entity_count(db, viewer, models.Character),
    }


@router.get(
    "/{category}",
    response_model=List[schemas.SystemOptionResponse],
    summary="Get System Options by Category",
)
def get_system_options(
    category: str,
    scope: Optional[str] = Query(default=None),
    usage: Optional[str] = Query(default=None),
    limit: int = Query(default=1000, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Fetches a list of system options for a specific category (e.g., 'Studio', 'Genre Main').
    Used extensively by the frontend UI to populate dropdowns dynamically.
    Values hidden from this viewer are absent (see _visible_options).
    """
    query = _visible_options(
        db.query(models.SystemOption).filter(models.SystemOption.category == category),
        db,
        viewer,
        scope,
    )
    query = _filter_by_child(
        query, models.SystemOption.scopes, models.SystemOptionScope.scope, scope
    )
    query = _filter_by_child(
        query, models.SystemOption.usages, models.SystemOptionUsage.usage, usage
    )
    options = (
        query.order_by(models.SystemOption.sort_order, models.SystemOption.value)
        .limit(limit)
        .offset(offset)
        .all()
    )
    return _omit_hidden_scopes(options, db, viewer)


# ==========================================
# WRITE OPERATIONS (manage.catalog, the Add and Modify forms' key)
# ==========================================


def resolve_option_aliases(db: Session, category: str, source: str, value: str):
    """
    Every option one external source's string names, in picker order.

    Usually one, sometimes none, and more than one where a vocabulary has two
    grains: IGDB's "Nintendo Switch" is both the Nintendo family and the
    Switch console in Game Platform, so both carry the alias.

    Scoped by category on purpose: the same English word can name a genre in
    one vocabulary and a theme in another, and an unscoped match would import
    it into the wrong one.

    Case and surrounding spaces are ignored, as the alias table's unique index
    ignores them.
    """
    return (
        db.query(models.SystemOption)
        .join(models.SystemOptionAlias)
        .filter(
            models.SystemOption.category == category,
            models.SystemOptionAlias.source == source,
            models.SystemOptionAlias.value_matches(value),
        )
        .order_by(models.SystemOption.sort_order, models.SystemOption.value)
        .all()
    )


def _refuse_blocked_aliases(db: Session, aliases) -> None:
    """422 when an alias would map a value on a type it is blocked on."""
    conflicts = alias_conflicts(db, aliases)
    if conflicts:
        raise HTTPException(
            status_code=422,
            detail="; ".join(conflicts)
            + ". Limit the alias to other types, or unblock the value first.",
        )


@router.post("/", response_model=schemas.SystemOptionResponse, summary="Add System Option")
def add_system_option(
    payload: schemas.SystemOptionCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Adds a new dropdown option to the database.
    Does NOT trigger a background Google Sheets backup in V2.
    """
    # Ignoring case and surrounding spaces, as uq_system_option_value_normalised
    # does: a 400 here rather than a 500 from the index at commit.
    existing_option = (
        db.query(models.SystemOption)
        .filter(
            models.SystemOption.category == payload.category,
            models.SystemOption.value_matches(payload.value),
        )
        .first()
    )

    if existing_option:
        raise HTTPException(status_code=400, detail="This option already exists.")

    new_option = models.SystemOption(
        category=payload.category,
        value=payload.value,
        sort_order=payload.sort_order,
        remark=payload.remark,
    )
    # A common option's scope is its category's (COMMON_OPTION_SCOPES), never
    # the payload's: the form shows no scope picker for one, and a value with
    # no scope rows would be offered on every type.
    scopes = COMMON_OPTION_SCOPES.get(payload.category, payload.scopes)
    new_option.scopes = [models.SystemOptionScope(scope=s) for s in scopes]
    new_option.usages = [
        models.SystemOptionUsage(usage=u) for u in payload.usages
    ]
    _refuse_blocked_aliases(db, payload.aliases)
    db.add(new_option)
    db.flush()
    sync_option_aliases(db, new_option.system_id, payload.aliases)
    db.commit()
    db.refresh(new_option)

    return new_option


@router.put(
    "/{option_id}",
    response_model=schemas.SystemOptionResponse,
    summary="Update System Option",
)
def update_system_option(
    option_id: UUID,
    payload: schemas.SystemOptionCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Updates an existing dropdown option in the database.
    Does NOT trigger a background Google Sheets backup in V2.
    """
    db_option = (
        db.query(models.SystemOption)
        .filter(models.SystemOption.system_id == option_id)
        .first()
    )

    if not db_option:
        raise HTTPException(status_code=404, detail="System option not found.")
    require_visible_shared(
        db, admin, models.SystemOption, option_id, "System option not found."
    )

    # Another value of the category spelled the same, ignoring case and
    # surrounding spaces. The option's own row is excluded, so respelling
    # "Action" as "ACTION" goes through.
    duplicate_check = (
        db.query(models.SystemOption)
        .filter(
            models.SystemOption.category == payload.category,
            models.SystemOption.value_matches(payload.value),
            models.SystemOption.system_id != option_id,
        )
        .first()
    )
    if duplicate_check:
        raise HTTPException(status_code=400, detail="This exact option already exists.")
    # Before any write: the scope and usage rows below are replaced at once.
    _refuse_blocked_aliases(db, payload.aliases)

    # A common option keeps the scope rows it has: the Modify form shows no
    # scope picker for one, so the payload's scopes say nothing. A value moved
    # INTO a common category from another takes that category's scope.
    common_scopes = COMMON_OPTION_SCOPES.get(payload.category)
    keep_scopes = common_scopes is not None and db_option.category == payload.category
    new_scopes = payload.scopes if common_scopes is None else common_scopes

    db_option.category = payload.category
    db_option.value = payload.value
    db_option.sort_order = payload.sort_order
    db_option.remark = payload.remark

    # Replace the scope rows the same way PUT /api/person replaces
    # person_role: a bulk DELETE (emitted at once, before anything below)
    # and then fresh rows.
    #
    # NOT `db_option.scopes = [...]`. That leaves the old rows to
    # delete-orphan, and within one flush SQLAlchemy emits this table's
    # INSERTs before its DELETEs - so re-saving a scope the option already
    # had inserted a duplicate (option_id, scope) while the old row was
    # still there and tripped uq_system_option_scope. Editing a value
    # without changing its scopes, the most ordinary edit there is, 500ed;
    # only clearing the scopes outright happened to work, because then
    # there was no INSERT to collide.
    #
    # Payload duplicates are already dropped by SystemOptionCreate's
    # _known_scopes validator, so these rows cannot collide with each other.
    #
    # A scope naming a gated type this editor cannot see is kept: the form
    # never showed it, so its absence from the payload is not a removal.
    if not keep_scopes:
        hidden = hidden_scopes(db, admin)
        replaced = db.query(models.SystemOptionScope).filter_by(option_id=option_id)
        if hidden:
            replaced = replaced.filter(models.SystemOptionScope.scope.notin_(hidden))
        replaced.delete(synchronize_session=False)
        for scope in new_scopes:
            if scope in hidden:
                continue
            db.add(models.SystemOptionScope(option_id=option_id, scope=scope))

    db.query(models.SystemOptionUsage).filter_by(option_id=option_id).delete(
        synchronize_session=False
    )
    for usage in payload.usages:
        db.add(models.SystemOptionUsage(option_id=option_id, usage=usage))

    # Diffed rather than replaced: a kept alias keeps its id, and with it
    # the provenance of every tag it gave (sync_option_aliases).
    sync_option_aliases(db, option_id, payload.aliases)

    db.commit()
    db.refresh(db_option)

    return _omit_hidden_scopes([db_option], db, admin)[0]


@router.delete("/{option_id}")
def delete_option(
    option_id: UUID,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Deletes an option and logs it to the deleted_record table."""
    db_opt = (
        db.query(models.SystemOption)
        .filter(models.SystemOption.system_id == option_id)
        .first()
    )
    if not db_opt:
        raise HTTPException(status_code=404, detail="Option not found")
    require_visible_shared(
        db, admin, models.SystemOption, option_id, "Option not found"
    )

    log_deleted_record(db, db_opt, "System Options")

    db.delete(db_opt)
    db.commit()
    return {"status": "success", "message": "System option deleted successfully"}
