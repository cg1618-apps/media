"""
The limits on counts and totals that every edit is held to.

Two rules, both refused on a person's edit and never applied to data no
person typed (Pull, Fill, Replace):

- **Below 0.** No count, total, previous-episode count, runtime, progress,
  order step episode, position or book unit chapter count may be negative.
  The write schemas refuse it (`NonNegativeCounts` in app/schemas/counts.py)
  and so does every path that takes a raw dict: the entry `PATCH`, a units
  item inside one, and `PUT /api/me/list`.
- **Progress above its total.** A list row's progress may not pass the total
  it displays. `progress_overruns` says which of a row's values do, and is
  shared by the request path (write_list_payload) and the check that lists
  every row already above (Control Center, "Progress above total"), so the
  two cannot disagree about what "above" means.

A total that is blank refuses nothing. Values the row's display does not show
are not compared.
"""

from dataclasses import dataclass
from typing import Iterable, Optional

from app.services.domain.book_units import (
    VOLUME_TOTAL_BY_DISPLAY,
    arc_rows,
    effective_progress_display,
)
from app.utils.constants import H_COMIC_REGION_JP, H_COMIC_REGION_KR

# Every field held to "below 0 is refused", with the name a refusal uses.
COUNT_LABELS: dict[str, str] = {
    # Totals and catalogue counts
    "ep_total": "Episode total",
    "ep_previous": "Previous episodes",
    "runtime_min": "Runtime",
    "length_min": "Runtime",
    "vol_total": "Volume total",
    "vol_total_original": "Original volume total",
    "vol_total_tw": "TW volume total",
    "arc_total": "Arc total",
    "ch_total": "Chapter total",
    "issue_total": "Issue total",
    "page_total": "Page total",
    "ch_behind": "Chapters behind",
    "achievements_total": "Achievements total",
    "achievements_earned": "Achievements earned",
    # A reader's progress
    "ep_fin": "Episodes watched",
    "vol_fin": "Volumes read",
    "vol_fin_page": "Page in the current volume",
    "ch_fin": "Chapters read",
    "arc_fin": "Arcs read",
    "ch_fin_in_arc": "Chapters in the current arc",
    "issue_fin": "Issues read",
    "page_fin": "Pages read",
    # An order step and a book unit
    "ep_start": "Start episode",
    "ep_end": "End episode",
    "position": "Position",
    "ch_count": "Chapter count",
}


class CountRefused(ValueError):
    """A write refused by one of the rules above; the message is the 422's."""


def format_count(value) -> str:
    """A count as a refusal shows it: 12.0 as 12, 12.5 as 12.5."""
    number = float(value)
    return str(int(number)) if number.is_integer() else f"{number:g}"


def below_zero_message(field: str) -> str:
    return f"{COUNT_LABELS.get(field, field)} cannot be below 0."


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def below_zero_problem(values: dict, fields: Optional[Iterable[str]] = None) -> Optional[str]:
    """The refusal for the first negative count in `values`, or None. Only
    keys in COUNT_LABELS (narrowed to `fields` when given) are looked at, and
    only numbers - a raw dict's text is the column's to refuse."""
    names = set(COUNT_LABELS) if fields is None else set(fields) & set(COUNT_LABELS)
    for key, value in values.items():
        if key in names and _is_number(value) and value < 0:
            return below_zero_message(key)
    return None


@dataclass(frozen=True)
class Overrun:
    """One value of a list row above the total it displays."""

    field: str
    value: float
    total: float
    label: str
    total_label: str
    # The payload keys whose presence makes a write answerable for this: the
    # counted value, its total, and whatever decides which total applies.
    keys: frozenset[str]

    @property
    def message(self) -> str:
        return (
            f"{self.label} ({format_count(self.value)}) is above "
            f"{self.total_label} ({format_count(self.total)})."
        )


def _over(field, value, total, label, total_label, keys) -> Optional[Overrun]:
    if value is None or total is None:
        return None
    if float(value) > float(total):
        return Overrun(field, float(value), float(total), label, total_label, frozenset(keys))
    return None


# One-counter types: (row field, entry total, label, total label).
_ONE_COUNTER: dict[str, tuple[str, str, str, str]] = {
    "anime": ("ep_fin", "ep_total", "Episodes watched", "the episode total"),
    "tv-show": ("ep_fin", "ep_total", "Episodes watched", "the episode total"),
    "cartoon": ("ep_fin", "ep_total", "Episodes watched", "the episode total"),
    "hentai": ("ep_fin", "ep_total", "Episodes watched", "the episode total"),
    "comic": ("issue_fin", "issue_total", "Issues read", "the issue total"),
}

