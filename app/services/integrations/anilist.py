"""
anilist.py
Handles all HTTP interactions with the public AniList GraphQL API.

Two things make this module different from tenrai.py:

  * It batches. AniList's live rate limit is 30 requests/minute - a third of
    Tenrai's - so one request per entry would add ~36 minutes to a run over
    the 1066 entries that carry a mal_id. `Page(perPage: 50)` fetches 50
    records at once, taking the same work to ~22 requests.
  * Its throttle is adaptive. AniList documents 90/minute and currently
    serves 30/minute, reporting the truth in X-RateLimit-Limit on every
    response. A constant would be wrong in whichever direction it next moves,
    so the header wins and 30 is only the pessimistic starting point.

No auth, no key: the read API is public.
"""

import logging
import time
from typing import Any, Dict, Iterable, List, Optional

import requests

logger = logging.getLogger(__name__)

ANILIST_URL = "https://graphql.anilist.co"

# MediaType. Light novels live in AniList's manga database (distinguished by
# `format: NOVEL`), so book and manga query the same type.
ANIME = "ANIME"
MANGA = "MANGA"

# Page(perPage:) caps here. A longer list would silently lose its tail, so
# fetch_anilist_batch refuses rather than truncating.
BATCH_SIZE = 50

# idMal is selected so records can be keyed back to entries: the response
# order is not the request order.
BATCH_QUERY = """
query ($ids: [Int], $type: MediaType) {
  Page(perPage: 50) {
    media(idMal_in: $ids, type: $type) {
      idMal
      siteUrl
      averageScore
      rankings { rank type allTime }
    }
  }
}
"""


class AniListRateLimiter:
    """
    Sliding-window throttle that believes the server over the documentation.

    Starts at AniList's observed 30/minute rather than its documented 90 -
    the pessimistic end, so a wrong guess costs time and never a 429 storm.
    `observe` then adopts whatever X-RateLimit-Limit actually says.
    """

    WINDOW_SECONDS = 60
    DEFAULT_LIMIT = 30

    def __init__(self):
        self.max_requests = self.DEFAULT_LIMIT
        self.request_timestamps: List[float] = []

    def observe(self, headers: Dict[str, str]) -> None:
        """Adopt the server's stated limit. A junk header changes nothing."""
        raw = (headers or {}).get("X-RateLimit-Limit")
        try:
            limit = int(raw)
        except (TypeError, ValueError):
            return
        if limit > 0:
            self.max_requests = limit

    def wait_if_needed(self) -> None:
        while True:
            now = time.time()
            self.request_timestamps = [
                t for t in self.request_timestamps if now - t < self.WINDOW_SECONDS
            ]
            if len(self.request_timestamps) < self.max_requests:
                break

            blocking = self.request_timestamps[
                len(self.request_timestamps) - self.max_requests
            ]
            sleep_time = self.WINDOW_SECONDS - (now - blocking)
            logger.info(
                "AniList Rate Limiter: limit reached. Pausing for %.2f seconds.",
                sleep_time,
            )
            time.sleep(max(sleep_time, 0.1))

        self.request_timestamps.append(time.time())


anilist_rate_limiter = AniListRateLimiter()


class AniListUnavailable(Exception):
    """The block holding this id failed - a network error, a 429, an error
    response. Not "no record": the autofill reports it as a failed fetch."""


