"""
The MAL autofills credit studios (anime, anime movie) and authors (manga,
book) - only into a role the entry has no credits for, and only a studio or
person found by MAL id or by one name match. Nothing is created: a name that
matches nothing, or several rows, is held for MAL names not matched (R11). A
role that already has credits is left as it is, but a credited row MAL names
by name and that has no MAL id is given MAL's.
"""

import pytest

from app import models
from app.services.domain import autofill as autofill_module
from app.services.domain.autofill import (
    autofill_anime_from_mal,
    autofill_anime_movie_from_mal,
    autofill_book_from_mal,
    autofill_manga_from_mal,
)
from app.services.domain.credits import credit_names, replace_credits

ANIME_RAW = {
    "type": "TV",
    "status": "Finished Airing",
    "score": 9.0,
    "rank": 3,
    "images": {},
    "studios": [
        {
            "mal_id": 11,
            "name": "Madhouse",
            "url": "https://myanimelist.net/anime/producer/11/Madhouse",
        }
    ],
}

MANGA_RAW = {
    "status": "Finished",
    "score": 8.6,
    "rank": 50,
    "images": {},
    "authors": [
        {
            "mal_id": 2619,
            "name": "Ohba, Tsugumi",
            "url": "https://myanimelist.net/people/2619/Tsugumi_Ohba",
            "role": "Story",
        },
        {
            "mal_id": 1893,
            "name": "Obata, Takeshi",
            "url": "https://myanimelist.net/people/1893/Takeshi_Obata",
            "role": "Art",
        },
    ],
}


@pytest.fixture(autouse=True)
def tenrai(monkeypatch):
    monkeypatch.setattr(autofill_module, "fetch_tenrai_anime_data", lambda mal_id: ANIME_RAW)
    monkeypatch.setattr(
        autofill_module, "fetch_tenrai_manga_novel_data", lambda mal_id: MANGA_RAW
    )


@pytest.fixture
def anime_movie(db_session, sample_franchise):
    entry = models.AnimeMovies(
        franchise_id=sample_franchise.system_id, anime_movie_name_en="Movie", mal_id=5
    )
    db_session.add(entry)
    db_session.flush()
    return entry


@pytest.fixture
def book(db_session, sample_franchise):
    entry = models.Book(
        franchise_id=sample_franchise.system_id, book_name_en="Book", mal_id=21,
        mal_link="https://myanimelist.net/manga/21",
    )
    db_session.add(entry)
    db_session.flush()
    return entry


@pytest.fixture
def manga(db_session, sample_franchise):
    entry = models.Manga(franchise_id=sample_franchise.system_id, manga_name_en="Manga", mal_id=21)
    db_session.add(entry)
    db_session.flush()
    return entry


def _held(db_session, media_id):
    return {
        (h.role, h.kind, h.mal_name, h.mal_id)
        for h in db_session.query(models.MalUnmatchedName).filter_by(media_id=media_id)
    }


def test_anime_whose_studio_is_found_by_name_gets_it_linked(db_session, sample_anime):
    db_session.add(models.Studio(name_en="Madhouse"))
    db_session.flush()
    sample_anime.mal_id = 52991
    autofill_anime_from_mal(sample_anime, db=db_session)

    assert credit_names(db_session, sample_anime.system_id, "studio") == ["Madhouse"]
    studio = db_session.query(models.Studio).one()
    assert (studio.mal_id, studio.mal_link) == (11, ANIME_RAW["studios"][0]["url"])
    assert _held(db_session, sample_anime.system_id) == set()


def test_an_unknown_studio_is_held_not_created(db_session, sample_anime):
    """The mirror of the test above: the same fetch with no Madhouse stored."""
    sample_anime.mal_id = 52991
    autofill_anime_from_mal(sample_anime, db=db_session)

    assert credit_names(db_session, sample_anime.system_id, "studio") == []
    assert db_session.query(models.Studio).count() == 0
    assert _held(db_session, sample_anime.system_id) == {("studio", "none", "Madhouse", 11)}


def test_a_later_fetch_that_finds_the_studio_releases_the_held_row(db_session, sample_anime):
    sample_anime.mal_id = 52991
    autofill_anime_from_mal(sample_anime, db=db_session)
    db_session.add(models.Studio(name_en="Madhouse"))
    db_session.flush()

    autofill_anime_from_mal(sample_anime, db=db_session)

    assert credit_names(db_session, sample_anime.system_id, "studio") == ["Madhouse"]
    assert _held(db_session, sample_anime.system_id) == set()


