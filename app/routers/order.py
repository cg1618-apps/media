"""
routers/order.py
Handles Orders - named, ordered, cross-media-type viewing guides owned by
a Franchise or a Collection.

Reads are public (guests browse guides); every write is admin-only.

Separate from the per-entry `watch_order` Float column on anime/tv_show/etc,
which is untouched by this router.
"""

import logging
import uuid
from types import SimpleNamespace
from typing import Any, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app import models, schemas
from app.database import get_taipei_now
from app.dependencies import get_db
from app.registry import MEDIA_REGISTRY
from app.routers._patching import apply_column_patch
from app.services.domain import order_follow as follow_progress
from app.services.domain.count_limits import below_zero_problem
from app.services.domain.fixed_choices import (
    RECORD_CHOICES,
    check_changed_or_422,
    stored_on,
)
from app.services.domain.order import (
    DEFAULT_IMPORTANCE,
    MEDIA_TYPE_MODELS,
    VALID_ORDER_MEDIA_TYPES,
    build_release_items,
    entry_exists,
    entry_unit_total,
    first_section_break,
    list_candidate_entries,
    normalize_importance,
    resolve_items,
    step_range_problem,
)
from app.services.rbac.enforcement import (
    apply_media_visibility,
    apply_owner_visibility,
    entry_visible,
    tier_visible,
    visible_scope,
)
from app.services.rbac.gated_types import unseeable_gated_types
from app.services.rbac.permissions import PERM_SELF_LIST, media_type_perm
from app.services.rbac.resolver import (
    Viewer,
    get_viewer,
    require_manage_catalog,
    require_permission,
)
from app.utils.entity_ref import find_entity

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/order", tags=["Order"])


# ==========================================
# HELPERS
# ==========================================


def _get_list_or_404(db: Session, list_id: str) -> models.OrderList:
    """The list `list_id` names, by public_id or by UUID."""
    db_list = find_entity(db, models.OrderList, list_id)
    if not db_list:
        raise HTTPException(status_code=404, detail="Order not found.")
    return db_list


def _owner_id(db_list: models.OrderList):
    """The one owner column set on the order (ck_order_list_single_owner)."""
    return db_list.franchise_id or db_list.series_id or db_list.collection_id


def _get_visible_list_or_404(
    db: Session, list_id: str, viewer
) -> models.OrderList:
    """
    As _get_list_or_404, and an order whose owning group the viewer's mode
    hides answers as missing: its name and owner would confirm the group.
    """
    db_list = _get_list_or_404(db, list_id)
    if not tier_visible(db, viewer, _owner_id(db_list)):
        raise HTTPException(status_code=404, detail="Order not found.")
    if db_list.auto_source in _hidden_built_in_sources(db, viewer):
        raise HTTPException(status_code=404, detail="Order not found.")
    return db_list


def _hidden_built_in_sources(db: Session, viewer) -> List[str]:
    """
    The per-type built-in orders this viewer does not see: those of every
    media type the viewer cannot see - a type the role lacks
    (`media_type.<key>`) or a gated type the mode hides. The order is hidden
    as its type is, so its name never tells the viewer the type is there.
    """
    if viewer is None:
        return []
    hidden_gated = unseeable_gated_types(db, viewer)
    return [
        source
        for media_type, source in PER_TYPE_SOURCES.items()
        if media_type in hidden_gated or not viewer.has(media_type_perm(media_type))
    ]


def _visible_lists(query, db: Session, viewer):
    """
    Narrow an OrderList query to orders whose owner the viewer sees, leaving
    out the per-type built-in orders of media types the viewer cannot see.
    """
    query = apply_owner_visibility(
        query,
        db,
        viewer,
        collection_id_column=models.OrderList.collection_id,
        franchise_id_column=models.OrderList.franchise_id,
        series_id_column=models.OrderList.series_id,
    )
    hidden = _hidden_built_in_sources(db, viewer)
    if hidden:
        query = query.filter(
            or_(
                models.OrderList.auto_source.is_(None),
                models.OrderList.auto_source.notin_(hidden),
            )
        )
    return query


def _get_item_or_404(db: Session, item_id: str) -> models.OrderItem:
    db_item = (
        db.query(models.OrderItem)
        .filter(models.OrderItem.system_id == item_id)
        .first()
    )
    if not db_item:
        raise HTTPException(status_code=404, detail="Order item not found.")
    return db_item


def _get_section_or_404(db: Session, section_id: str) -> models.OrderSection:
    db_section = (
        db.query(models.OrderSection)
        .filter(models.OrderSection.system_id == section_id)
        .first()
    )
    if not db_section:
        raise HTTPException(status_code=404, detail="Order section not found.")
    return db_section


def _next_section_position(db: Session, list_id) -> float:
    """
    Where a new part is anchored in the step stream.

    A part with steps needs no position of its own: it reads wherever its steps
    read. `position` matters only while a part is empty, which is the state it
    is created in - so it is measured against the *items*, not the other
    sections, and a fresh part appears at the end of the list where the admin
    just added it.
    """
    return _next_position(db, list_id)


def _validate_section(db: Session, db_list, section_id) -> None:
    """
    A step may only be filed under a section of its own list.

    Without this an admin could point a step at another order's part, which
    would read as ungrouped (the sort treats a foreign section as no section)
    and be invisible to fix.
    """
    if section_id is None:
        return
    db_section = (
        db.query(models.OrderSection)
        .filter(models.OrderSection.system_id == section_id)
        .first()
    )
    if not db_section:
        raise HTTPException(status_code=400, detail="Section not found.")
    if db_section.list_id != db_list.system_id:
        raise HTTPException(
            status_code=400,
            detail="Section belongs to a different order.",
        )


def _validate_owner(franchise_id, collection_id, series_id=None) -> None:
    """
    Mirrors the ck_order_list_single_owner check constraint.

    Caught here so a bad payload returns 400 instead of a 500 from the database.
    """
    if sum(1 for owner in (franchise_id, collection_id, series_id) if owner) != 1:
        raise HTTPException(
            status_code=400,
            detail=(
                "An order must belong to exactly one franchise, "
                "collection or series."
            ),
        )


_OWNER_COLUMNS = ("franchise_id", "collection_id", "series_id")


def _reject_owner_change(db_list: models.OrderList, update_data: dict) -> None:
    """
    A list's owner is fixed when it is created.

    Each order_follow copies its list's owner so that "one followed
    order per group" can be a database constraint; that copy is only true
    while the owner never moves. Nothing in the SPA moves one either - an
    order for another group is created under that group. Restating the
    current owner (a PUT echoing the list back) is allowed.
    """
    for column in _OWNER_COLUMNS:
        if column not in update_data:
            continue
        incoming = update_data[column]
        current = getattr(db_list, column)
        if (str(incoming) if incoming else None) != (str(current) if current else None):
            raise HTTPException(
                status_code=400,
                detail=(
                    "An order's franchise, collection or series cannot be "
                    "changed. Create the order under the new owner instead."
                ),
            )


def _validate_entry(db: Session, media_type, entry_id, viewer) -> None:
    """
    Rejects items pointing at an unknown media type, a nonexistent entry, or
    one this viewer cannot see.

    The third case answers exactly as the second, message included, so a
    hidden entry cannot be told apart from a missing one by which refusal a
    write gets back.

    `media_type` and `entry_id` need not come from the same place (a stored
    `OrderItem` row, a raw payload) and a caller could hand this a
    mismatched pair - the safety that guarantees this can never smuggle a
    wrong-but-permitted `media_type` past `entry_visible` does NOT come from
    `OrderItem.media_type` being a derived column_property (setting it
    directly on an identity-mapped instance sticks as a plain override and is
    not recomputed from `entry_id` before flush - a mismatched pair really can
    exist in memory). It comes from `entry_exists` just above, which looks
    the id up in `MEDIA_TYPE_MODELS[media_type]`'s own table
    (`app/services/domain/order.py:442`): `system_id` is a joined-table
    PK shared with `media`, so a given id exists in exactly one type's table.
    A `media_type` that disagrees with an id's real type therefore fails
    `entry_exists` and 400s here before `entry_visible` is ever reached with
    the wrong type. If `entry_exists` were ever loosened into a lookup against
    the shared `media` table instead of the per-type table, this guarantee
    breaks and a caller could pick whichever media_type's permission gates
    the visibility check.
    """
    if media_type not in VALID_ORDER_MEDIA_TYPES:
        raise HTTPException(
            status_code=400, detail=f"Unknown media type '{media_type}'."
        )
    if (
        entry_id is None
        or not entry_exists(db, media_type, entry_id)
        or not entry_visible(db, viewer, media_type, entry_id)
    ):
        raise HTTPException(
            status_code=400, detail="Referenced entry does not exist."
        )


