"""
The Control Center's "Entries without a franchise" check: every entry of
every type whose franchise_id is NULL - which an entry gets only when its
franchise is deleted with Cascade Delete unticked. Read-only, logs nothing,
gated on manage.pipelines, and a gated type's entries are left out for a
session that cannot see the type.

Calculate All's success report carries the same count.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models

ROUTE = "/api/data-control/check/entries-without-franchise"


def _without_franchise(db_session, entry_id) -> None:
    """Detach an entry from the franchise its create resolved for it, the way
    a franchise delete without cascade leaves it."""
    media = db_session.get(models.Media, uuid.UUID(entry_id))
    media.franchise_id = None
    db_session.flush()


@pytest.fixture
def orphaned(owner_client, db_session):
    """One anime and one h-comic without a franchise, and one anime with."""
    anime = owner_client.post("/api/anime/", json={"anime_name_en": "Orphan Anime"}).json()
    h_comic = owner_client.post(
        "/api/h-comic/", json={"h_comic_name_cn": "Orphan H-Comic", "region": "KR"}
    ).json()
    kept = owner_client.post("/api/anime/", json={"anime_name_en": "Kept Anime"}).json()
    for entry in (anime, h_comic):
        _without_franchise(db_session, entry["system_id"])
    # The entry that keeps its franchise is the mirror inside every listing.
    assert db_session.get(models.Media, uuid.UUID(kept["system_id"])).franchise_id
    return {"anime": anime, "h-comic": h_comic, "kept": kept}


def _listed(response) -> dict:
    assert response.status_code == 200, response.text
    return {row["system_id"]: row for row in response.json()["entries"]}


def test_lists_every_entry_without_a_franchise(owner_client, orphaned):
    body = owner_client.get(ROUTE).json()
    listed = _listed(owner_client.get(ROUTE))

    anime = listed[orphaned["anime"]["system_id"]]
    assert anime == {
        "system_id": orphaned["anime"]["system_id"],
        "public_id": orphaned["anime"]["public_id"],
        "media_type": "anime",
        "name": "Orphan Anime",
    }
    assert orphaned["h-comic"]["system_id"] in listed
    assert orphaned["kept"]["system_id"] not in listed
    assert body["count"] == len(body["entries"]) == 2


def test_hides_a_gated_entry_from_a_mode_that_cannot_see_the_type(
    mode_client, orphaned
):
    """Borderline cannot see h-comic. The h-comic carries its required label
    (its create stamped it), so the set the gate computes over is not empty."""
    listed = _listed(mode_client("borderline").get(ROUTE))
    assert orphaned["h-comic"]["system_id"] not in listed
    assert orphaned["anime"]["system_id"] in listed


def test_shows_the_gated_entry_to_a_mode_that_can(mode_client, orphaned):
    """The mirror, through the same mode-client path as the refusal."""
    listed = _listed(mode_client("unrestricted").get(ROUTE))
    assert orphaned["h-comic"]["system_id"] in listed


def test_writes_no_log_row(owner_client, db_session, orphaned):
    before = db_session.query(models.DataControlLog).count()
    owner_client.get(ROUTE)
    assert db_session.query(models.DataControlLog).count() == before


def test_needs_manage_pipelines(user_client, owner_client):
    assert user_client.get(ROUTE).status_code in (401, 403)
    assert owner_client.get(ROUTE).status_code == 200


def test_calculate_all_reports_the_count(owner_client, orphaned):
    body = owner_client.post("/api/data-control/calculate/all").json()
    assert body["entries_without_franchise"] == 2
    assert "2 entries without a franchise" in body["message"]


def test_calculate_all_reports_none_when_every_entry_has_one(owner_client):
    """The mirror: with no franchise-less entry the count is 0 and the
    message says nothing about it."""
    owner_client.post("/api/anime/", json={"anime_name_en": "Kept Anime"})
    body = owner_client.post("/api/data-control/calculate/all").json()
    assert body["entries_without_franchise"] == 0
    assert "without a franchise" not in body["message"]
