"""
The Control Center's count checks:

- Progress Above Total (`/check/progress-above-total`): every account's list
  rows above the total they display, by the rule a write is refused by
  (app/services/domain/count_limits.py);
- Book Totals and Unit Rows (`/check/book-totals`): every book with more arc
  rows than its arc total, or whose arc rows' chapter counts add up to more
  than its chapter total. Fewer rows than the total is not listed.

Each is read-only, logs nothing, is gated on manage.pipelines and leaves out
a gated media entry for a session that cannot see it. Both are Calculate All
steps, report only: step 7 and step 9.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import json
import uuid

import pytest

from app import models
from app.services import calculation
from tests.api.conftest import role_id_for

ABOVE = "/api/data-control/check/progress-above-total"
BOOKS = "/api/data-control/check/book-totals"


def _ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


def _member(db_session, name):
    user = models.User(
        id=uuid.uuid4(), username=name, hashed_password="x",
        role_id=role_id_for(db_session, "user"),
    )
    db_session.add(user)
    db_session.flush()
    return user


def _row(db_session, user, entry, **fields):
    db_session.add(models.UserMediaList(
        system_id=uuid.uuid4(), user_id=user.id, media_id=entry.system_id, **fields
    ))
    db_session.flush()


def _entry(db_session, model, franchise, **fields):
    entry = model(system_id=uuid.uuid4(), franchise_id=franchise.system_id, **fields)
    db_session.add(entry)
    db_session.flush()
    return entry


# ---------------------------------------------------------------------------
# Progress above total
# ---------------------------------------------------------------------------


@pytest.fixture
def overrun(db_session, owner_user, sample_franchise):
    """One anime with a row above its total (another account's) and one at
    it (the owner's, the mirror); an h-comic with a row above; a book whose
    TW row is above its TW total but not its original one."""
    other = _member(db_session, "zz-reader")
    anime = _entry(db_session, models.Anime, sample_franchise,
                   anime_name_en="Overrun Anime", ep_total=12)
    _row(db_session, other, anime, status="Watching", ep_fin=15)
    _row(db_session, owner_user, anime, status="Completed", ep_fin=12)
    h_comic = _entry(db_session, models.HComic, sample_franchise,
                     h_comic_name_cn="Overrun H-Comic", region="KR", ch_total=10)
    _row(db_session, owner_user, h_comic, status="Reading", ch_fin=11)
    book = _entry(db_session, models.Book, sample_franchise, book_name_cn="Overrun Book",
                  type="其他", vol_total_original=20, vol_total_tw=12)
    _row(db_session, owner_user, book, status="Active Reading",
         vol_fin=15, progress_display="vol_tw")
    return {"anime": anime, "h-comic": h_comic, "book": book, "other": other}


def test_lists_every_accounts_rows_above_their_total(owner_client, overrun):
    body = _ok(owner_client.get(ABOVE))
    by_entry = {(r["system_id"], r["username"]): r for r in body["rows"]}
    anime = by_entry[(str(overrun["anime"].system_id), "zz-reader")]
    assert anime["media_type"] == "anime"
    assert anime["label"] == "Episodes watched"
    assert (anime["value"], anime["total"]) == (15, 12)
    assert anime["message"] == "Episodes watched (15) is above the episode total (12)."
    # The owner's own row sits at the total: the mirror, not listed.
    assert (str(overrun["anime"].system_id), "aaa_testowner") not in by_entry
    book = by_entry[(str(overrun["book"].system_id), "aaa_testowner")]
    assert book["total_label"] == "the TW volume total"
    assert body["count"] == len(body["rows"]) == 3


def test_a_blank_total_is_not_listed(owner_client, db_session, owner_user, sample_franchise):
    anime = _entry(db_session, models.Anime, sample_franchise,
                   anime_name_en="Open Ended", ep_total=None)
    _row(db_session, owner_user, anime, status="Watching", ep_fin=500)
    assert _ok(owner_client.get(ABOVE))["count"] == 0


def test_hides_a_gated_row_from_a_mode_that_cannot_see_the_type(mode_client, overrun):
    listed = {r["media_type"] for r in _ok(mode_client("borderline").get(ABOVE))["rows"]}
    assert "h-comic" not in listed
    assert "anime" in listed


def test_shows_the_gated_row_to_a_mode_that_can(mode_client, overrun):
    listed = {r["media_type"] for r in _ok(mode_client("unrestricted").get(ABOVE))["rows"]}
    assert "h-comic" in listed


# ---------------------------------------------------------------------------
# Book totals and unit rows
# ---------------------------------------------------------------------------


def _book(db_session, franchise, name, arcs, **fields):
    book = _entry(db_session, models.Book, franchise, book_name_cn=name,
                  type="網路小說", **fields)
    for i, count in enumerate(arcs):
        db_session.add(models.BookUnit(
            system_id=uuid.uuid4(), book_id=book.system_id, unit_kind="arc",
            position=float(i + 1), ch_count=count,
        ))
    db_session.flush()
    return book


@pytest.fixture
def books(db_session, sample_franchise):
    return {
        "too_many_arcs": _book(db_session, sample_franchise, "Too Many Arcs",
                               (10, 10, 10), arc_total=2),
        "too_many_chapters": _book(db_session, sample_franchise, "Too Many Chapters",
                                   (10, 20), ch_total=25),
        # Mirrors: fewer rows than the totals, and totals left blank.
        "fewer_rows": _book(db_session, sample_franchise, "Fewer Rows",
                            (10,), arc_total=5, ch_total=100),
        "blank_totals": _book(db_session, sample_franchise, "Blank Totals", (10, 20)),
    }


def test_lists_books_whose_rows_pass_their_totals(owner_client, books):
    body = _ok(owner_client.get(BOOKS))
    listed = {r["system_id"]: r for r in body["books"]}
    assert set(listed) == {
        str(books["too_many_arcs"].system_id),
        str(books["too_many_chapters"].system_id),
    }
    arcs = listed[str(books["too_many_arcs"].system_id)]
    assert (arcs["arc_rows"], arcs["arc_total"], arcs["arcs_over"]) == (3, 2, True)
    assert arcs["chapters_over"] is False
    chapters = listed[str(books["too_many_chapters"].system_id)]
    assert (chapters["ch_sum"], chapters["ch_total"], chapters["chapters_over"]) == (30, 25, True)
    assert body["count"] == 2


def test_lists_books_holding_unit_rows_of_a_kind_their_type_does_not_take(
    owner_client, db_session, sample_franchise
):
    """A 輕小說 takes volumes only, so its arc row is listed; the 網路小說
    beside it holds only arcs, which it takes, and is the mirror."""
    light = _book(db_session, sample_franchise, "Light With Arc", (10,))
    light.type = "輕小說"
    db_session.add(models.BookUnit(
        system_id=uuid.uuid4(), book_id=light.system_id, unit_kind="volume", position=2.0,
    ))
    web = _book(db_session, sample_franchise, "Web With Arcs", (10, 10))
    db_session.flush()

    listed = {r["system_id"]: r for r in _ok(owner_client.get(BOOKS))["books"]}

    assert str(web.system_id) not in listed
    row = listed[str(light.system_id)]
    assert row["wrong_kinds"] == ["arc"]
    assert (row["arcs_over"], row["chapters_over"]) == (False, False)


# ---------------------------------------------------------------------------
# Both checks
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("route", [ABOVE, BOOKS])
def test_writes_no_log_row(owner_client, db_session, route):
    before = db_session.query(models.DataControlLog).count()
    _ok(owner_client.get(route))
    assert db_session.query(models.DataControlLog).count() == before


@pytest.mark.parametrize("route", [ABOVE, BOOKS])
def test_needs_manage_pipelines(user_client, owner_client, route):
    assert user_client.get(route).status_code in (401, 403)
    assert owner_client.get(route).status_code == 200


def test_calculate_all_reports_both(owner_client, overrun, books):
    body = owner_client.post("/api/data-control/calculate/all").json()
    assert body["progress_above_total"] == 3
    assert body["book_totals_over"] == 2
    assert "3 list rows above their total - see Progress Above Total." in body["message"]
    assert "2 books whose unit rows pass their totals - see Book Totals and Unit Rows." in body["message"]


def test_calculate_all_says_nothing_when_both_are_clear(owner_client):
    body = owner_client.post("/api/data-control/calculate/all").json()
    assert body["progress_above_total"] == 0
    assert body["book_totals_over"] == 0
    assert "above their total" not in body["message"]
    assert "unit rows" not in body["message"]


def test_calculate_all_logs_both_as_steps(db_session, overrun, books, monkeypatch):
    """Steps 7 and 9 each log a row of their own, with their count."""
    for name in ("run_post_processing", "run_derive_ep_previous", "run_sync_cast"):
        monkeypatch.setattr(calculation, name, lambda db: {"counts": {}})
    monkeypatch.setattr(calculation, "run_seed_sequel_relations", lambda db: {
        "relations_created": 0, "franchises_seeded": 0, "groups_skipped_tied": 0,
    })
    monkeypatch.setattr(calculation, "run_sync_types", lambda db: {"owner_missing": 0})
    monkeypatch.setattr(calculation, "run_sync_character_display_names",
                        lambda db: {"counts": {}})
    monkeypatch.setattr(calculation, "bulk_check_cover_image",
                        lambda db: {"missing_count": 0, "should_use_count": 0})
    calculation.run_calculate_all(db_session)
    logged = db_session.query(models.DataControlLog).filter(
        models.DataControlLog.action_specific.in_(
            ["Progress Above Total", "Book Totals and Unit Rows"]
        )
    ).all()
    details = {r.action_specific: json.loads(r.details_json) for r in logged}
    assert details == {
        "Progress Above Total": {"progress_above_total": 3},
        "Book Totals and Unit Rows": {"book_totals_over": 2},
    }
