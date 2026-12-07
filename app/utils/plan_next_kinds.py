"""
The vocabulary of `plan_next.scope` and of the size buckets on franchise and
series. ALLOWED_SCOPES is keyed by kind first, then media type, since which
scopes a media type may use depends on whether the row is a next-up queue
entry or a rewatch mark.

Deliberately shaped like app/utils/relation_kinds.py: a frozen dataclass per
value, dicts keyed by the value stored in the column, and helpers for
validation. Both are registries for cross-table facts and read the same way on
purpose.

Media type keys are the hyphenated ones from MEDIA_TABLES in
app/utils/media_resolver.py, so plan_next agrees with media_relation and
order_item on what a media_type value looks like.

This module is the single source of truth for the API validator, the Calculate
derivation, the admin dropdowns and the docs tables. GET /api/plan-next/kinds
exposes it over HTTP as a documented public endpoint, but nothing in the
frontend calls it: frontend/src/config/planNextGroups.js is a hand-maintained
parallel copy of the scope/size-group vocabulary and must be kept in sync by
hand whenever this module changes. SIZE_THRESHOLDS below has its own
frontend-side copy too - see COMIC_BANDS in frontend/src/utils/planNext.js.
"""

import math
from dataclasses import dataclass
from typing import Optional

from app.utils.media_resolver import MEDIA_TYPE_KEYS


@dataclass(frozen=True)
class SizeGroup:
    """One size bucket: the value stored, and how it reads in the UI."""

    key: str
    label: str


SCOPES: tuple[str, ...] = ("entry", "series", "franchise")

# The two things a Plan row can mean. Not a DB enum: validated in the API
# layer, the same choice media_type and scope already make, so adding a kind
# needs no migration.
KINDS: tuple[str, ...] = ("next", "rewatch")

# Which scopes each media type may use, per kind. The two maps differ on
# purpose: anime and cartoon are queued by series too but rewatched one media
# entry or a whole franchise at a time, and books are reread at every tier
# though they are only ever queued one book at a time.
ALLOWED_SCOPES: dict[str, dict[str, frozenset[str]]] = {
    "next": {
        "anime": frozenset({"entry", "series", "franchise"}),
        "movie": frozenset({"entry", "series", "franchise"}),
        "tv-show": frozenset({"entry", "series", "franchise"}),
        "cartoon": frozenset({"entry", "series", "franchise"}),
        "comic": frozenset({"entry", "series"}),
        "anime-movie": frozenset({"entry"}),
        "manga": frozenset({"entry"}),
        "book": frozenset({"entry"}),
        "game": frozenset({"entry"}),
        "h-comic": frozenset({"entry"}),
        "hentai": frozenset({"entry"}),
        "h-game": frozenset({"entry", "series", "franchise"}),
    },
    "rewatch": {
        "anime": frozenset({"entry", "franchise"}),
        "movie": frozenset({"entry", "series", "franchise"}),
        "tv-show": frozenset({"entry", "series", "franchise"}),
        "cartoon": frozenset({"entry", "franchise"}),
        "comic": frozenset({"entry", "series"}),
        "anime-movie": frozenset({"entry"}),
        "manga": frozenset({"entry"}),
        "book": frozenset({"entry", "series", "franchise"}),
        "game": frozenset({"entry", "series", "franchise"}),
        "h-comic": frozenset({"entry"}),
        "hentai": frozenset({"entry"}),
        "h-game": frozenset({"entry", "series", "franchise"}),
    },
}

# Upper bound of each band (inclusive), paired with the bucket key it yields.
# Read in order; a None bound is the open-ended last band. A type absent from
# this dict has no bucket vocabulary at all. A fraction is banded by its value:
# anime's 24 EP band runs to just below 30 (_BELOW_30), so 12.5 is 24 EP,
# 29.5 is 24 EP and 30 is 30+ EP.
# Keep in sync with COMIC_BANDS in frontend/src/utils/planNext.js (comic only)
# and with frontend/src/config/planNextGroups.js (all media types).
_BELOW_30 = math.nextafter(30, 0)  # the largest number below 30

