"""
The Control Center check "Values not on their list"
(`/check/values-not-on-list`, app/services/domain/off_list_values.py), and
step 8 of Calculate All.

Report only: every stored fixed-choice value no list offers, naming the
media entry or record, the field, the value and the list. Read-only, logs
nothing, gated on manage.pipelines, and leaves out a record the session
cannot see. Every test plants an off-list value, so the check has something
to find, and asserts the on-list mirror is not listed.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models

CHECK = "/api/data-control/check/values-not-on-list"


def _ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


def _found(body, field):
    return [(row["name"], row["value"]) for row in body["rows"] if row["field"] == field]


@pytest.fixture
def planted(owner_client, owner_user, db_session):
    odd = owner_client.post(
        "/api/anime/", json={"anime_name_en": "Odd Anime", "airing_status": "Airing"}
    ).json()
    fine = owner_client.post(
        "/api/anime/", json={"anime_name_en": "Fine Anime", "airing_status": "Airing"}
    ).json()
    h_comic = owner_client.post(
        "/api/h-comic/", json={"h_comic_name_en": "Odd H-Comic", "region": "JP"}
    ).json()
    db_session.get(models.Anime, uuid.UUID(odd["system_id"])).airing_status = "Airng"
    db_session.get(models.HComic, uuid.UUID(h_comic["system_id"])).originality = "翻譯"
    row = (
        db_session.query(models.UserMediaList)
        .filter_by(user_id=owner_user.id, media_id=uuid.UUID(odd["system_id"]))
        .one()
    )
    row.my_rating = "A++"
    franchise = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_en="Odd Franchise",
        franchise_type="Anime, Drama",
    )
    character = models.Character(system_id=uuid.uuid4(), name_en="Odd Character", gender="Female")
    db_session.add_all([franchise, character])
    db_session.flush()
    return {"odd": odd, "fine": fine, "h-comic": h_comic}


def test_lists_each_off_list_value_with_its_field_and_list(owner_client, planted):
    body = _ok(owner_client.get(CHECK))
    assert _found(body, "Airing status") == [("Odd Anime", "Airng")]
    (airing,) = [r for r in body["rows"] if r["field"] == "Airing status"]
    assert airing["record"] == "Media entry"
    assert airing["link_type"] == "anime"
    assert airing["link_id"] == planted["odd"]["system_id"]
    assert airing["list"] == ["Not Yet Aired", "Airing", "Finished Airing", "Canceled"]
    assert ("Odd Anime", "A++") in _found(body, "My rating")
    # Only the token off the list, not the whole franchise type.
    assert _found(body, "Franchise type") == [("Odd Franchise", "Drama")]
    assert _found(body, "Gender") == [("Odd Character", "Female")]
    assert ("Odd H-Comic", "翻譯") in _found(body, "Originality")
    assert body["count"] == len(body["rows"])
    # The mirror: the on-list anime is not listed anywhere.
    assert "Fine Anime" not in {row["name"] for row in body["rows"]}


def test_hides_a_gated_media_entry_from_a_mode_that_cannot_see_the_type(
    mode_client, planted
):
    """Borderline cannot see h-comic; the h-comic carries its required label
    (its create stamped it), so the gate has something to refuse."""
    names = {row["name"] for row in _ok(mode_client("borderline").get(CHECK))["rows"]}
    assert "Odd H-Comic" not in names
    assert "Odd Anime" in names


def test_shows_the_gated_media_entry_to_a_mode_that_can(mode_client, planted):
    names = {row["name"] for row in _ok(mode_client("unrestricted").get(CHECK))["rows"]}
    assert "Odd H-Comic" in names


def test_writes_no_log_row_and_changes_nothing(owner_client, db_session, planted):
    before = db_session.query(models.DataControlLog).count()
    _ok(owner_client.get(CHECK))
    assert db_session.query(models.DataControlLog).count() == before
    anime = db_session.get(models.Anime, uuid.UUID(planted["odd"]["system_id"]))
    assert anime.airing_status == "Airng"


def test_needs_manage_pipelines(user_client, owner_client):
    assert user_client.get(CHECK).status_code in (401, 403)
    assert owner_client.get(CHECK).status_code == 200


def test_calculate_all_reports_the_count(owner_client, planted):
    expected = _ok(owner_client.get(CHECK))["count"]
    body = owner_client.post("/api/data-control/calculate/all").json()
    assert body["values_not_on_list"] == expected > 0
    assert f"{expected} values not on their list" in body["message"]


def test_calculate_all_says_nothing_when_every_value_is_on_its_list(owner_client):
    owner_client.post("/api/anime/", json={"anime_name_en": "Fine", "airing_status": "Airing"})
    body = owner_client.post("/api/data-control/calculate/all").json()
    assert body["values_not_on_list"] == 0
    assert "not on" not in body["message"]
