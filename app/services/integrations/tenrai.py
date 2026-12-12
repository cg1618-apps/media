"""
tenrai.py
Handles all HTTP interactions with the external Tenrai v1 API.
Strictly responsible for fetching raw external JSON data and handling rate limits (429).
"""

import logging
import time
from typing import Any, Dict, List, Optional

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.services.integrations.external_search import (
    SEARCH_TIMEOUT,
    ExternalSearchError,
    cached_search,
)

logger = logging.getLogger(__name__)

# Constants for MyAnimeList's Unofficial API
TENRAI_BASE_URL = "https://api.tenrai.org/v1"


class TenraiRateLimiter:
    """
    Sliding-window throttle for the Tenrai v1 API.

    Tenrai enforces two limits at once — 4 requests per second and 120 requests
    per minute — so one window is not enough. Every window is checked before each
    request and the caller sleeps until all of them have room.
    """

    # (max_requests, time_window_seconds)
    DEFAULT_LIMITS = ((4, 1), (120, 60))

    def __init__(self, limits=None):
        self.limits = tuple(limits) if limits else self.DEFAULT_LIMITS
        self.max_window = max(window for _, window in self.limits)
        self.request_timestamps = []

    def _sleep_time(self, now: float) -> float:
        """Longest wait any window demands before another request may go out."""
        sleep_time = 0.0
        for max_requests, window in self.limits:
            recent = [t for t in self.request_timestamps if now - t < window]
            if len(recent) >= max_requests:
                # The request that must expire before this window frees a slot.
                blocking = recent[len(recent) - max_requests]
                sleep_time = max(sleep_time, window - (now - blocking))
        return sleep_time

    def wait_if_needed(self):
        while True:
            now = time.time()
            # Drop timestamps older than the widest window — they constrain nothing.
            self.request_timestamps = [
                t for t in self.request_timestamps if now - t < self.max_window
            ]

            sleep_time = self._sleep_time(now)
            if sleep_time <= 0:
                break

            logger.info("Tenrai Rate Limiter: limit reached. Pausing for %.2f seconds.", sleep_time)
            time.sleep(sleep_time)

        self.request_timestamps.append(time.time())


# Global instance shared across the application
tenrai_rate_limiter = TenraiRateLimiter()


class RateLimitExceeded(Exception):
    pass


class RecordNotFound(Exception):
    """MAL has no record under this id: Tenrai answered 404. Not retried -
    asking again cannot change the answer."""


_RETRY = dict(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=(
        retry_if_exception_type(requests.exceptions.RequestException)
        | retry_if_exception_type(RateLimitExceeded)
    ),
    reraise=False,
)


def _get_tenrai_data(label: str, path: str, mal_id: int) -> Optional[Any]:
    """
    One throttled GET of `path` under TENRAI_BASE_URL, returning the
    response's `data`.

    Three outcomes the callers tell apart: a 404 raises RecordNotFound (MAL
    has no such record); a 5xx is None (Tenrai is unavailable - not retried,
    since a struggling server is not helped by five more requests); a 429 or
    a network error raises for the caller's retry, which ends in tenacity's
    RetryError once the attempts are spent.
    """
    tenrai_rate_limiter.wait_if_needed()
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MediaTracker/1.0"
    }
    try:
        response = requests.get(f"{TENRAI_BASE_URL}/{path}", headers=headers, timeout=15)

        if response.status_code == 429:
            logger.warning("Tenrai Rate Limit (429) for %s MAL ID %s.", label, mal_id)
            raise RateLimitExceeded("429 Too Many Requests")

        if response.status_code == 404:
            logger.warning("%s not found (404) on Tenrai for MAL ID %s", label, mal_id)
            raise RecordNotFound(f"{label} {mal_id}")

        if response.status_code >= 500:
            logger.warning(
                "Tenrai server error (%s) for %s MAL ID %s — skipping retries.",
                response.status_code,
                label,
                mal_id,
            )
            return None

        response.raise_for_status()
        return response.json().get("data")

    except requests.exceptions.RequestException as e:
        logger.error(
            "Network/Timeout Error connecting to Tenrai for %s MAL ID %s: %s",
            label,
            mal_id,
            e,
        )
        raise


# The record fetchers below share one throttle (tenrai_rate_limiter), one
# retry policy and _get_tenrai_data's outcomes: the record's `data`, None
# when Tenrai is unavailable, RecordNotFound when MAL has no such id.


@retry(**_RETRY)
def fetch_tenrai_anime_data(mal_id: int) -> Optional[Dict[str, Any]]:
    """MAL's full anime record - anime, anime movie and hentai entries."""
    if not mal_id:
        return None
    return _get_tenrai_data("Anime", f"anime/{mal_id}/full", mal_id)


