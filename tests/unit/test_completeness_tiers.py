"""
The data completeness tier, computed from each type's field table.

The tables are twelve hand-typed lists keyed by the names the API and the edit
form use, so the first tests hold every key to something that exists: a
column of the type's table (or one `media` lends it), a credit or tag header
the type carries, or one of the module's own row keys. A misspelled key would
otherwise be a field that is never filled, and every media entry of the type
would sit below Complete forever.
"""

import pytest
from sqlalchemy import inspect

from app.services.domain import completeness as c
from app.utils.credit_roles import credit_roles_for, sheet_column_for, tag_fields_for
from app.utils.media_resolver import MEDIA_TABLES
from app.utils.release_date import MEDIA_DATE_FIELDS

ROW_KEYS = {"main_sources", "reference_sources", "cast", "units", "content_labels"}
MEDIA_KEYS = {"franchise_id", "cover_image_file"}


def test_every_media_type_has_a_table():
    assert set(c.FIELD_TABLES) == set(MEDIA_TABLES)


@pytest.mark.parametrize("media_type", sorted(MEDIA_TABLES))
def test_every_key_names_something_the_type_has(media_type):
    model = MEDIA_TABLES[media_type].model
    columns = {a.key for a in inspect(model).column_attrs}
    links = {sheet_column_for(media_type, r.key) for r in credit_roles_for(media_type)}
    links |= {sheet_column_for(media_type, f.key) for f in tag_fields_for(media_type)}
    links |= {r.key for r in credit_roles_for(media_type)}
    links |= {f.key for f in tag_fields_for(media_type)}
    known = columns | links | ROW_KEYS | MEDIA_KEYS
    keys = [rule.key for rule in c.FIELD_TABLES[media_type]]
    assert [k for k in keys if k not in known] == []
    assert len(keys) == len(set(keys))


@pytest.mark.parametrize("media_type", sorted(MEDIA_TABLES))
def test_every_condition_reads_a_column(media_type):
    columns = {a.key for a in inspect(MEDIA_TABLES[media_type].model).column_attrs}
    assert set(c.condition_fields(media_type)) <= columns


@pytest.mark.parametrize("media_type", sorted(MEDIA_TABLES))
def test_the_tiers_nest_except_temporarily_complete(media_type):
    """Every field Minimum needs, Sufficient needs; every field anything
    needs, Complete needs. Temporarily complete only within Complete."""
    for rule in c.FIELD_TABLES[media_type]:
        assert c.COMPLETE in rule.tiers, rule.key
        if c.MINIMUM in rule.tiers:
            assert c.SUFFICIENT in rule.tiers, rule.key
        if media_type not in c.TEMPORARY_TYPES:
            assert c.TEMPORARILY_COMPLETE not in rule.tiers, rule.key


def _full(media_type, **overrides):
    """Every field filled - a date to the day, since a shorter one is not."""
    values = {
        rule.key: "2020-05-17" if rule.key in MEDIA_DATE_FIELDS else "x"
        for rule in c.FIELD_TABLES[media_type]
    }
    values.update(overrides)
    return values


def test_every_field_filled_is_complete():
    assert c.compute("anime", _full("anime")).tier == c.COMPLETE


def test_a_complete_only_field_left_blank_is_sufficient():
    result = c.compute("anime", _full("anime", reference_sources=[]))
    assert result.tier == c.SUFFICIENT
    assert result.missing[c.COMPLETE] == ["reference_sources"]


def test_a_sufficient_field_left_blank_is_minimum():
    assert c.compute("anime", _full("anime", director=None)).tier == c.MINIMUM


def test_a_minimum_field_left_blank_is_incomplete():
    assert c.compute("anime", _full("anime", mal_link="  ")).tier == c.INCOMPLETE


def test_a_marked_field_counts_as_filled():
    values = _full("anime", mal_link=None)
    assert c.compute("anime", values).tier == c.INCOMPLETE
    marks = {"mal_link": c.DOES_NOT_EXIST}
    assert c.compute("anime", values, marks).tier == c.COMPLETE


def test_a_mark_of_another_value_counts_for_nothing():
    values = _full("anime", mal_link=None)
    assert c.compute("anime", values, {"mal_link": "maybe"}).tier == c.INCOMPLETE


def test_zero_is_a_value():
    assert c.compute("anime", _full("anime", ep_previous=0)).tier == c.COMPLETE


def test_an_anime_movie_needs_no_season():
    """Season / Part is needed only where the airing type is not Movie."""
    values = _full("anime", season_part=None)
    assert c.compute("anime", values).tier == c.INCOMPLETE
    assert c.compute("anime", {**values, "airing_type": "Movie"}).tier == c.COMPLETE


def test_a_manga_name_jp_only_for_japanese_manga():
    values = _full("manga", manga_name_jp=None, region="韓漫")
    assert c.compute("manga", values).tier == c.COMPLETE
    assert c.compute("manga", {**values, "region": "日漫"}).tier == c.MINIMUM


