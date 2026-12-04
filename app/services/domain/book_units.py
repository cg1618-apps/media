"""
Book unit arithmetic — rollover, derivation, and the display-key fallback.

Pure functions: no session, no queries. They are called from the router
(every write path) and from run_sync_book (Calculate), so they must be
idempotent — running them twice on the same entry changes nothing.
"""

from app.utils.constants import BOOK_UNIT_KEY_PREFIX, BOOK_VOLUME_ONLY_TYPES


def _num(val) -> float:
    return float(val or 0)


def normalize_arc_progress(arc_counts, arc_fin, ch_fin_in_arc):
    """
    Fold an out-of-range chapter cursor into the right arc.

    arc_counts is every arc's ch_count in position order. arc_fin counts arcs
    that are *fully* finished, so the arc being read is at index arc_fin.

    Carrying up stops at the last recorded arc: an ongoing web novel is read
    into an arc nobody has entered yet, and clamping would discard that.
    An arc with an unknown (zero or null) count also stops the carry, because
    there is no width to subtract.
    """
    counts = [_num(c) for c in arc_counts]
    total = len(counts)
    fin = max(0, int(_num(arc_fin)))
    ch = _num(ch_fin_in_arc)

    # Borrow downward: a negative cursor means stepping back past the start
    # of the current arc, into the end of the previous one.
    while ch < 0 and fin > 0:
        fin -= 1
        ch += counts[fin]
    if ch < 0:
        ch = 0.0

    # Carry upward while the current arc has a known width and is full.
    while fin < total:
        width = counts[fin]
        if width <= 0 or ch < width:
            break
        ch -= width
        fin += 1

    return fin, ch


def clear_chapter_catalog(entry) -> None:
    """
    Blank the work's chapter and arc totals on a volume-only book.

    A 輕小說 or a 小說 is counted in volumes, so these carry no meaning
    for it. Both are nullable, so both go to None.
    """
    entry.arc_total = None
    entry.ch_total = None


def clear_chapter_list(row) -> None:
    """The reader's half of the same clear: the counters go to 0, not None -
    they are a position, and position zero is where you are before you start."""
    row.arc_fin = 0
    row.ch_fin = 0
    row.ch_fin_in_arc = 0


def derive_book_catalog(entry) -> None:
    """
    The work's half of a book save: clear the chapter and arc totals on a
    volume-only type, and nothing else.

    arc_total, ch_total and both volume totals are typed or filled from an
    external source and never worked out from the unit rows: a book's unit
    information is often incomplete, so the rows' count or chapter sum is not
    the work's length. The check "Book totals and unit rows" lists a book
    whose rows go past its totals. A volume-only type is cleared even when
    arc rows are present, which a Pull can carry in.

    Pure: no session, no queries, and idempotent, because it is called from
    every write path and from Calculate.
    """
    if getattr(entry, "type", None) in BOOK_VOLUME_ONLY_TYPES:
        clear_chapter_catalog(entry)


def derive_book_list(row, entry) -> None:
    """
    Recompute one reader's arc_fin, ch_fin_in_arc and ch_fin from the work's
    arc rows and their own cursor.

    Two people reading the same web novel fold their own cursors through the
    same arc widths and land in different places, which is the whole point.
    """
    if getattr(entry, "type", None) in BOOK_VOLUME_ONLY_TYPES:
        clear_chapter_list(row)
        return

    arcs = sorted(
        (u for u in (entry.units or []) if u.unit_kind == "arc"),
        key=lambda u: _num(u.position),
    )
    if not arcs:
        # No arcs: the flat ch_fin the reader typed stands, and only the
        # in-arc cursor is meaningless.
        row.ch_fin_in_arc = 0
        return

    counts = [_num(u.ch_count) for u in arcs]
    fin, ch = normalize_arc_progress(counts, row.arc_fin, row.ch_fin_in_arc)

    row.arc_fin = float(fin)
    row.ch_fin_in_arc = float(ch)
    row.ch_fin = float(sum(counts[:fin]) + ch)


# ---------------------------------------------------------------------------
# Progress display: which counter a reader's row shows. Mirror of
# progressDisplayOptions / derivedProgressDisplay / effectiveProgressDisplay in
# frontend/src/lib/bookUnits.js - a row is checked against the total it
# displays, so the two must agree on which that is.
# ---------------------------------------------------------------------------

BOOK_WEB_TYPE = "網路小說"

# The types that follow 其他's rules: a progress display derived from which
# kind of unit rows the book has.
_FLAT_KIND_TYPES = ("短篇集", "指南/設定集", "其他")

# Which total each volume display reads.
VOLUME_TOTAL_BY_DISPLAY = {"vol_original": "vol_total_original", "vol_tw": "vol_total_tw"}


def arc_rows(entry) -> list:
    """The book's arc rows in position order."""
    return sorted(
        (u for u in (getattr(entry, "units", None) or []) if u.unit_kind == "arc"),
        key=lambda u: _num(u.position),
    )


def progress_display_options(entry) -> tuple[str, ...]:
    """The progress_display values this book may show: volume counters except
    on 網路小說, a chapter counter except on the volume-only types, and the two
    arc counters only once the book has arc rows."""
    book_type = getattr(entry, "type", None)
    values: list[str] = []
    if book_type != BOOK_WEB_TYPE:
        values += ["vol_original", "vol_tw"]
    if book_type not in BOOK_VOLUME_ONLY_TYPES:
        values.append("ch")
        if arc_rows(entry):
            values += ["arc", "arc_ch"]
    return tuple(values)


def derived_progress_display(entry) -> str:
    """The display a row with no progress_display of its own shows."""
    book_type = getattr(entry, "type", None)
    if book_type == BOOK_WEB_TYPE:
        return "arc_ch" if arc_rows(entry) else "ch"
    if book_type in _FLAT_KIND_TYPES:
        kinds = {u.unit_kind for u in (getattr(entry, "units", None) or [])}
        return "ch" if kinds & {"story", "chapter"} else "vol_original"
    return "vol_original"


def effective_progress_display(entry, progress_display) -> str:
    """The row's own progress_display when the book can show it, else the
    derived one - a Pull or a type change can leave a value behind that the
    type no longer has."""
    if progress_display and progress_display in progress_display_options(entry):
        return progress_display
    return derived_progress_display(entry)


def unit_display_key(unit_kind, position, unit_key) -> str:
    """
    The label shown for a unit. An explicit unit_key always wins; otherwise
    generate one from kind and position ("Vol 1", "Arc 2"). Display-time only
    — the generated value is never stored.
    """
    if unit_key and str(unit_key).strip():
        return str(unit_key).strip()
    prefix = BOOK_UNIT_KEY_PREFIX.get(unit_kind, "Unit")
    pos = _num(position)
    shown = int(pos) if pos == int(pos) else pos
    return f"{prefix} {shown}"
