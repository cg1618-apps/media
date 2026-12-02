"""
hltb_utils.py
Pure helpers for the HowLongToBeat lookup: the game page URL and the id it
carries, the comparison key a title is matched on, the rule that picks the
one search result a game is, and the three times read off that result. No
I/O lives here.
"""

import re
from typing import Any, Dict, Iterable, Optional

from app.utils.name_normalize import normalize_name, split_names

GAME_URL = "https://howlongtobeat.com/game/{game_id}"
# The id in a stored game page link, typed or fetched.
GAME_URL_PATTERN = re.compile(r"howlongtobeat\.com/game/(\d+)", re.I)

# Which search-result field fills which column. The result carries the
# averages in SECONDS; the columns hold hours.
TIME_FIELDS = (
    ("comp_main", "hltb_main"),
    ("comp_plus", "hltb_main_extra"),
    ("comp_100", "hltb_completionist"),
)
SECONDS_PER_HOUR = 3600.0

# Dropped before NFKC, which would otherwise spell ™ out as "TM" and make
# "Portal™" a different key from "Portal".
_MARKS = str.maketrans("", "", "™®©")
# Everything that is not a letter or a digit, in any script.
_NOT_A_WORD_CHAR = re.compile(r"[\W_]+")


def hltb_link_for(game_id: int) -> str:
    """HowLongToBeat's page for one of its games."""
    return GAME_URL.format(game_id=int(game_id))


def hltb_game_id_from_link(url: Optional[str]) -> Optional[int]:
    """The HowLongToBeat game id in a game page link, or None for an empty
    value or any other page."""
    if not url:
        return None
    match = GAME_URL_PATTERN.search(str(url))
    return int(match.group(1)) if match else None


def _hours(seconds: Any) -> Optional[float]:
    """Seconds as hours to one decimal. 0 is HowLongToBeat's "no data", not
    zero hours, so it is None like a missing value."""
    try:
        value = float(seconds)
    except (TypeError, ValueError):
        return None
    if value <= 0:
        return None
    return round(value / SECONDS_PER_HOUR, 1)


def hltb_times(record: Optional[Dict[str, Any]]) -> Dict[str, Optional[float]]:
    """
    The three time columns off one search result: comp_main is the main
    story, comp_plus main + extras, comp_100 the completionist time. Each is
    None where the result has no data (0, missing, or unreadable) - such a
    value is never written.
    """
    record = record or {}
    return {column: _hours(record.get(field)) for field, column in TIME_FIELDS}


def hltb_result_for_id(
    candidates: Iterable[Dict[str, Any]], game_id: int
) -> Optional[Dict[str, Any]]:
    """The search result whose game_id is `game_id`, or None. How an entry
    that already has a link finds its own record again: the link says which
    game it is, so the name rule is not asked."""
    for candidate in candidates:
        try:
            if int(candidate.get("game_id") or 0) == int(game_id):
                return candidate
        except (TypeError, ValueError):
            continue
    return None


def hltb_match_key(name: Optional[str]) -> str:
    """
    The key two titles are compared on: normalize_name's width, case and
    whitespace folding, with punctuation and trademark signs dropped too -
    "The Witcher 3: Wild Hunt" and "the witcher 3 - wild hunt" are one title.
    Comparison only; nothing stores it.
    """
    if not name:
        return ""
    return _NOT_A_WORD_CHAR.sub("", normalize_name(str(name).translate(_MARKS)))


def _keys(names: Iterable[Optional[str]]) -> set[str]:
    return {key for key in (hltb_match_key(n) for n in names) if key}


def pick_hltb_game(
    candidates: Iterable[Dict[str, Any]],
    names: Iterable[Optional[str]],
    year: Optional[int],
) -> Optional[Dict[str, Any]]:
    """
    The HowLongToBeat search result a game is, out of one search's `data`,
    or None. The record itself is returned, not only its game_id, because
    the three times are read off it.

    A wrong link is worse than no link, so only exactly one candidate passes:

    1. A candidate whose own `game_name` equals one of the game's names on
       hltb_match_key. Only when none does is `game_alias` - a
       comma-separated list - consulted the same way, so another entry
       listing our title as an alias cannot make an exact name ambiguous.
    2. More than one candidate left, and the release year known: keep the
       ones whose `release_world` is that year. The year breaks ties and
       nothing else - a lone exact match is kept even when its year
       differs, because HowLongToBeat's worldwide year and this collection's
       release_date disagree often enough (a JP release a year early) that
       refusing on it would lose more right links than wrong ones.
    3. One game_id left is the answer - its first record; none, or
       several, is None.
    """
    wanted = _keys(names)
    if not wanted:
        return None

    candidates = [c for c in candidates if c.get("game_id")]
    pool = [c for c in candidates if hltb_match_key(c.get("game_name")) in wanted]
    if not pool:
        pool = [
            c
            for c in candidates
            if _keys(split_names(c.get("game_alias"))) & wanted
        ]

    if len({int(c["game_id"]) for c in pool}) > 1 and year:
        pool = [c for c in pool if c.get("release_world") == year]

    ids = {int(c["game_id"]) for c in pool}
    return pool[0] if len(ids) == 1 else None
