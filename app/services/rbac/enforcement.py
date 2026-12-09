"""
Which entries a viewer may see.

Two gates, always applied together by apply_entry_visibility so no caller can
wire one and forget the other:

  media type  the viewer holds media_type.<key>, or the whole type disappears
              - the ROLE axis, asked through has()
  labels      neither the entry NOR ANY GROUP ABOVE IT carries a label the
              viewer's ACTIVE MODE lacks - the OBJECT axis, which no
              permission reaches

The groups' half is a read-time cascade down the tree, not stored:

  collection  hides itself, its franchises, their series, and every entry
              under those franchises
  franchise   hides itself, its series and its entries
  series      hides itself and its entries

An entry carries no copy of a group's labels, so moving it between groups
changes what hides it at once, and un-labelling a group reveals everything it
covered. Each tier's condition is built from the one above it
(_collection_hidden -> _franchise_hidden -> _series_hidden ->
_hidden_by_label), so every gate below asks the same question, spelled once.

require_visible_media is the write-side front door to the same two gates: it
resolves an entry id to its own media type before asking, because a
caller-supplied type is not evidence of anything.

Both gates are expressed in SQL. Filtering in Python after .limit()/.offset()
would silently shrink pages - a list of 500 would return 498 and the next page would
start in the wrong place - so the anti-join has to run in the database.
"""

from typing import Iterable, Optional
from uuid import UUID

import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy.orm import Query, Session, aliased

from app import models
from app.services.rbac.permissions import media_type_perm
from app.services.rbac.resolver import Viewer
from app.utils.media_resolver import MEDIA_TABLES


def hidden_label_ids(db: Session, viewer: Viewer) -> list[UUID]:
    """
    content_label rows the viewer's ACTIVE MODE does not carry.

    An empty list is the overwhelmingly common case - no labels defined, or a
    mode carrying them all - and every caller short-circuits on it, so the
    feature costs one cheap query when unused and nothing at all for a session
    in a wide mode. Every consumer is untouched by the Phase B change, because
    the list it receives still means exactly "labels to hide".

    No role is exempt: holding a capability says nothing about which objects this SESSION
    reaches, so an admin sitting in a narrow mode is narrowed like anybody
    else.

    A viewer carrying `hidden_labels` (cover_viewer.py) has this answer
    precomputed from the same two inputs - its visible set and the
    content_label table - and is handed it without a query.
    """
    precomputed = getattr(viewer, "hidden_labels", None)
    if precomputed is not None:
        return list(precomputed)
    visible = viewer.visible_label_ids
    return [
        system_id
        for (system_id,) in db.query(models.ContentLabel.system_id).all()
        if system_id not in visible
    ]


def _collection_hidden(collection_id_column, hidden: list[UUID]):
    """The condition "this collection carries a hidden label"."""
    return sa.exists().where(
        sa.and_(
            models.CollectionContentLabel.collection_id == collection_id_column,
            models.CollectionContentLabel.label_id.in_(hidden),
        )
    )


def _franchise_hidden(franchise_id_column, hidden: list[UUID]):
    """
    The condition "this franchise is hidden": it carries a hidden label, or
    its collection does.

    The collection half goes through an ALIASED franchise, so the condition
    correlates on the id column alone whatever the caller selects from - a
    franchise query included, where an unaliased Franchise would correlate to
    the outer row instead.
    """
    own = sa.exists().where(
        sa.and_(
            models.FranchiseContentLabel.franchise_id == franchise_id_column,
            models.FranchiseContentLabel.label_id.in_(hidden),
        )
    )
    franchise = aliased(models.Franchise)
    through_collection = sa.exists().where(
        sa.and_(
            franchise.system_id == franchise_id_column,
            _collection_hidden(franchise.collection_id, hidden),
        )
    )
    return sa.or_(own, through_collection)


def _series_hidden(series_id_column, hidden: list[UUID]):
    """
    The condition "this series is hidden": it carries a hidden label, or its
    franchise is hidden (by its own labels or its collection's). A series with
    no franchise answers on its own labels alone.
    """
    own = sa.exists().where(
        sa.and_(
            models.SeriesContentLabel.series_id == series_id_column,
            models.SeriesContentLabel.label_id.in_(hidden),
        )
    )
    series = aliased(models.Series)
    through_franchise = sa.exists().where(
        sa.and_(
            series.system_id == series_id_column,
            _franchise_hidden(series.franchise_id, hidden),
        )
    )
    return sa.or_(own, through_franchise)


