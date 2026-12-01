"""
The daily request counter for sources with a daily quota (external_api_usage).

OMDb's free key allows a fixed number of requests a day. An in-memory
counter forgets them on every restart and is not shared between processes,
and waiting out a spent day inside a run blocked that run for up to a day.
So the count lives in the database, one row per (source, Taipei day), and a
spent day simply refuses further requests.

Every write here runs in a short transaction of its own (`_session`), never
in the caller's. The runner rolls an entry's session back when it crashes,
and a request that was made is spent at the source whatever happens to the
entry; counting it in the entry's transaction would un-count it.

The counter is per database. The box and the development machines may use
one OMDb key, and none of them sees the others' requests, so the count is a
lower bound; what actually stops requests on a shared key is OMDb's own
"Request limit reached!" answer, which `mark_spent` records.
"""

from datetime import date

from sqlalchemy import text

from app import database
from app.database import get_taipei_now


def _session():
    """A session of its own, so a claim commits apart from the caller's work."""
    return database.SessionLocal()


def taipei_day() -> date:
    """The app's day: the date on the Taipei clock (get_taipei_now)."""
    return get_taipei_now().date()


# One statement: insert the day's row with a count of one, or add one to the
# existing row - but only while the day is neither spent nor at the limit.
# The WHERE on the conflict branch makes a refused claim write nothing and
# return no row, so "no row back" is the refusal, decided atomically by
# PostgreSQL however many processes claim at once.
_CLAIM = text(
    """
    INSERT INTO external_api_usage (source, day, count, spent)
    VALUES (:source, :day, 1, false)
    ON CONFLICT (source, day) DO UPDATE
       SET count = external_api_usage.count + 1
     WHERE NOT external_api_usage.spent
       AND external_api_usage.count < :limit
    RETURNING count
    """
)

_MARK_SPENT = text(
    """
    INSERT INTO external_api_usage (source, day, count, spent)
    VALUES (:source, :day, 0, true)
    ON CONFLICT (source, day) DO UPDATE SET spent = true
    """
)

_READ = text(
    "SELECT count, spent FROM external_api_usage WHERE source = :source AND day = :day"
)


def claim_request(source: str, limit: int) -> bool:
    """
    Count one request to `source` against today's quota, in a transaction of
    its own. True when the request may be made; False when the day is spent
    - `limit` requests already counted, or the source said so - in which
    case nothing is counted and no request should be made.
    """
    if limit < 1:
        return False
    with _session() as session:
        row = session.execute(
            _CLAIM, {"source": source, "day": taipei_day(), "limit": limit}
        ).first()
        session.commit()
    return row is not None


def mark_spent(source: str) -> None:
    """Record that `source` itself refused today for quota, so no further
    request is made until the Taipei day turns."""
    with _session() as session:
        session.execute(_MARK_SPENT, {"source": source, "day": taipei_day()})
        session.commit()


def is_spent(source: str, limit: int) -> bool:
    """Whether today's quota for `source` is spent, without counting anything."""
    with _session() as session:
        row = session.execute(_READ, {"source": source, "day": taipei_day()}).first()
    return row is not None and (row.spent or row.count >= limit)
