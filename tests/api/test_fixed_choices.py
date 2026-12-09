"""
Fixed-choice fields refused on change (app/services/domain/fixed_choices.py).

Add checks every value it sends; Modify, the tracker's list save and the
catalogue PATCH check only a value that differs from the stored one. Every
refusal test plants or sends a value no list offers, and each has its mirror:
the same stored off-list value, left as it is, does not block a save - so a
green proves the check did the refusing, and that it looked only at the
change.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models

AIRING_LIST = "(Not Yet Aired, Airing, Finished Airing, Canceled)"


def _franchise_id(franchise_for, media_type):
    return str(franchise_for(media_type).system_id)


def _anime(client, franchise_for, **fields):
    created = client.post(
        "/api/anime/",
        json={"anime_name_cn": "動畫", "franchise_id": _franchise_id(franchise_for, "anime"),
              **fields},
    )
    assert created.status_code == 201, created.text
    return created.json()


def _plant(db, model, system_id, **values):
    row = db.get(model, uuid.UUID(str(system_id)))
    for key, value in values.items():
        setattr(row, key, value)
    db.commit()


# ---------------------------------------------------------------------------
# Add
# ---------------------------------------------------------------------------


def test_add_refuses_a_value_off_its_list_naming_field_value_and_list(owner_client):
    refused = owner_client.post(
        "/api/anime/", json={"anime_name_cn": "動畫", "airing_status": "Airng"}
    )
    assert refused.status_code == 422
    assert refused.json()["detail"] == (
        f"Airing status 'Airng' is not on its list {AIRING_LIST}."
    )


@pytest.mark.parametrize(
    "route, body",
    [
        ("anime", {"anime_name_cn": "a", "broadcast_day": "Funday"}),
        ("anime", {"anime_name_cn": "a", "my_watch_day": "Funday"}),
        ("anime", {"anime_name_cn": "a", "airing_type": "Web"}),
        ("anime", {"anime_name_cn": "a", "is_main": "Main"}),
        ("anime", {"anime_name_cn": "a", "my_rating": "A++"}),
        ("anime", {"anime_name_cn": "a", "watching_status": "Watch When Released"}),
        ("movies", {"movie_name_cn": "a", "watching_status": "Watch When Airs"}),
        ("movies", {"movie_name_cn": "a", "movie_type": "Documentary"}),
        ("tv-shows", {"tv_name_cn": "a", "region": "日漫"}),
        ("manga", {"manga_name_cn": "a", "serialization_status": "未完"}),
        ("book", {"book_name_cn": "a", "type": "漫畫"}),
        ("comic", {"comic_name_cn": "a", "comic_type": "Graphic Novel"}),
        # Comic's own list: 未出 is H-Comic's and Book's, not Comic's.
        ("comic", {"comic_name_cn": "a", "serialization_status": "未出"}),
        ("game", {"game_name_cn": "a", "game_type": "Mod"}),
        ("game", {"game_name_cn": "a", "all_achievements": "Most"}),
        ("game", {"game_name_cn": "a", "completion_level": "Speedrun"}),
        ("game", {"game_name_cn": "a", "playing_status": "Playing"}),
    ],
)
def test_add_refuses_each_field_off_its_types_list(owner_client, route, body):
    response = owner_client.post(f"/api/{route}/", json=body)
    assert response.status_code == 422, response.text
    assert "is not on its list" in response.json()["detail"]


def test_add_takes_the_same_fields_on_their_lists(owner_client, franchise_for):
    # The mirror of the two tests above: the check refuses the value, not the
    # field.
    created = _anime(
        owner_client,
        franchise_for,
        airing_status="Airing",
        broadcast_day="Monday",
        my_watch_day="Friday",
        is_main="外傳",
        my_rating="A+",
        watching_status="Watch When Airs",
    )
    assert created["airing_status"] == "Airing"
    assert created["my_watch_day"] == "Friday"


def test_a_film_takes_watch_when_released(owner_client, franchise_for):
    created = owner_client.post(
        "/api/movies/",
        json={"movie_name_cn": "a", "watching_status": "Watch When Released",
              "franchise_id": _franchise_id(franchise_for, "movie")},
    )
    assert created.status_code == 201, created.text


# ---------------------------------------------------------------------------
# Modify (PUT) and the catalogue PATCH
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("method", ["put", "patch"])
def test_modify_refuses_a_change_to_a_value_off_its_list(owner_client, method, franchise_for):
    anime = _anime(owner_client, franchise_for, airing_status="Airing")
    refused = getattr(owner_client, method)(
        f"/api/anime/{anime['system_id']}",
        json={"airing_status": "Airng", "franchise_id": anime["franchise_id"]},
    )
    assert refused.status_code == 422
    assert "Airing status 'Airng'" in refused.json()["detail"]


@pytest.mark.parametrize("method", ["put", "patch"])
def test_modify_keeps_an_off_list_value_it_leaves_as_it_is(
    owner_client, db_session, method, franchise_for
):
    anime = _anime(owner_client, franchise_for)
    _plant(db_session, models.Anime, anime["system_id"], airing_status="Airng")

    # The form sends the stored value back with a change elsewhere.
    saved = getattr(owner_client, method)(
        f"/api/anime/{anime['system_id']}",
        json={"airing_status": "Airng", "anime_name_en": "Renamed",
              "franchise_id": anime["franchise_id"]},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["airing_status"] == "Airng"
    assert saved.json()["anime_name_en"] == "Renamed"

    # The mirror, on the same stored row: changing it to another off-list
    # value is refused.
    refused = getattr(owner_client, method)(
        f"/api/anime/{anime['system_id']}",
        json={"airing_status": "Airingg", "franchise_id": anime["franchise_id"]},
    )
    assert refused.status_code == 422


def test_an_unchanged_legacy_original_or_remake_saves(owner_client, db_session, franchise_for):
    anime = _anime(owner_client, franchise_for)
    _plant(db_session, models.Anime, anime["system_id"], original_or_remake="Reboot")
    saved = owner_client.put(
        f"/api/anime/{anime['system_id']}",
        json={"original_or_remake": "Reboot", "anime_name_en": "x",
              "franchise_id": anime["franchise_id"]},
    )
    assert saved.status_code == 200, saved.text
    refused = owner_client.put(
        f"/api/anime/{anime['system_id']}",
        json={"original_or_remake": "Remaster", "franchise_id": anime["franchise_id"]},
    )
    assert refused.status_code == 422


def test_an_unchanged_legacy_game_is_main_saves(owner_client, db_session, franchise_for):
    game = owner_client.post(
        "/api/game/",
        json={"game_name_cn": "g", "franchise_id": _franchise_id(franchise_for, "game")},
    ).json()
    _plant(db_session, models.Game, game["system_id"], is_main="本傳")
    saved = owner_client.put(
        f"/api/game/{game['system_id']}",
        json={"is_main": "本傳", "game_name_en": "x", "franchise_id": game["franchise_id"]},
    )
    assert saved.status_code == 200, saved.text
    refused = owner_client.put(
        f"/api/game/{game['system_id']}",
        json={"is_main": "外傳", "franchise_id": game["franchise_id"]},
    )
    assert refused.status_code == 422


def test_hentai_and_h_comic_keep_an_unchanged_legacy_value(owner_client, db_session, franchise_for):
    hentai = owner_client.post(
        "/api/hentai/",
        json={"hentai_name_cn": "h", "franchise_id": _franchise_id(franchise_for, "hentai")},
    )
    assert hentai.status_code == 201, hentai.text
    hentai = hentai.json()
    _plant(db_session, models.Hentai, hentai["system_id"], source_material="Anime")
    saved = owner_client.patch(
        f"/api/hentai/{hentai['system_id']}", json={"hentai_name_en": "x"}
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["source_material"] == "Anime"
    refused = owner_client.patch(
        f"/api/hentai/{hentai['system_id']}", json={"source_material": "Anime 2"}
    )
    assert refused.status_code == 422

    comic = owner_client.post(
        "/api/h-comic/",
        json={"h_comic_name_cn": "c", "region": "JP",
              "franchise_id": _franchise_id(franchise_for, "h-comic")},
    )
    assert comic.status_code == 201, comic.text
    comic = comic.json()
    _plant(db_session, models.HComic, comic["system_id"], originality="翻譯")
    saved = owner_client.put(
        f"/api/h-comic/{comic['system_id']}",
        json={"originality": "翻譯", "h_comic_name_en": "x",
              "franchise_id": comic["franchise_id"]},
    )
    assert saved.status_code == 200, saved.text
    refused = owner_client.put(
        f"/api/h-comic/{comic['system_id']}",
        json={"originality": "改編", "franchise_id": comic["franchise_id"]},
    )
    assert refused.status_code == 422


def test_h_game_list_field_checks_only_the_values_a_save_adds(
    owner_client, db_session, franchise_for
):
    game = owner_client.post(
        "/api/h-game/",
        json={"h_game_name_cn": "g", "platform": ["Steam"],
              "franchise_id": _franchise_id(franchise_for, "h-game")},
    )
    assert game.status_code == 201, game.text
    game = game.json()
    _plant(db_session, models.HGame, game["system_id"], platform=["Steam", "Booth"])

    kept = owner_client.patch(
        f"/api/h-game/{game['system_id']}",
        json={"platform": ["Booth", "Steam", "DLsite"]},
    )
    assert kept.status_code == 200, kept.text
    assert kept.json()["platform"] == ["Steam", "DLsite", "Booth"]

    refused = owner_client.patch(
        f"/api/h-game/{game['system_id']}",
        json={"platform": ["Steam", "Booth", "itch.io"]},
    )
    assert refused.status_code == 422
    assert "Platform 'itch.io'" in refused.json()["detail"]


def test_a_value_off_another_types_list_is_refused(owner_client, franchise_for):
    # Watch When Airs is on anime's list and off a movie's.
    movie = owner_client.post(
        "/api/movies/",
        json={"movie_name_cn": "m", "franchise_id": _franchise_id(franchise_for, "movie")},
    ).json()
    refused = owner_client.patch(
        f"/api/movies/{movie['system_id']}", json={"watching_status": "Watch When Airs"}
    )
    assert refused.status_code == 422


# ---------------------------------------------------------------------------
# The tracker: PUT /api/me/list and the catalogue PATCH's dates
# ---------------------------------------------------------------------------


def _list_row(db, user, media_id):
    return (
        db.query(models.UserMediaList)
        .filter_by(user_id=user.id, media_id=uuid.UUID(str(media_id)))
        .one()
    )


def test_tracker_refuses_a_status_off_its_list(owner_client, franchise_for):
    anime = _anime(owner_client, franchise_for)
    refused = owner_client.put(
        f"/api/me/list/{anime['system_id']}", json={"watching_status": "Watching"}
    )
    assert refused.status_code == 422
    assert "Watching status 'Watching'" in refused.json()["detail"]
    ok = owner_client.put(
        f"/api/me/list/{anime['system_id']}", json={"watching_status": "Paused"}
    )
    assert ok.status_code == 200, ok.text


def test_tracker_keeps_a_stored_rating_it_does_not_change(
    owner_client, owner_user, db_session, franchise_for
):
    anime = _anime(owner_client, franchise_for)
    row = _list_row(db_session, owner_user, anime["system_id"])
    row.my_rating = "A++"
    db_session.commit()

    # A save carrying the stored rating and a new episode count.
    saved = owner_client.put(
        f"/api/me/list/{anime['system_id']}", json={"my_rating": "A++", "ep_fin": 2}
    )
    assert saved.status_code == 200, saved.text
    # A save not carrying it at all.
    saved = owner_client.put(f"/api/me/list/{anime['system_id']}", json={"ep_fin": 3})
    assert saved.status_code == 200, saved.text
    assert saved.json()["my_rating"] == "A++"
    # The mirror: changing it to another off-list value is refused.
    refused = owner_client.put(
        f"/api/me/list/{anime['system_id']}", json={"my_rating": "A+++"}
    )
    assert refused.status_code == 422


def test_catalogue_patch_checks_a_personal_value_against_the_list_row(
    owner_client, owner_user, db_session, franchise_for
):
    anime = _anime(owner_client, franchise_for)
    row = _list_row(db_session, owner_user, anime["system_id"])
    row.my_watch_day = "Weekend"
    db_session.commit()
    kept = owner_client.patch(
        f"/api/anime/{anime['system_id']}", json={"my_watch_day": "Weekend", "ep_fin": 1}
    )
    assert kept.status_code == 200, kept.text
    refused = owner_client.patch(
        f"/api/anime/{anime['system_id']}", json={"my_watch_day": "Weekday"}
    )
    assert refused.status_code == 422


def test_tracker_refuses_a_completed_date_that_is_not_a_date(owner_client, franchise_for):
    anime = _anime(owner_client, franchise_for)
    refused = owner_client.put(
        f"/api/me/list/{anime['system_id']}", json={"completed_at": "yesterday"}
    )
    assert refused.status_code == 422
    ok = owner_client.put(
        f"/api/me/list/{anime['system_id']}", json={"completed_at": "2026-01-02T00:00:00"}
    )
    assert ok.status_code == 200, ok.text


def test_catalogue_patch_checks_and_normalises_a_release_date(owner_client, franchise_for):
    anime = _anime(owner_client, franchise_for)
    refused = owner_client.patch(
        f"/api/anime/{anime['system_id']}", json={"release_date_jp": "someday"}
    )
    assert refused.status_code == 422
    assert "release_date_jp" in refused.json()["detail"]
    ok = owner_client.patch(
        f"/api/anime/{anime['system_id']}", json={"release_date_jp": "JUL 2001"}
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["release_date_jp"] == "2001-07"


# ---------------------------------------------------------------------------
# Records: game copies, characters, franchises (orders: tests/api/test_order.py)
# ---------------------------------------------------------------------------


def test_game_copy_refuses_a_changed_value_and_keeps_a_stored_one(
    owner_client, db_session, franchise_for
):
    game = owner_client.post(
        "/api/game/",
        json={"game_name_cn": "g", "copies": [{"storefront": "Steam", "price_currency": "USD"}],
              "franchise_id": _franchise_id(franchise_for, "game")},
    )
    assert game.status_code == 201, game.text
    game = game.json()
    copy_id = game["copies"][0]["system_id"]
    _plant(db_session, models.GameCopy, copy_id, storefront="Itch", price_currency="HKD")

    kept = owner_client.patch(
        f"/api/game/{game['system_id']}",
        json={"copies": [{"system_id": copy_id, "storefront": "Itch",
                          "price_currency": "HKD", "remark": "kept"}]},
    )
    assert kept.status_code == 200, kept.text
    refused = owner_client.patch(
        f"/api/game/{game['system_id']}",
        json={"copies": [{"system_id": copy_id, "storefront": "Itch",
                          "price_currency": "AUD"}]},
    )
    assert refused.status_code == 422
    assert "Currency 'AUD'" in refused.json()["detail"]
    new_copy = owner_client.patch(
        f"/api/game/{game['system_id']}",
        json={"copies": [{"storefront": "Itch"}]},
    )
    assert new_copy.status_code == 422


def test_character_keeps_an_unchanged_legacy_gender(owner_client, db_session):
    created = owner_client.post("/api/character/", json={"name_cn": "角色", "gender": "女"})
    assert created.status_code == 200 or created.status_code == 201, created.text
    character = created.json()
    _plant(db_session, models.Character, character["system_id"], gender="Female")

    saved = owner_client.put(
        f"/api/character/{character['system_id']}",
        json={"name_cn": "角色", "gender": "Female", "name_en": "x"},
    )
    assert saved.status_code == 200, saved.text
    saved = owner_client.patch(
        f"/api/character/{character['system_id']}", json={"name_jp": "y"}
    )
    assert saved.status_code == 200, saved.text
    refused = owner_client.patch(
        f"/api/character/{character['system_id']}", json={"gender": "Male"}
    )
    assert refused.status_code == 422
    assert "Gender 'Male'" in refused.json()["detail"]
    refused = owner_client.post("/api/character/", json={"name_cn": "b", "role": "Lead"})
    assert refused.status_code == 422


def test_franchise_checks_only_the_type_tokens_a_save_adds(owner_client, db_session):
    created = owner_client.post(
        "/api/franchise/", json={"franchise_name_cn": "F", "franchise_type": "Anime"}
    )
    assert created.status_code in (200, 201), created.text
    franchise = created.json()
    _plant(db_session, models.Franchise, franchise["system_id"], franchise_type="Anime, Novel")

    kept = owner_client.put(
        f"/api/franchise/{franchise['system_id']}",
        json={"franchise_name_cn": "F", "franchise_type": "Anime, Novel, Manga"},
    )
    assert kept.status_code == 200, kept.text
    refused = owner_client.put(
        f"/api/franchise/{franchise['system_id']}",
        json={"franchise_name_cn": "F", "franchise_type": "Anime, Novel, Drama"},
    )
    assert refused.status_code == 422
    assert "Franchise type 'Drama'" in refused.json()["detail"]
