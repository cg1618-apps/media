"""
Unit tests for utils/utils.py

Tests pure functions with no DB or network dependencies.
"""

import pytest

from app.utils.utils import (
    calculate_seasonal_from_month,
    chinese_numeral_to_int,
    extract_anidb_aid,
    extract_mal_id_anime,
    extract_season_from_chinese_title,
    extract_season_from_title,
    validate_ch_math,
    validate_episode_math,
    validate_vol_math,
)


class TestValidateEpisodeMath:
    def test_valid_integers_pass_through(self):
        total, fin = validate_episode_math(12, 5)
        assert total == 12
        assert fin == 5

    def test_fin_clamped_when_exceeds_total(self):
        total, fin = validate_episode_math(12, 99)
        assert total == 12
        assert fin == 12

    def test_none_total_returns_none(self):
        total, fin = validate_episode_math(None, 5)
        assert total is None
        assert fin == 5

    def test_empty_string_total_returns_none(self):
        total, fin = validate_episode_math("", 5)
        assert total is None

    def test_question_mark_total_returns_none(self):
        total, fin = validate_episode_math("?", 0)
        assert total is None

    def test_float_string_parsed(self):
        total, fin = validate_episode_math("12.0", "5.0")
        assert total == 12
        assert fin == 5

    def test_a_fraction_is_kept(self):
        # Progress counts are floats: 2.5 episodes is not 2.
        total, fin = validate_episode_math(12.5, "2.5")
        assert total == 12.5
        assert fin == 2.5

    def test_fin_clamped_to_a_fractional_total(self):
        total, fin = validate_episode_math("12.5", 13)
        assert total == 12.5
        assert fin == 12.5

    def test_a_non_finite_value_is_no_value(self):
        total, fin = validate_episode_math("nan", "inf")
        assert total is None
        assert fin == 0

    def test_none_fin_defaults_to_zero(self):
        total, fin = validate_episode_math(12, None)
        assert fin == 0

    def test_empty_fin_defaults_to_zero(self):
        total, fin = validate_episode_math(12, "")
        assert fin == 0

    def test_negative_total_clamped_to_zero(self):
        total, fin = validate_episode_math(-5, 0)
        assert total == 0

    def test_negative_fin_clamped_to_zero(self):
        total, fin = validate_episode_math(12, -3)
        assert fin == 0

    def test_zero_total_allows_zero_fin(self):
        total, fin = validate_episode_math(0, 0)
        assert total == 0
        assert fin == 0

    def test_equal_fin_and_total_allowed(self):
        total, fin = validate_episode_math(12, 12)
        assert total == 12
        assert fin == 12

    def test_string_integers_accepted(self):
        total, fin = validate_episode_math("24", "10")
        assert total == 24
        assert fin == 10


@pytest.mark.parametrize("validate", [validate_vol_math, validate_ch_math])
class TestValidateVolAndChMath:
    def test_a_fraction_is_kept(self, validate):
        assert validate(10.5, 3.5) == (10.5, 3.5)

    def test_fin_clamped_to_the_total(self, validate):
        assert validate(10.5, 99) == (10.5, 10.5)

    def test_negatives_clamped_to_zero(self, validate):
        assert validate(-2.5, -1.5) == (0, 0)

    def test_blank_total_is_unknown(self, validate):
        assert validate("", 3.5) == (None, 3.5)


class TestExtractMalId:
    def test_valid_mal_url_returns_id(self):
        url = "https://myanimelist.net/anime/1234/some-title"
        assert extract_mal_id_anime(url) == 1234

    def test_url_without_anime_path_returns_none(self):
        assert extract_mal_id_anime("https://myanimelist.net/manga/1234") is None

    def test_none_input_returns_none(self):
        assert extract_mal_id_anime(None) is None

    def test_empty_string_returns_none(self):
        assert extract_mal_id_anime("") is None

    def test_plain_string_returns_none(self):
        assert extract_mal_id_anime("not a url") is None

    def test_url_with_query_params_still_extracts(self):
        url = "https://myanimelist.net/anime/5678?q=test"
        assert extract_mal_id_anime(url) == 5678


class TestExtractAnidbAid:
    @pytest.mark.parametrize(
        "url, aid",
        [
            ("https://anidb.net/anime/4521", 4521),
            ("https://anidb.net/anime/4521/", 4521),
            ("http://anidb.net/anime/4521?lang=en#main", 4521),
            ("https://anidb.net/a4521", 4521),
            ("anidb.net/anime/4521", 4521),
            ("https://anidb.net/perl-bin/animedb.pl?show=anime&aid=4521", 4521),
            ("http://anidb.net/perl-bin/animedb.pl?aid=4521&show=anime", 4521),
            ("https://ANIDB.net/Anime/4521", 4521),
        ],
    )
    def test_reads_the_aid_from_every_url_form(self, url, aid):
        assert extract_anidb_aid(url) == aid

    @pytest.mark.parametrize(
        "url",
        [
            None,
            "",
            "https://anidb.net/",
            "https://anidb.net/episode/12345",
            "https://anidb.net/creator/4521",
            "https://anidb.net/perl-bin/animedb.pl?show=ep&eid=12345",
            "https://myanimelist.net/anime/4521",
            "https://anidb.net/anime/0",
        ],
    )
    def test_a_url_naming_no_anime_is_none(self, url):
        assert extract_anidb_aid(url) is None


