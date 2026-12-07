"""
Order resolution.

An order_item points at its media entry by `media_id`, read as the
(media_type, entry_id) pair (app/models/__init__.py). This module turns those
pairs into display data.

Resolution happens on the backend rather than in the page because a
collection-scoped order spans franchises, so the frontend has no reason to
already hold the referenced entries.
"""

from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.database import get_taipei_now
from app.models import (
    Anime,
    AnimeMovies,
    Book,
    Cartoon,
    Comic,
    Game,
    HComic,
    Hentai,
    HGame,
    Manga,
    Media,
    Movies,
    TVShows,
)
from app.services.domain.display_name import title_sort_key
from app.utils import release_date

# Slug -> model. Slugs mirror frontend/src/config/mediaRegistry.js and the
# VALID_MEDIA_TYPES set in app/routers/form_defaults.py.
MEDIA_TYPE_MODELS = {
    "anime": Anime,
    "anime-movie": AnimeMovies,
    "movie": Movies,
    "tv-show": TVShows,
    "cartoon": Cartoon,
    "manga": Manga,
    "book": Book,
    "comic": Comic,
    # A game is an entry like any other: a franchise's order may step through
    # its game beside its anime, and plan_next_kinds already gives games all
    # three plan scopes.
    "game": Game,
    # Whole-only, like game: a step names the work, never a range of it.
    "h-comic": HComic,
    # Whole-only too: a step names the entry, never a range of its episodes.
    "hentai": Hentai,
    # Whole-only, like game.
    "h-game": HGame,
}

# Per type: which column holds the progress status, and which holds the unit
# count an episode range would be measured against. Movies and anime movies
# have neither a count nor episodes, so their total stays None.
_STATUS_FIELDS = {
    "anime": "watching_status",
    "anime-movie": "watching_status",
    "movie": "watching_status",
    "tv-show": "watching_status",
    "cartoon": "watching_status",
    "manga": "reading_status",
    "book": "reading_status",
    "comic": "reading_status",
    "game": "playing_status",
    "h-comic": "reading_status",
    "hentai": "watching_status",
    "h-game": "playing_status",
}

_TOTAL_FIELDS = {
    "anime": "ep_total",
    "tv-show": "ep_total",
    "cartoon": "ep_total",
    "manga": "ch_total",
    "book": "ch_total",
    "comic": "issue_total",
}

VALID_ORDER_MEDIA_TYPES = frozenset(MEDIA_TYPE_MODELS)

# The types whose steps may name a range of the media entry, and the unit the
# range counts in. Numbered within the media entry, 1..its own total, so the
# total in _TOTAL_FIELDS is the limit. Every other type is whole-only: a step
# names the media entry, never a part of it. Mirrors supportsEpisodeRange in
# frontend/src/components/tracker/OrderGuide.jsx.
RANGE_UNITS = {
    "anime": "episode",
    "tv-show": "episode",
    "cartoon": "episode",
    "comic": "issue",
}

# The rungs a step can sit on, most important first. Mirrors
# ITEM_IMPORTANCE in frontend/src/components/tracker/OrderEditor.jsx.
# One column rather than a pair of booleans, because a step has exactly one.
ITEM_IMPORTANCE = ("Essential", "Recommended", "Normal", "Optional")
DEFAULT_IMPORTANCE = "Normal"


def normalize_importance(value: Any) -> str:
    """
    Coerces a stored or incoming importance to one of the three rungs.

    Anything unrecognized - NULL from a row written before the column existed,
    a blank Google Sheets cell, a typo restored by Pull - falls back to
    "Normal", which is what an unmarked step has always meant.
    """
    if value is None:
        return DEFAULT_IMPORTANCE
    text = str(value).strip().title()
    return text if text in ITEM_IMPORTANCE else DEFAULT_IMPORTANCE


def _attach_personal(db: Session, media_type: str, rows, viewer) -> None:
    """Put the viewer's own status (and the rest of the list row) back on rows.

    Both payload builders below read `status` with
    `getattr(entry, _STATUS_FIELDS[media_type])`. Step 1 moves those columns
    off the detail tables onto `user_media_list`, and getattr on an absent
    column returns the default silently - so the guide showed None for the
    status of every step and every candidate, with nothing raising.
    Re-attaching first is what keeps it honest.

    Costs one IN query per media type, not one per row.

    Imported inside the function, not at module scope: `app.registry` imports
    the mark_* helpers out of `app.services.domain`, so a top-level import
    would close a cycle. `drop_hidden_rows` above is imported the same way.
    """
    from app.services.domain.user_list import acting_user_id, attach_list_fields

    if not rows:
        return
    attach_list_fields(db, media_type, rows, acting_user_id(db, viewer))


