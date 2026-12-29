"""
Unit tests for the reshaped 攻略 Guides group.

Eleven sections moved from `name_entries` / `text_links` onto `structured`,
two were added, and `guide_resources` left the group for a card of its own.
What these pin is the field spec of each - the thing a reader of the section
list cannot check by eye, and the thing a stray edit to the registry would
change silently.
"""

import dataclasses

import pytest

from app.utils import note_sections as ns

# The 攻略 run, split across five cards. One card holding fifteen sections read
# as a wall of collapsed headers rather than as a guide, and `group` is
# display-only - so this was a registry edit with no migration and no data
# change. Each card answers one question, which is what keeps a section from
# being filed by elimination.
GUIDE_CARDS = {
    # How it plays and what is worth knowing: the way in, not the content.
    # 新手 and 玩法系統 open the 介紹 card instead (test_note_grouping_and_intro.py).
    "guides": ["controls", "guide_notes", "trivia"],
    # How to build, in the order the decisions are made.
    "builds": [
        "stats_and_points",
        "classes",
        "talents",
        "skills",
        "builds_and_styles",
        "team_composition",
    ],
    # What to get. Lists differing in what a row IS; all but 消耗品
    # Consumables share one spec.
    "items_group": ["items", "consumables", "materials", "collectibles"],
    # What is worn and wielded, in a card of its own below the items.
    "gear": ["equipment", "weapons", "accessories"],
    # Who you meet, and the words you meet: the game's own and the players'.
    "compendium": [
        "characters_guide",
        "enemies",
        "game_terms",
        "player_terms",
    ],
    # Things outside the game itself, rendered after the 攻略 run. On a game
    # the site-wide Resources section joins them (see below).
    "tools": ["mods_and_tools", "guide_resources"],
}

# Every section this file covers, whichever card it ended up in. 地理
# Geography is in 世界觀 for a game and in 圖鑑&名詞 for an h-game; 新手 and
# 玩法系統 are in 介紹.
GUIDES_ORDER = [key for keys in GUIDE_CARDS.values() for key in keys] + [
    "geography",
    "beginner",
    "gameplay_systems",
]


# The sections a row of which may belong to a 套裝 Set.
SET_SECTIONS = ("equipment", "weapons", "accessories")


def _keys(section_key: str) -> list[str]:
    return [f.key for f in ns.section_by_key(section_key).fields]


def _field(section_key: str, field_key: str) -> ns.NoteField:
    return ns.field_by_key(ns.section_by_key(section_key), field_key)


def test_each_card_holds_these_sections_in_this_order():
    for group, keys in GUIDE_CARDS.items():
        assert [s.key for s in ns.NOTE_SECTIONS if s.group == group] == keys, group


def test_the_cards_read_in_this_order_on_the_page():
    """
    Card order is registry position - `splitBlocks` emits one card per group in
    first-appearance order - so where a card lands is decided by where its
    FIRST section sits, and nothing else. Worth pinning: moving one entry would
    reorder a whole card silently.
    """
    order = [s.key for s in ns.NOTE_SECTIONS]
    firsts = [(order.index(keys[0]), group) for group, keys in GUIDE_CARDS.items()]
    assert [group for _, group in sorted(firsts)] == [
        "guides",
        "builds",
        "items_group",
        "gear",
        "compendium",
        # After the 劇情, 劇情列表, 世界觀 and 待辦 cards: what it holds is not part of
        # the guide, so it sits beside the site-wide Resources card.
        "tools",
    ]
    assert order.index("guide_resources") < order.index("resources")


def test_the_tools_card_reads_resources_before_tools():
    assert ns.group_by_key("tools").label == "資源&工具 Resources & Tools"


def _card(owner: str, group: str) -> list[str]:
    return [
        s.key for s in ns.sections_for(owner) if ns.group_for(s, owner) == group
    ]


def test_a_game_reads_resources_last_in_tools_and_geography_in_worldbuilding():
    for owner in ns.GAME_OWNERS:
        assert _card(owner, "tools") == [
            "mods_and_tools",
            "guide_resources",
            "resources",
        ], owner
    # Where, then when: above 時間線 Timeline.
    assert _card("game", "worldbuilding") == [
        "lore",
        "story_terms",
        "geography",
        "timeline",
        "mysteries",
        "story_other",
    ]
    assert "geography" not in _card("game", "compendium")


