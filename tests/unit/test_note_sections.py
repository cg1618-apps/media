"""Unit tests for the notes section registry."""

import dataclasses

import pytest

from app.utils import note_sections as ns
from app.utils.media_resolver import NOTE_OWNER_TABLES, OWNER_TABLES


def test_every_section_has_a_known_shape():
    valid = {
        ns.SHAPE_TEXT,
        ns.SHAPE_TEXT_LINKS,
        ns.SHAPE_EPISODE_TEXT,
        ns.SHAPE_NAME_LINKS,
        ns.SHAPE_NAME_ENTRIES,
        ns.SHAPE_MUSIC_TRACK,
        ns.SHAPE_MUSIC_STATUS,
        ns.SHAPE_STRUCTURED,
        ns.SHAPE_EXTERNAL,
    }
    for sec in ns.NOTE_SECTIONS:
        assert sec.shape in valid, f"{sec.key} has unknown shape {sec.shape}"


def test_section_keys_are_unique():
    keys = [s.key for s in ns.NOTE_SECTIONS]
    assert len(keys) == len(set(keys))


def test_every_owner_is_a_real_owner_table():
    for sec in ns.NOTE_SECTIONS:
        for owner in sec.owners:
            assert owner in NOTE_OWNER_TABLES, f"{sec.key} names unknown owner {owner}"


def test_an_entity_owns_the_remark_list_personal_notes_and_resources_only():
    for owner in ns.ENTITY_OWNERS:
        assert [s.key for s in ns.NOTE_SECTIONS if owner in s.owners] == [
            "remark",
            "personal_notes",
            "resources",
        ]


def test_no_section_is_a_singleton():
    # `remark` was the last one until it became a shared list. The flag and
    # its checks stay: they are generic, and music_status's one_per_kind
    # shares them.
    singletons = [s.key for s in ns.NOTE_SECTIONS if s.singleton]
    assert singletons == []


def test_only_declared_sections_have_kinds():
    with_kinds = [s.key for s in ns.NOTE_SECTIONS if s.kinds]
    # op and ed are absent: their Song Type is free text with suggestions from
    # the "Song Type" option category, not a closed `kinds` list. music_status
    # keys its rows by the music section they describe.
    assert with_kinds == [
        "highlights",
        "music_status",
        "op_ed_changes",
    ]
    # `mods_and_tools` held Mod / Tool here until it became structured. A
    # structured section's dropdowns are fields of its spec, and
    # validate_note_payload consults only the spec - so a section declaring
    # both would have two sources of truth for one column.
    assert ns.section_by_key("mods_and_tools").kinds == ()
    assert [
        f.options
        for f in ns.section_by_key("mods_and_tools").fields
        if f.column == "kind"
    ] == [("Mod", "Tool")]


# Every song list of the music group. One shape, so a song is the same row
# whichever list it is in.
SONG_SECTIONS = ("op", "ed", "insert_songs", "ost")


def test_song_sections_are_music_track_shaped_and_anime_only():
    for key in SONG_SECTIONS:
        sec = ns.section_by_key(key)
        assert sec is not None, f"{key} is missing from the registry"
        assert sec.shape == ns.SHAPE_MUSIC_TRACK
        assert sec.owners == ("anime",)
        assert sec.scope == ns.SCOPE_CATALOG
        assert sec.group == "music"


def test_every_song_carries_the_per_song_status_and_an_optional_episode():
    for key in SONG_SECTIONS:
        sec = ns.section_by_key(key)
        assert sec.statuses == ns.MUSIC_STATUSES == ("Need", "Pending", "No Full Version", "Done")
        assert ns.locator_for(sec, "anime") == "Episode(s), e.g. ep 3"
        assert not sec.locator_required
        assert not sec.singleton


def test_only_op_and_ed_carry_a_free_text_song_type():
    for key in ("op", "ed"):
        sec = ns.section_by_key(key)
        assert sec.kind_category == ns.SONG_TYPE_CATEGORY == "Song Type"
        assert sec.kinds == ()
        assert sec.default_kind == "normal"
    for key in ("insert_songs", "ost"):
        sec = ns.section_by_key(key)
        assert sec.kind_category is None
        assert sec.kinds == ()
        assert sec.default_kind is None


def test_song_link_titles_are_suggested_from_song_source():
    for key in SONG_SECTIONS:
        sec = ns.section_by_key(key)
        assert ns.takes_links(sec)
        assert sec.link_text_category == ns.SONG_SOURCE_CATEGORY == "Song Source"


def test_link_title_suggestions_are_confined_to_the_songs():
    suggested = {s.key for s in ns.NOTE_SECTIONS if s.link_text_category}
    assert suggested == set(SONG_SECTIONS)


