"""
The pure halves of the h-game rules: the vocabularies, the multi-choice
lists, the registrations that must name h-game wherever they name game, and
the notes registry. No database.
"""

import pytest

from app.services.domain import h_game
from app.services.domain.fixed_choices import (
    ENTRY_CHOICES,
    FixedChoiceError,
    check_changed,
)
from app.services.domain.hierarchy import FRANCHISE_TYPE_FOR, entry_family
from app.services.rbac.gated_types import REQUIRED_LABEL_FOR_TYPE
from app.utils import note_sections as ns
from app.utils.choice_values import clean_choice_list
from app.utils.constants import (
    FRANCHISE_FAMILY_FOR_TYPE,
    FRANCHISE_TYPES,
    H_GAME_ART_STYLES,
    H_GAME_AUDIO_AVAILABILITY,
    H_GAME_H_ART_STYLES,
    H_GAME_H_PRESENTATIONS,
    H_GAME_LANGUAGE_AVAILABILITY,
    H_GAME_PLATFORMS,
    H_GAME_PLAYSTYLES,
    FranchiseType,
)
from app.utils.credit_roles import CREDIT_ROLES, TAG_FIELDS, credit_roles_for, tag_fields_for


def test_the_vocabularies():
    assert H_GAME_PLAYSTYLES == ("ADV", "VN", "RPG", "SLG", "ACT", "Other")
    assert H_GAME_LANGUAGE_AVAILABILITY == ("官方中文", "非官方中文", "中文補丁", "無中文")
    assert H_GAME_AUDIO_AVAILABILITY == ("一般對話", "H場景")
    assert H_GAME_H_PRESENTATIONS == (
        "靜態",
        "動態",
        "間接互動",
        "直接互動",
        "null",
        "unknown",
    )
    assert H_GAME_H_ART_STYLES == (
        "2D",
        "Live2D",
        "2.5D",
        "3D模型",
        "Pixel",
        "Live-action-like",
        "Live-action",
        "null",
        "unknown",
    )
    assert H_GAME_PLATFORMS == ("Steam", "DLsite", "Nintendo", "Other")
    assert H_GAME_ART_STYLES == (
        "2D",
        "2.5D",
        "3D",
        "Pixel",
        "Live2D",
        "Live-action-like",
        "Live-action",
    )


def test_the_franchise_type_shares_the_restricted_family():
    assert FranchiseType.H_GAME.value == "H-Game"
    assert "H-Game" in FRANCHISE_TYPES
    assert FRANCHISE_TYPE_FOR["h-game"] == FranchiseType.H_GAME
    assert FRANCHISE_FAMILY_FOR_TYPE["H-Game"] == "restricted"
    assert entry_family("h-game") == "restricted"
    assert entry_family("h-comic") == entry_family("h-game") == entry_family("hentai")
    assert entry_family("game") != entry_family("h-game")


def test_the_label_is_pinned_to_the_registry():
    assert REQUIRED_LABEL_FOR_TYPE[h_game.MEDIA_TYPE] == h_game.LABEL_KEY


def _tidy(value, allowed):
    return clean_choice_list(value, allowed, "field")


def test_a_list_is_kept_in_vocabulary_order_once():
    assert _tidy(["Other", "Steam", "Other"], H_GAME_PLATFORMS) == ["Steam", "Other"]
    assert _tidy(["直接互動", "靜態"], H_GAME_H_PRESENTATIONS) == ["靜態", "直接互動"]
    # A value off the list is kept, after the listed ones: whether it may be
    # saved is the shared fixed-choice check's question.
    assert _tidy(["unknown", "動態"], H_GAME_H_PRESENTATIONS) == ["動態", "unknown"]
    assert _tidy(["3D模型", "Live2D"], H_GAME_H_ART_STYLES) == ["Live2D", "3D模型"]
    assert _tidy(["H場景", "一般對話"], H_GAME_AUDIO_AVAILABILITY) == ["一般對話", "H場景"]
    assert _tidy(["Live-action", "2D", "2D"], H_GAME_ART_STYLES) == ["2D", "Live-action"]


def test_none_and_empty_are_different_answers():
    assert _tidy(None, H_GAME_AUDIO_AVAILABILITY) is None
    assert _tidy([], H_GAME_AUDIO_AVAILABILITY) == []


@pytest.mark.parametrize("value", ["Steam", [1], {"Steam": True}])
def test_a_malformed_list_is_refused(value):
    with pytest.raises(ValueError):
        _tidy(value, H_GAME_PLATFORMS)


