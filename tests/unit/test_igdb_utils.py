"""Mapping IGDB's payload onto game columns."""

from app.utils.countries import country_for_iso_numeric
from app.utils.igdb_utils import (
    extract_igdb_company_id,
    extract_igdb_id,
    igdb_company_slug,
    igdb_localized_names,
    igdb_slug,
    map_igdb_to_company_data,
    map_igdb_to_game_data,
)

RAW = {
    "id": 1029,
    "name": "Elden Ring",
    "summary": "A vast world.",
    # 2022-02-25 UTC
    "first_release_date": 1645747200,
    "url": "https://www.igdb.com/games/elden-ring",
    "cover": {"url": "//images.igdb.com/igdb/image/upload/t_thumb/co4jni.jpg"},
    "genres": [{"name": "Role-playing (RPG)"}],
    "themes": [{"name": "Fantasy"}, {"name": "Open world"}],
    "game_modes": [{"name": "Single player"}, {"name": "Multiplayer"}],
    "platforms": [{"name": "PlayStation 5"}, {"name": "PC (Microsoft Windows)"}],
    "involved_companies": [
        {
            "company": {"id": 1012, "name": "FromSoftware",
                        "url": "https://www.igdb.com/companies/fromsoftware"},
            "developer": True, "publisher": False,
        },
        {"company": {"id": 248, "name": "Bandai Namco"}, "developer": False, "publisher": True},
        {"company": {"name": "A Porter"}, "developer": False, "publisher": False},
    ],
    "parent_game": 1029,
}


def test_release_date_is_a_truncated_iso_day():
    assert map_igdb_to_game_data(RAW)["release_date"] == "2022-02-25"


def test_cover_url_is_upgraded_from_thumb_and_given_a_scheme():
    url = map_igdb_to_game_data(RAW)["cover_image_url"]
    assert url.startswith("https://")
    assert "t_thumb" not in url


def test_developers_and_publishers_are_separated():
    mapped = map_igdb_to_game_data(RAW)
    assert mapped["developers"] == [{
        "igdb_id": 1012, "name": "FromSoftware",
        "url": "https://www.igdb.com/companies/fromsoftware",
    }]
    assert mapped["publishers"] == [{"igdb_id": 248, "name": "Bandai Namco", "url": None}]


def test_a_company_that_is_neither_is_dropped():
    """porting and supporting companies are not credits we keep."""
    mapped = map_igdb_to_game_data(RAW)
    names = [c["name"] for c in mapped["developers"] + mapped["publishers"]]
    assert "A Porter" not in names


def test_vocabularies_come_through_as_raw_english_for_the_alias_layer():
    mapped = map_igdb_to_game_data(RAW)
    assert mapped["genres"] == ["Role-playing (RPG)"]
    assert mapped["themes"] == ["Fantasy", "Open world"]
    assert mapped["game_modes"] == ["Single player", "Multiplayer"]
    assert mapped["platforms"] == ["PlayStation 5", "PC (Microsoft Windows)"]


def test_parent_game_is_carried_for_dlc_resolution():
    assert map_igdb_to_game_data(RAW)["parent_igdb_id"] == 1029


def test_missing_keys_map_to_none_and_empty_lists():
    mapped = map_igdb_to_game_data({"id": 5, "name": "Bare"})
    assert mapped["release_date"] is None
    assert mapped["cover_image_url"] is None
    assert mapped["developers"] == []
    assert mapped["genres"] == []


def test_extract_igdb_id_from_a_slug_url():
    assert extract_igdb_id("https://www.igdb.com/games/elden-ring") is None, (
        "a slug URL carries no numeric id"
    )
    assert extract_igdb_id("https://api.igdb.com/v4/games/1029") == 1029
    assert extract_igdb_id(None) is None


STEAM_ROW = {
    "id": 119133,
    "name": "Elden Ring",
    "external_games": [
        {"category": 1, "uid": "1245620"},
        {"category": 11, "uid": "somexboxid"},
    ],
}


def test_the_steam_appid_is_read_from_external_games():
    assert map_igdb_to_game_data(STEAM_ROW)["steam_appid"] == 1245620


def test_a_canonical_steam_link_is_synthesised_from_the_appid():
    mapped = map_igdb_to_game_data(STEAM_ROW)
    assert mapped["steam_link"] == "https://store.steampowered.com/app/1245620/"


def test_a_game_with_no_steam_row_yields_neither():
    raw = {"id": 5, "external_games": [{"category": 11, "uid": "xbox"}]}
    mapped = map_igdb_to_game_data(raw)
    assert mapped["steam_appid"] is None
    assert mapped["steam_link"] is None


def test_a_game_with_no_external_games_at_all_yields_neither():
    mapped = map_igdb_to_game_data({"id": 5, "name": "Bare"})
    assert mapped["steam_appid"] is None
    assert mapped["steam_link"] is None


def test_a_non_numeric_uid_is_ignored_rather_than_crashing():
    raw = {"id": 5, "external_games": [{"category": 1, "uid": "not-a-number"}]}
    assert map_igdb_to_game_data(raw)["steam_appid"] is None


def test_the_appid_is_found_when_category_is_null_but_the_new_field_is_set():
    """IGDB mid-migration: the legacy key is sent as null, not omitted."""
    raw = {
        "id": 5,
        "external_games": [{"category": None, "external_game_source": 1, "uid": "1245620"}],
    }
    assert map_igdb_to_game_data(raw)["steam_appid"] == 1245620