def test_an_h_game_keeps_geography_in_compendium():
    # It has no 世界觀 card to move it into.
    assert _card("h-game", "worldbuilding") == []
    assert _card("h-game", "compendium") == [
        "characters_guide",
        "enemies",
        "game_terms",
        "geography",
    ]


def test_no_guide_card_is_left_holding_one_section():
    # A card of one is a section wearing a second header. Two is the floor.
    for group, keys in GUIDE_CARDS.items():
        assert len(keys) >= 2, group


def test_endings_is_no_longer_a_guide_section():
    # It is a story OUTCOME, so it is in 劇情列表&任務 Story & Quests - see
    # test_story_list_sections.py, which owns its spec.
    assert ns.section_by_key("endings").group == "story_list"


def test_every_guide_section_is_game_only_and_catalogue():
    # 新手, 小知識 and 玩家術語 are not part of an h-game's notes.
    game_only = {"beginner", "trivia", "player_terms"}
    for key in GUIDES_ORDER:
        section = ns.section_by_key(key)
        expected = ("game",) if key in game_only else ns.GAME_OWNERS
        assert section.owners == expected, key
        assert section.scope == ns.SCOPE_CATALOG, key


def test_guide_notes_is_a_plain_list_beneath_controls():
    section = ns.section_by_key("guide_notes")
    # Plain text: a guide note carries no links.
    assert section.shape == ns.SHAPE_TEXT
    assert GUIDES_ORDER.index("guide_notes") == GUIDES_ORDER.index("controls") + 1


def test_team_composition_sits_below_builds():
    assert (
        GUIDES_ORDER.index("team_composition")
        == GUIDES_ORDER.index("builds_and_styles") + 1
    )


# --- The field specs ------------------------------------------------------


def test_stats_carry_four_values_and_only_mine_is_quick_editable():
    assert _keys("stats_and_points") == [
        "name",
        "min_value",
        "rec_value",
        "softmax_value",
        "my_value",
        "description",
    ]
    quick = [f.key for f in ns.section_by_key("stats_and_points").fields if f.quick_edit]
    assert quick == ["my_value"]
    # The three thresholds are the game's, so they are written not stepped.
    assert not _field("stats_and_points", "min_value").quick_edit


def test_stat_thresholds_are_named_on_the_page_and_rec_stands_out():
    named = [f.key for f in ns.section_by_key("stats_and_points").fields if f.view_named]
    assert named == ["min_value", "rec_value", "softmax_value"]
    accented = [
        f.key for f in ns.section_by_key("stats_and_points").fields if f.view_accent
    ]
    assert accented == ["rec_value"]


def test_an_unmarked_ending_reads_not_yet():
    assert _field("endings", "completion").default == "not yet"


def test_quick_edit_is_used_by_exactly_one_field_in_the_whole_registry():
    # It puts an editor in the READ view, so a section that grows one by
    # accident starts saving on blur where nobody expects it to.
    quick = [
        (s.key, f.key) for s in ns.NOTE_SECTIONS for f in s.fields if f.quick_edit
    ]
    assert quick == [("stats_and_points", "my_value")]


LOADOUT = {
    "armor": "equipment",
    "accessories": "accessories",
    "weapons": "weapons",
    "consumables": "consumables",
    "talents": "talents",
    "skills": "skills",
}


def test_a_build_holds_its_style_stats_and_six_loadout_lists():
    assert _keys("builds_and_styles") == [
        "style",
        "name",
        "stats",
        *LOADOUT,
        "description",
        "links",
    ]
    assert ns.section_by_key("builds_and_styles").loadout
    stats = _field("builds_and_styles", "stats")
    assert [f.key for f in stats.item_fields] == ["name", "min_value", "rec_value"]
    assert stats.item_fields[0].suggest_from == "stats_and_points"


@pytest.mark.parametrize("key,source", LOADOUT.items())
def test_a_loadout_row_suggests_from_the_matching_notes(key, source):
    field = _field("builds_and_styles", key)
    assert field.type == ns.FIELD_LIST
    type_, name, remark = field.item_fields
    assert (type_.key, type_.suggest_kind_from) == ("type", source)
    assert (name.key, name.suggest_from) == ("name", source)
    assert (remark.key, remark.suggest_from) == ("remark", None)


