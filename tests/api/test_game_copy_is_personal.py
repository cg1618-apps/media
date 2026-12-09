"""A game copy belongs to whoever bought it.

A game_copy row records which storefront I own a game on, what I paid and when
I bought it. That is a purchase record, not a fact about the game, so two
people own two rows for the same edition, and one person may own two copies
of it.
"""

import uuid

import pytest

from app import models
from app.services.security import get_password_hash
from tests.api.conftest import role_id_for


@pytest.fixture
def db(db_session):
    return db_session


@pytest.fixture
def a_game(db, owner_client, franchise_for):
    response = owner_client.post(
        "/api/game/",
        json={"game_name_en": "Copy Sentinel", "franchise_id": str(franchise_for("game").system_id)},
    )
    assert response.status_code == 201, response.text
    return uuid.UUID(response.json()["system_id"])


def test_a_copy_written_through_the_router_belongs_to_the_acting_user(
    db, super_client, a_game, super_user,
):
    response = super_client.patch(
        f"/api/game/{a_game}",
        json={"copies": [{"storefront": "Steam", "ownership": "Owned",
                          "copy_format": "Digital"}]},
    )
    assert response.status_code == 200, response.text
    copy = db.query(models.GameCopy).filter(models.GameCopy.game_id == a_game).one()
    assert copy.user_id == super_user.id


def test_one_person_can_hold_two_copies_of_the_same_edition(
    db, super_client, a_game, super_user,
):
    """A gift copy beside the one bought for yourself: one account, one game,
    one storefront, one format, two rows."""
    copy = {"storefront": "Steam", "ownership": "Owned", "copy_format": "Digital"}
    response = super_client.patch(
        f"/api/game/{a_game}",
        json={"copies": [copy, {**copy, "acquisition": "Gifted"}]},
    )
    assert response.status_code == 200, response.text
    rows = db.query(models.GameCopy).filter(models.GameCopy.game_id == a_game).all()
    assert len(rows) == 2
    assert {r.user_id for r in rows} == {super_user.id}


def test_two_people_can_own_the_same_edition(db, owner_client, a_game, owner_user):
    """Copies are per account: the same edition is a row for each owner."""
    other = models.User(
        id=uuid.uuid4(),
        username="copy_owner_other",
        hashed_password=get_password_hash("x"),
        role_id=role_id_for(db, "guest"),
    )
    db.add(other)
    db.flush()

    for user_id in (owner_user.id, other.id):
        db.add(
            models.GameCopy(
                system_id=uuid.uuid4(),
                user_id=user_id,
                game_id=a_game,
                storefront="Steam",
                copy_format="Digital",
                ownership="Owned",
            )
        )
    db.flush()
    assert db.query(models.GameCopy).filter(
        models.GameCopy.game_id == a_game
    ).count() == 2


def test_the_ownership_filter_sees_only_the_acting_users_copies(
    db, owner_client, a_game
):
    other = models.User(
        id=uuid.uuid4(),
        username="copy_filter_other",
        hashed_password=get_password_hash("x"),
        role_id=role_id_for(db, "guest"),
    )
    db.add(other)
    db.flush()
    db.add(
        models.GameCopy(
            system_id=uuid.uuid4(),
            user_id=other.id,
            game_id=a_game,
            storefront="GOG",
            copy_format="Digital",
            ownership="Owned",
        )
    )
    db.flush()

    rows = owner_client.get("/api/game/?ownership=Owned&limit=2000").json()
    assert str(a_game) not in {r["system_id"] for r in rows}
