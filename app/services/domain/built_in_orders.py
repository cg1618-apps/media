"""
Built-in orders: which ones each owner holds, kept in step with what it holds.

A built-in order is an order_list row with an `auto_source`; its steps are
generated on read (order.build_release_items), so the only thing kept here is
whether the row exists. Every save of a media entry rebuilds its franchise's,
series' and collection's; every group save the groups it touches; every
type's Sync the owners holding that type's media entries. There is no button
of its own.

Created: Release Order for every franchise, series and collection with
MIN_ENTRIES_FOR_RELEASE media entries; a per-type order for every franchise
and series holding media entries of 2+ media types, per type with
MIN_ENTRIES_FOR_RELEASE of its own.

Removed, with their follows and skips (ON DELETE CASCADE): a per-type order
its owner no longer qualifies for, any per-type order on a collection, and
every built-in order on an opted-out collection, its franchises and their
series. A Release Order whose owner merely shrank below the minimum is kept.
Hand-built orders are never touched.
"""

import uuid
from typing import Any, Iterable, Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app import models
from app.database import get_taipei_now
from app.utils.media_resolver import MEDIA_TABLES

RELEASE_SOURCE = "release"


def per_type_source(media_type: str) -> str:
    """The auto_source of one media type's built-in order: release-<type key>."""
    return f"release-{media_type}"


# The built-in orders, by auto_source. Each says how it is named and which
# media types it draws on; None means every type. Release Order spans the
# owner; each per-type order holds one media type's media entries.
BUILT_IN_KINDS = {
    RELEASE_SOURCE: {"name": "Release Order", "media_types": None},
    **{
        per_type_source(media_type): {
            "name": f"Release Order ({ref.label})",
            "media_types": [media_type],
        }
        for media_type, ref in MEDIA_TABLES.items()
    },
}

# The per-type sources, by the media type each one holds.
PER_TYPE_SOURCES = {media_type: per_type_source(media_type) for media_type in MEDIA_TABLES}

# A franchise holding a single work - one movie, one TV series, one book - has
# nothing to put in an order. Below this, a release order is just noise. A
# per-type order needs this many media entries of its own type.
MIN_ENTRIES_FOR_RELEASE = 2


def qualifying_sources(counts: dict, per_type: bool = True) -> set:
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


def new_built_in_order(
    franchise_id=None, collection_id=None, series_id=None, source=RELEASE_SOURCE
) -> models.OrderList:
    """One built-in order row. No items are stored; the steps are computed."""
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


def _ids(values: Optional[Iterable[Any]]) -> Optional[set]:
    """None stays None (every owner); anything else as a set, blanks dropped."""
    if values is None:
        return None
    return {v for v in values if v is not None}


def _counts_by(db: Session, column, ids: Optional[set]) -> dict:
    """{owner id: {media type: media entries}} over `column` (franchise_id or
    series_id), for `ids` - every owner when None."""
    query = db.query(
        models.Media.media_type, column, func.count(models.Media.system_id)
    ).filter(column.isnot(None))
    if ids is not None:
        if not ids:
            return {}
        query = query.filter(column.in_(ids))
    out: dict = {}
    for media_type, owner_id, count in query.group_by(models.Media.media_type, column):
        out.setdefault(owner_id, {})[media_type] = count
    return out