@pytest.mark.parametrize(
    "key, takes",
    (
        ("analysis", True),
        ("resources", True),
        ("op", True),
        ("op_ed_changes", True),
        ("trivia", True),
        ("side_quests", True),
        ("controls", False),
        ("classes", False),
        ("geography", False),
        ("episode_comments", False),
        ("highlights", False),
        ("remark", True),
        ("guide_notes", False),
        ("music_status", False),
    ),
)
def test_which_sections_take_links(key, takes):
    assert ns.takes_links(ns.section_by_key(key)) is takes


def test_every_links_field_is_the_links_column():
    for sec in ns.NOTE_SECTIONS:
        for f in sec.fields:
            if f.type == ns.FIELD_LINKS:
                assert f.column == "links", (sec.key, f.key)


def test_only_the_music_sections_carry_a_status():
    # Nothing outside the music group has a section-level status. OST is a
    # song list now, so it carries one like the other three.
    with_status = [s.key for s in ns.NOTE_SECTIONS if s.statuses]
    assert with_status == ["music_status", "op", "ed", "insert_songs", "ost"]


def test_music_status_holds_one_row_per_song_list():
    sec = ns.section_by_key("music_status")
    assert sec.shape == ns.SHAPE_MUSIC_STATUS
    assert sec.shape in ns.STORED_SHAPES
    assert sec.owners == ("anime",)
    assert sec.scope == ns.SCOPE_CATALOG
    assert sec.group == "music"
    # Not a subsection of its own: its rows are drawn above the lists they
    # describe, so the page is told not to render it as a card.
    assert sec.hidden is True
    assert sec.one_per_kind is True
    assert sec.kinds == SONG_SECTIONS == ns.MUSIC_TYPE_KEYS
    assert sec.statuses == ns.MUSIC_TYPE_STATUSES == (
        "All Done",
        "Done",
        "Need",
        "Pending",
        "No Full Version",
        "Not Done",
    )
    assert sec.default_status == ns.MUSIC_TYPE_STATUS_DEFAULT == "Not Done"


def test_every_song_list_points_at_the_music_status_section():
    for key in SONG_SECTIONS:
        assert ns.section_by_key(key).type_status_section == "music_status"
    pointing = {s.key for s in ns.NOTE_SECTIONS if s.type_status_section}
    assert pointing == set(SONG_SECTIONS)


def test_only_music_status_is_hidden_or_keyed_by_kind():
    assert [s.key for s in ns.NOTE_SECTIONS if s.hidden] == ["music_status"]
    assert [s.key for s in ns.NOTE_SECTIONS if s.one_per_kind] == ["music_status"]


def test_the_status_vocabularies_have_one_source():
    # constants.py is what /api/constants serves; the registry imports it
    # rather than restating it.
    from app.utils import constants

    assert ns.MUSIC_STATUSES is constants.MUSIC_STATUSES
    assert ns.MUSIC_TYPE_STATUSES is constants.MUSIC_TYPE_STATUSES


def test_note_option_categories_come_from_the_registry():
    # Registry order: 彩蛋's group category, then the game sections'
    # field-level suggestion categories, then the music group's
    # section-level ones.
    assert ns.NOTE_OPTION_CATEGORIES == (
        "Easter Egg Group",
        "Gameplay System Type",
        "Item Type",
        "Consumable Group",
        "Material Type",
        "Collectible Type",
        "Gear Type",
        "Weapon Type",
        "Accessory Type",
        "Character Group",
        "Enemy Tier",
        "Side Quest Type",
        "Geography Group",
        "Song Type",
        "Song Source",
        "Guide Resource Group",
        "Resource Group",
    )


def test_note_suggestion_categories_are_the_field_level_ones():
    # Exactly the ones the owner settled, in registry order. Geography
    # Group, the gear types and Enemy Tier are in it with no seeded value:
    # the constant, not a row, puts them in pickers.
    assert ns.NOTE_SUGGESTION_CATEGORIES == (
        "Gameplay System Type",
        "Item Type",
        "Consumable Group",
        "Material Type",
        "Collectible Type",
        "Gear Type",
        "Weapon Type",
        "Accessory Type",
        "Character Group",
        "Enemy Tier",
        "Side Quest Type",
        "Geography Group",
        "Guide Resource Group",
    )
    assert set(ns.NOTE_SUGGESTION_CATEGORIES) <= set(ns.NOTE_OPTION_CATEGORIES)


