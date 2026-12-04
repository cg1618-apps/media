"""The book /complete halves with the two-stage cursor.

The work's half (serialization) is mark_book_catalog's and leaves every
total as typed; the reader's half (status and every *_fin) is
mark_book_list's, and reads to the volume total the row displays.
"""

from types import SimpleNamespace

import pytest

from app.services.domain.completion import mark_book_catalog, mark_book_list


def arc(position, ch_count):
    return SimpleNamespace(unit_kind="arc", position=position, ch_count=ch_count)


def book(**overrides):
    base = dict(
        units=[],
        serialization_status=None,
        vol_total_original=None,
        vol_total_tw=None,
        arc_total=None,
        ch_total=None,
    )
    base.update(overrides)
    return SimpleNamespace(**base)


def row(**overrides):
    base = dict(status="Active Reading", vol_fin=0, arc_fin=0, ch_fin=0,
                ch_fin_in_arc=0, progress_display=None)
    base.update(overrides)
    return SimpleNamespace(**base)


def test_completing_an_arc_book_closes_every_arc():
    entry = book(units=[arc(1, 100), arc(2, 112)])
    r = row(arc_fin=1, ch_fin_in_arc=101)
    mark_book_catalog(entry)
    mark_book_list(r, entry)
    assert r.status == "Completed"
    assert entry.serialization_status == "完結"
    assert r.arc_fin == 2
    assert r.ch_fin_in_arc == 0
    assert r.ch_fin == 212
    # The totals are the work's, typed or blank; the rows never set them.
    assert entry.ch_total is None
    assert entry.arc_total is None


def test_completing_keeps_the_typed_arc_and_chapter_totals():
    entry = book(units=[arc(1, 100), arc(2, 112)], arc_total=5, ch_total=600)
    mark_book_catalog(entry)
    mark_book_list(row(), entry)
    assert (entry.arc_total, entry.ch_total) == (5, 600)


def test_completing_keeps_the_two_volume_totals_apart():
    entry = book(vol_total_original=12, vol_total_tw=9)
    mark_book_catalog(entry)
    mark_book_list(row(vol_fin=3), entry)
    assert (entry.vol_total_original, entry.vol_total_tw) == (12, 9)


@pytest.mark.parametrize(
    "display, expected",
    [(None, 12), ("vol_original", 12), ("vol_tw", 9)],
)
def test_volumes_read_are_the_total_the_row_displays(display, expected):
    """VOL JP/KR (the default here) reads the original total, VOL TW the TW
    total - not the larger of the two."""
    entry = book(vol_total_original=12, vol_total_tw=9)
    r = row(vol_fin=3, progress_display=display)
    mark_book_list(r, entry)
    assert r.vol_fin == expected
    assert r.ch_fin_in_arc == 0


def test_a_blank_displayed_volume_total_leaves_the_volumes_read():
    entry = book(vol_total_original=None, vol_total_tw=9)
    r = row(vol_fin=3, progress_display="vol_original")
    mark_book_list(r, entry)
    assert r.vol_fin == 3


def test_a_chapter_display_leaves_the_volumes_read():
    entry = book(type="其他", vol_total_original=12, vol_total_tw=9, ch_total=40)
    r = row(vol_fin=3, progress_display="ch")
    mark_book_list(r, entry)
    assert r.vol_fin == 3
    assert r.ch_fin == 40


def test_no_arc_rows_reads_to_the_chapter_total():
    """Mirror of the arc case: a row already above the total comes down to
    it rather than keeping the larger figure."""
    entry = book(type="網路小說", ch_total=40)
    r = row(ch_fin=45)
    mark_book_list(r, entry)
    assert r.ch_fin == 40


def test_no_arc_rows_and_no_chapter_total_leaves_the_chapters_read():
    entry = book(type="網路小說", ch_total=None)
    r = row(ch_fin=45)
    mark_book_list(r, entry)
    assert r.ch_fin == 45


def test_completing_an_already_finished_arc_book_is_idempotent():
    entry = book(units=[arc(1, 50), arc(2, 60)])
    r = row(arc_fin=2, ch_fin_in_arc=0)
    mark_book_catalog(entry)
    mark_book_list(r, entry)
    assert r.status == "Completed"
    assert entry.serialization_status == "完結"
    assert r.arc_fin == 2
    assert r.ch_fin_in_arc == 0
    assert r.ch_fin == 110
    assert entry.ch_total is None
