"""
Calculate All started by another run, trigger Auto: after a Fill or Replace of
one type (test_pipeline_lock.py), inside Fill All / Replace All before their
Backup, and after a Pull that neither crashed nor left a tab unread.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import json

import pytest

from app import models
from app.services import calculation
from app.services.integrations.sheets import SheetsUnavailableError
from app.services.pipelines import auto_calculate, backup, pull
from app.services.pipelines.runner import PipelineSpec, run_all
from app.utils.data_control_utils import log_data_control
from tests.api.test_data_control_log_runs import quiet_calculate  # noqa: F401


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeRequest:
    async def is_disconnected(self):
        return False


async def drain(gen):
    return [json.loads(m[6:]) async for m in gen]


def _rows(db):
    return db.query(models.DataControlLog).order_by(models.DataControlLog.id).all()


def _spec(label, **overrides):
    base = dict(
        key=label.lower(), label=label, model=models.Movies, extract_id=None,
        fill_eligible=lambda db, e: True, fill=lambda db, e: None,
        replace_select=lambda db: [], replace=lambda db, e, bulk: None,
    )
    base.update(overrides)
    return PipelineSpec(**base)


@pytest.fixture
def order(monkeypatch):
    """What ran, in order: each Calculate and each Backup."""
    ran: list[str] = []

    def fake_calculate(db, action_type="Manual"):
        ran.append("Calculate All")
        log_data_control(db, "Calculate", "Calculate All", action_type, "Success")
        return {"status": "success", "message": "Full calculation complete."}

    def fake_backup(db, action_type="Manual", log_ids=None, part_of_run=False):
        assert part_of_run, "the Backup ending an All run is part of it"
        ran.append("Backup")
        log_id = log_data_control(db, "Backup", "Backup", action_type, "Success")
        if log_ids is not None:
            log_ids.append(log_id)
        return {"status": "success"}

    monkeypatch.setattr(calculation, "run_calculate_all", fake_calculate)
    monkeypatch.setattr(backup, "execute_backup", fake_backup)
    return ran


# ----------------------------------------------------- the Auto trigger


def test_calculate_all_started_by_a_run_logs_as_auto(db_session, quiet_calculate):  # noqa: F811
    manual = log_data_control(db_session, "Calculate", "Calculate All", "Manual", "Success")

    auto_calculate.run_auto_calculate(db_session)

    rows = _rows(db_session)
    (run,) = [r for r in rows if r.parent_id is None and r.id != manual]
    assert run.action_specific == "Calculate All" and run.type == "Auto"
    steps = [r for r in rows if r.parent_id == run.id]
    assert steps and {s.type for s in steps} == {"Auto"}
    # A run logged before it keeps its own trigger.
    assert db_session.get(models.DataControlLog, manual).type == "Manual"


def test_a_failed_auto_calculate_still_logs_as_auto(db_session, quiet_calculate):  # noqa: F811
    def crash(db):
        raise RuntimeError("cast table locked")

    quiet_calculate.setattr(calculation, "run_seed_sequel_relations", crash)

    with pytest.raises(RuntimeError):
        auto_calculate.run_auto_calculate(db_session)

    (run,) = [r for r in _rows(db_session) if r.parent_id is None]
    assert (run.type, run.status) == ("Auto", "Failed")


# --------------------------------------------------- Fill All / Replace All


@pytest.mark.anyio
@pytest.mark.parametrize("kind", ["Fill", "Replace"])
async def test_the_all_run_calculates_before_its_backup(db_session, order, kind):
    db_session.add(models.Movies(movie_name_en="A"))
    db_session.flush()

    out = await drain(run_all(kind, [_spec("Anime"), _spec("Game")], db_session, FakeRequest()))

    assert out[-1]["status"] == "success"
    assert order == ["Calculate All", "Backup"]
    runs = {r.action_specific: r for r in _rows(db_session) if r.parent_id is None}
    assert runs["Calculate All"].type == "Auto"
    # Calculate All is a run of its own, not one of the All run's operations.
    children = [r.action_specific for r in _rows(db_session)
                if r.parent_id == runs[f"{kind} All"].id]
    assert "Calculate All" not in children and "Backup" in children


@pytest.mark.anyio
async def test_a_crashed_type_skips_calculate_and_backup(db_session, order):
    def crash(db):
        raise RuntimeError("source down")

    out = await drain(
        run_all("Fill", [_spec("Anime", pre_run=crash)], db_session, FakeRequest())
    )

    assert out[-1]["status"] == "error"
    assert order == []


@pytest.mark.anyio
async def test_a_failed_calculate_fails_the_run_and_skips_the_backup(
    db_session, order, monkeypatch
):
    def crash(db, action_type="Manual"):
        raise RuntimeError("cast table locked")

    monkeypatch.setattr(calculation, "run_calculate_all", crash)

    out = await drain(run_all("Fill", [_spec("Anime")], db_session, FakeRequest()))

    assert out[-1] == {"status": "error", "message": "Calculate All: cast table locked"}
    assert order == []
    (run,) = [r for r in _rows(db_session) if r.action_specific == "Fill All"]
    assert run.status == "Failed"


# ------------------------------------------------------------------ Pull


def _pull(db_session, area=None):
    events: list[dict] = []
    worker = pull.start_pull(
        lambda: db_session, emit=events.append, area=area, may_restore_authz=True
    )
    worker.join(timeout=30)
    assert not worker.is_alive()
    return events


@pytest.mark.parametrize("area", [None, "options"])
def test_a_pull_ends_with_calculate_all(db_session, order, monkeypatch, area):
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: [])

    events = _pull(db_session, area)

    assert order == ["Calculate All"]
    assert events[-2]["current_entry"] == "Calculate All"
    assert events[-1]["status"] == "success"
    (calc,) = [r for r in _rows(db_session) if r.action_specific == "Calculate All"]
    assert calc.type == "Auto"


def test_a_pull_with_rows_not_restored_still_calculates(db_session, order, monkeypatch):
    real = pull.execute_pull_specific

    def unresolved(db, tab, **kwargs):
        result = real(db, tab, **kwargs)
        if tab == "System Configs":
            result = {**result, "unresolved_refs": ["System Configs: row 2 not restored"]}
        return result

    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: [])
    monkeypatch.setattr(pull, "execute_pull_specific", unresolved)

    events = _pull(db_session, "system-configs")

    assert events[-1]["status"] == "warning"
    assert order == ["Calculate All"]


def test_a_pull_that_left_a_tab_unread_does_not_calculate(db_session, order, monkeypatch):
    def outage(tab):
        raise SheetsUnavailableError("[503] unavailable")

    monkeypatch.setattr(pull, "get_all_raw_rows", outage)

    events = _pull(db_session, "system-configs")

    assert events[-1]["status"] == "error"
    assert order == []


def test_a_crashed_pull_does_not_calculate(db_session, order, monkeypatch):
    def broken(tab):
        raise RuntimeError("boom")

    monkeypatch.setattr(pull, "get_all_raw_rows", broken)

    events = _pull(db_session, "options")

    assert events[-1] == {"status": "error", "message": "boom"}
    assert order == []


def test_a_failed_calculate_after_a_pull_turns_its_result_into_a_warning(
    db_session, order, monkeypatch
):
    def crash(db, action_type="Manual"):
        raise RuntimeError("cast table locked")

    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: [])
    monkeypatch.setattr(calculation, "run_calculate_all", crash)

    events = _pull(db_session, "options")

    assert events[-1]["status"] == "warning"
    assert events[-1]["message"].endswith("Calculate All failed: cast table locked")