def test_each_suggestion_category_sits_on_the_field_it_names():
    def category(section, field):
        return ns.field_by_key(ns.section_by_key(section), field).option_category

    assert category("characters_guide", "group") == "Character Group"
    assert category("collectibles", "type") == "Collectible Type"
    assert category("items", "type") == "Item Type"
    assert category("geography", "group") == "Geography Group"
    assert category("gameplay_systems", "type") == "Gameplay System Type"
    assert category("equipment", "type") == "Gear Type"
    assert category("weapons", "type") == "Weapon Type"
    assert category("accessories", "type") == "Accessory Type"
    assert category("enemies", "tier") == "Enemy Tier"
    assert category("side_quests", "type") == "Side Quest Type"
    assert category("consumables", "group") == "Consumable Group"
    assert category("materials", "type") == "Material Type"
    assert category("guide_resources", "group") == "Guide Resource Group"
    # Resources' Group is its `kind`, so its category is section-level, as
    # 彩蛋's is.
    assert ns.section_by_key("resources").kind_category == "Resource Group"


def test_an_option_category_is_only_ever_on_a_free_text_select():
    for sec in ns.NOTE_SECTIONS:
        for f in sec.fields:
            if f.option_category:
                assert f.type == ns.FIELD_SELECT and not f.options, (sec.key, f.key)


def test_an_option_category_on_a_closed_select_is_refused_at_import():
    import pytest

    closed = ns.NoteSection(
        key="x",
        shape=ns.SHAPE_STRUCTURED,
        label="X",
        owners=("game",),
        scope=ns.SCOPE_CATALOG,
        fields=(
            ns.NoteField(
                key="t",
                label="T",
                type=ns.FIELD_SELECT,
                options=("a",),
                option_category="Cat",
            ),
        ),
    )
    with pytest.raises(ValueError, match="option_category"):
        ns._check_option_categories(closed)
    text = dataclasses.replace(
        closed,
        fields=(ns.NoteField(key="t", label="T", option_category="Cat"),),
    )
    with pytest.raises(ValueError, match="option_category"):
        ns._check_option_categories(text)
    # The mirror: the same field as a free-text select is accepted.
    ok = dataclasses.replace(
        closed,
        fields=(
            ns.NoteField(
                key="t", label="T", type=ns.FIELD_SELECT, option_category="Cat"
            ),
        ),
    )
    ns._check_option_categories(ok)


def test_only_the_four_todo_buckets_quick_move():
    assert [s.key for s in ns.NOTE_SECTIONS if s.quick_move] == [
        "todo_now",
        "todo_next",
        "todo_later",
        "todo_maybe",
    ]


def test_easter_eggs_is_text_links_like_the_rest_of_analysis():
    sec = ns.section_by_key("easter_eggs")
    assert sec.label == "彩蛋/致敬/細節 Easter Eggs/References/Details"
    assert sec.shape == ns.SHAPE_TEXT_LINKS
    assert sec.scope == ns.SCOPE_CATALOG
    assert sec.group == "analysis_group"
    assert sec.locator_placeholder == "Episode(s), e.g. ep 3"
    assert not sec.singleton
    assert sec.fields == ()
    assert ns.takes_links(sec)
    # The same shape as its neighbours, so it reads and edits like them.
    speculation = ns.section_by_key("speculation")
    assert (sec.shape, sec.locator_placeholder, sec.desc_required) == (
        speculation.shape,
        speculation.locator_placeholder,
        speculation.desc_required,
    )


def test_easter_eggs_reaches_every_unrestricted_media_type_and_the_tiers():
    # Every entry type outside the gated ones, then series and franchise like
    # the rest of 解析 - a reference planted across a whole series is noted
    # once, on the series. Not collection, which has no 解析 beyond analysis.
    assert ns.section_by_key("easter_eggs").owners == (
        "anime",
        "anime-movie",
        "movie",
        "tv-show",
        "cartoon",
        "manga",
        "book",
        "comic",
        "game",
        "series",
        "franchise",
    )


def test_series_and_franchise_hold_foreshadowing_and_easter_eggs():
    for tier in ("series", "franchise"):
        keys = {s.key for s in ns.sections_for(tier)}
        assert {"foreshadowing", "easter_eggs"} <= keys
        # In the 解析 card, not 評論 - only game moves easter eggs there.
        assert ns.group_for(ns.section_by_key("easter_eggs"), tier) == "analysis_group"


def test_easter_eggs_asks_for_the_locator_each_type_has():
    sec = ns.section_by_key("easter_eggs")
    assert ns.locator_for(sec, "anime") == "Episode(s), e.g. ep 3"
    assert ns.locator_for(sec, "tv-show") == "Episode(s), e.g. ep 3"
    assert ns.locator_for(sec, "manga") == "Chapter(s), e.g. ch 6"
    assert ns.locator_for(sec, "book") == "Chapter(s), e.g. ch 6"
    assert ns.locator_for(sec, "comic") == "Issue(s), e.g. #3"
    assert ns.locator_for(sec, "movie") == "Scene, e.g. 1:02:30"
    assert ns.locator_for(sec, "anime-movie") == "Scene, e.g. 1:02:30"
    assert ns.locator_for(sec, "game") == "Chapter / Part, e.g. Ch 3"


