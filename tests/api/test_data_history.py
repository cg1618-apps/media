"""
Data History's recent adds and edits: one server list across every media
type, group and entity, newest first, not filtered by the viewer's mode - so
the admin account, which holds no mode and reads no catalogue, sees it too.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

from datetime import timedelta

from app import models
from app.database import get_taipei_now

HISTORY = "/api/system/history"

# Ahead of anything else in the database, so these rows lead the list.
SOON = get_taipei_now() + timedelta(days=3650)


def _at(minutes):
    return SOON + timedelta(minutes=minutes)


def _seed(db):
    anime = models.Anime(
        anime_name_en="Added Anime", anime_name_cn="新番", airing_type="TV",
        created_at=_at(1), updated_at=_at(1),
    )
    # Gated: the admin's (empty) mode cannot see it, and the list shows it.
    hentai = models.Hentai(hentai_name_en="Gated Entry", created_at=_at(2), updated_at=_at(2))
    franchise = models.Franchise(
        franchise_name_en="Edited Franchise", created_at=_at(0), updated_at=_at(5),
    )
    studio = models.Studio(name_en="Added Studio", created_at=_at(3), updated_at=_at(3))
    person = models.Person(name_en="Added Person", created_at=_at(4), updated_at=_at(4))
    db.add_all([anime, hentai, franchise, studio, person])
    db.flush()
    return anime, hentai, franchise, studio, person


def _lead(body, n):
    return [(r["change"], r["type"], r["name_en"]) for r in body[:n]]


def test_recent_changes_are_one_list_newest_first(admin_client, db_session):
    _seed(db_session)

    res = admin_client.get(HISTORY)

    assert res.status_code == 200, res.text
    assert _lead(res.json(), 6) == [
        ("Edited", "Franchise", "Edited Franchise"),
        ("Added", "Person", "Added Person"),
        ("Added", "Studio", "Added Studio"),
        ("Added", "Hentai", "Gated Entry"),
        ("Added", "Anime", "Added Anime"),
        ("Added", "Franchise", "Edited Franchise"),
    ]


def test_a_change_carries_what_its_link_needs(admin_client, db_session):
    anime, *_ = _seed(db_session)
    media = db_session.get(models.Media, anime.system_id)

    (row,) = [r for r in admin_client.get(HISTORY).json() if r["name_en"] == "Added Anime"]

    assert row["route"] == "anime"
    assert row["public_id"] == media.public_id
    assert row["name_cn"] == "新番"


def test_the_list_keeps_the_newest_fifty(admin_client, db_session):
    db_session.add_all(
        models.Studio(name_en=f"S{i}", created_at=_at(10 + i), updated_at=_at(10 + i))
        for i in range(60)
    )
    db_session.flush()

    body = admin_client.get(HISTORY).json()

    assert len(body) == 50
    assert body[0]["name_en"] == "S59"


def test_the_list_needs_manage_pipelines(user_client, owner_client):
    # The gate /api/system/deleted has: manage.pipelines, a 401 without it.
    assert user_client.get(HISTORY).status_code == 401
    assert owner_client.get(HISTORY).status_code == 200