@retry(**_RETRY)
def fetch_tenrai_manga_novel_data(mal_id: int) -> Optional[Dict[str, Any]]:
    """MAL's full manga record - manga, book and h-comic entries."""
    if not mal_id:
        return None
    return _get_tenrai_data("Manga", f"manga/{mal_id}/full", mal_id)


@retry(**_RETRY)
def fetch_tenrai_producer_data(mal_id: int) -> Optional[Dict[str, Any]]:
    """
    MAL's studio ("producer") record. A different resource from anime and
    manga - a logo, an `established` timestamp and an `external` link list,
    no score or rank - under the same throttle and retry policy.
    """
    if not mal_id:
        return None
    return _get_tenrai_data("Producer", f"producers/{mal_id}/full", mal_id)


@retry(**_RETRY)
def fetch_tenrai_person_data(mal_id: int) -> Optional[Dict[str, Any]]:
    """MAL's person ("people") record - names, alternate names and photo."""
    if not mal_id:
        return None
    return _get_tenrai_data("People", f"people/{mal_id}/full", mal_id)


@retry(**_RETRY)
def fetch_tenrai_character_data(mal_id: int) -> Optional[Dict[str, Any]]:
    """MAL's character record - names, kanji name, nicknames and picture."""
    if not mal_id:
        return None
    return _get_tenrai_data("Character", f"characters/{mal_id}/full", mal_id)


@retry(**_RETRY)
def fetch_tenrai_cast(resource: str, mal_id: int) -> Optional[list]:
    """
    Fetches an entry's cast from Tenrai: `resource` is "anime" (anime, anime
    movie, hentai), whose characters carry voice actors in every language,
    or "manga" (manga, book, h-comic), whose do not. A list of
    {character, role, voice_actors?} items; None when there is none to read,
    a 404 included - the cast import says "no cast" either way.
    """
    if not mal_id:
        return None
    try:
        return _get_tenrai_data(
            f"{resource.capitalize()} cast", f"{resource}/{mal_id}/characters", mal_id
        )
    except RecordNotFound:
        return None


# ==========================================
# Add-tab picker searches
# ==========================================
#
# Interactive, so they follow app/services/integrations/external_search.py
# rather than the fetchers above: one attempt, a short timeout, and an
# ExternalSearchError on any failure instead of a retry or a None. They still
# take a slot from tenrai_rate_limiter, so a search and a running Fill share
# one budget.

# MAL's manga `type` values that are novels. The novel picker asks for exactly
# these; the manga picker drops them.
_NOVEL_TYPES = ("lightnovel", "novel")
_NOVEL_TYPE_LABELS = {"Light Novel", "Novel"}
# How far the manga picker over-fetches to make up for the novels it drops.
_TENRAI_SEARCH_MAX_LIMIT = 50


def _search_tenrai(resource: str, params: Dict[str, Any]) -> list:
    """One throttled, unretried GET of a Tenrai search; the response's `data` list."""
    tenrai_rate_limiter.wait_if_needed()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MediaTracker/1.0"}
    try:
        response = requests.get(
            f"{TENRAI_BASE_URL}/{resource}",
            params=params,
            headers=headers,
            timeout=SEARCH_TIMEOUT,
        )
    except requests.exceptions.RequestException as exc:
        logger.warning("Tenrai %s search unreachable: %s", resource, exc)
        raise ExternalSearchError("MyAnimeList search (Tenrai) is unreachable.") from exc

    if response.status_code == 429:
        raise ExternalSearchError(
            "MyAnimeList search (Tenrai) is rate-limited; try again in a moment."
        )
    if not 200 <= response.status_code < 300:
        logger.warning("Tenrai %s search answered %s", resource, response.status_code)
        raise ExternalSearchError(
            f"MyAnimeList search (Tenrai) failed with HTTP {response.status_code}."
        )
    try:
        data = response.json().get("data")
    except (ValueError, AttributeError) as exc:
        raise ExternalSearchError(
            "MyAnimeList search (Tenrai) returned an unreadable response."
        ) from exc
    if not isinstance(data, list):
        raise ExternalSearchError("MyAnimeList search (Tenrai) returned an unreadable response.")
    return data