def sync_built_in_orders(
    db: Session,
    *,
    franchise_ids: Optional[Iterable[Any]] = None,
    series_ids: Optional[Iterable[Any]] = None,
    collection_ids: Optional[Iterable[Any]] = None,
) -> dict:
    """
    Create the missing built-ins and remove the ones that should not exist,
    for the owners named - every owner when none of the three is given.
    Flushes, never commits.

    Returns {"created", "removed", "skipped_too_small", "skipped_opted_out"};
    the two skips are counted once per owner: left without Release Order for
    holding under MIN_ENTRIES_FOR_RELEASE media entries, and given nothing
    because of an opt-out.
    """
    everything = franchise_ids is None and series_ids is None and collection_ids is None
    if everything:
        f_ids = s_ids = c_ids = None
    else:
        f_ids, s_ids, c_ids = _ids(franchise_ids or ()), _ids(series_ids or ()), _ids(collection_ids or ())

    existing_query = db.query(models.OrderList).filter(models.OrderList.auto_source.isnot(None))
    if not everything:
        if not (f_ids or s_ids or c_ids):
            return {"created": 0, "removed": 0, "skipped_too_small": 0, "skipped_opted_out": 0}
        existing_query = existing_query.filter(
            or_(
                models.OrderList.franchise_id.in_(f_ids or [None]),
                models.OrderList.series_id.in_(s_ids or [None]),
                models.OrderList.collection_id.in_(c_ids or [None]),
            )
        )
    existing = existing_query.all()
    owned = {
        (row.franchise_id, row.collection_id, row.series_id, row.auto_source)
        for row in existing
    }

    by_franchise = _counts_by(db, models.Media.franchise_id, f_ids)
    by_series = _counts_by(db, models.Media.series_id, s_ids)

    # Every collection named, with its opt-out, and the franchises it holds.
    collection_query = db.query(
        models.Collection.system_id, models.Collection.no_built_in_orders
    )
    if c_ids is not None:
        collection_query = collection_query.filter(
            models.Collection.system_id.in_(c_ids or [None])
        )
    collections = dict(collection_query.all())
    members_by_collection: dict = {}
    member_query = db.query(models.Franchise.system_id, models.Franchise.collection_id).filter(
        models.Franchise.collection_id.isnot(None)
    )
    if c_ids is not None:
        member_query = member_query.filter(models.Franchise.collection_id.in_(c_ids or [None]))
    for fid, cid in member_query.all():
        members_by_collection.setdefault(cid, []).append(fid)
    member_counts = _counts_by(
        db,
        models.Media.franchise_id,
        None if c_ids is None else {f for fs in members_by_collection.values() for f in fs},
    )

    def collection_counts(collection_id) -> dict:
        totals: dict = {}
        for fid in members_by_collection.get(collection_id, []):
            for media_type, n in member_counts.get(fid, {}).items():
                totals[media_type] = totals.get(media_type, 0) + n
        return totals

    # An opted-out collection blocks itself, its franchises and their series.
    blocked_collections = {
        cid
        for (cid,) in db.query(models.Collection.system_id).filter(
            models.Collection.no_built_in_orders.is_(True)
        )
    }
    franchise_query = db.query(models.Franchise.system_id).filter(
        models.Franchise.collection_id.in_(blocked_collections or [None])
    )
    blocked_franchises = {fid for (fid,) in franchise_query}
    blocked_series = {
        sid
        for (sid,) in db.query(models.Series.system_id).filter(
            models.Series.franchise_id.in_(blocked_franchises or [None])
        )
    }

    franchise_keys = set(by_franchise) | (f_ids or set())
    series_keys = set(by_series) | (s_ids or set())
    owners = (
        [((fid, None, None), by_franchise.get(fid, {}), fid in blocked_franchises, True)
         for fid in franchise_keys]
        + [((None, None, sid), by_series.get(sid, {}), sid in blocked_series, True)
           for sid in series_keys]
        + [((None, cid, None), collection_counts(cid), bool(opted_out), False)
           for cid, opted_out in collections.items()]
    )

    expected: dict = {}
    created = skipped_too_small = skipped_opted_out = 0
    for key, counts, blocked, per_type in owners:
        if blocked:
            expected[key] = set()
            skipped_opted_out += 1
            continue
        sources = qualifying_sources(counts, per_type=per_type)
        expected[key] = sources
        if RELEASE_SOURCE not in sources:
            skipped_too_small += 1
        franchise_id, collection_id, series_id = key
        for source in sorted(sources):
            if (franchise_id, collection_id, series_id, source) in owned:
                continue
            db.add(
                new_built_in_order(
                    franchise_id=franchise_id,
                    collection_id=collection_id,
                    series_id=series_id,
                    source=source,
                )
            )
            created += 1

    removed = 0
    for row in existing:
        if row.auto_source not in BUILT_IN_KINDS:
            continue
        key = (row.franchise_id, row.collection_id, row.series_id)
        if row.auto_source in expected.get(key, set()):
            continue
        blocked = (
            row.collection_id in blocked_collections
            or row.franchise_id in blocked_franchises
            or row.series_id in blocked_series
        )
        if row.auto_source == RELEASE_SOURCE and not blocked:
            continue
        db.delete(row)
        removed += 1

    db.flush()
    return {
        "created": created,
        "removed": removed,
        "skipped_too_small": skipped_too_small,
        "skipped_opted_out": skipped_opted_out,
    }