def _validate_importance(value, stored=None, record: str = "order-item") -> None:
    """
    422 for an importance off its list (ITEM_IMPORTANCE) that the save
    changes to - the shared fixed-choice check (fixed_choices.py). `stored`
    is the row being modified, None on Add; a stored importance the save
    leaves as it is passes.

    Unlike the Sheets parser, which coerces junk to "Normal" so one bad cell
    cannot fail a whole restore, the API refuses it: a typo from the editor is
    a bug worth surfacing, not something to silently downgrade.
    """
    check_changed_or_422(
        RECORD_CHOICES[record],
        {"importance": value},
        stored_on(stored) if stored is not None else None,
    )


def _validate_range(db: Session, media_type, entry_id, ep_start, ep_end) -> None:
    """
    422 for a step range the media entry cannot hold: any range on a
    whole-only type, an end before the start, or a start or end past the
    media entry's known total (step_range_problem).
    """
    problem = step_range_problem(
        media_type, ep_start, ep_end, entry_unit_total(db, media_type, entry_id)
    )
    if problem:
        raise HTTPException(status_code=422, detail=problem)


def _range_number(value):
    """A PATCH body's ep_start / ep_end as a number, None for blank; 422 else."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="A step's range must be a number.")


_RANGE_KEYS = ("media_type", "entry_id", "ep_start", "ep_end")


RELEASE_SOURCE = "release"


def per_type_source(media_type: str) -> str:
    """The auto_source of one media type's built-in order: release-<type key>."""
    return f"release-{media_type}"


# Human labels by hyphenated type key, for the per-type orders' names.
_TYPE_LABELS = {spec.owner_type: spec.label for spec in MEDIA_REGISTRY.values()}

# The built-in orders, by auto_source. Each says how it is named and which
# media types it draws on; None means every type. Release Order spans the
# owner; each per-type order holds one media type's media entries.
BUILT_IN_KINDS = {
    RELEASE_SOURCE: {"name": "Release Order", "media_types": None},
    **{
        per_type_source(media_type): {
            "name": f"Release Order ({_TYPE_LABELS[media_type]})",
            "media_types": [media_type],
        }
        for media_type in MEDIA_TYPE_MODELS
    },
}

# The per-type sources, by the media type each one holds.
PER_TYPE_SOURCES = {media_type: per_type_source(media_type) for media_type in MEDIA_TYPE_MODELS}

# A franchise holding a single work - one movie, one TV series, one book - has
# nothing to put in an order. Below this, a release order is just noise. A
# per-type order needs this many media entries of its own type.
MIN_ENTRIES_FOR_RELEASE = 2


def _owner_franchise_ids(db: Session, db_list: models.OrderList) -> List[Any]:
    """The franchises whose entries a generated list draws on."""
    if db_list.franchise_id:
        return [db_list.franchise_id]
    if db_list.series_id:
        return []
    return [
        row[0]
        for row in db.query(models.Franchise.system_id)
        .filter(models.Franchise.collection_id == db_list.collection_id)
        .all()
    ]


def _generated_scope(db: Session, db_list: models.OrderList) -> dict:
    """The arguments build_release_items needs for one generated list."""
    kind = BUILT_IN_KINDS.get(db_list.auto_source, BUILT_IN_KINDS[RELEASE_SOURCE])
    return {
        "franchise_ids": _owner_franchise_ids(db, db_list),
        "series_ids": [db_list.series_id] if db_list.series_id else None,
        "media_types": kind["media_types"],
    }


def _reject_if_generated(db_list: models.OrderList) -> None:
    """
    Steps of a generated list have no rows behind them, so there is nothing to
    add to, edit, reorder or delete. Refused here rather than failing obscurely.
    """
    if db_list.auto_source:
        raise HTTPException(
            status_code=400,
            detail=(
                "This order's steps are generated from release dates and cannot "
                "be edited. Its name, type, note and flags still can."
            ),
        )


def _next_position(db: Session, list_id) -> float:
    """One past the list's current highest position, so new items append."""
    highest = (
        db.query(func.max(models.OrderItem.position))
        .filter(models.OrderItem.list_id == list_id)
        .scalar()
    )
    return float(highest) + 1.0 if highest is not None else 1.0


def _append_position(db: Session, list_id, section_id) -> float:
    """
    Where a newly added step lands.

    An unfiled step appends to the end of the list. A step added to a part
    appends to the end of *that part's run*, not the end of the list, because
    a part's steps must stay adjacent - dropping it at the end would split
    every part the new step now sits behind.

    The slot is the midpoint between the part's last step and whatever follows
    it, which is why positions are floats: no other row has to be renumbered.
    """
    if section_id is None:
        return _next_position(db, list_id)

    rows = (
        db.query(models.OrderItem)
        .filter(models.OrderItem.list_id == list_id)
        .order_by(models.OrderItem.position.asc().nullslast())
        .all()
    )
    last = next(
        (i for i in reversed(range(len(rows))) if rows[i].section_id == section_id),
        None,
    )
    # An empty part has no run to append to, so its first step simply appends
    # to the list - which is where the part itself is anchored.
    if last is None:
        return _next_position(db, list_id)

    before = rows[last].position
    after = rows[last + 1].position if last + 1 < len(rows) else None
    if before is None:
        return _next_position(db, list_id)
    if after is None:
        return float(before) + 1.0
    return (float(before) + float(after)) / 2.0


def _ordered_types(media_types) -> List[str]:
    """
    Distinct media types in a fixed order, so a list's scope reads the same on
    every surface instead of shifting with insertion order.
    """
    return [t for t in MEDIA_TYPE_MODELS if t in media_types]


def _summarize(db: Session, list_ids: List[Any]) -> dict:
    """
    Item count and distinct media types for many lists in ONE grouped query.

    Both are derived rather than stored: whether an order is single-type or
    cross-type is simply what its items are, and a column would have to be kept
    in step with every add and remove.
    """
    if not list_ids:
        return {}

    rows = (
        db.query(
            models.OrderItem.list_id,
            models.OrderItem.media_type,
            func.count(models.OrderItem.system_id),
        )
        .filter(models.OrderItem.list_id.in_(list_ids))
        .group_by(models.OrderItem.list_id, models.OrderItem.media_type)
        .all()
    )

    summary: dict = {}
    for list_id, media_type, count in rows:
        bucket = summary.setdefault(list_id, {"item_count": 0, "media_types": set()})
        bucket["item_count"] += count
        if media_type:
            bucket["media_types"].add(media_type)
    return summary


