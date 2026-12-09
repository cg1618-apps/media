"""
The caller's own copies of a game or h-game, under /api/me/copies: behind
self.list, reading and writing the caller's rows only, with the checks the
Add / Modify form's `copies` payload gets.

Each refusal test asserts the mirror with the same setup: a guest refused
where a member succeeds; a non-game media entry refused where a game
succeeds; an h-game hidden in one mode and reachable in the next; a second
account's copy untouched where the caller's changes.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.security import get_password_hash
from tests.api.conftest import role_id_for

STEAM = {"storefront": "Steam", "ownership": "Owned", "copy_format": "Digital"}


def url(media_id):
    return f"/api/me/copies/{media_id}"


def put(client, media_id, copies):
    return client.put(url(media_id), json={"copies": copies})


@pytest.fixture
def a_game(owner_client, franchise_for):
    response = owner_client.post(
        "/api/game/",
        json={
            "game_name_en": "Copies Route Game",
            "franchise_id": str(franchise_for("game").system_id),
        },
    )
    assert response.status_code == 201, response.text
    return uuid.UUID(response.json()["system_id"])


@pytest.fixture
def an_h_game(owner_client, franchise_for):
    response = owner_client.post(
        "/api/h-game/",
        json={
            "h_game_name_cn": "Copies Route H-Game",
            "franchise_id": str(franchise_for("h-game").system_id),
        },
    )
    assert response.status_code == 201, response.text
    return uuid.UUID(response.json()["system_id"])


@pytest.fixture
def plain_member(db_session):
    """A signed-in account on the `user` role with no mode yet."""
    user = models.User(
        id=uuid.uuid4(),
        username="copies_member",
        hashed_password=get_password_hash("x"),
        role_id=role_id_for(db_session, "user"),
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def someone_elses_copy(db_session, a_game):
    other = models.User(
        id=uuid.uuid4(),
        username="copies_route_other",
        hashed_password=get_password_hash("x"),
        role_id=role_id_for(db_session, "user"),
    )
    db_session.add(other)
    db_session.flush()
    row = models.GameCopy(
        system_id=uuid.uuid4(),
        user_id=other.id,
        game_id=a_game,
        storefront="GOG",
        ownership="Owned",
        copy_format="Digital",
    )
    db_session.add(row)
    db_session.flush()
    return row


def _rows(db_session, user, game_id):
    db_session.expire_all()
    return (
        db_session.query(models.GameCopy)
        .filter(models.GameCopy.game_id == game_id, models.GameCopy.user_id == user.id)
        .order_by(models.GameCopy.position)
        .all()
    )


def test_a_member_writes_and_reads_its_own_copies(
    user_client, db_session, plain_user, a_game
):
    assert user_client.get(url(a_game)).json() == {
        "media_id": str(a_game),
        "copies": [],
    }

    r = put(user_client, a_game, [{**STEAM, "price_paid": "19.99",
                                   "price_currency": "USD",
                                   "acquired_date": "2024-05", "position": 1}])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["media_id"] == str(a_game)
    assert [c["storefront"] for c in body["copies"]] == ["Steam"]
    assert body["copies"][0]["acquired_date"] == "2024-05"

    rows = _rows(db_session, plain_user, a_game)
    assert [(r.storefront, r.user_id) for r in rows] == [("Steam", plain_user.id)]
    assert user_client.get(url(a_game)).json() == body


def test_a_row_with_its_system_id_is_updated_not_duplicated(
    user_client, db_session, plain_user, a_game
):
    first = put(user_client, a_game, [STEAM]).json()["copies"][0]
    r = put(user_client, a_game, [{**first, "remark": "boxed"}])
    assert r.status_code == 200, r.text
    rows = _rows(db_session, plain_user, a_game)
    assert [(str(r.system_id), r.remark) for r in rows] == [(first["system_id"], "boxed")]


def test_an_omitted_row_is_deleted_and_an_empty_list_clears(
    user_client, db_session, plain_user, a_game
):
    copies = put(user_client, a_game, [STEAM, {**STEAM, "storefront": "GOG"}]).json()
    keep = copies["copies"][0]
    put(user_client, a_game, [keep])
    assert [str(r.system_id) for r in _rows(db_session, plain_user, a_game)] == [
        keep["system_id"]
    ]
    r = put(user_client, a_game, [])
    assert r.status_code == 200, r.text
    assert r.json()["copies"] == []
    assert _rows(db_session, plain_user, a_game) == []


def test_two_copies_of_one_edition_are_kept(user_client, db_session, plain_user, a_game):
    """As the form's write: one account may hold a gift copy beside its own."""
    r = put(user_client, a_game, [STEAM, {**STEAM, "acquisition": "Gifted"}])
    assert r.status_code == 200, r.text
    assert len(_rows(db_session, plain_user, a_game)) == 2