def test_every_group_is_a_known_group():
    for sec in ns.NOTE_SECTIONS:
        if sec.group:
            assert ns.group_by_key(sec.group), f"{sec.key} names unknown group"


def test_the_reviews_group_holds_every_evaluative_section():
    grouped = [s.key for s in ns.NOTE_SECTIONS if s.group == "reviews"]
    assert grouped == [
        "introduction",
        "advantages",
        "disadvantages",
        "double_edged",
        "public_reviews",
        "personal_reviews",
        "episode_comments",
    ]


def test_the_analysis_group_holds_cinematography_and_its_book_twin():
    # `craft` is the book-only counterpart of `cinematography`, so the two
    # belong to the same card even though they stay separate sections.
    grouped = [s.key for s in ns.NOTE_SECTIONS if s.group == "analysis_group"]
    assert grouped == [
        "analysis",
        "cinematography",
        "craft",
        "foreshadowing",
        "symmetry",
        "speculation",
        "easter_eggs",
    ]


def test_speculation_is_shaped_and_owned_like_foreshadowing():
    speculation = ns.section_by_key("speculation")
    foreshadowing = ns.section_by_key("foreshadowing")
    assert speculation.label == "猜測 Speculation"
    assert speculation.shape == ns.SHAPE_TEXT_LINKS
    assert speculation.scope == ns.SCOPE_CATALOG
    assert speculation.locator_placeholder == foreshadowing.locator_placeholder
    assert speculation.owners == foreshadowing.owners
    # No game: a game has no 解析 card, only 解析 itself inside 評論.
    assert not set(speculation.owners) & set(ns.GAME_OWNERS)


def test_the_quotes_memes_group_holds_both_external_sections():
    grouped = [s.key for s in ns.NOTE_SECTIONS if s.group == "quotes_memes"]
    assert grouped == ["quotes", "memes"]
    assert all(s.shape == ns.SHAPE_EXTERNAL for s in ns.NOTE_SECTIONS if s.group == "quotes_memes")


def test_resources_and_questions_are_the_standalone_sections():
    assert [s.key for s in ns.NOTE_SECTIONS if s.standalone] == [
        "resources",
        "questions",
    ]


def test_no_section_is_both_grouped_and_standalone():
    # Both lift a section out of the Notes card; a group additionally shares one
    # card with its siblings. Setting both says nothing the page can honour.
    for sec in ns.NOTE_SECTIONS:
        assert not (sec.group and sec.standalone), f"{sec.key} sets both"


def test_a_group_resolved_for_an_owner_wins_over_standalone():
    from app.schemas.note import section_out

    resources = ns.section_by_key("resources")
    for owner in ("game", "h-game"):
        out = section_out(resources, owner)
        assert (out.group, out.standalone) == ("tools", False)
    # The mirror: everywhere else Resources is its own card.
    out = section_out(resources, "anime")
    assert (out.group, out.standalone) == (None, True)


def test_the_music_group_holds_the_music_sections():
    grouped = [s.key for s in ns.NOTE_SECTIONS if s.group == "music"]
    assert grouped == [
        "music_status",
        "op",
        "ed",
        "insert_songs",
        "ost",
        "op_ed_changes",
    ]


def test_grouped_sections_are_adjacent():
    # The page no longer walks a consecutive run, but a group scattered through
    # the order hides what belongs together from anyone reading the registry.
    #
    # An ungrouped section that lands in the current run's group for SOME
    # owner does not break the run: 評論&細節 Reviews & Details is flat for an
    # h-comic but opens the 評論 card for an h-game, below 介紹 Introduction.
    runs = []
    for sec in ns.NOTE_SECTIONS:
        if not sec.group and runs and runs[-1] in sec.groups_by_owner.values():
            continue
        if sec.group and (not runs or runs[-1] != sec.group):
            runs.append(sec.group)
        elif not sec.group and runs and runs[-1] is not None:
            runs.append(None)
    named = [g for g in runs if g]
    assert len(named) == len(set(named))


def test_a_tv_show_sees_only_the_grouped_section_that_applies_to_it():
    keys = [s.key for s in ns.sections_for("tv-show") if s.group == "music"]
    assert keys == ["op_ed_changes"]


def test_highlight_kinds_cover_episode_moment_and_arc():
    assert ns.HIGHLIGHT_KINDS == ("神回", "神片段", "神篇章")
    assert ns.section_by_key("highlights").kinds == ns.HIGHLIGHT_KINDS


