"""
A date short of a day - a year, or a year and month - counts as not filled
wherever a media entry's field is judged filled: the completeness tier, and
Fill's selection. And Fill's write rule for dates: a stored date short of a
day is completed by a fuller one that agrees with it, and no write makes a
date less complete.

Every negative case has its mirror: the same field holding a complete date
passes where the partial one fails, so a green proves the date's precision
did the refusing.
"""

import types

import pytest

from app.services.domain import autofill as autofill_module
from app.services.domain import checking
from app.services.domain import completeness as c
from app.utils import release_date as rd
from app.utils.utils import (
    ANIME_FIELDS_TO_FILL,
    ANIME_MOVIE_FIELDS_TO_FILL,
    BOOK_FIELDS_TO_FILL,
    BOOK_OPENLIBRARY_FIELDS_TO_FILL,
    CARTOON_MOVIE_FIELDS_TO_FILL,
    CARTOON_TV_FIELDS_TO_FILL,
    COMIC_FIELDS_TO_FILL,
    GAME_FIELDS_TO_FILL,
    H_COMIC_FIELDS_TO_FILL,
    H_GAME_DLSITE_FIELDS_TO_FILL,
    HENTAI_FIELDS_TO_FILL,
    MANGA_FIELDS_TO_FILL,
    MOVIE_FIELDS_TO_FILL,
    SPECIAL_FIELDS_TO_FILL,
    TV_SHOW_FIELDS_TO_FILL,
)

FULL = "2020-05-17"
PARTIALS = ("2020", "2020-05")


# ---------------------------------------------------------------------------
# The helpers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("value", [FULL, "2024-02-29"])
def test_a_date_to_the_day_is_complete(value):
    assert rd.is_complete(value)


@pytest.mark.parametrize("value", [*PARTIALS, None, "", "2023-02-29", "x"])
def test_anything_else_is_not_complete(value):
    assert not rd.is_complete(value)


def test_every_media_date_column_is_a_media_date_field():
    assert {
        "release_date", "release_date_jp", "release_date_tw", "release_date_usa",
        "end_date", "next_vol_release_date_jp", "next_vol_release_date_tw",
    } == set(rd.MEDIA_DATE_FIELDS)


@pytest.mark.parametrize("value", PARTIALS)
def test_a_partial_date_lacks_a_day_and_is_unfilled(value):
    assert rd.lacks_day("release_date", value)
    assert rd.is_unfilled("release_date", value)


def test_a_full_date_is_filled_and_lacks_nothing():
    assert not rd.lacks_day("release_date", FULL)
    assert not rd.is_unfilled("release_date", FULL)


def test_a_blank_date_is_unfilled_but_does_not_lack_a_day():
    assert rd.is_unfilled("release_date", None)
    assert not rd.lacks_day("release_date", None)


def test_a_year_in_a_column_that_is_not_a_media_date_is_filled():
    """The studio's founded date is not a media entry's: a year fills it."""
    assert not rd.is_unfilled("founded_date", "1990")
    assert not rd.is_unfilled("season_part", "2020")


@pytest.mark.parametrize(
    "stored, incoming, expected",
    [
        (None, FULL, FULL),
        ("", "2020", "2020"),
        ("2020", FULL, FULL),
        ("2020-05", FULL, FULL),
        ("2020", "2020-05", "2020-05"),
        # Disagreeing: another year, another month.
        ("2021", FULL, "2021"),
        ("2020-06", FULL, "2020-06"),
        # Never less complete, never a complete date overwritten.
        (FULL, "2020", FULL),
        ("2020-05", "2020", "2020-05"),
        (FULL, "2020-05-18", FULL),
        # Nothing offered.
        ("2020", None, "2020"),
        (None, None, None),
    ],
)
def test_fuller(stored, incoming, expected):
    assert rd.fuller(stored, incoming) == expected


def test_fill_date_assigns_only_on_a_change():
    class Entry:
        writes = 0

        def __setattr__(self, name, value):
            type(self).writes += 1
            object.__setattr__(self, name, value)

    entry = Entry()
    object.__setattr__(entry, "release_date", FULL)
    rd.fill_date(entry, "release_date", "2020")
    assert Entry.writes == 0
    assert entry.release_date == FULL


