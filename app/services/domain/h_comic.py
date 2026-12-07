"""
The rules that make an h-comic an h-comic, on every write path.

Two invariants, and one place that keeps them:

  variant   The columns a region does not use are CLEARED, not merely hidden
            by the form - the same rule book's volume-only types follow
            (derive_book_catalog). A KR entry has no originality, animation
            status, series number or page total; a JP entry has no chapter
            total or chapters behind, and no account keeps a highlight group
            order for it (its rows in user_highlight_group_order are
            deleted). The reader's own counters follow the region too:
            page_fin is JP's, ch_fin is KR's.

  label     Every h-comic entry carries the `h-comic` content label, and every
            franchise whose type includes `H-Comic` carries it too. A missing
            label means a PUBLIC entry, so this is never left to the admin: it
            is attached server-side, and a request that would take it off is
            refused (422). The mechanics are shared by every gated type and
            live in app/services/domain/gated_labels.py.

The write paths that reach them:

  form create / update, tracker PATCH   the registry's progress hooks
                                        (app/registry.py), which the router
                                        factory calls on all three, after its
                                        fixed-choice check (fixed_choices.py)
  Pull, sheet restore                   enforce_h_comic_invariants (variant),
                                        run after the H-Comic and User Media
                                        List tabs; gated_labels.
                                        enforce_gated_label_invariants (label)
  Calculate                             run_sync_h_comic and
                                        run_sync_gated_labels, the same two

Both invariants are idempotent, so running them twice is always safe.

`animation_status` is also DERIVED at read time when the entry has adaptation
relations to hentai entries (attach_animation_status) - read, never written,
so removing the relation restores the hand-set value.
"""

from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import models
from app.services.domain import gated_labels
from app.services.domain.completion import close_serialization
from app.utils.choice_values import clean_choice
from app.utils.constants import (
    H_COMIC_REGION_JP,
    H_COMIC_REGION_KR,
    H_COMIC_REGIONS,
    AiringStatus,
    ReadStatus,
)

MEDIA_TYPE = "h-comic"
# The content label every h-comic carries. Named here as well as in
# gated_types.REQUIRED_LABEL_FOR_TYPE so this module does not have to import
# the rbac layer at module scope; a unit test pins the two together.
LABEL_KEY = "h-comic"

# Catalogue columns only one region uses, keyed by the region that CLEARS
# them.
REGION_CLEARS: dict[str, tuple[str, ...]] = {
    H_COMIC_REGION_KR: (
        "originality",
        "animation_status",
        "series_number",
        "page_total",
    ),
    H_COMIC_REGION_JP: ("ch_total", "ch_behind"),
}

# The reader's counters, the same way.
LIST_REGION_CLEARS: dict[str, tuple[str, ...]] = {
    H_COMIC_REGION_KR: ("page_fin",),
    H_COMIC_REGION_JP: ("ch_fin",),
}


# ---------------------------------------------------------------------------
# Values
# ---------------------------------------------------------------------------


def check_region(value) -> Optional[str]:
    """A region is required: a blank one is a ValueError. Whether it is on
    its list is the router's fixed-choice check (fixed_choices.py), which
    looks only at what a save changes."""
    value = clean_choice(value)
    if value is None:
        raise ValueError(
            f"region is required; expected one of {', '.join(H_COMIC_REGIONS)}."
        )
    return value


def normalize_group_order(value) -> Optional[list[str]]:
    """
    A highlight group order as stored: a list of distinct, non-blank names in
    the order given. None and an empty list both mean "no manual order".
    """
    if value is None:
        return None
    if not isinstance(value, (list, tuple)):
        raise ValueError("highlight_group_order must be a list of names.")
    out: list[str] = []
    for item in value:
        if not isinstance(item, str):
            raise ValueError("highlight_group_order must be a list of names.")
        name = item.strip()
        if name and name not in out:
            out.append(name)
    return out or None


# ---------------------------------------------------------------------------
# The variant rule
# ---------------------------------------------------------------------------


def clear_h_comic_catalog(entry) -> None:
    """Clear the catalogue columns the entry's region does not use. Pure."""
    for column in REGION_CLEARS.get(getattr(entry, "region", None), ()):
        if getattr(entry, column, None) is not None:
            setattr(entry, column, None)