def test_kinds_for_gives_tv_and_cartoon_a_highlight_dropdown():
    sec = ns.section_by_key("highlight_episodes")
    assert ns.kinds_for(sec, "tv-show") == ns.HIGHLIGHT_KINDS
    assert ns.kinds_for(sec, "cartoon") == ns.HIGHLIGHT_KINDS
    # Manga highlights are always 神回, so a chooser there would have one choice.
    assert ns.kinds_for(sec, "manga") == ()


def test_kinds_for_falls_back_to_the_section_default():
    assert ns.kinds_for(ns.section_by_key("highlights"), "anime") == ns.HIGHLIGHT_KINDS
    assert ns.kinds_for(ns.section_by_key("extended_episodes"), "anime") == ()


def test_op_ed_kinds_exclude_retired_values():
    sec = ns.section_by_key("op_ed_changes")
    assert "回顧" not in sec.kinds
    assert "其他" not in sec.kinds
    assert "加長" not in sec.kinds
    assert "特別OP" not in sec.kinds  # normalized to 特殊OP


def test_only_op_ed_changes_takes_links_beside_its_episode_text():
    # The other episode_text sections - highlights, 加長, questions - stay a
    # locator, a kind and a description.
    assert [s.key for s in ns.NOTE_SECTIONS if s.takes_links] == ["op_ed_changes"]


def test_takes_links_is_only_set_on_the_episode_text_shape():
    # Every other link-carrying shape takes links by construction, so the flag
    # would say nothing there.
    for sec in ns.NOTE_SECTIONS:
        if sec.takes_links:
            assert sec.shape == ns.SHAPE_EPISODE_TEXT, sec.key


def test_retired_sections_are_gone():
    assert ns.section_by_key("special_changes") is None
    assert ns.section_by_key("special_episodes") is None
    # Replaced by the 攻略 group; their rows were migrated, not dropped.
    assert ns.section_by_key("guides") is None
    assert ns.section_by_key("builds_and_mods") is None


def test_anime_sections_in_registry_order():
    keys = [s.key for s in ns.sections_for("anime")]
    assert keys == [
        "remark",
        "personal_notes",
        "introduction",
        "advantages",
        "disadvantages",
        "double_edged",
        "public_reviews",
        "personal_reviews",
        "episode_comments",
        "highlights",
        "analysis",
        "cinematography",
        "foreshadowing",
        "symmetry",
        "speculation",
        "easter_eggs",
        "music_status",
        "op",
        "ed",
        "insert_songs",
        "ost",
        "op_ed_changes",
        "extended_episodes",
        "adaptation",
        "resources",
        "questions",
        "quotes",
        "memes",
    ]


def test_collection_gets_the_narrow_set():
    keys = [s.key for s in ns.sections_for("collection")]
    # Registry order, not the order the spec's prose happens to list them in:
    # `questions` sits after `resources` in NOTE_SECTIONS.
    assert keys == [
        "remark",
        "personal_notes",
        "introduction",
        "advantages",
        "disadvantages",
        "double_edged",
        "public_reviews",
        "personal_reviews",
        "analysis",
        "resources",
        "questions",
        "memes",
    ]


def test_franchise_is_series_minus_cinematography():
    series = {s.key for s in ns.sections_for("series")}
    franchise = {s.key for s in ns.sections_for("franchise")}
    assert series - franchise == {"cinematography"}


def test_episode_anchored_sections_never_reach_the_tiers():
    # The shape no longer identifies these - `questions` is episode_text too,
    # and its locator is a source, not an episode, so it belongs everywhere.
    # What marks a section as genuinely episode-anchored is demanding one.
    episode_keys = {s.key for s in ns.NOTE_SECTIONS if s.locator_required}
    for tier in ("series", "franchise", "collection"):
        assert not episode_keys & {s.key for s in ns.sections_for(tier)}


def test_quotes_stay_entry_only():
    assert ns.section_by_key("quotes").owners == tuple(
        o for o in ns.ENTRY_OWNERS if o not in ns.H_OWNERS
    )


def test_memes_span_every_owner():
    # Bar the gated types, which keep no 名言&梗.
    assert set(ns.section_by_key("memes").owners) == set(OWNER_TABLES) - set(
        ns.H_OWNERS
    )


def test_label_for_falls_back_to_default():
    sec = ns.section_by_key("highlight_episodes")
    assert ns.label_for(sec, "manga") == "神回"
    assert ns.label_for(sec, "tv-show") == "神回/神片段"


def test_locator_for_falls_back_to_default():
    sec = ns.section_by_key("highlight_episodes")
    assert ns.locator_for(sec, "manga") == "Chapter(s), e.g. ch 6"
    assert ns.locator_for(sec, "tv-show") == "Episode(s), e.g. ep 3"


def test_locator_for_is_none_without_one():
    assert ns.locator_for(ns.section_by_key("remark"), "anime") is None