def test_a_build_is_groupable_by_its_optional_style():
    section = ns.section_by_key("builds_and_styles")
    assert section.groupable_by == "style"
    style = _field("builds_and_styles", "style")
    assert style.column == "kind" and not style.required
    # The styles the game's other builds already carry.
    assert style.suggest_kind_from == "builds_and_styles"


def test_talents_are_nestable_rows_in_nestable_groups():
    section = ns.section_by_key("talents")
    assert section.label == "天賦 Talents"
    assert _keys("talents") == ["group", "name", "remark"]
    assert section.hierarchical and section.nested_groups
    assert section.groupable_by == "group"
    assert section.require_any == (("name",),)
    assert _field("talents", "group").suggest_kind_from == "talents"
    assert [s.key for s in ns.NOTE_SECTIONS if s.nested_groups] == ["talents"]


@pytest.mark.parametrize(
    "change",
    [
        {"nested_groups": True, "hierarchical": False},
        {"nested_groups": True, "groupable_by": None},
    ],
)
def test_nested_groups_need_a_nesting_grouped_section(change):
    talents = ns.section_by_key("talents")
    ns._check_nested_groups(talents)
    with pytest.raises(ValueError, match="nested groups"):
        ns._check_nested_groups(dataclasses.replace(talents, **change))


def test_a_suggestion_source_must_hold_types_for_every_owner():
    builds = ns.section_by_key("builds_and_styles")
    ns._check_suggest_from(builds)
    for source in ("guide_notes", "nowhere", "trivia"):
        bad = dataclasses.replace(
            builds,
            fields=(
                ns.NoteField(
                    key="gear",
                    label="Gear",
                    type=ns.FIELD_LIST,
                    item_fields=(
                        ns.NoteField(key="type", label="Type", suggest_kind_from=source),
                    ),
                ),
            ),
        )
        with pytest.raises(ValueError, match="suggests from"):
            ns._check_suggest_from(bad)


@pytest.mark.parametrize(
    "typed,stored",
    [
        ("攻擊系", "攻擊系"),
        ("攻擊系>蓄力系", "攻擊系 > 蓄力系"),
        (" 攻擊系 ＞  蓄力系 > ", "攻擊系 > 蓄力系"),
        (" > ", None),
        ("", None),
        (None, None),
    ],
)
def test_a_group_path_is_stored_one_way(typed, stored):
    assert ns.canonical_group_path(typed) == stored


def test_a_team_is_a_list_of_members():
    assert _keys("team_composition") == ["name", "members", "description", "links"]
    members = _field("team_composition", "members")
    assert [f.key for f in members.item_fields] == [
        "name",
        "role",
        "build",
        "description",
    ]
    assert members.item_fields[1].label == "定位"


def test_the_seven_named_thing_sections_share_one_spec():
    """
    They differ in a few flags and nothing else: whether a row can carry a
    variant, whether collecting it is tracked (with its total and the
    personal amount collected), and whether a new cycle resets it. 技能
    Skills takes neither of the first two, 素材 Materials no NG reset, and
    裝備, 武器 and 飾品 add a 套裝 Set. The type's suggestion category differs per
    section.
    """
    assert _keys("skills") == ["type", "name", "description", "links"]
    tracked = [
        "description",
        "links",
        "collected",
        "has_amount",
        "amount_total",
        "amount_collected",
    ]
    for key in ("collectibles", "items"):
        assert _keys(key) == ["type", "name", "variant", *tracked, "ng_reset"], key
    for key in SET_SECTIONS:
        assert _keys(key) == [
            "type", "name", "variant", "set", *tracked, "ng_reset",
        ], key
    assert _keys("materials") == ["type", "name", "variant", *tracked]


def test_consumables_carry_a_group_and_an_ng_reset_and_nothing_personal():
    assert _keys("consumables") == ["group", "name", "description", "links", "ng_reset"]
    reset = _field("consumables", "ng_reset")
    assert (reset.options, reset.default) == (("yes", "no"), "no")
    assert reset.view_labels == (("yes", "Resets on NG"),)
    assert ns.personal_values(ns.section_by_key("consumables")) == ()


def test_characters_carry_a_group_and_an_alias_and_no_links():
    assert _keys("characters_guide") == ["group", "name", "alias", "description", "my_remark"]


