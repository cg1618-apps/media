"""
routers/content_labels.py
The label reference, and which entries and groups carry which labels.

Labels are defined in app/services/rbac/labels.py, with the lowest mode that
shows each; there is no route that creates, renames or deletes one. What this
router serves:

  reference   GET /. Every label, what it marks, which modes show it, which
              label it also carries, and how many entries, collections,
              franchises and series carry it. Read by `admin.authz` or `manage.catalog`: the admin
              reads it to see what a restriction does, super because super is
              the one attaching labels, and the Add/Modify picker draws from
              it.
  assignment  `manage.catalog`. Putting a label on an entry or a group
              (collection, franchise, series) is a catalogue edit, submitted
              by the Add and Modify forms along with the rest of the record.
              No other record carries labels: a person, studio or publisher
              has a content rating instead.

Assignment replaces the whole set, structurally identical to
credits.py::replace_credits, because that is how the Add/Modify forms submit.
A group's set is the same call against a different join table - and it
CASCADES down the tree at read time (a collection to its franchises, their
series and entries; a franchise to its series and entries; a series to its
entries), see services/rbac/enforcement.py.
"""

import logging
from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models, schemas
from app.dependencies import get_db
from app.services.domain.content_label_writes import (
    write_entry_labels,
    write_group_labels,
)
from app.services.domain.content_labels import (
    GROUP_LABEL_TABLES,
    label_keys_for_entry,
    label_keys_for_group,
)
from app.services.rbac.enforcement import (
    collection_visible,
    entry_visible,
    franchise_visible,
    series_visible,
)
from app.services.rbac.labels import brings_nsfw, label_by_key, modes_showing
from app.services.rbac.permissions import PERM_ADMIN_AUTHZ, PERM_MANAGE_CATALOG
from app.services.rbac.resolver import (
    Viewer,
    get_viewer,
    require_manage_catalog,
)
from app.services.rbac.seed_modes import MODE_UNRESTRICTED
from app.utils.media_resolver import MEDIA_TABLES

logger = logging.getLogger(__name__)

# The label a label that brings nsfw also carries (labels.py, brings_nsfw).
NSFW = "nsfw"

# No router-level dependency: the two halves below are gated differently, and
# a blanket one here is what shut `super` out of the assignment routes. Each
# route names its own gate, so grepping for either permission finds every
# route that holds it.
router = APIRouter(prefix="/api/content-labels", tags=["Content Labels"])


def _to_response(
    row: models.ContentLabel, counts: dict[str, dict[UUID, int]]
) -> schemas.ContentLabelResponse:
    """One row of the reference. Which modes show the label, and which label it
    also carries, are generated from the code rule rather than written as
    prose anywhere, so they cannot drift from it."""
    definition = label_by_key(row.key)
    return schemas.ContentLabelResponse(
        system_id=row.system_id,
        key=row.key,
        label=row.label,
        description=row.description,
        sort_order=row.sort_order,
        lowest_mode=definition.lowest_mode if definition else None,
        modes=list(modes_showing(row.key)) if definition else [MODE_UNRESTRICTED],
        also_carries=[NSFW] if brings_nsfw(row.key) else [],
        entry_count=counts["entry"].get(row.system_id, 0),
        collection_count=counts["collection"].get(row.system_id, 0),
        franchise_count=counts["franchise"].get(row.system_id, 0),
        series_count=counts["series"].get(row.system_id, 0),
    )


def _counts(db: Session) -> dict[str, dict[UUID, int]]:
    """{owner kind: {label id: how many of that kind carry it}}, one query
    per join table."""
    tables = (
        {"entry": models.MediaContentLabel}
        | {
            tier: join_model
            for tier, (join_model, _owner) in GROUP_LABEL_TABLES.items()
        }
    )
    return {
        kind: dict(
            db.query(join_model.label_id, func.count())
            .group_by(join_model.label_id)
            .all()
        )
        for kind, join_model in tables.items()
    }


def require_label_reader(viewer: Viewer = Depends(get_viewer)) -> Viewer:
    """
    EITHER gate may read the vocabulary.

    The list is two different screens: the admin page that administers the
    labels (admin.authz) and the checkbox picker on the Add/Modify forms
    (manage.catalog). Spelling the disjunction out rather than picking the
    wider of the two keeps both screens reachable: the admin holds
    admin.authz and not manage.catalog, super the reverse.
    """
    if viewer.has(PERM_ADMIN_AUTHZ) or viewer.has(PERM_MANAGE_CATALOG):
        return viewer
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials or insufficient permissions",
        headers={"WWW-Authenticate": "Bearer"},
    )


def _resolve_entry(db: Session, media_type: str, entry_id: UUID, viewer):
    """
    Validate the type first, so an unknown one is a 400 not a KeyError.

    Then the SAME visibility gate a read would apply. Assignment is
    `manage.catalog`, which says nothing about which objects a session
    reaches, so without this a narrowed editor who knew the id could clear the
    very label that was hiding the entry from them. A hidden entry answers as
    a missing one, in the words this router already uses for missing.
    """
    if media_type not in MEDIA_TABLES:
        raise HTTPException(status_code=400, detail=f"Unknown media type: {media_type}")
    entry = db.get(MEDIA_TABLES[media_type].model, entry_id)
    if entry is None or not entry_visible(db, viewer, media_type, entry_id):
        raise HTTPException(status_code=404, detail="Entry not found.")
    return entry


# ==========================================
# VOCABULARY
# ==========================================


