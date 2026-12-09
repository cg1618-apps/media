"""
Check & Download Covers -> Download Selected / Download All re-runs the type's
Fill for each media entry (D2): the cover field is cleared and the same
per-entry fetch Fill uses runs, so it also fills any other blank field, under
Fill's rules - a Does not exist mark is never written, and a used-up rate
limit stops the run rather than waiting it out.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import dataclasses
import uuid

import app.models as models
from app.services import calculation
from app.services.domain.completeness import DOES_NOT_EXIST
from app.services.integrations.image_manager import cover_key
from app.services.pipelines import specs
from app.services.pipelines.specs import PIPELINES


def _comic(db_session, name, **columns):
    sid = uuid.uuid4()
    db_session.add(
        models.Comic(
            system_id=sid, comic_name_en=name, comicvine_id=1,
            cover_image_file=cover_key("comic", str(sid)), **columns,
        )
    )
    db_session.flush()
    return db_session.get(models.Comic, sid)


def _fill_with(monkeypatch, fill, budget=None):
    """Comic's Fill swapped for `fill`, the cover file reported missing, and
    the per-entry commit kept inside the test's transaction."""
    spec = dataclasses.replace(PIPELINES["comic"], fill=fill, budget=budget)
    monkeypatch.setitem(PIPELINES, "comic", spec)
    monkeypatch.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)


def _writes_cover_and_total(seen):
    def fill(db, entry):
        seen.append(entry.cover_image_file)
        entry.cover_image_file = f"comic/{entry.system_id}.jpg"
        entry.issue_total = 12

    return fill


def test_download_runs_the_types_fill_on_a_cleared_cover(db_session, monkeypatch):
    comic = _comic(db_session, "Saga")
    seen = []
    _fill_with(monkeypatch, _writes_cover_and_total(seen))

    result = calculation.bulk_download_missing_covers(db_session, [str(comic.system_id)])

    assert seen == [None]  # the cover was cleared before Fill ran
    assert comic.cover_image_file == f"comic/{comic.system_id}.jpg"
    assert comic.issue_total == 12  # Fill fills the other blank fields too
    assert result["downloaded"] == 1
    assert "Downloaded 1 of 1 missing cover images." in result["message"]


def test_download_never_writes_a_field_marked_does_not_exist(db_session, monkeypatch):
    """The mirror: the same Fill, with issue_total marked."""
    comic = _comic(db_session, "Saga", field_marks={"issue_total": DOES_NOT_EXIST})
    _fill_with(monkeypatch, _writes_cover_and_total([]))

    calculation.bulk_download_missing_covers(db_session, [str(comic.system_id)])

    assert comic.issue_total is None
    assert comic.cover_image_file == f"comic/{comic.system_id}.jpg"


def test_a_used_up_rate_limit_stops_the_download_and_names_the_rest(
    db_session, monkeypatch
):
    first = _comic(db_session, "Alpha")
    second = _comic(db_session, "Beta")
    seen = []
    _fill_with(monkeypatch, _writes_cover_and_total(seen), budget=lambda: False)

    result = calculation.bulk_download_missing_covers(
        db_session, [str(first.system_id), str(second.system_id)]
    )

    assert seen == []
    assert sorted(result["skipped_rate_limit"]) == ["Alpha", "Beta"]
    assert result["downloaded"] == 0
    assert "2 skipped - the source's rate limit is used up" in result["message"]


def test_a_fill_reporting_a_failure_is_named_as_failed(db_session, monkeypatch):
    from app.services.fetch_report import fetch_failed

    comic = _comic(db_session, "Broken")

    def fill(db, entry):
        fetch_failed("Comic Vine", "timeout")

    _fill_with(monkeypatch, fill)

    result = calculation.bulk_download_missing_covers(db_session, [str(comic.system_id)])

    assert [f["name"] for f in result["failed"]] == ["Broken"]
    assert result["downloaded"] == 0


def test_a_book_with_no_mal_link_runs_the_open_library_fill(db_session, monkeypatch):
    sid = uuid.uuid4()
    db_session.add(models.Book(
        system_id=sid, book_name_en="B", openlibrary_id="OL1W",
        cover_image_file=cover_key("book", str(sid)),
    ))
    db_session.flush()
    monkeypatch.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)
    calls = []

    def open_library(entry, db):
        calls.append("openlibrary")
        entry.cover_image_file = f"book/{entry.system_id}.jpg"

    monkeypatch.setattr(specs, "autofill_book_from_openlibrary", open_library)
    monkeypatch.setattr(
        specs, "autofill_book_from_mal", lambda *a, **k: calls.append("mal"),
    )

    result = calculation.bulk_download_missing_covers(db_session, [str(sid)])

    assert calls == ["openlibrary"]
    assert result["downloaded"] == 1


def test_an_anime_of_another_airing_type_is_skipped_as_no_source(db_session, monkeypatch):
    """D2's table: Anime outside TV, Movie, ONA, OVA, Special is not fetched."""
    sid = uuid.uuid4()
    db_session.add(models.Anime(
        system_id=sid, anime_name_en="A", mal_id=1, airing_type="Music",
        cover_image_file=cover_key("anime", str(sid)),
    ))
    db_session.flush()
    monkeypatch.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)
    monkeypatch.setitem(PIPELINES, "anime", dataclasses.replace(
        PIPELINES["anime"], fill=lambda db, e: (_ for _ in ()).throw(AssertionError("fetched")),
    ))

    result = calculation.bulk_download_missing_covers(db_session, [str(sid)])

    assert result["skipped_no_source"] == 1
    assert result["failed"] == []


def test_a_rate_limited_download_logs_partial(owner_client, db_session, monkeypatch):
    comic = _comic(db_session, "Gamma")
    db_session.commit()
    _fill_with(monkeypatch, _writes_cover_and_total([]), budget=lambda: False)

    response = owner_client.post(
        "/api/data-control/calculate/download-missing-covers",
        json={"system_ids": [str(comic.system_id)]},
    )
    assert response.status_code == 200, response.text

    db_session.expire_all()
    row = (
        db_session.query(models.DataControlLog)
        .filter_by(action_specific="Download Missing Covers")
        .one()
    )
    assert row.status == "Partial"
    assert '"skipped_rate_limit": ["Gamma"]' in row.details_json