SIZE_THRESHOLDS: dict[str, tuple[tuple[Optional[float], str], ...]] = {
    "anime": ((12, "12ep"), (_BELOW_30, "24ep"), (None, "30ep_plus")),
    "tv-show": ((1, "1season"), (2, "2season"), (None, "3season_plus")),
    "cartoon": ((1, "1season"), (2, "2season"), (None, "3season_plus")),
    "movie": ((1, "standalone"), (3, "2_3movies"), (None, "4movies_plus")),
    "comic": ((3, "1_3"), (10, "4_10"), (None, "11_plus")),
}

# What number the thresholds are read against. "count" is the number of the
# group's entries of that type; the two sums add a per-entry column, so two
# 12-episode anime seasons read as one 24ep commitment. Anime sums TV anime
# and ONAs of 6+ episodes only (size_group.anime_counts_toward_size).
SIZE_MEASURE: dict[str, str] = {
    "anime": "sum_ep_total",
    "tv-show": "count",
    "cartoon": "count",
    "movie": "count",
    "comic": "sum_issue_total",
}

_LABELS: dict[str, str] = {
    "12ep": "12 EP",
    "24ep": "24 EP",
    "30ep_plus": "30+ EP",
    "1season": "1 Season",
    "2season": "2 Seasons",
    "3season_plus": "3+ Seasons",
    "standalone": "Standalone",
    "2_3movies": "2-3 Movies",
    "4movies_plus": "4+ Movies",
    "1_3": "1-3 Issues",
    "4_10": "4-10 Issues",
    "11_plus": "11+ Issues",
}

SIZE_GROUPS: dict[str, tuple[SizeGroup, ...]] = {
    media_type: tuple(SizeGroup(key, _LABELS[key]) for _, key in bands)
    for media_type, bands in SIZE_THRESHOLDS.items()
}


# The groups a queued game may be filed under on the Plan page's Do next tab,
# in display order. A row with none is shown ungrouped, after these. Only a
# game's or an h-game's "next" row takes one: what a game is played on decides
# when it can be picked up, which is not true of a rewatch mark or of any
# other type. H-game mirrors game, as every gated type mirrors its
# counterpart.
# Keep in sync with PLATFORM_GROUPS and PLATFORM_GROUP_TYPES in
# frontend/src/config/planNextGroups.js.
PLATFORM_GROUPS: tuple[str, ...] = ("PC", "Console", "Handheld Console", "Switch")
PLATFORM_GROUP_MEDIA_TYPES: frozenset[str] = frozenset({"game", "h-game"})


def platform_group_error(media_type: str, kind: str, group) -> Optional[str]:
    """Why `group` cannot be this row's platform group, or None when it can.
    None (ungrouped) is always allowed."""
    if group is None:
        return None
    if media_type not in PLATFORM_GROUP_MEDIA_TYPES or kind != "next":
        return "Only a game or an h-game queued to play next takes a platform group."
    if group not in PLATFORM_GROUPS:
        return f"Unknown platform group: {group}"
    return None


def kind_valid(kind: str) -> bool:
    """True when this is a kind the Plan page knows about."""
    return kind in KINDS


def allowed_scopes_for(kind: str) -> dict[str, frozenset[str]]:
    """The media-type to scopes map for one kind. Empty for an unknown kind."""
    return ALLOWED_SCOPES.get(kind, {})


def scope_allowed(kind: str, media_type: str, scope: str) -> bool:
    """True when this media type may be marked at this scope, for this kind."""
    return scope in allowed_scopes_for(kind).get(media_type, frozenset())


def size_group_keys(media_type: str) -> tuple[str, ...]:
    """The bucket keys for a media type, in display order. Empty when unbucketed."""
    return tuple(group.key for group in SIZE_GROUPS.get(media_type, ()))


