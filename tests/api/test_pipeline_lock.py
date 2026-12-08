"""
One pipeline lock: Fill, Replace and Calculate run one at a time, from any tab
or account, and never while a Pull or a Backup runs. Clean Orphans' delete is
refused while a Pull or a Backup runs.

Every refusal test holds a real lock first - a refusal that passes because
nothing was running proves nothing - and asserts its mirror: the same request
goes through once the lock is let go.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import json

import pytest

import app.routers.data_control as dc
from app import models
from app.services import calculation
from app.services.pipelines import backup, pull, worker
from app.services.pipelines.worker import PipelineAlreadyRunning, claim_pipeline

FILL = "/api/data-control/fill/movie"
REPLACE = "/api/data-control/replace/movie"
FILL_ALL = "/api/data-control/fill/all"
REPLACE_ALL = "/api/data-control/replace/all"
CALCULATE = "/api/data-control/calculate/all"
CLEAN_APPLY = "/api/data-control/clean/apply"

PIPELINE_ROUTES = [FILL, REPLACE, FILL_ALL, REPLACE_ALL, CALCULATE]


def _events(body: str) -> list[dict]:
    return [
        json.loads(line[len("data: "):])
        for line in body.split("\n\n")
        if line.startswith("data: ")
    ]


@pytest.fixture
def baseline(db_session):
    """The newest log row before the test: a worker elsewhere in the run may
    have committed rows outside any test's transaction."""
    from sqlalchemy import func

    return db_session.query(func.max(models.DataControlLog.id)).scalar() or 0


def _logged(db, after):
    return (
        db.query(models.DataControlLog)
        .filter(models.DataControlLog.id > after)
        .order_by(models.DataControlLog.id)
        .all()
    )


@pytest.fixture
def fake_calculate(monkeypatch):
    """Calculate All, minus walking every table: it logs its run row under
    the trigger it is given, the way run_calculate_all does. Records each
    call's trigger."""
    calls = []

    def run(db, action_type="Manual"):
        calls.append(action_type)
        from app.utils.data_control_utils import log_data_control

        log_data_control(db, "Calculate", "Calculate All", action_type, "Success")
        return {"status": "success", "message": "Full calculation complete."}

    monkeypatch.setattr(calculation, "run_calculate_all", run)
    monkeypatch.setattr(dc, "run_calculate_all", run)
    return calls


@pytest.fixture
def worker_uses_test_session(db_session, monkeypatch):
    # A worker opens its own session; here it is the test transaction, which
    # it must not close under the test.
    monkeypatch.setattr(db_session, "close", lambda: None)
    monkeypatch.setattr(dc, "SessionLocal", lambda: db_session)


@pytest.fixture(params=["pipeline", "pull", "backup"])
def held(request):
    """Each lock a Fill, Replace or Calculate is refused by, held."""
    claim = {
        "pipeline": claim_pipeline,
        "pull": pull.claim_pull,
        "backup": backup.claim_backup,
    }[request.param]()
    yield request.param
    claim.release()


EXPECTED = {
    "pipeline": "already running",
    "pull": "pull is running",
    "backup": "backup is running",
}


# ---------------------------------------------------------------- refusals


@pytest.mark.parametrize("path", PIPELINE_ROUTES)
def test_a_pipeline_is_refused_while_another_pipeline_a_pull_or_a_backup_runs(
    owner_client, db_session, baseline, fake_calculate, held, path
):
    res = owner_client.post(path)

    assert res.status_code == 409
    assert EXPECTED[held] in res.json()["detail"]
    # Refused: nothing ran, nothing was logged.
    assert fake_calculate == []
    assert _logged(db_session, baseline) == []


@pytest.mark.parametrize("path", PIPELINE_ROUTES)
def test_a_refused_pipeline_leaves_the_lock_free(owner_client, fake_calculate, path):
    """Refused by a Pull, it must give its own lock back, or every later run
    would read as already running."""
    claim = pull.claim_pull()
    try:
        assert owner_client.post(path).status_code == 409
    finally:
        claim.release()

    claim_pipeline().release()


def test_calculate_all_runs_once_the_lock_is_free(owner_client, fake_calculate):
    """The mirror of the refusals: same request, nothing held."""
    res = owner_client.post(CALCULATE)

    assert res.status_code == 200
    assert len(fake_calculate) == 1
    claim_pipeline().release()


def test_calculate_all_holds_the_lock_while_it_runs(owner_client, monkeypatch):
    seen = {}

    def run(db, action_type="Manual"):
        with pytest.raises(PipelineAlreadyRunning):
            claim_pipeline()
        seen["held"] = True
        return {"status": "success", "message": "ok"}

    monkeypatch.setattr(dc, "run_calculate_all", run)

    assert owner_client.post(CALCULATE).status_code == 200
    assert seen == {"held": True}
    claim_pipeline().release()


def test_the_lock_holds_across_connections():
    claim = claim_pipeline()
    try:
        with pytest.raises(PipelineAlreadyRunning, match="already running"):
            claim_pipeline()
    finally:
        claim.release()

    claim_pipeline().release()


SHEET_ROUTES = [
    "/api/data-control/backup",
    "/api/data-control/pull",
    "/api/data-control/pull/areas/options",
]


