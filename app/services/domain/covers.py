"""
Which media entries the Control Center's Download missing covers can fetch.

The download re-runs each media entry's Fill (calculation.
bulk_download_missing_covers); this module only says which media entries
carry an id their type's Fill reads, per D2's table. One with none is counted
and skipped rather than run.
"""

from typing import Callable

from app.utils.dlsite_utils import dlsite_product_id_for

# The airing types whose anime the download fetches; any other stored type
# (Other, Music, CM, PV, ...) is skipped. An anime with no airing type yet
# is fetched: its Fill is what sets one.
ANIME_COVER_AIRING_TYPES = frozenset({"TV", "Movie", "ONA", "OVA", "Special"})


def _has(*columns: str) -> Callable:
    return lambda entry: any(getattr(entry, c, None) for c in columns)


def _anime(entry) -> bool:
    return bool(entry.mal_id) and (
        not entry.airing_type or entry.airing_type in ANIME_COVER_AIRING_TYPES
    )


# owner type -> whether the media entry carries an id its Fill reads.
COVER_SOURCE: dict[str, Callable] = {
    "anime": _anime,
    "anime-movie": _has("mal_id"),
    "hentai": _has("mal_id"),
    "manga": _has("mal_id"),
    "h-comic": _has("mal_id"),
    # Tenrai with a MAL link; Open Library only without one, as in its Fill.
    "book": _has("mal_link", "openlibrary_id"),
    "movie": _has("imdb_id"),
    "tv-show": _has("imdb_id"),
    "cartoon": _has("imdb_id"),
    "comic": _has("comicvine_id"),
    "game": _has("igdb_id", "steam_appid"),
    "h-game": lambda e: bool(dlsite_product_id_for(e)) or _has("steam_appid", "igdb_id")(e),
}


def has_cover_source(owner_type: str, entry) -> bool:
    """Whether the media entry carries an id its type's Fill reads."""
    has = COVER_SOURCE.get(owner_type)
    return bool(has and has(entry))
