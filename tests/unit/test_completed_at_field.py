"""
A list row's completed date takes a date (YYYY-MM-DD) or an ISO date-time
(YYYY-MM-DDTHH:MM[:SS]) and nothing else. A date alone keeps the stored time
of day when it names the stored day, and is midnight otherwise: the time of
day orders the finishes of one day on the completion page.
"""

from datetime import date, datetime

import pytest

from app.schemas.completed_at_field import coerce_completed_at, resolve_completed_at


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("2026-01-02", date(2026, 1, 2)),
        ("2026-01-02T10:30", datetime(2026, 1, 2, 10, 30)),
        ("2026-01-02T10:30:15", datetime(2026, 1, 2, 10, 30, 15)),
        ("2026-01-02T10:30:15.250000", datetime(2026, 1, 2, 10, 30, 15, 250000)),
        (" 2026-01-02 ", date(2026, 1, 2)),
        ("", None),
        (None, None),
    ],
)
def test_accepted_forms(value, expected):
    assert coerce_completed_at(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        1767312000,
        1767312000.5,
        True,
        "yesterday",
        "2026/01/02",
        "02-01-2026",
        "2026-01-02 10:30",
        "2026-01-02T10:30:00+08:00",
        "2026-01-02T10:30:00Z",
        "2026-02-30",
        "2026-01-02T25:00",
        "20260102",
    ],
)
def test_refused_forms(value):
    with pytest.raises(ValueError):
        coerce_completed_at(value)


def test_a_date_on_the_stored_day_keeps_its_time():
    stored = datetime(2026, 1, 2, 21, 15)
    assert resolve_completed_at(stored, date(2026, 1, 2)) == stored


def test_a_date_on_another_day_is_midnight():
    stored = datetime(2026, 1, 2, 21, 15)
    assert resolve_completed_at(stored, date(2026, 1, 3)) == datetime(2026, 1, 3)


def test_a_date_with_nothing_stored_is_midnight():
    assert resolve_completed_at(None, date(2026, 1, 3)) == datetime(2026, 1, 3)


def test_a_date_time_is_stored_as_sent():
    sent = datetime(2026, 1, 3, 8, 0)
    assert resolve_completed_at(datetime(2026, 1, 3, 21, 0), sent) == sent