def _summarize_generated(db: Session, auto_lists: List[Any], viewer=None) -> dict:
    """
    Item count and media types for built-in lists, batched.

    A built-in list has no order_item rows, so _summarize returns zero for
    it. Counting per list would mean a query per media type each - with one per
    franchise and series that is thousands. Instead every owner is resolved
    once, then each media table is grouped by franchise_id and by series_id in
    a single query, so a page costs a fixed number of queries however many
    built-in lists it holds.

    Counted for `viewer`, so the count agrees with the steps the detail
    serves them: media entries hidden from them are not counted. None counts
    every media entry, for the admin writes that echo an order back.
    """
    if not auto_lists:
        return {}

    # Collection-owned lists span their member franchises; resolve them all in
    # one query rather than one per list.
    collection_ids = [l.collection_id for l in auto_lists if l.collection_id]
    members: dict = {}
    if collection_ids:
        for fid, cid in (
            db.query(models.Franchise.system_id, models.Franchise.collection_id)
            .filter(models.Franchise.collection_id.in_(collection_ids))
            .all()
        ):
            members.setdefault(cid, []).append(fid)

    franchise_scope = {}
    series_scope = {}
    for l in auto_lists:
        if l.series_id:
            series_scope[l.system_id] = [l.series_id]
        elif l.franchise_id:
            franchise_scope[l.system_id] = [l.franchise_id]
        else:
            franchise_scope[l.system_id] = members.get(l.collection_id, [])

    every_franchise = {fid for ids in franchise_scope.values() for fid in ids}
    every_series = {sid for ids in series_scope.values() for sid in ids}

    # (franchise_id | series_id) -> {media_type: count}
    by_franchise: dict = {}
    by_series: dict = {}
    # One table answers for every media type: the parent links live on `media`,
    # and media_type is a column there, so what used to be nine grouped queries
    # per owner is now one grouped query per owner kind.
    if every_franchise:
        query = db.query(
            models.Media.media_type,
            models.Media.franchise_id,
            func.count(models.Media.system_id),
        ).filter(models.Media.franchise_id.in_(list(every_franchise)))
        for media_type, franchise_id, count in (
            apply_media_visibility(query, db, viewer)
            .group_by(models.Media.media_type, models.Media.franchise_id)
            .all()
        ):
            by_franchise.setdefault(franchise_id, {})[media_type] = count
    if every_series:
        # anime_movies has no series, so its media rows carry series_id NULL
        # and never match here - the same exclusion the per-model loop made.
        query = db.query(
            models.Media.media_type,
            models.Media.series_id,
            func.count(models.Media.system_id),
        ).filter(models.Media.series_id.in_(list(every_series)))
        for media_type, series_key, count in (
            apply_media_visibility(query, db, viewer)
            .group_by(models.Media.media_type, models.Media.series_id)
            .all()
        ):
            by_series.setdefault(series_key, {})[media_type] = count

    summary = {}
    for l in auto_lists:
        wanted = BUILT_IN_KINDS.get(l.auto_source, {}).get("media_types")
        source_counts = (
            [by_series.get(k, {}) for k in series_scope.get(l.system_id, [])]
            if l.system_id in series_scope
            else [by_franchise.get(k, {}) for k in franchise_scope.get(l.system_id, [])]
        )

        count = 0
        types = set()
        for counts in source_counts:
            for media_type, n in counts.items():
                if wanted is not None and media_type not in wanted:
                    continue
                count += n
                types.add(media_type)
        summary[l.system_id] = {"item_count": count, "media_types": types}
    return summary


def _serialize(db_list: models.OrderList, summary: dict = None) -> dict:
    """Serializes a list plus item_count and media_types, neither a column."""
    summary = summary or {"item_count": 0, "media_types": set()}
    return {
        "system_id": db_list.system_id,
        "public_id": db_list.public_id,
        "franchise_id": db_list.franchise_id,
        "collection_id": db_list.collection_id,
        "series_id": db_list.series_id,
        "list_name": db_list.list_name,
        "list_type": db_list.list_type,
        "is_default": db_list.is_default,
        "is_most_recommended": db_list.is_most_recommended,
        "auto_source": db_list.auto_source,
        "sort_index": db_list.sort_index,
        "remark": db_list.remark,
        "item_count": summary["item_count"],
        "media_types": _ordered_types(summary["media_types"]),
        "created_at": db_list.created_at,
        "updated_at": db_list.updated_at,
    }


def _with_count(db: Session, db_list: models.OrderList) -> dict:
    """Single-list convenience wrapper around _serialize."""
    if db_list.auto_source:
        summary = _summarize_generated(db, [db_list]).get(db_list.system_id)
    else:
        summary = _summarize(db, [db_list.system_id]).get(db_list.system_id)
    return _serialize(db_list, summary)


# Flags that at most one list per owner may carry. is_default decides which
# order opens first; is_most_recommended marks the single one to follow when
# several are recommended. They are independent and may sit on different lists.
_SINGLE_WINNER_FLAGS = ("is_default", "is_most_recommended")


def _clear_other_winners(
    db: Session, db_list: models.OrderList, flag: str
) -> None:
    """
    Strips `flag` from the owner's other lists, leaving this one holding it.

    An order has exactly one owner column set (collection, franchise or
    series), so matching on that column alone reaches the same owner's
    orders and nobody else's.
    """
    column = getattr(models.OrderList, flag)
    owner_column, owner_id = next(
        (getattr(models.OrderList, name), getattr(db_list, name))
        for name in ("series_id", "franchise_id", "collection_id")
        if getattr(db_list, name) is not None
    )
    query = db.query(models.OrderList).filter(
        models.OrderList.system_id != db_list.system_id,
        column.is_(True),
        owner_column == owner_id,
    )
    for sibling in query.all():
        setattr(sibling, flag, False)


def _enforce_single_winners(db: Session, db_list: models.OrderList) -> None:
    """Applies the one-per-owner rule for every single-winner flag this list sets."""
    for flag in _SINGLE_WINNER_FLAGS:
        if getattr(db_list, flag):
            _clear_other_winners(db, db_list, flag)


# ==========================================
# PUBLIC READ OPERATIONS (Unprotected)
# ==========================================


