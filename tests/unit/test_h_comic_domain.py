"""
The pure halves of the h-comic rules: the region clears, the vocabularies, the
group order, the `names` note field and `group_by`. No database.
"""

import uuid
from types import SimpleNamespace

import pytest

from app.schemas.note import NoteCreate, validate_note_payload
from app.services.domain import h_comic
from app.services.domain.fixed_choices import (
    ENTRY_CHOICES,
    FixedChoiceError,
    check_changed,
)
from app.utils import note_sections as ns
from app.utils.choice_values import clean_choice
from app.utils.constants import (
    FRANCHISE_TYPES,
    H_COMIC_ANIMATION_STATUSES,
    H_COMIC_REGIONS,
    FranchiseType,
)


def _entry(region, **columns):
    base = {
        "region": region,
        "originality": "原版",
        "animation_status": "Animated",
        "series_number": 1,
        "page_total": 20,
        "ch_total": 30,
        "ch_behind": 2,
    }
    base.update(columns)
    return SimpleNamespace(**base)


def test_the_vocabularies():
    assert H_COMIC_REGIONS == ("JP", "KR")
    assert H_COMIC_ANIMATION_STATUSES == ("Not Animated", "Announced", "Animated")
    assert FranchiseType.H_COMIC.value == "H-Comic"
    assert "H-Comic" in FRANCHISE_TYPES


def test_kr_clears_the_jp_only_columns():
    entry = _entry("KR")
    h_comic.clear_h_comic_catalog(entry)
    assert (entry.originality, entry.animation_status, entry.series_number, entry.page_total) == (
        None, None, None, None,
    )
    assert (entry.ch_total, entry.ch_behind) == (30, 2)


def test_jp_clears_the_kr_only_columns():
    entry = _entry("JP")
    h_comic.clear_h_comic_catalog(entry)
    assert (entry.ch_total, entry.ch_behind) == (None, None)
    assert entry.page_total == 20


def test_no_region_clears_nothing():
    entry = _entry(None)
    h_comic.clear_h_comic_catalog(entry)
    assert entry.page_total == 20 and entry.ch_total == 30


@pytest.mark.parametrize(
    "region,cleared,kept", [("JP", "ch_fin", "page_fin"), ("KR", "page_fin", "ch_fin")]
)
def test_the_reader_counters_follow_the_region(region, cleared, kept):
    row = SimpleNamespace(page_fin=5, ch_fin=6)
    h_comic.clear_h_comic_list(row, SimpleNamespace(region=region))
    assert getattr(row, cleared) is None
    assert getattr(row, kept) is not None


def test_the_group_order_is_normalized():
    assert h_comic.normalize_group_order([" Ana", "Bea", "Ana", ""]) == ["Ana", "Bea"]
    assert h_comic.normalize_group_order([]) is None
    assert h_comic.normalize_group_order(None) is None
    with pytest.raises(ValueError):
        h_comic.normalize_group_order("Ana")
    with pytest.raises(ValueError):
        h_comic.normalize_group_order([1])


def test_region_is_required_and_closed():
    with pytest.raises(ValueError):
        h_comic.check_region(None)
    with pytest.raises(ValueError):
        h_comic.check_region("  ")
    assert h_comic.check_region("KR") == "KR"
    # Whether a region is on its list is the shared fixed-choice check's
    # question, asked of what a save changes (fixed_choices.py).
    lists = ENTRY_CHOICES["h-comic"]
    with pytest.raises(FixedChoiceError):
        check_changed(lists, {"region": "CN"})
    check_changed(lists, {"region": "CN"}, stored=lambda _key: "CN")


def test_a_blank_vocabulary_value_reads_as_none():
    assert clean_choice("") is None
    assert clean_choice("  ") is None
    assert clean_choice(" 原版 ") == "原版"


# ---------------------------------------------------------------------------
# The highlights section and the `names` field
# ---------------------------------------------------------------------------


def _highlight(**fields):
    return NoteCreate(
        owner_type="h-comic",
        owner_id=uuid.uuid4(),
        section="h_comic_highlights",
        fields=fields,
    )


def test_the_section_is_registered_with_its_grouping():
    section = ns.section_by_key("h_comic_highlights")
    assert section.owners == ("h-comic",)
    assert section.scope == ns.SCOPE_PERSONAL
    assert section.group_by == "female_characters"
    assert section.owner_where == {"region": ("KR",)}
    names = [f for f in section.fields if f.type == ns.FIELD_NAMES]
    assert {f.key for f in names} == {"female_characters", "male_characters", "label"}
    assert all(f.column is None for f in names)
    tags = [f for f in names if f.tag_category]
    assert [(f.key, f.tag_category) for f in tags] == [("label", "H-Comic Highlight Label")]


def test_names_are_accepted_as_a_list_of_strings():
    validate_note_payload(_highlight(female_characters=["Ana", "Bea"]))


@pytest.mark.parametrize("value", [[], None])
def test_the_required_names_field_refuses_empty(value):
    with pytest.raises(ValueError, match="required"):
        validate_note_payload(_highlight(female_characters=value))


@pytest.mark.parametrize("value", ["Ana", ["Ana", ""], [3]])
def test_a_names_field_refuses_anything_but_names(value):
    with pytest.raises(ValueError, match="names"):
        validate_note_payload(_highlight(female_characters=value))


def test_group_by_must_name_a_names_field():
    bad = ns.NoteSection(
        key="bad",
        shape=ns.SHAPE_STRUCTURED,
        label="Bad",
        owners=("h-comic",),
        scope=ns.SCOPE_CATALOG,
        group_by="location",
        fields=(ns.NoteField(key="location", label="Location"),),
    )
    with pytest.raises(ValueError):
        ns._check_group_by(bad)
    good = ns.section_by_key("h_comic_highlights")
    ns._check_group_by(good)


@pytest.mark.parametrize(
    "field",
    [
        ns.NoteField(key="label", label="Label", tag_category="X"),
        ns.NoteField(
            key="label", label="Label", type=ns.FIELD_NAMES, column="kind", tag_category="X"
        ),
    ],
)
def test_a_tag_category_sits_only_on_a_names_field_of_its_own(field):
    bad = ns.NoteSection(
        key="bad",
        shape=ns.SHAPE_STRUCTURED,
        label="Bad",
        owners=("h-comic",),
        scope=ns.SCOPE_CATALOG,
        fields=(field,),
    )
    with pytest.raises(ValueError, match="tag_category"):
        ns._check_tag_category(bad)
    # The mirror: the shipped highlight Label passes.
    ns._check_tag_category(ns.section_by_key("h_comic_highlights"))
