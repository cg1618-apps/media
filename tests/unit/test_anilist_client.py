"""
Unit tests for services/integrations/anilist.py - the HTTP half.

Batching is the reason this module exists: the live rate limit is 30/minute
(X-RateLimit-Limit, probed 2026-09-12, against a documented 90), so one
request per entry would add ~36 minutes to a full run and 50 ids per request
makes it ~22 requests.
"""

import time
import types

import pytest

from app.services.integrations import anilist as anilist_module
from app.services.integrations.anilist import (
    ANIME,
    BATCH_SIZE,
    MANGA,
    AniListRateLimiter,
    AniListUnavailable,
    anilist_record,
    fetch_anilist_batch,
    prime_anilist_cache,
    reset_anilist_cache,
)


class FakeResponse:
    def __init__(self, payload, status_code=200, headers=None):
        self._payload = payload
        self.status_code = status_code
        self.headers = headers or {}

    def json(self):
        return self._payload


def _page(*records):
    return {"data": {"Page": {"media": list(records)}}}


def test_a_batch_is_keyed_by_id_mal(monkeypatch):
    calls = []

    def fake_post(url, json, timeout, headers=None):
        calls.append(json["variables"])
        return FakeResponse(
            _page({"idMal": 5114, "averageScore": 90, "rankings": []},
                  {"idMal": 30, "averageScore": 83, "rankings": []})
        )

    monkeypatch.setattr(anilist_module.requests, "post", fake_post)

    result = fetch_anilist_batch([5114, 30], ANIME)

    assert set(result) == {5114, 30}
    assert result[5114]["averageScore"] == 90
    assert calls == [{"ids": [5114, 30], "type": "ANIME"}]


def test_an_id_with_no_record_is_absent_not_none(monkeypatch):
    """
    AniList answers 200 and simply omits unmatched ids. The caller needs to
    tell 'absent' from 'present but empty', so a miss is not a None value.
    """
    monkeypatch.setattr(
        anilist_module.requests,
        "post",
        lambda *a, **k: FakeResponse(_page({"idMal": 5114, "rankings": []})),
    )

    result = fetch_anilist_batch([5114, 999999], ANIME)

    assert 5114 in result
    assert 999999 not in result


def test_more_than_fifty_ids_is_rejected(monkeypatch):
    """perPage caps at 50; a longer list would silently lose the tail."""
    with pytest.raises(ValueError):
        fetch_anilist_batch(list(range(BATCH_SIZE + 1)), ANIME)


def test_an_empty_id_list_makes_no_request(monkeypatch):
    def explode(*a, **k):
        raise AssertionError("no request should be made")

    monkeypatch.setattr(anilist_module.requests, "post", explode)
    assert fetch_anilist_batch([], ANIME) == {}


def test_a_network_error_is_a_failed_batch_not_an_empty_one(monkeypatch):
    """None, not {}: an empty dict says AniList has none of these records."""
    import requests

    def boom(*a, **k):
        raise requests.exceptions.ConnectionError("down")

    monkeypatch.setattr(anilist_module.requests, "post", boom)
    assert fetch_anilist_batch([5114], ANIME) is None


def test_graphql_errors_are_not_data(monkeypatch):
    """A 200 can carry an errors array and a null data. That is a failure."""
    monkeypatch.setattr(
        anilist_module.requests,
        "post",
        lambda *a, **k: FakeResponse({"errors": [{"message": "boom"}], "data": None}),
    )
    assert fetch_anilist_batch([5114], ANIME) is None


def test_a_429_is_a_failed_batch_rather_than_raising(monkeypatch):
    """
    AniList is additive - no entry is worse off for it being down - so a
    throttled batch is skipped and the run carries on; the None tells the
    cache the block failed, so each entry in it is reported.
    """
    monkeypatch.setattr(
        anilist_module.requests,
        "post",
        lambda *a, **k: FakeResponse({}, status_code=429, headers={"Retry-After": "1"}),
    )
    monkeypatch.setattr(anilist_module.time, "sleep", lambda s: None)
    assert fetch_anilist_batch([5114], ANIME) is None


