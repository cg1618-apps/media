"""
Unit tests for checking rules in app/services/domain/checking.py

Uses SimpleNamespace to create mock Anime objects — no DB required.
"""

import types

import pytest

from app.services.domain import (
    has_missing_values_anime,
)


def make_anime(**kwargs):
    """Returns a fully-populated Anime-like object that passes has_missing_values_anime."""
    defaults = dict(
        airing_type="TV",
        airing_status="Finished Airing",
        release_season="WIN",
        release_date_jp="2023-01-07",
        release_date_tw="2023-01-07",
        runtime_min=24,
        mal_rating=8.5,
        mal_rank="42",
        ep_total=12,
        cover_image_file="abc123.jpg",
        # ep_previous fields (only checked if TV/ONA + no ep_special + has season_part)
        ep_previous=0,
        ep_special=None,
        season_part="Season 1",
        # For check_is_tv_completed
        watching_status="Active Watching",
        ep_fin=0,
    )
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


# ---------------------------------------------------------------------------
# has_missing_values_anime
# ---------------------------------------------------------------------------


class TestHasMissingValues:
    def test_fully_populated_returns_false(self):
        anime = make_anime()
        assert has_missing_values_anime(anime) is False

    def test_missing_airing_type_returns_true(self):
        anime = make_anime(airing_type=None)
        assert has_missing_values_anime(anime) is True

    def test_missing_cover_image_returns_true(self):
        anime = make_anime(cover_image_file=None)
        assert has_missing_values_anime(anime) is True

    def test_empty_string_treated_as_missing(self):
        anime = make_anime(release_season="")
        assert has_missing_values_anime(anime) is True

    def test_whitespace_only_treated_as_missing(self):
        anime = make_anime(release_season="   ")
        assert has_missing_values_anime(anime) is True

    def test_not_yet_aired_skips_mal_rating_check(self):
        # mal_rating and mal_rank should be ignored when airing_status is "Not Yet Aired"
        anime = make_anime(
            airing_status="Not Yet Aired", mal_rating=None, mal_rank=None
        )
        assert has_missing_values_anime(anime) is False

    def test_not_yet_aired_still_checks_other_fields(self):
        anime = make_anime(airing_status="Not Yet Aired", ep_total=None)
        assert has_missing_values_anime(anime) is True

    def test_ep_previous_checked_when_tv_with_season(self):
        # TV + no ep_special + has season_part → ep_previous must be set
        anime = make_anime(
            airing_type="TV", ep_special=None, season_part="Season 2", ep_previous=None
        )
        assert has_missing_values_anime(anime) is True

    def test_ep_previous_not_checked_for_movie(self):
        # Non-TV/ONA types don't need ep_previous
        anime = make_anime(
            airing_type="Movie", ep_special=None, season_part=None, ep_previous=None
        )
        assert has_missing_values_anime(anime) is False

    def test_ep_previous_not_checked_when_ep_special_set(self):
        # ep_special set → skip ep_previous check
        anime = make_anime(
            airing_type="TV", ep_special="1", season_part="Season 2", ep_previous=None
        )
        assert has_missing_values_anime(anime) is False

    def test_ep_previous_not_checked_when_no_season_part(self):
        # No season_part → skip ep_previous check
        anime = make_anime(
            airing_type="TV", ep_special=None, season_part=None, ep_previous=None
        )
        assert has_missing_values_anime(anime) is False

    def test_ona_type_also_checks_ep_previous(self):
        anime = make_anime(
            airing_type="ONA", ep_special=None, season_part="Season 2", ep_previous=None
        )
        assert has_missing_values_anime(anime) is True


# ---------------------------------------------------------------------------
# The retired source columns
# ---------------------------------------------------------------------------


def test_no_fill_list_names_a_retired_source_column():
    """
    A dropped column read through getattr(..., None) is permanently blank, so
    naming one here would mark every entry "needs Fill" forever - the trap the
    comment above MOVIE_FIELDS_TO_FILL already warns about.
    """
    from app.utils import utils

    retired = {
        "source_other",
        "source_baha",
        "baha_link",
        "source_netflix",
        "official_link",
        "twitter_link",
        "anilist_link",
    }
    for name in dir(utils):
        if not name.endswith("_FIELDS_TO_FILL"):
            continue
        assert not retired & set(getattr(utils, name)), (
            f"{name} names a retired source column"
        )


# ---------------------------------------------------------------------------
# apply_check_baha
# ---------------------------------------------------------------------------
# Now a database rule - it writes `available` on the entry's Bahamut
# media_source row rather than the retired source_baha column - so its tests
# live in tests/api/test_check_baha_source.py.


# ---------------------------------------------------------------------------
# Manga and book: unreleased ratings, and a finished entry's totals
# ---------------------------------------------------------------------------


def make_manga(**kwargs):
    defaults = dict(
        mal_link="https://myanimelist.net/manga/1",
        serialization_status="連載",
        release_date="2020-04-01",
        end_date="2021-06-30",
        mal_rating=8.0,
        mal_rank="10",
        cover_image_file="c.jpg",
        vol_total=None,
        vol_total_original=None,
        ch_total=None,
    )
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


@pytest.mark.parametrize("check", ["manga", "book"])
class TestMangaBookRules:
    @staticmethod
    def _check(check, **kwargs):
        from app.services.domain import has_missing_values_book, has_missing_values_manga

        entry = make_manga(release_date_jp="2020-04-01", **kwargs)
        return (has_missing_values_manga if check == "manga" else has_missing_values_book)(entry)

    def test_unreleased_skips_empty_mal_rating_and_rank(self, check):
        assert self._check(check, serialization_status="未出", mal_rating=None, mal_rank=None) is False

    def test_released_requires_mal_rating(self, check):
        """The mirror: the same blanks on a 連載 entry are missing."""
        assert self._check(check, mal_rating=None, mal_rank=None) is True

    def test_finished_with_one_total_empty_is_missing(self, check):
        totals = (
            {"vol_total": 10} if check == "manga" else {"vol_total_original": 10}
        )
        assert self._check(check, serialization_status="完結", **totals) is True

    def test_finished_with_both_totals_is_complete(self, check):
        totals = (
            {"vol_total": 10} if check == "manga" else {"vol_total_original": 10}
        )
        assert self._check(check, serialization_status="完結", ch_total=90, **totals) is False


def test_an_anime_movie_with_no_length_is_missing():
    from app.services.domain import has_missing_values_anime_movie

    movie = types.SimpleNamespace(
        release_status="Released", release_date_jp="2020-04-01", length_min=None,
        mal_rating=8.0, mal_rank="1", cover_image_file="c.jpg",
    )
    assert has_missing_values_anime_movie(movie) is True
    movie.length_min = 100
    assert has_missing_values_anime_movie(movie) is False