def test_another_accounts_copies_are_neither_shown_nor_touched(
    user_client, db_session, a_game, someone_elses_copy
):
    assert user_client.get(url(a_game)).json()["copies"] == []
    # Naming the other account's row by id inserts a row of the caller's own;
    # it does not reach the other account's.
    r = put(user_client, a_game, [{**STEAM, "system_id": str(someone_elses_copy.system_id)}])
    assert r.status_code == 200, r.text
    assert r.json()["copies"][0]["system_id"] != str(someone_elses_copy.system_id)
    put(user_client, a_game, [])
    db_session.expire_all()
    kept = db_session.get(models.GameCopy, someone_elses_copy.system_id)
    assert kept is not None and kept.storefront == "GOG"


def test_a_guest_is_refused(client, user_client, a_game):
    assert client.get(url(a_game)).status_code == 401
    assert put(client, a_game, [STEAM]).status_code == 401
    # The mirror: a member on the same media entry.
    assert put(user_client, a_game, [STEAM]).status_code == 200


def test_the_admin_keeps_no_copies(admin_client, user_client, a_game):
    """The admin's root flag never passes a self.* permission."""
    assert put(admin_client, a_game, [STEAM]).status_code == 401
    assert put(user_client, a_game, [STEAM]).status_code == 200


def test_a_media_entry_of_another_type_is_404(user_client, sample_anime, a_game):
    assert user_client.get(url(sample_anime.system_id)).status_code == 404
    assert put(user_client, sample_anime.system_id, [STEAM]).status_code == 404
    assert put(user_client, a_game, [STEAM]).status_code == 200


def test_an_unknown_media_id_is_404(user_client):
    assert put(user_client, uuid.uuid4(), [STEAM]).status_code == 404


def test_a_hidden_h_game_is_404(mode_client, plain_member, an_h_game, db_session):
    hidden = mode_client("borderline", user=plain_member)
    assert hidden.get(url(an_h_game)).status_code == 404
    assert put(hidden, an_h_game, [STEAM]).status_code == 404
    assert _rows(db_session, plain_member, an_h_game) == []

    shown = mode_client("unrestricted", user=plain_member)
    r = put(shown, an_h_game, [STEAM])
    assert r.status_code == 200, r.text
    assert len(_rows(db_session, plain_member, an_h_game)) == 1


def test_a_fixed_choice_off_its_list_is_refused(user_client, db_session, plain_user, a_game):
    r = put(user_client, a_game, [{**STEAM, "storefront": "Not A Storefront"}])
    assert r.status_code == 422, r.text
    assert _rows(db_session, plain_user, a_game) == []
    assert put(user_client, a_game, [STEAM]).status_code == 200


def test_a_malformed_acquired_date_is_refused(user_client, a_game):
    r = put(user_client, a_game, [{**STEAM, "acquired_date": "17/05/2024"}])
    assert r.status_code == 422, r.text
    r = put(user_client, a_game, [{**STEAM, "acquired_date": "2024-05-17"}])
    assert r.status_code == 200, r.text


def test_the_body_must_carry_the_copies_key(user_client, a_game):
    assert user_client.put(url(a_game), json={}).status_code == 422
    assert user_client.put(url(a_game), json={"copies": []}).status_code == 200


def test_the_entry_read_shows_what_the_route_wrote(user_client, a_game):
    """The detail page's read-only Copies section reads the entry's copies."""
    put(user_client, a_game, [STEAM])
    entry = user_client.get(f"/api/game/{a_game}").json()
    assert [c["storefront"] for c in entry["copies"]] == ["Steam"]
    assert entry["ownership"] == "Owned"