class TestSlug:
    def test_the_slug_is_read_from_a_public_link(self):
        assert igdb_slug("https://www.igdb.com/games/elden-ring") == "elden-ring"
        assert igdb_slug("igdb.com/games/god-of-war--1/") == "god-of-war--1"

    def test_a_link_with_no_slug_yields_none(self):
        assert igdb_slug("https://api.igdb.com/v4/games/1029") is None
        assert igdb_slug("https://www.igdb.com/") is None
        assert igdb_slug(None) is None


class TestLocalizedNames:
    """
    Shapes seen on the live API: IGDB has no zh-TW region (its regions are
    ja-JP, ko-KR and EU), so the CN name comes from an alternative name whose
    comment marks it Traditional; the JP one from the ja-JP localization.
    """

    WITCHER = {
        "alternative_names": [
            {"name": "巫师3：狂猎", "comment": "Chinese title - simplified"},
            {"name": "巫師3：狂獵", "comment": "Chinese title - traditional"},
            {"name": "ウィッチャー３　ワイルドハント", "comment": "Japanese title - stylized"},
        ],
        "game_localizations": [
            {"name": "ウィッチャー3 ワイルドハント", "region": {"identifier": "ja-JP"}},
            {"name": "더 위쳐 3: 와일드 헌트", "region": {"identifier": "ko-KR"}},
            {"region": {"identifier": "EU"}},
        ],
    }

    def test_traditional_cn_and_the_japan_localization(self):
        assert igdb_localized_names(self.WITCHER) == {
            "name_cn": "巫師3：狂獵",
            "name_jp": "ウィッチャー3 ワイルドハント",
        }

    def test_a_zh_tw_localization_wins_over_an_alternative_name(self):
        raw = dict(
            self.WITCHER,
            game_localizations=[{"name": "巫師3 台版", "region": {"identifier": "zh-TW"}}],
        )
        assert igdb_localized_names(raw)["name_cn"] == "巫師3 台版"

    def test_a_plain_or_simplified_chinese_title_is_not_used(self):
        raw = {
            "alternative_names": [
                {"name": "俠盜獵車手 5", "comment": "Chinese title"},
                {"name": "最终幻想VII 重制版", "comment": "Chinese title - simplified"},
                {"name": "x", "comment": "Chinese Simplified title"},
            ]
        }
        assert igdb_localized_names(raw)["name_cn"] is None

    def test_a_japanese_alternative_name_stands_in_for_a_missing_localization(self):
        raw = {
            "alternative_names": [
                {"name": "Super Mario Brothers", "comment": "Japanese title - romanization"},
                {"name": "エルデンリング", "comment": "Japanese title - translated"},
            ],
            "game_localizations": [{"name": "엘든 링", "region": {"identifier": "ko-KR"}}],
        }
        assert igdb_localized_names(raw)["name_jp"] == "エルデンリング"

    def test_a_romanization_is_not_a_japanese_name(self):
        raw = {
            "alternative_names": [
                {"name": "Super Mario Brothers", "comment": "Japanese title - romanization"}
            ]
        }
        assert igdb_localized_names(raw)["name_jp"] is None

    def test_nothing_yields_two_nones(self):
        assert igdb_localized_names({}) == {"name_cn": None, "name_jp": None}


COMPANY = {
    "id": 1012,
    "name": "FromSoftware",
    "url": "https://www.igdb.com/companies/fromsoftware",
    "logo": {"url": "//images.igdb.com/igdb/image/upload/t_thumb/cl1.jpg"},
    "country": 392,
    # 1986-11-01 UTC
    "start_date": 531187200,
    "start_date_category": 0,
    "websites": [
        {"url": "https://twitter.com/fromsoftware", "category": 5},
        {"url": "https://www.fromsoftware.jp", "category": 1},
    ],
}


def test_a_company_maps_onto_the_columns_it_fills():
    mapped = map_igdb_to_company_data(COMPANY)
    assert mapped["igdb_link"] == "https://www.igdb.com/companies/fromsoftware"
    assert mapped["logo_url"].startswith("https://")
    assert "t_thumb" not in mapped["logo_url"]
    assert mapped["country"] == "Japan"
    assert mapped["founded_date"] == "1986-11-01"
    assert mapped["website_url"] == "https://www.fromsoftware.jp"


def test_a_partial_founding_date_keeps_only_what_igdb_knows():
    month = map_igdb_to_company_data(dict(COMPANY, start_date_category=1))
    year = map_igdb_to_company_data(dict(COMPANY, start_date_category=2))
    tbd = map_igdb_to_company_data(dict(COMPANY, start_date_category=7))
    assert month["founded_date"] == "1986-11"
    assert year["founded_date"] == "1986"
    assert tbd["founded_date"] is None


def test_the_website_type_field_is_read_when_category_is_absent():
    raw = dict(COMPANY, websites=[{"url": "https://x.example", "type": {"id": 1}}])
    assert map_igdb_to_company_data(raw)["website_url"] == "https://x.example"


def test_no_official_website_fills_nothing():
    raw = dict(COMPANY, websites=[{"url": "https://twitter.com/x", "category": 5}])
    assert map_igdb_to_company_data(raw)["website_url"] is None


def test_country_codes_become_the_stored_names():
    assert country_for_iso_numeric(840) == "USA"
    assert country_for_iso_numeric(826) == "UK"
    assert country_for_iso_numeric(392) == "Japan"
    assert country_for_iso_numeric(999) is None
    assert country_for_iso_numeric(None) is None


def test_company_id_comes_from_an_api_url_and_a_slug_from_a_page():
    assert extract_igdb_company_id("https://api.igdb.com/v4/companies/1012") == 1012
    assert extract_igdb_company_id("https://www.igdb.com/companies/fromsoftware") is None
    assert igdb_company_slug("https://www.igdb.com/companies/fromsoftware") == "fromsoftware"
    assert igdb_company_slug("https://www.igdb.com/games/elden-ring") is None
