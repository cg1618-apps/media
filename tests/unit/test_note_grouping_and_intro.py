"""
Two registry additions for the game guide and the 評論 card.

`groupable_by`: the game sections with an optional Type (or Group, or Tier)
may be READ one group per value. It is a read-view choice the reader toggles, not a layout the
registry imposes, so it is declared apart from `group_by` (which always
groups, and orders its groups by a column on the owner).

介紹 Introduction: the first subsection of 評論&細節 Reviews & Details, shaped
like 解析 Analysis.
"""

import dataclasses

import pytest

from app.schemas.note import section_out, sections_out
from app.utils import note_sections as ns

# Each groupable section and the `select` field it groups by. Most name
# `type`; 角色 Characters groups by its Group and 敵人 Enemies by its Tier,
# which are the same kind of optional, free-text bucket under another name.
GROUPABLE = {
    "gameplay_systems": "type",
    "controls": "type",
    "classes": "type",
    # Groups its roots, and its groups nest.
    "talents": "group",
    "skills": "type",
    "builds_and_styles": "style",
    "equipment": "type",
    "weapons": "type",
    "accessories": "type",
    "items": "type",
    "consumables": "group",
    "materials": "type",
    "collectibles": "type",
    "characters_guide": "group",
    "enemies": "tier",
    # Groups its roots; a child may carry no group (test_geography.py).
    "geography": "group",
    # Groups its roots too: a quest chain is one type.
    "side_quests": "type",
    "ng_carried_over": "type",
    "ng_before_starting": "type",
    "mods_and_tools": "type",
    "guide_resources": "group",
}


# --- groupable_by ---------------------------------------------------------


@pytest.mark.parametrize("key,field_key", GROUPABLE.items())
def test_the_sections_with_an_optional_bucket_can_be_grouped_by_it(key, field_key):
    section = ns.section_by_key(key)
    assert section.groupable_by == field_key
    field = next(f for f in section.fields if f.key == field_key)
    assert field.type == ns.FIELD_SELECT and field.column == "kind"
    # Optional: grouping is how the list is read, never a field a row must fill.
    assert not field.required and field.default is None
    assert section_out(section, "game").groupable_by == field_key
    assert section_out(section, "h-game").groupable_by == field_key


def test_no_other_section_is_groupable():
    assert sorted(s.key for s in ns.NOTE_SECTIONS if s.groupable_by) == sorted(
        GROUPABLE
    )
    assert section_out(ns.section_by_key("advantages"), "game").groupable_by is None
    # Saves' checkpoint is a select on `kind` too, but every row has one (it
    # defaults to "regular"), so it is a property of a save, not a bucket.
    assert ns.section_by_key("saves").groupable_by is None


def test_groupable_by_must_name_one_of_the_sections_select_fields():
    skills = ns.section_by_key("skills")
    with pytest.raises(ValueError, match="groupable by 'name'"):
        ns._check_groupable_by(dataclasses.replace(skills, groupable_by="name"))
    with pytest.raises(ValueError, match="groupable by 'nope'"):
        ns._check_groupable_by(dataclasses.replace(skills, groupable_by="nope"))
    ns._check_groupable_by(skills)


# --- 介紹 Introduction ----------------------------------------------------


def test_introduction_is_shaped_like_analysis():
    intro = ns.section_by_key("introduction")
    analysis = ns.section_by_key("analysis")
    assert intro.label == "介紹 Introduction"
    assert intro.shape == analysis.shape == ns.SHAPE_TEXT_LINKS
    assert intro.scope == analysis.scope == ns.SCOPE_CATALOG
    assert intro.owners == analysis.owners


@pytest.mark.parametrize("owner", ["anime", "movie", "book", "series"])
def test_introduction_opens_the_reviews_card(owner):
    reviews = [s.key for s in sections_out(owner) if s.group == "reviews"]
    assert reviews[0] == "introduction", reviews
    assert "intro_group" not in {s.group for s in sections_out(owner)}


@pytest.mark.parametrize(
    ("owner", "expected"),
    [
        ("game", ["introduction", "beginner", "gameplay_systems"]),
        ("h-game", ["introduction", "gameplay_systems"]),
    ],
)
def test_a_game_reads_introduction_in_its_own_card(owner, expected):
    assert [s.key for s in sections_out(owner) if s.group == "intro_group"] == expected
    reviews = [s.key for s in sections_out(owner) if s.group == "reviews"]
    assert "introduction" not in reviews
    assert reviews[0] == "advantages", reviews


@pytest.mark.parametrize("owner", ["game", "h-game"])
def test_the_introduction_card_renders_above_the_reviews_card(owner):
    # Card order is the first appearance of each group in registry order.
    groups = []
    for s in sections_out(owner):
        if s.group and s.group not in groups:
            groups.append(s.group)
    assert groups.index("intro_group") == groups.index("reviews") - 1, groups


def test_the_introduction_group_is_labelled():
    group = ns.group_by_key("intro_group")
    assert group is not None
    assert group.label == "介紹 Introduction"


@pytest.mark.parametrize("owner", ["h-comic", "hentai"])
def test_the_flat_h_types_have_no_introduction(owner):
    assert "introduction" not in {s.key for s in ns.sections_for(owner)}


# --- 職業 Classes ---------------------------------------------------------


def test_classes_is_a_groupable_builds_section():
    classes = ns.section_by_key("classes")
    assert classes.label == "職業 Classes"
    assert classes.shape == ns.SHAPE_STRUCTURED
    assert classes.scope == ns.SCOPE_CATALOG
    assert classes.owners == ns.GAME_OWNERS
    assert classes.group == "builds"
    assert classes.groupable_by == "type"
    assert not classes.hierarchical


def test_classes_fields_in_order():
    fields = {f.key: f for f in ns.section_by_key("classes").fields}
    assert list(fields) == [
        "type",
        "name",
        "role",
        "unlock",
        "key_stats",
        "description",
    ]
    assert (fields["type"].type, fields["type"].column) == (ns.FIELD_SELECT, "kind")
    assert fields["type"].options == ()
    assert fields["name"].column == "title"
    assert fields["description"].column == "content"
    for key in ("role", "unlock", "key_stats"):
        assert fields[key].column is None, key


def test_classes_sits_between_stats_and_skills():
    builds = [s.key for s in sections_out("game") if s.group == "builds"]
    assert builds[:4] == ["stats_and_points", "classes", "talents", "skills"]


# --- always_grouped ---------------------------------------------------------


def test_the_sections_grouped_by_group_are_always_grouped():
    always = {s.key for s in ns.NOTE_SECTIONS if s.always_grouped}
    assert always == {"characters_guide", "consumables", "geography", "guide_resources"}
    for key in always:
        assert ns.section_by_key(key).groupable_by == "group", key
    # The type and tier toggles stay toggles.
    for key in ("items", "enemies", "skills"):
        section = ns.section_by_key(key)
        assert section.groupable_by is not None and not section.always_grouped, key


def test_always_grouped_needs_a_groupable_by():
    with pytest.raises(ValueError, match="always_grouped"):
        ns._check_always_grouped(
            ns.NoteSection(
                key="x", shape=ns.SHAPE_STRUCTURED, label="x", owners=("game",),
                scope=ns.SCOPE_CATALOG, always_grouped=True,
                fields=(ns.NoteField(key="group", label="Group", type=ns.FIELD_SELECT),),
            )
        )