@router.get(
    "/lists",
    response_model=List[schemas.OrderListResponse],
    summary="Get Orders",
)
def get_order_lists(
    franchise_id: Optional[str] = None,
    collection_id: Optional[str] = None,
    series_id: Optional[str] = None,
    search_query: Optional[str] = None,
    auto: Optional[str] = Query(
        default=None,
        description="'exclude' hides generated lists, 'only' shows just them.",
    ),
    limit: int = Query(default=500, ge=1, le=2000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Retrieves order summaries (no items).

    Filtered by owner when franchise_id or collection_id is given; unfiltered it
    backs the admin Orders page, which lists every order the viewer's
    mode shows. An order whose owning group is hidden is left out.
    """
    query = _visible_lists(db.query(models.OrderList), db, viewer)

    if franchise_id:
        query = query.filter(models.OrderList.franchise_id == franchise_id)
    if collection_id:
        query = query.filter(models.OrderList.collection_id == collection_id)
    if series_id:
        query = query.filter(models.OrderList.series_id == series_id)
    if search_query:
        query = query.filter(
            models.OrderList.list_name.ilike(f"%{search_query}%")
        )
    # Backfilling one generated list per owner would otherwise bury the
    # hand-built ones in any view that lists orders across owners.
    if auto == "exclude":
        query = query.filter(models.OrderList.auto_source.is_(None))
    elif auto == "only":
        query = query.filter(models.OrderList.auto_source.isnot(None))

    rows = (
        query.order_by(
            models.OrderList.is_most_recommended.desc().nullslast(),
            models.OrderList.is_default.desc().nullslast(),
            models.OrderList.sort_index.asc().nullslast(),
            models.OrderList.list_name.asc(),
        )
        .limit(limit)
        .offset(offset)
        .all()
    )
    # One grouped query for the stored lists, one batch for the generated ones.
    stored = [row for row in rows if not row.auto_source]
    generated = [row for row in rows if row.auto_source]
    summaries = _summarize(db, [row.system_id for row in stored])
    summaries.update(_summarize_generated(db, generated, viewer))
    return [_serialize(row, summaries.get(row.system_id)) for row in rows]


def _resolved_steps(
    db: Session, db_list: models.OrderList, viewer
) -> List[dict]:
    """
    The order's steps, resolved and in reading order, as the guide draws them.

    One function for the detail endpoint and for a follower's progress, so the
    two always count the same steps.
    """
    # Any built-in kind, not just the cross-type one.
    if db_list.auto_source in BUILT_IN_KINDS:
        # Generated on read, so entries added since last time are simply there.
        scope = _generated_scope(db, db_list)
        # Built for the viewer: a media entry their mode, content labels
        # or media-type permissions hide is not a step of theirs.
        return build_release_items(
            db,
            scope["franchise_ids"],
            db_list.system_id,
            series_ids=scope["series_ids"],
            media_types=scope["media_types"],
            viewer=viewer,
        )
    items = (
        db.query(models.OrderItem)
        .filter(models.OrderItem.list_id == db_list.system_id)
        .order_by(models.OrderItem.position.asc().nullslast())
        .all()
    )
    # Reading order is `position` alone, which the query above already
    # applied. Parts do not sort the guide - they are drawn around runs of
    # adjacent steps sharing a section_id, so a part reads wherever its
    # steps read and an unfiled step can sit between two parts.
    return resolve_items(db, items, viewer)


@router.get(
    "/lists/{system_id}",
    response_model=schemas.OrderListDetailResponse,
    summary="Get Order with Items",
)
def get_order_list(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """Retrieves one order with its items resolved to display data."""
    db_list = _get_visible_list_or_404(db, system_id, viewer)
    sections = (
        db.query(models.OrderSection)
        .filter(models.OrderSection.list_id == db_list.system_id)
        .order_by(models.OrderSection.position.asc().nullslast())
        .all()
    )

    resolved = _resolved_steps(db, db_list, viewer)

    payload = _serialize(
        db_list,
        {
            "item_count": len(resolved),
            "media_types": {i["media_type"] for i in resolved if i["media_type"]},
        },
    )
    payload["items"] = resolved
    payload["sections"] = sections
    return payload


@router.get(
    "/candidates",
    response_model=List[schemas.OrderCandidate],
    summary="Get Addable Entries",
)
def get_order_candidates(
    franchise_id: Optional[str] = None,
    collection_id: Optional[str] = None,
    series_id: Optional[str] = None,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Every entry an order owned by this franchise, collection or series may
    include, flattened across the media tables.

    Backs the admin editor's entry picker and the relations page's entry list.
    A collection resolves to its member franchises first, so one request
    covers an order that spans several; a series resolves against series_id
    directly, so anime movies (which carry no series) never appear.
    """
    if sum(1 for owner in (franchise_id, collection_id, series_id) if owner) != 1:
        raise HTTPException(
            status_code=400,
            detail="Provide exactly one of franchise_id, collection_id or series_id.",
        )

    franchise_ids, series_ids = visible_scope(
        db,
        viewer,
        franchise_id=franchise_id,
        collection_id=collection_id,
        series_id=series_id,
    )
    return list_candidate_entries(
        db, franchise_ids, series_ids=series_ids, viewer=viewer
    )


# ==========================================
# PROTECTED LIST WRITES (Admin Only)
# ==========================================


@router.post(
    "/lists",
    response_model=schemas.OrderListResponse,
    summary="Create Order",
)
def create_order_list(
    payload: schemas.OrderListCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Creates a new order owned by one franchise or one collection."""
    _validate_owner(payload.franchise_id, payload.collection_id, payload.series_id)

    try:
        # Build from the validated payload rather than field-by-field, so newly
        # added schema fields persist automatically instead of being dropped.
        data = payload.model_dump(exclude_unset=True)
        new_list = models.OrderList(
            **data,
            system_id=uuid.uuid4(),
            created_at=get_taipei_now(),
            updated_at=get_taipei_now(),
        )
        db.add(new_list)
        db.flush()

        _enforce_single_winners(db, new_list)

        db.commit()
        db.refresh(new_list)
        return _with_count(db, new_list)
    except Exception as e:
        logger.error("CRITICAL ERROR creating order: %s", str(e), exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=500, detail=f"Database Insertion Error: {str(e)}"
        )


def _type_counts(
    db: Session, franchise_ids: List[Any], series_ids: List[Any] = None
) -> dict:
    """How many media entries the owner holds, by media type."""
    if series_ids is not None:
        if not series_ids:
            return {}
        column, values = models.Media.series_id, series_ids
    else:
        if not franchise_ids:
            return {}
        column, values = models.Media.franchise_id, franchise_ids
    return dict(
        db.query(models.Media.media_type, func.count(models.Media.system_id))
        .filter(column.in_(values))
        .group_by(models.Media.media_type)
        .all()
    )


def _qualifying_sources(counts: dict, per_type: bool = True) -> set:
    """
    The built-in orders an owner holding `counts` media entries should have.

    Release Order needs MIN_ENTRIES_FOR_RELEASE media entries of any types. A
    per-type order needs the owner to hold media entries of 2+ media types
    and MIN_ENTRIES_FOR_RELEASE of its own type; a collection (`per_type`
    False) gets Release Order only.
    """
    sources = set()
    if sum(counts.values()) >= MIN_ENTRIES_FOR_RELEASE:
        sources.add(RELEASE_SOURCE)
    if not per_type:
        return sources
    held = [t for t, n in counts.items() if n and t in PER_TYPE_SOURCES]
    if len(held) < 2:
        return sources
    for media_type in held:
        if counts[media_type] >= MIN_ENTRIES_FOR_RELEASE:
            sources.add(PER_TYPE_SOURCES[media_type])
    return sources


def _owner_opted_out(
    db: Session, franchise_id=None, collection_id=None, series_id=None
) -> bool:
    """
    True when the owner is, or sits under, a collection that opts out of
    built-in orders: the collection itself, its franchises, and their series.

    Umbrellas like 迪士尼 group unrelated standalone works, so a release order
    over one of their members is meaningless.
    """
    query = db.query(models.Collection.no_built_in_orders)
    if collection_id:
        query = query.filter(models.Collection.system_id == collection_id)
    else:
        query = query.join(
            models.Franchise,
            models.Franchise.collection_id == models.Collection.system_id,
        )
        if franchise_id:
            query = query.filter(models.Franchise.system_id == franchise_id)
        else:
            query = query.join(
                models.Series, models.Series.franchise_id == models.Franchise.system_id
            ).filter(models.Series.system_id == series_id)
    row = query.first()
    return bool(row and row[0])


def _existing_release_list(
    db: Session, franchise_id, collection_id, series_id=None, source=RELEASE_SOURCE
):
    """The owner's built-in order of this kind, if it already has one."""
    query = db.query(models.OrderList).filter(
        models.OrderList.auto_source == source
    )
    if franchise_id:
        query = query.filter(models.OrderList.franchise_id == franchise_id)
    elif series_id:
        query = query.filter(models.OrderList.series_id == series_id)
    else:
        query = query.filter(models.OrderList.collection_id == collection_id)
    return query.first()


def _create_release_list(
    db: Session,
    franchise_id=None,
    collection_id=None,
    series_id=None,
    source=RELEASE_SOURCE,
):
    """Creates one built-in order. No items are stored; the steps are computed."""
    return models.OrderList(
        system_id=uuid.uuid4(),
        franchise_id=franchise_id,
        collection_id=collection_id,
        series_id=series_id,
        list_name=BUILT_IN_KINDS[source]["name"],
        list_type="Release",
        auto_source=source,
        is_default=False,
        is_most_recommended=False,
        created_at=get_taipei_now(),
        updated_at=get_taipei_now(),
    )


@router.post(
    "/lists/release",
    response_model=schemas.OrderListResponse,
    summary="Create Built-in Order",
)
def create_release_list(
    franchise_id: Optional[str] = None,
    collection_id: Optional[str] = None,
    series_id: Optional[str] = None,
    media_type: Optional[str] = None,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Gives one owner a built-in order whose steps are generated on read.

    Without `media_type` it is Release Order; with one, that media type's
    Release Order (<type>) - franchise and series only, and only when the
    owner holds media entries of 2+ media types. Idempotent per kind: an
    owner that already has that kind gets it back, so the button cannot
    produce duplicates.
    """
    _validate_owner(franchise_id, collection_id, series_id)

    if media_type is None:
        source = RELEASE_SOURCE
    elif media_type in PER_TYPE_SOURCES:
        source = PER_TYPE_SOURCES[media_type]
    else:
        raise HTTPException(
            status_code=400, detail=f"Unknown media type '{media_type}'."
        )
    if collection_id and source != RELEASE_SOURCE:
        raise HTTPException(
            status_code=400,
            detail="A collection has Release Order only, no per-type order.",
        )

    existing = _existing_release_list(
        db, franchise_id, collection_id, series_id, source
    )
    if existing:
        return _with_count(db, existing)

    if _owner_opted_out(db, franchise_id, collection_id, series_id):
        owner = "collection" if collection_id else (
            "franchise" if franchise_id else "series"
        )
        raise HTTPException(
            status_code=400,
            detail=(
                f"This {owner} "
                + ("opts out" if collection_id else "belongs to a collection that opts out")
                + " of built-in orders."
            ),
        )

    if series_id:
        franchise_ids, series_ids = [], [series_id]
    elif franchise_id:
        franchise_ids, series_ids = [franchise_id], None
    else:
        franchise_ids, series_ids = (
            [
                row[0]
                for row in db.query(models.Franchise.system_id)
                .filter(models.Franchise.collection_id == collection_id)
                .all()
            ],
            None,
        )

    counts = _type_counts(db, franchise_ids, series_ids)
    if source != RELEASE_SOURCE and sum(1 for n in counts.values() if n) < 2:
        raise HTTPException(
            status_code=400,
            detail=(
                "A per-type order needs media entries of at least 2 media "
                "types under the owner."
            ),
        )
    wanted = BUILT_IN_KINDS[source]["media_types"]
    count = sum(n for t, n in counts.items() if wanted is None or t in wanted)
    if count < MIN_ENTRIES_FOR_RELEASE:
        raise HTTPException(
            status_code=400,
            detail=(
                f"A built-in order needs at least {MIN_ENTRIES_FOR_RELEASE} "
                "media entries in scope. A single work has nothing to order."
            ),
        )

    new_list = _create_release_list(
        db, franchise_id, collection_id, series_id, source
    )
    db.add(new_list)
    db.commit()
    db.refresh(new_list)
    return _with_count(db, new_list)


@router.post("/lists/release/backfill", summary="Backfill Built-in Orders")
def backfill_release_lists(
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Brings every owner's built-in orders in line with what it holds. Safe to
    re-run, and hand-built orders are never touched.

    Created: Release Order for every franchise, series and collection with
    MIN_ENTRIES_FOR_RELEASE media entries; a per-type order for every
    franchise and series holding media entries of 2+ media types, per type
    with MIN_ENTRIES_FOR_RELEASE of its own.

    Removed, with their follows and skips (ON DELETE CASCADE): a per-type
    order its owner no longer qualifies for, any per-type order on a
    collection, and every built-in order on an opted-out collection, its
    franchises and their series.

    Counted, once per owner: owners left without Release Order for holding
    under MIN_ENTRIES_FOR_RELEASE media entries (`skipped_too_small`), and
    owners given nothing because of an opt-out (`skipped_opted_out`).
    """
    existing = (
        db.query(models.OrderList)
        .filter(models.OrderList.auto_source.isnot(None))
        .all()
    )
    owned = {
        (row.franchise_id, row.collection_id, row.series_id, row.auto_source)
        for row in existing
    }

    # Media entries per franchise and per series, split by media type. The
    # parent links live on `media`, which also carries media_type, so this is
    # two grouped queries in total rather than two per table.
    by_franchise: dict = {}
    by_series: dict = {}
    for media_type, franchise_id, count in (
        db.query(
            models.Media.media_type,
            models.Media.franchise_id,
            func.count(models.Media.system_id),
        )
        .group_by(models.Media.media_type, models.Media.franchise_id)
        .all()
    ):
        if franchise_id is not None:
            by_franchise.setdefault(franchise_id, {})[media_type] = count

    for media_type, series_key, count in (
        db.query(
            models.Media.media_type,
            models.Media.series_id,
            func.count(models.Media.system_id),
        )
        .group_by(models.Media.media_type, models.Media.series_id)
        .all()
    ):
        if series_key is not None:
            by_series.setdefault(series_key, {})[media_type] = count

    # An opted-out collection blocks itself, its franchises and their series.
    blocked_collections = {
        row[0]
        for row in db.query(models.Collection.system_id)
        .filter(models.Collection.no_built_in_orders.is_(True))
        .all()
    }
    members_by_collection: dict = {}
    for fid, cid in (
        db.query(models.Franchise.system_id, models.Franchise.collection_id)
        .filter(models.Franchise.collection_id.isnot(None))
        .all()
    ):
        members_by_collection.setdefault(cid, []).append(fid)
    blocked_franchises = {
        fid
        for cid in blocked_collections
        for fid in members_by_collection.get(cid, [])
    }
    blocked_series = {
        row[0]
        for row in db.query(models.Series.system_id)
        .filter(models.Series.franchise_id.in_(list(blocked_franchises)))
        .all()
    } if blocked_franchises else set()

    def collection_counts(collection_id) -> dict:
        totals: dict = {}
        for fid in members_by_collection.get(collection_id, []):
            for media_type, n in by_franchise.get(fid, {}).items():
                totals[media_type] = totals.get(media_type, 0) + n
        return totals

    # What each owner should hold: (franchise_id, collection_id, series_id)
    # -> the set of sources. A blocked owner should hold none.
    expected: dict = {}
    created = 0
    skipped_too_small = 0
    skipped_opted_out = 0

    owners = (
        [((fid, None, None), counts, fid in blocked_franchises, True)
         for fid, counts in by_franchise.items()]
        + [((None, None, sid), counts, sid in blocked_series, True)
           for sid, counts in by_series.items()]
        + [((None, cid, None), collection_counts(cid), opted_out, False)
           for cid, opted_out in db.query(
               models.Collection.system_id, models.Collection.no_built_in_orders
           ).all()]
    )
    for key, counts, blocked, per_type in owners:
        if blocked:
            expected[key] = set()
            skipped_opted_out += 1
            continue
        sources = _qualifying_sources(counts, per_type=per_type)
        expected[key] = sources
        if RELEASE_SOURCE not in sources:
            skipped_too_small += 1
        franchise_id, collection_id, series_id = key
        for source in sorted(sources):
            if (franchise_id, collection_id, series_id, source) in owned:
                continue
            db.add(
                _create_release_list(
                    db,
                    franchise_id=franchise_id,
                    collection_id=collection_id,
                    series_id=series_id,
                    source=source,
                )
            )
            created += 1

    # Built-ins that should not exist. Release Order on an owner that merely
    # shrank below the minimum stays; per-type orders and opted-out owners'
    # orders go.
    removed = 0
    for row in existing:
        if row.auto_source not in BUILT_IN_KINDS:
            continue
        key = (row.franchise_id, row.collection_id, row.series_id)
        should_hold = expected.get(key, set())
        blocked = (
            row.collection_id in blocked_collections
            or row.franchise_id in blocked_franchises
            or row.series_id in blocked_series
        )
        if row.auto_source in should_hold:
            continue
        if row.auto_source == RELEASE_SOURCE and not blocked:
            continue
        db.delete(row)
        removed += 1

    db.commit()
    return {
        "status": "success",
        "created": created,
        "removed": removed,
        "skipped_too_small": skipped_too_small,
        "skipped_opted_out": skipped_opted_out,
    }


@router.put(
    "/lists/{system_id}",
    response_model=schemas.OrderListResponse,
    summary="Update Order",
)
def update_order_list(
    system_id: str,
    payload: schemas.OrderListUpdate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Fully updates an order's metadata."""
    db_list = _get_list_or_404(db, system_id)

    update_data = payload.model_dump(exclude_unset=True)
    _reject_owner_change(db_list, update_data)
    for key, value in update_data.items():
        setattr(db_list, key, value)

    _validate_owner(db_list.franchise_id, db_list.collection_id, db_list.series_id)
    _enforce_single_winners(db, db_list)

    db_list.updated_at = get_taipei_now()
    db.commit()
    db.refresh(db_list)
    return _with_count(db, db_list)


@router.patch(
    "/lists/{system_id}",
    response_model=schemas.OrderListResponse,
    summary="Patch Order",
)
def patch_order_list(
    system_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Partially updates an order (used for quick inline edits)."""
    db_list = _get_list_or_404(db, system_id)

    _reject_owner_change(db_list, payload)
    apply_column_patch(db_list, payload)

    _validate_owner(db_list.franchise_id, db_list.collection_id, db_list.series_id)
    _enforce_single_winners(db, db_list)

    db_list.updated_at = get_taipei_now()
    db.commit()
    db.refresh(db_list)
    return _with_count(db, db_list)


@router.delete("/lists/{system_id}", summary="Delete Order")
def delete_order_list(
    system_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Permanently deletes an order. Its items go with it via ON DELETE
    CASCADE; the referenced media entries are of course untouched.
    """
    db_list = _get_list_or_404(db, system_id)

    db.delete(db_list)
    db.commit()
    return {"status": "success", "message": "Order deleted successfully."}


def _steps_to_copy(db: Session, source: models.OrderList) -> List[dict]:
    """
    The source's steps as plain field dicts, ready to become new item rows.

    A generated list has no order_item rows to read, so its steps are
    computed the same way a read computes them. They carry no range, rung or
    note, so only the three fields a generated step actually has are taken.
    """
    if source.auto_source:
        generated = build_release_items(db, **_generated_scope(db, source))
        return [
            {
                "position": step["position"],
                "media_type": step["media_type"],
                "entry_id": step["entry_id"],
            }
            for step in generated
        ]

    return [
        {
            "position": item.position,
            "media_type": item.media_type,
            "entry_id": item.entry_id,
            "ep_start": item.ep_start,
            "ep_end": item.ep_end,
            "importance": item.importance,
            "note": item.note,
        }
        for item in source.items
    ]


@router.post(
    "/lists/{system_id}/duplicate",
    response_model=schemas.OrderListResponse,
    summary="Duplicate Order",
)
def duplicate_order_list(
    system_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Copies an order and its steps into a new, editable list.

    The copy keeps the source's owner, type, note and sort_index, so it lands
    beside the original wherever orders are listed. Both winner flags are
    cleared: a copy must never take the default or most-recommended slot from
    the list it was made from.

    Deliberately not guarded by _reject_if_generated. This is the one place a
    built-in order becomes editable - its generated steps are written out as
    real rows and auto_source is dropped, which is the main reason to
    duplicate one at all.
    """
    source = _get_list_or_404(db, system_id)

    try:
        new_list = models.OrderList(
            system_id=uuid.uuid4(),
            franchise_id=source.franchise_id,
            collection_id=source.collection_id,
            series_id=source.series_id,
            list_name=f"{source.display_name} (Copy)",
            list_type=source.list_type,
            remark=source.remark,
            sort_index=source.sort_index,
            is_default=False,
            is_most_recommended=False,
            # Always a hand-built list, whatever the source was.
            auto_source=None,
            created_at=get_taipei_now(),
            updated_at=get_taipei_now(),
        )
        db.add(new_list)
        db.flush()

        for step in _steps_to_copy(db, source):
            db.add(
                models.OrderItem(
                    system_id=uuid.uuid4(),
                    list_id=new_list.system_id,
                    created_at=get_taipei_now(),
                    updated_at=get_taipei_now(),
                    **step,
                )
            )

        db.commit()
        db.refresh(new_list)
        return _with_count(db, new_list)
    except Exception as e:
        logger.error("CRITICAL ERROR duplicating order: %s", str(e), exc_info=True)
        db.rollback()
        raise HTTPException(
            status_code=500, detail=f"Database Insertion Error: {str(e)}"
        )


# ==========================================
# PROTECTED ITEM WRITES (Admin Only)
# ==========================================


@router.post(
    "/lists/{system_id}/items",
    response_model=schemas.OrderItemResponse,
    summary="Add Order Item",
)
def create_order_item(
    system_id: str,
    payload: schemas.OrderItemCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Adds a step to an order. Appends unless `position` is given, which
    slots the item in without renumbering (positions are floats). A step
    naming a `section_id` appends to the end of that part rather than the end
    of the list, so the part stays contiguous.

    The same entry may be added more than once - that is how a split run
    (A ep 1-10 -> B -> A ep 11-12) is expressed.
    """
    db_list = _get_list_or_404(db, system_id)
    _reject_if_generated(db_list)
    _validate_entry(db, payload.media_type, payload.entry_id, admin)
    _validate_importance(payload.importance)
    _validate_section(db, db_list, payload.section_id)
    _validate_range(
        db, payload.media_type, payload.entry_id, payload.ep_start, payload.ep_end
    )

    data = payload.model_dump(exclude_unset=True)
    if data.get("position") is None:
        data["position"] = _append_position(
            db, db_list.system_id, data.get("section_id")
        )

    new_item = models.OrderItem(
        **data,
        system_id=uuid.uuid4(),
        list_id=db_list.system_id,
        created_at=get_taipei_now(),
        updated_at=get_taipei_now(),
    )
    db.add(new_item)
    db.commit()
    db.refresh(new_item)
    return new_item


@router.put(
    "/items/{item_id}",
    response_model=schemas.OrderItemResponse,
    summary="Update Order Item",
)
def update_order_item(
    item_id: str,
    payload: schemas.OrderItemUpdate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Fully updates one step of an order."""
    db_item = _get_item_or_404(db, item_id)
    _reject_if_generated(db_item.parent_list)

    update_data = payload.model_dump(exclude_unset=True)
    if "importance" in update_data:
        _validate_importance(update_data["importance"], db_item)
    # Checked on the merged step, and only when the save touches the range or
    # the media entry: a stored range the save leaves as it is passes.
    if any(key in update_data for key in _RANGE_KEYS):
        merged = {key: update_data.get(key, getattr(db_item, key)) for key in _RANGE_KEYS}
        _validate_range(db, **merged)
    for key, value in update_data.items():
        setattr(db_item, key, value)

    _validate_entry(db, db_item.media_type, db_item.entry_id, admin)
    _validate_section(db, db_item.parent_list, db_item.section_id)

    db_item.updated_at = get_taipei_now()
    db.commit()
    db.refresh(db_item)
    return db_item


@router.patch(
    "/items/{item_id}",
    response_model=schemas.OrderItemResponse,
    summary="Patch Order Item",
)
def patch_order_item(
    item_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Partially updates a step (episode range, importance, note). A raw
    dict, so below 0 is checked here rather than by OrderItemUpdate."""
    db_item = _get_item_or_404(db, item_id)
    _reject_if_generated(db_item.parent_list)
    problem = below_zero_problem(payload)
    if problem:
        raise HTTPException(status_code=422, detail=problem)

    if "importance" in payload:
        _validate_importance(payload["importance"], db_item)
    if any(key in payload for key in _RANGE_KEYS):
        for key in ("ep_start", "ep_end"):
            if key in payload:
                payload[key] = _range_number(payload[key])
        merged = {key: payload.get(key, getattr(db_item, key)) for key in _RANGE_KEYS}
        _validate_range(db, **merged)
    apply_column_patch(db_item, payload)

    _validate_entry(db, db_item.media_type, db_item.entry_id, admin)
    _validate_section(db, db_item.parent_list, db_item.section_id)

    db_item.updated_at = get_taipei_now()
    db.commit()
    db.refresh(db_item)
    return db_item


@router.delete("/items/{item_id}", summary="Delete Order Item")
def delete_order_item(
    item_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Removes one step from an order. The media entry is not touched."""
    db_item = _get_item_or_404(db, item_id)
    _reject_if_generated(db_item.parent_list)
    _validate_entry(db, db_item.media_type, db_item.entry_id, admin)
    db.delete(db_item)
    db.commit()
    return {"status": "success", "message": "Order item deleted successfully."}


@router.put(
    "/lists/{system_id}/reorder",
    response_model=schemas.OrderListDetailResponse,
    summary="Reorder Order Items",
)
def reorder_order_items(
    system_id: str,
    payload: schemas.OrderReorder,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Renumbers positions to 1..N in the order the item ids are given, and
    optionally re-files each step into a part at the same time.

    This is what drag-and-drop commits. The payload must name every item in the
    list exactly once - a partial payload would silently leave stale positions.

    `section_ids`, when given, runs parallel to `item_ids`: one entry per step,
    None for unfiled. Dragging a step across a part boundary changes its order
    and its part in one gesture, so both land in one request.

    `section_positions`, when given, places every part of the list in the same
    commit - what moving a part sends, since an empty part has no steps to
    carry it and is drawn wherever its own position falls among the steps.

    The resulting order must keep every part contiguous. A part interrupted by
    a step filed elsewhere would draw as two boxes carrying one name, so it is
    refused here rather than rendered.
    """
    db_list = _get_list_or_404(db, system_id)
    _reject_if_generated(db_list)

    items = (
        db.query(models.OrderItem)
        .filter(models.OrderItem.list_id == db_list.system_id)
        .all()
    )
    by_id = {item.system_id: item for item in items}

    if len(payload.item_ids) != len(set(payload.item_ids)):
        raise HTTPException(status_code=400, detail="Duplicate item ids in payload.")
    if set(payload.item_ids) != set(by_id):
        raise HTTPException(
            status_code=400,
            detail="Reorder payload must list every item of this order exactly once.",
        )

    section_ids = payload.section_ids
    if section_ids is not None:
        if len(section_ids) != len(payload.item_ids):
            raise HTTPException(
                status_code=400,
                detail="section_ids must have one entry per item id.",
            )
        # Validated before anything is written: a foreign part id half way
        # through the payload must not leave the first half already moved.
        for section_id in set(section_ids):
            _validate_section(db, db_list, section_id)

    # Parts are placed in the same commit as the steps, so moving a part is
    # one request: a part's steps move with the item order, and an empty part
    # moves by its own position. Validated like the section reorder - every
    # part of this list exactly once - and before anything is written.
    sections_by_id = {}
    if payload.section_positions is not None:
        named = [entry.section_id for entry in payload.section_positions]
        sections_by_id = {
            section.system_id: section
            for section in db.query(models.OrderSection)
            .filter(models.OrderSection.list_id == db_list.system_id)
            .all()
        }
        if len(named) != len(set(named)):
            raise HTTPException(
                status_code=400, detail="Duplicate section ids in payload."
            )
        if set(named) != set(sections_by_id):
            raise HTTPException(
                status_code=400,
                detail=(
                    "section_positions must list every section of this "
                    "order exactly once."
                ),
            )

    # Contiguity is checked against the *prospective* order, before a single
    # row is touched. Writing first and rolling back would work against the
    # database but would also discard whatever else the caller's transaction
    # was holding, so the check runs on plain tuples instead.
    prospective = [
        SimpleNamespace(
            section_id=(
                section_ids[index] if section_ids is not None
                else by_id[item_id].section_id
            )
        )
        for index, item_id in enumerate(payload.item_ids)
    ]
    broken = first_section_break(prospective)
    if broken is not None:
        raise HTTPException(
            status_code=400,
            detail=(
                "A part's steps must be adjacent; "
                f"part {broken} would be split by this order."
            ),
        )

    for index, item_id in enumerate(payload.item_ids, start=1):
        item = by_id[item_id]
        item.position = float(index)
        if section_ids is not None:
            item.section_id = section_ids[index - 1]
        item.updated_at = get_taipei_now()

    for entry in payload.section_positions or []:
        section = sections_by_id[entry.section_id]
        section.position = entry.position
        section.updated_at = get_taipei_now()

    db_list.updated_at = get_taipei_now()
    db.commit()

    # Filtered as a read is: the reply never names a step the editor may not see.
    return get_order_list(system_id, db, viewer=admin)


# ==========================================
# SECTIONS
# ==========================================


@router.post(
    "/lists/{system_id}/sections",
    response_model=schemas.OrderSectionResponse,
    summary="Add Order Section",
)
def create_order_section(
    system_id: str,
    payload: schemas.OrderSectionCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Adds a part to an order. Appends unless `position` is given.

    Sections are the tier a long guide is authored in - "Part 3 - X of Swords"
    - and are reordered and renamed as a unit, independently of the steps
    filed under them.
    """
    db_list = _get_list_or_404(db, system_id)
    _reject_if_generated(db_list)

    data = payload.model_dump(exclude_unset=True)
    if data.get("position") is None:
        data["position"] = _next_section_position(db, db_list.system_id)

    new_section = models.OrderSection(
        **data,
        system_id=uuid.uuid4(),
        list_id=db_list.system_id,
        created_at=get_taipei_now(),
        updated_at=get_taipei_now(),
    )
    db.add(new_section)
    db.commit()
    db.refresh(new_section)
    return new_section


@router.put(
    "/sections/{section_id}",
    response_model=schemas.OrderSectionResponse,
    summary="Update Order Section",
)
def update_order_section(
    section_id: str,
    payload: schemas.OrderSectionUpdate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Fully updates one part of an order."""
    db_section = _get_section_or_404(db, section_id)
    _reject_if_generated(db_section.parent_list)

    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(db_section, key, value)

    db_section.updated_at = get_taipei_now()
    db.commit()
    db.refresh(db_section)
    return db_section


@router.patch(
    "/sections/{section_id}",
    response_model=schemas.OrderSectionResponse,
    summary="Patch Order Section",
)
def patch_order_section(
    section_id: str,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Partially updates a part (name, position, remark)."""
    db_section = _get_section_or_404(db, section_id)
    _reject_if_generated(db_section.parent_list)

    apply_column_patch(db_section, payload)

    db_section.updated_at = get_taipei_now()
    db.commit()
    db.refresh(db_section)
    return db_section


@router.delete("/sections/{section_id}", summary="Delete Order Section")
def delete_order_section(
    section_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Removes one part. Its steps are NOT removed - `section_id` is SET NULL, so
    they stay in the order and become ungrouped, the same way a deleted
    Collection leaves its franchises uncollected.
    """
    db_section = _get_section_or_404(db, section_id)
    _reject_if_generated(db_section.parent_list)
    db.delete(db_section)
    db.commit()
    return {
        "status": "success",
        "message": "Order section deleted; its steps are now ungrouped.",
    }


# ==========================================
# FOLLOWS
# ==========================================
#
# A member follows at most one order per group and reads where they stand in
# it. Every route needs `self.list` - the capability a plan queue or a
# personal list needs - and acts on the caller's own rows only, so an
# administrative account, which holds no self.* grant, is refused like a
# guest. require_permission answers 401, never 403.

require_self_list = require_permission(PERM_SELF_LIST)

_OWNER_TIERS = (
    ("franchise_id", "franchise", models.Franchise),
    ("series_id", "series", models.Series),
    ("collection_id", "collection", models.Collection),
)


def _owner_of(db: Session, db_list: models.OrderList) -> dict:
    """The group an order belongs to, named for display and for a link."""
    for column, tier, model in _OWNER_TIERS:
        owner_id = getattr(db_list, column)
        if owner_id is None:
            continue
        owner = db.get(model, owner_id)
        return {
            "tier": tier,
            "system_id": owner_id,
            "public_id": getattr(owner, "public_id", None),
            "display_name": getattr(owner, "display_name", None),
        }
    # Unreachable while ck_order_list_single_owner holds.
    raise HTTPException(status_code=500, detail="Order has no owner.")


def _follow_steps(
    db: Session, db_list: models.OrderList, viewer, follow=None
) -> List[dict]:
    """
    The order's steps as the viewer sees them, each with its state and, when
    `follow` is given, whether the follower has marked it to skip.

    Only the fields a follower's views draw are kept; the entries' public_id
    and the parts' names are looked up once for the whole order.
    """
    resolved = _resolved_steps(db, db_list, viewer)
    entry_ids = {s["entry_id"] for s in resolved if s.get("entry_id")}
    public_ids = {}
    if entry_ids:
        public_ids = dict(
            db.query(models.Media.system_id, models.Media.public_id)
            .filter(models.Media.system_id.in_(list(entry_ids)))
            .all()
        )
    section_names = dict(
        db.query(
            models.OrderSection.system_id, models.OrderSection.section_name
        )
        .filter(models.OrderSection.list_id == db_list.system_id)
        .all()
    )
    steps = [
        {
            "step_id": s.get("system_id"),
            "media_type": s.get("media_type"),
            "entry_id": s.get("entry_id"),
            "public_id": public_ids.get(s.get("entry_id")),
            "display_name": s.get("display_name"),
            "ep_start": s.get("ep_start"),
            "ep_end": s.get("ep_end"),
            "importance": s.get("importance"),
            "note": s.get("note"),
            "section_name": section_names.get(s.get("section_id")),
            "released": s.get("released"),
        }
        for s in resolved
    ]
    rows = follow_progress.list_rows_for(db, viewer.user_id, entry_ids)
    return follow_progress.annotate_states(steps, rows, _skipped_ids(follow))


def _skipped_ids(follow) -> set:
    """step_id of every step the follow skips; empty for no follow."""
    if follow is None:
        return set()
    return {skip.step_id for skip in follow.skips}


def _follow_heading(
    db: Session, db_list: models.OrderList, follow: models.OrderFollow
) -> dict:
    return {
        "list": {
            "system_id": db_list.system_id,
            "public_id": db_list.public_id,
            "list_name": db_list.list_name,
            "auto_source": db_list.auto_source,
        },
        "owner": _owner_of(db, db_list),
        "importance": normalize_importance(follow.importance),
    }


def _follow_summary(
    db: Session, db_list: models.OrderList, follow: models.OrderFollow, viewer
) -> dict:
    states = _follow_steps(db, db_list, viewer, follow)
    return {
        **_follow_heading(db, db_list, follow),
        "skipped": sorted(_skipped_ids(follow), key=str),
        **follow_progress.summarize(states, follow.importance),
    }


def _followed_lists(db: Session, viewer) -> List[tuple]:
    """
    The caller's (order, follow) pairs, oldest follow first, without those
    whose owning group the session's mode hides. The follow row stays; a wider
    mode lists it again.
    """
    return (
        _visible_lists(db.query(models.OrderList), db, viewer)
        .join(
            models.OrderFollow,
            models.OrderFollow.list_id == models.OrderList.system_id,
        )
        .add_entity(models.OrderFollow)
        .filter(models.OrderFollow.user_id == viewer.user_id)
        .order_by(models.OrderFollow.created_at.asc())
        .all()
    )


def _own_follow_or_404(
    db: Session, db_list: models.OrderList, viewer
) -> models.OrderFollow:
    """The caller's follow of this order. 404 when they do not follow it."""
    follow = (
        db.query(models.OrderFollow)
        .filter(
            models.OrderFollow.user_id == viewer.user_id,
            models.OrderFollow.list_id == db_list.system_id,
        )
        .first()
    )
    if follow is None:
        raise HTTPException(status_code=404, detail="Not following this order.")
    return follow


@router.get(
    "/follows",
    response_model=List[schemas.OrderFollowSummary],
    summary="My Followed Orders",
)
def get_my_follows(
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_self_list),
):
    """Every order the caller follows, with done / total, now and up next."""
    return [
        _follow_summary(db, db_list, follow, viewer)
        for db_list, follow in _followed_lists(db, viewer)
    ]


@router.get(
    "/follows/entry/{entry_id}",
    response_model=List[schemas.OrderEntryFollow],
    summary="My Followed Orders Containing an Entry",
)
def get_my_follows_for_entry(
    entry_id: uuid.UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_self_list),
):
    """
    The followed orders that step through `entry_id`, each occurrence with
    what is next from it and the lookahead behind that. Empty when no followed
    order contains the entry.
    """
    contexts = []
    for db_list, follow in _followed_lists(db, viewer):
        states = _follow_steps(db, db_list, viewer, follow)
        occurrences = follow_progress.occurrences_of(
            states, entry_id, follow.importance
        )
        if not occurrences:
            continue
        contexts.append(
            {
                **_follow_heading(db, db_list, follow),
                "total": len(states),
                "occurrences": occurrences,
            }
        )
    return contexts


@router.put(
    "/lists/{system_id}/follow",
    response_model=schemas.OrderFollowSummary,
    summary="Follow Order",
)
def follow_order(
    system_id: str,
    payload: Optional[schemas.OrderFollowRequest] = Body(None),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_self_list),
):
    """
    Follows the order, replacing whichever order of the same group the caller
    followed before. Idempotent: following the followed order changes nothing
    but the importance, when the body names one.

    The body's `importance` sets the follow's rung; omitted, a new follow is
    "Normal" and an existing one keeps its own. Replacing the group's follow
    drops its skips, which named the other order's steps.
    """
    importance = payload.importance if payload is not None else None
    db_list = _get_visible_list_or_404(db, system_id, viewer)
    owner = {column: getattr(db_list, column) for column in _OWNER_COLUMNS}

    existing = (
        db.query(models.OrderFollow)
        .filter(
            models.OrderFollow.user_id == viewer.user_id,
            *(
                getattr(models.OrderFollow, column).is_(None)
                if value is None
                else getattr(models.OrderFollow, column) == value
                for column, value in owner.items()
            ),
        )
        .first()
    )
    _validate_importance(importance, existing, record="order-follow")
    if existing is None:
        existing = models.OrderFollow(
            user_id=viewer.user_id,
            list_id=db_list.system_id,
            importance=importance or DEFAULT_IMPORTANCE,
            **owner,
        )
        db.add(existing)
    else:
        if existing.list_id != db_list.system_id:
            # The group's one row is repointed rather than deleted and
            # inserted again, so uq_order_follow_group is never in question.
            # Its skips named the other order's steps, so they go.
            existing.list_id = db_list.system_id
            existing.skips.clear()
            existing.updated_at = get_taipei_now()
        if importance is not None and importance != existing.importance:
            existing.importance = importance
            existing.updated_at = get_taipei_now()
    db.commit()
    db.refresh(existing)
    return _follow_summary(db, db_list, existing, viewer)


@router.delete("/lists/{system_id}/follow", summary="Unfollow Order")
def unfollow_order(
    system_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_self_list),
):
    """Stops following the order. 404 when the caller does not follow it."""
    db_list = _get_visible_list_or_404(db, system_id, viewer)
    deleted = (
        db.query(models.OrderFollow)
        .filter(
            models.OrderFollow.user_id == viewer.user_id,
            models.OrderFollow.list_id == db_list.system_id,
        )
        .delete(synchronize_session=False)
    )
    if not deleted:
        raise HTTPException(status_code=404, detail="Not following this order.")
    db.commit()
    return {"status": "success", "message": "Unfollowed."}


def _order_step_or_404(
    db: Session, db_list: models.OrderList, step_id: uuid.UUID, viewer
) -> dict:
    """
    The order's step `step_id`, as the guide resolves it for this viewer.

    A step the viewer's mode hides is as unknown as one that is not in the
    order at all: both answer 404.
    """
    for step in _resolved_steps(db, db_list, viewer):
        if step.get("system_id") == step_id:
            return step
    raise HTTPException(status_code=404, detail="No such step in this order.")


def _skip_columns(db_list: models.OrderList, step_id: uuid.UUID) -> dict:
    """How a skip names its step: the order_item, or a generated step's entry."""
    if db_list.auto_source:
        return {"item_id": None, "media_id": step_id}
    return {"item_id": step_id, "media_id": None}


@router.put(
    "/lists/{system_id}/follow/skips/{step_id}",
    response_model=schemas.OrderFollowSummary,
    summary="Skip a Step of a Followed Order",
)
def skip_step(
    system_id: str,
    step_id: uuid.UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_self_list),
):
    """
    Marks one step of an order the caller follows to skip, so it is never
    their next step. Idempotent. 404 when the caller does not follow the
    order, or the step is not one of its steps.
    """
    db_list = _get_visible_list_or_404(db, system_id, viewer)
    follow = _own_follow_or_404(db, db_list, viewer)
    _order_step_or_404(db, db_list, step_id, viewer)
    if step_id not in _skipped_ids(follow):
        follow.skips.append(
            models.OrderFollowSkip(**_skip_columns(db_list, step_id))
        )
        db.commit()
        db.refresh(follow)
    return _follow_summary(db, db_list, follow, viewer)


@router.delete(
    "/lists/{system_id}/follow/skips/{step_id}",
    response_model=schemas.OrderFollowSummary,
    summary="Stop Skipping a Step of a Followed Order",
)
def unskip_step(
    system_id: str,
    step_id: uuid.UUID,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(require_self_list),
):
    """
    Clears the caller's skip mark on one step. Idempotent: a step that is not
    skipped stays not skipped. 404 when the caller does not follow the order.
    """
    db_list = _get_visible_list_or_404(db, system_id, viewer)
    follow = _own_follow_or_404(db, db_list, viewer)
    for skip in list(follow.skips):
        if skip.step_id == step_id:
            follow.skips.remove(skip)
    db.commit()
    db.refresh(follow)
    return _follow_summary(db, db_list, follow, viewer)
