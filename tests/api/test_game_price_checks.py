"""
The System page's two game list-price checks.

check/free-games-with-list-price lists every game and h-game the caller holds
a Free copy of whose list price (price_original_us/jp/tw) is not exactly zero
in all three regions, and calculate/zero-free-games-list-price zeroes the
ticked ones. check/bought-copies-without-list-price lists every copy the
caller Bought whose game has no list price anywhere - NULL or zero in all
three, the rule the game spend page's `listPrice` applies.

Both read the INSTALLATION OWNER's copies, whoever presses the button: the
catalogue's prices are checked against the one collection the installation
keeps. Every scoping test seeds a second account's copy, which is what gives
the filter something to refuse. With no installation owner nothing is listed,
and the answer says so. An h-game row is left out for a session that cannot
see H-Game.

Copies are seeded as rows rather than through the entry form: the form writes
a copy only for an account holding `self.list`, which is a question for
test_game_copy_is_personal.py, not this file.

Requires PostgreSQL (the run's own database).
"""

import uuid
from decimal import Decimal

import pytest

from app import models
from app.services.security import get_password_hash
from tests.api.conftest import role_id_for

FREE_SCAN = "/api/data-control/check/free-games-with-list-price"
FREE_ZERO = "/api/data-control/calculate/zero-free-games-list-price"
BOUGHT_SCAN = "/api/data-control/check/bought-copies-without-list-price"


