"""Unit tests for app/utils/release_date.py — the single owner of the
truncated ISO-8601 release date format."""

from datetime import date
from types import SimpleNamespace

import pytest

from app.utils.release_date import (
    DATE_COLUMNS,
    RELEASE_PRIORITY,
    UNDATED,
    UNRELEASED_STATUS,
    display,
    is_unreleased,
    is_valid,
    normalize,
    sort_key,
)


@pytest.mark.parametrize("value", ["2024", "2024-05", "2024-05-17", "0001", "9999-12-31"])
def test_is_valid_accepts_the_three_legal_shapes(value):
    assert is_valid(value) is True


@pytest.mark.parametrize(
    "value",
    [
        "24",            # too short
        "2024-5",        # month not zero-padded
        "2024-05-1",     # day not zero-padded
        "2024-05-17-01", # too many components
        "JUL 2001",      # the old format is not a legal stored value
        "2024/05/17",    # wrong separator
        "",
        None,
    ],
)
def test_is_valid_rejects_everything_else(value):
    assert is_valid(value) is False


@pytest.mark.parametrize("value", ["2024-00", "2024-13", "2024-02-30", "2023-02-29", "2024-04-31"])
def test_is_valid_rejects_calendar_impossible_values(value):
    assert is_valid(value) is False


def test_is_valid_accepts_a_real_leap_day():
    assert is_valid("2024-02-29") is True


@pytest.mark.parametrize(
    "source,expected",
    [
        ("JUL 2001", "2001-07"),
        ("jul 2001", "2001-07"),
        ("  NOV 2025  ", "2025-11"),
        ("2001", "2001"),
        (2020, "2020"),
        (2020.0, "2020"),
        ("2020.0", "2020"),
        ("2001-07-20", "2001-07-20"),
        ("2001-07", "2001-07"),
        (None, None),
        ("", None),
        ("   ", None),
        ("not a date", None),
        ("MARCH 2001", None),  # only the three-letter abbreviations are recognized
    ],
)
def test_normalize_converts_every_historical_source_format(source, expected):
    assert normalize(source) == expected


def test_normalize_is_idempotent():
    assert normalize(normalize("JUL 2001")) == "2001-07"


@pytest.mark.parametrize(
    "value,expected",
    [
        ("2024", (2024, 1, 1)),
        ("2024-05", (2024, 5, 1)),
        ("2024-05-17", (2024, 5, 17)),
        (None, None),
        ("garbage", None),
    ],
)
def test_sort_key_fills_missing_precision_with_the_first_of_the_period(value, expected):
    assert sort_key(value) == expected


def test_a_year_only_value_sorts_with_not_before_the_first_of_that_year():
    assert sort_key("2024") == sort_key("2024-01-01")


def test_lexicographic_order_matches_chronological_order():
    values = ["2024-05-17", "2023", "2024-05", "2024", "2023-12-31"]
    assert sorted(values) == ["2023", "2023-12-31", "2024", "2024-05", "2024-05-17"]


def test_undated_sorts_after_every_real_date():
    assert UNDATED > sort_key("9999-12-31")


@pytest.mark.parametrize("value", ["2024", "2024-05", "2024-05-17"])
def test_display_returns_the_stored_string_verbatim(value):
    assert display(value) == value


def test_display_returns_none_for_empty_values():
    assert display(None) is None
    assert display("") is None


def test_movie_priority_puts_taiwan_first():
    assert RELEASE_PRIORITY["movie"] == ("release_date_tw", "release_date_usa")


def test_anime_priority_puts_japan_first():
    assert RELEASE_PRIORITY["anime"] == ("release_date_jp", "release_date_tw")


def test_anime_movie_priority_puts_japan_first():
    assert RELEASE_PRIORITY["anime-movie"] == ("release_date_jp", "release_date_tw")


