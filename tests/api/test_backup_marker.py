"""
Backup leaves a marker of its own, deletes the tabs it does not write, and
skips (rather than aborts on) an empty table over a populated tab.

The "Backup Info" tab is written first with "started at" and again last with
"completed at", so a sheet whose last Backup died halfway can be told apart
from a whole one - and Pull refuses the first. A sheet with no marker at all
predates it and is pulled with a warning.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import pytest

from app import models
from app.models.system import DataControlLog
from app.services.integrations.sheets import BACKUP_INFO_TAB, WouldBlankTab
from app.services.pipelines import backup, pull
from app.services.pipelines.marker import marker_matrix, read_marker
from app.services.pipelines.tabs import TAB_NAMES


@pytest.fixture
def writes(monkeypatch):
    """Every bulk_overwrite_sheet call, in order, as (tab, matrix)."""
    calls: list[tuple[str, list]] = []

    def _write(tab_name, matrix):
        calls.append((tab_name, [list(row) for row in matrix]))
        return True

    monkeypatch.setattr(backup, "bulk_overwrite_sheet", _write)
    return calls


@pytest.fixture
def an_entry(db_session):
    entry = models.Anime(anime_name_cn="標記")
    db_session.add(entry)
    db_session.commit()
    return entry


def _last_log(db, action_main):
    return (
        db.query(DataControlLog)
        .filter(DataControlLog.action_main == action_main)
        .order_by(DataControlLog.id.desc())
        .first()
    )


# ---------------------------------------------------------------------------
# Backup writes the marker
# ---------------------------------------------------------------------------


def test_backup_writes_started_first_and_completed_last(db_session, writes, an_entry):
    backup.execute_backup(db_session)

    tabs = [tab for tab, _ in writes]
    assert tabs[0] == BACKUP_INFO_TAB
    assert tabs[-1] == BACKUP_INFO_TAB
    assert tabs[1:-1] == TAB_NAMES

    first = read_marker(writes[0][1])
    assert first.started_at
    assert first.completed_at is None

    last = read_marker(writes[-1][1])
    assert last.started_at == first.started_at
    assert last.completed_at
    assert last.skipped_tabs == 0


def test_backup_deletes_every_tab_it_does_not_write(
    db_session, writes, an_entry, monkeypatch
):
    kept: list = []
    monkeypatch.setattr(
        backup, "delete_unlisted_tabs",
        lambda keep: kept.append((len(writes), set(keep))) or ["Novel"],
    )

    backup.execute_backup(db_session)

    (writes_before_delete, keep), = kept
    assert keep == set(TAB_NAMES) | {BACKUP_INFO_TAB}
    # After every tab is written and before the marker says completed.
    assert writes_before_delete == len(writes) - 1


# ---------------------------------------------------------------------------
# An empty table over a populated tab is skipped, not fatal
# ---------------------------------------------------------------------------


def test_an_empty_table_over_a_populated_tab_is_skipped_and_the_rest_backed_up(
    db_session, writes, an_entry, monkeypatch
):
    def _write(tab_name, matrix):
        if tab_name == "Seasonal" and len(matrix) < 2:
            raise WouldBlankTab("Refusing to blank tab 'Seasonal'")
        writes.append((tab_name, matrix))
        return True

    monkeypatch.setattr(backup, "bulk_overwrite_sheet", _write)

    result = backup.execute_backup(db_session)

    assert result["status"] == "warning"
    assert result["skipped_tabs"] == ["Seasonal"]
    assert "Seasonal" in result["message"]
    written = [tab for tab, _ in writes]
    assert "Seasonal" not in written
    assert "Media" in written and written[-1] == BACKUP_INFO_TAB
    marker = read_marker(writes[-1][1])
    assert marker.completed_at
    assert marker.skipped_tabs == 1
    assert _last_log(db_session, "Backup").status == "Partial"


def test_a_backup_with_nothing_skipped_is_a_success(db_session, writes, an_entry):
    result = backup.execute_backup(db_session)

    assert result["status"] == "success"
    assert result["skipped_tabs"] == []
    assert _last_log(db_session, "Backup").status == "Success"


def test_an_empty_media_table_refuses_the_whole_backup(db_session, writes):
    """The wrong-database guard: nothing is written, not even the marker."""
    assert db_session.query(models.Media).count() == 0

    with pytest.raises(backup.EmptyDatabase) as exc:
        backup.execute_backup(db_session)

    assert "Media" in str(exc.value)
    assert writes == []
    assert _last_log(db_session, "Backup").status == "Failed"


# ---------------------------------------------------------------------------
# Pull reads the marker
# ---------------------------------------------------------------------------


def test_pull_all_refuses_a_sheet_whose_last_backup_did_not_complete(
    db_session, monkeypatch
):
    monkeypatch.setattr(
        pull, "read_backup_info",
        lambda: marker_matrix(started_at="2026-12-01T03:00:00"),
    )
    read: list = []
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: read.append(tab) or [])

    with pytest.raises(pull.IncompleteBackup) as exc:
        pull.execute_pull_all(db_session, may_restore_authz=True)

    assert "2026-12-01T03:00:00" in str(exc.value)
    assert "did not complete" in str(exc.value)
    assert read == []
    assert _last_log(db_session, "Pull").status == "Failed"


def test_pull_all_of_a_sheet_with_no_marker_warns(db_session, monkeypatch):
    monkeypatch.setattr(pull, "read_backup_info", lambda: None)
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: [])

    result = pull.execute_pull_all(db_session, may_restore_authz=True)

    assert result["status"] == "warning"
    assert any(BACKUP_INFO_TAB in w for w in result["warnings"])
    assert _last_log(db_session, "Pull").status == "Partial"


def test_pull_all_of_a_completed_backup_is_a_success(db_session, monkeypatch):
    monkeypatch.setattr(
        pull, "read_backup_info",
        lambda: marker_matrix(
            started_at="2026-12-01T03:00:00", completed_at="2026-12-01T03:05:00"
        ),
    )
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: [])

    result = pull.execute_pull_all(db_session, may_restore_authz=True)

    assert result["status"] == "success"
    assert result["warnings"] == []
    assert _last_log(db_session, "Pull").status == "Success"
