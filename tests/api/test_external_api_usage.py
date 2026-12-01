"""
The per-day request counter for quota-limited sources (external_api_usage).

Claims are counted in their own short transaction, so an entry the runner
rolls back never un-counts the requests it made. The day is the Taipei day.
The table is per-machine state and never travels in Backup / Pull.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

from datetime import datetime

import pytest
from sqlalchemy.orm import sessionmaker

from app import models
from app.services.integrations import api_usage
from app.services.pipelines.tabs import TAB_MODELS


@pytest.fixture
def counter(test_engine, monkeypatch):
    """The counter on the run's database, emptied before and after: its rows
    are committed on their own connection, outside db_session's rollback."""
    factory = sessionmaker(bind=test_engine)
    monkeypatch.setattr(api_usage, "_session", factory)

    def _clear():
        with factory() as s:
            s.query(models.ExternalApiUsage).delete()
            s.commit()

    _clear()
    yield factory
    _clear()


def _row(factory, source="OMDb"):
    with factory() as s:
        return s.query(models.ExternalApiUsage).filter_by(source=source).one_or_none()


def test_each_claim_counts_one_request(counter):
    assert api_usage.claim_request("OMDb", 3) is True
    assert api_usage.claim_request("OMDb", 3) is True
    row = _row(counter)
    assert row.count == 2 and row.spent is False


def test_claims_stop_at_the_limit(counter):
    assert [api_usage.claim_request("OMDb", 2) for _ in range(3)] == [True, True, False]
    assert _row(counter).count == 2


def test_a_day_marked_spent_refuses_every_claim(counter):
    api_usage.claim_request("OMDb", 1000)
    api_usage.mark_spent("OMDb")
    assert api_usage.claim_request("OMDb", 1000) is False
    assert api_usage.is_spent("OMDb", 1000) is True


def test_marking_a_day_with_no_claims_yet_still_spends_it(counter):
    api_usage.mark_spent("OMDb")
    assert api_usage.claim_request("OMDb", 1000) is False


def test_sources_are_counted_apart(counter):
    api_usage.claim_request("OMDb", 1)
    assert api_usage.claim_request("Other", 1) is True


def test_the_day_is_the_taipei_day(counter, monkeypatch):
    monkeypatch.setattr(api_usage, "get_taipei_now", lambda: datetime(2026, 12, 2, 0, 30))
    api_usage.claim_request("OMDb", 1)
    assert str(_row(counter).day) == "2026-12-02"
    monkeypatch.setattr(api_usage, "get_taipei_now", lambda: datetime(2026, 12, 3, 0, 1))
    assert api_usage.claim_request("OMDb", 1) is True  # a new day, a new count


def test_a_claim_survives_the_callers_rollback(counter, db_session):
    """The runner rolls an entry back when it crashes; the request it made was
    still made, and OMDb still counted it."""
    api_usage.claim_request("OMDb", 1000)
    db_session.rollback()
    assert _row(counter).count == 1


def test_the_counter_does_not_travel_in_the_sheet():
    assert models.ExternalApiUsage not in TAB_MODELS.values()
