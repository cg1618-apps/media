"""
AniList rides the existing anime/manga/book pipelines rather than adding one.

An empty AniList rating, rank, popularity rank or AniList link makes an entry
eligible for Fill (has_missing_values_anilist), except the three values on an
unreleased entry, which has none yet - as its MAL rating and rank are exempt.
The values stay out of the *_FIELDS_TO_FILL column lists: the link is a
media_source row, so the check needs the session the specs' fill_eligible
passes.
"""

import uuid

from app.services.domain.credits import replace_credits
from app.services.domain.sources import upsert_main_source
from app.services.pipelines.specs import PIPELINES
from app.utils.source_fields import ANILIST_VALUE
from app.utils.utils import (
    ANIME_FIELDS_TO_FILL,
    ANIME_MOVIE_FIELDS_TO_FILL,
    BOOK_FIELDS_TO_FILL,
    MANGA_FIELDS_TO_FILL,
)

ANILIST_COLUMNS = {"anilist_rating", "anilist_rank", "anilist_popularity_rank"}


def test_anilist_columns_are_not_in_the_column_lists():
    for fields in (
        ANIME_FIELDS_TO_FILL,
        ANIME_MOVIE_FIELDS_TO_FILL,
        MANGA_FIELDS_TO_FILL,
        BOOK_FIELDS_TO_FILL,
    ):
        assert ANILIST_COLUMNS.isdisjoint(fields)


def _complete_anime(db_session, anime, *, link=True):
    from app.services.domain.aliases import record_source_values

    """An anime nothing but AniList could still fill."""
    anime.mal_id = 1
    anime.airing_type = "Movie"
    anime.airing_status = "Finished Airing"
    anime.release_season = "WIN"
    anime.release_date_jp = "2020-01-01"
    anime.runtime_min = 90
    anime.mal_rating = 8.0
    anime.mal_rank = "10"
    anime.ep_total = 1
    anime.cover_image_file = "c.jpg"
    anime.anilist_rating = 80
    anime.anilist_rank = 10
    anime.anilist_popularity_rank = 20
    if link:
        upsert_main_source(
            db_session, anime.system_id, "reference", ANILIST_VALUE,
            "https://anilist.co/anime/1",
        )
    # MAL's genres already recorded, so the source-value clause admits
    # nothing and these tests see the AniList clause they are about.
    record_source_values(
        db_session, anime, "anime", "mal", {"genre": ["Drama"]}, additive=False
    )
    # A studio credited, so the credit clause admits nothing either.
    replace_credits(db_session, "anime", anime.system_id, "studio", ["Studio"])
    db_session.flush()
    return anime


class TestAniListFillEligibility:
    def test_a_complete_entry_is_not_picked(self, db_session, sample_anime):
        """The mirror of the tests below, on the same fixture."""
        anime = _complete_anime(db_session, sample_anime)
        assert PIPELINES["anime"].fill_eligible(db_session, anime) is False

    def test_an_empty_anilist_rating_is_picked(self, db_session, sample_anime):
        anime = _complete_anime(db_session, sample_anime)
        anime.anilist_popularity_rank = None
        assert PIPELINES["anime"].fill_eligible(db_session, anime) is True

    def test_a_missing_anilist_link_is_picked(self, db_session, sample_anime):
        anime = _complete_anime(db_session, sample_anime, link=False)
        assert PIPELINES["anime"].fill_eligible(db_session, anime) is True

    def test_an_unreleased_entry_is_exempt_from_the_values(self, db_session, sample_anime):
        anime = _complete_anime(db_session, sample_anime)
        anime.airing_status = "Not Yet Aired"
        anime.mal_rating = anime.mal_rank = None
        anime.anilist_rating = anime.anilist_rank = anime.anilist_popularity_rank = None
        assert PIPELINES["anime"].fill_eligible(db_session, anime) is False

    def test_an_unreleased_entry_without_an_anilist_link_is_not_picked(
        self, db_session, sample_anime
    ):
        """The mirror is test_a_missing_anilist_link_is_picked: the same
        missing link on a released entry is picked."""
        anime = _complete_anime(db_session, sample_anime, link=False)
        anime.airing_status = "Not Yet Aired"
        assert PIPELINES["anime"].fill_eligible(db_session, anime) is False

    def test_the_four_specs_ask_about_anilist(self, db_session, monkeypatch):
        """Each of the four specs consults the AniList check."""
        from app.services.pipelines import specs as specs_module

        monkeypatch.setattr(specs_module, "has_missing_values_anilist", lambda db, e: True)
        monkeypatch.setattr(specs_module, "has_missing_credits", lambda db, t, e: False)
        for key, name in (
            ("anime", "has_missing_values_anime"),
            ("anime-movie", "has_missing_values_anime_movie"),
            ("manga", "has_missing_values_manga"),
            ("book", "has_missing_values_book"),
        ):
            monkeypatch.setattr(specs_module, name, lambda e: False)
            entry = type("E", (), {"mal_id": 1, "mal_link": "x", "openlibrary_id": None})()
            assert PIPELINES[key].fill_eligible(db_session, entry) is True, key


