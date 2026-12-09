"""
Calculate & Review (D3): POST /api/data-control/calculate/review runs Calculate
All's work steps, then counts every Calculate & Fix run and check list-only;
GET /api/data-control/check/review-counts counts again without the steps.

The counts hide what each pop-up hides: a gated row is left out for a session
that cannot see its type. Clean Orphans whose sheet cannot be read is
"unreadable", the rest of the summary unaffected.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import json
import uuid

import pytest

from app import models
from app.services import calculation, review_summary
from app.services.domain.completeness import LIST_TIERS
from app.services.integrations.image_manager import cover_key
from app.services.pipelines import clean
from app.services.pipelines.worker import claim_pipeline

REVIEW = "/api/data-control/calculate/review"
COUNTS = "/api/data-control/check/review-counts"
CALCULATE = "/api/data-control/calculate/all"

STEPS = ["Ids Read from Links", "Post-processing", "Seed Sequel Relations", "Sync"]


@pytest.fixture
def quiet(monkeypatch):
    """Calculate All's steps minus walking every table, storage with no
    files, and a sheet that names every local row."""
    monkeypatch.setattr(
        calculation, "run_read_ids_from_links", lambda db: {"counts": {"anime": 0}}
    )
    monkeypatch.setattr(calculation, "run_post_processing", lambda db: None)
    monkeypatch.setattr(calculation, "run_derive_ep_previous", lambda db: None)
    monkeypatch.setattr(
        calculation, "run_seed_sequel_relations",
        lambda db: {"relations_created": 0, "franchises_seeded": 0, "groups_skipped_tied": 0},
    )
    monkeypatch.setattr(calculation, "run_sync", lambda db: {
        "owner_missing": 0, "cast": {}, "display_names": {},
    })
    monkeypatch.setattr(calculation, "list_all_cover_images", lambda: [])
    monkeypatch.setattr(
        clean, "count_orphans", lambda db, viewer=None: {"status": "ok", "count": 0}
    )
    return monkeypatch


def _run_rows(db, name):
    return (
        db.query(models.DataControlLog)
        .filter(models.DataControlLog.action_specific == name)
        .all()
    )


def _uncast_character(db):
    character = models.Character(system_id=uuid.uuid4(), name_en="Nobody")
    db.add(character)
    db.flush()
    return character


def test_review_runs_the_work_steps_then_counts_every_logic(
    owner_client, db_session, quiet
):
    _uncast_character(db_session)

    res = owner_client.post(REVIEW)

    assert res.status_code == 200, res.text
    counts = res.json()["counts"]
    assert list(counts) == list(review_summary.REVIEW_LOGICS)
    assert counts["uncast_characters"] == {"count": 1}
    assert list(counts["data_completeness"]) == list(LIST_TIERS)
    assert set(counts["covers"]) == {"missing", "not_linked", "orphaned"}
    assert set(counts["without_known_total"]) == {"finished", "not_finished"}
    assert set(counts["mal_names_not_matched"]) == {"none_found", "several_found"}
    assert set(counts["alone_groups"]) == {"franchise", "series", "collection"}
    claim_pipeline().release()


def test_review_logs_one_run_with_the_steps_under_it_and_the_counts_in_details(
    owner_client, db_session, quiet
):
    _uncast_character(db_session)

    owner_client.post(REVIEW)

    (run,) = _run_rows(db_session, "Calculate & Review")
    assert run.status == "Success" and run.parent_id is None
    children = (
        db_session.query(models.DataControlLog)
        .filter(models.DataControlLog.parent_id == run.id)
        .order_by(models.DataControlLog.id)
        .all()
    )
    assert [c.action_specific for c in children] == STEPS
    assert json.loads(run.details_json)["uncast_characters"] == {"count": 1}
    # Calculate & Review is not a Calculate All run.
    assert _run_rows(db_session, "Calculate All") == []


def test_review_removes_sets_and_marks_nothing(owner_client, db_session, quiet):
    character = _uncast_character(db_session)

    owner_client.post(REVIEW)

    assert db_session.get(models.Character, character.system_id) is not None


def test_review_is_refused_while_a_pipeline_runs(owner_client, db_session, quiet):
    claim = claim_pipeline()
    try:
        res = owner_client.post(REVIEW)
    finally:
        claim.release()

    assert res.status_code == 409
    assert "already running" in res.json()["detail"]
    assert _run_rows(db_session, "Calculate & Review") == []
    # The mirror: nothing held, the same request runs.
    assert owner_client.post(REVIEW).status_code == 200
    claim_pipeline().release()


def test_review_holds_the_pipeline_lock_while_it_runs(owner_client, quiet):
    seen = {}

    def counts(db, viewer, logics=None):
        with pytest.raises(Exception, match="already running"):
            claim_pipeline()
        seen["held"] = True
        return {}

    quiet.setattr(review_summary, "review_counts", counts)

    assert owner_client.post(REVIEW).status_code == 200
    assert seen == {"held": True}
    claim_pipeline().release()


@pytest.mark.parametrize("path, run", [(CALCULATE, "Calculate All"), (REVIEW, "Calculate & Review")])
def test_a_failed_step_answers_with_the_step_and_its_error(
    owner_client, db_session, quiet, path, run
):
    def crash(db):
        raise RuntimeError("cast table locked")

    quiet.setattr(calculation, "run_seed_sequel_relations", crash)

    res = owner_client.post(path)

    assert res.status_code == 500
    assert res.json()["detail"] == "Seed Sequel Relations: cast table locked"
    (logged,) = _run_rows(db_session, run)
    assert logged.status == "Failed"
    assert logged.error_message == "Seed Sequel Relations: cast table locked"
    claim_pipeline().release()


def test_an_unreadable_sheet_is_reported_and_the_rest_is_counted(
    owner_client, db_session, quiet
):
    quiet.setattr(
        clean, "count_orphans",
        lambda db, viewer=None: {"status": "aborted", "message": "Could not read 'Media'"},
    )
    _uncast_character(db_session)

    counts = owner_client.post(REVIEW).json()["counts"]

    assert counts["clean_orphans"] == {"unreadable": "Could not read 'Media'"}
    assert counts["uncast_characters"] == {"count": 1}
    claim_pipeline().release()


def test_a_logic_that_fails_is_reported_and_the_run_is_partial(
    owner_client, db_session, quiet
):
    def broken(db, viewer):
        raise RuntimeError("no such table")

    quiet.setitem(review_summary.REVIEW_LOGICS, "book_totals", broken)

    counts = owner_client.post(REVIEW).json()["counts"]

    assert counts["book_totals"] == {"error": "no such table"}
    assert "count" in counts["sequels_not_linked"]
    (run,) = _run_rows(db_session, "Calculate & Review")
    assert run.status == "Partial" and run.rows_failed == 1
    claim_pipeline().release()


def test_review_counts_counts_again_without_the_steps(owner_client, db_session, quiet):
    _uncast_character(db_session)

    res = owner_client.get(COUNTS, params={"logic": ["uncast_characters", "duplicates"]})

    assert res.status_code == 200
    assert set(res.json()) == {"uncast_characters", "duplicates"}
    assert res.json()["uncast_characters"] == {"count": 1}
    assert db_session.query(models.DataControlLog).count() == 0


def test_review_counts_refuses_an_unknown_logic(owner_client, quiet):
    assert owner_client.get(COUNTS, params={"logic": "nonsense"}).status_code == 422


def test_review_needs_manage_pipelines(user_client):
    assert user_client.post(REVIEW).status_code in (401, 403)
    assert user_client.get(COUNTS).status_code in (401, 403)


# ------------------------------------------------- gated rows left out


def _h_comic_with_a_missing_cover(owner_client, db_session, franchise_for):
    """An h-comic whose create stamped its gated label - so a mode without
    it has something to refuse - with a cover recorded and no file."""
    h_comic = owner_client.post(
        "/api/h-comic/", json={"h_comic_name_cn": "Gated Cover", "region": "JP", "franchise_id": str(franchise_for("h-comic").system_id)}
    ).json()
    media = db_session.get(models.Media, uuid.UUID(h_comic["system_id"]))
    media.cover_image_file = cover_key("h-comic", h_comic["system_id"])
    db_session.flush()
    return h_comic


def test_the_cover_check_leaves_out_a_gated_missing_cover(
    owner_client, mode_client, db_session, quiet, franchise_for
):
    """Borderline cannot see H-Comic; Unrestricted is the mirror."""
    h_comic = _h_comic_with_a_missing_cover(owner_client, db_session, franchise_for)
    quiet.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)

    def missing(client):
        body = client.get("/api/data-control/calculate/check-cover-image").json()
        return {m["system_id"] for m in body["missing"]}

    assert h_comic["system_id"] not in missing(mode_client("borderline"))
    assert h_comic["system_id"] in missing(mode_client("unrestricted"))


def test_the_cover_count_leaves_out_a_gated_missing_cover(
    owner_client, mode_client, db_session, quiet, franchise_for
):
    _h_comic_with_a_missing_cover(owner_client, db_session, franchise_for)
    quiet.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)

    def counted(client):
        return client.get(COUNTS, params={"logic": "covers"}).json()["covers"]["missing"]

    assert counted(mode_client("borderline")) == 0
    assert counted(mode_client("unrestricted")) == 1


def test_a_not_linked_gated_cover_is_left_out(
    owner_client, mode_client, db_session, quiet, franchise_for
):
    """A stored file a gated media entry owns but has not recorded."""
    h_comic = owner_client.post(
        "/api/h-comic/", json={"h_comic_name_cn": "Unlinked", "region": "JP", "franchise_id": str(franchise_for("h-comic").system_id)}
    ).json()
    key = cover_key("h-comic", h_comic["system_id"])
    quiet.setattr(calculation, "list_all_cover_images", lambda: [key])

    def not_linked(client):
        body = client.get("/api/data-control/calculate/check-cover-image").json()
        return {m["system_id"] for m in body["should_use"]}

    assert h_comic["system_id"] not in not_linked(mode_client("borderline"))
    assert h_comic["system_id"] in not_linked(mode_client("unrestricted"))
