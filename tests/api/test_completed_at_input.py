"""
A list row's completed date not a valid date or ISO date-time is refused
(422), on the tracker and on every media entry write that carries it; its
time of day is kept.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid
from datetime import datetime

import pytest

from app import models


@pytest.fixture
def anime(owner_client, franchise_for):
    created = owner_client.post(
        "/api/anime/",
        json={"anime_name_cn": "完成日", "franchise_id": str(franchise_for("anime").system_id)},
    )
    assert created.status_code == 201, created.text
    return created.json()


def _stored(db_session, owner_user, media_id):
    db_session.expire_all()
    return (
        db_session.query(models.UserMediaList)
        .filter_by(user_id=owner_user.id, media_id=uuid.UUID(str(media_id)))
        .one()
        .completed_at
    )


@pytest.mark.parametrize("value", [1767312000, "2026/01/02", "2026-01-02 10:30", "2026-01-02T10:30Z"])
def test_tracker_refuses_a_completed_date_in_another_form(owner_client, anime, value):
    refused = owner_client.put(f"/api/me/list/{anime['system_id']}", json={"completed_at": value})
    assert refused.status_code == 422, refused.text
    assert "completed_at" in refused.json()["detail"]


def test_tracker_keeps_the_time_of_day(db_session, owner_client, owner_user, anime):
    ok = owner_client.put(
        f"/api/me/list/{anime['system_id']}", json={"completed_at": "2026-01-02T21:15:30"}
    )
    assert ok.status_code == 200, ok.text
    assert _stored(db_session, owner_user, anime["system_id"]) == datetime(2026, 1, 2, 21, 15, 30)


def test_tracker_date_alone_on_the_stored_day_keeps_the_time(
    db_session, owner_client, owner_user, anime
):
    url = f"/api/me/list/{anime['system_id']}"
    assert owner_client.put(url, json={"completed_at": "2026-01-02T21:15"}).status_code == 200
    assert owner_client.put(url, json={"completed_at": "2026-01-02"}).status_code == 200
    assert _stored(db_session, owner_user, anime["system_id"]) == datetime(2026, 1, 2, 21, 15)
    assert owner_client.put(url, json={"completed_at": "2026-01-05"}).status_code == 200
    assert _stored(db_session, owner_user, anime["system_id"]) == datetime(2026, 1, 5)


@pytest.mark.parametrize("method", ["put", "patch"])
def test_entry_write_refuses_a_unix_completed_date(owner_client, anime, method):
    body = {"anime_name_cn": "完成日", "completed_at": 1767312000}
    refused = getattr(owner_client, method)(f"/api/anime/{anime['system_id']}", json=body)
    assert refused.status_code == 422, refused.text


def test_entry_create_refuses_a_completed_date_in_another_form(owner_client, franchise_for):
    refused = owner_client.post(
        "/api/manga/",
        json={
            "manga_name_cn": "完成日",
            "franchise_id": str(franchise_for("manga").system_id),
            "completed_at": "02-01-2026",
        },
    )
    assert refused.status_code == 422, refused.text


@pytest.mark.parametrize("method", ["put", "patch"])
def test_entry_write_takes_an_iso_completed_date(
    db_session, owner_client, owner_user, anime, method
):
    """Mirror: the accepted form saves, time of day and all."""
    body = {"anime_name_cn": "完成日", "completed_at": "2026-01-02T08:45"}
    ok = getattr(owner_client, method)(f"/api/anime/{anime['system_id']}", json=body)
    assert ok.status_code == 200, ok.text
    assert _stored(db_session, owner_user, anime["system_id"]) == datetime(2026, 1, 2, 8, 45)