def fetch_anilist_batch(
    mal_ids: List[int], media_type: str
) -> Optional[Dict[int, Dict[str, Any]]]:
    """
    Up to BATCH_SIZE MAL ids in one request, keyed back by idMal.

    An id AniList has no record for is simply ABSENT from the returned dict -
    not mapped to None.

    Returns None on any failure - a network error, a 429, a non-200, an
    unreadable body or a GraphQL error - and never raises: AniList is
    additive, so a failed block is skipped and the run carries on. None and
    {} are different answers: {} says AniList has none of these records,
    None that nobody knows.
    """
    if len(mal_ids) > BATCH_SIZE:
        raise ValueError(
            f"AniList accepts at most {BATCH_SIZE} ids per request, got {len(mal_ids)}"
        )
    if not mal_ids:
        return {}

    anilist_rate_limiter.wait_if_needed()

    try:
        response = requests.post(
            ANILIST_URL,
            json={"query": BATCH_QUERY, "variables": {"ids": list(mal_ids), "type": media_type}},
            timeout=20,
        )
    except requests.exceptions.RequestException as e:
        logger.error("Network/Timeout Error connecting to AniList: %s", e)
        return None

    anilist_rate_limiter.observe(response.headers)

    if response.status_code == 429:
        retry_after = response.headers.get("Retry-After")
        logger.warning("AniList Rate Limit (429); Retry-After=%s. Batch skipped.", retry_after)
        return None

    if response.status_code != 200:
        logger.warning("AniList returned %s. Batch skipped.", response.status_code)
        return None

    try:
        payload = response.json()
    except ValueError:
        logger.warning("AniList returned a non-JSON body. Batch skipped.")
        return None

    # A 200 can still carry an errors array with a null data - that is a
    # failure wearing a success status code, not an empty result.
    if payload.get("errors"):
        logger.warning("AniList GraphQL errors: %s. Batch skipped.", payload['errors'])
        return None

    media = ((payload.get("data") or {}).get("Page") or {}).get("media") or []
    return {record["idMal"]: record for record in media if record.get("idMal")}


# ---------------------------------------------------------------------------
# Run-scoped cache
# ---------------------------------------------------------------------------
#
# One Fill or Replace run fetches its entries' scores in blocks of 50 and
# reads them back per entry. prime_anilist_cache() is wired as `prime` on the
# four specs, which the runner calls once it knows which entries the run
# touches - after Fill has read ids from links and picked its queue, and
# after bulk Replace has selected its entries. reset_anilist_cache() is wired
# as `post_run`, firing once the run ends (success, failure, or client
# disconnect), so the single-entry Replace never reads a run's stale answer.
#
# _cache holds (mal_id, media_type) -> the record, None (the block answered
# and AniList has no record), or _FAILED (the block failed). An id the cache
# does not hold - no run in progress, or an id first derived from its link
# after the prime - is fetched on its own, one request.

_FAILED = object()
_cache: Dict[tuple, Any] = {}


def reset_anilist_cache() -> None:
    """Drop everything, so a run never reads a previous run's scores."""
    _cache.clear()


def prime_anilist_cache(entries: Iterable[Any], media_type: str) -> None:
    """Fetch the mal_ids of `entries` - the ones a run picked - in blocks of
    BATCH_SIZE. A block that failed is remembered as failed, so each entry
    in it is reported rather than read as having no record."""
    reset_anilist_cache()

    mal_ids = list(dict.fromkeys(int(e.mal_id) for e in entries if e.mal_id))

    for start in range(0, len(mal_ids), BATCH_SIZE):
        block = mal_ids[start : start + BATCH_SIZE]
        found = fetch_anilist_batch(block, media_type)
        for mal_id in block:
            _cache[(mal_id, media_type)] = (
                _FAILED if found is None else found.get(mal_id)
            )


def anilist_record(mal_id: int, media_type: str) -> Any:
    """
    The record for one entry, or None when AniList has none. Read from the
    run's cache, fetching on demand an id it does not hold. Raises
    AniListUnavailable when the fetch - the block's or this one - failed.
    """
    if not mal_id:
        return None

    key = (int(mal_id), media_type)
    if key not in _cache:
        found = fetch_anilist_batch([int(mal_id)], media_type)
        _cache[key] = _FAILED if found is None else found.get(int(mal_id))

    record = _cache[key]
    if record is _FAILED:
        raise AniListUnavailable(f"{media_type} {mal_id}")
    return record
