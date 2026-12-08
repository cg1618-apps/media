"""
The Control Center's Check & Download Covers: Set All covers every table that
owns a stored image, the download saves each media entry as it is done and
carries on past one that fails, a Book takes Open Library only without a MAL
link, and each of the four buttons writes a Data Control log row.
"""

import uuid

import pytest

import app.models as models
from app.services import calculation
from app.services.integrations.image_manager import cover_key

CHECK = "/api/data-control/calculate/check-cover-image"
SET_ALL = "/api/data-control/calculate/set-cover-image-fields"
DELETE_ORPHANED = "/api/data-control/calculate/delete-orphaned-covers"
DOWNLOAD = "/api/data-control/calculate/download-missing-covers"


def _identity(db_session, **columns):
    character = models.Character(system_id=uuid.uuid4(), name_en="Owner")
    db_session.add(character)
    db_session.flush()
    return models.CharacterIdentity(character_id=character.system_id, **columns)


# (owner_type, build a row with no image, the image column)
ENTITY_ROWS = [
    ("staff", lambda db, sid: models.Person(system_id=sid, name_en="P"), "photo_file"),
    ("character", lambda db, sid: models.Character(system_id=sid, name_en="C"), "photo_file"),
    (
        "character-identity",
        lambda db, sid: _identity(db, system_id=sid, name_en="I"),
        "photo_file",
    ),
    ("publisher", lambda db, sid: models.Publisher(system_id=sid, name_en="Pub"), "logo_file"),
    ("studio", lambda db, sid: models.Studio(system_id=sid, name_en="S"), "logo_file"),
]


@pytest.mark.parametrize(
    "owner,build,column", ENTITY_ROWS, ids=[o for o, _, _ in ENTITY_ROWS]
)
def test_set_all_sets_the_image_field_of_every_entity_kind(
    db_session, monkeypatch, owner, build, column
):
    with_file = build(db_session, uuid.uuid4())
    without_file = build(db_session, uuid.uuid4())
    db_session.add_all([with_file, without_file])
    db_session.flush()
    present = {str(with_file.system_id)}
    monkeypatch.setattr(
        calculation, "cover_image_exists", lambda owner_type, sid: str(sid) in present
    )

    result = calculation.bulk_set_cover_image_fields(db_session)

    assert getattr(with_file, column) == cover_key(owner, str(with_file.system_id))
    # The mirror case: no file, so nothing is set.
    assert getattr(without_file, column) is None
    assert result["updated_count"] == 1


def _comic(db_session, name, comicvine_id=1):
    sid = uuid.uuid4()
    db_session.add(
        models.Comic(
            system_id=sid,
            comic_name_en=name,
            comicvine_id=comicvine_id,
            cover_image_file=cover_key("comic", str(sid)),
        )
    )
    db_session.commit()
    return sid


def test_one_failing_media_entry_is_reported_and_the_others_are_saved(
    db_session, monkeypatch
):
    saved_id = _comic(db_session, "Saved Comic")
    failing_id = _comic(db_session, "Failing Comic")
    monkeypatch.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)

    def fake_download(owner_type, entry):
        if entry.system_id == failing_id:
            entry.cover_image_file = "comic/half-written.jpg"
            raise RuntimeError("source broke")
        entry.cover_image_file = "comic/fresh.jpg"
        return True

    monkeypatch.setattr(calculation, "download_missing_cover", fake_download)

    result = calculation.bulk_download_missing_covers(
        db_session, system_ids=[str(saved_id), str(failing_id)]
    )

    assert result["downloaded"] == 1
    assert result["total"] == 2
    assert [f["name"] for f in result["failed"]] == ["Failing Comic"]
    assert result["failed"][0]["system_id"] == str(failing_id)
    assert "Downloaded 1 of 2 missing cover images." in result["message"]
    assert "Failing Comic" in result["message"]

    db_session.rollback()  # anything not committed is gone
    db_session.expire_all()
    assert db_session.get(models.Comic, saved_id).cover_image_file == "comic/fresh.jpg"
    # The failed media entry is rolled back to what it held before the run.
    assert db_session.get(models.Comic, failing_id).cover_image_file == cover_key(
        "comic", str(failing_id)
    )


def test_the_message_carries_both_skip_counts(db_session, monkeypatch):
    no_source = _comic(db_session, "No Source", comicvine_id=None)
    monkeypatch.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)

    result = calculation.bulk_download_missing_covers(db_session, system_ids=[str(no_source)])

    assert result["skipped_no_source"] == 1
    assert result["skipped_uploads"] == 0
    assert result["failed"] == []
    assert "Downloaded 0 of 1 missing cover images." in result["message"]
    assert "1 skipped (no source)" in result["message"]


def _book(db_session, monkeypatch, **columns):
    sid = uuid.uuid4()
    db_session.add(
        models.Book(
            system_id=sid,
            book_name_en="B",
            cover_image_file=cover_key("book", str(sid)),
            **columns,
        )
    )
    db_session.flush()
    monkeypatch.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)
    monkeypatch.setattr(db_session, "commit", lambda: None)
    return db_session.get(models.Book, sid)