def test_a_book_mal_link_only_for_a_light_novel():
    values = _full("book", mal_link=None, type="小說", ch_total=None, arc_total=None)
    assert c.compute("book", values).tier == c.COMPLETE
    assert c.compute("book", {**values, "type": "輕小說"}).tier == c.INCOMPLETE


def test_a_dlc_needs_its_base_game():
    values = _full("game", base_game_id=None, game_type="Base Game")
    assert c.compute("game", values).tier == c.COMPLETE
    assert c.compute("game", {**values, "game_type": "DLC"}).tier == c.INCOMPLETE


def _ongoing_manga(**overrides):
    # Everything Temporarily complete needs; End Date and Ch Total, which
    # it does not, left blank.
    values = {"serialization_status": "連載中", "end_date": None, "ch_total": None}
    return _full("manga", **{**values, **overrides})


def test_an_ongoing_manga_with_its_columns_is_temporarily_complete():
    assert c.compute("manga", _ongoing_manga()).tier == c.TEMPORARILY_COMPLETE


def test_temporarily_complete_wins_over_sufficient():
    """Meeting both shows Temporarily complete."""
    values = _ongoing_manga(ch_total=12)
    result = c.compute("manga", values)
    assert result.missing[c.SUFFICIENT] == []
    assert result.tier == c.TEMPORARILY_COMPLETE


def test_a_finished_manga_is_never_temporarily_complete():
    """The mirror: the same values with a finished status skip the tier."""
    result = c.compute("manga", _ongoing_manga(serialization_status="完結", ch_total=12))
    assert c.TEMPORARILY_COMPLETE not in result.missing
    assert result.tier == c.SUFFICIENT


ONGOING = ["連載中", "連載中 (不穩定)", "連載中 (有生之年)", "停更", "可能更多", "未出"]
FINISHED = ["完結", "腰斬", None, ""]


@pytest.mark.parametrize("media_type", ["manga", "book", "comic"])
@pytest.mark.parametrize("status", ONGOING)
def test_every_ongoing_status_opens_temporarily_complete(media_type, status):
    values = _full(media_type, serialization_status=status)
    assert c.temporarily_complete_applies(media_type, values)
    assert c.TEMPORARILY_COMPLETE in c.compute(media_type, values).missing


@pytest.mark.parametrize("media_type", ["manga", "book", "comic"])
@pytest.mark.parametrize("status", FINISHED)
def test_a_finished_or_blank_status_does_not(media_type, status):
    """The mirror: the same media entry on a finished status skips the tier."""
    values = _full(media_type, serialization_status=status)
    assert not c.temporarily_complete_applies(media_type, values)
    assert c.TEMPORARILY_COMPLETE not in c.compute(media_type, values).missing


def test_an_ongoing_status_on_another_type_does_not():
    assert not c.temporarily_complete_applies("anime", {"serialization_status": "停更"})


class _Entry:
    system_id = "00000000-0000-0000-0000-000000000001"
    public_id = 1
    display_name = "A Manga"


def _row(tier, missing):
    result = c.Completeness("manga", tier, missing, frozenset(), {})
    return c.tier_row("manga", _Entry(), {}, result)


def test_a_temporarily_complete_row_needs_only_complete():
    """Sufficient ranks below Temporarily complete, so what it lacks is not
    listed - the mirror row, showing Sufficient, does list Temporarily
    complete."""
    a, b = (rule.key for rule in c.FIELD_TABLES["manga"][:2])
    missing = {c.COMPLETE: [a], c.TEMPORARILY_COMPLETE: [], c.SUFFICIENT: [b], c.MINIMUM: []}
    row = _row(c.TEMPORARILY_COMPLETE, missing)
    assert [n["tier"] for n in row["needs"]] == [c.COMPLETE]

    missing = {c.COMPLETE: [a], c.TEMPORARILY_COMPLETE: [b], c.SUFFICIENT: [], c.MINIMUM: []}
    row = _row(c.SUFFICIENT, missing)
    assert [n["tier"] for n in row["needs"]] == [c.COMPLETE, c.TEMPORARILY_COMPLETE]


def test_a_complete_row_needs_nothing():
    missing = {c.COMPLETE: [], c.SUFFICIENT: [], c.MINIMUM: []}
    assert _row(c.COMPLETE, missing)["needs"] == []


def test_only_three_types_have_temporarily_complete():
    assert c.TEMPORARILY_COMPLETE in c.type_tiers("comic")
    assert c.TEMPORARILY_COMPLETE not in c.type_tiers("anime")


def test_checked_marks_refuses_a_field_outside_the_table():
    with pytest.raises(c.UnknownMarkField):
        c.checked_marks("anime", ["mal_link", "my_rating"])
    assert c.checked_marks("anime", ["mal_link"]) == {"mal_link": c.DOES_NOT_EXIST}
