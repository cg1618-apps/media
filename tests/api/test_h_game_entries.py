"""
The h-game media type: CRUD, its vocabularies, the DLC chain, purchase
records, the required label, the franchise family, and who may see an entry.

Every refusal test here reads an entry that CARRIES the `h-game` label - the
label is attached by the server on every write, and each refusal asserts it is
there first - so the hidden set is never empty and the gate has something to
refuse. Each refusal is paired with its mirror: `owner_client` sits in
`unrestricted`, which carries every label, and reads the same entry back.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app import models
from app.services.domain.content_labels import (
    label_keys_for_entry,
    label_keys_for_franchise,
)
from app.services.domain.gated_labels import ensure_franchise_labels
from app.services.domain.hierarchy import resolve_franchise
from app.services.rbac import cache as rbac_cache
from app.services.rbac.seed_modes import ensure_access_mode_seed
from app.services.security import get_password_hash
from tests.api.conftest import role_id_for

ROUTE = "/api/h-game"
LABEL = "h-game"
TITLE = "Zvornik Hidden H-Game"

# Every Add and Modify names its franchise; `h_game_franchise` fills this in.
FRANCHISE = {}


@pytest.fixture(autouse=True)
def h_game_franchise(db_session, franchise_for):
    """An H-Game franchise carrying its labels, as one made on /franchise does."""
    franchise = franchise_for("h-game")
    ensure_franchise_labels(db_session, franchise)
    FRANCHISE["franchise_id"] = str(franchise.system_id)
    return franchise


def _create(owner_client, **fields):
    payload = {"h_game_name_cn": TITLE, **FRANCHISE, **fields}
    response = owner_client.post(f"{ROUTE}/", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _db_entry(db_session, body) -> models.HGame:
    return db_session.get(models.HGame, uuid.UUID(body["system_id"]))


@pytest.fixture
def plain_member(db_session):
    """A signed-in account with no mode yet; mode_client gives it one."""
    user = models.User(
        id=uuid.uuid4(),
        username="hgame_member",
        hashed_password=get_password_hash("x"),
        role_id=role_id_for(db_session, "user"),
    )
    db_session.add(user)
    db_session.flush()
    return user


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------


def test_an_entry_round_trips(owner_client):
    body = _create(
        owner_client,
        h_game_name_jp="日本語タイトル",
        h_game_name_roman="Nihongo",
        series_number=2,
        playstyle="RPG",
        game_type="Base Game",
        release_status="Released",
        release_date="2024-05",
        current_patch="1.2",
        completion_level="Main Story",
        all_endings="No",
        all_cg="Yes",
        steam_progress_sync=True,
        achievements_earned=3,
        achievements_total=10,
        hltb_main=12.5,
        price_original_jp="2200.00",
        language_availability="官方中文",
        dialogue_audio=["H場景", "一般對話"],
        sound_effect=["H場景"],
        h_presentation=["直接互動", "靜態"],
        art_style=["Live2D", "2D"],
        h_art_style=["3D模型", "2D"],
        platform=["DLsite", "Steam"],
        igdb_link="https://www.igdb.com/games/x",
        dlsite_link_jp="https://www.dlsite.com/maniax/work/=/product_id/RJ1.html",
        dlsite_link_tw="https://www.dlsite.com/home-tw/work/=/product_id/RJ1.html",
    )
    fetched = owner_client.get(f"{ROUTE}/{body['public_id']}").json()
    assert fetched["display_name"] == TITLE
    assert fetched["playstyle"] == "RPG"
    assert fetched["series_number"] == 2
    assert fetched["all_cg"] == "Yes"
    assert fetched["language_availability"] == "官方中文"
    assert "animation_availability" not in fetched
    # Kept in vocabulary order, whatever order they were ticked in.
    assert fetched["dialogue_audio"] == ["一般對話", "H場景"]
    assert fetched["sound_effect"] == ["H場景"]
    assert fetched["h_presentation"] == ["靜態", "直接互動"]
    assert fetched["art_style"] == ["2D", "Live2D"]
    assert fetched["h_art_style"] == ["2D", "3D模型"]
    assert fetched["platform"] == ["Steam", "DLsite"]
    assert fetched["dlsite_link_tw"].endswith("RJ1.html")
    assert fetched["playing_status"] == "Might Play"
    # Game's dropped columns are not part of the type.
    for dropped in ("hours_played", "metacritic_score", "all_achievements", "all_collected"):
        assert dropped not in fetched


def test_display_name_falls_back_as_game_does(owner_client):
    body = _create(owner_client, h_game_name_cn=None, h_game_name_roman="Romaji")
    assert body["display_name"] == "Romaji"


def test_a_list_is_deduplicated_and_empty_is_an_answer(owner_client):
    body = _create(owner_client, platform=["Steam", "Steam"], h_presentation=[])
    assert body["platform"] == ["Steam"]
    assert body["h_presentation"] == []
    assert body["dialogue_audio"] is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("playstyle", "FPS"),
        ("language_availability", "English"),
        ("dialogue_audio", ["Moaning"]),
        ("sound_effect", ["Moaning"]),
        ("h_presentation", ["靜圖"]),
        ("h_art_style", ["Watercolour"]),
        ("art_style", ["HD"]),
        ("platform", ["PlayStation"]),
        ("platform", "Steam"),
        ("usefulness", "very"),
    ],
)
def test_the_vocabularies_are_checked_on_create(owner_client, field, value):
    response = owner_client.post(
        f"{ROUTE}/", json={"h_game_name_cn": TITLE, **FRANCHISE, field: value}
    )
    assert response.status_code == 422


def test_the_vocabularies_are_checked_on_update(owner_client):
    body = _create(owner_client)
    response = owner_client.put(f"{ROUTE}/{body['system_id']}", json={"platform": ["Xbox"]})
    assert response.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [{"playstyle": "FPS"}, {"platform": ["Xbox"]}, {"usefulness": "very"}],
)
def test_the_vocabularies_are_checked_on_the_tracker_patch(owner_client, payload):
    body = _create(owner_client)
    response = owner_client.patch(f"{ROUTE}/{body['system_id']}", json=payload)
    assert response.status_code == 422


def test_the_tracker_patch_orders_a_list(owner_client):
    body = _create(owner_client)
    response = owner_client.patch(
        f"{ROUTE}/{body['system_id']}", json={"platform": ["Other", "Nintendo"]}
    )
    assert response.status_code == 200, response.text
    assert response.json()["platform"] == ["Nintendo", "Other"]


def test_the_personal_fields_land_on_the_list_row(owner_client, db_session, owner_user):
    body = _create(owner_client)
    response = owner_client.patch(
        f"{ROUTE}/{body['system_id']}",
        json={"playing_status": "Active Playing", "my_rating": "A", "usefulness": "實用"},
    )
    assert response.status_code == 200, response.text
    row = (
        db_session.query(models.UserMediaList)
        .filter_by(user_id=owner_user.id, media_id=uuid.UUID(body["system_id"]))
        .one()
    )
    assert (row.status, row.my_rating, row.usefulness) == ("Active Playing", "A", "實用")
    assert response.json()["usefulness"] == "實用"


def test_my_list_put_checks_usefulness(owner_client, mode_client, plain_member):
    """/api/me/list runs the same per-type list hook as the entry routes."""
    body = _create(owner_client)
    member = mode_client("unrestricted", user=plain_member)
    url = f"/api/me/list/{body['system_id']}"
    response = member.put(url, json={"usefulness": "bogus"})
    assert response.status_code == 422, response.text
    # The mirror: a value from the vocabulary is accepted on the same path.
    response = member.put(url, json={"usefulness": "實用"})
    assert response.status_code == 200, response.text
    assert response.json()["usefulness"] == "實用"


def test_complete_marks_the_list_row(owner_client):
    body = _create(owner_client)
    response = owner_client.post(f"{ROUTE}/{body['system_id']}/complete")
    assert response.status_code == 200
    assert response.json()["playing_status"] == "Completed"


def test_delete_removes_the_entry(owner_client, db_session):
    body = _create(owner_client)
    response = owner_client.delete(f"{ROUTE}/{body['system_id']}")
    assert response.status_code == 200
    assert _db_entry(db_session, body) is None
    assert db_session.get(models.Media, uuid.UUID(body["system_id"])) is None
    assert db_session.query(models.DeletedRecord).filter_by(type="H-Game").count() == 1


# ---------------------------------------------------------------------------
# DLC chain
# ---------------------------------------------------------------------------


def test_a_dlc_names_its_base_game(owner_client):
    base = _create(owner_client, game_type="Base Game")
    dlc = _create(
        owner_client,
        h_game_name_cn="Zvornik DLC",
        game_type="DLC",
        base_game_id=base["system_id"],
    )
    fetched = owner_client.get(f"{ROUTE}/{dlc['public_id']}").json()
    assert fetched["base_game"]["system_id"] == base["system_id"]
    assert fetched["base_game"]["public_id"] == base["public_id"]
    assert fetched["base_game"]["display_name"] == TITLE


def test_deleting_the_base_game_keeps_the_dlc(owner_client, db_session):
    base = _create(owner_client, game_type="Base Game")
    dlc = _create(
        owner_client, h_game_name_cn="Zvornik DLC", game_type="DLC", base_game_id=base["system_id"]
    )
    assert owner_client.delete(f"{ROUTE}/{base['system_id']}").status_code == 200
    entry = _db_entry(db_session, dlc)
    db_session.refresh(entry)
    assert entry.base_game_id is None


def test_a_base_game_cannot_have_a_parent(db_session):
    parent = models.HGame(h_game_name_cn="p")
    db_session.add(parent)
    db_session.flush()
    child = models.HGame(h_game_name_cn="c", game_type="Base Game", base_game_id=parent.system_id)
    db_session.add(child)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


# ---------------------------------------------------------------------------
# Purchase records, shared with Game
# ---------------------------------------------------------------------------
# Written through `super_client`: a copy is a personal-ownership row, so the
# writer needs `self.list`, which the root admin never holds implicitly.

COPY = {
    "storefront": "Other",
    "ownership": "Owned",
    "copy_format": "Digital",
    "price_paid": "12.00",
    "price_currency": "JPY",
}


def test_copies_are_written_and_read_on_an_h_game(super_client, db_session):
    body = _create(super_client, copies=[COPY])
    assert [c["storefront"] for c in body["copies"]] == ["Other"]
    assert body["ownership"] == "Owned"
    rows = db_session.query(models.GameCopy).filter_by(game_id=uuid.UUID(body["system_id"])).all()
    assert len(rows) == 1


def test_the_ownership_filter_works_on_h_game(super_client):
    owned = _create(super_client, copies=[COPY])
    _create(super_client, h_game_name_cn="Zvornik Unowned")
    listed = super_client.get(f"{ROUTE}/", params={"ownership": "Owned"}).json()
    assert [e["system_id"] for e in listed] == [owned["system_id"]]


def test_copies_still_work_on_a_game(super_client, franchise_for):
    """The mirror: moving the FK to `media` keeps Game's copies intact."""
    response = super_client.post(
        "/api/game/",
        json={
            "game_name_en": "Zvornik Game",
            "franchise_id": str(franchise_for("game").system_id),
            "copies": [COPY],
        },
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert [c["storefront"] for c in body["copies"]] == ["Other"]
    listed = super_client.get("/api/game/", params={"ownership": "Owned"}).json()
    assert body["system_id"] in [e["system_id"] for e in listed]


def test_deleting_an_h_game_deletes_its_copies(super_client, db_session):
    body = _create(super_client, copies=[COPY])
    entry_id = uuid.UUID(body["system_id"])
    assert db_session.query(models.GameCopy).filter_by(game_id=entry_id).count() == 1
    assert super_client.delete(f"{ROUTE}/{entry_id}").status_code == 200
    db_session.expire_all()
    assert db_session.query(models.GameCopy).filter_by(game_id=entry_id).count() == 0


# ---------------------------------------------------------------------------
# The label: stamped on every write path, never removable
# ---------------------------------------------------------------------------


def test_create_stamps_the_label(owner_client, db_session):
    body = _create(owner_client)
    assert label_keys_for_entry(db_session, uuid.UUID(body["system_id"])) == [LABEL, "nsfw"]
    assert [label["key"] for label in body["content_labels"]] == [LABEL, "nsfw"]


def test_update_and_patch_restore_a_label_removed_behind_the_api(owner_client, db_session):
    body = _create(owner_client)
    entry_id = uuid.UUID(body["system_id"])
    for method, payload in (("put", {"h_game_name_en": "x"}), ("patch", {"current_patch": "2"})):
        db_session.query(models.MediaContentLabel).filter_by(media_id=entry_id).delete()
        db_session.flush()
        assert label_keys_for_entry(db_session, entry_id) == []
        response = getattr(owner_client, method)(f"{ROUTE}/{entry_id}", json=payload)
        assert response.status_code == 200, response.text
        assert label_keys_for_entry(db_session, entry_id) == [LABEL, "nsfw"], method


def test_the_label_endpoint_refuses_to_remove_it(owner_client, db_session):
    body = _create(owner_client)
    response = owner_client.put(
        f"/api/content-labels/entry/h-game/{body['system_id']}", json={"label_keys": []}
    )
    assert response.status_code == 422
    assert label_keys_for_entry(db_session, uuid.UUID(body["system_id"])) == [LABEL, "nsfw"]


def test_the_label_endpoint_accepts_a_set_that_keeps_it(owner_client, db_session, nsfw_label):
    body = _create(owner_client)
    response = owner_client.put(
        f"/api/content-labels/entry/h-game/{body['system_id']}",
        json={"label_keys": [LABEL, "nsfw"]},
    )
    assert response.status_code == 200, response.text
    assert label_keys_for_entry(db_session, uuid.UUID(body["system_id"])) == [LABEL, "nsfw"]


def test_an_h_comic_label_does_not_stand_in_for_the_h_game_one(owner_client):
    """Each gated type requires its own label, not any gated label. The set
    keeps nsfw, so the only rule it can break is the gated type's."""
    body = _create(owner_client)
    response = owner_client.put(
        f"/api/content-labels/entry/h-game/{body['system_id']}",
        json={"label_keys": ["h-comic", "nsfw"]},
    )
    assert response.status_code == 422
    assert "'h-game' label" in response.json()["detail"]


def test_the_required_label_cannot_be_deleted(owner_client, db_session):
    """Labels are code: there is no route that deletes one, so the label an
    entry of this type requires survives an admin's attempt."""
    label = db_session.query(models.ContentLabel).filter_by(key=LABEL).one()
    response = owner_client.delete(f"/api/content-labels/{label.system_id}")
    assert response.status_code in (404, 405)
    assert db_session.query(models.ContentLabel).filter_by(key=LABEL).count() == 1


# ---------------------------------------------------------------------------
# Who sees it
# ---------------------------------------------------------------------------


@pytest.fixture
def labelled_h_game(owner_client, db_session):
    body = _create(owner_client)
    # The set the gate computes over is not empty: the entry carries the label.
    assert label_keys_for_entry(db_session, uuid.UUID(body["system_id"])) == [LABEL, "nsfw"]
    return body


def test_a_guest_gets_404_on_the_detail(client, labelled_h_game):
    assert client.get(f"{ROUTE}/{labelled_h_game['public_id']}").status_code == 404


def test_a_guest_does_not_find_it_in_the_list(client, labelled_h_game):
    listed = client.get(f"{ROUTE}/").json()
    assert all(e["system_id"] != labelled_h_game["system_id"] for e in listed)


def test_a_safe_mode_searcher_does_not_find_it(guest_reader, labelled_h_game):
    body = guest_reader.get("/api/search/", params={"q": "Zvornik"}).json()
    # Not even an empty bucket: that would say the type exists.
    assert "h-game" not in body["results"]


def test_unrestricted_sees_it_everywhere(owner_client, labelled_h_game):
    """The mirror of the three refusals above."""
    assert owner_client.get(f"{ROUTE}/{labelled_h_game['public_id']}").status_code == 200
    listed = owner_client.get(f"{ROUTE}/").json()
    assert any(e["system_id"] == labelled_h_game["system_id"] for e in listed)
    body = owner_client.get("/api/search/", params={"q": "Zvornik"}).json()
    assert [e["system_id"] for e in body["results"]["h-game"]] == [labelled_h_game["system_id"]]


@pytest.mark.parametrize("mode_key", ["safe", "normal", "borderline"])
def test_the_narrower_modes_get_404(mode_client, plain_member, labelled_h_game, mode_key):
    viewer = mode_client(mode_key, user=plain_member)
    assert viewer.get(f"{ROUTE}/{labelled_h_game['public_id']}").status_code == 404
    listed = viewer.get(f"{ROUTE}/").json()
    assert all(e["system_id"] != labelled_h_game["system_id"] for e in listed)


def test_the_unrestricted_mode_sees_it(mode_client, plain_member, labelled_h_game):
    """The mirror, through the same mode-client path as the refusals."""
    viewer = mode_client("unrestricted", user=plain_member)
    assert viewer.get(f"{ROUTE}/{labelled_h_game['public_id']}").status_code == 200


def test_only_unrestricted_carries_the_h_game_label(db_session):
    """Re-running the seed - a boot - must not hand `borderline` the label."""
    label = db_session.query(models.ContentLabel).filter_by(key=LABEL).one()
    ensure_access_mode_seed(db_session)
    rbac_cache.bump()
    carrying = {
        mode.key
        for mode in db_session.query(models.AccessMode)
        if label.system_id in rbac_cache.mode_sets(db_session, mode.system_id).label_ids
    }
    assert carrying == {"unrestricted"}


def test_me_names_h_game_for_unrestricted(owner_client):
    assert "h-game" in owner_client.get("/api/auth/me").json()["visible_gated_types"]


def test_me_names_nothing_for_borderline(mode_client, plain_member):
    viewer = mode_client("borderline", user=plain_member)
    assert viewer.get("/api/auth/me").json()["visible_gated_types"] == []


# ---------------------------------------------------------------------------
# Franchises: the restricted family
# ---------------------------------------------------------------------------


def _franchise(db_session, franchise_type, name="Fate"):
    franchise = models.Franchise(
        system_id=uuid.uuid4(), franchise_type=franchise_type, franchise_name_en=name
    )
    db_session.add(franchise)
    db_session.flush()
    return franchise


def test_an_auto_created_franchise_is_typed_and_labelled(db_session):
    """The Pull's name search, which is the only place one is created."""
    franchise_id = resolve_franchise(db_session, None, {"cn": TITLE}, "h-game")
    franchise = db_session.get(models.Franchise, franchise_id)
    assert franchise.franchise_type == "H-Game"
    assert label_keys_for_franchise(db_session, franchise.system_id) == [LABEL, "nsfw"]


# The restricted family is H-Comic, Hentai and H-Game together, so an h-game
# shares a franchise with h-comics and hentai and with nothing mainstream.
# Every refusal below names a franchise that exists and is of the mainstream
# family (`Game`, `Anime`), so there is something to refuse; each is paired with
# the same write into a franchise of the restricted family, which succeeds.
# Matching by name is the Pull's (resolve_franchise); a write route names its
# franchise by id.
MAINSTREAM_TYPES = ["Game", "Anime"]
RESTRICTED_TYPES = ["H-Game", "H-Comic", "Hentai", "H-Comic, Hentai, H-Game"]


@pytest.mark.parametrize("other_type", MAINSTREAM_TYPES)
def test_an_h_game_never_attaches_by_name_to_a_mainstream_franchise(db_session, other_type):
    other = _franchise(db_session, other_type)
    franchise_id = resolve_franchise(db_session, None, {"en": "Fate"}, "h-game")
    assert str(franchise_id) != str(other.system_id)
    created = db_session.get(models.Franchise, franchise_id)
    assert created.franchise_type == "H-Game"


@pytest.mark.parametrize("own_type", RESTRICTED_TYPES)
def test_an_h_game_attaches_by_name_to_a_restricted_franchise(db_session, own_type):
    """The mirror: the resolver does match, anywhere in its own family."""
    own = _franchise(db_session, own_type)
    assert resolve_franchise(db_session, None, {"en": "Fate"}, "h-game") == own.system_id


def test_an_h_comic_attaches_by_name_to_an_h_game_franchise(db_session):
    own = _franchise(db_session, "H-Game")
    assert resolve_franchise(db_session, None, {"en": "Fate"}, "h-comic") == own.system_id


def test_a_game_never_attaches_by_name_to_an_h_game_franchise(db_session):
    own = _franchise(db_session, "H-Game")
    assert resolve_franchise(db_session, None, {"en": "Fate"}, "game") != own.system_id


@pytest.mark.parametrize("other_type", MAINSTREAM_TYPES)
def test_a_mainstream_franchise_named_by_id_is_refused(owner_client, db_session, other_type):
    other = _franchise(db_session, other_type)
    response = owner_client.post(
        f"{ROUTE}/", json={"h_game_name_cn": TITLE, "franchise_id": str(other.system_id)}
    )
    assert response.status_code == 422
    assert db_session.query(models.HGame).filter_by(franchise_id=other.system_id).count() == 0


@pytest.mark.parametrize("own_type", RESTRICTED_TYPES)
def test_a_restricted_franchise_named_by_id_is_accepted(owner_client, db_session, own_type):
    """The mirror of the by-id refusal: an h-game may sit in an H-Comic or a
    Hentai franchise as well as an H-Game one."""
    own = _franchise(db_session, own_type)
    body = _create(owner_client, franchise_id=str(own.system_id))
    assert body["franchise_id"] == str(own.system_id)


def test_an_h_game_franchise_named_by_id_from_a_game_is_refused(owner_client, db_session):
    own = _franchise(db_session, "H-Game")
    response = owner_client.post(
        "/api/game/", json={"game_name_en": "Fate", "franchise_id": str(own.system_id)}
    )
    assert response.status_code == 422


def test_an_h_game_franchise_named_by_id_from_an_h_comic_is_accepted(owner_client, db_session):
    """The mirror: the h-comic is of the same family."""
    own = _franchise(db_session, "H-Game")
    response = owner_client.post(
        "/api/h-comic/",
        json={"h_comic_name_en": "Fate", "region": "JP", "franchise_id": str(own.system_id)},
    )
    assert response.status_code == 201, response.text
    assert response.json()["franchise_id"] == str(own.system_id)


@pytest.mark.parametrize("franchise_type", ["Game, H-Game", "Anime, H-Game"])
def test_a_franchise_mixing_h_game_with_a_mainstream_type_is_refused(
    owner_client, db_session, franchise_type
):
    response = owner_client.post(
        "/api/franchise/",
        json={"franchise_name_en": "Zvornik Mixed", "franchise_type": franchise_type},
    )
    assert response.status_code == 422
    assert (
        db_session.query(models.Franchise).filter_by(franchise_name_en="Zvornik Mixed").count()
        == 0
    )


@pytest.mark.parametrize("franchise_type", ["H-Comic, H-Game", "H-Comic, Hentai, H-Game"])
def test_a_franchise_of_the_whole_restricted_family_is_accepted(
    owner_client, db_session, franchise_type
):
    """The mirror: every type of the family may share one franchise, and it
    carries the label of each one it names."""
    response = owner_client.post(
        "/api/franchise/",
        json={"franchise_name_en": "Zvornik Doujin", "franchise_type": franchise_type},
    )
    assert response.status_code == 200, response.text
    expected = {
        "H-Comic, H-Game": ["h-comic", "h-game", "nsfw"],
        "H-Comic, Hentai, H-Game": ["h-comic", "h-game", "hentai", "nsfw"],
    }[franchise_type]
    assert (
        sorted(label_keys_for_franchise(db_session, uuid.UUID(response.json()["system_id"])))
        == expected
    )


@pytest.mark.parametrize("method", ["put", "patch"])
def test_a_franchise_holding_an_h_game_cannot_be_retyped_out_of_its_family(
    owner_client, method
):
    body = _create(owner_client)
    for other in MAINSTREAM_TYPES:
        response = getattr(owner_client, method)(
            f"/api/franchise/{body['franchise_id']}", json={"franchise_type": other}
        )
        assert response.status_code == 422, other


@pytest.mark.parametrize("method", ["put", "patch"])
def test_a_franchise_holding_an_h_game_can_be_retyped_within_its_family(
    owner_client, method
):
    """The mirror: the refusal above is about the family."""
    body = _create(owner_client)
    for other in ("H-Comic", "H-Comic, Hentai, H-Game"):
        response = getattr(owner_client, method)(
            f"/api/franchise/{body['franchise_id']}", json={"franchise_type": other}
        )
        assert response.status_code == 200, (other, response.text)


@pytest.mark.parametrize("method", ["put", "patch"])
def test_a_franchise_holding_a_game_cannot_be_retyped_into_h_game(
    owner_client, franchise_for, method
):
    game = owner_client.post(
        "/api/game/",
        json={
            "game_name_en": "Zvornik Retype",
            "franchise_id": str(franchise_for("game").system_id),
        },
    ).json()
    response = getattr(owner_client, method)(
        f"/api/franchise/{game['franchise_id']}", json={"franchise_type": "H-Game"}
    )
    assert response.status_code == 422


@pytest.mark.parametrize("method", ["put", "patch"])
def test_an_empty_franchise_can_become_h_game(owner_client, db_session, method):
    """The mirror: the refusals above are about the entries held."""
    empty = _franchise(db_session, "Game", name="Zvornik Empty")
    response = getattr(owner_client, method)(
        f"/api/franchise/{empty.system_id}", json={"franchise_type": "H-Game"}
    )
    assert response.status_code == 200, response.text
    assert label_keys_for_franchise(db_session, empty.system_id) == [LABEL, "nsfw"]


def test_a_franchise_created_with_the_type_carries_the_label(owner_client, db_session):
    created = owner_client.post(
        "/api/franchise/", json={"franchise_name_en": "Zvornik G", "franchise_type": "H-Game"}
    ).json()
    assert label_keys_for_franchise(db_session, uuid.UUID(created["system_id"])) == [LABEL, "nsfw"]


def test_an_h_game_franchise_hides_from_a_guest(client, owner_client, db_session):
    body = _create(owner_client)
    franchise_id = body["franchise_id"]
    assert label_keys_for_franchise(db_session, uuid.UUID(franchise_id)) == [LABEL, "nsfw"]
    assert client.get(f"/api/franchise/{franchise_id}").status_code == 404
    assert owner_client.get(f"/api/franchise/{franchise_id}").status_code == 200


def test_the_franchise_label_cannot_be_removed(owner_client, db_session):
    body = _create(owner_client)
    response = owner_client.put(
        f"/api/content-labels/franchise/{body['franchise_id']}", json={"label_keys": []}
    )
    assert response.status_code == 422
    assert label_keys_for_franchise(db_session, uuid.UUID(body["franchise_id"])) == [LABEL, "nsfw"]


# ---------------------------------------------------------------------------
# Duplicates, plan-next
# ---------------------------------------------------------------------------


def test_duplicates_key_on_series_number(db_session, sample_franchise):
    from app.services.domain.duplicates import find_all_duplicates, find_duplicate_h_game

    def add(number, name):
        entry = models.HGame(
            franchise_id=sample_franchise.system_id, series_number=number, h_game_name_cn=name
        )
        db_session.add(entry)
        return entry

    a = add(1, "Same")
    b = add(1, "same")
    add(2, "Same")  # another number in the series: not a duplicate
    db_session.flush()

    clusters = find_duplicate_h_game(db_session)
    assert len(clusters) == 1
    assert {row["system_id"] for row in clusters[0]} == {str(a.system_id), str(b.system_id)}
    assert "h_game" in find_all_duplicates(db_session)


def test_plan_next_flags_play_next_and_to_replay(owner_client):
    body = _create(owner_client)
    response = owner_client.put(
        f"{ROUTE}/{body['system_id']}", json={"play_next": True, "to_replay": True}
    )
    assert response.status_code == 200, response.text
    assert response.json()["play_next"] is True
    assert response.json()["to_replay"] is True


def test_the_igdb_search_is_catalogue_editors_only(client, owner_client, monkeypatch):
    from app.routers import h_game as h_game_router

    monkeypatch.setattr(
        h_game_router,
        "search_igdb_games",
        lambda q, limit: [{"external_id": "1", "title": q}],
    )
    assert client.get(f"{ROUTE}/search-igdb", params={"q": "x"}).status_code in (401, 403)
    response = owner_client.get(f"{ROUTE}/search-igdb", params={"q": "x"})
    assert response.status_code == 200
    assert response.json() == [
        {
            "external_id": "1",
            "link": None,
            "title": "x",
            "title_alt": None,
            "year": None,
            "detail": None,
            "cover_url": None,
        }
    ]


def test_an_igdb_search_failure_is_a_502(owner_client, monkeypatch):
    from app.routers import h_game as h_game_router
    from app.services.integrations.external_search import ExternalSearchError

    def failing(q, limit):
        raise ExternalSearchError("IGDB could not be reached.")

    monkeypatch.setattr(h_game_router, "search_igdb_games", failing)
    response = owner_client.get(f"{ROUTE}/search-igdb", params={"q": "x"})
    assert response.status_code == 502
    assert response.json()["detail"] == "IGDB could not be reached."


@pytest.fixture
def stub_igdb(monkeypatch):
    """Both IGDB picker calls, recording each one so a refusal can prove it
    stopped before IGDB was asked."""
    from app.routers import h_game as h_game_router

    calls = []

    def search(q, limit):
        calls.append(("search", q))
        return [{"external_id": "1", "title": q}]

    def names(igdb_id):
        calls.append(("names", igdb_id))
        return {"name_cn": None, "name_jp": None}

    monkeypatch.setattr(h_game_router, "search_igdb_games", search)
    monkeypatch.setattr(h_game_router, "fetch_igdb_names", names)
    return calls


IGDB_PICKER_PATHS = [f"{ROUTE}/search-igdb?q=x", f"{ROUTE}/igdb-names/1"]


@pytest.mark.parametrize("mode_key", ["safe", "normal", "borderline"])
@pytest.mark.parametrize("path", IGDB_PICKER_PATHS)
def test_the_igdb_picker_is_404_to_an_editor_whose_mode_hides_h_game(
    db_session, mode_client, stub_igdb, path, mode_key
):
    # Load-bearing: with no h-game label row there is nothing for the mode to
    # hide, and the refusal would pass for the wrong reason.
    assert db_session.query(models.ContentLabel).filter_by(key="h-game").count() == 1
    assert mode_client(mode_key).get(path).status_code == 404
    assert stub_igdb == []


@pytest.mark.parametrize("path", IGDB_PICKER_PATHS)
def test_the_igdb_picker_answers_the_same_editor_in_unrestricted(
    db_session, mode_client, stub_igdb, path
):
    """The mirror: the same account and stubs, in the one mode that shows h-game."""
    assert db_session.query(models.ContentLabel).filter_by(key="h-game").count() == 1
    assert mode_client("unrestricted").get(path).status_code == 200
    assert len(stub_igdb) == 1