def test_enemies_carry_a_tier_a_region_and_a_closed_beaten_status():
    assert _keys("enemies") == [
        "tier",
        "region",
        "name",
        "alias",
        "description",
        "beaten",
        "my_remark",
    ]
    assert _field("enemies", "beaten").options == ("to beat", "beaten", "cheesed", "skip")


def test_the_glossary_sections_share_one_spec():
    """
    遊戲名詞, 玩家術語, 劇情名詞 and 玩法系統 are one shape: a term in Chinese,
    what else it is called, and what it means. Only 玩法系統 adds a type,
    because "game mode", "gacha" and "upgrade system" are different KINDS of
    system in a way two glossary terms are not. None carries links: each is
    looked up rather than sourced.
    """
    for key in ("game_terms", "player_terms", "story_terms"):
        assert _keys(key) == ["name_cn", "name_alt", "description"], key
    assert _keys("gameplay_systems") == ["type", "name_cn", "name_alt", "description"]
    for key in ("game_terms", "player_terms", "story_terms", "gameplay_systems"):
        # The Chinese name is the row's name, so it is the `title` column and
        # heads the row; the alternative name is a key in `fields`.
        assert _field(key, "name_cn").column == "title", key
        assert _field(key, "name_alt").column is None, key
        assert _field(key, "description").column == "content", key


def test_player_terms_is_a_game_only_catalogue_section_after_game_terms():
    section = ns.section_by_key("player_terms")
    assert section.label == "玩家術語 Player Terms"
    assert section.group == "compendium"
    assert section.owners == ("game",)
    assert section.scope == ns.SCOPE_CATALOG


def test_the_compendium_card_is_named_for_its_terms_too():
    group = next(g for g in ns.NOTE_GROUPS if g.key == "compendium")
    assert group.label == "圖鑑&名詞 Compendium & Terms"


def test_story_terms_is_a_game_only_catalogue_section_in_the_worldbuilding_card():
    section = ns.section_by_key("story_terms")
    assert section.group == "worldbuilding"
    assert section.owners == ("game",)
    assert section.scope == ns.SCOPE_CATALOG


def test_mods_keep_their_type_and_gain_a_developer_and_a_status():
    assert _keys("mods_and_tools") == [
        "type",
        "name",
        "developer",
        "description",
        "status",
    ]
    # The old `kinds` dropdown, carried over rather than dropped: every
    # existing row is tagged with one of these two.
    assert _field("mods_and_tools", "type").options == ("Mod", "Tool")
    assert _field("mods_and_tools", "status").options == (
        "常駐",
        "to use",
        "to play",
        "played",
        "won't",
    )


def test_the_open_vocabularies_declare_no_options():
    # A select with no options renders as free text. Tier, group and type are
    # the game's vocabulary, not ours, so a closed list would be wrong by the
    # second game.
    for section_key, field_key in (
        ("enemies", "tier"),
        ("characters_guide", "group"),
        ("skills", "type"),
        ("collectibles", "type"),
        ("gameplay_systems", "type"),
    ):
        field = _field(section_key, field_key)
        assert field.type == ns.FIELD_SELECT, (section_key, field_key)
        assert field.options == (), (section_key, field_key)


def test_no_structured_guide_section_still_declares_kinds_or_statuses():
    # `kinds` / `statuses` are the PER-SHAPE dropdown vocabularies, and a
    # structured section's dropdowns come from its spec instead. A section
    # declaring both would have two sources of truth for one column, and
    # validate_note_payload consults only the spec.
    for key in GUIDES_ORDER:
        section = ns.section_by_key(key)
        if section.shape == ns.SHAPE_STRUCTURED:
            assert section.kinds == (), key
            assert section.statuses == (), key


# --- guide_resources leaves the group -------------------------------------


def test_guide_resources_shares_a_card_with_mods_and_tools():
    """
    It stood alone while nothing else was like it. A mod is not a guide either
    - the registry said so where `mods_and_tools` used to sit, among the
    walkthrough content - and both are things outside the game, so pairing
    them gives one a home and moves the other out of the guide.
    """
    section = ns.section_by_key("guide_resources")
    assert section.group == "tools"
    assert section.standalone is False
    assert _keys("guide_resources") == ["group", "name", "description", "links"]


def test_guide_resources_and_resources_share_neither_key_nor_label():
    # Two cards reading "Resources" on one page would be unreadable.
    guide = ns.section_by_key("guide_resources")
    site = ns.section_by_key("resources")
    assert guide.key != site.key
    assert guide.label != site.label