def _hidden_by_label(entry_id_column, hidden: list[UUID]):
    """
    The condition "this entry id carries a hidden label, directly or through
    any group above it", for any expression naming a media.system_id.

    No media_type test on the direct half: media_content_label.media_id is a
    media.system_id, which is unique across all twelve media tables, so matching
    the entry's own system_id already pins the type.

    The groups' half goes through an aliased `media` supertable, because
    media.franchise_id and media.series_id are the only place an entry's
    groups are recorded - the twelve detail tables do not carry them. So this
    correlates on the entry id whatever table the caller is selecting from,
    which is what lets one helper serve the detail tables, the supertable and
    the pair filter alike. The entry's series is asked in full (its franchise
    included) as well as the entry's own franchise: the two normally agree,
    and where they do not, hiding on either is the direction that cannot leak.
    """
    direct = sa.exists().where(
        sa.and_(
            models.MediaContentLabel.media_id == entry_id_column,
            models.MediaContentLabel.label_id.in_(hidden),
        )
    )
    media = aliased(models.Media)
    through_groups = sa.exists().where(
        sa.and_(
            media.system_id == entry_id_column,
            sa.or_(
                _franchise_hidden(media.franchise_id, hidden),
                _series_hidden(media.series_id, hidden),
            ),
        )
    )
    return sa.or_(direct, through_groups)


def apply_collection_visibility(query: Query, db: Session, viewer):
    """Narrow a `models.Collection` query to the collections `viewer` may see."""
    if viewer is None:
        return query
    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return query
    return query.filter(~_collection_hidden(models.Collection.system_id, hidden))


def collection_visible(db: Session, viewer, collection_id) -> bool:
    """
    Whether one collection may be seen. Callers 404 in the words they already
    use for missing, as franchise_visible's callers do.
    """
    if viewer is None or collection_id is None:
        return True
    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return True
    return not db.query(_collection_hidden(collection_id, hidden)).scalar()


def apply_franchise_visibility(query: Query, db: Session, viewer):
    """
    Narrow a `models.Franchise` query to the franchises `viewer` may see.

    There is no media-type half here: a franchise has no type of its own, and
    one may hold entries of several. The label gate - its own labels and its
    collection's - is the whole of it.
    """
    if viewer is None:
        return query
    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return query
    return query.filter(
        ~_franchise_hidden(models.Franchise.system_id, hidden)
    )


def franchise_visible(db: Session, viewer, franchise_id) -> bool:
    """
    Whether one franchise may be seen. Callers 404 rather than 403 on False,
    in the words they already use for missing - a hidden franchise must be
    indistinguishable from one that was never there.
    """
    if viewer is None or franchise_id is None:
        return True
    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return True
    return not db.query(_franchise_hidden(franchise_id, hidden)).scalar()


def apply_series_visibility(query: Query, db: Session, viewer):
    """Narrow a `models.Series` query to the series `viewer` may see."""
    if viewer is None:
        return query
    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return query
    return query.filter(~_series_hidden(models.Series.system_id, hidden))


def series_visible(db: Session, viewer, series_id) -> bool:
    """
    Whether one series may be seen. Callers 404 in the words they already use
    for missing, as franchise_visible's callers do.
    """
    if viewer is None or series_id is None:
        return True
    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return True
    return not db.query(_series_hidden(series_id, hidden)).scalar()


def tier_visible(db: Session, viewer, tier_id) -> bool:
    """
    Whether a grouping-tier id may be seen, resolving the tier from the id.

    The id alone decides - it is matched against the collection, franchise
    and series tables, so a caller-supplied tier type is never trusted - and
    an id naming none of them answers True.
    """
    if viewer is None or tier_id is None:
        return True
    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return True
    for model, condition in (
        (models.Collection, _collection_hidden),
        (models.Franchise, _franchise_hidden),
        (models.Series, _series_hidden),
    ):
        hit = (
            db.query(model.system_id)
            .filter(model.system_id == tier_id, condition(model.system_id, hidden))
            .first()
        )
        if hit is not None:
            return False
    return True