def _today():
    """Today's date in Taipei, the calendar release state is judged by."""
    return get_taipei_now().date()


def _entry_payload(entry: Any, media_type: str, today) -> Dict[str, Any]:
    """Pulls the display fields the guide needs off a resolved entry."""
    total = getattr(entry, _TOTAL_FIELDS[media_type], None) if media_type in _TOTAL_FIELDS else None
    return {
        "missing": False,
        "display_name": entry.display_name,
        "release_display": release_display(entry, media_type),
        # Out yet, as of `today`; a follower's next step reads it.
        "released": not release_date.is_unreleased(media_type, entry, today),
        "cover_image_file": entry.cover_image_file,
        "cover_image_focus": entry.cover_image_focus,
        "franchise_id": entry.franchise_id,
        "status": getattr(entry, _STATUS_FIELDS[media_type], None),
        # Float on book, Integer elsewhere; the schema wants an int.
        "total_episodes": int(total) if total is not None else None,
        # Anime only - the episode a special sits at ("0", "14.5", "17.5A"),
        # a label rather than a count, passed through as stored. Every other
        # media type simply has no such column.
        "ep_special": getattr(entry, "ep_special", None),
    }


_MISSING_PAYLOAD = {
    "missing": True,
    "display_name": None,
    "release_display": None,
    "released": None,
    "cover_image_file": None,
    "cover_image_focus": None,
    "franchise_id": None,
    "status": None,
    "total_episodes": None,
    "ep_special": None,
}


def sort_items_by_reading_order(items: Iterable[Any]) -> List[Any]:
    """
    Puts a list's steps into reading order.

    Reading order is the step's own `position`, and nothing else. Parts do not
    sort the guide - they are drawn around whichever runs of adjacent steps
    share a `section_id`, so a part sits wherever its steps sit.

    This is what lets an unfiled step live anywhere: before the first part,
    between two parts, or after the last one. The older rule ranked steps by
    their section first and read every unfiled step ahead of every part, which
    made those positions unexpressible.

    A step with no position sorts last. Sorting is stable, so steps sharing a
    position keep the order the caller supplied rather than swapping run to run.
    """
    return sorted(
        items,
        key=lambda item: (item.position is None, item.position or 0.0),
    )


def first_section_break(items: Iterable[Any]) -> Optional[UUID]:
    """
    Returns the id of the first part that is interrupted, or None if none is.

    A part owns one unbroken run of steps: a `section_id` may not reappear once
    its run has ended. Without that rule one part would draw as two boxes
    carrying the same name, and "move this part" would have no single block to
    move.

    `items` must already be in reading order - the caller sorts, this only
    checks. Consecutive steps sharing a section form one run, so this walks the
    list once, remembering which sections have already closed.
    """
    closed = set()
    previous = None
    for item in items:
        current = item.section_id
        if current == previous:
            continue
        if current is not None and current in closed:
            return current
        if previous is not None:
            closed.add(previous)
        previous = current
    return None


def resolve_items(
    db: Session, items: Iterable[Any], viewer=None
) -> List[Dict[str, Any]]:
    """
    Enriches order_item rows with their referenced entry's display data.

    Issues at most one query per media type present (never one per item), so a
    200-step guide costs at most one query per media type. Items whose entry_id no longer
    resolves - the entry was deleted, or the media_type is unknown - come back
    with missing=True rather than being dropped, so the admin can see and
    remove the broken step.
    """
    items = list(items)
    if viewer is not None:
        from app.services.rbac.enforcement import drop_hidden_rows

        # A step is removed rather than flagged missing: missing means "broken
        # reference, go fix it", and a hidden entry is neither broken nor the
        # viewer's business.
        items = drop_hidden_rows(db, viewer, items, "media_type", "entry_id")

    # Group the ids to look up, so each table is queried once.
    ids_by_type: Dict[str, set] = defaultdict(set)
    for item in items:
        if item.media_type in MEDIA_TYPE_MODELS and item.entry_id is not None:
            ids_by_type[item.media_type].add(item.entry_id)

    resolved: Dict[str, Dict[UUID, Any]] = {}
    for media_type, entry_ids in ids_by_type.items():
        model = MEDIA_TYPE_MODELS[media_type]
        rows = (
            db.query(model).filter(model.system_id.in_(list(entry_ids))).all()
        )
        _attach_personal(db, media_type, rows, viewer)
        resolved[media_type] = {row.system_id: row for row in rows}

    today = _today()
    output: List[Dict[str, Any]] = []
    for item in items:
        base = {
            "system_id": item.system_id,
            "list_id": item.list_id,
            "position": item.position,
            "section_id": item.section_id,
            "media_type": item.media_type,
            "entry_id": item.entry_id,
            "ep_start": item.ep_start,
            "ep_end": item.ep_end,
            "importance": normalize_importance(item.importance),
            "note": item.note,
            "created_at": item.created_at,
            "updated_at": item.updated_at,
        }
        entry = resolved.get(item.media_type, {}).get(item.entry_id)
        base.update(
            _entry_payload(entry, item.media_type, today)
            if entry
            else _MISSING_PAYLOAD
        )
        output.append(base)

    return output