def test_no_guide_section_reaches_another_media_type():
    for owner in ("anime", "book", "manga", "series", "franchise", "collection"):
        keys = {s.key for s in ns.sections_for(owner)}
        for key in GUIDES_ORDER + ["guide_resources"]:
            assert key not in keys, (owner, key)


def test_no_guide_section_carries_a_locator():
    # A guide row says WHICH region or WHICH chapter as a field of its own
    # where it needs to; none of them anchors to one the way an episode
    # comment does, so none shows the locator input.
    for key in GUIDES_ORDER + ["guide_resources"]:
        assert ns.section_by_key(key).locator_placeholder is None, key


# --- Collect status, and per-field defaults -------------------------------

COLLECTED_SECTIONS = ("equipment", "weapons", "accessories", "items", "materials", "collectibles")
# The collected sections that carry an NG reset: every one but 素材 Materials.
NG_RESET_SECTIONS = ("equipment", "weapons", "accessories", "items", "collectibles")


def test_the_four_gear_sections_track_collecting():
    for key in COLLECTED_SECTIONS:
        field = _field(key, "collected")
        assert field.column == "status", key
        assert field.options == (
            "not collected",
            "collected",
            "enough collected",
            "fully collected",
            "skip",
            "inapplicable",
        ), key
        assert field.default == "not collected", key


def test_the_gear_sections_carry_an_amount_total_and_an_ng_reset():
    for key in COLLECTED_SECTIONS:
        total = _field(key, "amount_total")
        assert (total.label, total.type, total.column) == (
            "Total",
            ns.FIELD_TEXT,
            None,
        ), key
        assert total.default is None, key
    for key in NG_RESET_SECTIONS:
        reset = _field(key, "ng_reset")
        assert (reset.label, reset.type, reset.column) == (
            "NG Reset",
            ns.FIELD_SELECT,
            None,
        ), key
        assert reset.options == ("yes", "no"), key
        assert reset.default == "no", key
        # Read only on a row that resets; "no" draws nothing.
        assert reset.view_labels == (("yes", "Resets on NG"),), key
    assert "amount_total" not in _keys("skills")
    for key in ("skills", "materials"):
        assert "ng_reset" not in _keys(key)


def test_the_gear_sections_ask_whether_a_row_has_an_amount():
    # Most rows are one-off things with nothing to count, so a row opens on
    # "no" and its two amounts stay out of the form and the read view until
    # it says yes.
    for key in COLLECTED_SECTIONS:
        has = _field(key, "has_amount")
        assert (has.label, has.type, has.column) == (
            "Amount",
            ns.FIELD_SELECT,
            None,
        ), key
        assert has.options == ("yes", "no"), key
        assert has.default == "no", key
        assert has.view_hidden is True, key
        assert has.personal is False, key
        for amount in ("amount_total", "amount_collected"):
            assert _field(key, amount).shown_when == ("has_amount", "yes"), key
        for other in ("type", "name", "collected"):
            assert _field(key, other).shown_when is None, key


def test_guide_resources_is_groupable_by_a_free_text_group():
    section = ns.section_by_key("guide_resources")
    assert _keys("guide_resources") == ["group", "name", "description", "links"]
    group = _field("guide_resources", "group")
    assert (group.type, group.column, group.options) == (ns.FIELD_SELECT, "kind", ())
    assert group.option_category == "Guide Resource Group"
    assert section.groupable_by == "group"


def test_geography_is_a_nestable_groupable_catalogue_list():
    section = ns.section_by_key("geography")
    assert section.label == "地理 Geography"
    assert section.shape == ns.SHAPE_STRUCTURED
    assert section.owners == ns.GAME_OWNERS
    assert section.scope == ns.SCOPE_CATALOG
    assert section.group == "worldbuilding"
    assert section.groups_by_owner == {"h-game": "compendium"}
    assert section.hierarchical is True
    assert section.groupable_by == "group"
    assert section.require_any == (("name",),)
    assert [(f.key, f.type, f.column) for f in section.fields] == [
        ("group", ns.FIELD_SELECT, "kind"),
        ("name", ns.FIELD_TEXT, "title"),
        ("description", ns.FIELD_TEXTAREA, "content"),
    ]
    assert _field("geography", "group").option_category == "Geography Group"
    order = [s.key for s in ns.NOTE_SECTIONS]
    assert order.index("geography") == order.index("timeline") - 1


