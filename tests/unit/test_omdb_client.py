"""
The OMDb client (app/services/integrations/omdb.py) and its daily quota.

Every request first claims one unit of the day's quota from the database
counter (app/services/integrations/api_usage.py); a spent day makes no
request at all and never sleeps. OMDb's own "Request limit reached!" - a 401
- marks the day spent; any other 401 is a rejected key. HTTP and the counter
are patched out here; the counter itself is tested against PostgreSQL in
tests/api/test_external_api_usage.py.
"""

import pytest
from tenacity import RetryError

from app.services.integrations import omdb


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise AssertionError(f"unexpected status {self.status_code}")


@pytest.fixture
def omdb_http(monkeypatch):
    """One queued answer per request; records what was asked and claimed."""
    state = {"answers": [], "asked": [], "claims": 0, "spent": False, "marked": 0}

    def get(url, params=None, timeout=None):
        state["asked"].append(dict(params or {}))
        return state["answers"].pop(0)

    def claim(source, limit):
        assert source == "OMDb" and limit == omdb.OMDB_DAILY_LIMIT
        state["claims"] += 1
        return not state["spent"]

    def mark_spent(source):
        state["marked"] += 1

    monkeypatch.setattr(omdb.requests, "get", get)
    monkeypatch.setattr(omdb.settings, "omdb_api_key", "test-key")
    monkeypatch.setattr(omdb, "claim_request", claim)
    monkeypatch.setattr(omdb, "mark_spent", mark_spent)
    monkeypatch.setattr(omdb._fetch.retry, "sleep", lambda s: None)
    return state


def test_an_answer_is_returned_and_counted(omdb_http):
    omdb_http["answers"].append(FakeResponse(200, {"Response": "True", "imdbRating": "7.1"}))
    assert omdb.fetch_omdb_data("tt1")["imdbRating"] == "7.1"
    assert omdb_http["claims"] == 1
    assert omdb_http["asked"][0]["i"] == "tt1"


def test_a_spent_day_makes_no_request_and_does_not_sleep(omdb_http, monkeypatch):
    omdb_http["spent"] = True
    monkeypatch.setattr("time.sleep", lambda s: pytest.fail("slept"))
    with pytest.raises(omdb.QuotaSpent):
        omdb.fetch_omdb_data("tt1")
    assert omdb_http["asked"] == []


def test_request_limit_reached_marks_the_day_spent(omdb_http):
    omdb_http["answers"].append(
        FakeResponse(401, {"Response": "False", "Error": "Request limit reached!"})
    )
    with pytest.raises(omdb.QuotaSpent):
        omdb.fetch_omdb_data("tt1")
    assert omdb_http["marked"] == 1
    assert len(omdb_http["asked"]) == 1  # not retried


def test_any_other_401_is_a_rejected_key_not_a_spent_day(omdb_http):
    omdb_http["answers"].append(
        FakeResponse(401, {"Response": "False", "Error": "Invalid API key!"})
    )
    with pytest.raises(omdb.KeyRejected):
        omdb.fetch_omdb_data("tt1")
    assert omdb_http["marked"] == 0


def test_a_title_omdb_does_not_have_is_record_not_found(omdb_http):
    omdb_http["answers"].append(
        FakeResponse(200, {"Response": "False", "Error": "Incorrect IMDb ID."})
    )
    with pytest.raises(omdb.RecordNotFound):
        omdb.fetch_omdb_data("tt1")


def test_a_server_error_is_none(omdb_http):
    omdb_http["answers"].append(FakeResponse(503))
    assert omdb.fetch_omdb_data("tt1") is None
    assert len(omdb_http["asked"]) == 1


def test_a_rate_limit_retries_each_attempt_claiming_its_own_unit(omdb_http):
    omdb_http["answers"].extend(FakeResponse(429) for _ in range(5))
    with pytest.raises(RetryError):
        omdb.fetch_omdb_data("tt1")
    assert omdb_http["claims"] == 5


def test_the_season_listing_asks_for_the_season(omdb_http):
    omdb_http["answers"].append(FakeResponse(200, {"Response": "True", "Episodes": []}))
    omdb.fetch_omdb_season_data("tt1", 3)
    assert omdb_http["asked"][0]["Season"] == 3


def test_the_in_memory_limiter_is_gone():
    assert not hasattr(omdb, "OMDbRateLimiter")
    assert not hasattr(omdb, "omdb_rate_limiter")


def test_the_daily_limit_is_a_named_constant():
    assert omdb.OMDB_DAILY_LIMIT == 1000