def list_candidate_entries(
    db: Session,
    franchise_ids: List[UUID],
    series_ids: List[UUID] = None,
    media_types: List[str] = None,
    viewer=None,
) -> List[Dict[str, Any]]:
    """
    Every entry belonging to the given franchises, flattened across the twelve
    media tables into one pickable list.

    Backs the admin editor's entry picker. A collection-owned order spans
    several franchises, so doing this client-side would mean one request per
    franchise per media type - one query per media type is cheaper by far.

    `series_ids` narrows to the middle tier instead. Note anime_movies has no
    series_id column, so that type is simply absent from a series-scoped
    result - there is no way to attribute an anime movie to a series today.
    `media_types` restricts which tables are scanned at all, which is how the
    anime-only built-in order is produced.
    """
    if series_ids is None and not franchise_ids:
        return []
    if series_ids is not None and not series_ids:
        return []

    wanted = media_types or list(MEDIA_TYPE_MODELS)
    today = _today()

    candidates: List[Dict[str, Any]] = []
    for media_type, model in MEDIA_TYPE_MODELS.items():
        if media_type not in wanted:
            continue
        # The parent links live on `media`, and an association proxy cannot be
        # a column expression, so these go through the joined row.
        if series_ids is not None:
            if not hasattr(model, "series_id"):
                continue
            query = (
                db.query(model)
                .join(model.media_row)
                .filter(Media.series_id.in_(series_ids))
            )
        else:
            query = (
                db.query(model)
                .join(model.media_row)
                .filter(Media.franchise_id.in_(franchise_ids))
            )
        # The picker must not offer an entry the viewer cannot see.
        if viewer is not None:
            from app.services.rbac.enforcement import apply_entry_visibility

            query = apply_entry_visibility(query, model, media_type, db, viewer)
        rows = query.all()
        _attach_personal(db, media_type, rows, viewer)
        for row in rows:
            total = (
                getattr(row, _TOTAL_FIELDS[media_type], None)
                if media_type in _TOTAL_FIELDS
                else None
            )
            candidates.append(
                {
                    "media_type": media_type,
                    "entry_id": row.system_id,
                    # Computed here, where the row is already loaded, so
                    # build_release_items never has to re-fetch entries. Not
                    # part of OrderCandidate, so it is dropped from the
                    # API response by the response model.
                    "release_key": release_sort_key(row, media_type),
                    "display_name": row.display_name,
                    # The title sort's name (the sort order), for the two
                    # sorts below; not part of OrderCandidate.
                    "sort_name": row.sort_name,
                    # Human-readable, at whatever precision the entry stores.
                    "release_display": release_display(row, media_type),
                    # Like release_key: carried for build_release_items, not
                    # part of OrderCandidate.
                    "released": not release_date.is_unreleased(
                        media_type, row, today
                    ),
                    # Every title the entry answers to, lowercased. The picker
                    # filters client-side, and display_name is only ever one of
                    # these - searching "cowboy bebop" must find an entry
                    # displayed under its Chinese title.
                    "search_names": sorted(row.get_all_names()),
                    "cover_image_file": row.cover_image_file,
                    "cover_image_focus": row.cover_image_focus,
                    "franchise_id": row.franchise_id,
                    # Same shape the resolver returns, so the admin editor can
                    # append a picked entry to its local list without refetching.
                    "status": getattr(row, _STATUS_FIELDS[media_type], None),
                    "total_episodes": int(total) if total is not None else None,
                    "ep_special": getattr(row, "ep_special", None),
                }
            )

    candidates.sort(key=lambda c: (c["media_type"], title_sort_key(c["sort_name"])))
    return candidates


def release_sort_key(entry: Any, media_type: str) -> tuple:
    """
    (year, month, day) for an entry, or UNDATED when nothing parses.

    The column consulted, and the order for the multi-region types, comes from
    release_date.RELEASE_PRIORITY — the single source of truth. Precision is
    limited by whatever the entry stores: a manga carrying only a year cannot
    be placed accurately against a movie with a full date, so entries sharing a
    year sort together and are then broken by name.
    """
    for field in release_date.RELEASE_PRIORITY.get(media_type, ()):
        parsed = release_date.sort_key(getattr(entry, field, None))
        if parsed is not None:
            return parsed
    return release_date.UNDATED


