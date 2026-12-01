"""
The fetches behind the IMDb-keyed autofills (Movie, TV Show, Cartoon), each
reporting its own failure for the runner (app/services/fetch_report.py).

TMDB supplies the dates, runtimes, episode counts and posters; OMDb supplies
the IMDb ratings, which TMDB does not have. Which of them an autofill asks,
and when, is the autofill's decision (app/services/domain/autofill.py) -
these helpers only make one request each and say how it went:

- a record the source does not have is reported "no such record";
- a source that is down, or whose retries ran out, is reported "unavailable";
- OMDb rejecting the key is reported "API key rejected";
- OMDb's spent daily quota is not a failure: it is recorded with
  fetch_quota_spent, which a run counts and a single action shows as a
  warning.

Each returns the raw answer, or None when there is none to use.
"""

import logging
from typing import Any, Dict, Optional

from tenacity import RetryError

from app.services.fetch_report import fetch_failed, fetch_quota_spent
from app.services.integrations import omdb, tmdb
from app.services.integrations.omdb import fetch_omdb_data, fetch_omdb_season_data
from app.services.integrations.tmdb import fetch_tmdb_data, fetch_tmdb_tv_season_data

logger = logging.getLogger(__name__)

OMDB_QUOTA_DETAIL = "daily quota spent; ratings not refreshed"


def fetch_tmdb_title(imdb_id: str) -> Optional[Dict[str, Any]]:
    """TMDB's record for an IMDb id (fetch_tmdb_data: Find, then the
    movie, the show, or an episode's show), or None, reported."""
    try:
        raw = fetch_tmdb_data(imdb_id)
    except tmdb.RecordNotFound:
        logger.warning("TMDB has no title for IMDb ID %s", imdb_id)
        fetch_failed("TMDB", "no such record")
        return None
    except RetryError as e:
        logger.error("TMDB fetch for IMDb ID %s gave up: %s", imdb_id, e)
        fetch_failed("TMDB", "unavailable")
        return None
    if raw is None:
        fetch_failed("TMDB", "unavailable")
    return raw


def fetch_tmdb_season(tmdb_id: int, season_number: int) -> Optional[Dict[str, Any]]:
    """
    One TMDB season of a show, or None. A season TMDB does not have (404) or
    a server error is None without a report: the show's own poster and
    runtime stand in for it. Spent retries are reported as unavailable.
    """
    try:
        return fetch_tmdb_tv_season_data(tmdb_id, season_number)
    except RetryError as e:
        logger.error("TMDB season fetch for %s S%s gave up: %s", tmdb_id, season_number, e)
        fetch_failed("TMDB", "unavailable")
        return None


def _omdb(fetch, what: str, *args, missing=None) -> Optional[Dict[str, Any]]:
    """One OMDb fetch with the reporting above. `missing` is what a record
    OMDb does not have returns; None means it is reported as a failure."""
    try:
        raw = fetch(*args)
    except omdb.QuotaSpent:
        fetch_quota_spent("OMDb", OMDB_QUOTA_DETAIL)
        return None
    except omdb.RecordNotFound:
        if missing is not None:
            return missing
        logger.warning("OMDb has no %s", what)
        fetch_failed("OMDb", "no such record")
        return None
    except omdb.KeyRejected as e:
        logger.error("OMDb rejected the API key for %s: %s", what, e)
        fetch_failed("OMDb", "API key rejected")
        return None
    except RetryError as e:
        logger.error("OMDb fetch for %s gave up: %s", what, e)
        fetch_failed("OMDb", "unavailable")
        return None
    if raw is None:
        fetch_failed("OMDb", "unavailable")
    return raw


def fetch_omdb_title(imdb_id: str) -> Optional[Dict[str, Any]]:
    """OMDb's record for an IMDb id - the title's imdbRating, and for a
    series its totalSeasons - or None, reported."""
    return _omdb(fetch_omdb_data, f"IMDb ID {imdb_id}", imdb_id)


def fetch_omdb_season(imdb_id: str, season: int) -> Optional[Dict[str, Any]]:
    """
    OMDb's listing of one season's episodes, or None, reported. A season
    OMDb does not have is an answer, not a failure: it comes back as an
    empty listing, `{}`, which rates nothing - the show-level rating stands
    in where map_omdb_to_tv_data allows it.
    """
    return _omdb(
        fetch_omdb_season_data, f"IMDb ID {imdb_id} season {season}", imdb_id, season,
        missing={},
    )