@pytest.mark.parametrize("path", SHEET_ROUTES)
def test_a_backup_or_a_pull_is_refused_while_a_fill_replace_or_calculate_runs(
    owner_client, db_session, baseline, monkeypatch, path
):
    started = []
    monkeypatch.setattr(backup, "_write_backup", lambda *a, **k: started.append(a))
    monkeypatch.setattr(pull, "execute_pull_all", lambda *a, **k: started.append(a))
    monkeypatch.setattr(pull, "execute_pull_area", lambda *a, **k: started.append(a))
    claim = claim_pipeline()
    try:
        res = owner_client.post(path)
    finally:
        claim.release()

    assert res.status_code == 409
    assert "fill, replace or calculation is running" in res.json()["detail"]
    # Refused: nothing ran, nothing was logged.
    assert started == []
    assert _logged(db_session, baseline) == []
    # The mirror: nothing held, the same claim is taken.
    {"backup": backup.claim_backup}.get(path.rsplit("/", 1)[-1], pull.claim_pull)().release()


def test_the_nightly_backup_is_refused_while_a_fill_replace_or_calculate_runs(
    db_session, baseline, monkeypatch
):
    """deploy/backup/sheets.sh calls execute_backup in a process of its own."""
    written = []
    monkeypatch.setattr(backup, "_write_backup", lambda *a, **k: written.append(a) or {})
    claim = claim_pipeline()
    try:
        with pytest.raises(backup.BackupAlreadyRunning, match="fill, replace or calculation"):
            backup.execute_backup(db_session, "Auto")
    finally:
        claim.release()

    assert written == []
    assert _logged(db_session, baseline) == []
    backup.execute_backup(db_session, "Auto")
    assert len(written) == 1


def test_the_backup_ending_fill_all_runs_under_its_own_runs_lock(db_session, monkeypatch):
    """Fill All / Replace All hold the pipeline lock through their Backup: it
    is part of that run, so the lock does not refuse it."""
    written = []
    monkeypatch.setattr(backup, "_write_backup", lambda *a, **k: written.append(a) or {})
    claim = claim_pipeline()
    try:
        backup.execute_backup(db_session, "Auto", part_of_run=True)
    finally:
        claim.release()

    assert len(written) == 1


@pytest.mark.parametrize("holder", ["pull", "backup"])
def test_clean_apply_is_refused_while_a_pull_or_a_backup_runs(
    owner_client, monkeypatch, holder
):
    applied = []
    monkeypatch.setattr(dc, "apply_clean", lambda db, items: applied.append(items) or {})
    claim = {"pull": pull.claim_pull, "backup": backup.claim_backup}[holder]()
    try:
        res = owner_client.post(CLEAN_APPLY, json={"items": []})
    finally:
        claim.release()

    assert res.status_code == 409
    assert EXPECTED[holder] in res.json()["detail"]
    assert applied == []
    # The mirror: nothing held, the same delete runs.
    assert owner_client.post(CLEAN_APPLY, json={"items": []}).status_code == 200
    assert applied == [[]]


def test_clean_apply_is_not_refused_by_a_fill(owner_client, monkeypatch):
    monkeypatch.setattr(dc, "apply_clean", lambda db, items: {})
    claim = claim_pipeline()
    try:
        assert owner_client.post(CLEAN_APPLY, json={"items": []}).status_code == 200
    finally:
        claim.release()


# ------------------------------------------- Calculate All after a Fill


def test_a_fill_of_one_type_ends_with_calculate_all_on_a_worker(
    owner_client, db_session, baseline, fake_calculate, worker_uses_test_session
):
    # No movie needs filling: the Fill logs Success with nothing fetched.
    events = _events(owner_client.post(FILL).text)

    statuses = [e["status"] for e in events]
    assert statuses[-3:] == ["success", "calculating", "calculated"]
    assert events[-1]["message"] == "Full calculation complete."
    assert len(fake_calculate) == 1
    rows = [(r.action_specific, r.type, r.status) for r in _logged(db_session, baseline)]
    assert rows == [
        ("Fill Movie", "Manual", "Success"),
        ("Calculate All", "Auto", "Success"),
    ]
    # The worker let the lock go when the Calculate ended.
    claim_pipeline().release()


def test_a_replace_with_nothing_linked_still_calculates(
    owner_client, db_session, fake_calculate, worker_uses_test_session
):
    events = _events(owner_client.post(REPLACE).text)

    assert [e["status"] for e in events][-3:] == ["success", "calculating", "calculated"]
    assert len(fake_calculate) == 1
    claim_pipeline().release()


def test_the_calculate_after_a_fill_holds_the_lock_until_it_ends(
    owner_client, monkeypatch, worker_uses_test_session
):
    seen = {}

    def run(db, action_type="Manual"):
        with pytest.raises(PipelineAlreadyRunning):
            claim_pipeline()
        seen["held"] = True
        return {"status": "success", "message": "ok"}

    monkeypatch.setattr(calculation, "run_calculate_all", run)

    owner_client.post(FILL)

    assert seen == {"held": True}
    claim_pipeline().release()


def test_a_failed_calculate_after_a_fill_is_reported_and_lets_the_lock_go(
    owner_client, monkeypatch, worker_uses_test_session
):
    def crash(db, action_type="Manual"):
        raise RuntimeError("cast table locked")

    monkeypatch.setattr(calculation, "run_calculate_all", crash)

    events = _events(owner_client.post(FILL).text)

    assert events[-1] == {"status": "calculate_error", "message": "cast table locked"}
    claim_pipeline().release()


# ------------------------------------------------------- the lock's keys


def test_every_lock_key_is_distinct():
    keys = [worker.BACKUP_LOCK_KEY, worker.PULL_LOCK_KEY, worker.PIPELINE_LOCK_KEY]
    assert len(set(keys)) == len(keys)