def apply_owner_visibility(
    query: Query,
    db: Session,
    viewer,
    *,
    collection_id_column,
    franchise_id_column,
    series_id_column,
) -> Query:
    """
    Narrow rows owned by one grouping tier to those whose owner may be seen.

    For tables whose rows belong to a collection, franchise or series through
    three nullable owner columns, as orders do. A NULL column matches no
    label row, so only the owner actually set decides, and each tier's
    condition carries its cascade (a series under a hidden franchise is
    hidden).
    """
    if viewer is None:
        return query
    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return query
    return query.filter(
        ~sa.or_(
            _collection_hidden(collection_id_column, hidden),
            _franchise_hidden(franchise_id_column, hidden),
            _series_hidden(series_id_column, hidden),
        )
    )


def visible_scope(
    db: Session, viewer, franchise_id=None, collection_id=None, series_id=None
) -> tuple:
    """
    What a franchise, collection or series scope covers, for the reads that
    take one (order candidates, the relations scope listing and graph), as
    `(franchise_ids, series_ids)` - the two arguments `list_candidate_entries`
    and `graph_for_scope` take.

    A series resolves against series_id directly rather than widening to its
    franchise, so `series_ids` is None for the other two tiers and a
    one-element list for a series. A hidden scope is 404, in the words a
    missing one would get, and a collection's hidden member franchises are
    dropped. The caller has already checked that exactly one id is given.
    """
    scope_id = franchise_id or collection_id or series_id
    if not tier_visible(db, viewer, scope_id):
        raise HTTPException(status_code=404, detail="Scope not found.")
    if series_id:
        return [], [series_id]
    if franchise_id:
        return [franchise_id], None
    query = db.query(models.Franchise.system_id).filter(
        models.Franchise.collection_id == collection_id
    )
    return [row[0] for row in apply_franchise_visibility(query, db, viewer).all()], None


def apply_entry_visibility(
    query: Query, model, media_type: str, db: Session, viewer: Optional[Viewer]
) -> Query:
    """Narrow a media-entry query to what `viewer` may see."""
    # `viewer is None` means "not a request" - internal callers pass it
    # deliberately - and must stay. No role is exempt: object scoping is
    # the access mode's, not the role's.
    if viewer is None:
        return query
    if not viewer.has(media_type_perm(media_type)):
        return query.filter(sa.false())
    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return query
    return query.filter(~_hidden_by_label(model.system_id, hidden))


def apply_media_visibility(query: Query, db: Session, viewer: Optional[Viewer]):
    """
    The same two gates as apply_entry_visibility, over the `media` supertable
    rather than one detail table.

    A profile and a community aggregate both span every media type in one
    query, so the media-type check becomes an IN over the types the viewer
    holds instead of a boolean per query, and the label anti-join goes through
    media_content_label.media_id (a real FK since step 0) instead of the old
    (media_type, entry_id) pair.

    The query must already select from or join `models.Media`.
    """
    if viewer is None:
        return query

    allowed = [
        media_type
        for media_type in MEDIA_TABLES
        if viewer.has(media_type_perm(media_type))
    ]
    if not allowed:
        return query.filter(sa.false())
    query = query.filter(models.Media.media_type.in_(allowed))

    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return query
    return query.filter(~_hidden_by_label(models.Media.system_id, hidden))


def apply_media_ref_visibility(
    query: Query, db: Session, viewer: Optional[Viewer], media_id_column
):
    """
    Keep the rows whose optional media reference the viewer may see, in SQL.

    For a table that points at one media entry through a nullable
    `media_id_column` (a quote): a row with no reference is kept, a row whose
    entry is of a type the role lacks or carries a hidden label - its own or a
    group's above it - is dropped. Applied before .limit()/.offset(), so a page
    is never shortened by a hidden row the way a Python filter after paging
    would shorten it.
    """
    if viewer is None:
        return query
    allowed = [
        media_type
        for media_type in MEDIA_TABLES
        if viewer.has(media_type_perm(media_type))
    ]
    media = aliased(models.Media)
    type_ok = sa.exists().where(
        sa.and_(media.system_id == media_id_column, media.media_type.in_(allowed))
    ) if allowed else sa.false()
    condition = type_ok
    hidden = hidden_label_ids(db, viewer)
    if hidden:
        condition = sa.and_(type_ok, ~_hidden_by_label(media_id_column, hidden))
    return query.filter(sa.or_(media_id_column.is_(None), condition))


