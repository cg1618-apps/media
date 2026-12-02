"""Unit tests for the duplicate key of every media type (R2's table).

Same stub-session shape as test_game_duplicates: a finder's only database
access is one `db.query(Model)...all()`.

Every "not a duplicate" case is built from two rows that share a name and
agree on every other key field, so it would cluster if the field under test
were left out of the key; its mirror, the same two rows with that field
equal, does cluster.
"""

import uuid

import pytest

from app.models import (
    Anime,
    AnimeMovies,
    Book,
    Cartoon,
    Collection,
    Manga,
    Movies,
    Series,
    TVShows,
)
from app.services.domain.duplicates import (
    find_duplicate_anime,
    find_duplicate_anime_movie,
    find_duplicate_book,
    find_duplicate_cartoon,
    find_duplicate_collections,
    find_duplicate_manga,
    find_duplicate_movie,
    find_duplicate_series,
    find_duplicate_tv_show,
)


class _StubQuery:
    def __init__(self, rows):
        self._rows = rows

    def filter(self, *_args, **_kwargs):
        return self

    def all(self):
        return self._rows


class _StubSession:
    def __init__(self, rows):
        self._rows = rows

    def query(self, _model):
        return _StubQuery(self._rows)


FRANCHISE = uuid.uuid4()
SERIES = uuid.uuid4()


def _row(model, name_field, **kwargs):
    kwargs.setdefault("system_id", uuid.uuid4())
    kwargs.setdefault(name_field, "Same Name")
    return model(**kwargs)


# (finder, model, name field, base columns, the column under test, two values)
NEW_KEY_FIELDS = [
    (find_duplicate_anime_movie, AnimeMovies, "anime_movie_name_en",
     {"franchise_id": FRANCHISE}, "release_type", ("Theatrical", "ONA")),
    (find_duplicate_movie, Movies, "movie_name_en",
     {"franchise_id": FRANCHISE, "series_id": SERIES, "movie_type": "Live Action"},
     "is_main", ("Main", "Side")),
    (find_duplicate_movie, Movies, "movie_name_en",
     {"franchise_id": FRANCHISE, "series_id": SERIES, "is_main": "Main"},
     "movie_type", ("Live Action", "Documentary")),
    (find_duplicate_tv_show, TVShows, "tv_name_en",
     {"franchise_id": FRANCHISE, "series_id": SERIES, "season_part": "S1",
      "is_main": "Main", "region": "US"},
     "airing_type", ("TV", "Special")),
    (find_duplicate_tv_show, TVShows, "tv_name_en",
     {"franchise_id": FRANCHISE, "series_id": SERIES, "season_part": "S1",
      "is_main": "Main", "airing_type": "TV"},
     "region", ("US", "KR")),
    (find_duplicate_cartoon, Cartoon, "cartoon_name_en",
     {"franchise_id": FRANCHISE, "series_id": SERIES, "season_part": "S1",
      "is_main": "Main"},
     "airing_type", ("TV", "Movie")),
    (find_duplicate_manga, Manga, "manga_name_en",
     {"franchise_id": FRANCHISE, "series_id": SERIES, "is_main": "Main"},
     "region", ("JP", "KR")),
    (find_duplicate_book, Book, "book_name_en",
     {"franchise_id": FRANCHISE, "series_id": SERIES, "is_main": "Main",
      "type": "輕小說", "version": "Original"},
     "region", ("JP", "TW")),
    (find_duplicate_book, Book, "book_name_en",
     {"franchise_id": FRANCHISE, "series_id": SERIES, "is_main": "Main",
      "region": "JP", "version": "Original"},
     "type", ("輕小說", "網路小說")),
    (find_duplicate_book, Book, "book_name_en",
     {"franchise_id": FRANCHISE, "series_id": SERIES, "is_main": "Main",
      "region": "JP", "type": "輕小說"},
     "version", ("Original", "Translated")),
]


def _case_id(case):
    return f"{case[1].__name__}-{case[4]}"


@pytest.mark.parametrize("case", NEW_KEY_FIELDS, ids=_case_id)
def test_a_different_key_field_is_not_a_duplicate(case):
    finder, model, name_field, base, field, (one, other) = case
    rows = [
        _row(model, name_field, **base, **{field: one}),
        _row(model, name_field, **base, **{field: other}),
    ]
    assert finder(_StubSession(rows)) == []


@pytest.mark.parametrize("case", NEW_KEY_FIELDS, ids=_case_id)
def test_the_same_key_field_is_a_duplicate(case):
    """The mirror: the same two rows with the field equal."""
    finder, model, name_field, base, field, (one, _other) = case
    rows = [
        _row(model, name_field, **base, **{field: one}),
        _row(model, name_field, **base, **{field: one}),
    ]
    [cluster] = finder(_StubSession(rows))
    assert len(cluster) == 2
    assert cluster[0][field] == one


# --- A blank franchise or series counts as equal ---------------------------

NO_FRANCHISE = [
    (find_duplicate_anime, Anime, "anime_name_en", {"airing_type": "TV"}),
    (find_duplicate_anime_movie, AnimeMovies, "anime_movie_name_en", {}),
    (find_duplicate_movie, Movies, "movie_name_en", {}),
    (find_duplicate_tv_show, TVShows, "tv_name_en", {}),
    (find_duplicate_cartoon, Cartoon, "cartoon_name_en", {}),
    (find_duplicate_manga, Manga, "manga_name_en", {}),
    (find_duplicate_book, Book, "book_name_en", {}),
    (find_duplicate_series, Series, "series_name_en", {}),
]


@pytest.mark.parametrize("case", NO_FRANCHISE, ids=lambda c: c[1].__name__)
def test_two_records_without_a_franchise_are_compared(case):
    finder, model, name_field, base = case
    rows = [_row(model, name_field, **base), _row(model, name_field, **base)]
    [cluster] = finder(_StubSession(rows))
    assert cluster[0]["franchise_id"] is None


@pytest.mark.parametrize("case", NO_FRANCHISE, ids=lambda c: c[1].__name__)
def test_a_record_without_a_franchise_is_not_one_with_a_franchise(case):
    """The mirror: the same two names, one row in a franchise."""
    finder, model, name_field, base = case
    rows = [
        _row(model, name_field, **base),
        _row(model, name_field, **base, franchise_id=FRANCHISE),
    ]
    assert finder(_StubSession(rows)) == []


# --- Collections: any name, nothing else ------------------------------------


def _collection(**kwargs):
    kwargs.setdefault("system_id", uuid.uuid4())
    return Collection(**kwargs)


def test_collections_sharing_one_alt_piece_are_duplicates():
    rows = [
        _collection(collection_name_en="Monogatari", collection_name_alt="物語, Bakemonogatari"),
        _collection(collection_name_cn="物語系列", collection_name_alt="bakemonogatari"),
    ]
    [cluster] = find_duplicate_collections(_StubSession(rows))
    assert {row["system_id"] for row in cluster} == {str(r.system_id) for r in rows}


def test_collections_sharing_no_name_are_not_duplicates():
    rows = [
        _collection(collection_name_en="Monogatari", collection_name_alt="物語"),
        _collection(collection_name_en="Monogatari Series", collection_name_alt="物語 2"),
    ]
    assert find_duplicate_collections(_StubSession(rows)) == []
