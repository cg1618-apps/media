"""
A film's release status and an anime movie's release type.

Movie and Anime Movie carry `release_status` (Not Released / Released /
Canceled, Not Released on a new entry) where the airing types carry
`airing_status`. An anime movie carries `release_type`, Cinema or ONA,
Cinema on a new entry; an ONA has one release date, held in both
release_date_jp and release_date_tw and kept equal on every write.

Pull must still read a Movies or Anime Movie tab written before the rename:
its `airing_status` column, in the airing vocabulary, restores into
`release_status` and is not reported as a stale header.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import pytest

from app import models
from app.services.pipelines import pull

ANIME_MOVIE = "/api/anime-movie/"
MOVIE = "/api/movies/"


FRANCHISE_TYPE_OF = {ANIME_MOVIE: "anime-movie", MOVIE: "movie"}


def _create(client, franchise_for, path, **body):
    franchise_id = str(franchise_for(FRANCHISE_TYPE_OF[path]).system_id)
    response = client.post(path, json={"franchise_id": franchise_id, **body})
    assert response.status_code == 201, response.text
    return response.json()


# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------


def test_a_new_movie_is_not_released(owner_client, franchise_for):
    data = _create(owner_client, franchise_for, MOVIE, movie_name_en="New Movie")
    assert data["release_status"] == "Not Released"
    assert "airing_status" not in data


def test_a_new_anime_movie_is_a_cinema_release_not_yet_released(owner_client, franchise_for):
    data = _create(owner_client, franchise_for, ANIME_MOVIE, anime_movie_name_en="New Film")
    assert data["release_status"] == "Not Released"
    assert data["release_type"] == "Cinema"


def test_other_is_a_release_type(owner_client, franchise_for):
    data = _create(
        owner_client, franchise_for, ANIME_MOVIE, anime_movie_name_en="Short", release_type="Other"
    )
    assert data["release_type"] == "Other"


def test_release_type_is_closed(owner_client, franchise_for):
    response = owner_client.post(
        ANIME_MOVIE,
        json={
            "anime_movie_name_en": "Bad",
            "release_type": "OVA",
            "franchise_id": str(franchise_for("anime-movie").system_id),
        },
    )
    assert response.status_code == 422


def test_the_movie_list_filters_on_release_status(owner_client, franchise_for):
    _create(owner_client, franchise_for, MOVIE, movie_name_en="Out", release_status="Released")
    _create(owner_client, franchise_for, MOVIE, movie_name_en="Coming")
    response = owner_client.get(MOVIE, params={"release_status": "Released"})
    assert response.status_code == 200
    assert [m["movie_name_en"] for m in response.json()] == ["Out"]


# ---------------------------------------------------------------------------
# ONA: one release date
# ---------------------------------------------------------------------------


def test_a_cinema_release_keeps_its_two_dates_apart(owner_client, franchise_for):
    data = _create(
        owner_client,
        franchise_for,
        ANIME_MOVIE,
        anime_movie_name_en="Cinema",
        release_date_jp="2024-07-01",
        release_date_tw="2024-08-15",
    )
    assert (data["release_date_jp"], data["release_date_tw"]) == ("2024-07-01", "2024-08-15")


def test_an_ona_created_with_one_date_holds_it_twice(owner_client, franchise_for):
    data = _create(
        owner_client,
        franchise_for,
        ANIME_MOVIE,
        anime_movie_name_en="ONA",
        release_type="ONA",
        release_date_jp="2024-07-01",
    )
    assert (data["release_date_jp"], data["release_date_tw"]) == ("2024-07-01", "2024-07-01")


def test_an_ona_created_with_only_a_tw_date_holds_it_twice(owner_client, franchise_for):
    data = _create(
        owner_client,
        franchise_for,
        ANIME_MOVIE,
        anime_movie_name_en="ONA",
        release_type="ONA",
        release_date_tw="2024-07",
    )
    assert (data["release_date_jp"], data["release_date_tw"]) == ("2024-07", "2024-07")


def test_switching_a_cinema_release_to_ona_carries_jp_to_tw(owner_client, franchise_for):
    created = _create(
        owner_client,
        franchise_for,
        ANIME_MOVIE,
        anime_movie_name_en="Switch",
        release_date_jp="2024-07-01",
        release_date_tw="2024-08-15",
    )
    response = owner_client.patch(
        f"{ANIME_MOVIE}{created['system_id']}", json={"release_type": "ONA"}
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert (data["release_date_jp"], data["release_date_tw"]) == ("2024-07-01", "2024-07-01")


@pytest.mark.parametrize("method", ["put", "patch"])
def test_an_ona_edit_of_the_tw_date_alone_carries_it_to_jp(owner_client, method, franchise_for):
    """The date the write changed wins: a TW-only edit is not undone by JP."""
    created = _create(
        owner_client,
        franchise_for,
        ANIME_MOVIE,
        anime_movie_name_en="ONA",
        release_type="ONA",
        release_date_jp="2024-07-01",
    )
    response = getattr(owner_client, method)(
        f"{ANIME_MOVIE}{created['system_id']}",
        json={"release_date_tw": "2024-09-09", "franchise_id": created["franchise_id"]},
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert (data["release_date_jp"], data["release_date_tw"]) == ("2024-09-09", "2024-09-09")


def test_an_ona_edit_of_the_jp_date_carries_it_to_tw(owner_client, franchise_for):
    created = _create(
        owner_client,
        franchise_for,
        ANIME_MOVIE,
        anime_movie_name_en="ONA",
        release_type="ONA",
        release_date_jp="2024-07-01",
    )
    response = owner_client.patch(
        f"{ANIME_MOVIE}{created['system_id']}", json={"release_date_jp": "2025-01-01"}
    )
    data = response.json()
    assert (data["release_date_jp"], data["release_date_tw"]) == ("2025-01-01", "2025-01-01")


# ---------------------------------------------------------------------------
# Completing a film
# ---------------------------------------------------------------------------


def test_completing_a_film_releases_it(owner_client, franchise_for):
    created = _create(owner_client, franchise_for, ANIME_MOVIE, anime_movie_name_en="Done")
    response = owner_client.post(f"{ANIME_MOVIE}{created['system_id']}/complete")
    assert response.status_code == 200
    assert response.json()["release_status"] == "Released"


# ---------------------------------------------------------------------------
# Pull from a sheet older than the rename
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "old, new",
    [
        ("Finished Airing", "Released"),
        ("Airing", "Released"),
        ("Not Yet Aired", "Not Released"),
        ("Rumored", "Not Released"),
        ("Canceled", "Canceled"),
    ],
)
def test_pull_restores_an_old_movies_tab_airing_status_into_release_status(
    db_session, monkeypatch, old, new
):
    headers = ["movie_name_cn", "airing_status"]
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: [headers, ["舊電影", old]])

    result = pull.execute_pull_specific(db_session, "Movies", log_action=False)

    assert result["status"] == "success"
    fresh = db_session.query(models.Movies).filter_by(movie_name_cn="舊電影").one()
    assert fresh.release_status == new


def test_pull_restores_an_old_anime_movie_tab_as_a_cinema_release(db_session, monkeypatch):
    headers = ["anime_movie_name_cn", "airing_status"]
    monkeypatch.setattr(
        pull, "get_all_raw_rows", lambda tab: [headers, ["舊動畫電影", "Finished Airing"]]
    )

    result = pull.execute_pull_specific(db_session, "Anime Movie", log_action=False)

    assert result["status"] == "success"
    fresh = db_session.query(models.AnimeMovies).filter_by(anime_movie_name_cn="舊動畫電影").one()
    assert fresh.release_status == "Released"
    assert fresh.release_type == "Cinema"


def test_pull_reads_a_current_tab_as_written(db_session, monkeypatch):
    """With both headers present, release_status is the one read."""
    headers = ["movie_name_cn", "airing_status", "release_status"]
    monkeypatch.setattr(
        pull, "get_all_raw_rows", lambda tab: [headers, ["電影", "Finished Airing", "Canceled"]]
    )

    pull.execute_pull_specific(db_session, "Movies", log_action=False)

    fresh = db_session.query(models.Movies).filter_by(movie_name_cn="電影").one()
    assert fresh.release_status == "Canceled"


@pytest.mark.parametrize("tab", ["Movies", "Anime Movie"])
def test_the_old_airing_status_header_is_not_reported_stale(tab):
    assert "airing_status" not in pull.unexpected_headers(tab, ["airing_status"])


def test_pull_retires_rumored_on_an_airing_type(db_session, monkeypatch):
    headers = ["anime_name_cn", "airing_status"]
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: [headers, ["傳聞", "Rumored"]])

    pull.execute_pull_specific(db_session, "Anime", log_action=False)

    fresh = db_session.query(models.Anime).filter_by(anime_name_cn="傳聞").one()
    assert fresh.airing_status == "Not Yet Aired"


# ---------------------------------------------------------------------------
# The vocabularies served
# ---------------------------------------------------------------------------


def test_constants_serve_the_film_vocabularies(client):
    data = client.get("/api/constants").json()
    assert data["film_release_status"] == ["Not Released", "Released", "Canceled"]
    assert data["anime_movie_release_type"] == ["Cinema", "ONA", "Other"]
    assert "Rumored" not in data["airing_status"]
    statuses = data["watching_status"]
    assert statuses.index("Watch When Released") == statuses.index("Watch When Airs") + 1


# ---------------------------------------------------------------------------
# Mark released moves only the acting viewer's own list row
# ---------------------------------------------------------------------------


def test_releasing_a_film_moves_only_the_acting_viewers_row(
    owner_client, db_session, owner_user, plain_user, franchise_for
):
    """
    The release button writes the film's release_status through the catalogue
    PATCH and the viewer's Watch When Released -> Active Watching through
    /api/me/list, which is the acting account's row alone. Another account
    waiting on the same film stays waiting: that row is what makes the
    isolation bite.
    """
    created = _create(owner_client, franchise_for, MOVIE, movie_name_en="Awaited")
    movie = db_session.get(models.Movies, created["system_id"])
    # The create wrote the acting account's row; it is waiting on the release.
    mine = (
        db_session.query(models.UserMediaList)
        .filter_by(user_id=owner_user.id, media_id=movie.system_id)
        .one()
    )
    mine.status = "Watch When Released"
    theirs = models.UserMediaList(
        user_id=plain_user.id, media_id=movie.system_id, status="Watch When Released"
    )
    db_session.add(theirs)
    db_session.flush()

    # What the detail page's Mark released sends.
    patch = owner_client.patch(f"{MOVIE}{created['system_id']}", json={"release_status": "Released"})
    assert patch.status_code == 200, patch.text
    put = owner_client.put(
        f"/api/me/list/{created['system_id']}", json={"watching_status": "Active Watching"}
    )
    assert put.status_code == 200, put.text

    db_session.expire_all()
    assert db_session.get(models.Movies, created["system_id"]).release_status == "Released"
    assert db_session.get(models.UserMediaList, mine.system_id).status == "Active Watching"
    assert db_session.get(models.UserMediaList, theirs.system_id).status == "Watch When Released"


# ---------------------------------------------------------------------------
# MAL and an existing anime movie's release type
# ---------------------------------------------------------------------------

_MAL_ONA = {
    "type": "ONA",
    "status": "Finished Airing",
    "aired": {"prop": {"from": {"day": 1, "month": 7, "year": 2024}}, "string": "Jul 1, 2024"},
}


def _fill(db_session, monkeypatch, entry, mal=None, **kwargs):
    from app.services.domain import autofill as autofill_module

    monkeypatch.setattr(
        autofill_module, "fetch_tenrai_anime_data", lambda mal_id: mal or _MAL_ONA
    )
    autofill_module.autofill_anime_movie_from_mal(entry, db=db_session, **kwargs)


def _stored(db_session, **kwargs):
    entry = models.AnimeMovies(anime_movie_name_en="Stored", mal_id=7, **kwargs)
    db_session.add(entry)
    db_session.flush()
    return entry


def test_mal_turns_a_cinema_default_into_ona_and_syncs_the_date(db_session, monkeypatch):
    """Cinema is the default, so it counts as empty: MAL's ONA replaces it,
    and the ONA's one date fills both columns."""
    entry = _stored(db_session)
    _fill(db_session, monkeypatch, entry)
    assert entry.release_type == "ONA"
    assert (entry.release_date_jp, entry.release_date_tw) == ("2024-07-01", "2024-07-01")