# ---------------------------------------------------------------------------
# The completeness tier
# ---------------------------------------------------------------------------


def _date_rules():
    return [
        (media_type, rule.key)
        for media_type, rules in c.FIELD_TABLES.items()
        for rule in rules
        if rule.key in rd.MEDIA_DATE_FIELDS
    ]


def _all_filled(media_type):
    return {
        rule.key: FULL if rule.key in rd.MEDIA_DATE_FIELDS else "x"
        for rule in c.FIELD_TABLES[media_type]
    }


def test_every_date_field_of_every_table_is_covered():
    keys = {key for _, key in _date_rules()}
    assert keys == {"release_date", "release_date_jp", "release_date_tw",
                    "release_date_usa", "end_date"}


@pytest.mark.parametrize("media_type, key", _date_rules())
def test_a_full_date_fills_its_field(media_type, key):
    result = c.compute(media_type, _all_filled(media_type))
    assert all(key not in missing for missing in result.missing.values())


@pytest.mark.parametrize("partial", PARTIALS)
@pytest.mark.parametrize("media_type, key", _date_rules())
def test_a_partial_date_misses_every_tier_needing_it(media_type, key, partial):
    values = {**_all_filled(media_type), key: partial}
    result = c.compute(media_type, values)
    rule = next(r for r in c.FIELD_TABLES[media_type] if r.key == key)
    for tier in rule.tiers:
        if tier in result.missing:
            assert key in result.missing[tier], tier
    assert result.tier != c.COMPLETE


@pytest.mark.parametrize("partial", PARTIALS)
def test_a_marked_partial_date_counts_as_filled(partial):
    values = {**_all_filled("anime"), "release_date_jp": partial}
    result = c.compute("anime", values, {"release_date_jp": c.DOES_NOT_EXIST})
    assert result.tier == c.COMPLETE


def test_the_answer_says_a_partial_date_lacks_a_day():
    values = {**_all_filled("anime"), "release_date_jp": "2020-05", "release_date_tw": None}
    fields = {f["key"]: f for f in c.compute("anime", values).as_dict()["fields"]}
    assert fields["release_date_jp"]["filled"] is False
    assert fields["release_date_jp"]["lacks_day"] is True
    # The mirrors: a blank date lacks everything, a full one nothing.
    assert fields["release_date_tw"]["lacks_day"] is False
    assert fields["mal_link"]["lacks_day"] is False
    values["release_date_jp"] = FULL
    fields = {f["key"]: f for f in c.compute("anime", values).as_dict()["fields"]}
    assert fields["release_date_jp"] == {**fields["release_date_jp"],
                                         "filled": True, "lacks_day": False}


# ---------------------------------------------------------------------------
# Fill's selection
# ---------------------------------------------------------------------------


def _entry(fields, **overrides):
    values = {f: FULL if f in rd.MEDIA_DATE_FIELDS else "x" for f in fields}
    values.update(system_id="1", serialization_status="x", airing_status="x",
                  release_status="x", region="x", ch_total=1, ep_previous=0,
                  airing_type="x", mal_link="x", dlsite_link_jp="x")
    values.update(overrides)
    return types.SimpleNamespace(**values)


@pytest.fixture
def no_links(monkeypatch):
    monkeypatch.setattr(checking, "_link_missing", lambda *a: False)
    monkeypatch.setattr("app.utils.dlsite_utils.dlsite_product_id_for", lambda e: "RJ1")


