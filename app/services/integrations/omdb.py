"""
omdb.py
Handles all HTTP interactions with the OMDb (Open Movie Database) API.
Strictly responsible for fetching raw external JSON data.
Used solely to retrieve IMDb ratings - a title's, and a season's episodes' -
which TMDB does not provide.

OMDb's key allows OMDB_DAILY_LIMIT requests a day. Every request first
claims one unit of the day from the database counter (api_usage.py); a day
that is spent makes no request and raises QuotaSpent at once. Nothing here
sleeps for the quota: a run carries on with its other sources and reports
how many entries' ratings it could not refresh, and the next Taipei day
starts a fresh count.
"""

import logging
from typing import Any, Dict, Optional

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import settings
from app.services.integrations.api_usage import claim_request, mark_spent

logger = logging.getLogger(__name__)

OMDB_BASE_URL = "http://www.omdbapi.com"
OMDB_SOURCE = "OMDb"
# The free key's requests per day. OMDb counts a day by its own clock; this
# counter counts by the Taipei day, so the two can disagree for a few hours
# around midnight - which OMDb's "Request limit reached!" answer covers.
OMDB_DAILY_LIMIT = 1000
# OMDb's Error text when the key's day is spent, sent with HTTP 401.
REQUEST_LIMIT_ERROR = "Request limit reached!"


class RateLimitExceeded(Exception):
    """A 429: retried with backoff."""


class QuotaSpent(Exception):
    """Today's OMDb quota is spent: counted out here, or OMDb said so. No
    request was made, and none is until the Taipei day turns."""


class KeyRejected(Exception):
    """OMDb answered 401 for a reason other than the spent quota - the key
    is invalid or missing on OMDb's side."""


class RecordNotFound(Exception):
    """OMDb answered, with Response "False": it has no such title or season.
    Not retried - asking again cannot change the answer."""


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    retry=(
        retry_if_exception_type(requests.exceptions.RequestException)
        | retry_if_exception_type(RateLimitExceeded)
    ),
    reraise=False,
)
def _fetch(params: Dict[str, Any], what: str) -> Optional[Dict[str, Any]]:
    """
    One OMDb request, counted against the daily quota and retried with
    exponential backoff. `what` names the lookup in the log lines.

    Outcomes: the answer's JSON; None for a server error or a missing
    OMDB_API_KEY (unavailable - a 5xx is not retried); QuotaSpent, KeyRejected
    or RecordNotFound as their docstrings say; a 429 or a network error is
    retried, each attempt claiming its own unit, and ends in tenacity's
    RetryError once the attempts are spent.
    """
    api_key = settings.omdb_api_key
    if not api_key:
        logger.error("OMDB_API_KEY environment variable is not set.")
        return None

    if not claim_request(OMDB_SOURCE, OMDB_DAILY_LIMIT):
        logger.info("OMDb daily quota spent; skipping %s.", what)
        raise QuotaSpent()

    try:
        response = requests.get(
            OMDB_BASE_URL, params={**params, "apikey": api_key}, timeout=15
        )

        if response.status_code == 401:
            error = _error_text(response)
            if error == REQUEST_LIMIT_ERROR:
                logger.warning("OMDb says the daily request limit is reached (%s).", what)
                mark_spent(OMDB_SOURCE)
                raise QuotaSpent()
            logger.error("OMDb rejected the API key for %s: %s", what, error)
            raise KeyRejected(error or "401")

        if response.status_code == 429:
            logger.warning("OMDb Rate Limit (429) for %s.", what)
            raise RateLimitExceeded("429 Too Many Requests")

        if response.status_code >= 500:
            logger.warning(
                "OMDb server error (%s) for %s — skipping retries.",
                response.status_code,
                what,
            )
            return None

        response.raise_for_status()

        data = response.json()

        if data.get("Response") == "False":
            logger.warning("OMDb: nothing found for %s: %s", what, data.get("Error"))
            raise RecordNotFound(what)

        return data

    except requests.exceptions.RequestException as e:
        logger.error("Network/Timeout Error connecting to OMDb for %s: %s", what, e)
        raise


def _error_text(response) -> Optional[str]:
    """The Error field of an OMDb error body, or None when there is none."""
    try:
        body = response.json()
    except ValueError:
        return None
    return body.get("Error") if isinstance(body, dict) else None


def fetch_omdb_data(imdb_id: str) -> Optional[Dict[str, Any]]:
    """
    Fetches title data from OMDb by IMDb ID (e.g. 'tt1234567').
    Used to retrieve imdb_rating, which TMDB does not provide.
    """
    if not imdb_id:
        return None
    return _fetch({"i": imdb_id}, f"IMDb ID {imdb_id}")


def fetch_omdb_season_data(imdb_id: str, season: int) -> Optional[Dict[str, Any]]:
    """
    Fetches one season of a series from OMDb: its `Episodes`, each carrying
    its own imdbRating. A season's rating is computed from these.
    """
    if not imdb_id:
        return None
    return _fetch({"i": imdb_id, "Season": season}, f"IMDb ID {imdb_id} season {season}")