def test_holding_twice_keeps_one_row(db_session, sample_anime):
    sample_anime.mal_id = 52991
    autofill_anime_from_mal(sample_anime, db=db_session)
    autofill_anime_from_mal(sample_anime, db=db_session)
    assert db_session.query(models.MalUnmatchedName).count() == 1


def test_anime_movie_with_no_studio_gets_mals_by_mal_id(db_session, anime_movie):
    db_session.add(models.Studio(name_en="Madhouse Inc.", mal_id=11))
    db_session.flush()
    autofill_anime_movie_from_mal(anime_movie, db=db_session)
    assert credit_names(db_session, anime_movie.system_id, "studio") == ["Madhouse Inc."]
    # MAL's spelling, none of its names, lands in its Alt name.
    assert db_session.query(models.Studio).one().name_alt == "Madhouse"


def test_a_credited_studio_is_left_alone_and_linked_when_mal_names_it(db_session, sample_anime):
    # MAL names Madhouse; the entry already credits Madhouse (no MAL id) and
    # Bones. Neither is replaced, nothing is added, and Madhouse gets MAL's id.
    replace_credits(db_session, "anime", sample_anime.system_id, "studio", ["Bones", "MADHOUSE"])
    sample_anime.mal_id = 52991

    autofill_anime_from_mal(sample_anime, db=db_session)

    assert credit_names(db_session, sample_anime.system_id, "studio") == ["Bones", "MADHOUSE"]
    by_name = {s.name_en: s for s in db_session.query(models.Studio)}
    assert set(by_name) == {"Bones", "MADHOUSE"}
    assert by_name["MADHOUSE"].mal_id == 11
    assert by_name["Bones"].mal_id is None


def test_a_credited_studio_with_another_mal_id_keeps_it(db_session, sample_anime):
    replace_credits(db_session, "anime", sample_anime.system_id, "studio", ["Madhouse"])
    db_session.query(models.Studio).one().mal_id = 999
    sample_anime.mal_id = 52991

    autofill_anime_from_mal(sample_anime, db=db_session)

    assert db_session.query(models.Studio).one().mal_id == 999


@pytest.mark.parametrize("fill, entry_fixture, author_role", [
    (autofill_manga_from_mal, "manga", "author"),
    (autofill_book_from_mal, "book", "author"),
])
def test_manga_and_book_get_authors_and_illustrators(
    request, db_session, fill, entry_fixture, author_role
):
    entry = request.getfixturevalue(entry_fixture)
    db_session.add_all([
        models.Person(name_en="Tsugumi Ohba", mal_id=2619),
        models.Person(name_en="Takeshi Obata"),
    ])
    db_session.flush()
    fill(entry, db=db_session)

    assert credit_names(db_session, entry.system_id, author_role) == ["Tsugumi Ohba"]
    assert credit_names(db_session, entry.system_id, "illustrator") == ["Takeshi Obata"]
    ohba = db_session.query(models.Person).filter_by(mal_id=2619).one()
    media_type = "manga" if entry_fixture == "manga" else "book"
    assert (author_role, media_type) in {(r.role, r.scope) for r in ohba.roles}


def test_only_the_empty_role_is_filled(db_session, manga):
    replace_credits(db_session, "manga", manga.system_id, "author", ["Someone Else"])
    db_session.add(models.Person(name_en="Takeshi Obata"))
    db_session.flush()

    autofill_manga_from_mal(manga, db=db_session)

    assert credit_names(db_session, manga.system_id, "author") == ["Someone Else"]
    assert credit_names(db_session, manga.system_id, "illustrator") == ["Takeshi Obata"]


def test_an_ambiguous_author_is_held_and_the_rest_still_land(db_session, manga):
    db_session.add_all([
        models.Person(name_en="Tsugumi Ohba"), models.Person(name_jp="Tsugumi Ohba"),
        models.Person(name_en="Takeshi Obata"),
    ])
    db_session.flush()

    autofill_manga_from_mal(manga, db=db_session)

    assert credit_names(db_session, manga.system_id, "author") == []
    assert credit_names(db_session, manga.system_id, "illustrator") == ["Takeshi Obata"]
    assert db_session.query(models.Person).count() == 3
    held = db_session.query(models.MalUnmatchedName).one()
    assert (held.role, held.kind, held.mal_name) == ("author", "several", "Ohba, Tsugumi")
    assert len(held.candidate_ids) == 2


def test_without_a_session_no_credit_is_written(db_session, manga):
    # The pure-mapping tests call the autofills with no session; they must
    # still map the columns.
    autofill_manga_from_mal(manga)
    assert manga.serialization_status == "完結"
    assert db_session.query(models.Person).count() == 0
