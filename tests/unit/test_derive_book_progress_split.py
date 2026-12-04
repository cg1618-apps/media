"""
derive_book_progress splits into a catalogue half and a per-user half.

The arithmetic is unchanged - normalize_arc_progress still does the folding -
but arc_total and ch_total are the work's - typed or filled, never derived
from the arc rows - while arc_fin, ch_fin_in_arc and
ch_fin are the reader's and live on their list row. Two people reading the
same web novel fold their own cursors through the same arc widths and land in
different places, which is the whole point.
"""

from app.models import Book, BookUnit, UserMediaList
from app.services.domain.book_units import (
    derive_book_catalog,
    derive_book_list,
)


def _book_with_arcs(*counts):
    entry = Book(type="Web Novel")
    entry.units = [
        BookUnit(unit_kind="arc", position=float(i + 1), ch_count=float(c))
        for i, c in enumerate(counts)
    ]
    return entry


def test_catalog_half_leaves_the_totals_as_typed():
    entry = _book_with_arcs(10, 20, 30)
    entry.arc_total = 5.0
    entry.ch_total = None
    derive_book_catalog(entry)
    assert entry.arc_total == 5.0
    assert entry.ch_total is None


def test_list_half_folds_an_overflowing_cursor_into_the_next_arc():
    entry = _book_with_arcs(10, 20, 30)
    row = UserMediaList(status="Active Reading", arc_fin=0, ch_fin_in_arc=25)
    derive_book_list(row, entry)
    assert row.arc_fin == 1.0
    assert row.ch_fin_in_arc == 15.0
    assert row.ch_fin == 25.0


def test_list_half_borrows_downward_on_a_negative_cursor():
    entry = _book_with_arcs(10, 20, 30)
    row = UserMediaList(status="Active Reading", arc_fin=2, ch_fin_in_arc=-5)
    derive_book_list(row, entry)
    assert row.arc_fin == 1.0


def test_a_volume_only_type_clears_both_halves():
    """'輕小說' is counted in volumes, so arcs carry no meaning for it -
    even when a Pull has carried arc rows in."""
    entry = _book_with_arcs(10, 20)
    entry.type = "輕小說"
    row = UserMediaList(status="Active Reading", arc_fin=1, ch_fin_in_arc=5)
    derive_book_catalog(entry)
    derive_book_list(row, entry)
    assert entry.arc_total is None
    assert entry.ch_total is None
    assert row.arc_fin == 0
    assert row.ch_fin == 0
    assert row.ch_fin_in_arc == 0


def test_both_halves_are_idempotent():
    entry = _book_with_arcs(10, 20)
    row = UserMediaList(status="Active Reading", arc_fin=1, ch_fin_in_arc=5)
    derive_book_catalog(entry)
    derive_book_list(row, entry)
    first = (
        entry.arc_total, entry.ch_total, row.arc_fin, row.ch_fin_in_arc, row.ch_fin
    )
    derive_book_catalog(entry)
    derive_book_list(row, entry)
    assert (
        entry.arc_total, entry.ch_total, row.arc_fin, row.ch_fin_in_arc, row.ch_fin
    ) == first