def test_episode_anchored_text_links_offer_an_episode():
    """
    foreshadowing/symmetry/cinematography are frequently episode-anchored, so
    the text_links episode input must actually render for them.
    """
    for key in ("foreshadowing", "symmetry", "cinematography"):
        assert ns.section_by_key(key).locator_placeholder


def test_desc_required_is_per_owner():
    sec = ns.section_by_key("adaptation")
    assert "anime" in sec.desc_required
    assert "tv-show" not in sec.desc_required


def test_labels_use_ascii_solidus():
    for sec in ns.NOTE_SECTIONS:
        assert "／" not in sec.label
        for value in sec.labels.values():
            assert "／" not in value


REVIEW_LISTS = (
    "advantages",
    "disadvantages",
    "double_edged",
    "public_reviews",
    "introduction",
)


def test_every_review_list_but_personal_reviews_is_text_and_links():
    for key in REVIEW_LISTS:
        assert ns.section_by_key(key).shape == ns.SHAPE_TEXT_LINKS, key


def test_the_review_lists_are_every_reviews_section_but_personal_reviews():
    """The mirror: a section joining 評論 must be named above, or this fails."""
    in_reviews = {
        s.key
        for s in ns.NOTE_SECTIONS
        if s.group == "reviews" or "reviews" in s.groups_by_owner.values()
    }
    # 解析 Analysis and 彩蛋 Easter Eggs join 評論 for games only, and are
    # text_links already. 各集評論 is an episode and a comment, no links.
    assert in_reviews - {"analysis", "easter_eggs"} == set(REVIEW_LISTS) | {
        "personal_reviews",
        "episode_comments",
    }


def test_personal_reviews_stays_plain_text():
    assert ns.section_by_key("personal_reviews").shape == ns.SHAPE_TEXT


def test_episode_comments_is_an_episode_and_a_comment_with_no_links():
    # A comment on an episode carries a body and has to say which episode it
    # is about. It carries no links.
    sec = ns.section_by_key("episode_comments")
    assert sec.shape == ns.SHAPE_EPISODE_TEXT
    assert sec.locator_required
    assert not ns.takes_links(sec)
    assert ns.locator_for(sec, "anime") == "Episode, e.g. ep 1"
    # Manga and games are cut into chapters, so they reuse the section under
    # their own labels.
    assert ns.locator_for(sec, "manga") == "Chapter, e.g. ch 1"
    assert ns.locator_for(sec, "game") == "Chapter / Part, e.g. Ch 3"
    # Not h-game: its comments go in 評論&細節 Reviews & Details.
    assert sec.owners == ("anime", "tv-show", "cartoon", "manga", "game")


def test_unread_is_gone():
    # Unread was Resources with a different name: same shape, same owners, and
    # nothing in the row said which list it belonged to. Its rows moved to
    # `resources`, so the key must not come back.
    assert ns.section_by_key("unread") is None
    assert "unread" not in {s.key for s in ns.NOTE_SECTIONS}


# --- locator ----------------------------------------------------------------
# The field is not an episode: it may be a scene, a chapter, a timestamp or the
# source of a question. One free-text column, labelled and required per section.


def test_locator_for_labels_the_field_per_section_and_owner():
    assert (
        ns.locator_for(ns.section_by_key("episode_comments"), "anime")
        == "Episode, e.g. ep 1"
    )
    # Manga counts chapters, not episodes.
    assert (
        ns.locator_for(ns.section_by_key("highlight_episodes"), "manga")
        == "Chapter(s), e.g. ch 6"
    )
    # A section with no anchor at all offers no field.
    assert ns.locator_for(ns.section_by_key("advantages"), "anime") is None


def test_sections_that_are_meaningless_without_an_anchor_require_one():
    required = {s.key for s in ns.NOTE_SECTIONS if s.locator_required}
    assert required == {
        "episode_comments",
        "highlights",
        "highlight_episodes",
        "highlight_moments",
        "op_ed_changes",
        "extended_episodes",
    }


def test_locator_stays_optional_where_the_work_may_have_no_anchor():
    # These reach movies and the series/franchise tiers, where there is often
    # nothing to point at.
    for key in ("cinematography", "foreshadowing", "symmetry"):
        assert not ns.section_by_key(key).locator_required


def test_questions_records_where_the_question_came_from():
    # The locator here is not an episode at all - it is the source that
    # prompted the question. Same column, section-supplied label.
    sec = ns.section_by_key("questions")
    assert sec.shape == ns.SHAPE_EPISODE_TEXT
    assert ns.locator_for(sec, "anime") == "Source, e.g. ep 3"
    # Optional: plenty of questions arise from the work as a whole.
    assert not sec.locator_required
    # But a source with no question attached is nothing, so the body is not.
    assert sec.desc_required == sec.owners
    # An h-comic and a hentai keep no Questions.
    assert "h-comic" not in sec.owners and "hentai" not in sec.owners