def test_the_limiter_adopts_the_limit_the_server_reports():
    """
    Documented 90/min, live 30/min. Hard-coding either would be wrong in
    whichever direction it next moves, so the header wins.
    """
    limiter = AniListRateLimiter()
    assert limiter.max_requests == 30

    limiter.observe({"X-RateLimit-Limit": "90"})
    assert limiter.max_requests == 90

    limiter.observe({"X-RateLimit-Limit": "30"})
    assert limiter.max_requests == 30


def test_the_limiter_ignores_a_junk_header():
    limiter = AniListRateLimiter()
    limiter.observe({"X-RateLimit-Limit": "unlimited"})
    assert limiter.max_requests == 30


def test_the_limiter_sleeps_once_the_window_is_full(monkeypatch):
    """
    The fake sleep advances the thing sleep is waiting on.

    wait_if_needed re-checks the window after sleeping, so a sleep that does
    not move time forward makes the loop spin until the window ages out for
    real - a 60-second busy-wait that still passes. Ageing the limiter's own
    timestamps simulates elapsed time without monkeypatching time.time, which
    would be a process-wide patch that pytest itself runs under.
    """
    limiter = AniListRateLimiter()
    limiter.max_requests = 2
    slept = []

    def fake_sleep(seconds):
        slept.append(seconds)
        limiter.request_timestamps = [
            t - seconds for t in limiter.request_timestamps
        ]

    monkeypatch.setattr(anilist_module.time, "sleep", fake_sleep)

    started = time.monotonic()
    for _ in range(3):
        limiter.wait_if_needed()
    elapsed = time.monotonic() - started

    assert slept, "the third request in a 2-request window must wait"
    assert sum(slept) >= AniListRateLimiter.WINDOW_SECONDS - 1
    assert elapsed < 5, "the limiter must not busy-wait against a real clock"


# ---------------------------------------------------------------------------
# Run-scoped cache tests
# ---------------------------------------------------------------------------


def entries(mal_ids):
    """What a run hands prime_anilist_cache: the entries it picked."""
    return [types.SimpleNamespace(mal_id=i) for i in mal_ids]


@pytest.fixture(autouse=True)
def clean_cache():
    reset_anilist_cache()
    yield
    reset_anilist_cache()


def test_priming_batches_in_fifties(monkeypatch):
    batches = []

    def fake_batch(ids, media_type):
        batches.append(list(ids))
        return {i: {"idMal": i, "averageScore": 80, "rankings": []} for i in ids}

    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", fake_batch)

    prime_anilist_cache(entries(range(1, 121)), ANIME)

    assert [len(b) for b in batches] == [50, 50, 20]
    assert anilist_record(7, ANIME)["averageScore"] == 80


def test_a_primed_miss_makes_no_further_request(monkeypatch):
    """
    The batch ran and AniList had no record. Re-requesting it once per entry
    would undo the whole point of batching.
    """
    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", lambda ids, t: {})
    prime_anilist_cache(entries([5114]), ANIME)

    def explode(*a, **k):
        raise AssertionError("a primed miss must not re-request")

    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", explode)
    assert anilist_record(5114, ANIME) is None


def test_an_unprimed_lookup_fetches_that_one_id(monkeypatch):
    """
    The single-entry Replace hook never primes, so the cache is empty
    and a cache-only read would write nothing at all.
    """
    calls = []

    def fake_batch(ids, media_type):
        calls.append(list(ids))
        return {5114: {"idMal": 5114, "averageScore": 90, "rankings": []}}

    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", fake_batch)

    assert anilist_record(5114, ANIME)["averageScore"] == 90
    assert calls == [[5114]]


def test_an_unprimed_miss_is_remembered(monkeypatch):
    """One entry, one request - even when the answer is nothing."""
    calls = []

    def fake_batch(ids, media_type):
        calls.append(list(ids))
        return {}

    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", fake_batch)

    assert anilist_record(999, ANIME) is None
    assert anilist_record(999, ANIME) is None
    assert len(calls) == 1


def test_the_two_media_types_do_not_share_a_key(monkeypatch):
    """A MAL anime id and a MAL manga id can collide; the type disambiguates."""
    monkeypatch.setattr(
        anilist_module,
        "fetch_anilist_batch",
        lambda ids, t: {1: {"idMal": 1, "averageScore": 11 if t == ANIME else 22,
                            "rankings": []}},
    )
    assert anilist_record(1, ANIME)["averageScore"] == 11
    assert anilist_record(1, MANGA)["averageScore"] == 22