def test_date_columns_cover_every_table_with_truncated_iso_dates():
    assert set(DATE_COLUMNS) == {
        "anime",
        "anime_movies",
        "movies",
        "tv_shows",
        "cartoons",
        "manga",
        "book",
        "book_unit",
        "comic",
        "games",
        "game_copy",
        "h_comic",
        "hentai",
        "h_game",
        "studio",
    }


def test_date_columns_include_the_run_end_columns():
    assert DATE_COLUMNS["manga"][:2] == ("release_date", "end_date")
    assert DATE_COLUMNS["book"] == ("release_date_jp", "release_date_tw", "end_date")
    assert DATE_COLUMNS["comic"] == ("release_date", "end_date")
    assert DATE_COLUMNS["h_comic"] == ("release_date", "end_date")


def test_the_upcoming_volume_columns_are_release_columns():
    assert DATE_COLUMNS["manga"][2:] == ("next_vol_release_date_jp", "next_vol_release_date_tw")
    assert DATE_COLUMNS["book_unit"] == ("release_date_jp", "release_date_tw")


# ---------------------------------------------------------------------------
# is_unreleased - whether an entry is out yet, as an order follower sees it
# ---------------------------------------------------------------------------

TODAY = date(2026, 11, 30)


@pytest.mark.parametrize(
    "media_type, field, value",
    [
        ("anime", "airing_status", "Not Yet Aired"),
        ("tv-show", "airing_status", "Not Yet Aired"),
        ("cartoon", "airing_status", "Not Yet Aired"),
        ("hentai", "airing_status", "Not Yet Aired"),
        ("movie", "release_status", "Not Released"),
        ("anime-movie", "release_status", "Not Released"),
        ("game", "release_status", "Unreleased"),
        ("h-game", "release_status", "Unreleased"),
        ("manga", "serialization_status", "未出"),
        ("book", "serialization_status", "未出"),
        ("h-comic", "serialization_status", "未出"),
    ],
)
def test_the_types_not_out_yet_status_is_unreleased(media_type, field, value):
    # A past date does not overrule the status.
    entry = SimpleNamespace(**{field: value}, release_date="2001", release_date_jp="2001",
                            release_date_tw="2001")
    assert is_unreleased(media_type, entry, TODAY) is True


@pytest.mark.parametrize(
    "media_type, field, value",
    [
        ("anime", "airing_status", "Airing"),
        ("movie", "release_status", "Released"),
        ("game", "release_status", "Released"),
        # Early Access is playable, so it is out.
        ("game", "release_status", "Early Access"),
        ("book", "serialization_status", "連載中"),
        ("comic", "serialization_status", "連載中"),
    ],
)
def test_any_other_status_is_released_whatever_the_date(media_type, field, value):
    entry = SimpleNamespace(**{field: value}, release_date="2099", release_date_jp="2099",
                            release_date_tw="2099", release_date_usa="2099")
    assert is_unreleased(media_type, entry, TODAY) is False


@pytest.mark.parametrize(
    "stored, expected",
    [
        ("2026-12-01", True),
        ("2027", True),
        ("2026-11-30", False),
        # A partial date counts from the first of its period.
        ("2026-11", False),
        ("2026", False),
        (None, False),
    ],
)
def test_with_no_status_the_primary_date_decides(stored, expected):
    entry = SimpleNamespace(airing_status=None, release_date=stored)
    assert is_unreleased("tv-show", entry, TODAY) is expected


def test_the_date_fallback_reads_the_primary_release_column():
    # A movie's primary date is its TW one; the USA date is the fallback.
    entry = SimpleNamespace(
        release_status=None, release_date_tw="2027-01-01", release_date_usa="2020"
    )
    assert is_unreleased("movie", entry, TODAY) is True


def test_every_status_column_exists_on_its_model():
    from app.services.domain.order import MEDIA_TYPE_MODELS

    assert set(UNRELEASED_STATUS) == set(MEDIA_TYPE_MODELS)
    for media_type, (field, _values) in UNRELEASED_STATUS.items():
        columns = MEDIA_TYPE_MODELS[media_type].__table__.columns
        assert field in columns, f"{media_type} has no {field}"
