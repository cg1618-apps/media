"""
Size-bucket arithmetic and resolution.

A bucket is a standing property of a grouping tier - a series *is* "2 Seasons"
whether or not it is currently planned - so it lives on franchise and series
rather than on the plan_next row. It must also vary per media type, because one
franchise can hold both anime and TV show entries, so it is stored as two JSONB
maps keyed by media type:

    size_group_derived  written by Calculate, rewritten freely
    size_group_manual   written by the admin, never touched by Calculate

The effective value is the manual key if present, else the derived one. Two
maps rather than one map plus an "is overridden" flag: Calculate can never
stomp an edit, and clearing an override is just removing a key.

A media entry's own group is never stored: the Plan page works it out when it
draws the row (frontend/src/utils/planNext.js, entryBucket).

Every function here is pure. Callers pass the numbers and maps in, so the
boundaries can be tested exhaustively without a database.
"""

from typing import Optional

from app.utils.plan_next_kinds import SIZE_THRESHOLDS


def bucket_for(media_type: str, measure: Optional[float]) -> Optional[str]:
    """
    The bucket key for a measured size, or None.

    `measure` is whatever SIZE_MEASURE names for the type: summed ep_total,
    entry count, or summed issue_total. A missing or zero measure has no
    bucket - nothing was measured, which is not the same as being small.
    """
    bands = SIZE_THRESHOLDS.get(media_type)
    if not bands or not measure or measure <= 0:
        return None
    for upper, key in bands:
        if upper is None or measure <= upper:
            return key
    return None


def effective_bucket(
    derived: Optional[dict],
    manual: Optional[dict],
    media_type: str,
) -> Optional[str]:
    """A group's bucket for one media type: manual key wins, else derived."""
    if manual and media_type in manual and manual[media_type]:
        return manual[media_type]
    if derived and media_type in derived and derived[media_type]:
        return derived[media_type]
    return None


# The airing types an anime is measured by, and the episode count below which
# an ONA is a short and not a season.
ANIME_SIZED_AIRING_TYPES = frozenset({"TV", "ONA"})
ANIME_ONA_MIN_EPISODES = 6


def anime_counts_toward_size(
    airing_type: Optional[str], ep_total: Optional[float], ep_special: Optional[str]
) -> bool:
    """
    Whether an anime media entry is part of how long its series or franchise
    is: a TV anime, or an ONA of 6 or more episodes. Movies, OVAs, OADs,
    specials, shorter ONAs, a row with no airing type and a row numbered as
    a special episode (ep_special) are not seasons, so they are not counted.

    The same test decides whether a media entry has a size group of its own
    (frontend/src/utils/planNext.js, animeEntryBucket - keep the two in step).
    """
    if ep_special:
        return False
    if airing_type == "TV":
        return True
    return airing_type == "ONA" and (ep_total or 0) >= ANIME_ONA_MIN_EPISODES