def test_priming_clears_the_previous_run(monkeypatch):
    """
    In a long-lived uvicorn process the cache would otherwise outlive the run
    that filled it, and tomorrow's Replace would write today's scores.
    """
    monkeypatch.setattr(
        anilist_module,
        "fetch_anilist_batch",
        lambda ids, t: {5114: {"idMal": 5114, "averageScore": 90, "rankings": []}},
    )
    prime_anilist_cache(entries([5114]), ANIME)
    assert anilist_record(5114, ANIME)["averageScore"] == 90

    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", lambda ids, t: {})
    prime_anilist_cache(entries([5114]), ANIME)
    assert anilist_record(5114, ANIME) is None


def test_a_lookup_after_the_run_ends_refetches_instead_of_serving_a_stale_record(
    monkeypatch,
):
    """
    The cache is process-scoped: without a reset at the END of a run, a
    single-entry Replace a week later would silently serve that old batch's
    answer - or its absence - making zero requests.

    reset_anilist_cache() is wired as `post_run` on the four AniList
    specs (runner.py's run_fill/run_replace call it in a finally), so it
    fires when the bulk run that primed the cache ends. This test plays
    that sequence directly against the cache module: prime, then the
    run-end reset, then confirm a lookup for the same id goes back out to
    AniList rather than reusing the run's answer.
    """
    monkeypatch.setattr(
        anilist_module,
        "fetch_anilist_batch",
        lambda ids, t: {5114: {"idMal": 5114, "averageScore": 90, "rankings": []}},
    )
    prime_anilist_cache(entries([5114]), ANIME)
    assert anilist_record(5114, ANIME)["averageScore"] == 90

    # post_run, fired once the bulk run ends.
    reset_anilist_cache()

    calls = []

    def fresh_batch(ids, media_type):
        calls.append(list(ids))
        return {5114: {"idMal": 5114, "averageScore": 77, "rankings": []}}

    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", fresh_batch)

    assert anilist_record(5114, ANIME)["averageScore"] == 77
    assert calls == [[5114]], "the id must be re-requested, not served from the ended run's cache"


def test_an_entry_with_no_mal_id_is_not_requested(monkeypatch):
    """
    The filter, not the empty case: a row whose mal_id is NULL must be dropped
    before it reaches a batch. Seeded with a real id alongside it so a green
    proves the None was filtered rather than that nothing was requested at all.
    """
    batches = []

    def fake_batch(ids, media_type):
        batches.append(list(ids))
        return {}

    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", fake_batch)

    prime_anilist_cache(entries([None, 5114]), ANIME)

    assert batches == [[5114]]


def test_a_failed_block_is_reported_for_each_entry_in_it(monkeypatch):
    """A block that failed is not "no record": reading it raises, so the
    autofill reports it. The mirror below - a block that answered without
    the id - reads as None."""
    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", lambda ids, t: None)
    prime_anilist_cache(entries([1, 2]), ANIME)
    for mal_id in (1, 2):
        with pytest.raises(AniListUnavailable):
            anilist_record(mal_id, ANIME)


def test_a_block_with_no_record_reads_as_none(monkeypatch):
    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", lambda ids, t: {})
    prime_anilist_cache(entries([1]), ANIME)
    assert anilist_record(1, ANIME) is None


def test_an_unprimed_failed_fetch_raises(monkeypatch):
    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", lambda ids, t: None)
    with pytest.raises(AniListUnavailable):
        anilist_record(5114, ANIME)


def test_an_id_the_prime_did_not_cover_is_fetched(monkeypatch):
    """An entry whose mal_id was first derived during the run - after the
    prime - is fetched on its own rather than read as "no record"."""
    monkeypatch.setattr(anilist_module, "fetch_anilist_batch", lambda ids, t: {})
    prime_anilist_cache(entries([1]), ANIME)
    monkeypatch.setattr(
        anilist_module,
        "fetch_anilist_batch",
        lambda ids, t: {2: {"idMal": 2, "averageScore": 60, "rankings": []}},
    )
    assert anilist_record(2, ANIME)["averageScore"] == 60