# (check, field list, the call, extra attributes the check reads)
SELECTIONS = [
    ("anime", ANIME_FIELDS_TO_FILL, lambda e: checking.has_missing_values_anime(e),
     {"release_date_tw": "2020-05-17"}),
    ("anime-movie", ANIME_MOVIE_FIELDS_TO_FILL,
     lambda e: checking.has_missing_values_anime_movie(e), {}),
    ("movie", MOVIE_FIELDS_TO_FILL, lambda e: checking.has_missing_values_movie(None, e), {}),
    ("tv-show", TV_SHOW_FIELDS_TO_FILL, lambda e: checking.has_missing_values_tv_show(e),
     {"airing_type": "TV"}),
    ("tv-show special", SPECIAL_FIELDS_TO_FILL,
     lambda e: checking.has_missing_values_tv_show(e), {"airing_type": "Special"}),
    ("cartoon tv", CARTOON_TV_FIELDS_TO_FILL, lambda e: checking.has_missing_values_cartoon(e),
     {"airing_type": "TV"}),
    ("cartoon movie", CARTOON_MOVIE_FIELDS_TO_FILL,
     lambda e: checking.has_missing_values_cartoon(e), {"airing_type": "Movie"}),
    ("manga", MANGA_FIELDS_TO_FILL, lambda e: checking.has_missing_values_manga(e), {}),
    ("book", BOOK_FIELDS_TO_FILL, lambda e: checking.has_missing_values_book(e), {}),
    ("game", GAME_FIELDS_TO_FILL, lambda e: checking.has_missing_values_game(e), {}),
    ("h-comic", H_COMIC_FIELDS_TO_FILL, lambda e: checking.has_missing_values_h_comic(e), {}),
    ("h-game dlsite", H_GAME_DLSITE_FIELDS_TO_FILL,
     lambda e: checking.has_missing_values_h_game_dlsite(None, e), {}),
    ("hentai", HENTAI_FIELDS_TO_FILL, lambda e: checking.has_missing_values_hentai(e), {}),
]


def _selection_cases():
    return [
        pytest.param(fields, check, extra, field, id=f"{name}-{field}")
        for name, fields, check, extra in SELECTIONS
        for field in fields
        if field in rd.MEDIA_DATE_FIELDS
    ]


@pytest.mark.parametrize("fields, check, extra, field", _selection_cases())
def test_fill_selects_a_media_entry_whose_date_lacks_a_day(no_links, fields, check, extra, field):
    assert check(_entry(fields, **extra)) is False
    for partial in PARTIALS:
        assert check(_entry(fields, **{**extra, field: partial})) is True, partial


@pytest.mark.parametrize(
    "fields, check",
    [
        (COMIC_FIELDS_TO_FILL, lambda e: checking.has_missing_values_comic(None, e)),
        (BOOK_OPENLIBRARY_FIELDS_TO_FILL,
         lambda e: checking.has_missing_values_book_openlibrary(None, e)),
    ],
    ids=["comic vine", "open library"],
)
def test_a_year_only_source_selects_only_a_blank_date(no_links, fields, check):
    """Comic Vine and Open Library give a year, never a day: a partial date
    is no reason to ask them; a blank one is."""
    for field in (f for f in fields if f in rd.MEDIA_DATE_FIELDS):
        assert check(_entry(fields, **{field: "2020"})) is False
        assert check(_entry(fields, **{field: None})) is True


# ---------------------------------------------------------------------------
# Fill's write, through the Tenrai and TMDB autofills
# ---------------------------------------------------------------------------

ANIME_RESULT = {
    "type": "TV",
    "status": "Finished Airing",
    "season": "winter",
    "aired": {
        "from": "2023-01-07T00:00:00+00:00",
        "prop": {"from": {"day": 7, "month": 1, "year": 2023}},
        "string": "Jan 7, 2023 to Mar 25, 2023",
    },
    "score": 8.5,
    "rank": 42,
    "episodes": 12,
    "duration": "23 min per ep",
}
MANGA_RESULT = {
    "status": "Finished",
    "published": {
        "from": "1997-07-22T00:00:00+00:00",
        "to": "2011-11-18T00:00:00+00:00",
        "prop": {"from": {"day": 22, "month": 7, "year": 1997},
                 "to": {"day": 18, "month": 11, "year": 2011}},
    },
}


def _tenrai_entry(**kwargs):
    defaults = dict(
        system_id="1", mal_id="1", airing_type=None, airing_status=None,
        release_season=None, release_date_jp=None, release_date_tw=None,
        release_date=None, end_date=None, runtime_min=None, ep_total=None,
        mal_rating=None, mal_rank=None, serialization_status=None,
        vol_total=None, vol_total_original=None, ch_total=None, region=None,
        release_status=None, length_min=None, release_type="Cinema",
        cover_image_file="already-there.jpg",
    )
    defaults.update(kwargs)
    return types.SimpleNamespace(**defaults)


@pytest.fixture
def tenrai(monkeypatch):
    monkeypatch.setattr(autofill_module, "fetch_tenrai_anime_data", lambda i: ANIME_RESULT)
    monkeypatch.setattr(autofill_module, "fetch_tenrai_manga_novel_data", lambda i: MANGA_RESULT)


