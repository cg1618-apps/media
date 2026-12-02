"""
Pull is not lenient about names: an entry-tab row whose every name cell is
blank is skipped and reported through the run's warning channel
(unresolved_refs, which turn the tab's audit row Partial and Pull All's
status "warning") - neither inserted nor allowed to blank
the names of an entry already stored under its id.

The mirror rows sit on the same sheet and differ only in carrying a name, so
a skip proves the name rule skipped them and not something else on the row.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.pipelines import pull

HEADERS = [
    "system_id",
    "anime_name_en",
    "anime_name_cn",
    "anime_name_roman",
    "anime_name_jp",
    "anime_name_alt",
]


@pytest.fixture
def sheet(monkeypatch):
    def _install(headers, rows):
        monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: [headers] + rows)

    return _install


def test_a_nameless_new_row_is_skipped_and_reported(db_session, sheet):
    nameless, named = uuid.uuid4(), uuid.uuid4()
    sheet(
        HEADERS,
        [
            [str(nameless), "", "  ", "", "", ""],
            [str(named), "", "", "", "", "Zvornik"],
        ],
    )

    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)

    assert result["rows_skipped"] == 1, result
    assert any(
        str(nameless) in ref and "no name" in ref for ref in result["unresolved_refs"]
    ), result["unresolved_refs"]
    assert db_session.get(models.Anime, nameless) is None
    assert db_session.get(models.Anime, named).anime_name_alt == "Zvornik"


def test_a_nameless_row_does_not_blank_a_stored_entry(db_session, sheet):
    stored = models.Anime(anime_name_en="Kept")
    db_session.add(stored)
    db_session.flush()
    sheet(HEADERS, [[str(stored.system_id), "", "", "", "", ""]])

    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)

    assert len(result["unresolved_refs"]) == 1, result
    db_session.expire_all()
    assert db_session.get(models.Anime, stored.system_id).anime_name_en == "Kept"


def test_a_named_row_updates_a_stored_entry(db_session, sheet):
    """The mirror: the same row with one name renames the stored entry."""
    stored = models.Anime(anime_name_en="Kept")
    db_session.add(stored)
    db_session.flush()
    sheet(HEADERS, [[str(stored.system_id), "", "", "", "", "Renamed"]])

    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)

    assert result["unresolved_refs"] == [], result
    db_session.expire_all()
    row = db_session.get(models.Anime, stored.system_id)
    assert row.anime_name_en is None
    assert row.anime_name_alt == "Renamed"


def test_a_row_carrying_no_name_column_keeps_a_stored_entry_named(db_session, sheet):
    """A narrow tab - no name column at all - updates a stored entry, whose
    names stay as they are, so the result is named and the row is stored."""
    stored = models.Anime(anime_name_en="Kept", season_part="S1")
    db_session.add(stored)
    db_session.flush()
    sheet(["system_id", "season_part"], [[str(stored.system_id), "S2"]])

    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)

    assert result["unresolved_refs"] == [], result
    db_session.expire_all()
    row = db_session.get(models.Anime, stored.system_id)
    assert (row.anime_name_en, row.season_part) == ("Kept", "S2")


def test_a_new_row_carrying_no_name_column_is_skipped(db_session, sheet):
    """The mirror: the same narrow row for an id stored nowhere would be a
    new entry with no name, so it is skipped and reported."""
    new_id = uuid.uuid4()
    sheet(["system_id", "season_part"], [[str(new_id), "S2"]])

    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)

    assert result["rows_skipped"] == 1, result
    assert db_session.get(models.Anime, new_id) is None