def _game(client, franchise_for, name, **prices):
    franchise_id = str(franchise_for("game").system_id)
    response = client.post(
        "/api/game/", json={"game_name_en": name, "franchise_id": franchise_id, **prices}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _h_game(client, franchise_for, name, **prices):
    franchise_id = str(franchise_for("h-game").system_id)
    response = client.post(
        "/api/h-game/", json={"h_game_name_en": name, "franchise_id": franchise_id, **prices}
    )
    assert response.status_code == 201, response.text
    return response.json()


def _copy(db_session, user, entry, acquisition, storefront="Steam", **fields):
    copy = models.GameCopy(
        system_id=uuid.uuid4(),
        user_id=user.id,
        game_id=uuid.UUID(entry["system_id"]),
        storefront=storefront,
        copy_format="Digital",
        ownership="Owned",
        acquisition=acquisition,
        **fields,
    )
    db_session.add(copy)
    db_session.flush()
    return copy


@pytest.fixture
def other_user(db_session):
    user = models.User(
        id=uuid.uuid4(),
        username="price_check_other",
        hashed_password=get_password_hash("x"),
        role_id=role_id_for(db_session, "guest"),
    )
    db_session.add(user)
    db_session.flush()
    return user


def _ids(rows):
    return {row["system_id"] for row in rows}


# ---------------------------------------------------------------------------
# Free copies with a list price
# ---------------------------------------------------------------------------


def test_free_scan_lists_a_free_game_whose_prices_are_not_all_zero(
    owner_client, db_session, owner_user, franchise_for
):
    null_prices = _game(owner_client, franchise_for, "Star Rail")
    _copy(db_session, owner_user, null_prices, "Free", "Other")
    priced = _h_game(owner_client, franchise_for, "Priced H", price_original_jp="1200")
    _copy(db_session, owner_user, priced, "Free")
    zeroed = _game(
        owner_client,
        franchise_for,
        "Already Zero",
        price_original_us="0",
        price_original_jp="0",
        price_original_tw="0",
    )
    _copy(db_session, owner_user, zeroed, "Free")
    bought = _game(owner_client, franchise_for, "Bought One")
    _copy(db_session, owner_user, bought, "Bought")

    body = owner_client.get(FREE_SCAN).json()

    assert _ids(body["entries"]) == {null_prices["system_id"], priced["system_id"]}
    assert body["count"] == 2
    row = next(r for r in body["entries"] if r["system_id"] == null_prices["system_id"])
    assert row == {
        "system_id": null_prices["system_id"],
        "public_id": null_prices["public_id"],
        "media_type": "game",
        "name": "Star Rail",
        "price_original_us": None,
        "price_original_jp": None,
        "price_original_tw": None,
        "storefronts": ["Other"],
    }
    h_row = next(r for r in body["entries"] if r["system_id"] == priced["system_id"])
    assert h_row["media_type"] == "h-game"
    assert Decimal(h_row["price_original_jp"]) == Decimal("1200")


def test_free_scan_ignores_another_accounts_free_copy(
    owner_client, db_session, owner_user, other_user, franchise_for
):
    """The other account's Free copy is what the filter refuses; the
    caller's own Free copy of a second game is the mirror."""
    theirs = _game(owner_client, franchise_for, "Their Free Game")
    _copy(db_session, other_user, theirs, "Free")
    mine = _game(owner_client, franchise_for, "My Free Game")
    _copy(db_session, owner_user, mine, "Free")

    body = owner_client.get(FREE_SCAN).json()

    assert _ids(body["entries"]) == {mine["system_id"]}


def test_zero_sets_all_three_list_prices_and_skips_what_no_longer_qualifies(
    owner_client, db_session, owner_user, franchise_for
):
    """The refusal needs a ticked entry that does NOT qualify - a game with
    only a Bought copy - to bite; the Free one beside it is the mirror."""
    free = _game(owner_client, franchise_for, "Free To Play", price_original_us="19.99")
    _copy(db_session, owner_user, free, "Free")
    bought = _game(owner_client, franchise_for, "Paid For", price_original_us="29.99")
    _copy(db_session, owner_user, bought, "Bought")

    r = owner_client.post(
        FREE_ZERO, json={"system_ids": [free["system_id"], bought["system_id"]]}
    )

    assert r.status_code == 200, r.text
    assert r.json()["updated_count"] == 1
    assert r.json()["skipped_count"] == 1
    db_session.expire_all()
    zeroed = db_session.get(models.Game, uuid.UUID(free["system_id"]))
    assert (
        zeroed.price_original_us,
        zeroed.price_original_jp,
        zeroed.price_original_tw,
    ) == (0, 0, 0)
    untouched = db_session.get(models.Game, uuid.UUID(bought["system_id"]))
    assert untouched.price_original_us == Decimal("29.99")

    log = (
        db_session.query(models.DataControlLog)
        .filter(models.DataControlLog.action_specific == "Zero Free Games' List Price")
        .one()
    )
    assert log.status == "Success"
    assert log.rows_updated == 1


def test_zero_reaches_an_h_game(owner_client, db_session, owner_user, franchise_for):
    free = _h_game(owner_client, franchise_for, "Free H")
    _copy(db_session, owner_user, free, "Free")

    r = owner_client.post(FREE_ZERO, json={"system_ids": [free["system_id"]]})

    assert r.json()["updated_count"] == 1
    db_session.expire_all()
    entry = db_session.get(models.HGame, uuid.UUID(free["system_id"]))
    assert entry.price_original_tw == 0


def test_zero_skips_an_entry_only_another_account_holds_free(
    owner_client, db_session, other_user, franchise_for
):
    theirs = _game(owner_client, franchise_for, "Their Free", price_original_us="5.00")
    _copy(db_session, other_user, theirs, "Free")

    r = owner_client.post(FREE_ZERO, json={"system_ids": [theirs["system_id"]]})

    assert r.json()["updated_count"] == 0
    db_session.expire_all()
    entry = db_session.get(models.Game, uuid.UUID(theirs["system_id"]))
    assert entry.price_original_us == Decimal("5.00")


# ---------------------------------------------------------------------------
# Bought copies with no list price
# ---------------------------------------------------------------------------


def test_bought_scan_lists_copies_whose_game_has_no_list_price_anywhere(
    owner_client, db_session, owner_user, franchise_for
):
    unpriced = _game(owner_client, franchise_for, "Switch Exclusive")
    copy = _copy(
        db_session,
        owner_user,
        unpriced,
        "Bought",
        "Nintendo eShop",
        price_paid=Decimal("59.99"),
        price_currency="USD",
    )
    zero_priced = _h_game(
        owner_client,
        franchise_for, "Zero Priced H", price_original_us="0", price_original_jp="0"
    )
    _copy(db_session, owner_user, zero_priced, "Bought", "Other")
    one_region = _game(owner_client, franchise_for, "Has JP Price", price_original_jp="6800")
    _copy(db_session, owner_user, one_region, "Bought")
    free = _game(owner_client, franchise_for, "Free Unpriced")
    _copy(db_session, owner_user, free, "Free")

    body = owner_client.get(BOUGHT_SCAN).json()

    assert _ids(body["copies"]) == {unpriced["system_id"], zero_priced["system_id"]}
    assert body["count"] == 2
    row = next(r for r in body["copies"] if r["system_id"] == unpriced["system_id"])
    assert row == {
        "copy_id": str(copy.system_id),
        "system_id": unpriced["system_id"],
        "public_id": unpriced["public_id"],
        "media_type": "game",
        "name": "Switch Exclusive",
        "storefront": "Nintendo eShop",
        "copy_format": "Digital",
        "price_paid": "59.99",
        "price_currency": "USD",
    }
    h_row = next(r for r in body["copies"] if r["system_id"] == zero_priced["system_id"])
    assert h_row["media_type"] == "h-game"
    assert h_row["price_paid"] is None


def test_bought_scan_ignores_another_accounts_copy(
    owner_client, db_session, owner_user, other_user, franchise_for
):
    theirs = _game(owner_client, franchise_for, "Their Purchase")
    _copy(db_session, other_user, theirs, "Bought")
    mine = _game(owner_client, franchise_for, "My Purchase")
    _copy(db_session, owner_user, mine, "Bought")

    body = owner_client.get(BOUGHT_SCAN).json()

    assert _ids(body["copies"]) == {mine["system_id"]}


# ---------------------------------------------------------------------------
# Whose copies, and who may see an h-game
# ---------------------------------------------------------------------------


def test_the_checks_read_the_installation_owners_copies_whoever_asks(
    owner_client, admin_client, db_session, owner_user, other_user, franchise_for
):
    """The admin holds no copies; owner_user is the installation owner by the
    fallback. The guest's copy beside it is what the filter refuses."""
    mine = _game(owner_client, franchise_for, "Owner Free")
    _copy(db_session, owner_user, mine, "Free")
    theirs = _game(owner_client, franchise_for, "Guest Free")
    _copy(db_session, other_user, theirs, "Free")
    bought = _game(owner_client, franchise_for, "Owner Bought")
    _copy(db_session, owner_user, bought, "Bought")

    free = admin_client.get(FREE_SCAN).json()
    assert _ids(free["entries"]) == {mine["system_id"]}
    assert free["owner_found"] is True
    assert _ids(admin_client.get(BOUGHT_SCAN).json()["copies"]) == {bought["system_id"]}

    r = admin_client.post(FREE_ZERO, json={"system_ids": [mine["system_id"]]})
    assert r.json()["updated_count"] == 1


def test_with_no_installation_owner_nothing_is_listed(
    admin_client, db_session, other_user
):
    """A guest is never the installation owner, so only the admin and the
    guest exist and nobody is. The guest's Free and Bought copies are there to
    be listed, so an empty answer is the rule and not an empty table."""
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Nobody's", price_original_us=5)
    db_session.add(game)
    db_session.flush()
    entry = {"system_id": str(game.system_id)}
    _copy(db_session, other_user, entry, "Free")
    _copy(db_session, other_user, entry, "Bought", "Other")

    free = admin_client.get(FREE_SCAN).json()
    assert free["entries"] == [] and free["owner_found"] is False
    bought = admin_client.get(BOUGHT_SCAN).json()
    assert bought["copies"] == [] and bought["owner_found"] is False


def test_h_game_rows_are_left_out_for_a_mode_that_cannot_see_h_game(
    owner_client, mode_client, db_session, owner_user, franchise_for
):
    """Borderline cannot see H-Game; the h-game carries its required label
    (its create stamped it). The game beside it, and unrestricted seeing the
    h-game, are the mirrors."""
    game = _game(owner_client, franchise_for, "Visible Free")
    _copy(db_session, owner_user, game, "Free")
    h_game = _h_game(owner_client, franchise_for, "Hidden Free")
    _copy(db_session, owner_user, h_game, "Free")
    _copy(db_session, owner_user, h_game, "Bought", "Other")

    borderline = mode_client("borderline")
    assert _ids(borderline.get(FREE_SCAN).json()["entries"]) == {game["system_id"]}
    assert borderline.get(BOUGHT_SCAN).json()["copies"] == []
    r = borderline.post(FREE_ZERO, json={"system_ids": [h_game["system_id"]]})
    assert r.json()["updated_count"] == 0

    unrestricted = mode_client("unrestricted")
    assert _ids(unrestricted.get(FREE_SCAN).json()["entries"]) == {
        game["system_id"], h_game["system_id"],
    }
    assert _ids(unrestricted.get(BOUGHT_SCAN).json()["copies"]) == {h_game["system_id"]}