def _lookup_tenrai(resource: str, mal_id: int) -> Optional[Dict[str, Any]]:
    """
    One throttled, unretried GET of `/{resource}/{mal_id}/full` for the Add
    page's MAL prefill: the record's `data`, None when MAL has no such id, an
    ExternalSearchError on any other failure - the picker searches' rules, not
    the Fill fetchers' retries.
    """
    tenrai_rate_limiter.wait_if_needed()
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) MediaTracker/1.0"}
    try:
        response = requests.get(
            f"{TENRAI_BASE_URL}/{resource}/{mal_id}/full",
            headers=headers,
            timeout=SEARCH_TIMEOUT,
        )
    except requests.exceptions.RequestException as exc:
        logger.warning("Tenrai %s %s lookup unreachable: %s", resource, mal_id, exc)
        raise ExternalSearchError("MyAnimeList (Tenrai) is unreachable.") from exc

    if response.status_code == 404:
        return None
    if response.status_code == 429:
        raise ExternalSearchError(
            "MyAnimeList (Tenrai) is rate-limited; try again in a moment."
        )
    if not 200 <= response.status_code < 300:
        logger.warning("Tenrai %s %s lookup answered %s", resource, mal_id, response.status_code)
        raise ExternalSearchError(
            f"MyAnimeList (Tenrai) failed with HTTP {response.status_code}."
        )
    try:
        data = response.json().get("data")
    except (ValueError, AttributeError) as exc:
        raise ExternalSearchError("MyAnimeList (Tenrai) returned an unreadable response.") from exc
    if not isinstance(data, dict):
        raise ExternalSearchError("MyAnimeList (Tenrai) returned an unreadable response.")
    return data


def lookup_mal_anime(mal_id: int) -> Optional[Dict[str, Any]]:
    """One MAL anime record (anime, anime movie and hentai), for the Add page's prefill."""
    return _lookup_tenrai("anime", mal_id)


def lookup_mal_manga(mal_id: int) -> Optional[Dict[str, Any]]:
    """One MAL manga record (manga, book and h-comic), for the Add page's prefill."""
    return _lookup_tenrai("manga", mal_id)


def _cover_url(item: Dict[str, Any]) -> Optional[str]:
    images = item.get("images") or {}
    for fmt in ("jpg", "webp"):
        url = (images.get(fmt) or {}).get("image_url")
        if url:
            return url
    return None


def _start_year(item: Dict[str, Any], dates_key: str) -> Optional[int]:
    """`year` when the payload has one, else the year of the aired/published from-date."""
    if item.get("year"):
        return item["year"]
    dates = item.get(dates_key) or {}
    return ((dates.get("prop") or {}).get("from") or {}).get("year")


def _alt_title(item: Dict[str, Any]) -> Optional[str]:
    """The English title when it differs from the romaji one, else the Japanese."""
    english = item.get("title_english")
    if english and english != item.get("title"):
        return english
    return item.get("title_japanese") or None


def _count(n: Optional[int], singular: str, plural: str) -> Optional[str]:
    if not n:
        return None
    return f"{n} {singular if n == 1 else plural}"


def _detail(*parts: Optional[str]) -> Optional[str]:
    return " · ".join(p for p in parts if p) or None


def _map_anime(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "external_id": str(item["mal_id"]),
        "link": item.get("url"),
        "title": item.get("title") or "",
        "title_alt": _alt_title(item),
        "year": _start_year(item, "aired"),
        "detail": _detail(item.get("type"), _count(item.get("episodes"), "ep", "eps")),
        "cover_url": _cover_url(item),
    }


def _map_manga(item: Dict[str, Any]) -> Dict[str, Any]:
    size = _count(item.get("volumes"), "vol", "vols") or _count(item.get("chapters"), "ch", "ch")
    return {
        "external_id": str(item["mal_id"]),
        "link": item.get("url"),
        "title": item.get("title") or "",
        "title_alt": _alt_title(item),
        "year": _start_year(item, "published"),
        "detail": _detail(item.get("type"), size),
        "cover_url": _cover_url(item),
    }


def _map_person(item: Dict[str, Any]) -> Dict[str, Any]:
    native = f"{item.get('family_name') or ''}{item.get('given_name') or ''}"
    birthday = (item.get("birthday") or "")[:10]
    return {
        "external_id": str(item["mal_id"]),
        "link": item.get("url"),
        "title": item.get("name") or "",
        "title_alt": native or None,
        "year": None,
        "detail": f"Born {birthday}" if birthday else None,
        "cover_url": _cover_url(item),
    }


def _map_character(item: Dict[str, Any]) -> Dict[str, Any]:
    favourites = item.get("favorites")
    return {
        "external_id": str(item["mal_id"]),
        "link": item.get("url"),
        "title": item.get("name") or "",
        "title_alt": item.get("name_kanji") or None,
        "year": None,
        "detail": f"{favourites:,} favourites" if favourites else None,
        "cover_url": _cover_url(item),
    }