def test_insert_songs_sits_directly_below_ed():
    # It replaced the music_track `insert` section, which sat there, and it is
    # read as the third theme-song list rather than as an afterthought.
    keys = [s.key for s in ns.NOTE_SECTIONS]
    assert keys[keys.index("ed") + 1] == "insert_songs"


def test_the_music_track_insert_section_is_gone():
    # Folded into insert_songs: one list, anchored to the episode. Revision
    # i1n2s3e4r5t6 deleted its rows.
    assert ns.section_by_key("insert") is None


def test_insert_songs_is_anime_only():
    assert ns.section_by_key("insert_songs").owners == ("anime",)


# --- scope -----------------------------------------------------------------
# catalog: one shared set of rows, admin-authored, read by everyone.
# personal: one set per user, read only by its author.
# Sections backed by their own table (quotes, memes) store no note row and so
# have no scope to declare.
PERSONAL_KEYS = {
    # 個人筆記, the personal half of 備註: 備註 is the catalogue's list, and
    # this is where each viewer keeps their own.
    "personal_notes",
    "episode_comments",
    "questions",
    "personal_reviews",
    # The six highlight sections: which episode or scene was the best is one
    # person's opinion of the work.
    "highlights",
    "highlight_episodes",
    "highlight_passages",
    "highlight_moments",
    "h_comic_highlights",
    "h_game_highlights",
    # 下周目目標: what I mean to do on my next run.
    "ng_goals",
    # The 待辦 buckets. Four sections rather than one with a kind, because
    # sort_index orders rows within one (owner, section) pair.
    "todo_now",
    "todo_next",
    "todo_later",
    "todo_maybe",
    # Save slots sit at the bottom of 待辦: which save is which is one
    # person's run, like the buckets above it.
    "saves",
}

CATALOG_KEYS = {
    # 備註: the catalogue's one block of prose per owner.
    "remark",
    "introduction",
    # The pros and cons: mixed, each row public or its writer's own.
    "advantages",
    "disadvantages",
    "double_edged",
    "music_status",
    "op",
    "ed",
    "insert_songs",
    "ost",
    "op_ed_changes",
    "extended_episodes",
    "adaptation",
    "resources",
    "public_reviews",
    "analysis",
    "cinematography",
    "craft",
    "foreshadowing",
    "symmetry",
    "speculation",
    "easter_eggs",
    # 攻略 Guides
    "beginner",
    "gameplay_systems",
    "controls",
    "trivia",
    "guide_notes",
    "team_composition",
    "story_list_main",
    "story_list_side",
    "story_list_character",
    "story_list_event",
    "builds_and_styles",
    "stats_and_points",
    "classes",
    "talents",
    "skills",
    "collectibles",
    "items",
    "consumables",
    "materials",
    "equipment",
    "weapons",
    "accessories",
    "characters_guide",
    "enemies",
    "game_terms",
    "player_terms",
    "endings",
    "mods_and_tools",
    "guide_resources",
    "geography",
    # 劇情列表&任務 Story & Quests
    "side_quests",
    # 世界觀 Worldbuilding
    "lore",
    "story_terms",
    "timeline",
    "mysteries",
    "story_other",
    # NG 多周目
    "ng_flow",
    "ng_carried_over",
    "ng_before_starting",
}


def test_scope_has_no_default():
    """
    The guard the whole scheme rests on. With a default, the next section added
    would inherit it silently - and if that default were `catalog`, one
    person's private note would be published to every user by omission.
    """
    field = {f.name: f for f in dataclasses.fields(ns.NoteSection)}["scope"]
    assert field.default is dataclasses.MISSING
    assert field.default_factory is dataclasses.MISSING


def test_every_stored_section_declares_a_real_scope():
    for sec in ns.NOTE_SECTIONS:
        if sec.shape in ns.STORED_SHAPES:
            assert sec.scope in (ns.SCOPE_CATALOG, ns.SCOPE_PERSONAL), (
                f"{sec.key} declares scope {sec.scope!r}"
            )


def test_external_sections_carry_no_scope():
    # quotes and memes are universal - shared, unfiltered, no per-user copies -
    # and are stored in their own tables, so a scope on them would mean nothing.
    external = [s for s in ns.NOTE_SECTIONS if s.shape == ns.SHAPE_EXTERNAL]
    assert {s.key for s in external} == {"quotes", "memes"}
    for sec in external:
        assert sec.scope is None


def test_the_personal_sections_are_exactly_these_sixteen():
    assert {s.key for s in ns.NOTE_SECTIONS if s.scope == ns.SCOPE_PERSONAL} == (
        PERSONAL_KEYS
    )
    assert ns.PERSONAL_SECTIONS == PERSONAL_KEYS