def entry_visible(
    db: Session, viewer: Optional[Viewer], media_type: str, entry_id
) -> bool:
    """
    Whether one entry may be seen. Callers 404 rather than 403 on False, using
    their own existing not-found message, so a hidden entry is indistinguishable
    from a missing one.
    """
    if viewer is None:
        return True
    if not viewer.has(media_type_perm(media_type)):
        return False
    hidden = hidden_label_ids(db, viewer)
    if not hidden:
        return True
    return (
        db.query(models.Media.system_id)
        .filter(
            models.Media.system_id == entry_id,
            _hidden_by_label(models.Media.system_id, hidden),
        )
        .first()
        is None
    )


def book_unit_visible(db: Session, viewer: Optional[Viewer], unit_id) -> bool:
    """
    Whether one book unit may be seen: exactly when its book may. A unit that
    does not exist is not visible, so callers 404 on it as on a hidden one.
    """
    book_id = (
        db.query(models.BookUnit.book_id)
        .filter(models.BookUnit.system_id == unit_id)
        .scalar()
    )
    if book_id is None:
        return False
    return entry_visible(db, viewer, "book", book_id)


def require_visible_media(
    db: Session,
    viewer: Optional[Viewer],
    entry_id,
    detail: str,
    *,
    require_media_row: bool = False,
) -> Optional[str]:
    """
    Gate a write on the entry an id names, resolving the TYPE from the media
    row rather than trusting the caller. Returns the resolved media type, or
    None when the id names no media row at all.

    This exists because forgetting it is a security bug, and the lesson has
    not travelled by comment: three routers - quote, note and meme - take a
    (type, id) pair from the client and write against the id alone, and all
    three shipped the same defect. `Quote.media_type` and `Note.owner_type`
    are both derived from the id, and meme's `_owner_columns` writes any media
    type to the same `media_id` column; so a caller-supplied type paired with
    a client-supplied id gates the write under the WRONG media_type.<key>
    permission. The label half of entry_visible still bites (it is keyed on
    media_id), so the failure is silent and only the type axis is bypassed:
    a viewer holding media_type.movie and not media_type.anime could post
    {"owner_type": "movie", "owner_id": <an anime id>} and write onto an entry
    it cannot read. Resolving the type here makes the safe form the short one.

    An id naming no media row is NOT refused by default: a grouping tier
    (collection / franchise / series) is a legitimate owner for a meme or a
    note and is not a media entry, so entry_visible has no opinion about it -
    require_visible_owner asks tier_visible for those. That also waves through an id naming nothing at all, which then fails on the
    media_id foreign key - see the residuals list in docs/authorization.md.
    A caller whose id must be a media entry (quote) passes
    require_media_row=True and gets the same refusal for both.

    Raises HTTPException(404, detail) so that hidden answers exactly as
    missing, in the words the calling router already uses for missing.
    """
    if entry_id is None:
        if require_media_row:
            raise HTTPException(status_code=404, detail=detail)
        return None
    media_type = (
        db.query(models.Media.media_type)
        .filter(models.Media.system_id == entry_id)
        .scalar()
    )
    if media_type is None:
        if require_media_row:
            raise HTTPException(status_code=404, detail=detail)
        return None
    if not entry_visible(db, viewer, media_type, entry_id):
        raise HTTPException(status_code=404, detail=detail)
    return media_type


def require_visible_owner(
    db: Session, viewer: Optional[Viewer], owner_id, detail: str
) -> Optional[str]:
    """
    require_visible_media for a write whose owner may be an entry OR a
    grouping tier (a note, a meme): the entry half as there, and a tier id
    through tier_visible. Raises HTTPException(404, detail) either way, and
    returns the resolved media type, or None for a tier.
    """
    media_type = require_visible_media(db, viewer, owner_id, detail)
    if media_type is None and not tier_visible(db, viewer, owner_id):
        raise HTTPException(status_code=404, detail=detail)
    return media_type