# The schema field name(s) each media type uses for its plan flags, paired
# with the plan_next kind each one is backed by. Keys are
# MediaTypeSpec.owner_type, which is already the hyphenated media_type value.
# Every type has both: a Next flag and a Redo flag.
#
# Lives here rather than in app/services/domain/plan_next.py (which imports
# it) because it must sit beside ALLOWED_SCOPES for the invariant assertion
# below: a media type has an entry-level rewatch flag if and only if it has
# an "entry" rewatch scope. Domain code importing vocabulary is the normal
# direction; the reverse would be circular.
PLAN_FLAG_FIELDS: dict[str, tuple[tuple[str, str], ...]] = {
    "anime": (("watch_next", "next"), ("to_rewatch", "rewatch")),
    "anime-movie": (("watch_next", "next"), ("to_rewatch", "rewatch")),
    "movie": (("watch_next", "next"), ("to_rewatch", "rewatch")),
    "tv-show": (("watch_next", "next"), ("to_rewatch", "rewatch")),
    "cartoon": (("watch_next", "next"), ("to_rewatch", "rewatch")),
    "manga": (("read_next", "next"), ("to_reread", "rewatch")),
    "book": (("read_next", "next"), ("to_reread", "rewatch")),
    "comic": (("read_next", "next"), ("to_reread", "rewatch")),
    "game": (("play_next", "next"), ("to_replay", "rewatch")),
    "h-comic": (("read_next", "next"), ("to_reread", "rewatch")),
    "hentai": (("watch_next", "next"), ("to_rewatch", "rewatch")),
    "h-game": (("play_next", "next"), ("to_replay", "rewatch")),
}


# Which plan_next column holds the owner, per scope. The three columns are
# mutually exclusive - ck_plan_next_one_owner enforces exactly one non-null -
# and this map is the only place the correspondence is written down.
#
# There is no "collection" entry because SCOPES has no collection value: a plan
# is filed against an entry, a series or a franchise and nothing else. note and
# meme DO resolve through the full OWNER_TABLES and will need a fourth column
# in Step 5; plan_next does not.
OWNER_COLUMN: dict[str, str] = {
    "entry": "media_id",
    "series": "series_id",
    "franchise": "franchise_id",
}


def owner_kwargs(scope: str, target_id) -> dict:
    """{the owner column for this scope: target_id}, for a PlanNext(...) call."""
    column = OWNER_COLUMN.get(scope)
    if column is None:
        raise ValueError(f"Unknown plan scope: {scope}")
    return {column: target_id}


def scope_for_columns(media_id, franchise_id, series_id) -> str:
    """The scope a row's non-null owner column implies. '' when none is set."""
    if media_id is not None:
        return "entry"
    if franchise_id is not None:
        return "franchise"
    if series_id is not None:
        return "series"
    return ""


# The map and the vocabulary must agree, or a scope the API accepts would have
# nowhere to be stored.
assert set(OWNER_COLUMN) == set(SCOPES)

# Guards the maps against drifting from the resolver's key list.
assert set(ALLOWED_SCOPES) == set(KINDS)
for _kind, _map in ALLOWED_SCOPES.items():
    assert set(_map) == set(MEDIA_TYPE_KEYS), _kind
assert set(SIZE_THRESHOLDS) <= set(MEDIA_TYPE_KEYS)

# A media type has an entry-level rewatch virtual field if and only if
# "entry" is one of its allowed rewatch scopes. If this ever drifts, a new
# rewatch scope silently grows no matching field (or vice versa).
_entry_rewatch_types = {
    media_type
    for media_type, scopes in ALLOWED_SCOPES["rewatch"].items()
    if "entry" in scopes
}
_rewatch_field_types = {
    media_type
    for media_type, pairs in PLAN_FLAG_FIELDS.items()
    if any(kind == "rewatch" for _field, kind in pairs)
}
assert _entry_rewatch_types == _rewatch_field_types