# The keys any book check answers to: a book's progress fields all move
# together (the arc cursor derives ch_fin), and the display picks the total.
_BOOK_KEYS = frozenset({
    "vol_fin", "arc_fin", "ch_fin", "ch_fin_in_arc", "progress_display",
    "vol_total_original", "vol_total_tw", "ch_total", "units", "type",
})

_VOLUME_TOTAL_LABEL = {
    "vol_total_original": "the original volume total",
    "vol_total_tw": "the TW volume total",
}


def _book_overruns(row, entry) -> list[Optional[Overrun]]:
    display = effective_progress_display(entry, getattr(row, "progress_display", None))
    volume_total = VOLUME_TOTAL_BY_DISPLAY.get(display)
    if volume_total:
        return [_over(
            "vol_fin", row.vol_fin, getattr(entry, volume_total),
            "Volumes read", _VOLUME_TOTAL_LABEL[volume_total], _BOOK_KEYS,
        )]
    if display == "ch":
        return [_over(
            "ch_fin", row.ch_fin, entry.ch_total,
            "Chapters read", "the chapter total", _BOOK_KEYS,
        )]
    arcs = arc_rows(entry)
    found = [_over(
        "arc_fin", row.arc_fin, len(arcs),
        "Arcs read", "the number of arc rows", _BOOK_KEYS,
    )]
    if display == "arc_ch":
        # The arc being read is the one at index arc_fin. Reading past the
        # last arc row (an arc not entered yet) has no chapter count to pass,
        # and nor has an arc whose count is blank or 0.
        current = int(float(row.arc_fin or 0))
        if 0 <= current < len(arcs) and arcs[current].ch_count:
            found.append(_over(
                "ch_fin_in_arc", row.ch_fin_in_arc, arcs[current].ch_count,
                "Chapters in the current arc", "that arc's chapter count", _BOOK_KEYS,
            ))
    return found


def _h_comic_overruns(row, entry) -> list[Optional[Overrun]]:
    if entry.region == H_COMIC_REGION_JP:
        return [_over(
            "page_fin", row.page_fin, entry.page_total,
            "Pages read", "the page total", {"page_fin", "page_total", "region"},
        )]
    if entry.region == H_COMIC_REGION_KR:
        return [_over(
            "ch_fin", row.ch_fin, entry.ch_total,
            "Chapters read", "the chapter total", {"ch_fin", "ch_total", "region"},
        )]
    return []


def progress_overruns(media_type: str, row, entry) -> list[Overrun]:
    """Every value of `row` above the total it displays on `entry`.

    - Anime, TV show, cartoon, hentai: episodes watched vs the episode total;
      comic: issues read vs the issue total; h-comic: the region's counter.
    - Manga: volumes read vs the volume total and chapters read vs the
      chapter total; the page within a volume has no total.
    - Book, by the row's effective progress display: VOL JP/KR and VOL TW
      compare volumes read with that volume total, CH chapters read with the
      chapter total, ARC arcs read with the number of arc rows, and ARC + CH
      that as well as the chapters in the current arc with that arc's count.

    Movies and games have no counter and never overrun.
    """
    if media_type in _ONE_COUNTER:
        field, total, label, total_label = _ONE_COUNTER[media_type]
        found = [_over(
            field, getattr(row, field), getattr(entry, total),
            label, total_label, {field, total},
        )]
    elif media_type == "manga":
        found = [
            _over("vol_fin", row.vol_fin, entry.vol_total,
                  "Volumes read", "the volume total", {"vol_fin", "vol_total"}),
            _over("ch_fin", row.ch_fin, entry.ch_total,
                  "Chapters read", "the chapter total", {"ch_fin", "ch_total"}),
        ]
    elif media_type == "book":
        found = _book_overruns(row, entry)
    elif media_type == "h-comic":
        found = _h_comic_overruns(row, entry)
    else:
        found = []
    return [o for o in found if o is not None]


def check_list_write(
    media_type: str, row, entry, written_keys: Iterable[str]
) -> None:
    """Refuse a write that leaves the row above a total, when the write is
    answerable for it: it carried the value, its total, or what picks the
    total. A row a Pull left above its total is not refused for a write that
    touches none of those - the check "Progress above total" lists it."""
    written = set(written_keys)
    for overrun in progress_overruns(media_type, row, entry):
        if overrun.keys & written:
            raise CountRefused(overrun.message)
