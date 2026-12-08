"""
steam.py
Handles all HTTP interactions with Steam.

Strictly responsible for fetching raw external JSON. Two things here differ
from every other integration in this package:

1. **It is two services behind one module.** `store.steampowered.com/api` is
   the storefront: no key, no registration, and it carries prices, the
   Metacritic score and the achievement total. `api.steampowered.com` is the
   Web API: it needs a key and a steamid, and it carries this collection's own
   playtime and achievements earned. Either half can work while the other is
   unconfigured, and the storefront half needs no configuration at all.
2. **The storefront is undocumented.** Its ~200 requests per 5 minutes per IP
   is an observed ceiling, not a published one, so the limiter is deliberately
   conservative and the pipeline gets a `budget` - unlike IGDB, a long backfill
   really can run out of window and must stop cleanly rather than block.

`appdetails` returns `metacritic`, `achievements` and `price_overview` in one
response, so the non-price payload rides along with the `cc=us` call and the
other two regions are fetched for their prices alone: three calls per game,
not four.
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

from app.config import settings

logger = logging.getLogger(__name__)

STORE_BASE_URL = "https://store.steampowered.com/api"
WEB_API_BASE_URL = "https://api.steampowered.com"

# The portrait library capsule - the 600x900 box art the Steam client's
# library shows - on Steam's image CDN, not the storefront. Tried in this
# order: the 2x file, then the 1x. An app whose store assets moved to a
# hashed path answers 404 on both, which is "no cover", not an error.
LIBRARY_CAPSULE_URLS = (
    "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{appid}/library_600x900_2x.jpg",
    "https://shared.akamai.steamstatic.com/store_item_assets/steam/apps/{appid}/library_600x900.jpg",
)

# The library is one response for every game owned, so a call is cached for
# this many seconds rather than repeated per entry. A run shorter than this
# costs exactly one request; a run that outlives it pays one more and gets
# fresher data in exchange. reset_owned_games_cache() is how a pipeline run
# starts clean instead of waiting out the clock.
OWNED_CACHE_TTL = 300


class LimitUsedUp(Exception):
    """The storefront window is used up: no request was made. Never waited
    out - a Fill or Replace stops at its `budget`, an Autofill skips Steam
    with a warning."""


class SteamStoreRateLimiter:
    """
    Sliding-window throttle for the Steam storefront.

    ~200 requests per 5 minutes per IP, observed rather than documented. Unlike
    IGDB's 4/second this is a window a real backfill can exhaust, which is why
    the game pipeline carries a `budget` that stops the run when it does.
    """

    # (max_requests, time_window_seconds)
    DEFAULT_LIMITS = ((200, 300),)

    def __init__(self, limits=None):
        self.limits = tuple(limits) if limits else self.DEFAULT_LIMITS
        self.max_window = max(window for _, window in self.limits)
        self.request_timestamps: List[float] = []

    def _sleep_time(self, now: float) -> float:
        """Longest wait any window demands before another request may go out."""
        sleep_time = 0.0
        for max_requests, window in self.limits:
            recent = [t for t in self.request_timestamps if now - t < window]
            if len(recent) >= max_requests:
                blocking = recent[len(recent) - max_requests]
                sleep_time = max(sleep_time, window - (now - blocking))
        return sleep_time

    def wait_if_needed(self):
        """Count one request, or raise LimitUsedUp when the window is spent:
        a used-up window is never slept on (D4)."""
        now = time.time()
        self.request_timestamps = [
            t for t in self.request_timestamps if now - t < self.max_window
        ]
        if self._sleep_time(now) > 0:
            logger.warning("Steam Rate Limiter: storefront window used up; request refused.")
            raise LimitUsedUp("Steam")
        self.request_timestamps.append(now)

    def has_capacity(self, requests: int = 1) -> bool:
        """
        Whether `requests` more storefront requests fit in the window without
        waiting. With the default of one it is the pipeline's `budget`, False
        once the window is spent. A single action (the Autofill button, the
        Add page's save, Save & Replace) asks for a whole game's worth before
        it starts, so it is skipped with a warning rather than left sleeping
        on the window halfway through (post_processing._steam_store_open).
        """
        now = time.time()
        for max_requests, window in self.limits:
            recent = [t for t in self.request_timestamps if now - t < window]
            if len(recent) + requests > max_requests:
                return False
        return True


# Global instance shared across the application
steam_store_rate_limiter = SteamStoreRateLimiter()

# {"games": {appid: minutes} | None, "fetched_at": float}. "games" is absent
# entirely until the first fetch; a bare `None` value means "fetched, and the
# answer was negative" (no credentials, or a private profile) - that outcome
# is cached too, on the same TTL as a success, so it is not indistinguishable
# from "not yet fetched" and does not trigger a fresh request or warning on
# every subsequent call. _UNSET is the sentinel that tells the two apart.
_UNSET = object()
_OWNED_CACHE: Dict[str, Any] = {}

# Sticky for the run: once _credentials() has warned, it stays quiet until
# reset_owned_games_cache() clears it. Both fetch_owned_games and
# fetch_player_achievements call _credentials(), and the latter is called
# once per entry - without this, a 300-game Fill with no credentials set
# would log the same warning ~600 times instead of the one the module
# promises.
_credentials_warned = False


class RateLimitExceeded(Exception):
    pass


class RecordNotFound(Exception):
    """The storefront has no record of this app in this region: a 404, or a
    record that says `success: false` (delisted, or region-locked)."""


def reset_owned_games_cache() -> None:
    """Drops the cached library and re-arms the missing-credentials warning.
    Called at the start of a pipeline run."""
    global _credentials_warned
    _OWNED_CACHE.clear()
    _credentials_warned = False


def _store_request(path: str, params: Dict[str, Any], context: str) -> Optional[Any]:
    """
    Issues one throttled storefront request and returns the parsed JSON.
    Returns None on any non-retryable failure (a disabled integration
    included); raises RecordNotFound on a 404, and raises for retryable
    failures.
    """
    if not settings.steam_enabled:
        return None

    steam_store_rate_limiter.wait_if_needed()

    try:
        response = requests.get(f"{STORE_BASE_URL}/{path}", params=params, timeout=15)

        if response.status_code == 404:
            logger.warning("Steam has no such resource (404) for %s.", context)
            raise RecordNotFound(context)

        if response.status_code == 429:
            logger.warning("Steam rate limit (429) for %s.", context)
            raise RateLimitExceeded("429 Too Many Requests")

        if response.status_code >= 500:
            logger.warning(
                "Steam server error (%s) for %s — skipping retries.",
                response.status_code,
                context,
            )
            return None

        response.raise_for_status()

        return response.json()

    except requests.exceptions.RequestException as e:
        logger.error("Network/Timeout Error connecting to Steam for %s: %s", context, e)
        raise


def web_api_configured() -> bool:
    """Whether both Web API credentials are set. Says nothing about whether
    they work; the autofill uses it to report a game whose progress cannot be
    read because they are missing."""
    return bool(settings.steam_api_key and settings.steam_id)


def _credentials() -> Optional[tuple]:
    """
    The Web API key and steamid, or None when either is unset. The storefront
    half is unaffected: a missing credential costs only personal progress.

    Called once per entry (by fetch_player_achievements) plus once per run
    (by fetch_owned_games), so the missing-credentials warning is throttled
    to one per run via `_credentials_warned` rather than logged on every
    call - reset_owned_games_cache() re-arms it for the next run.
    """
    global _credentials_warned
    if not settings.steam_api_key or not settings.steam_id:
        if not _credentials_warned:
            logger.warning(
                "STEAM_API_KEY / STEAM_ID are not both set; Steam playtime and "
                "achievements earned will be skipped."
            )
            _credentials_warned = True
        return None
    return settings.steam_api_key, settings.steam_id


def _web_request(path: str, params: Dict[str, Any], context: str) -> Optional[Any]:
    """One Web API request. Not throttled: the documented quota is 100k/day."""
    if not settings.steam_enabled:
        return None

    try:
        response = requests.get(f"{WEB_API_BASE_URL}/{path}", params=params, timeout=15)

        if response.status_code == 401:
            logger.warning(
                "Steam rejected the Web API key (401) for %s — check STEAM_API_KEY.",
                context,
            )
            return None

        if response.status_code == 403:
            # Steam says "Profile is not public" here even when it is. The
            # same 403 is what GetPlayerAchievements answers for an app the
            # account does not own, so the warning must not send an admin to
            # a Privacy Settings page that is already correct.
            logger.warning(
                "Steam refused the Web API request for %s (403) — the account "
                "probably does not own that app, or the profile's game details "
                "are not public.",
                context,
            )
            return None

        if response.status_code == 400:
            # A malformed steamid, not a transient fault. Retrying it five
            # times with backoff only delays the answer by ~30 seconds and
            # buries the cause under a tenacity RetryError, so this is caught
            # here and named. STEAM_ID must be the 64-bit form - 17 digits
            # beginning 7656119, the number in a /profiles/ URL - not the
            # vanity name from a /id/ URL and not a display name.
            logger.warning(
                "Steam rejected the Web API request for %s (400). STEAM_ID is probably not a 64-bit steamid.",
                context,
            )
            return None

        if response.status_code >= 500:
            logger.warning("Steam Web API server error for %s.", context)
            return None

        response.raise_for_status()

        return response.json()

    except requests.exceptions.RequestException as e:
        logger.error("Network/Timeout Error connecting to the Steam Web API: %s", e)
        raise


def _appdetails_entry(payload: Dict[str, Any], appid: int) -> Dict[str, Any]:
    """
    The one record in an appdetails response that belongs to `appid`, or {}.

    The storefront does not reliably key its answer by the appid asked for:
    appids=620 comes back under "323180", with `steam_appid: 620` inside the
    data. So the requested key is tried first, then the record whose
    `data.steam_appid` names this app, and last a response's only record -
    trusted only when it says `success: true`, since a failed record carries
    no data to identify it by. Several records, none naming this app, is {}:
    guessing would file one game's prices on another.
    """
    entry = payload.get(str(appid))
    if isinstance(entry, dict):
        return entry

    records = [e for e in payload.values() if isinstance(e, dict)]
    for record in records:
        data = record.get("data") or {}
        if str(data.get("steam_appid")) == str(appid):
            return record

    if len(records) == 1 and records[0].get("success"):
        return records[0]

    return {}


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=(
        retry_if_exception_type(requests.exceptions.RequestException)
        | retry_if_exception_type(RateLimitExceeded)
    ),
    reraise=False,
)
def fetch_steam_appdetails(appid: int, cc: str = "us") -> Optional[Dict[str, Any]]:
    """
    Fetches one app's storefront record for one country.

    The record carries its own success flag; a delisted or region-locked app
    answers `success: false`, which raises RecordNotFound - as a 404 does -
    so the caller can tell "no record here" from "the storefront could not be
    asked" (None). One region without a record is ordinary; the autofill
    reports the app only when no region has one. An answer whose record
    cannot be attributed to this app is None. Which key the record is filed
    under is not reliable - see _appdetails_entry.
    """
    payload = _store_request(
        "appdetails",
        {"appids": int(appid), "cc": cc, "l": "en"},
        context=f"app {appid} ({cc})",
    )
    if not payload:
        return None

    entry = _appdetails_entry(payload, appid)
    if not entry:
        logger.warning("Steam answered no record attributable to app %s in %s.", appid, cc)
        return None
    if not entry.get("success"):
        logger.info("Steam has no storefront record for app %s in %s.", appid, cc)
        raise RecordNotFound(f"app {appid} ({cc})")

    return entry.get("data")


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(requests.exceptions.RequestException),
    reraise=False,
)
def fetch_owned_games() -> Optional[Dict[int, int]]:
    """
    Every owned game as {appid: minutes played}, or None when the library is
    unreachable this run - no credentials, or a private profile.

    One response covers the whole library, so it is fetched once and cached
    for OWNED_CACHE_TTL seconds rather than requested per entry: a typical run
    costs exactly one request. That applies equally to a negative answer -
    without credentials, or with a private profile, the None is cached too,
    so a 300-game Fill attempts the library once and not 300 times. A run
    that outlives the TTL pays one more request (success or failure alike)
    and gets a fresh answer in exchange. reset_owned_games_cache() is the
    explicit way a pipeline run starts clean.
    """
    cached = _OWNED_CACHE.get("games", _UNSET)
    if cached is not _UNSET and time.time() - _OWNED_CACHE.get("fetched_at", 0) < OWNED_CACHE_TTL:
        return cached

    credentials = _credentials()
    if not credentials:
        _OWNED_CACHE["games"] = None
        _OWNED_CACHE["fetched_at"] = time.time()
        return None
    key, steamid = credentials

    payload = _web_request(
        "IPlayerService/GetOwnedGames/v1/",
        {
            "key": key,
            "steamid": steamid,
            "include_played_free_games": 1,
            "format": "json",
        },
        context="owned games",
    )

    games = ((payload or {}).get("response") or {}).get("games")
    if games is None:
        # A disabled integration reaches here with payload None too, and the
        # privacy warning would send an admin chasing a Steam setting that is
        # not the cause.
        if not settings.steam_enabled:
            return None
        if payload is None:
            # _web_request has already said what went wrong. Guessing at
            # privacy on top of a named 401 or 400 gives the admin two
            # causes for one fault, one of which is wrong.
            pass
        else:
            logger.warning(
                "Steam returned no game list — the profile's game details are "
                "probably not public."
            )
        _OWNED_CACHE["games"] = None
        _OWNED_CACHE["fetched_at"] = time.time()
        return None

    owned = {
        int(g["appid"]): int(g.get("playtime_forever") or 0)
        for g in games
        if g.get("appid") is not None
    }
    _OWNED_CACHE["games"] = owned
    _OWNED_CACHE["fetched_at"] = time.time()
    return owned


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=retry_if_exception_type(requests.exceptions.RequestException),
    reraise=False,
)
def fetch_player_achievements(appid: int) -> Optional[int]:
    """
    How many of this app's achievements are unlocked, or None when the answer
    is unknowable - no credentials, an unowned app, a private profile, or a
    game with no achievement schema at all. None is not zero, and the caller
    must not treat it as one.

    An app the library does not list is answered from the cached library
    rather than over the wire. Steam replies 403 "Profile is not public" to
    GetPlayerAchievements for an app the account does not own, with a public
    profile and a valid key, so the request buys a misleading warning and
    nothing else. An UNREACHABLE library is not an empty one: when
    fetch_owned_games() returns None, ownership is unknown and the call is
    still made.
    """
    credentials = _credentials()
    if not credentials:
        return None
    key, steamid = credentials

    owned = fetch_owned_games()
    if owned is not None and int(appid) not in owned:
        logger.debug(
            "Steam app %s is not in the library; its achievements are not this "
            "account's to report.",
            appid,
        )
        return None

    payload = _web_request(
        "ISteamUserStats/GetPlayerAchievements/v1/",
        {"key": key, "steamid": steamid, "appid": int(appid), "format": "json"},
        context=f"achievements for app {appid}",
    )

    stats = (payload or {}).get("playerstats") or {}
    if not stats.get("success"):
        return None

    achievements = stats.get("achievements")
    if not achievements:
        return None

    return sum(1 for a in achievements if a.get("achieved"))


def fetch_steam_library_capsule_url(appid: int) -> Optional[str]:
    """
    The URL of this app's portrait library capsule, or None when it has none.

    Each candidate is probed with a HEAD on the image CDN, so the cover
    download that follows only ever sees a URL that exists. The CDN is not the
    storefront, so this neither spends nor waits on the storefront's window.
    Any failure is a None: a missing cover must not cost the entry its prices.
    """
    if not settings.steam_enabled or not appid:
        return None

    for template in LIBRARY_CAPSULE_URLS:
        url = template.format(appid=int(appid))
        try:
            response = requests.head(url, timeout=15, allow_redirects=True)
        except requests.exceptions.RequestException as e:
            logger.warning("Steam library capsule check failed for app %s: %s", appid, e)
            return None
        if response.status_code == 200:
            return url

    logger.info("Steam app %s has no library capsule at the unhashed path.", appid)
    return None