class TestExtractSeasonFromTitle:
    def test_season_number_extracted(self):
        assert extract_season_from_title("My Show Season 2") == "Season 2"

    def test_part_number_extracted(self):
        assert extract_season_from_title("My Show Part 3") == "Part 3"

    def test_cour_number_reads_as_a_part(self):
        assert extract_season_from_title("My Show Cour 2") == "Part 2"

    @pytest.mark.parametrize(
        "title,expected",
        [
            ("My Show 2nd Season", "Season 2"),
            ("My Show 1st Season", "Season 1"),
            ("My Show 3rd Season", "Season 3"),
            ("My Show 4th Season Part 2", "Season 4 Part 2"),
            ("My Show Part 2 Season 3", "Season 3 Part 2"),
            ("My Show Second Season", None),
            ("Counterpart 2", None),
        ],
    )
    def test_english_forms(self, title, expected):
        assert extract_season_from_title(title) == expected

    def test_none_input_returns_none(self):
        assert extract_season_from_title(None) is None

    def test_empty_string_returns_none(self):
        assert extract_season_from_title("") is None

    def test_no_season_returns_none(self):
        assert extract_season_from_title("My Show Title") is None

    def test_case_insensitive_match(self):
        assert extract_season_from_title("My Show SEASON 2") == "Season 2"

    def test_season_and_part_joined(self):
        assert extract_season_from_title("My Show Season 2 Part 1") == "Season 2 Part 1"


class TestExtractSeasonFromChineseTitle:
    @pytest.mark.parametrize(
        "title,expected",
        [
            ("我的英雄 第2季", "Season 2"),
            ("我的英雄 第二季", "Season 2"),
            ("我的英雄 第十二季", "Season 12"),
            ("我的英雄 第二十一季", "Season 21"),
            ("我的英雄 第十季", "Season 10"),
            ("我的英雄 上半", "Part 1"),
            ("我的英雄 下半", "Part 2"),
            ("我的英雄 第3部分", "Part 3"),
            ("我的英雄 第三季 第二部分", "Season 3 Part 2"),
            ("我的英雄 第2季 下半", "Season 2 Part 2"),
            ("我的英雄", None),
            (None, None),
        ],
    )
    def test_chinese_forms(self, title, expected):
        assert extract_season_from_chinese_title(title) == expected

    def test_english_forms_are_not_read_from_the_chinese_name(self):
        assert extract_season_from_chinese_title("我的英雄 Season 2") is None

    @pytest.mark.parametrize(
        "numeral,value",
        [("一", 1), ("二", 2), ("兩", 2), ("十", 10), ("十二", 12), ("二十", 20),
         ("九十九", 99), ("一百", 100), ("12", 12)],
    )
    def test_chinese_numerals(self, numeral, value):
        assert chinese_numeral_to_int(numeral) == value


class TestCalculateSeasonalFromMonth:
    @pytest.mark.parametrize(
        "month,expected",
        [
            ("JAN", "WIN"),
            ("FEB", "WIN"),
            ("MAR", "WIN"),
            ("APR", "SPR"),
            ("MAY", "SPR"),
            ("JUN", "SPR"),
            ("JUL", "SUM"),
            ("AUG", "SUM"),
            ("SEP", "SUM"),
            ("OCT", "FAL"),
            ("NOV", "FAL"),
            ("DEC", "FAL"),
        ],
    )
    def test_month_abbrev_maps_to_season(self, month, expected):
        assert calculate_seasonal_from_month(month) == expected

    @pytest.mark.parametrize(
        "month,expected",
        [
            ("1", "WIN"),
            ("01", "WIN"),
            ("4", "SPR"),
            ("7", "SUM"),
            ("10", "FAL"),
        ],
    )
    def test_numeric_string_maps_to_season(self, month, expected):
        assert calculate_seasonal_from_month(month) == expected

    def test_none_returns_none(self):
        assert calculate_seasonal_from_month(None) is None

    def test_empty_string_returns_none(self):
        assert calculate_seasonal_from_month("") is None

    def test_unknown_returns_none(self):
        assert calculate_seasonal_from_month("XYZ") is None

    def test_lowercase_accepted(self):
        assert calculate_seasonal_from_month("jan") == "WIN"
