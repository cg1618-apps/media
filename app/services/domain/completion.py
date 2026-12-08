"""Completion checks and mark-completed mutations."""

import logging
from typing import Optional

from app.database import get_taipei_now
from app.services.domain.book_units import (
    VOLUME_TOTAL_BY_DISPLAY,
    arc_rows,
    effective_progress_display,
)
from app.utils.constants import (
    BOOK_VOLUME_ONLY_TYPES,
    COMPLETED_WATCH_STATUSES,
)

logger = logging.getLogger(__name__)


def mark_tv_catalog(entry) -> None:
    """The catalogue half of finishing an anime, TV show, cartoon or hentai: the work
    has finished airing. Nothing here is one person's opinion."""
    entry.airing_status = "Finished Airing"


def mark_tv_list(row, entry) -> None:
    """The personal half: I finished it, and I saw every episode there is."""
    row.status = "Completed"
    if getattr(entry, "ep_total", None) is not None:
        row.ep_fin = entry.ep_total
    # Finished means nothing is paused part-way.
    row.time_fin = None


def mark_movie_catalog(entry) -> None:
    """The catalogue half of finishing a movie or an anime movie: it is out."""
    entry.release_status = "Released"


def mark_movie_list(row, entry) -> None:
    row.status = "Completed"
    row.time_fin = None


def close_serialization(entry) -> None:
    """A reading type's serialization is finished by Mark completed. A
    cancelled serialization stays cancelled, on every type - finishing what
    exists does not make 腰斬 into 完結."""
    if entry.serialization_status != "腰斬":
        entry.serialization_status = "完結"


def mark_reading_catalog(entry) -> None:
    """Manga's catalogue half: the serialization closes (close_serialization)."""
    close_serialization(entry)


def mark_reading_list(row, entry) -> None:
    row.status = "Completed"
    if entry.ch_total:
        row.ch_fin = entry.ch_total
    if entry.vol_total:
        row.vol_fin = entry.vol_total
    row.vol_fin_page = 0


def mark_comic_catalog(entry) -> None:
    close_serialization(entry)
    issue_vals = [v for v in [entry.issue_total] if v is not None]
    if issue_vals:
        entry.issue_total = max(issue_vals)


def mark_comic_list(row, entry) -> None:
    row.status = "Completed"
    issue_vals = [v for v in [entry.issue_total, row.issue_fin] if v is not None]
    if issue_vals:
        row.issue_fin = max(issue_vals)


def mark_game_catalog(entry) -> None:
    """A game has no catalogue-side notion of being finished. completion_level,
    the three all_* flags and the achievement pair are independent axes only
    the player knows, so nothing is set here - the function exists so the
    registry can name a catalogue half for every type."""
    return None


def mark_game_list(row, entry) -> None:
    row.status = "Completed"


def mark_book_catalog(entry) -> None:
    """
    Book's catalogue half: the serialization closes (close_serialization),
    and 腰斬 stays 腰斬.

    Every total is left as typed: the two volume totals are kept apart (a
    TW run can be shorter than the original), and arc_total and ch_total are
    never worked out from the arc rows, which are often incomplete.
    """
    close_serialization(entry)


def mark_book_list(row, entry) -> None:
    """
    Book's personal half: read to the end of what the row displays.

    Volumes read become the volume total the row displays (VOL TW -> the TW
    total, VOL JP/KR -> the original total) when that total is known; a row
    showing chapters or arcs keeps its volumes read as they are. A book with
    arc rows closes every arc and takes their chapter counts' sum; one
    without takes the chapter total when it is known. A volume-only book
    (輕小說, 小說) moves its volumes only: arc and chapter progress are left
    untouched.
    """
    row.status = "Completed"

    display = effective_progress_display(entry, getattr(row, "progress_display", None))
    volume_total = VOLUME_TOTAL_BY_DISPLAY.get(display)
    if volume_total and getattr(entry, volume_total, None) is not None:
        row.vol_fin = getattr(entry, volume_total)

    if getattr(entry, "type", None) in BOOK_VOLUME_ONLY_TYPES:
        return

    arcs = arc_rows(entry)
    row.ch_fin_in_arc = 0
    if arcs:
        row.arc_fin = float(len(arcs))
        row.ch_fin = float(sum(float(u.ch_count or 0) for u in arcs))
        return

    arc_vals = [v for v in [entry.arc_total, row.arc_fin] if v is not None]
    if arc_vals:
        row.arc_fin = max(arc_vals)
    if entry.ch_total is not None:
        row.ch_fin = entry.ch_total


# ---------------------------------------------------------------------------
# Progress counters: the (finished, total) pairs a type's tracker steps through.
# A save that carries any one of them up to its total finishes the entry - see
# reached_total and write_list_payload in app/services/domain/user_list.py.
# ---------------------------------------------------------------------------


def episode_counter(row, entry) -> list[tuple]:
    return [(row.ep_fin, entry.ep_total)]


def chapter_counter(row, entry) -> list[tuple]:
    return [(row.ch_fin, entry.ch_total)]


def issue_counter(row, entry) -> list[tuple]:
    return [(row.issue_fin, entry.issue_total)]


def manga_counter(row, entry) -> list[tuple]:
    """Chapters against the chapter total, and volumes against the volume
    total: either one reaching its total is the end."""
    return [(row.ch_fin, entry.ch_total), (row.vol_fin, entry.vol_total)]


def book_counter(row, entry) -> list[tuple]:
    """A volume-only book (輕小說, 小說) counts volumes read against the volume
    total its row shows (VOL TW -> the TW total, VOL JP/KR -> the original
    total); every other book counts chapters."""
    if getattr(entry, "type", None) not in BOOK_VOLUME_ONLY_TYPES:
        return chapter_counter(row, entry)
    display = effective_progress_display(entry, getattr(row, "progress_display", None))
    volume_total = VOLUME_TOTAL_BY_DISPLAY.get(display)
    total = getattr(entry, volume_total, None) if volume_total else None
    return [(row.vol_fin, total)]


def reached_total(fin_before, fin_after, total) -> bool:
    """True when this write carried the counter from below its total to it.

    A crossing, not a level: an entry already at its total, or one whose
    total is unknown, is left alone, so re-saving a finished counter never
    re-finishes it.
    """
    if not total or fin_after is None:
        return False
    return (fin_before or 0) < total <= fin_after


def reached_any_total(before: list[tuple], after: list[tuple]) -> bool:
    """True when the write carried any one of a type's counters across its
    total (reached_total), each compared with the same counter before it."""
    return any(
        reached_total(fin_before, fin_after, total)
        for (fin_before, _), (fin_after, total) in zip(before, after)
    )


def apply_list_completion_timestamp(
    row, status_value: Optional[str], status_before: Optional[str]
) -> None:
    """
    Stamps the list row's completed_at when the row moves INTO a Completed
    status, so completed_at is this user's latest finish: an entry finished,
    moved back to an unfinished status and finished again sorts as finished
    today. A write that keeps an already-completed row completed keeps its
    stamp. Per user, because two people finish the same anime on different
    days and one shared column cannot hold both dates.
    """
    if status_value not in COMPLETED_WATCH_STATUSES:
        return
    if status_before not in COMPLETED_WATCH_STATUSES or row.completed_at is None:
        row.completed_at = get_taipei_now()