def test_a_value_off_its_list_is_refused_only_when_the_save_adds_it():
    lists = ENTRY_CHOICES[h_game.MEDIA_TYPE]
    check_changed(lists, {"playstyle": "ADV", "platform": ["Steam"]})
    check_changed(lists, {"playstyle": None})
    with pytest.raises(FixedChoiceError):
        check_changed(lists, {"playstyle": "FPS"})
    with pytest.raises(FixedChoiceError):
        check_changed(lists, {"language_availability": "English"})
    with pytest.raises(FixedChoiceError):
        check_changed(lists, {"platform": ["Xbox"]})
    # The mirror: Xbox already stored and kept, DLsite added, passes.
    check_changed(
        lists, {"platform": ["Steam", "Xbox", "DLsite"]}, stored=lambda _k: ["Xbox"]
    )


def test_the_sheet_form_drops_rather_than_raises():
    assert h_game.lenient_choice_list("Steam, Xbox", H_GAME_PLATFORMS, "platform") == ["Steam"]
    assert h_game.lenient_choice_list(["DLsite", "Steam"], H_GAME_PLATFORMS, "platform") == [
        "Steam",
        "DLsite",
    ]
    assert h_game.lenient_choice_list({"x": 1}, H_GAME_PLATFORMS, "platform") is None


def test_credits_and_tags():
    assert [r.key for r in credit_roles_for("h-game")] == ["studio"]
    assert {f.key for f in tag_fields_for("h-game")} == {
        "h_game_genre",
        "h_game_theme",
        "h_genre_plot",
        "h_genre_appearance",
        "h_genre_relation",
    }
    assert "h-game" in CREDIT_ROLES["studio"].media_types
    assert "h-game" not in TAG_FIELDS["game_platform"].media_types
    assert "h-game" not in TAG_FIELDS["game_genre"].media_types
    assert "h-game" not in TAG_FIELDS["game_theme"].media_types


# ---------------------------------------------------------------------------
# Notes
# ---------------------------------------------------------------------------


# What an h-game does NOT take of game's notes. Everything else reaches it.
GAME_ONLY_SECTIONS = {
    # 評論: an h-game is not reviewed part by part.
    "episode_comments",
    # Its highlights are h_game_highlights.
    "highlight_moments",
    # 攻略 and 圖鑑.
    "beginner",
    "trivia",
    "player_terms",
    # 世界觀, whole.
    "lore",
    "story_terms",
    "timeline",
    "mysteries",
    "story_other",
    # 名言&梗, whole.
    "quotes",
    "memes",
    # 彩蛋 reaches the unrestricted types only.
    "easter_eggs",
}


def test_h_game_takes_game_notes_less_the_game_only_sections():
    game = {s.key for s in ns.sections_for("game")}
    h = {s.key for s in ns.sections_for("h-game")}
    assert game - h == GAME_ONLY_SECTIONS
    assert h - game == {"h_game_highlights"}


def test_the_per_owner_game_overrides_carry_over():
    for section in ns.NOTE_SECTIONS:
        if "game" not in section.owners or "h-game" not in section.owners:
            continue
        assert ns.label_for(section, "h-game") == ns.label_for(section, "game"), section.key
        assert ns.locator_for(section, "h-game") == ns.locator_for(section, "game"), section.key
        # An h-game has no prose 劇情 and no 世界觀, so those two differ.
        if not section.key.startswith("story_list_") and section.key != "geography":
            assert ns.group_for(section, "h-game") == ns.group_for(section, "game"), section.key
        assert ns.kinds_for(section, "h-game") == ns.kinds_for(section, "game"), section.key


def test_the_highlights_section():
    section = ns.section_by_key("h_game_highlights")
    assert section.owners == ("h-game",)
    assert section.group_by == "female_characters"
    assert section.owner_where == {}
    locator = next(f for f in section.fields if f.column == "locator")
    assert locator.label == "Route / Scene"
    assert [(f.key, f.type, f.column) for f in section.fields] == [
        ("female_characters", ns.FIELD_NAMES, None),
        ("male_characters", ns.FIELD_NAMES, None),
        ("route_scene", ns.FIELD_TEXT, "locator"),
        # Where the h-comic has a location.
        ("audio", ns.FIELD_SELECT, None),
        ("h_presentation", ns.FIELD_SELECT, None),
        ("art_style", ns.FIELD_SELECT, None),
        ("label", ns.FIELD_TEXT, "kind"),
        ("usefulness", ns.FIELD_SELECT, "status"),
        ("description", ns.FIELD_TEXTAREA, "content"),
    ]


def test_the_highlight_scene_fields_offer_the_entry_columns_options():
    """Audio, H 演出形式 and art style mean what the h_game columns mean."""
    section = ns.section_by_key("h_game_highlights")
    assert ns.field_by_key(section, "audio").options == H_GAME_AUDIO_AVAILABILITY
    assert (
        ns.field_by_key(section, "h_presentation").options == H_GAME_H_PRESENTATIONS
    )
    assert ns.field_by_key(section, "art_style").options == H_GAME_ART_STYLES
    assert ns.field_by_key(section, "location") is None