def test_the_catalog_sections_are_exactly_these():
    assert {s.key for s in ns.NOTE_SECTIONS if s.scope == ns.SCOPE_CATALOG} == (
        CATALOG_KEYS
    )
    assert ns.CATALOG_SECTIONS == CATALOG_KEYS


def test_the_two_scopes_partition_every_stored_section():
    stored = {s.key for s in ns.NOTE_SECTIONS if s.shape in ns.STORED_SHAPES}
    assert len(stored) == 77
    assert ns.PERSONAL_SECTIONS | ns.CATALOG_SECTIONS == stored
    assert not (ns.PERSONAL_SECTIONS & ns.CATALOG_SECTIONS)


def test_sections_by_scope_returns_registry_order():
    keys = [s.key for s in ns.sections_by_scope(ns.SCOPE_PERSONAL)]
    assert keys == [
        "personal_notes",
        "personal_reviews",
        "episode_comments",
        "highlights",
        "highlight_episodes",
        "highlight_passages",
        "highlight_moments",
        "h_comic_highlights",
        "h_game_highlights",
        # The last of NG 多周目, right before 待辦.
        "ng_goals",
        # The 待辦 run sits after `symmetry` and before the music group.
        "todo_now",
        "todo_next",
        "todo_later",
        "todo_maybe",
        "saves",
        "questions",
    ]


# --- mixed sections ----------------------------------------------------------
# A mixed section holds catalogue rows and each account's own personal rows
# together. The seventeen are the list in docs/systems/notes.md, "Mixed
# sections", by key.

MIXED = {
    "advantages",
    "disadvantages",
    "double_edged",
    "equipment",
    "weapons",
    "accessories",
    "items",
    "consumables",
    "materials",
    "collectibles",
    "enemies",
    "characters_guide",
    "geography",
    "builds_and_styles",
    "team_composition",
    "guide_resources",
    "resources",
}


def test_the_mixed_sections_are_exactly_these_seventeen():
    assert {s.key for s in ns.NOTE_SECTIONS if s.mixed} == MIXED
    assert ns.MIXED_SECTIONS == frozenset(MIXED)


def test_mixed_defaults_to_false():
    field = {f.name: f for f in dataclasses.fields(ns.NoteSection)}["mixed"]
    assert field.default is False


def test_every_mixed_section_is_catalogue_and_never_a_singleton():
    # A singleton's one row per owner has no room for a second kind, and the
    # unique indexes on `note` are per owner (remark) or per kind
    # (music_status), neither of which is one of these.
    for key in MIXED:
        sec = ns.section_by_key(key)
        assert sec.scope == ns.SCOPE_CATALOG, key
        assert not sec.singleton and not sec.one_per_kind, key


def test_mixed_is_refused_off_a_catalogue_section():
    for scope in (ns.SCOPE_PERSONAL, None):
        bad = ns.NoteSection(
            key="bad", shape=ns.SHAPE_TEXT, label="Bad", owners=("anime",),
            scope=scope, mixed=True,
        )
        try:
            ns._check_mixed(bad)
        except ValueError:
            continue
        raise AssertionError(f"mixed on scope {scope!r} was accepted")
    # The mirror: the same section on the catalogue passes.
    ns._check_mixed(
        ns.NoteSection(
            key="ok", shape=ns.SHAPE_TEXT, label="Ok", owners=("anime",),
            scope=ns.SCOPE_CATALOG, mixed=True,
        )
    )


def test_a_mixed_singleton_is_refused():
    bad = ns.NoteSection(
        key="bad", shape=ns.SHAPE_TEXT, label="Bad", owners=("anime",),
        scope=ns.SCOPE_CATALOG, mixed=True, singleton=True,
    )
    try:
        ns._check_mixed(bad)
    except ValueError:
        return
    raise AssertionError("a mixed singleton was accepted")


def test_the_sections_listing_carries_mixed():
    from app.schemas.note import sections_out

    out = {s.key: s for s in sections_out("game")}
    assert out["items"].mixed is True
    assert out["skills"].mixed is False
    assert {s.key: s for s in sections_out("anime")}["resources"].mixed is True


# --- kind choice -------------------------------------------------------------
# A mixed section whose catalogue writer picks each row's kind.


def test_only_the_three_pros_and_cons_sections_take_a_kind_choice():
    assert {s.key for s in ns.NOTE_SECTIONS if s.kind_choice} == {
        "advantages",
        "disadvantages",
        "double_edged",
    }


def test_a_kind_choice_is_refused_off_a_mixed_section():
    section = dataclasses.replace(ns.section_by_key("remark"), kind_choice=True)
    with pytest.raises(ValueError, match="kind choice but is not mixed"):
        ns._check_mixed(section)
