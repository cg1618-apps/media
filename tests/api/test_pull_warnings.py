"""
Every row a Pull skips is reported, and a Pull that skipped any is a warning.

A skipped row is lost data on a restore. Most skips already named the row in
unresolved_refs; these four used to be logged on the server and nowhere else:
a uuid no parent tab translates, a franchise or series name that matches
nothing, and a Media Source option this database lacks. Each now counts, so
Pull All and an area Pull answer "warning" rather than "success".

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.pipelines import pull


@pytest.fixture
def sheet(monkeypatch):
    def _install(tabs: dict):
        monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: tabs.get(tab, []))

    return _install


def test_a_uuid_no_parent_tab_translates_is_reported(db_session, sheet):
    ghost = uuid.uuid4()
    sheet({"Person Role": [["person_id", "role", "scope"], [str(ghost), "director", "anime"]]})

    result = pull.execute_pull_specific(db_session, "Person Role", log_action=False)

    assert result["rows_skipped"] == 1
    assert any(str(ghost) in ref and "Person" in ref for ref in result["unresolved_refs"])


def test_an_unknown_franchise_name_is_reported(db_session, sheet):
    """The series restores without a franchise, and the empty link is
    reported; no franchise is created for it."""
    sheet({"Series": [["series_name_en", "franchise_id"], ["Orphan Series", "No Such Franchise"]]})

    result = pull.execute_pull_specific(db_session, "Series", log_action=False)

    assert result["rows_skipped"] == 0
    assert any("No Such Franchise" in ref for ref in result["empty_links"])
    series = db_session.query(models.Series).filter_by(series_name_en="Orphan Series").one()
    assert series.franchise_id is None
    assert db_session.query(models.Franchise).count() == 0


def test_an_unknown_series_name_is_reported(db_session, sheet, sample_franchise):
    sheet({
        "Media": [
            ["system_id", "media_type", "public_id", "display_name", "series_id"],
            [str(uuid.uuid4()), "anime", "9001", "Seriesless", "No Such Series"],
        ]
    })

    result = pull.execute_pull_specific(db_session, "Media", log_action=False)

    assert result["rows_skipped"] == 1
    assert any("No Such Series" in ref for ref in result["unresolved_refs"])


def test_an_unknown_media_source_option_is_reported(db_session, sheet, sample_anime):
    sheet({
        "Media Source": [
            ["media_id", "kind", "bucket", "option_category", "option_value"],
            [str(sample_anime.system_id), "reference", "main", "Platform", "No Such Platform"],
        ]
    })

    result = pull.execute_pull_specific(db_session, "Media Source", log_action=False)

    assert result["rows_skipped"] == 1
    assert any("No Such Platform" in ref for ref in result["unresolved_refs"])


def test_a_pull_all_that_left_a_link_empty_answers_warning(db_session, sheet):
    sheet({"Series": [["series_name_en", "franchise_id"], ["Orphan Series", "No Such Franchise"]]})

    result = pull.execute_pull_all(db_session, may_restore_authz=True)

    assert result["status"] == "warning"
    assert result["message"].startswith("Pull completed with warnings:")
    assert "1 franchise, series or collection link(s) left empty" in result["message"]
    row = (
        db_session.query(models.DataControlLog)
        .filter(models.DataControlLog.action_specific == "Pull All")
        .order_by(models.DataControlLog.id.desc())
        .first()
    )
    assert row.status == "Partial"
    assert "No Such Franchise" in row.error_message


def test_the_tab_row_of_a_tab_that_skipped_a_row_is_partial(db_session, sheet):
    sheet({"Series": [["series_name_en", "franchise_id"], ["Orphan Series", "No Such Franchise"]]})

    pull.execute_pull_specific(db_session, "Series")

    row = (
        db_session.query(models.DataControlLog)
        .filter(models.DataControlLog.action_specific == "Pull Series")
        .order_by(models.DataControlLog.id.desc())
        .first()
    )
    assert row.status == "Partial"


@pytest.mark.parametrize(
    "tab, model", [("Person", "Person"), ("Studio", "Studio"), ("Publisher", "Publisher")]
)
def test_an_unknown_content_rating_restores_as_unrestricted_and_is_named(
    db_session, sheet, tab, model
):
    sheet({
        tab: [
            ["system_id", "name_en", "content_rating"],
            [str(uuid.uuid4()), "Rated Oddly", "adult"],
            [str(uuid.uuid4()), "Rated Fine", "borderline"],
            [str(uuid.uuid4()), "Unrated", ""],
        ]
    })

    result = pull.execute_pull_specific(db_session, tab, log_action=False)

    ratings = {
        r.name_en: r.content_rating for r in db_session.query(getattr(models, model))
    }
    assert ratings == {
        "Rated Oddly": "unrestricted",
        "Rated Fine": "borderline",
        "Unrated": "normal",
    }
    # Only the unknown one is named: the tab, the sheet row, the record.
    assert result["unknown_content_ratings"] == [
        f"{tab}: row 2 (Rated Oddly) - content rating 'adult' is not normal, "
        "borderline or unrestricted; restored as unrestricted"
    ]


def test_a_pull_all_names_an_unknown_content_rating_in_its_details(db_session, sheet):
    sheet({"Person": [["system_id", "name_en", "content_rating"], [str(uuid.uuid4()), "P", "adult"]]})

    result = pull.execute_pull_all(db_session, may_restore_authz=True)

    assert result["status"] == "warning"
    assert "1 content rating(s) not on their list restored as unrestricted" in result["message"]
    assert len(result["unknown_content_ratings"]) == 1
    row = (
        db_session.query(models.DataControlLog)
        .filter(models.DataControlLog.action_specific == "Pull All")
        .order_by(models.DataControlLog.id.desc())
        .first()
    )
    assert "Person: row 2 (P)" in row.error_message