def clear_h_comic_list(row, entry) -> None:
    """Clear the reader's counters the entry's region does not use. Pure."""
    for column in LIST_REGION_CLEARS.get(getattr(entry, "region", None), ()):
        if getattr(row, column, None) is not None:
            setattr(row, column, None)


def _validate_catalog(entry) -> None:
    """The entry as it will be: a region it must have, the other vocabulary
    columns tidied (a blank is None)."""
    entry.region = check_region(entry.region)
    entry.originality = clean_choice(entry.originality)
    entry.animation_status = clean_choice(entry.animation_status)


def drop_jp_group_orders(db: Session, entry_ids=None) -> int:
    """
    Delete every account's highlight group order on a JP h-comic - one entry,
    a set, or (None) every JP h-comic. A JP entry has no highlights section
    (owner_where), so an order on it orders nothing. Returns rows deleted;
    does not commit.
    """
    jp = db.query(models.HComic.system_id).filter(
        models.HComic.region == H_COMIC_REGION_JP
    )
    if entry_ids is not None:
        ids = [i for i in entry_ids if i is not None]
        if not ids:
            return 0
        jp = jp.filter(models.HComic.system_id.in_(ids))
    return (
        db.query(models.UserHighlightGroupOrder)
        .filter(models.UserHighlightGroupOrder.media_id.in_(jp.scalar_subquery()))
        .delete(synchronize_session=False)
    )


def h_comic_progress_hook(db: Session, entry) -> None:
    """
    The catalogue half of every form and tracker write: a region required,
    clear by region, keep the label on. Raised as a 422 here because this is
    the one place every write path passes through; whether a value is on its
    list is the router's check (fixed_choices.py).
    """
    try:
        _validate_catalog(entry)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    clear_h_comic_catalog(entry)
    if entry.system_id is not None:
        db.flush()
        gated_labels.ensure_entry_label(db, entry.system_id, LABEL_KEY)
        drop_jp_group_orders(db, [entry.system_id])


def h_comic_progress_hook_list(row, entry) -> None:
    """The reader's half: a blank usefulness is None, and the counters follow
    the region."""
    row.usefulness = clean_choice(row.usefulness)
    clear_h_comic_list(row, entry)


# ---------------------------------------------------------------------------
# Completion
# ---------------------------------------------------------------------------


def mark_h_comic_catalog(entry) -> None:
    """Every reading type's rule: a cancelled serialization stays cancelled."""
    close_serialization(entry)


def mark_h_comic_list(row, entry) -> None:
    """I read all of it: the region's own counter reaches the region's total."""
    row.status = ReadStatus.COMPLETED.value
    if entry.region == H_COMIC_REGION_JP and entry.page_total:
        row.page_fin = entry.page_total
    if entry.region == H_COMIC_REGION_KR and entry.ch_total:
        row.ch_fin = entry.ch_total


def h_comic_counter(row, entry) -> list[tuple]:
    """The region's own counter, the one the detail page's stepper moves."""
    if entry.region == H_COMIC_REGION_JP:
        return [(row.page_fin, entry.page_total)]
    if entry.region == H_COMIC_REGION_KR:
        return [(row.ch_fin, entry.ch_total)]
    return []


# ---------------------------------------------------------------------------
# animation_status, derived from adaptation relations to hentai entries
# ---------------------------------------------------------------------------
#
# The relation reads `from` is the Adaptation of `to` (relation_kinds.py), so
# a hentai adapting an h-comic is the row
#     from_type 'hentai' -adaptation-> to_type 'h-comic'.
# Only that direction counts: a row the other way round says the h-comic
# adapts the hentai, which is not an animation of it.

ANIMATION_ANNOUNCED = "Announced"
ANIMATION_ANIMATED = "Animated"
SOURCE_DERIVED = "derived"
SOURCE_MANUAL = "manual"
_AIRED = frozenset({AiringStatus.AIRING.value, AiringStatus.FINISHED_AIRING.value})


