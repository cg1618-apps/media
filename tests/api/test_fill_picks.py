"""
What Fill counts as missing (D4, "What Fill and Replace pick"): the credits
a source fills - MAL's studio, author and illustrator, IGDB's studio and
發行商 - and Anime's TW release date; and a field carrying the Does not exist
mark is never counted as empty, nor written by Fill or Replace (R3).

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import json

import pytest

from app import models
from app.services.domain.checking import (
    has_missing_credits,
    has_missing_values_anime,
    has_missing_values_anime_movie,
    has_missing_values_movie,
)
from app.services.domain.credits import credit_names, replace_credits
from app.services.pipelines import specs as specs_module
from app.services.pipelines.runner import PipelineSpec, run_fill, run_replace_single
from app.services.pipelines.specs import PIPELINES


@pytest.fixture
def anyio_backend():
    return "asyncio"


class FakeRequest:
    async def is_disconnected(self):
        return False


async def drain(gen):
    return [m async for m in gen]


def full_anime(db, sample_franchise, **overrides):
    values = dict(
        franchise_id=sample_franchise.system_id,
        anime_name_en="Frieren",
        mal_id=52991,
        airing_type="TV",
        airing_status="Finished Airing",
        release_season="FAL",
        release_date_jp="2023-09-29",
        release_date_tw="2023-09-29",
        runtime_min=24,
        mal_rating=9.3,
        mal_rank="1",
        ep_total=28,
        cover_image_file="frieren.jpg",
    )
    values.update(overrides)
    anime = models.Anime(**values)
    db.add(anime)
    db.flush()
    return anime


# ------------------------------------------------------- TW release date


def test_an_anime_with_no_tw_release_date_is_picked(db_session, sample_franchise):
    anime = full_anime(db_session, sample_franchise, release_date_tw=None)
    assert has_missing_values_anime(anime) is True


def test_an_anime_typed_movie_is_not_picked_for_its_tw_date(db_session, sample_franchise):
    # MAL's date is never written to a Movie-typed anime's TW date, so a fetch
    # could not fill it; picking it would fetch it on every run for nothing.
    anime = full_anime(
        db_session, sample_franchise, release_date_tw=None, airing_type="Movie",
        runtime_min=120,
    )
    assert has_missing_values_anime(anime) is False


def test_a_complete_anime_is_not_picked_for_its_columns(db_session, sample_franchise):
    assert has_missing_values_anime(full_anime(db_session, sample_franchise)) is False


# ---------------------------------------------------------------- credits


@pytest.mark.parametrize("media_type, roles", [
    ("anime", ("studio",)),
    ("anime-movie", ("studio",)),
    ("manga", ("author", "illustrator")),
    ("book", ("author", "illustrator")),
    ("game", ("studio", "publisher")),
])
def test_each_role_a_source_credits_is_missing_until_credited(
    db_session, sample_franchise, media_type, roles
):
    model = {
        "anime": models.Anime, "anime-movie": models.AnimeMovies,
        "manga": models.Manga, "book": models.Book, "game": models.Game,
    }[media_type]
    name_column = f"{media_type.replace('-', '_')}_name_en"
    entry = model(franchise_id=sample_franchise.system_id, **{name_column: "X"})
    db_session.add(entry)
    db_session.flush()

    for role in roles:
        assert has_missing_credits(db_session, media_type, entry) is True
        replace_credits(db_session, media_type, entry.system_id, role, [f"{role} name"])
    assert has_missing_credits(db_session, media_type, entry) is False


def test_the_anime_spec_picks_an_entry_whose_only_gap_is_its_studio(
    db_session, sample_franchise, monkeypatch
):
    monkeypatch.setattr(specs_module, "has_missing_values_anilist", lambda db, e: False)
    monkeypatch.setattr(specs_module, "needs_source_values", lambda *a: False)
    anime = full_anime(db_session, sample_franchise)
    eligible = PIPELINES["anime"].fill_eligible

    assert eligible(db_session, anime) is True
    replace_credits(db_session, "anime", anime.system_id, "studio", ["Madhouse"])
    assert eligible(db_session, anime) is False


def test_the_book_spec_picks_a_mal_book_without_an_illustrator(
    db_session, sample_franchise, monkeypatch
):
    monkeypatch.setattr(specs_module, "has_missing_values_book", lambda e: False)
    monkeypatch.setattr(specs_module, "has_missing_values_anilist", lambda db, e: False)
    monkeypatch.setattr(specs_module, "needs_source_values", lambda *a: False)
    book = models.Book(
        franchise_id=sample_franchise.system_id, book_name_en="B", mal_id=1,
        mal_link="https://myanimelist.net/manga/1",
    )
    db_session.add(book)
    db_session.flush()
    replace_credits(db_session, "book", book.system_id, "author", ["A"])
    eligible = PIPELINES["book"].fill_eligible

    assert eligible(db_session, book) is True
    replace_credits(db_session, "book", book.system_id, "illustrator", ["I"])
    assert eligible(db_session, book) is False


# ---------------------------------------------------- Does not exist marks


def test_a_marked_column_does_not_count_as_empty(db_session, sample_franchise):
    anime = full_anime(db_session, sample_franchise, cover_image_file=None)
    assert has_missing_values_anime(anime) is True
    anime.field_marks = {"cover_image_file": "does_not_exist"}
    assert has_missing_values_anime(anime) is False


def test_a_marked_partial_date_does_not_count_as_empty(db_session, sample_franchise):
    # "No day": a year-only date with the mark is complete as it stands.
    movie = models.AnimeMovies(
        franchise_id=sample_franchise.system_id, anime_movie_name_en="M",
        release_status="Released", release_date_jp="2020", length_min=90,
        mal_rating=8.0, mal_rank="5", cover_image_file="m.jpg",
    )
    db_session.add(movie)
    db_session.flush()
    assert has_missing_values_anime_movie(movie) is True
    movie.field_marks = {"release_date_jp": "does_not_exist"}
    assert has_missing_values_anime_movie(movie) is False


def test_a_marked_credit_does_not_count_as_empty(db_session, sample_franchise):
    anime = full_anime(db_session, sample_franchise)
    assert has_missing_credits(db_session, "anime", anime) is True
    anime.field_marks = {"studio": "does_not_exist"}
    assert has_missing_credits(db_session, "anime", anime) is False


def test_a_marked_movie_director_does_not_count_as_empty(db_session):
    movie = models.Movies(
        movie_name_en="Fight Club", length_min=139, release_status="Released",
        release_date_usa="1999-10-15", imdb_rating="8.8", cover_image_file="fc.jpg",
    )
    db_session.add(movie)
    db_session.flush()
    assert has_missing_values_movie(db_session, movie) is True
    movie.field_marks = {"director": "does_not_exist"}
    assert has_missing_values_movie(db_session, movie) is False


def _writes_everything(db, entry, *rest):
    entry.cover_image_file = "fetched.jpg"
    entry.release_date_tw = "2023-09-29"
    replace_credits(db, "anime", entry.system_id, "studio", ["Madhouse"])


def anime_spec(**overrides):
    base = dict(
        key="anime", label="Anime", model=models.Anime, extract_id=None,
        fill_eligible=lambda db, e: True,
        fill=_writes_everything,
        replace=_writes_everything,
    )
    base.update(overrides)
    return PipelineSpec(**base)


@pytest.mark.anyio
async def test_fill_never_writes_a_marked_field(db_session, sample_franchise):
    anime = full_anime(
        db_session, sample_franchise, cover_image_file=None, release_date_tw=None,
        field_marks={"cover_image_file": "does_not_exist", "studio": "does_not_exist"},
    )
    db_session.commit()

    await drain(run_fill(anime_spec(), db_session, FakeRequest()))

    db_session.refresh(anime)
    assert anime.cover_image_file is None
    assert credit_names(db_session, anime.system_id, "studio") == []
    # An unmarked field is still written, and the marks stay.
    assert anime.release_date_tw == "2023-09-29"
    assert anime.field_marks == {"cover_image_file": "does_not_exist", "studio": "does_not_exist"}


@pytest.mark.anyio
async def test_autofill_never_writes_a_marked_field(db_session, sample_franchise):
    anime = full_anime(
        db_session, sample_franchise, release_date_tw="2023",
        field_marks={"release_date_tw": "does_not_exist"},
    )
    db_session.commit()

    result = await run_replace_single(
        anime_spec(), db_session, str(anime.system_id), log_action=False
    )

    assert result["status"] == "success"
    db_session.refresh(anime)
    # A marked partial date is not completed either.
    assert anime.release_date_tw == "2023"
    assert credit_names(db_session, anime.system_id, "studio") == ["Madhouse"]
    assert json.dumps(anime.field_marks) == json.dumps({"release_date_tw": "does_not_exist"})


def test_a_marked_cover_is_never_downloaded(db_session, sample_franchise, monkeypatch):
    from app.services.domain import autofill as autofill_module

    def no_download(*args, **kwargs):
        raise AssertionError("a marked cover was downloaded")

    monkeypatch.setattr(autofill_module, "download_cover_image", no_download)
    anime = full_anime(
        db_session, sample_franchise, cover_image_file=None,
        field_marks={"cover_image_file": "does_not_exist"},
    )
    assert autofill_module._download_cover(anime, "anime", "https://x/y.jpg") is None
