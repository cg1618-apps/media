"""
External ratings and ranks on a person's edit: MAL and IMDb ratings 0-10,
AniList rating 0-100, AniList ranks 1 or more. 0 and the maximum are allowed;
past either end is refused (422) on the write schemas and on the raw-dict
PATCH. MAL rank is free text and is not checked. Pull, Fill and Autofill
keep a source's value whatever it is.

Every refusal has its mirror beside it - the same field at the limit - so a
green refusal is the limit's doing.
"""

import uuid

import pytest
from pydantic import ValidationError

from app import models
from app.schemas.anime import AnimeCreate, AnimeResponse, AnimeUpdate
from app.schemas.anime_movie import AnimeMovieCreate
from app.schemas.book import BookCreate
from app.schemas.cartoon import CartoonCreate, CartoonUpdate
from app.schemas.manga import MangaUpdate
from app.schemas.movie import MovieCreate
from app.schemas.tv_show import TVShowCreate, TVShowUpdate
from app.utils.formatter import parse_movie_from_sheet
from app.utils.omdb_utils import map_omdb_to_movie_data, map_omdb_to_tv_data

# (schema, field, a value past the limit, the limit itself, the message)
CASES = [
    (AnimeCreate, "mal_rating", 10.01, 10, "MAL rating must be between 0 and 10."),
    (AnimeUpdate, "mal_rating", -0.1, 0, "MAL rating must be between 0 and 10."),
    (AnimeMovieCreate, "anilist_rating", 101, 100, "AniList rating must be between 0 and 100."),
    (MangaUpdate, "anilist_rating", -1, 0, "AniList rating must be between 0 and 100."),
    (BookCreate, "anilist_rank", 0, 1, "AniList rank must be 1 or more."),
    (AnimeCreate, "anilist_popularity_rank", 0, 1, "AniList popularity rank must be 1 or more."),
    (MovieCreate, "imdb_rating", 10.5, 10, "IMDb rating must be between 0 and 10."),
    (TVShowUpdate, "imdb_series_rating", 11, 10, "IMDb series rating must be between 0 and 10."),
    (CartoonCreate, "imdb_rating", -1, 0, "IMDb rating must be between 0 and 10."),
    (CartoonUpdate, "imdb_series_rating", 10.1, 0, "IMDb series rating must be between 0 and 10."),
]


@pytest.mark.parametrize("schema, field, past, limit, message", CASES)
def test_a_write_schema_refuses_past_the_limit(schema, field, past, limit, message):
    with pytest.raises(ValidationError) as refused:
        schema(**{field: past})
    errors = refused.value.errors()
    assert [e["loc"] for e in errors] == [(field,)]
    assert errors[0]["msg"] == f"Value error, {message}"


@pytest.mark.parametrize("schema, field, past, limit, message", CASES)
def test_a_write_schema_takes_the_limit(schema, field, past, limit, message):
    assert getattr(schema(**{field: limit}), field) == limit


@pytest.mark.parametrize("value", ["#1234", "0", "-5"])
def test_mal_rank_is_free_text(value):
    assert AnimeCreate(mal_rank=value).mal_rank == value


def test_imdb_ratings_are_numbers_on_the_schemas():
    assert TVShowCreate(imdb_rating="7.5").imdb_rating == 7.5
    with pytest.raises(ValidationError):
        MovieCreate(imdb_rating="N/A")


def test_a_response_serves_a_stored_value_out_of_range():
    """A Pull keeps what the sheet held, so a read never refuses it."""
    from app.schemas.external_ratings import ExternalRatingLimits

    assert issubclass(AnimeCreate, ExternalRatingLimits)
    assert not issubclass(AnimeResponse, ExternalRatingLimits)


# --- The raw-dict PATCH ------------------------------------------------------


def _movie(db_session, franchise):
    entry = models.Movies(
        system_id=uuid.uuid4(),
        franchise_id=franchise.system_id,
        movie_name_en=f"Rated {uuid.uuid4().hex[:6]}",
    )
    db_session.add(entry)
    db_session.commit()
    return entry


def _anime(db_session, franchise):
    entry = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=franchise.system_id,
        anime_name_en=f"Rated {uuid.uuid4().hex[:6]}",
        airing_type="TV",
    )
    db_session.add(entry)
    db_session.commit()
    return entry


def test_a_patch_refuses_a_rating_past_the_limit(owner_client, db_session, sample_franchise):
    entry = _anime(db_session, sample_franchise)
    url = f"/api/anime/{entry.system_id}"

    refused = owner_client.patch(url, json={"anilist_rating": 101})
    assert refused.status_code == 422
    assert refused.json()["detail"] == "AniList rating must be between 0 and 100."
    refused = owner_client.patch(url, json={"anilist_rank": 0})
    assert refused.status_code == 422

    accepted = owner_client.patch(url, json={"anilist_rating": 100, "anilist_rank": 1})
    assert accepted.status_code == 200, accepted.text


def test_a_patch_takes_an_imdb_rating_as_a_number(owner_client, db_session, sample_franchise):
    entry = _movie(db_session, sample_franchise)
    url = f"/api/movies/{entry.system_id}"

    assert owner_client.patch(url, json={"imdb_rating": "10.5"}).status_code == 422
    assert owner_client.patch(url, json={"imdb_rating": "eight"}).status_code == 422

    accepted = owner_client.patch(url, json={"imdb_rating": "7.5"})
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["imdb_rating"] == 7.5
    cleared = owner_client.patch(url, json={"imdb_rating": ""})
    assert cleared.status_code == 200
    assert cleared.json()["imdb_rating"] is None


# --- Sources keep their values -------------------------------------------------


def test_omdb_ratings_arrive_as_numbers():
    assert map_omdb_to_movie_data({"imdbRating": "8.1"}) == {"imdb_rating": 8.1}
    assert map_omdb_to_movie_data({"imdbRating": "N/A"}) == {"imdb_rating": None}
    mapped = map_omdb_to_tv_data(
        {"imdbRating": "8.0", "totalSeasons": "2"},
        {"Episodes": [{"imdbRating": "7.0"}, {"imdbRating": "8.0"}]},
    )
    assert mapped == {"imdb_rating": 7.5, "imdb_series_rating": 8.0}


def test_a_sheet_cell_that_is_not_a_number_becomes_empty():
    assert parse_movie_from_sheet({"imdb_rating": "N/A"})["imdb_rating"] is None
    assert parse_movie_from_sheet({"imdb_rating": "7.2"})["imdb_rating"] == 7.2
    # A Pull keeps a value out of range.
    assert parse_movie_from_sheet({"imdb_rating": "12"})["imdb_rating"] == 12.0
