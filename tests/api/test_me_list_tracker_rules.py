"""
PUT /api/me/list keeps the tracker's rules, which the SPA's status button and
progress steppers rely on.

A write carrying the progress counter up to its total finishes the caller's
row, and a status moving into Completed stamps completed_at - for the
caller's own row only: finishing the work's catalogue half (airing status,
serialization status) is a catalogue edit and stays behind manage.catalog.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.rbac.permissions import PERM_SELF_LIST
from app.services.rbac.seed import default_guest_permissions
from tests.api.conftest import make_viewer


@pytest.fixture
def twelve_episodes(db_session, sample_franchise):
    entry = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        anime_name_en="Tracker Rules Anime",
        airing_type="TV",
        airing_status="Currently Airing",
        ep_total=12,
    )
    db_session.add(entry)
    db_session.flush()
    return entry


@pytest.fixture
def member(db_session, client):
    return make_viewer(
        db_session, client, "tracker-member", default_guest_permissions() | {PERM_SELF_LIST}
    )


def _row(db_session, username, entry):
    user = db_session.query(models.User).filter_by(username=username).one()
    db_session.expire_all()
    return (
        db_session.query(models.UserMediaList)
        .filter_by(user_id=user.id, media_id=entry.system_id)
        .one_or_none()
    )


def _put(client, entry, **payload):
    response = client.put(f"/api/me/list/{entry.system_id}", json=payload)
    assert response.status_code == 200, response.text
    return response.json()


def test_reaching_the_total_finishes_the_callers_row(
    db_session, client, member, twelve_episodes
):
    _put(client, twelve_episodes, watching_status="Active Watching", ep_fin=11)
    body = _put(client, twelve_episodes, ep_fin=12)
    assert body["watching_status"] == "Completed"
    row = _row(db_session, "tracker-member", twelve_episodes)
    assert row.status == "Completed"
    assert row.completed_at is not None


def test_below_the_total_nothing_finishes(db_session, client, member, twelve_episodes):
    """Mirror of the above: the same row, one episode short."""
    body = _put(client, twelve_episodes, watching_status="Active Watching", ep_fin=11)
    assert body["watching_status"] == "Active Watching"
    assert _row(db_session, "tracker-member", twelve_episodes).completed_at is None


def test_a_status_in_the_payload_wins_over_the_total(
    client, member, twelve_episodes
):
    _put(client, twelve_episodes, watching_status="Active Watching", ep_fin=11)
    body = _put(client, twelve_episodes, watching_status="Dropped", ep_fin=12)
    assert body["watching_status"] == "Dropped"


def test_the_catalogue_half_is_untouched(db_session, client, member, twelve_episodes):
    _put(client, twelve_episodes, watching_status="Active Watching", ep_fin=12 - 1)
    _put(client, twelve_episodes, ep_fin=12)
    db_session.expire_all()
    assert db_session.get(models.Anime, twelve_episodes.system_id).airing_status == (
        "Currently Airing"
    )


def test_setting_completed_stamps_completed_at(
    db_session, client, member, twelve_episodes
):
    _put(client, twelve_episodes, watching_status="Completed")
    assert _row(db_session, "tracker-member", twelve_episodes).completed_at is not None


def test_another_accounts_row_is_untouched(
    db_session, client, user_client, plain_user, member, twelve_episodes
):
    other = user_client.put(
        f"/api/me/list/{twelve_episodes.system_id}",
        json={"watching_status": "Active Watching", "ep_fin": 3},
    )
    assert other.status_code == 200, other.text
    _put(client, twelve_episodes, watching_status="Active Watching", ep_fin=12)
    theirs = _row(db_session, plain_user.username, twelve_episodes)
    assert theirs.status == "Active Watching"
    assert theirs.ep_fin == 3


def test_an_editor_reaching_the_total_finishes_the_work(
    db_session, catalog_writer, twelve_episodes
):
    """An account that can edit the catalogue finishes the work too, as Mark
    completed does: the anime has finished airing."""
    editor = catalog_writer("tracker-editor", label_keys=())
    before = twelve_episodes.updated_at
    _put(editor, twelve_episodes, watching_status="Active Watching", ep_fin=11)
    body = _put(editor, twelve_episodes, ep_fin=12)
    assert body["watching_status"] == "Completed"
    db_session.expire_all()
    anime = db_session.get(models.Anime, twelve_episodes.system_id)
    assert anime.airing_status == "Finished Airing"
    assert anime.updated_at != before


def test_an_editor_below_the_total_leaves_the_work_alone(
    db_session, catalog_writer, twelve_episodes
):
    """Mirror of the above: the same editor, one episode short."""
    editor = catalog_writer("tracker-editor", label_keys=())
    _put(editor, twelve_episodes, watching_status="Active Watching", ep_fin=11)
    db_session.expire_all()
    assert db_session.get(models.Anime, twelve_episodes.system_id).airing_status == (
        "Currently Airing"
    )


def test_an_editor_sending_a_status_leaves_the_work_alone(
    db_session, catalog_writer, twelve_episodes
):
    """The row is not finished by count when the save names a status, so the
    work is not finished either."""
    editor = catalog_writer("tracker-editor", label_keys=())
    _put(editor, twelve_episodes, watching_status="Active Watching", ep_fin=11)
    _put(editor, twelve_episodes, watching_status="Dropped", ep_fin=12)
    db_session.expire_all()
    assert db_session.get(models.Anime, twelve_episodes.system_id).airing_status == (
        "Currently Airing"
    )


# ---------------------------------------------------------------------------
# Volume progress completes the row too
# ---------------------------------------------------------------------------


@pytest.fixture
def ten_volume_manga(db_session, sample_franchise):
    entry = models.Manga(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        manga_name_en="Volume Rules Manga",
        serialization_status="連載中",
        vol_total=10,
        ch_total=100,
    )
    db_session.add(entry)
    db_session.flush()
    return entry


def _light_novel(db_session, sample_franchise, **totals):
    entry = models.Book(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        book_name_en="Volume Rules Novel",
        type="輕小說",
        serialization_status="連載中",
        **totals,
    )
    db_session.add(entry)
    db_session.flush()
    return entry


def test_manga_volumes_reaching_the_volume_total_finish_the_row(
    client, member, ten_volume_manga
):
    _put(client, ten_volume_manga, reading_status="Active Reading", vol_fin=9, ch_fin=50)
    body = _put(client, ten_volume_manga, vol_fin=10)
    assert body["reading_status"] == "Completed"


def test_manga_chapters_reaching_the_chapter_total_still_finish_the_row(
    client, member, ten_volume_manga
):
    _put(client, ten_volume_manga, reading_status="Active Reading", vol_fin=3, ch_fin=99)
    body = _put(client, ten_volume_manga, ch_fin=100)
    assert body["reading_status"] == "Completed"


def test_manga_volumes_below_the_volume_total_do_not_finish(
    client, member, ten_volume_manga
):
    """Mirror: one volume short leaves the row as it was."""
    _put(client, ten_volume_manga, reading_status="Active Reading", vol_fin=8)
    body = _put(client, ten_volume_manga, vol_fin=9)
    assert body["reading_status"] == "Active Reading"


def test_manga_volumes_already_at_the_total_complete_on_the_next_save(
    db_session, client, member, ten_volume_manga
):
    """No crossing, so no finish by count - but Completion agreement
    completes a row whose counter is at its total, with no date (R12). A
    save that sends a status keeps it."""
    _put(client, ten_volume_manga, reading_status="Active Reading", vol_fin=10)
    body = _put(client, ten_volume_manga, reading_status="Paused")
    assert body["reading_status"] == "Paused"
    body = _put(client, ten_volume_manga, ch_fin=5)
    assert body["reading_status"] == "Completed"
    assert _row(db_session, "tracker-member", ten_volume_manga).completed_at is None


def test_light_novel_volumes_reaching_the_shown_total_finish_the_row(
    db_session, client, member, sample_franchise
):
    novel = _light_novel(db_session, sample_franchise, vol_total_original=8, vol_total_tw=5)
    _put(client, novel, reading_status="Active Reading", progress_display="vol_tw", vol_fin=4)
    body = _put(client, novel, vol_fin=5)
    assert body["reading_status"] == "Completed"


def test_light_novel_volumes_below_the_shown_total_do_not_finish(
    db_session, client, member, sample_franchise
):
    """Mirror: the row shows the original total (8), so reaching the TW total
    (5) is not the end."""
    novel = _light_novel(db_session, sample_franchise, vol_total_original=8, vol_total_tw=5)
    _put(client, novel, reading_status="Active Reading", progress_display="vol_original", vol_fin=4)
    body = _put(client, novel, vol_fin=5)
    assert body["reading_status"] == "Active Reading"


def test_other_book_types_count_chapters_only(
    db_session, client, member, sample_franchise
):
    """A book that is not volume-only finishes by chapters, never by volumes."""
    book = models.Book(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        book_name_en="Chapter Rules Book",
        type="其他",
        vol_total_original=5,
        ch_total=40,
    )
    db_session.add(book)
    db_session.flush()
    _put(client, book, reading_status="Active Reading", progress_display="vol_original", vol_fin=4)
    body = _put(client, book, vol_fin=5)
    assert body["reading_status"] == "Active Reading"
    body = _put(client, book, progress_display="ch", ch_fin=40)
    assert body["reading_status"] == "Completed"
