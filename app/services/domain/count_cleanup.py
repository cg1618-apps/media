"""
Count cleanup, the first post-processing part (and Pull's): the catalogue
counts no person typed - the totals and counts a source or a sheet wrote -
made sane. A negative count becomes 0; a value that is not a number, "?"
included, becomes empty. A person's progress on their list is never touched:
a save refuses a bad count instead (count_limits).

Anime's special-episode number is text, so it is cleaned its own way: a
plain number in its shortest form (17.0 -> 17, 007 -> 7), anything else as
typed (app/utils/ep_special.py).
"""

import math
from typing import Any

from app.utils.ep_special import normalize_ep_special

# The counts each media type cleans, by its hyphenated key.
COUNT_COLUMNS: dict[str, tuple[str, ...]] = {
    "anime": ("ep_total", "ep_previous"),
    "anime-movie": (),
    "movie": (),
    "tv-show": ("ep_total",),
    "cartoon": ("ep_total",),
    "manga": ("vol_total", "ch_total"),
    "book": ("vol_total_original", "vol_total_tw", "arc_total", "ch_total"),
    "comic": ("issue_total",),
    "game": ("achievements_earned", "achievements_total"),
    "h-comic": ("page_total", "ch_total", "ch_behind"),
    "hentai": ("ep_total",),
    "h-game": ("achievements_earned", "achievements_total"),
}


def clean_count(value: Any) -> Any:
    """A count as cleanup leaves it: None for anything that is not a finite
    number, 0 for a negative one, otherwise the value as it was."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        try:
            number = float(str(value).strip())
        except ValueError:
            return None
    if not math.isfinite(number):
        return None
    if number < 0:
        return 0
    return value if isinstance(value, (int, float)) else number


def clean_counts(media_type: str, entry) -> bool:
    """Clean every count the type keeps on one media entry. True when
    anything changed."""
    changed = False
    for column in COUNT_COLUMNS[media_type]:
        before = getattr(entry, column, None)
        after = clean_count(before)
        if after != before:
            setattr(entry, column, after)
            changed = True
    if media_type == "anime":
        special = normalize_ep_special(entry.ep_special)
        if special != entry.ep_special:
            entry.ep_special = special
            changed = True
    return changed
