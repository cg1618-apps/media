"""
The Control Center's Seasonal Rows No Anime Holds: check/orphan-seasonal-rows
lists every seasonal row whose season no anime holds, with all four counts
zero and no rating; calculate/remove-orphan-seasonal-rows deletes the ticked
ones that still qualify and logs the count.

Each row the check must NOT list is set up beside one it must, so an empty
answer cannot pass for a refusal.
"""

import uuid

import pytest

from app import models

SCAN = "/api/data-control/check/orphan-seasonal-rows"
REMOVE = "/api/data-control/calculate/remove-orphan-seasonal-rows"


@pytest.fixture
def seasons(db_session, owner_user, sample_franchise):
    """FAL 2025 is held by an anime; WIN 2027 is held through a December WIN
    anime; SPR 2020, SUM 2019 and FAL 2018 are held by none."""
    db = db_session
    for season, date in (("FAL", "2025-10-01"), ("WIN", "2026-12-05")):
        db.add(
            models.Anime(
                system_id=uuid.uuid4(),
                franchise_id=sample_franchise.system_id,
                anime_name_en=f"Holds {season}",
                airing_type="OVA",
                release_season=season,
                release_date_jp=date,
            )
        )
    db.add(models.Seasonal(user_id=owner_user.id, seasonal="FAL 2025"))
    db.add(models.Seasonal(user_id=owner_user.id, seasonal="WIN 2027"))
    db.add(models.Seasonal(user_id=owner_user.id, seasonal="SPR 2020"))
    # Held by no anime, but rated or counted: kept.
    db.add(models.Seasonal(user_id=owner_user.id, seasonal="SUM 2019", my_rating="7"))
    db.add(models.Seasonal(user_id=owner_user.id, seasonal="FAL 2018", entry_dropped=1))
    db.commit()


def _labels(db_session, user):
    db_session.expire_all()
    return sorted(
        s.seasonal
        for s in db_session.query(models.Seasonal).filter_by(user_id=user.id)
    )


def test_the_check_lists_only_empty_rows_no_anime_holds(owner_client, owner_user, seasons):
    body = owner_client.get(SCAN).json()
    assert body["count"] == 1
    assert [(r["seasonal"], r["user_id"], r["username"]) for r in body["rows"]] == [
        ("SPR 2020", str(owner_user.id), owner_user.username)
    ]


def test_remove_deletes_the_ticked_rows_that_still_qualify_and_logs_the_count(
    owner_client, db_session, owner_user, seasons
):
    r = owner_client.post(
        REMOVE,
        json={
            "rows": [
                {"user_id": str(owner_user.id), "seasonal": "SPR 2020"},
                # Ticked but no longer qualifying: skipped, not deleted.
                {"user_id": str(owner_user.id), "seasonal": "FAL 2025"},
                {"user_id": str(owner_user.id), "seasonal": "SUM 2019"},
            ]
        },
    )
    assert r.status_code == 200
    assert (r.json()["removed_count"], r.json()["skipped_count"]) == (1, 2)
    assert _labels(db_session, owner_user) == ["FAL 2018", "FAL 2025", "SUM 2019", "WIN 2027"]

    log = (
        db_session.query(models.DataControlLog)
        .filter_by(action_specific="Remove Seasonal Rows No Anime Holds")
        .one()
    )
    assert (log.status, log.rows_deleted) == ("Success", 1)


def test_a_guest_may_not_use_either_route(client, seasons):
    assert client.get(SCAN).status_code == 401
    assert client.post(REMOVE, json={"rows": []}).status_code == 401