def release_display(entry: Any, media_type: str) -> Optional[str]:
    """
    The entry's release date as stored, for showing next to a step.

    Deliberately NOT derived from release_sort_key: that key invents missing
    precision ("2020" becomes 2020-01-01) so entries can be ordered against one
    another. Displaying that invented day would claim a precision the entry
    does not have.
    """
    for field in release_date.RELEASE_PRIORITY.get(media_type, ()):
        shown = release_date.display(getattr(entry, field, None))
        if shown is not None:
            return shown
    return None


def build_release_items(
    db: Session,
    franchise_ids: List[UUID],
    list_id: UUID = None,
    series_ids: List[UUID] = None,
    media_types: List[str] = None,
    viewer=None,
) -> List[Dict[str, Any]]:
    """
    Those entries as an ordered release-order step list.

    Computed on read rather than stored, so entries added later appear without
    anyone regenerating anything. Undated entries sort to the bottom by name.

    Built for `viewer`: a media entry hidden from them - by their media-type
    permissions or by a content label their mode does not carry - is not a
    step. None builds every media entry, for internal callers.
    """
    candidates = list_candidate_entries(
        db,
        franchise_ids,
        series_ids=series_ids,
        media_types=media_types,
        viewer=viewer,
    )

    # Sorted on the key list_candidate_entries already computed - no second
    # pass over the media tables.
    candidates.sort(key=lambda c: (c["release_key"], title_sort_key(c["sort_name"])))

    items = []
    for index, c in enumerate(candidates, start=1):
        items.append(
            {
                # Synthetic, stable within one response. These steps have no
                # order_item rows behind them, so nothing may be written
                # back against these ids.
                "system_id": c["entry_id"],
                # The step really does belong to this list, even though no
                # order_item row backs it.
                "list_id": list_id,
                "position": float(index),
                "media_type": c["media_type"],
                "entry_id": c["entry_id"],
                "ep_start": None,
                "ep_end": None,
                # Generated steps have no order_item row to carry a
                # rung, so every one of them is Normal - the same reason they
                # carry no note and no episode range.
                "importance": DEFAULT_IMPORTANCE,
                "note": None,
                "created_at": None,
                "updated_at": None,
                "missing": False,
                "display_name": c["display_name"],
                "release_display": c["release_display"],
                "released": c["released"],
                "cover_image_file": c["cover_image_file"],
                "cover_image_focus": c["cover_image_focus"],
                "franchise_id": c["franchise_id"],
                "status": c["status"],
                "total_episodes": c["total_episodes"],
                "ep_special": c["ep_special"],
            }
        )
    return items


def _shown(number: float) -> str:
    """12.0 as "12", 12.5 as "12.5"."""
    return str(int(number)) if float(number).is_integer() else str(number)


def step_range_problem(
    media_type: str, ep_start: Any, ep_end: Any, total: Any
) -> Optional[str]:
    """
    Why a step's range is refused, or None when it is not.

    A range on a whole-only type, one that ends before it starts, and one
    with a start or end past the media entry's known total are refused. An
    unknown total (None) sets no limit. Mirrors rangeProblem in
    frontend/src/components/tracker/OrderGuide.jsx, word for word.
    """
    if ep_start is None and ep_end is None:
        return None
    unit = RANGE_UNITS.get(media_type)
    if unit is None:
        return "A step of this media type covers the whole media entry and takes no range."
    if ep_start is not None and ep_end is not None and ep_end < ep_start:
        return "A step's range cannot end before it starts."
    if total is not None:
        for value in (ep_start, ep_end):
            if value is not None and value > total:
                return (
                    f"A step's range cannot go past the media entry's last "
                    f"{unit} ({_shown(total)})."
                )
    return None


def entry_unit_total(db: Session, media_type: str, entry_id: UUID) -> Optional[float]:
    """The media entry's episode or issue total, or None when unknown."""
    field = _TOTAL_FIELDS.get(media_type)
    model = MEDIA_TYPE_MODELS.get(media_type)
    if field is None or model is None or entry_id is None:
        return None
    row = (
        db.query(getattr(model, field)).filter(model.system_id == entry_id).first()
    )
    return row[0] if row else None


def entry_exists(db: Session, media_type: str, entry_id: UUID) -> bool:
    """True when (media_type, entry_id) points at a row that actually exists."""
    model = MEDIA_TYPE_MODELS.get(media_type)
    if model is None:
        return False
    return (
        db.query(model.system_id).filter(model.system_id == entry_id).first()
        is not None
    )
