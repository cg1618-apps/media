"""
What every save of a media entry derives before its commit
(app/services/domain/save_derivations.py), and what a group save rebuilds:
ids read from links, post-processing, built-in orders, size groups, and
anime's previous-episode counts and seasonal rows - on Add, Modify (PUT)
and the partial update (PATCH) of every media type.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.utils.source_fields import STEAMDB_VALUE


def _built_ins(db, **owner):
    db.expire_all()
    return sorted(
        row.auto_source
        for row in db.query(models.OrderList).filter_by(**owner)
        if row.auto_source
    )


# ---------------------------------------------------------------- ids


def test_a_movie_save_reads_its_imdb_id_from_the_link(owner_client, franchise_for):
    response = owner_client.post("/api/movies/", json={
        "movie_name_en": "Heat",
        "imdb_link": "https://www.imdb.com/title/tt0113277/",
        "franchise_id": str(franchise_for("movie").system_id),
    })
    assert response.status_code == 201, response.text
    assert response.json()["imdb_id"] == "tt0113277"


def test_a_game_patch_reads_its_steam_appid_and_derives_steamdb(
    owner_client, db_session, franchise_for
):
    """Ids read from links, then post-processing's SteamDB part, on the
    partial update too."""
    created = owner_client.post("/api/game/", json={
        "game_name_en": "Celeste", "franchise_id": str(franchise_for("game").system_id),
    })
    assert created.status_code == 201, created.text
    game_id = created.json()["system_id"]

    response = owner_client.patch(f"/api/game/{game_id}", json={
        "steam_link": "https://store.steampowered.com/app/504230/Celeste/",
    })
    assert response.status_code == 200, response.text
    assert response.json()["steam_appid"] == 504230
    steamdb = (
        db_session.query(models.MediaSource)
        .join(models.SystemOption, models.SystemOption.system_id == models.MediaSource.option_id)
        .filter(
            models.MediaSource.media_id == uuid.UUID(game_id),
            models.SystemOption.value == STEAMDB_VALUE,
        )
        .first()
    )
    assert steamdb is not None
    assert "504230" in steamdb.url


# ---------------------------------------------------------- post-processing


def test_an_anime_patch_writes_the_special_number_in_its_shortest_form(
    owner_client, sample_anime
):
    response = owner_client.patch(
        f"/api/anime/{sample_anime.system_id}", json={"ep_special": "007.50"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["ep_special"] == "7.5"


def _show_row(db, owner_user, show_id):
    row = (
        db.query(models.UserMediaList)
        .filter_by(user_id=owner_user.id, media_id=uuid.UUID(show_id))
        .one()
    )
    db.refresh(row)
    return row


@pytest.fixture
def ten_episode_show(owner_client, franchise_for):
    created = owner_client.post("/api/tv-shows/", json={
        "tv_name_en": "Show", "ep_total": 10,
        "franchise_id": str(franchise_for("tv-show").system_id),
    })
    assert created.status_code == 201, created.text
    return created.json()["system_id"]


def test_a_save_completes_a_row_whose_count_reached_the_total(
    owner_client, db_session, owner_user, ten_episode_show
):
    """Completion agreement, on a PUT save (which does not finish by count
    itself): at the total, status not completed -> Completed, no date, and
    its Paused at cleared."""
    response = owner_client.put(f"/api/tv-shows/{ten_episode_show}", json={
        "tv_name_en": "Show", "ep_fin": 10, "time_fin": "12:00",
    })
    assert response.status_code == 200, response.text
    row = _show_row(db_session, owner_user, ten_episode_show)
    assert row.status == "Completed"
    assert row.completed_at is None
    assert row.time_fin is None


def test_a_status_sent_with_the_count_wins(
    owner_client, db_session, owner_user, ten_episode_show
):
    """The mirror: the same count, with a status the save sent, keeps it."""
    response = owner_client.put(f"/api/tv-shows/{ten_episode_show}", json={
        "tv_name_en": "Show", "ep_fin": 10, "watching_status": "Active Watching",
    })
    assert response.status_code == 200, response.text
    assert _show_row(db_session, owner_user, ten_episode_show).status == "Active Watching"


# ------------------------------------------------------- orders, size groups


def test_a_second_media_entry_saved_gives_its_franchise_release_order(
    owner_client, db_session, sample_franchise
):
    fid = str(sample_franchise.system_id)
    for n in (1, 2):
        response = owner_client.post("/api/anime/", json={
            "anime_name_en": f"Show {n}", "franchise_id": fid, "airing_type": "TV",
        })
        assert response.status_code == 201, response.text
    assert _built_ins(db_session, franchise_id=sample_franchise.system_id) == ["release"]


def test_a_media_entry_moved_away_rebuilds_the_franchise_it_left(
    owner_client, db_session, sample_franchise
):
    """The per-type order of the franchise a media entry left goes when the
    franchise no longer holds two types."""
    fid = str(sample_franchise.system_id)
    for n in (1, 2):
        owner_client.post("/api/anime/", json={
            "anime_name_en": f"Anime {n}", "franchise_id": fid, "airing_type": "TV",
        })
    movie_ids = [
        owner_client.post("/api/anime-movie/", json={
            "anime_movie_name_en": f"Film {n}", "franchise_id": fid,
        }).json()["system_id"]
        for n in (1, 2)
    ]
    assert "release-anime-movie" in _built_ins(db_session, franchise_id=sample_franchise.system_id)

    elsewhere = models.Franchise(
        system_id=uuid.uuid4(), franchise_type="Anime", franchise_name_en="Elsewhere"
    )
    db_session.add(elsewhere)
    db_session.flush()
    for movie_id in movie_ids:
        response = owner_client.patch(
            f"/api/anime-movie/{movie_id}", json={"franchise_id": str(elsewhere.system_id)}
        )
        assert response.status_code == 200, response.text

    assert _built_ins(db_session, franchise_id=sample_franchise.system_id) == ["release"]
    assert _built_ins(db_session, franchise_id=elsewhere.system_id) == ["release"]


def test_a_tv_show_save_derives_its_franchise_size_group(
    owner_client, db_session, franchise_for
):
    first = owner_client.post("/api/tv-shows/", json={
        "tv_name_en": "Long Show", "franchise_id": str(franchise_for("tv-show").system_id),
    })
    assert first.status_code == 201, first.text
    franchise_id = first.json()["franchise_id"]
    franchise = db_session.get(models.Franchise, uuid.UUID(franchise_id))
    db_session.refresh(franchise)
    assert (franchise.size_group_derived or {}).get("tv-show")


# ----------------------------------------------------------------- anime


def test_an_anime_patch_fills_its_group_previous_episode_counts(
    owner_client, sample_franchise
):
    fid = str(sample_franchise.system_id)
    owner_client.post("/api/anime/", json={
        "anime_name_en": "S1", "franchise_id": fid, "airing_type": "TV",
        "season_part": "Season 1", "ep_total": 12,
    })
    second = owner_client.post("/api/anime/", json={
        "anime_name_en": "Untitled sequel", "franchise_id": fid, "airing_type": "TV",
        "ep_total": 12,
    }).json()
    assert second["ep_previous"] is None

    response = owner_client.patch(
        f"/api/anime/{second['system_id']}", json={"season_part": "Season 2"}
    )
    assert response.status_code == 200, response.text
    assert response.json()["ep_previous"] == 12


def test_an_anime_modify_creates_the_missing_seasonal_rows(
    owner_client, db_session, sample_anime, owner_user
):
    response = owner_client.patch(f"/api/anime/{sample_anime.system_id}", json={
        "release_season": "SUM", "release_date_jp": "2031-07-01",
    })
    assert response.status_code == 200, response.text
    assert (
        db_session.query(models.Seasonal)
        .filter_by(user_id=owner_user.id, seasonal="SUM 2031")
        .count()
        == 1
    )


# ------------------------------------------------------------ group saves


def test_a_collection_opting_out_removes_its_members_built_ins(
    owner_client, db_session, sample_collection, sample_collected_franchise
):
    for n in (1, 2):
        db_session.add(models.Anime(
            system_id=uuid.uuid4(), franchise_id=sample_collected_franchise.system_id,
            anime_name_en=f"Member {n}", airing_type="TV",
        ))
    db_session.flush()
    from app.services.domain.built_in_orders import sync_built_in_orders

    sync_built_in_orders(db_session)
    assert _built_ins(db_session, franchise_id=sample_collected_franchise.system_id) == ["release"]

    response = owner_client.patch(
        f"/api/collection/{sample_collection.system_id}", json={"no_built_in_orders": True}
    )
    assert response.status_code == 200, response.text
    assert _built_ins(db_session, franchise_id=sample_collected_franchise.system_id) == []
    assert _built_ins(db_session, collection_id=sample_collection.system_id) == []


def test_a_franchise_moved_into_a_collection_gives_it_release_order(
    owner_client, db_session, sample_collection, sample_franchise
):
    for n in (1, 2):
        db_session.add(models.Anime(
            system_id=uuid.uuid4(), franchise_id=sample_franchise.system_id,
            anime_name_en=f"Moved {n}", airing_type="TV",
        ))
    db_session.flush()
    response = owner_client.patch(
        f"/api/franchise/{sample_franchise.system_id}",
        json={"collection_id": str(sample_collection.system_id)},
    )
    assert response.status_code == 200, response.text
    assert _built_ins(db_session, collection_id=sample_collection.system_id) == ["release"]