@cached_search
def search_mal_anime(q: str, limit: int, media_type: Optional[str] = None) -> List[Dict[str, Any]]:
    """Searches MAL anime by title; `media_type` is MAL's `type` filter ("movie")."""
    params: Dict[str, Any] = {"q": q, "limit": limit, "sfw": "true"}
    if media_type:
        params["type"] = media_type
    return [_map_anime(item) for item in _search_tenrai("anime", params)]


def _interleave(per_type: List[list], limit: int) -> List[Dict[str, Any]]:
    """Round-robin over one result list per type, each MAL id kept once, so
    no type is hidden behind another at a small limit."""
    merged: List[Dict[str, Any]] = []
    seen = set()
    for i in range(max((len(items) for items in per_type), default=0)):
        for items in per_type:
            if i < len(items) and items[i]["mal_id"] not in seen:
                seen.add(items[i]["mal_id"])
                merged.append(items[i])
    return merged[:limit]


# MAL's anime `type` values an anime movie can be: a theatrical film or an
# ONA (a film released online).
_ANIME_MOVIE_TYPES = ("movie", "ona")


@cached_search
def search_mal_anime_movie(q: str, limit: int) -> List[Dict[str, Any]]:
    """Searches MAL anime of the Movie and ONA types by title.

    One request per type, because the filter takes one value; the two lists
    are interleaved, as search_mal_novel's are.
    """
    per_type = [
        _search_tenrai("anime", {"q": q, "limit": limit, "sfw": "true", "type": t})
        for t in _ANIME_MOVIE_TYPES
    ]
    return [_map_anime(item) for item in _interleave(per_type, limit)]


def _search_comics(q: str, limit: int, params: Dict[str, Any]) -> List[Dict[str, Any]]:
    """MAL manga by title with `params`, leaving out novels and light novels.

    MAL's `type` filter takes one value and a comics picker wants five
    (manga, one-shot, doujinshi, manhwa, manhua), so this asks once with no
    type filter, over-fetching to make up for the novels it then drops.
    """
    fetch = max(limit, min(limit * 2, _TENRAI_SEARCH_MAX_LIMIT))
    items = _search_tenrai("manga", {"q": q, "limit": fetch, **params})
    kept = [i for i in items if i.get("type") not in _NOVEL_TYPE_LABELS]
    return [_map_manga(item) for item in kept[:limit]]


@cached_search
def search_mal_manga(q: str, limit: int) -> List[Dict[str, Any]]:
    """Searches MAL manga by title, leaving out novels and light novels."""
    return _search_comics(q, limit, {"sfw": "true"})


# The gated pickers. `sfw=true`, which every other picker sends, hides exactly
# the titles these exist for, so they send a filter of their own instead:
# MAL's Rx rating for anime, and its Hentai genre for manga, which has no
# rating.
_RATING_HENTAI = "rx"
_GENRE_HENTAI = "12"


@cached_search
def search_mal_hentai(q: str, limit: int) -> List[Dict[str, Any]]:
    """Searches MAL anime rated Rx (Hentai) by title, for the hentai picker."""
    items = _search_tenrai("anime", {"q": q, "limit": limit, "rating": _RATING_HENTAI})
    return [_map_anime(item) for item in items]


@cached_search
def search_mal_h_comic(q: str, limit: int) -> List[Dict[str, Any]]:
    """Searches MAL manga in the Hentai genre by title, leaving out novels,
    for the h-comic picker."""
    return _search_comics(q, limit, {"genres": _GENRE_HENTAI})


@cached_search
def search_mal_novel(q: str, limit: int) -> List[Dict[str, Any]]:
    """Searches MAL light novels and novels by title.

    One request per type, because the filter takes one value and an
    unfiltered search lets manga crowd the novels out. The two lists are
    interleaved so neither type is hidden behind the other at a small limit.
    """
    per_type = [
        _search_tenrai("manga", {"q": q, "limit": limit, "sfw": "true", "type": t})
        for t in _NOVEL_TYPES
    ]
    return [_map_manga(item) for item in _interleave(per_type, limit)]


@cached_search
def search_mal_people(q: str, limit: int) -> List[Dict[str, Any]]:
    """Searches MAL people (voice actors, staff) by name."""
    items = _search_tenrai("people", {"q": q, "limit": limit})
    return [_map_person(item) for item in items]


@cached_search
def search_mal_characters(q: str, limit: int) -> List[Dict[str, Any]]:
    """Searches MAL characters by name."""
    items = _search_tenrai("characters", {"q": q, "limit": limit})
    return [_map_character(item) for item in items]
