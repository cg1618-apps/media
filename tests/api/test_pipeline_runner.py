"""
The shared Fill / Replace runner and the per-type spec registry.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import json
import uuid

import pytest

from app import models
from app.services.pipelines import fill, replace
from app.services.pipelines.runner import PipelineSpec, run_fill, run_replace, run_replace_single
from app.services.pipelines.specs import FILL_ALL, PIPELINES, REPLACE_ALL
from app.utils.media_resolver import MEDIA_TABLES


@pytest.fixture
def anyio_backend():
    # anyio's pytest plugin would otherwise also parametrize on trio.
    return "asyncio"


class FakeRequest:
    def __init__(self, disconnect_after=None):
        self.calls = 0
        self.disconnect_after = disconnect_after

    async def is_disconnected(self):
        self.calls += 1
        return self.disconnect_after is not None and self.calls > self.disconnect_after


async def events(gen):
    out = []
    async for message in gen:
        assert message.startswith("data: ")
        out.append(json.loads(message[6:]))
    return out


def logs(db, kind):
    return (
        db.query(models.DataControlLog)
        .filter(models.DataControlLog.action_main == kind)
        .order_by(models.DataControlLog.id)
        .all()
    )


def movie_spec(**overrides):
    base = dict(
        key="movie", label="Movie", model=models.Movies,
        extract_id=None,
        fill_eligible=lambda db, e: e.imdb_rating is None,
        fill=lambda db, e: setattr(e, "imdb_rating", 9.0),
        replace_select=lambda db: db.query(models.Movies).all(),
        replace=lambda db, e, bulk: setattr(e, "imdb_rating", 2.0 if bulk else 1.0),
        single_after=(),
    )
    base.update(overrides)
    return PipelineSpec(**base)


@pytest.fixture
def movies(db_session):
    rows = [models.Movies(movie_name_en="A"), models.Movies(movie_name_en="B", imdb_rating=7.0)]
    db_session.add_all(rows)
    db_session.flush()
    return rows


# ---------------------------------------------------------------- registry


# Non-media types in the registry: Studio fills from MAL's producer endpoint,
# Person (MAL) from its people endpoint, Person (TMDB) from TMDB's person
# record and Character from MAL's characters endpoint, and none is a media
# entry, so none is in MEDIA_TABLES.
NON_MEDIA_KEYS = {"studio", "publisher", "person-mal", "person-tmdb", "character"}


def test_every_media_type_has_a_pipeline_spec():
    assert set(MEDIA_TABLES) <= set(PIPELINES)


def test_the_registry_holds_nothing_but_media_types_and_the_known_extras():
    assert set(PIPELINES) - set(MEDIA_TABLES) == NON_MEDIA_KEYS


def test_fill_all_skips_comic_but_includes_game_and_the_non_media_types():
    # Comic is the only exclusion, and only because of Comic Vine's 200/hour
    # quota. IGDB has no such quota, so Game rides along with the rest.
    assert [s.key for s in FILL_ALL] == [
        "anime", "anime-movie", "movie", "tv-show", "cartoon", "manga", "book",
        "game", "h-comic", "hentai", "h-game", "studio", "publisher", "person-mal", "person-tmdb",
        "character",
    ]


def test_replace_all_skips_comic_and_the_non_media_types():
    # Studio, both Person pipelines and Character are fill_only: a producer,
    # people or character record carries nothing that drifts.
    # Game now joins the rest - Steam's prices and Metacritic score drift,
    # even though nothing in an IGDB record does.
    assert [s.key for s in REPLACE_ALL] == [
        "anime", "anime-movie", "movie", "tv-show", "cartoon", "manga", "book",
        "game", "h-comic", "hentai", "h-game",
    ]


def test_game_fills_from_igdb_and_bulk_replaces_via_steam():
    """
    Fill Game is a real pipeline and joins Fill All - IGDB has no hourly quota
    to exhaust, unlike Comic Vine. It now has a bulk Replace too: an IGDB
    record carries no score or rank that drifts, but Steam's current prices
    and Metacritic score do, so Replace re-fetches those through Steam.
    """
    from app.services.pipelines.specs import PIPELINES

    spec = PIPELINES["game"]
    assert spec.in_fill_all is True
    assert spec.fill_sleep
    assert spec.replace is not None
    assert spec.replace_select is not None
    assert spec.in_replace_all is True


def test_public_entry_points_still_exist():
    for key in ("anime", "anime_movie", "movie", "tv_show", "cartoon", "manga", "book", "comic", "game"):
        assert callable(getattr(fill, f"execute_fill_{key}"))
        assert callable(getattr(replace, f"execute_replace_single_{key}"))
    for key in ("anime", "anime_movie", "movie", "tv_show", "cartoon", "manga", "book"):
        assert callable(getattr(replace, f"execute_replace_{key}"))
    assert callable(fill.execute_fill_all) and callable(replace.execute_replace_all)


# -------------------------------------------------------------------- fill


@pytest.mark.anyio
async def test_fill_only_touches_eligible_entries_and_logs_once(db_session, movies):
    out = await events(run_fill(movie_spec(), db_session, FakeRequest()))

    assert out[-1]["status"] == "success"
    assert out[-1]["processed"] == 1 and out[-1]["total"] == 1
    a, b = movies
    db_session.refresh(a)
    db_session.refresh(b)
    assert a.imdb_rating == 9.0 and b.imdb_rating == 7.0
    rows = logs(db_session, "Fill")
    assert [r.status for r in rows] == ["Success"]
    assert rows[0].rows_updated == 1


@pytest.mark.anyio
async def test_fill_under_an_orchestrator_writes_no_log_of_its_own(db_session, movies):
    await events(run_fill(movie_spec(), db_session, FakeRequest(), log_action=False))
    assert logs(db_session, "Fill") == []


@pytest.mark.anyio
async def test_one_failing_entry_does_not_end_the_run(db_session, movies):
    def fill(db, e):
        if e.movie_name_en == "A":
            raise RuntimeError("TMDB down")
        e.imdb_rating = 9.0

    spec = movie_spec(fill_eligible=lambda db, e: True, fill=fill)
    out = await events(run_fill(spec, db_session, FakeRequest()))
    assert out[-1]["status"] == "success"
    assert out[-1]["processed"] == 1 and out[-1]["total"] == 2


@pytest.mark.anyio
async def test_disconnect_aborts_and_logs_aborted(db_session, movies):
    spec = movie_spec(fill_eligible=lambda db, e: True)
    out = await events(run_fill(spec, db_session, FakeRequest(disconnect_after=1)))
    assert all(e["status"] != "success" for e in out)
    assert [r.status for r in logs(db_session, "Fill")] == ["Aborted"]


@pytest.mark.anyio
async def test_fill_post_run_fires_on_success_and_on_disconnect(db_session, movies):
    """post_run is pre_run's mirror at the other end of a run: it must fire
    whatever the outcome, since it exists to drop state (the AniList cache)
    that must not outlive the run that filled it."""
    seen = []
    spec = movie_spec(post_run=lambda db: seen.append("reset"))

    await events(run_fill(spec, db_session, FakeRequest()))
    assert seen == ["reset"]

    seen.clear()
    spec = movie_spec(fill_eligible=lambda db, e: True, post_run=lambda db: seen.append("reset"))
    await events(run_fill(spec, db_session, FakeRequest(disconnect_after=1)))
    assert seen == ["reset"]


@pytest.mark.anyio
async def test_fill_post_run_fires_on_a_crash(db_session, movies):
    def explode(db, e):
        raise RuntimeError("boom")

    seen = []
    spec = movie_spec(fill_eligible=explode, post_run=lambda db: seen.append("reset"))
    out = await events(run_fill(spec, db_session, FakeRequest()))
    assert out[-1]["status"] == "error"
    assert seen == ["reset"]


@pytest.mark.anyio
async def test_exhausted_budget_stops_early_and_says_how_many_are_left(db_session, movies):
    spec = movie_spec(fill_eligible=lambda db, e: True, budget=lambda: False)
    out = await events(run_fill(spec, db_session, FakeRequest()))
    assert out[-1]["status"] == "success"
    assert out[-1]["processed"] == 0
    assert "2 entries skipped" in out[-1]["message"]


@pytest.mark.anyio
async def test_post_process_and_after_steps_run_in_order(db_session, movies):
    seen = []
    spec = movie_spec(
        post_process=lambda e, db, editors=None: seen.append(("post", e.movie_name_en)),
        fill_after=(("Deriving...", lambda db: seen.append("derive")), ("Syncing...", lambda db: seen.append("sync"))),
    )
    out = await events(run_fill(spec, db_session, FakeRequest()))
    assert seen == [("post", "A"), ("post", "B"), "derive", "sync"]
    assert [e["current_entry"] for e in out if e["status"] == "processing"][-2:] == ["Deriving...", "Syncing..."]


# ----------------------------------------------------------------- replace


@pytest.mark.anyio
async def test_bulk_replace_overwrites_every_selected_entry(db_session, movies):
    out = await events(run_replace(movie_spec(), db_session, FakeRequest()))
    assert out[-1]["status"] == "success" and out[-1]["processed"] == 2
    for m in movies:
        db_session.refresh(m)
        assert m.imdb_rating == 2.0
    assert [r.status for r in logs(db_session, "Replace")] == ["Success"]


@pytest.mark.anyio
async def test_replace_post_run_fires_on_success_disconnect_and_crash(db_session, movies):
    seen = []
    await events(run_replace(movie_spec(post_run=lambda db: seen.append("reset")), db_session, FakeRequest()))
    assert seen == ["reset"]

    seen.clear()
    await events(run_replace(
        movie_spec(post_run=lambda db: seen.append("reset")), db_session, FakeRequest(disconnect_after=1),
    ))
    assert seen == ["reset"]

    seen.clear()

    def explode(db):
        raise RuntimeError("boom")

    out = await events(run_replace(
        movie_spec(replace_select=explode, post_run=lambda db: seen.append("reset")), db_session, FakeRequest(),
    ))
    assert out[-1]["status"] == "error"
    assert seen == ["reset"]


@pytest.mark.anyio
async def test_bulk_replace_with_nothing_linked_still_post_processes_and_syncs(db_session, movies):
    """Nothing to fetch is said, and the run goes on: post-processing over
    every media entry of the type, then the after-steps."""
    seen = []
    spec = movie_spec(
        replace_select=lambda db: [],
        post_process=lambda e, db, editors=None: seen.append(("post", e.movie_name_en)),
        replace_after=(("Sync: Movie...", lambda db: seen.append("sync")),),
    )
    out = await events(run_replace(spec, db_session, FakeRequest()))
    assert out[0]["current_entry"] == "No movie entries found to replace"
    assert out[-1]["status"] == "success"
    assert seen == [("post", "A"), ("post", "B"), "sync"]


@pytest.mark.anyio
async def test_bulk_replace_post_processes_entries_it_did_not_fetch(db_session, movies):
    seen = []
    spec = movie_spec(
        replace_select=lambda db: [movies[0]],
        post_process=lambda e, db, editors=None: seen.append(e.movie_name_en),
    )
    await events(run_replace(spec, db_session, FakeRequest()))
    assert sorted(seen) == ["A", "B"]


@pytest.mark.anyio
async def test_a_sync_failing_after_an_autofill_is_a_warning_naming_it(db_session, movies):
    """The fetched values are kept; the Sync's failure is a yellow warning
    naming the Sync, not an error."""

    def broken_sync(db):
        raise RuntimeError("no luck")

    broken_sync.sync_label = "Sync: Movie"
    result = await run_replace_single(
        movie_spec(single_after=(broken_sync,)), db_session, str(movies[0].system_id)
    )
    assert result["status"] == "warning"
    assert "Sync: Movie failed: no luck" in result["message"]
    db_session.refresh(movies[0])
    assert movies[0].imdb_rating == 1.0


def test_every_media_type_runs_its_own_sync_after_autofill_fill_and_replace():
    """Every media type has a Sync, run by its Autofill and as the last
    after-step of its Fill and its Replace."""
    for key in MEDIA_TABLES:
        spec = PIPELINES[key]
        sync = spec.single_after[-1]
        assert sync.sync_label.startswith("Sync: "), key
        assert spec.fill_after[-1][1] is sync, key
        if spec.replace_select is not None:
            assert spec.replace_after[-1][1] is sync, key
        assert spec.post_process is not None, key


@pytest.mark.anyio
async def test_replace_exhausted_budget_stops_early_and_says_how_many_are_left(db_session, movies):
    # Mirrors test_exhausted_budget_stops_early_and_says_how_many_are_left
    # above: Replace must honour spec.budget exactly like Fill does, so a
    # storefront window that runs out mid-Replace stops cleanly instead of
    # blocking on the rate limiter's sleep for every remaining entry.
    spec = movie_spec(budget=lambda: False)
    out = await events(run_replace(spec, db_session, FakeRequest()))
    assert out[-1]["status"] == "success"
    assert out[-1]["processed"] == 0
    assert "2 entries skipped" in out[-1]["message"]


@pytest.mark.anyio
async def test_single_replace_404_and_success(db_session, movies):
    after = []
    spec = movie_spec(single_after=(lambda db: after.append("sync"),))

    missing = await run_replace_single(spec, db_session, str(uuid.uuid4()))
    assert missing["status_code"] == 404

    ok = await run_replace_single(spec, db_session, str(movies[0].system_id))
    assert ok["status"] == "success"
    db_session.refresh(movies[0])
    assert movies[0].imdb_rating == 1.0
    assert after == ["sync"]
    assert [r.status for r in logs(db_session, "Replace")] == ["Failed", "Success"]


@pytest.mark.anyio
async def test_single_replace_reports_a_failure_instead_of_raising(db_session, movies):
    def boom(db, e, bulk):
        raise RuntimeError("Tenrai down")

    result = await run_replace_single(movie_spec(replace=boom), db_session, str(movies[0].system_id))
    assert result["status"] == "error" and result["status_code"] == 500


# ------------------------------------------------- reported source failures


def _fill_reporting_mal_down(db, e):
    """A fill whose MAL half failed and was swallowed, after the other half
    wrote what it had."""
    from app.services.fetch_report import fetch_failed

    e.imdb_rating = 8.0
    if e.movie_name_en == "A":
        fetch_failed("MAL", "timeout")


@pytest.mark.anyio
async def test_fill_counts_a_reported_failure_as_failed_but_keeps_its_writes(
    db_session, movies
):
    spec = movie_spec(fill_eligible=lambda db, e: True, fill=_fill_reporting_mal_down)
    out = await events(run_fill(spec, db_session, FakeRequest()))

    assert out[-1]["processed"] == 1 and out[-1]["failed"] == 1
    assert "1 entries failed" in out[-1]["message"]
    db_session.refresh(movies[0])
    assert movies[0].imdb_rating == 8.0
    (row,) = logs(db_session, "Fill")
    assert row.status == "Partial" and row.rows_failed == 1
    details = json.loads(row.details_json)
    assert details["failed"] == ["A"]
    assert details["reasons"] == {"A": ["MAL: fetch failed (timeout)"]}


@pytest.mark.anyio
async def test_bulk_replace_counts_a_reported_failure_as_failed(db_session, movies):
    spec = movie_spec(replace=lambda db, e, bulk: _fill_reporting_mal_down(db, e))
    out = await events(run_replace(spec, db_session, FakeRequest()))

    assert out[-1]["processed"] == 1 and out[-1]["failed"] == 1
    (row,) = logs(db_session, "Replace")
    assert json.loads(row.details_json)["reasons"] == {"A": ["MAL: fetch failed (timeout)"]}


@pytest.mark.anyio
async def test_a_warning_alone_does_not_fail_the_entry(db_session, movies):
    from app.services.fetch_report import fetch_warning

    def fill(db, e):
        e.imdb_rating = 8.0
        fetch_warning("Comic Vine", "hourly budget spent; try again later")

    spec = movie_spec(fill_eligible=lambda db, e: True, fill=fill)
    out = await events(run_fill(spec, db_session, FakeRequest()))

    assert out[-1]["processed"] == 2 and out[-1]["failed"] == 0
    (row,) = logs(db_session, "Fill")
    assert row.status == "Success"
    assert json.loads(row.details_json)["warnings"] == {
        "A": ["Comic Vine: hourly budget spent; try again later"],
        "B": ["Comic Vine: hourly budget spent; try again later"],
    }


@pytest.mark.anyio
async def test_single_replace_with_a_reported_failure_is_a_saved_warning(db_session, movies):
    from app.services.fetch_report import fetch_failed

    def replace(db, e, bulk):
        e.imdb_rating = 1.0
        fetch_failed("MAL", "timeout")
        fetch_failed("AniList", "502")

    result = await run_replace_single(
        movie_spec(replace=replace), db_session, str(movies[0].system_id)
    )

    assert result == {
        "status": "warning",
        "message": "A saved, but: MAL: fetch failed (timeout); AniList: fetch failed (502)",
        "warnings": ["MAL: fetch failed (timeout)", "AniList: fetch failed (502)"],
    }
    db_session.refresh(movies[0])
    assert movies[0].imdb_rating == 1.0


# ------------------------------------------------------------------- prime


@pytest.mark.anyio
async def test_fill_primes_only_the_queue_after_ids_are_read(db_session, movies):
    """`prime` sees the entries Fill picked, after extract_id ran - so an id
    first read from a link during the run is in it."""
    seen = []
    spec = movie_spec(
        extract_id=lambda e: setattr(e, "imdb_id", f"tt-{e.movie_name_en}"),
        prime=lambda db, queue: seen.append([(e.movie_name_en, e.imdb_id) for e in queue]),
    )
    await events(run_fill(spec, db_session, FakeRequest()))
    assert seen == [[("A", "tt-A")]]


@pytest.mark.anyio
async def test_bulk_replace_primes_its_selected_entries(db_session, movies):
    seen = []
    spec = movie_spec(
        replace_select=lambda db: [m for m in movies if m.movie_name_en == "B"],
        prime=lambda db, entries: seen.append([e.movie_name_en for e in entries]),
    )
    await events(run_replace(spec, db_session, FakeRequest()))
    assert seen == [["B"]]


# ------------------------------------------------------------- OMDb quota


def _fill_with_quota_spent(db, e):
    from app.services.fetch_report import fetch_quota_spent

    e.imdb_rating = 8.0
    fetch_quota_spent("OMDb", "daily quota spent; ratings not refreshed")


@pytest.mark.anyio
async def test_a_spent_quota_is_counted_not_failed_in_a_fill(db_session, movies):
    spec = movie_spec(fill_eligible=lambda db, e: True, fill=_fill_with_quota_spent)
    out = await events(run_fill(spec, db_session, FakeRequest()))

    assert out[-1]["processed"] == 2 and out[-1]["failed"] == 0
    assert "2 entries' ratings were not refreshed" in out[-1]["message"]
    (row,) = logs(db_session, "Fill")
    assert row.status == "Success" and row.rows_failed in (None, 0)
    assert json.loads(row.details_json)["ratings_not_refreshed"] == ["A", "B"]


@pytest.mark.anyio
async def test_a_spent_quota_is_counted_not_failed_in_a_bulk_replace(db_session, movies):
    spec = movie_spec(replace=lambda db, e, bulk: _fill_with_quota_spent(db, e))
    out = await events(run_replace(spec, db_session, FakeRequest()))

    assert out[-1]["processed"] == 2 and out[-1]["failed"] == 0
    assert "2 entries' ratings were not refreshed" in out[-1]["message"]
    (row,) = logs(db_session, "Replace")
    assert json.loads(row.details_json)["ratings_not_refreshed"] == ["A", "B"]


@pytest.mark.anyio
async def test_a_run_with_the_quota_unspent_says_nothing_about_it(db_session, movies):
    spec = movie_spec(fill_eligible=lambda db, e: True)
    out = await events(run_fill(spec, db_session, FakeRequest()))
    assert "not refreshed" not in out[-1]["message"]


@pytest.mark.anyio
async def test_a_spent_quota_on_a_single_replace_is_a_saved_warning(db_session, movies):
    result = await run_replace_single(
        movie_spec(replace=lambda db, e, bulk: _fill_with_quota_spent(db, e)),
        db_session, str(movies[0].system_id),
    )
    assert result == {
        "status": "warning",
        "message": "A saved, but: OMDb: daily quota spent; ratings not refreshed",
        "warnings": ["OMDb: daily quota spent; ratings not refreshed"],
    }
    db_session.refresh(movies[0])
    assert movies[0].imdb_rating == 8.0


# ------------------------------------------------- a used-up rate limit (D4)


@pytest.mark.anyio
async def test_entries_skipped_for_a_used_up_limit_are_named_and_make_the_fill_partial(
    db_session, movies
):
    # The limit runs out after the first media entry: the second is skipped,
    # named in the closing line and in the log row, and the row is Partial
    # although nothing failed.
    budget = iter([True, False])
    spec = movie_spec(fill_eligible=lambda db, e: True, budget=lambda: next(budget))
    out = await events(run_fill(spec, db_session, FakeRequest()))

    assert out[-1]["processed"] == 1 and out[-1]["failed"] == 0
    assert "1 entries skipped" in out[-1]["message"] and "B" in out[-1]["message"]
    (row,) = logs(db_session, "Fill")
    assert row.status == "Partial"
    assert json.loads(row.details_json)["skipped_rate_limit"] == ["B"]


@pytest.mark.anyio
async def test_entries_skipped_for_a_used_up_limit_make_the_replace_partial(db_session, movies):
    spec = movie_spec(budget=lambda: False)
    await events(run_replace(spec, db_session, FakeRequest()))

    (row,) = logs(db_session, "Replace")
    assert row.status == "Partial"
    assert json.loads(row.details_json)["skipped_rate_limit"] == ["A", "B"]


@pytest.mark.anyio
async def test_a_run_the_limit_never_stopped_stays_success(db_session, movies):
    spec = movie_spec(fill_eligible=lambda db, e: True, budget=lambda: True)
    await events(run_fill(spec, db_session, FakeRequest()))
    (row,) = logs(db_session, "Fill")
    assert row.status == "Success"
    assert "skipped_rate_limit" not in json.loads(row.details_json or "{}")


@pytest.mark.parametrize("key", ["movie", "tv-show", "cartoon"])
def test_the_imdb_types_stop_on_a_spent_omdb_day(monkeypatch, key):
    from app.services.pipelines import specs

    spent = {"value": False}
    monkeypatch.setattr(specs, "is_spent", lambda source, limit: spent["value"])
    budget = PIPELINES[key].budget
    assert budget is not None and budget() is True
    spent["value"] = True
    assert budget() is False
