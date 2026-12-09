"""
Cascade Delete of a franchise or a series is one request, all or nothing.

`DELETE /api/franchise/{id}?cascade=true` deletes every media entry the
editor can see in the franchise (each as Delete removes a media entry), then
its series, then the franchise; `DELETE /api/series/{id}?cascade=true` the
same for a series. Any failure deletes nothing. See docs/api.md and
docs/frontend/admin-pages.md (Delete).

The hidden-entry tests run from an editor whose mode carries no label, and
`hidden_anime` carries `nsfw`: the label is what makes leaving it possible.
Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain import group_delete
from app.services.rbac.permissions import PERM_MANAGE_CATALOG
from app.services.rbac.seed import ordinary_media_type_permissions
from tests.api.conftest import make_viewer, nsfw_label  # noqa: F401


def _anime(db_session, franchise, name, series=None):
    entry = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=franchise.system_id,
        series_id=series.system_id if series else None,
        anime_name_en=name,
        airing_type="TV",
    )
    db_session.add(entry)
    db_session.flush()
    return entry


@pytest.fixture
def stocked(db_session, sample_franchise, sample_series):
    """A franchise with a series, one anime in the series, one outside it,
    and a manga. Committed to the test's savepoint, so a rollback inside the
    request cannot take the setup with it."""
    in_series = _anime(db_session, sample_franchise, "In Series", sample_series)
    loose = _anime(db_session, sample_franchise, "Loose")
    manga = models.Manga(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        manga_name_en="A Manga",
    )
    db_session.add(manga)
    db_session.commit()
    return sample_franchise, sample_series, [in_series, loose, manga]


def _gone(db_session, model, system_id):
    db_session.expire_all()
    return db_session.get(model, system_id) is None


def test_a_franchise_cascade_deletes_everything_in_one_request(
    owner_client, db_session, stocked
):
    franchise, series, entries = stocked
    response = owner_client.delete(
        f"/api/franchise/{franchise.system_id}", params={"cascade": "true"}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["entries_deleted"] == 3
    assert body["series_deleted"] == 1
    assert _gone(db_session, models.Franchise, franchise.system_id)
    assert _gone(db_session, models.Series, series.system_id)
    for entry in entries:
        assert _gone(db_session, models.Media, entry.system_id)
    logged = {row.name_cn for row in db_session.query(models.DeletedRecord)}
    assert {"In Series", "Loose", "A Manga", "Test Series"} <= logged


def test_a_series_cascade_takes_only_the_series_media_entries(
    owner_client, db_session, stocked
):
    franchise, series, (in_series, loose, manga) = stocked
    response = owner_client.delete(
        f"/api/series/{series.system_id}", params={"cascade": "true"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["entries_deleted"] == 1
    assert _gone(db_session, models.Series, series.system_id)
    assert _gone(db_session, models.Media, in_series.system_id)
    assert not _gone(db_session, models.Media, loose.system_id)
    assert not _gone(db_session, models.Franchise, franchise.system_id)


def test_without_cascade_the_media_entries_stay(owner_client, db_session, stocked):
    franchise, series, entries = stocked
    response = owner_client.delete(f"/api/franchise/{franchise.system_id}")
    assert response.status_code == 200, response.text
    assert _gone(db_session, models.Franchise, franchise.system_id)
    assert not _gone(db_session, models.Series, series.system_id)
    for entry in entries:
        assert not _gone(db_session, models.Media, entry.system_id)


def test_a_failure_part_way_deletes_nothing(
    owner_client, db_session, stocked, monkeypatch
):
    franchise, series, entries = stocked
    real = group_delete.delete_media_entry
    calls = []

    def fail_on_the_second(db, media_type, entry, label):
        calls.append(entry.system_id)
        if len(calls) == 2:
            raise RuntimeError("disk on fire")
        return real(db, media_type, entry, label)

    monkeypatch.setattr(group_delete, "delete_media_entry", fail_on_the_second)
    response = owner_client.delete(
        f"/api/franchise/{franchise.system_id}", params={"cascade": "true"}
    )
    assert response.status_code == 500
    assert "nothing was deleted" in response.json()["detail"].lower()
    assert len(calls) == 2
    assert not _gone(db_session, models.Franchise, franchise.system_id)
    assert not _gone(db_session, models.Series, series.system_id)
    for entry in entries:
        assert not _gone(db_session, models.Media, entry.system_id)


@pytest.fixture
def narrow_editor(db_session, client):
    """An editor whose mode carries no label, so `hidden_anime` is hidden."""
    make_viewer(
        db_session,
        client,
        "cascadeeditor",
        {PERM_MANAGE_CATALOG, *ordinary_media_type_permissions()},
        label_keys=(),
    )
    return client


def test_a_media_entry_hidden_from_the_editor_is_left_with_no_franchise(
    narrow_editor, db_session, sample_franchise, hidden_anime
):
    visible = _anime(db_session, sample_franchise, "Visible One")
    db_session.commit()
    response = narrow_editor.delete(
        f"/api/franchise/{sample_franchise.system_id}", params={"cascade": "true"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["entries_deleted"] == 1
    assert _gone(db_session, models.Media, visible.system_id)
    kept = db_session.get(models.Media, hidden_anime.system_id)
    assert kept is not None
    assert kept.franchise_id is None


def test_the_hidden_media_entry_goes_for_an_editor_who_sees_it(
    owner_client, db_session, sample_franchise, hidden_anime
):
    """The mirror: the label is what kept it above."""
    db_session.commit()
    response = owner_client.delete(
        f"/api/franchise/{sample_franchise.system_id}", params={"cascade": "true"}
    )
    assert response.status_code == 200, response.text
    assert _gone(db_session, models.Media, hidden_anime.system_id)