def sync_built_in_orders_for_type(db: Session, media_type: str) -> dict:
    """
    A type's Sync part: the owners holding its media entries - their
    franchises, series and the collections above - plus every owner still
    holding that type's per-type order, so one the owner no longer
    qualifies for is removed.
    """
    rows = (
        db.query(models.Media.franchise_id, models.Media.series_id)
        .filter(models.Media.media_type == media_type)
        .distinct()
        .all()
    )
    franchise_ids = {f for f, _ in rows if f is not None}
    series_ids = {s for _, s in rows if s is not None}
    for f, s in db.query(
        models.OrderList.franchise_id, models.OrderList.series_id
    ).filter(models.OrderList.auto_source == per_type_source(media_type)):
        if f is not None:
            franchise_ids.add(f)
        if s is not None:
            series_ids.add(s)
    collection_ids = {
        cid
        for (cid,) in db.query(models.Franchise.collection_id).filter(
            models.Franchise.system_id.in_(franchise_ids or [None]),
            models.Franchise.collection_id.isnot(None),
        )
    }
    return sync_built_in_orders(
        db,
        franchise_ids=franchise_ids,
        series_ids=series_ids,
        collection_ids=collection_ids,
    )


def sync_built_in_orders_for_entry(
    db: Session, entry, previous: Iterable[tuple] = ()
) -> dict:
    """
    A media entry's save: its franchise, series and collection - and, for a
    media entry moved, the franchise and series it left, given as
    (franchise_id, series_id) pairs in `previous`.
    """
    pairs = [(entry.franchise_id, getattr(entry, "series_id", None)), *previous]
    franchise_ids = {f for f, _ in pairs if f is not None}
    series_ids = {s for _, s in pairs if s is not None}
    collection_ids = {
        cid
        for (cid,) in db.query(models.Franchise.collection_id).filter(
            models.Franchise.system_id.in_(franchise_ids or [None]),
            models.Franchise.collection_id.isnot(None),
        )
    }
    return sync_built_in_orders(
        db,
        franchise_ids=franchise_ids,
        series_ids=series_ids,
        collection_ids=collection_ids,
    )


def sync_built_in_orders_under(
    db: Session,
    *,
    collection_ids: Iterable[Any] = (),
    franchise_ids: Iterable[Any] = (),
    series_ids: Iterable[Any] = (),
) -> dict:
    """
    A group save's rebuild: the groups named and every group below them - a
    collection's franchises, a franchise's series - since an opt-out or a
    move reaches all of them.
    """
    collections = _ids(collection_ids)
    franchises = _ids(franchise_ids) | {
        fid
        for (fid,) in db.query(models.Franchise.system_id).filter(
            models.Franchise.collection_id.in_(collections or [None])
        )
    }
    series = _ids(series_ids) | {
        sid
        for (sid,) in db.query(models.Series.system_id).filter(
            models.Series.franchise_id.in_(franchises or [None])
        )
    }
    return sync_built_in_orders(
        db, franchise_ids=franchises, series_ids=series, collection_ids=collections
    )
