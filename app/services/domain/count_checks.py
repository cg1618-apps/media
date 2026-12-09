"""
The count checks of the Control Center, and the counts Calculate All reports
from them (steps 7 and 9):

* Progress above total: every account's list rows above the total they
  display. An edit refuses that (count_limits.progress_overruns, the same
  rule), but a Pull restores a row as it was backed up, and a total can be
  lowered after another account read past it - so a row can still get there.
* Book totals and unit rows: every book with more arc rows than its arc
  total, whose arc rows' chapter counts add up to more than its chapter
  total, or holding unit rows of a kind its book type does not take
  (BOOK_UNIT_KINDS_BY_TYPE: 輕小說 / 小說 volumes only, 網路小說 arcs) - a
  Pull, or a type changed after the rows were entered, can leave them. The totals are typed or filled and never derived from the rows
  (book_units.derive_book_catalog), so the two can disagree; fewer rows than
  the total is a book whose units are not all entered, which is normal and
  not listed.

Each check is read-only, logs nothing and changes nothing; each row carries
what the SPA needs to name the media entry and link to it. A media entry of a
gated type the viewer's mode cannot see is left out, and not counted
(gated_types.unseeable_gated_types). A None viewer - not a request - sees
everything.
"""

from typing import Optional

from sqlalchemy.orm import Session, selectinload

from app import models
from app.services.domain.book_unit_writer import unit_kinds_for_type
from app.services.domain.book_units import arc_rows
from app.services.domain.count_limits import progress_overruns
from app.services.domain.display_name import media_sort_names, title_sort_key
from app.services.rbac.gated_types import unseeable_gated_types

# The types whose list rows have a total to pass (count_limits).
_COUNTED_TYPES = ("anime", "tv-show", "cartoon", "hentai", "comic", "manga", "book", "h-comic")


def _model(media_type: str):
    # Imported here: app.utils.media_resolver imports app.models, which
    # loads this package's modules while it initialises.
    from app.utils.media_resolver import MEDIA_TABLES

    return MEDIA_TABLES[media_type].model


def _number(value):
    """A count as JSON shows it: 12.0 as 12."""
    number = float(value)
    return int(number) if number.is_integer() else number


def find_progress_above_total(db: Session, viewer: Optional[object]) -> dict:
    """
    Every list row, of every account, above the total it displays: `{count,
    rows: [{username, system_id, public_id, media_type, name, field, label,
    value, total, total_label, message}]}`, one row per value above its
    total (a manga row can pass both its totals), sorted by account, media
    type and name.
    """
    hidden = unseeable_gated_types(db, viewer)
    types = [t for t in _COUNTED_TYPES if t not in hidden]
    listed = (
        db.query(models.UserMediaList, models.Media, models.User.username)
        .join(models.Media, models.Media.system_id == models.UserMediaList.media_id)
        .join(models.User, models.User.id == models.UserMediaList.user_id)
        .filter(models.Media.media_type.in_(types))
        .all()
    )
    ids_by_type: dict = {}
    for _row, media, _username in listed:
        ids_by_type.setdefault(media.media_type, set()).add(media.system_id)
    entries: dict = {}
    for media_type, ids in ids_by_type.items():
        model = _model(media_type)
        query = db.query(model).filter(model.system_id.in_(ids))
        if media_type == "book":
            query = query.options(selectinload(models.Book.units))
        entries.update({e.system_id: e for e in query})

    sort_names = media_sort_names(db, [media for _row, media, _u in listed])
    found = []
    for row, media, username in listed:
        entry = entries.get(media.system_id)
        if entry is None:
            continue
        for overrun in progress_overruns(media.media_type, row, entry):
            found.append((username, media, overrun))
    found.sort(key=lambda f: (
        f[0], f[1].media_type, title_sort_key(sort_names.get(f[1].system_id)), f[2].field,
    ))
    rows = [
        {
            "username": username,
            "system_id": str(media.system_id),
            "public_id": media.public_id,
            "media_type": media.media_type,
            "name": media.display_name,
            "field": overrun.field,
            "label": overrun.label,
            "value": _number(overrun.value),
            "total": _number(overrun.total),
            "total_label": overrun.total_label,
            "message": overrun.message,
        }
        for username, media, overrun in found
    ]
    return {"count": len(rows), "rows": rows}


def find_book_totals_over(db: Session, viewer: Optional[object]) -> dict:
    """
    Every book whose arc rows pass its totals - more arc rows than
    `arc_total`, or arc `ch_count`s adding up to more than `ch_total`, each
    only when that total is set - or that holds unit rows of a kind its type
    does not take. `{count, books: [{system_id, public_id, name, arc_rows,
    arc_total, arcs_over, ch_sum, ch_total, chapters_over, book_type,
    wrong_kinds}]}`, sorted by name; `wrong_kinds` the kinds held that the
    type does not take, sorted, empty when none. Book is not a gated type, so
    `viewer` hides nothing here; it is taken so every check reads alike.
    """
    del viewer
    books = (
        db.query(models.Book)
        .options(selectinload(models.Book.units))
        .filter(models.Book.units.any())
        .all()
    )
    found = []
    for book in books:
        arcs = arc_rows(book)
        ch_sum = sum(float(u.ch_count or 0) for u in arcs)
        arcs_over = book.arc_total is not None and len(arcs) > float(book.arc_total)
        chapters_over = book.ch_total is not None and ch_sum > float(book.ch_total)
        taken = set(unit_kinds_for_type(book.type))
        wrong_kinds = sorted({u.unit_kind for u in book.units} - taken)
        if arcs_over or chapters_over or wrong_kinds:
            found.append((book, len(arcs), ch_sum, arcs_over, chapters_over, wrong_kinds))

    media = {
        m.system_id: m
        for m in db.query(models.Media).filter(
            models.Media.system_id.in_([f[0].system_id for f in found])
        )
    } if found else {}
    sort_names = media_sort_names(db, list(media.values()))
    found.sort(key=lambda f: title_sort_key(sort_names.get(f[0].system_id)))
    rows = [
        {
            "system_id": str(book.system_id),
            "public_id": media[book.system_id].public_id,
            "name": media[book.system_id].display_name,
            "arc_rows": count,
            "arc_total": _number(book.arc_total) if book.arc_total is not None else None,
            "arcs_over": arcs_over,
            "ch_sum": _number(ch_sum),
            "ch_total": _number(book.ch_total) if book.ch_total is not None else None,
            "chapters_over": chapters_over,
            "book_type": book.type,
            "wrong_kinds": wrong_kinds,
        }
        for book, count, ch_sum, arcs_over, chapters_over, wrong_kinds in found
    ]
    return {"count": len(rows), "books": rows}
