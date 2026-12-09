"""
Anime and Anime Movie are served by the shared media router factory; the two
behaviours that kept them hand-written must survive: anime's airing_season
filter and its synchronous ep_previous derivation on write, and anime movie
having no series at all.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

from app import models


def test_anime_list_filters_by_airing_season(client, db_session, sample_franchise):
    fid = sample_franchise.system_id
    a = models.Anime(system_id=uuid.uuid4(), franchise_id=fid, anime_name_en="Spring One",
                     release_season="SPR", release_date_jp="2024-04")
    b = models.Anime(system_id=uuid.uuid4(), franchise_id=fid, anime_name_en="Winter One",
                     release_season="WIN", release_date_jp="2024-01")
    db_session.add_all([a, b])
    db_session.flush()

    body = client.get("/api/anime/", params={"airing_season": "SPR 2024"}).text
    assert "Spring One" in body
    assert "Winter One" not in body


def test_anime_create_derives_ep_previous_from_the_earlier_season(owner_client, db_session, sample_franchise):
    fid = str(sample_franchise.system_id)
    first = owner_client.post("/api/anime/", json={
        "anime_name_en": "Frieren", "franchise_id": fid, "airing_type": "TV",
        "season_part": "Season 1", "ep_total": 28,
    })
    assert first.status_code == 201, first.text
    second = owner_client.post("/api/anime/", json={
        "anime_name_en": "Frieren Season 2", "franchise_id": fid, "airing_type": "TV",
        "season_part": "Season 2", "ep_total": 12,
    })
    assert second.status_code == 201, second.text
    assert second.json()["ep_previous"] == 28


def test_anime_movie_create_has_no_series(owner_client, sample_franchise):
    response = owner_client.post("/api/anime-movie/", json={
        "anime_movie_name_en": "Your Name", "franchise_id": str(sample_franchise.system_id),
    })
    assert response.status_code == 201, response.text
    body = response.json()
    assert "series_id" not in body
    assert body["franchise_id"] == str(sample_franchise.system_id)


def test_an_anime_movie_add_without_a_franchise_is_refused(owner_client, db_session):
    """Every media entry names its franchise (R1): a blank one is a 422 and
    nothing is made from the titles - that name search is the Pull's."""
    before = db_session.query(models.Franchise).count()
    response = owner_client.post("/api/anime-movie/", json={"anime_movie_name_en": "Your Name"})
    assert response.status_code == 422, response.text
    assert response.json()["detail"] == "Franchise is required."
    db_session.rollback()
    assert db_session.query(models.Franchise).count() == before
    assert db_session.query(models.AnimeMovies).count() == 0

def test_anime_movie_list_filters_by_watching_status(
    owner_client, db_session, sample_franchise, list_row
):
    """The filter joins user_media_list since step 1, rather than reading a
    column on anime_movies. "Unseen" gets no list row at all, which is what an
    untouched entry looks like and still reads back as Might Watch.

    `owner_client`, because `list_row` hangs its row on owner_user and a
    personal filter is answered from the caller's own list. A logged-out
    visitor gets an empty result instead - see test_guest_has_no_list.py."""
    fid = sample_franchise.system_id
    seen = models.AnimeMovies(
        system_id=uuid.uuid4(), franchise_id=fid, anime_movie_name_en="Seen"
    )
    db_session.add_all([
        seen,
        models.AnimeMovies(
            system_id=uuid.uuid4(), franchise_id=fid, anime_movie_name_en="Unseen"
        ),
    ])
    db_session.flush()
    list_row(seen, status="Completed")
    body = owner_client.get(
        "/api/anime-movie/", params={"watching_status": "Completed"}
    ).text
    assert "Seen" in body and "Unseen" not in body
