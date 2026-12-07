"""Unit tests for size-bucket arithmetic and inheritance."""

import pytest

from app.services.domain.size_group import (
    anime_counts_toward_size,
    bucket_for,
    effective_bucket,
)

# --- bucket_for: boundaries ------------------------------------------------


@pytest.mark.parametrize(
    "measure,expected",
    [
        (1, "12ep"),
        (12, "12ep"),
        (12.5, "24ep"),
        (13, "24ep"),
        (24, "24ep"),
        (25, "24ep"),
        (29, "24ep"),
        (29.5, "24ep"),
        (30, "30ep_plus"),
        (51, "30ep_plus"),
    ],
)
def test_anime_bucket_boundaries(measure, expected):
    assert bucket_for("anime", measure) == expected


@pytest.mark.parametrize(
    "airing_type,ep_total,ep_special,expected",
    [
        ("TV", 12, None, True),
        ("TV", None, None, True),
        ("ONA", 6, None, True),
        ("ONA", 5.5, None, False),
        ("ONA", None, None, False),
        ("Movie", 1, None, False),
        ("OVA", 6, None, False),
        ("OAD", 6, None, False),
        ("Special", 6, None, False),
        (None, 12, None, False),
        ("TV", 1, "13.5", False),
    ],
)
def test_which_anime_count_toward_a_size(airing_type, ep_total, ep_special, expected):
    assert anime_counts_toward_size(airing_type, ep_total, ep_special) is expected


@pytest.mark.parametrize(
    "measure,expected",
    [(1, "1season"), (2, "2season"), (3, "3season_plus"), (9, "3season_plus")],
)
def test_tv_show_bucket_boundaries(measure, expected):
    assert bucket_for("tv-show", measure) == expected


def test_cartoon_uses_the_same_bands_as_tv_show():
    assert bucket_for("cartoon", 2) == "2season"


@pytest.mark.parametrize(
    "measure,expected",
    [
        (1, "standalone"),
        (2, "2_3movies"),
        (3, "2_3movies"),
        (4, "4movies_plus"),
    ],
)
def test_movie_bucket_boundaries(measure, expected):
    assert bucket_for("movie", measure) == expected


@pytest.mark.parametrize(
    "measure,expected",
    [(1, "1_3"), (3, "1_3"), (4, "4_10"), (10, "4_10"), (11, "11_plus")],
)
def test_comic_bucket_boundaries(measure, expected):
    assert bucket_for("comic", measure) == expected


def test_unbucketed_types_have_no_bucket():
    assert bucket_for("manga", 5) is None
    assert bucket_for("book", 5) is None
    assert bucket_for("anime-movie", 5) is None


def test_zero_and_none_measures_have_no_bucket():
    assert bucket_for("anime", 0) is None
    assert bucket_for("anime", None) is None
    assert bucket_for("comic", 0) is None


# --- effective_bucket: manual wins per key ---------------------------------


def test_manual_overrides_derived_for_that_key():
    derived = {"anime": "24ep", "tv-show": "2season"}
    manual = {"anime": "12ep"}
    assert effective_bucket(derived, manual, "anime") == "12ep"
    # The un-overridden key still reads from derived.
    assert effective_bucket(derived, manual, "tv-show") == "2season"


def test_derived_is_used_when_no_manual_key_exists():
    assert effective_bucket({"anime": "24ep"}, {}, "anime") == "24ep"
    assert effective_bucket({"anime": "24ep"}, None, "anime") == "24ep"


def test_missing_key_everywhere_yields_none():
    assert effective_bucket({"anime": "24ep"}, {}, "movie") is None
    assert effective_bucket(None, None, "anime") is None