TENRAI_WRITES = [
    ("anime", autofill_module.autofill_anime_from_mal, "release_date_jp", "2023-01-07"),
    ("anime tw", autofill_module.autofill_anime_from_mal, "release_date_tw", "2023-01-07"),
    ("hentai", autofill_module.autofill_hentai_from_mal, "release_date", "2023-01-07"),
    ("manga", autofill_module.autofill_manga_from_mal, "release_date", "1997-07-22"),
    ("manga end", autofill_module.autofill_manga_from_mal, "end_date", "2011-11-18"),
    ("book", autofill_module.autofill_book_from_mal, "release_date_jp", "1997-07-22"),
    ("book end", autofill_module.autofill_book_from_mal, "end_date", "2011-11-18"),
    ("h-comic", autofill_module.autofill_h_comic_from_mal, "release_date", "1997-07-22"),
    ("h-comic end", autofill_module.autofill_h_comic_from_mal, "end_date", "2011-11-18"),
]


def _ids(cases):
    return [case[0] for case in cases]


@pytest.mark.parametrize("name, fill, field, source", TENRAI_WRITES, ids=_ids(TENRAI_WRITES))
def test_fill_completes_an_agreeing_partial_date(tenrai, name, fill, field, source):
    for partial in (source[:4], source[:7]):
        entry = _tenrai_entry(**{field: partial})
        fill(entry)
        assert getattr(entry, field) == source, partial


@pytest.mark.parametrize("name, fill, field, source", TENRAI_WRITES, ids=_ids(TENRAI_WRITES))
def test_fill_keeps_a_disagreeing_partial_date(tenrai, name, fill, field, source):
    year = str(int(source[:4]) + 1)
    month = f"{source[:4]}-{int(source[5:7]) % 12 + 1:02d}"
    for kept in (year, month):
        entry = _tenrai_entry(**{field: kept})
        fill(entry)
        assert getattr(entry, field) == kept


@pytest.mark.parametrize("name, fill, field, source", TENRAI_WRITES, ids=_ids(TENRAI_WRITES))
def test_fill_never_overwrites_a_full_date(tenrai, name, fill, field, source):
    entry = _tenrai_entry(**{field: "1990-01-01"})
    fill(entry)
    assert getattr(entry, field) == "1990-01-01"


def test_an_anime_movie_date_is_completed_by_an_agreeing_one(monkeypatch):
    monkeypatch.setattr(
        autofill_module, "fetch_tenrai_anime_data", lambda i: {**ANIME_RESULT, "type": "Movie"}
    )
    monkeypatch.setattr(autofill_module, "sync_ona_release_date", lambda db, e: None)
    entry = _tenrai_entry(release_date_jp="2023-01")
    autofill_module.autofill_anime_movie_from_mal(entry)
    assert entry.release_date_jp == "2023-01-07"
    # The mirror: a disagreeing month is kept.
    entry = _tenrai_entry(release_date_jp="2023-02")
    autofill_module.autofill_anime_movie_from_mal(entry)
    assert entry.release_date_jp == "2023-02"


def test_tmdbs_fill_completes_an_agreeing_date_and_keeps_anything_else():
    entry = types.SimpleNamespace(release_date="2021-03", runtime_min=None)
    autofill_module._fill(entry, "release_date", "2021-03-04")
    assert entry.release_date == "2021-03-04"
    entry = types.SimpleNamespace(release_date="2021-04")
    autofill_module._fill(entry, "release_date", "2021-03-04")
    assert entry.release_date == "2021-04"
    entry = types.SimpleNamespace(release_date="2021-04-01")
    autofill_module._fill(entry, "release_date", "2021")
    assert entry.release_date == "2021-04-01"


def test_tmdb_is_asked_while_a_date_lacks_a_day():
    """_any_blank decides whether TMDB is asked at all outside the bulk
    Replace; the mirror is the same entry with the date complete."""
    partial = types.SimpleNamespace(release_date="2021", runtime_min=24)
    full = types.SimpleNamespace(release_date="2021-03-04", runtime_min=24)
    assert autofill_module._any_blank(partial, ("release_date", "runtime_min"))
    assert not autofill_module._any_blank(full, ("release_date", "runtime_min"))