def _open_library_answers(monkeypatch, calls):
    from app.services.domain import covers

    def fetch(work_id, **kw):
        calls.append(work_id)
        return {"work": {}}

    monkeypatch.setattr(covers, "fetch_openlibrary_work", fetch)
    monkeypatch.setattr(
        covers, "map_openlibrary_to_book_data",
        lambda raw: {"cover_image_url": "https://ol.test/1.jpg"},
    )
    monkeypatch.setattr(
        covers, "download_cover_image", lambda url, owner, sid: f"{owner}/{sid}.jpg?{url}"
    )


def test_a_book_with_no_mal_link_takes_the_open_library_cover(db_session, monkeypatch):
    from app.services.domain import covers

    book = _book(db_session, monkeypatch, openlibrary_id="OL1W")
    calls = []
    _open_library_answers(monkeypatch, calls)
    monkeypatch.setattr(
        covers, "fetch_tenrai_manga_novel_data",
        lambda mal_id: pytest.fail("no MAL link, so Tenrai is not asked"),
    )

    result = calculation.bulk_download_missing_covers(db_session, system_ids=[str(book.system_id)])

    assert calls == ["OL1W"]
    assert book.cover_image_file.endswith("https://ol.test/1.jpg")
    assert result["downloaded"] == 1


def test_a_book_with_a_mal_link_does_not_fall_back_to_open_library(db_session, monkeypatch):
    from app.services.domain import covers

    book = _book(
        db_session, monkeypatch,
        mal_link="https://myanimelist.net/manga/1", mal_id=1, openlibrary_id="OL1W",
    )
    calls = []
    _open_library_answers(monkeypatch, calls)
    monkeypatch.setattr(covers, "fetch_tenrai_manga_novel_data", lambda mal_id: {"images": {}})

    calculation.bulk_download_missing_covers(db_session, system_ids=[str(book.system_id)])

    assert calls == []
    assert book.cover_image_file is None


def test_a_book_with_neither_source_is_skipped_as_no_source(db_session, monkeypatch):
    book = _book(db_session, monkeypatch)

    result = calculation.bulk_download_missing_covers(db_session, system_ids=[str(book.system_id)])

    assert result["skipped_no_source"] == 1
    assert result["downloaded"] == 0


# --- Data Control log rows ---------------------------------------------------


def _log(db_session, name):
    db_session.expire_all()
    return (
        db_session.query(models.DataControlLog)
        .filter_by(action_main="Calculate", action_specific=name)
        .one()
    )


@pytest.fixture
def empty_storage(monkeypatch):
    monkeypatch.setattr(calculation, "list_all_cover_images", lambda owner_type=None: [])
    monkeypatch.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)


@pytest.mark.parametrize(
    "method,path,name",
    [
        ("get", CHECK, "Check Cover Images"),
        ("post", SET_ALL, "Set Cover Image Fields"),
        ("delete", DELETE_ORPHANED, "Delete Orphaned Covers"),
        ("post", DOWNLOAD, "Download Missing Covers"),
    ],
)
def test_each_cover_button_writes_a_success_log_row(
    owner_client, db_session, empty_storage, method, path, name
):
    response = getattr(owner_client, method)(path)
    assert response.status_code == 200, response.text
    assert _log(db_session, name).status == "Success"


@pytest.mark.parametrize(
    "method,path,name,target",
    [
        ("get", CHECK, "Check Cover Images", "bulk_check_cover_image"),
        ("post", SET_ALL, "Set Cover Image Fields", "bulk_set_cover_image_fields"),
        ("delete", DELETE_ORPHANED, "Delete Orphaned Covers", "bulk_delete_orphaned_cover_images"),
        ("post", DOWNLOAD, "Download Missing Covers", "bulk_download_missing_covers"),
    ],
)
def test_each_cover_button_logs_a_failure(
    owner_client, db_session, monkeypatch, method, path, name, target
):
    from app.routers import data_control

    def boom(*args, **kwargs):
        raise RuntimeError("storage unreachable")

    monkeypatch.setattr(data_control, target, boom)

    with pytest.raises(RuntimeError):
        getattr(owner_client, method)(path)
    log = _log(db_session, name)
    assert (log.status, log.error_message) == ("Failed", "storage unreachable")


def test_the_download_log_row_counts_the_downloaded_and_the_failed(
    owner_client, db_session, monkeypatch
):
    saved_id = _comic(db_session, "Saved Comic")
    failing_id = _comic(db_session, "Failing Comic")
    monkeypatch.setattr(calculation, "cover_image_exists", lambda owner_type, sid: False)

    def fake_download(owner_type, entry):
        if entry.system_id == failing_id:
            raise RuntimeError("source broke")
        entry.cover_image_file = "comic/fresh.jpg"
        return True

    monkeypatch.setattr(calculation, "download_missing_cover", fake_download)

    response = owner_client.post(
        DOWNLOAD, json={"system_ids": [str(saved_id), str(failing_id)]}
    )
    assert response.status_code == 200, response.text
    log = _log(db_session, "Download Missing Covers")
    assert (log.status, log.rows_updated, log.rows_failed) == ("Partial", 1, 1)