def derived_animation_statuses(db: Session, h_comic_ids) -> dict:
    """
    {h-comic id: derived animation status} for every id with at least one
    adaptation relation from a hentai entry. One query for the whole set.

    `Animated` when any adapting hentai has aired (Airing or Finished
    Airing), otherwise `Announced`. A relation whose hentai no longer exists
    is ignored, as the read side ignores a missing endpoint.
    """
    ids = [i for i in h_comic_ids if i is not None]
    if not ids:
        return {}
    rows = (
        db.query(models.MediaRelation.to_id, models.Hentai.airing_status)
        .join(models.Hentai, models.Hentai.system_id == models.MediaRelation.from_id)
        .filter(
            models.MediaRelation.relation_type == "adaptation",
            models.MediaRelation.from_type == "hentai",
            models.MediaRelation.to_type == MEDIA_TYPE,
            models.MediaRelation.to_id.in_(ids),
        )
        .all()
    )
    out: dict = {}
    for h_comic_id, airing_status in rows:
        if airing_status in _AIRED:
            out[h_comic_id] = ANIMATION_ANIMATED
        else:
            out.setdefault(h_comic_id, ANIMATION_ANNOUNCED)
    return out


def attach_animation_status(db: Session, owner_type: str, entries) -> None:
    """
    Set each h-comic's read-time animation status. No-op for other types.

    Plain attributes, never the column: `animation_status_derived` holds the
    derived value (None when there is none) and `animation_status_source`
    says which one the response serves. HComicResponse swaps the derived
    value in. Writing the column instead would flush the derived value over
    the hand-set one on the next autoflush.

    Only a JP entry derives it. A KR entry has no animation status at all
    (REGION_CLEARS), so it is neither derived nor manual; an entry with no
    region, or one off the list (older data, Pull), is not derived and shows
    the hand-set value.
    """
    if owner_type != MEDIA_TYPE:
        return
    rows = entries if isinstance(entries, list) else [entries]
    if not rows:
        return
    derived = derived_animation_statuses(db, [e.system_id for e in rows])
    for entry in rows:
        region = getattr(entry, "region", None)
        if region == H_COMIC_REGION_KR:
            entry.animation_status_derived = None
            entry.animation_status_source = None
            continue
        value = derived.get(entry.system_id) if region == H_COMIC_REGION_JP else None
        entry.animation_status_derived = value
        entry.animation_status_source = SOURCE_DERIVED if value else SOURCE_MANUAL


def write_animation_status(db: Session, entry, value, viewer=None) -> None:
    """
    The writer for `animation_status` on every form and tracker write. It is
    a nested-collection writer (app/registry.py) rather than a plain column
    set so that it sees the STORED value: the key is lifted out of the
    payload before the columns are applied, and nothing between there and
    here can flush a new value over the old one.

    With no derived status the value is stored, as for any column. While the
    status is derived, the column keeps the hand-set value: a write naming
    the derived value (the form sending back what it was served) or the
    stored one changes nothing, and a write naming any other value is
    refused (422), because it could not take effect while the relation
    stands.
    """
    derived = None
    # Only a JP entry derives it: a KR entry has none (the hook clears it),
    # and one with no region or a region off the list keeps the hand-set one.
    if entry.system_id is not None and getattr(entry, "region", None) == H_COMIC_REGION_JP:
        with db.no_autoflush:
            derived = derived_animation_statuses(db, [entry.system_id]).get(
                entry.system_id
            )
    if derived is None:
        entry.animation_status = value
        return
    if value in (derived, entry.animation_status):
        return
    raise HTTPException(
        status_code=422,
        detail=(
            "animation_status is derived from an adaptation relation to a "
            f"hentai ('{derived}'); remove the relation to set it by hand."
        ),
    )


# ---------------------------------------------------------------------------
# The paths that bypass the router: Pull, sheet restore, Calculate
# ---------------------------------------------------------------------------


def enforce_h_comic_invariants(db: Session) -> dict:
    """
    Re-establish the variant rule over the whole table. Idempotent.

    A Pull writes rows straight to the tables, so neither hook ran: this
    clears by region and clears the reader counters on every list row of an
    h-comic. The label half is gated_labels.enforce_gated_label_invariants,
    which every caller of this runs as well. Does not commit - the caller
    owns the transaction.
    """
    entries = db.query(models.HComic).all()
    by_id = {entry.system_id: entry for entry in entries}
    for entry in entries:
        clear_h_comic_catalog(entry)

    if by_id:
        rows = (
            db.query(models.UserMediaList)
            .filter(models.UserMediaList.media_id.in_(list(by_id)))
            .all()
        )
        for row in rows:
            clear_h_comic_list(row, by_id[row.media_id])
    db.flush()
    drop_jp_group_orders(db)
    db.flush()
    return {"entries": len(entries)}