def test_any_other_mal_type_is_other(db_session, monkeypatch):
    entry = _stored(db_session)
    _fill(db_session, monkeypatch, entry, mal={**_MAL_ONA, "type": "Special"})
    assert entry.release_type == "Other"


def test_a_stored_ona_or_other_is_kept(db_session, monkeypatch):
    """The mirror: only Cinema counts as empty."""
    entry = _stored(db_session, release_type="Other")
    _fill(db_session, monkeypatch, entry)
    assert entry.release_type == "Other"


def test_bulk_replace_never_rewrites_release_type(db_session, monkeypatch):
    """A Cinema chosen on purpose survives a bulk Replace."""
    entry = _stored(db_session)
    _fill(db_session, monkeypatch, entry, write_release_type=False)
    assert entry.release_type == "Cinema"
    assert entry.release_date_tw is None


def test_mal_fills_length_min_only_when_blank(db_session, monkeypatch):
    mal = {**_MAL_ONA, "duration": "1 hr 46 min"}
    entry = _stored(db_session)
    _fill(db_session, monkeypatch, entry, mal=mal)
    assert entry.length_min == 106

    kept = _stored(db_session, length_min=90)
    _fill(db_session, monkeypatch, kept, mal=mal)
    assert kept.length_min == 90


def test_the_bulk_replace_spec_passes_bulk_through(monkeypatch):
    from app.services.pipelines.specs import PIPELINES

    seen = {}
    monkeypatch.setattr(
        "app.services.pipelines.specs.apply_single_replace_anime_movie",
        lambda db, e, bulk=False: seen.update(bulk=bulk),
    )
    PIPELINES["anime-movie"].replace(None, object(), True)
    assert seen == {"bulk": True}


def test_mal_fill_of_an_ona_carries_its_date_to_tw(db_session, monkeypatch):
    entry = models.AnimeMovies(anime_movie_name_en="Stored ONA", mal_id=7, release_type="ONA")
    db_session.add(entry)
    db_session.flush()
    _fill(db_session, monkeypatch, entry)
    assert (entry.release_date_jp, entry.release_date_tw) == ("2024-07-01", "2024-07-01")


def test_constants_serve_h_comics_own_serialization_statuses(client):
    """H-comic has 未出, as MAL's Not yet published maps to it; comic,
    which shares the old list, does not."""
    data = client.get("/api/constants").json()
    assert data["h_comic_serialization_status"] == ["未出", "連載中", "停更", "腰斬", "完結"]
    assert "未出" not in data["manga_serialization_status"]