@router.get(
    "/",
    response_model=List[schemas.ContentLabelResponse],
    summary="The Label Reference",
)
def list_labels(
    db: Session = Depends(get_db),
    actor=Depends(require_label_reader),
):
    """Every label, what it marks, which modes show it and how many entries
    and groups carry it. Read-only: labels are defined in
    app/services/rbac/labels.py, and there is no route that creates, renames or
    deletes one."""
    # In the code's display order; a row the code does not name goes last.
    rows = sorted(
        db.query(models.ContentLabel).all(),
        key=lambda row: (row.sort_order, row.key),
    )
    counts = _counts(db)
    return [_to_response(row, counts) for row in rows]


# ==========================================
# ENTRY ASSIGNMENT
# ==========================================


@router.get(
    "/entry/{media_type}/{entry_id}",
    response_model=List[str],
    summary="Get an Entry's Labels",
)
def get_entry_labels(
    media_type: str,
    entry_id: UUID,
    db: Session = Depends(get_db),
    actor: Viewer = Depends(require_manage_catalog),
):
    _resolve_entry(db, media_type, entry_id, actor)
    return label_keys_for_entry(db, entry_id)


@router.put(
    "/entry/{media_type}/{entry_id}",
    response_model=List[str],
    summary="Replace an Entry's Labels",
)
def replace_entry_labels(
    media_type: str,
    entry_id: UUID,
    payload: schemas.EntryLabels,
    db: Session = Depends(get_db),
    actor: Viewer = Depends(require_manage_catalog),
):
    _resolve_entry(db, media_type, entry_id, actor)
    stored = write_entry_labels(db, media_type, entry_id, payload.label_keys)
    db.commit()
    return stored


# ==========================================
# GROUP ASSIGNMENT
# ==========================================

# Per tier: the 404 word, and the visibility gate a read of it applies.
_GROUPS = {
    "collection": ("Collection", models.Collection, collection_visible),
    "franchise": ("Franchise", models.Franchise, franchise_visible),
    "series": ("Series", models.Series, series_visible),
}


def _resolve_group(db: Session, tier: str, group_id: UUID, viewer):
    """The group half of _resolve_entry, gated the same way: a group this
    session cannot see answers as a missing one."""
    word, model, visible = _GROUPS[tier]
    row = db.get(model, group_id)
    if row is None or not visible(db, viewer, group_id):
        raise HTTPException(status_code=404, detail=f"{word} not found.")
    return row


def _replace_group_labels(
    db: Session, tier: str, group_id: UUID, payload: schemas.EntryLabels
) -> List[str]:
    stored = write_group_labels(db, tier, group_id, payload.label_keys)
    db.commit()
    return stored


@router.get(
    "/collection/{collection_id}",
    response_model=List[str],
    summary="Get a Collection's Labels",
)
def get_collection_labels(
    collection_id: UUID,
    db: Session = Depends(get_db),
    actor: Viewer = Depends(require_manage_catalog),
):
    _resolve_group(db, "collection", collection_id, actor)
    return label_keys_for_group(db, "collection", collection_id)


@router.put(
    "/collection/{collection_id}",
    response_model=List[str],
    summary="Replace a Collection's Labels",
)
def replace_collection_labels(
    collection_id: UUID,
    payload: schemas.EntryLabels,
    db: Session = Depends(get_db),
    actor: Viewer = Depends(require_manage_catalog),
):
    """
    A collection's labels hide the collection, every franchise in it, their
    series and every entry under them. Nothing is written onto any of those:
    the cascade is read-time, so clearing the set reveals what it covered.
    """
    _resolve_group(db, "collection", collection_id, actor)
    return _replace_group_labels(db, "collection", collection_id, payload)


@router.get(
    "/franchise/{franchise_id}",
    response_model=List[str],
    summary="Get a Franchise's Labels",
)
def get_franchise_labels(
    franchise_id: UUID,
    db: Session = Depends(get_db),
    actor: Viewer = Depends(require_manage_catalog),
):
    _resolve_group(db, "franchise", franchise_id, actor)
    return label_keys_for_group(db, "franchise", franchise_id)


@router.put(
    "/franchise/{franchise_id}",
    response_model=List[str],
    summary="Replace a Franchise's Labels",
)
def replace_franchise_labels(
    franchise_id: UUID,
    payload: schemas.EntryLabels,
    db: Session = Depends(get_db),
    actor: Viewer = Depends(require_manage_catalog),
):
    """
    A franchise's labels hide the franchise, its series and every entry under
    it.

    Nothing is written onto those entries: the cascade is a read-time join
    through media.franchise_id (services/rbac/enforcement.py), so an entry
    moved out of the franchise stops being hidden by it at once, and clearing
    the set here reveals everything it covered.
    """
    _resolve_group(db, "franchise", franchise_id, actor)
    return _replace_group_labels(db, "franchise", franchise_id, payload)


@router.get(
    "/series/{series_id}",
    response_model=List[str],
    summary="Get a Series' Labels",
)
def get_series_labels(
    series_id: UUID,
    db: Session = Depends(get_db),
    actor: Viewer = Depends(require_manage_catalog),
):
    _resolve_group(db, "series", series_id, actor)
    return label_keys_for_group(db, "series", series_id)


@router.put(
    "/series/{series_id}",
    response_model=List[str],
    summary="Replace a Series' Labels",
)
def replace_series_labels(
    series_id: UUID,
    payload: schemas.EntryLabels,
    db: Session = Depends(get_db),
    actor: Viewer = Depends(require_manage_catalog),
):
    """A series' labels hide the series and every entry in it, read-time
    through media.series_id."""
    _resolve_group(db, "series", series_id, actor)
    return _replace_group_labels(db, "series", series_id, payload)