def test_a_hierarchical_section_groups_only_by_a_column_backed_field():
    import dataclasses

    import pytest

    geography = ns.section_by_key("geography")
    ns._check_groupable_by(geography)
    in_blob = dataclasses.replace(
        geography,
        fields=(
            ns.NoteField(key="group", label="Group", type=ns.FIELD_SELECT),
            *geography.fields[1:],
        ),
    )
    with pytest.raises(ValueError, match="column"):
        ns._check_groupable_by(in_blob)
    # The same field in the blob is fine on a flat section.
    ns._check_groupable_by(dataclasses.replace(in_blob, hierarchical=False))


def test_skills_track_no_collecting():
    # A skill is learned rather than collected, so the field would be one
    # nobody could answer. The shared spec takes it as a flag for exactly
    # this reason.
    assert "collected" not in _keys("skills")
    assert ns.section_by_key("skills").fields[-1].key == "links"


def test_an_enemy_starts_on_to_beat():
    field = _field("enemies", "beaten")
    assert field.default == "to beat"
    assert field.default in field.options


def test_every_declared_default_is_one_of_its_field_s_options():
    # A default outside the options would be refused by the validator the
    # moment somebody saved the draft it prefilled - a form that cannot be
    # submitted without changing a field nobody touched.
    for section in ns.NOTE_SECTIONS:
        for field in section.fields:
            if field.default is not None and field.options:
                assert field.default in field.options, (section.key, field.key)


def test_only_a_select_carries_a_default():
    # A default on a free-text field is a placeholder wearing the wrong name:
    # it would be SAVED rather than shown, and then excluded from the
    # emptiness check on top of that.
    for section in ns.NOTE_SECTIONS:
        for field in section.fields:
            if field.default is not None:
                assert field.type == ns.FIELD_SELECT, (section.key, field.key)
                assert field.options, (section.key, field.key)


def test_no_section_defaults_every_field_it_has():
    """
    A defaulted field is excluded from the "is this row empty?" check, so a
    section whose every field carried one could never be saved at all - the
    validator falls back to counting all of them, which makes an untouched
    draft saveable instead. Neither outcome is wanted; the assertion is that
    the situation does not arise.
    """
    for section in ns.NOTE_SECTIONS:
        if section.fields:
            assert any(f.default is None for f in section.fields), section.key


# --- 套裝 Set ----------------------------------------------------------------


@pytest.mark.parametrize("key", SET_SECTIONS)
def test_gear_weapons_and_accessories_carry_an_optional_free_text_set(key):
    field = _field(key, "set")
    assert (field.label, field.type, field.column) == ("套裝 Set", ns.FIELD_TEXT, None)
    assert field.required is False and field.personal is False


def test_gear_weapons_and_accessories_may_be_read_grouped_by_set_instead_of_type():
    for key in SET_SECTIONS:
        section = ns.section_by_key(key)
        assert (section.groupable_by, section.set_groupable_by) == ("type", "set")
    for other in ns.NOTE_SECTIONS:
        if other.key not in SET_SECTIONS:
            assert other.set_groupable_by is None, other.key


def _set_section(**overrides):
    spec = dict(
        key="t",
        shape=ns.SHAPE_STRUCTURED,
        label="T",
        owners=("game",),
        scope=ns.SCOPE_CATALOG,
        fields=(
            ns.NoteField(key="type", label="Type", type=ns.FIELD_SELECT, column="kind"),
            ns.NoteField(key="name", label="Name", column="title"),
            ns.NoteField(key="set", label="Set"),
        ),
        groupable_by="type",
        set_groupable_by="set",
    )
    spec.update(overrides)
    return ns.NoteSection(**spec)


def test_set_groupable_by_is_accepted_beside_a_toggled_groupable_by():
    ns._check_set_groupable_by(_set_section())


@pytest.mark.parametrize(
    "overrides",
    [
        {"groupable_by": None},
        {"always_grouped": True},
        {"set_groupable_by": "name"},  # stored in a column
        {"set_groupable_by": "type"},  # a select
        {"set_groupable_by": "missing"},
    ],
)
def test_set_groupable_by_refuses_what_it_cannot_group_by(overrides):
    with pytest.raises(ValueError, match="set_groupable_by"):
        ns._check_set_groupable_by(_set_section(**overrides))