def filter_visible_pairs(
    db: Session,
    viewer: Optional[Viewer],
    pairs: Iterable[tuple[str, UUID]],
) -> set[tuple[str, UUID]]:
    """
    The visible subset of many (media_type, entry_id) pairs, in one query.

    The batch form exists because the aggregate routes - quotes, memes, watch
    orders, relations - resolve a page of cross-type references at once, and
    asking per row would be an N+1 on every one of them.
    """
    pairs = {(media_type, entry_id) for media_type, entry_id in pairs}
    if viewer is None or not pairs:
        return pairs

    # A pair naming a grouping tier is not a media entry: tiers have no
    # media_type permission, so denying them on the type axis would blank
    # every meme attached to a franchise. Their label half is asked below.
    allowed = {
        pair
        for pair in pairs
        if pair[0] not in MEDIA_TABLES or viewer.has(media_type_perm(pair[0]))
    }
    hidden = hidden_label_ids(db, viewer)
    if not hidden or not allowed:
        return allowed

    # One id column, not a tuple: media_id is unique across the twelve media
    # tables, so a pair is hidden exactly when its id carries a hidden label -
    # its own, or a group's above it.
    hidden_ids = _label_hidden_ids(
        db,
        [entry_id for media_type, entry_id in allowed if media_type in MEDIA_TABLES],
        hidden,
    )
    # A group is hidden by its own labels and by every group above it.
    for tier, model, condition in (
        ("collection", models.Collection, _collection_hidden),
        ("franchise", models.Franchise, _franchise_hidden),
        ("series", models.Series, _series_hidden),
    ):
        tier_ids = [eid for mt, eid in allowed if mt == tier]
        if tier_ids:
            hidden_ids |= {
                system_id
                for (system_id,) in db.query(model.system_id).filter(
                    model.system_id.in_(tier_ids),
                    condition(model.system_id, hidden),
                )
            }
    return {pair for pair in allowed if pair[1] not in hidden_ids}


def label_hidden_entry_ids(
    db: Session, viewer: Optional[Viewer], entry_ids: Iterable[UUID]
) -> set[UUID]:
    """
    The subset of `entry_ids` hidden by a LABEL - the entry's own or a group's
    above it - in one query.

    The label axis alone, without the media-type half. A shared record's
    connections are judged on this axis only (docs/authorization.md, "Shared
    records"): a guest lacking `media_type.game` still sees a person credited
    only on games, so a row hidden by a type gap is not a hidden connection,
    and callers that drop hidden connections whole ask this rather than
    filter_visible_pairs.
    """
    ids = {entry_id for entry_id in entry_ids if entry_id is not None}
    if viewer is None or not ids:
        return set()
    return _label_hidden_ids(db, ids, hidden_label_ids(db, viewer))


def _label_hidden_ids(db: Session, entry_ids, hidden: list[UUID]) -> set[UUID]:
    """The ids among `entry_ids` carrying a label in `hidden`, in one query."""
    ids = set(entry_ids)
    if not ids or not hidden:
        return set()
    return {
        system_id
        for (system_id,) in db.query(models.Media.system_id).filter(
            models.Media.system_id.in_(ids),
            _hidden_by_label(models.Media.system_id, hidden),
        )
    }


def drop_hidden_rows(
    db: Session,
    viewer: Optional[Viewer],
    rows: list,
    type_attr: str,
    id_attr: str,
) -> list:
    """
    The subset of `rows` whose referenced entry the viewer may see.

    Rows are DROPPED, not degraded to missing=True. A quote or meme carries its
    own text, so leaving the row and blanking the reference would still publish
    the thing worth hiding - and the UI reads missing=True as "dangling
    reference, go fix it", which would be a lie.

    A row with no reference at all (a general quote) belongs to no entry and is
    always kept.
    """
    if viewer is None:
        return list(rows)

    pairs = {
        (getattr(row, type_attr), getattr(row, id_attr))
        for row in rows
        if getattr(row, type_attr) and getattr(row, id_attr)
    }
    if not pairs:
        return list(rows)

    visible = filter_visible_pairs(db, viewer, pairs)
    kept = []
    for row in rows:
        media_type, entry_id = getattr(row, type_attr), getattr(row, id_attr)
        if not media_type or not entry_id:
            kept.append(row)
        elif (media_type, entry_id) in visible:
            kept.append(row)
    return kept