def test_the_four_anilist_pipelines_prime_the_cache():
    for key in ("anime", "anime-movie", "manga", "book"):
        assert PIPELINES[key].prime is not None, key


def test_the_four_anilist_pipelines_reset_the_cache_when_the_run_ends():
    """
    The mirror of the prime test: run_replace_single never primes, so without
    post_run a run's cached answers outlive it and a single-entry Replace
    serves a stale record while making no request at all.
    """
    for key in ("anime", "anime-movie", "manga", "book"):
        assert PIPELINES[key].post_run is not None, key


def test_pipelines_without_anilist_do_not_reset_it():
    for key in ("movie", "tv-show", "cartoon", "comic"):
        assert PIPELINES[key].post_run is None, key


def test_pipelines_without_anilist_do_not_prime_it():
    """Movie, TV show, cartoon and comic have no AniList record to fetch."""
    for key in ("movie", "tv-show", "cartoon", "comic"):
        assert PIPELINES[key].prime is None, key


def test_fill_calls_both_sources_for_anime(monkeypatch, db_session, sample_anime):
    from app.services.pipelines import specs as specs_module

    called = []
    monkeypatch.setattr(
        specs_module, "autofill_anime_from_mal",
        lambda e, force_replace_ratings=True, db=None, additive_tags=True: called.append("mal"),
    )
    monkeypatch.setattr(
        specs_module, "autofill_from_anilist",
        lambda e, t, db=None, overwrite=True: called.append(f"anilist:{t}"),
    )

    PIPELINES["anime"].fill(db_session, sample_anime)

    assert called == ["mal", "anilist:ANIME"]


def test_manga_fill_gives_anilist_the_session(monkeypatch, db_session, sample_manga):
    """
    Manga's Tenrai autofill takes no db and is left alone; the AniList half
    needs one for its media_source row and gets it from the spec helper.
    """
    from app.services.pipelines import specs as specs_module

    seen = {}
    monkeypatch.setattr(
        specs_module, "autofill_manga_from_mal",
        lambda e, force_replace_ratings=True, db=None, additive_tags=True: None,
    )
    monkeypatch.setattr(
        specs_module, "autofill_from_anilist",
        lambda e, t, db=None, overwrite=True: seen.update(db=db, type=t),
    )

    PIPELINES["manga"].fill(db_session, sample_manga)

    assert seen["db"] is db_session
    assert seen["type"] == "MANGA"


def test_book_with_no_mal_link_uses_openlibrary_not_anilist(
    monkeypatch, db_session, sample_franchise
):
    """
    _fill_book is the single non-uniform routing arm: a mal_link means
    Tenrai (+ AniList), no mal_link means Open Library only. Nothing else
    covered this branch, so a future edit could route an Open Library-only
    book into AniList (which has nothing to key on without a mal_id)
    silently.
    """
    from app import models
    from app.services.pipelines import specs as specs_module

    book = models.Book(
        system_id=uuid.uuid4(),
        franchise_id=sample_franchise.system_id,
        book_name_en="Test Book",
    )
    db_session.add(book)
    db_session.flush()
    assert book.mal_link is None

    called = []
    monkeypatch.setattr(
        specs_module, "autofill_book_from_openlibrary",
        lambda e, db: called.append("openlibrary"),
    )
    monkeypatch.setattr(
        specs_module, "autofill_book_from_mal",
        lambda e, force_replace_ratings=True, db=None, additive_tags=True: called.append("mal"),
    )
    monkeypatch.setattr(
        specs_module, "autofill_from_anilist",
        lambda e, t, db=None, overwrite=True: called.append(f"anilist:{t}"),
    )

    PIPELINES["book"].fill(db_session, book)

    assert called == ["openlibrary"]
