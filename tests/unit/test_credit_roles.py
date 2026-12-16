"""Unit tests for the credit role / tag field vocabulary.

Four tests from the previous version are deleted rather than adapted, because
they assert the two-vocabulary design this change removes:
  test_studio_role_implies_no_person_role      (person_role field is gone)
  test_person_roles_all_come_from_credit_roles (PERSON_ROLES derives from target)
  test_two_manga_author_credits_share_one_person_role  (the keys are gone)
  test_director_scope_follows_media_type       (director_scope_for is gone)
"""

import pytest

from app.utils import credit_roles as cr
from app.utils.media_resolver import MEDIA_TYPE_KEYS

# Every (media_type, role) pair that has ever had a legacy sheet header, and
# the header it must keep producing. Written out rather than derived from
# LEGACY_SHEET_COLUMN so that a wrong edit to that dict cannot make this test
# agree with it.
EXPECTED_HEADERS = {
    ("anime", "studio"): "studio",
    ("anime", "director"): "director",
    ("anime", "producer"): "producer",
    ("anime", "composer"): "music",
    # The publisher credit took over the header the retired publisher_tw tag
    # used, on every type that had one - see the migration's Task 6.
    ("anime", "publisher"): "distributor_tw",
    ("anime", "genre_main"): "genre_main",
    ("anime", "genre_sub"): "genre_sub",
    ("anime-movie", "studio"): "studio",
    ("anime-movie", "director"): "director",
    ("anime-movie", "publisher"): "distributor_tw",
    ("movie", "director"): "director",
    ("tv-show", "source_official"): "source_official",
    ("cartoon", "source_official"): "source_official",
    ("manga", "author"): "author_plot",
    ("manga", "illustrator"): "author_draw",
    ("manga", "publisher"): "publisher_tw",
    ("book", "author"): "author",
    ("book", "illustrator"): "illustrator",
    ("book", "publisher"): "publisher_tw",
    ("comic", "author"): "writer",
    ("comic", "illustrator"): "artist",
    ("comic", "publisher"): "publisher",
    ("comic", "comic_imprint"): "imprint",
    ("comic", "comic_continuity"): "continuity",
    ("comic", "comic_era"): "era",
    ("comic", "comic_event"): "events",
}


# ---------------------------------------------------------------------------
# The collapsed vocabulary
# ---------------------------------------------------------------------------


def test_the_vocabulary_is_ten_entries():
    assert set(cr.CREDIT_ROLES) == {
        "studio",
        "publisher",
        "director",
        "producer",
        "composer",
        "author",
        "illustrator",
        "club",
        "seiyuu",
        "cosplayer",
    }


def test_person_roles_are_every_role_targeting_a_person():
    assert set(cr.PERSON_ROLES) == {
        "director",
        "producer",
        "composer",
        "author",
        "illustrator",
        "club",
        "seiyuu",
        "cosplayer",
    }
    assert "studio" not in cr.PERSON_ROLES


def test_every_credit_role_targets_person_studio_or_publisher():
    for role in cr.CREDIT_ROLES.values():
        assert role.target in ("person", "studio", "publisher"), role.key


def test_no_retired_key_survives():
    """The six collapsed keys must be gone, not merely unused."""
    for retired in (
        "manga_author_plot",
        "manga_author_draw",
        "book_author",
        "book_illustrator",
        "comic_writer",
        "comic_artist",
    ):
        assert retired not in cr.CREDIT_ROLES


def test_the_derived_scope_helpers_are_gone():
    """
    director_scope_for and its companions encoded the anime/non_anime split.
    The scope IS the media type now, so a surviving helper would be a second
    source of truth.
    """
    for gone in (
        "director_scope_for",
        "SCOPED_PERSON_ROLES",
        "DIRECTOR_ANIME_MEDIA_TYPES",
    ):
        assert not hasattr(cr, gone), gone


def test_credit_role_has_no_person_role_field():
    assert not hasattr(cr.CREDIT_ROLES["studio"], "person_role")


# ---------------------------------------------------------------------------
# Labels derived from (role, media_type)
# ---------------------------------------------------------------------------


def test_derived_labels():
    assert cr.credit_label("author", "manga") == "原作"
    assert cr.credit_label("illustrator", "manga") == "作畫"
    assert cr.credit_label("author", "book") == "Author"
    assert cr.credit_label("illustrator", "book") == "Illustrator"
    assert cr.credit_label("author", "comic") == "Writer"
    assert cr.credit_label("illustrator", "comic") == "Artist"


def test_h_comic_labels():
    """An h-comic's artist reads 繪師; its author and club keep the role label."""
    assert cr.credit_label("illustrator", "h-comic") == "繪師"
    assert cr.credit_label("author", "h-comic") == "Author"
    assert cr.credit_label("club", "h-comic") == "Club"


def test_hentai_author_reads_author_as_h_comic_does():
    """One person writes the h-comic and is credited on the hentai adapting
    it, under the same word on both."""
    assert cr.credit_label("author", "hentai") == "Author"
    assert cr.sheet_column_for("hentai", "author") == "author"


def test_club_is_a_person_role_scoped_to_h_comic_alone():
    club = cr.CREDIT_ROLES["club"]
    assert club.target == "person"
    assert club.media_types == ("h-comic",)
    assert club.credited_via == "media_credit"


def test_h_comic_tag_fields():
    keys = {f.key for f in cr.tag_fields_for("h-comic")}
    assert keys == {
        "original_source",
        "h_genre_plot",
        "h_genre_appearance",
        "h_genre_relation",
    }
    # Shared by the gated types, h-comic, h-game and hentai.
    for key in ("h_genre_plot", "h_genre_appearance", "h_genre_relation"):
        assert cr.TAG_FIELDS[key].media_types == ("h-comic", "h-game", "hentai")


def test_hentai_credits_and_tags():
    """Anime's studio and director, h-comic's author, and the three shared H
    Genre fields."""
    assert {r.key for r in cr.credit_roles_for("hentai")} == {
        "studio",
        "director",
        "author",
    }
    assert {f.key for f in cr.tag_fields_for("hentai")} == {
        "h_genre_plot",
        "h_genre_appearance",
        "h_genre_relation",
    }


def test_h_game_credits_and_tag_fields():
    assert [r.key for r in cr.credit_roles_for("h-game")] == ["studio"]
    assert cr.CREDIT_ROLES["studio"].media_types == (
        "anime", "anime-movie", "game", "h-game", "hentai"
    )
    assert {f.key for f in cr.tag_fields_for("h-game")} == {
        "h_game_genre",
        "h_game_theme",
        "h_genre_plot",
        "h_genre_appearance",
        "h_genre_relation",
    }
    # Gated and ungated vocabularies are separate: game's genre and theme
    # serve game alone, h-game's are their own gated categories.
    for key in ("game_genre", "game_theme"):
        assert cr.TAG_FIELDS[key].media_types == ("game",)
    assert cr.TAG_FIELDS["h_game_genre"].category == "H Game Genre"
    assert cr.TAG_FIELDS["h_game_theme"].category == "H Game Theme"
    for key in ("h_game_genre", "h_game_theme"):
        assert cr.TAG_FIELDS[key].media_types == ("h-game",)
    # The sheet header and the API attribute are the key; Pull also reads
    # an older sheet's game_genre and game_theme headers on the H-Game tab.
    assert cr.sheet_column_for("h-game", "h_game_genre") == "h_game_genre"
    assert cr.sheet_column_for("h-game", "h_game_theme") == "h_game_theme"
    assert cr.older_sheet_headers("h-game", "h_game_genre") == ("game_genre",)
    assert cr.older_sheet_headers("h-game", "h_game_theme") == ("game_theme",)
    # The mirror: game's own fields have no older header.
    assert cr.sheet_column_for("game", "game_genre") == "game_genre"
    assert cr.older_sheet_headers("game", "game_genre") == ()
    for key in ("game_mode", "combat_mode", "game_platform"):
        assert cr.TAG_FIELDS[key].media_types == ("game",)
    exclusive = cr.TAG_FIELDS["exclusive_platform"]
    assert exclusive.media_types == ("game",)
    assert exclusive.category == "Exclusive Platform"
    assert exclusive.label == "Exclusive Source"


def test_unoverridden_labels_fall_back_to_the_role_label():
    assert cr.credit_label("director", "movie") == "Director"
    assert cr.credit_label("director", "anime") == "Director"
    assert cr.credit_label("composer", "anime") == "Music / Composer"
    assert cr.credit_label("studio", "anime") == "Studio"


def test_every_role_has_a_label_on_every_media_type_it_serves():
    for role in cr.CREDIT_ROLES.values():
        for media_type in role.media_types:
            assert cr.credit_label(role.key, media_type)


def test_manga_illustrator_uses_the_traditional_form():
    """
    作畫, not the Japanese 作画 the pre-collapse label carried. Matches the
    site's other Traditional Chinese labels.
    """
    assert cr.credit_label("illustrator", "manga") == "作畫"
    assert "作画" not in cr.credit_label("illustrator", "manga")


# ---------------------------------------------------------------------------
# Scopes
# ---------------------------------------------------------------------------


def test_legal_scopes_are_the_credited_types_then_the_extra_ones():
    assert cr.legal_scopes("director") == (
        "anime", "anime-movie", "movie", "game", "hentai", "tv-show", "cartoon",
    )
    assert cr.legal_scopes("producer") == (
        "anime", "anime-movie", "movie", "tv-show", "cartoon",
    )
    assert cr.legal_scopes("composer") == (
        "anime", "game", "anime-movie", "movie", "tv-show", "cartoon",
    )
    assert cr.legal_scopes("author") == ("manga", "book", "comic", "h-comic", "hentai")
    assert cr.legal_scopes("illustrator") == ("manga", "book", "comic", "h-comic")
    assert cr.legal_scopes("club") == ("h-comic",)


@pytest.mark.parametrize("media_type", ["movie", "tv-show", "cartoon"])
def test_an_extra_scope_gives_the_entry_type_no_credit_field(media_type):
    """
    composer's movie scope files a person; it must not give movie entries a
    composer field, nor their sheet tab a composer column.
    """
    keys = {r.key for r in cr.credit_roles_for(media_type)}
    assert "composer" not in keys
    assert "producer" not in keys
    if media_type != "movie":
        assert "director" not in keys


def test_cosplayer_is_a_person_role_credited_on_no_media_type():
    """
    A person may be filed as a cosplayer, held with no scope; no entry type
    carries the credit, so no form field and no sheet column exists for it.
    """
    cosplayer = cr.CREDIT_ROLES["cosplayer"]
    assert cosplayer.target == "person"
    assert cosplayer.label == "Cosplayer"
    assert cosplayer.media_types == ()
    assert cosplayer.extra_scopes == ()
    assert cr.legal_scopes("cosplayer") == ()
    assert not cosplayer.scope_required


@pytest.mark.parametrize("media_type", MEDIA_TYPE_KEYS)
def test_no_entry_type_offers_a_cosplayer_credit(media_type):
    assert "cosplayer" not in {r.key for r in cr.credit_roles_for(media_type)}


def test_a_role_with_no_scopes_is_hidden_from_nobody():
    """
    hidden_person_roles hides a role whose every scope is hidden; an empty
    scope list must not count as "every scope hidden". The non-empty hidden
    set is what makes this bite: with nothing hidden, nothing could be.
    """
    from app.services.rbac.gated_types import gated_types, hidden_person_roles

    hidden = frozenset(gated_types())
    assert hidden
    gone = hidden_person_roles(hidden)
    assert "club" in gone
    assert "cosplayer" not in gone


def test_only_club_needs_a_scope():
    """club's one scope is a gated type; an unscoped club would hide from nobody."""
    assert [k for k in cr.PERSON_ROLES if cr.CREDIT_ROLES[k].scope_required] == ["club"]


def test_manga_shows_author_and_illustrator_as_one_group():
    assert cr.COMBINED_CREDIT_GROUPS["manga"] == (("author", "illustrator"), "原作&作畫")


def test_publisher_is_offered_on_six_media_types():
    from app.utils.credit_roles import legal_scopes

    assert set(legal_scopes("publisher")) == {
        "anime", "anime-movie", "manga", "book", "comic", "game",
    }


def test_every_media_type_labels_its_publisher_row_in_chinese():
    from app.utils.credit_roles import credit_label

    assert credit_label("publisher", "anime") == "台灣代理商"
    assert credit_label("publisher", "anime-movie") == "台灣代理商"
    assert credit_label("publisher", "manga") == "台灣出版社"
    assert credit_label("publisher", "book") == "台灣出版社"
    assert credit_label("publisher", "comic") == "出版商"
    assert credit_label("publisher", "game") == "發行商"


def test_the_concept_name_never_reaches_a_label():
    """ "Publisher / Distributor" names the concept in code, never a reader."""
    from app.utils.credit_roles import _LABEL_OVERRIDES, CREDIT_ROLES

    labels = [r.label for r in CREDIT_ROLES.values()] + list(
        _LABEL_OVERRIDES.values()
    )
    assert not any("/" in label and "Distributor" in label for label in labels)


def test_every_media_type_named_by_a_role_is_a_known_key():
    for role in cr.CREDIT_ROLES.values():
        for mt in role.media_types:
            assert mt in MEDIA_TYPE_KEYS, f"{role.key}: {mt}"
    for field in cr.TAG_FIELDS.values():
        for mt in field.media_types:
            assert mt in MEDIA_TYPE_KEYS, f"{field.key}: {mt}"


def test_director_credit_covers_five_media_types():
    # A game has a director in the same sense a film does, and a hentai in
    # the same sense an anime does.
    assert set(cr.CREDIT_ROLES["director"].media_types) == {
        "anime",
        "anime-movie",
        "movie",
        "game",
        "hentai",
    }


def test_no_media_type_uses_a_collapsed_role_twice():
    """
    The collapse is only safe because manga's 原作/作畫 land on DIFFERENT
    roles. If a media type ever used one role for two credits,
    uq_media_credit_row would start rejecting legitimate rows - a manga
    written and drawn by one person, for instance.
    """
    for media_type in MEDIA_TYPE_KEYS:
        keys = [r.key for r in cr.credit_roles_for(media_type)]
        assert len(keys) == len(set(keys)), media_type


# ---------------------------------------------------------------------------
# The sheet headers - the quiet regression this collapse most easily causes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("pair,header", sorted(EXPECTED_HEADERS.items()))
def test_sheet_headers_survive_the_role_collapse(pair, header):
    media_type, key = pair
    assert cr.sheet_column_for(media_type, key) == header


def test_no_legacy_header_entry_names_a_dead_role():
    """
    A LEGACY_SHEET_COLUMN key that no live role or tag field claims is a
    header that will never be produced - the silent half of a bad rename.
    """
    live = set(cr.CREDIT_ROLE_KEYS) | set(cr.TAG_FIELD_KEYS)
    for _media_type, key in cr.LEGACY_SHEET_COLUMN:
        assert key in live, key


def test_a_pair_with_no_legacy_header_falls_back_to_its_own_key():
    assert cr.sheet_column_for("movie", "source_official") == "source_official"


# ---------------------------------------------------------------------------
# Tag fields - unchanged by this work, kept as the standing guard
# ---------------------------------------------------------------------------


def test_credit_roles_for_anime():
    """`publisher` joined the four when the role widened past games."""
    keys = {r.key for r in cr.credit_roles_for("anime")}
    assert keys == {"studio", "publisher", "director", "producer", "composer"}


def test_credit_roles_for_manga_are_two_people_and_a_publisher():
    """
    Was test_credit_roles_for_manga_are_the_two_person_roles. A manga's
    publisher is an entity credit now, not the publisher_tw vocabulary.
    """
    keys = {r.key for r in cr.credit_roles_for("manga")}
    assert keys == {"author", "illustrator", "publisher"}


def test_tag_fields_for_comic():
    """
    Four, not six: publisher_tw and comic_publisher are `publisher` entity
    credits now. Imprint, continuity, era and event stay vocabularies - an
    imprint is arguably a sub-entity of a publisher, which the flat publisher
    table cannot express, and that is a separate design.
    """
    keys = {f.key for f in cr.tag_fields_for("comic")}
    assert keys == {
        "comic_imprint",
        "comic_continuity",
        "comic_era",
        "comic_event",
        "genre_main",
        "genre_sub",
        "label",
    }


# The eight mainstream types that carry Genre Main, Genre Sub and Label. Game
# is the ninth ungated type and is absent on purpose: it has its own Game
# Genre vocabulary and carries only Label.
GENRE_AND_LABEL_TYPES = (
    "anime",
    "anime-movie",
    "movie",
    "tv-show",
    "cartoon",
    "manga",
    "book",
    "comic",
)
GENRE_AND_LABEL_FIELDS = ("genre_main", "genre_sub", "label")


@pytest.mark.parametrize("media_type", GENRE_AND_LABEL_TYPES)
def test_every_mainstream_type_carries_genre_and_label(media_type):
    keys = {f.key for f in cr.tag_fields_for(media_type)}
    assert set(GENRE_AND_LABEL_FIELDS) <= keys


def test_game_carries_label_but_neither_genre_field():
    keys = {f.key for f in cr.tag_fields_for("game")}
    assert "label" in keys
    assert "genre_main" not in keys
    assert "genre_sub" not in keys


@pytest.mark.parametrize("media_type", ("h-comic", "h-game", "hentai"))
def test_no_gated_type_carries_genre_or_label(media_type):
    keys = {f.key for f in cr.tag_fields_for(media_type)}
    assert keys.isdisjoint(GENRE_AND_LABEL_FIELDS)


@pytest.mark.parametrize("media_type", GENRE_AND_LABEL_TYPES[1:])
@pytest.mark.parametrize("key", GENRE_AND_LABEL_FIELDS)
def test_a_new_genre_or_label_column_is_headed_by_its_own_key(media_type, key):
    """No legacy column ever held these on the seven types past anime."""
    assert cr.sheet_column_for(media_type, key) == key


# ---------------------------------------------------------------------------
# seiyuu and the credited_via axis
# ---------------------------------------------------------------------------


def test_seiyuu_is_a_person_role_scoped_to_the_voiced_types():
    assert "seiyuu" in cr.PERSON_ROLES
    assert cr.CREDIT_ROLES["seiyuu"].target == "person"
    assert cr.legal_scopes("seiyuu") == ("anime", "anime-movie", "hentai", "game")


def test_seiyuu_credits_are_not_stored_in_media_credit():
    """
    Decision A: the cast list has exactly one home, character_casting. If
    credit_roles_for() started returning seiyuu, /api/credits would ask for
    media_credit rows that never exist and the entry forms would grow a
    phantom Seiyuu dropdown.
    """
    assert cr.CREDIT_ROLES["seiyuu"].credited_via == "character_casting"
    for media_type in ("anime", "anime-movie"):
        assert "seiyuu" not in {r.key for r in cr.credit_roles_for(media_type)}


def test_every_other_role_still_stores_credits_in_media_credit():
    for key, role in cr.CREDIT_ROLES.items():
        if key != "seiyuu":
            assert role.credited_via == "media_credit"


def test_director_is_still_returned_for_anime():
    """Guards the credit_roles_for() filter against over-filtering."""
    assert "director" in {r.key for r in cr.credit_roles_for("anime")}
    assert "studio" in {r.key for r in cr.credit_roles_for("anime")}


def test_every_person_role_has_an_admin_sub_tab():
    """
    PERSON_SUB_TABS in frontend/src/components/forms/PersonSubTabBar.jsx is a
    hand-maintained list, and it drives four surfaces at once: the Person
    Add / Modify / Delete sub-tabs and the /library/person type filter.

    Nothing failed when it fell out of step, so `seiyuu` shipped without a
    sub-tab and could not be picked in the admin forms at all - the role
    existed, but there was no way to reach it. This test is the missing alarm:
    add a person role in Python and the frontend list has to follow.
    """
    from pathlib import Path

    from app.utils.credit_roles import PERSON_ROLES

    source = Path("frontend/src/components/forms/PersonSubTabBar.jsx").read_text(
        encoding="utf-8"
    )
    missing = [role for role in PERSON_ROLES if f'key: "{role}"' not in source]
    assert not missing, (
        "These person roles have no sub-tab in PersonSubTabBar.jsx, so they "
        f"cannot be chosen in the admin forms: {', '.join(missing)}"
    )


def test_person_role_fallback_matches_python():
    """
    PERSON_ROLES in frontend/src/config/fieldOptions.js is the pre-fetch
    fallback for GET /api/constants' person_role list.

    A wrong fallback is invisible in normal use - the API overwrites it in
    place a moment later - so this one sat holding the PRE-COLLAPSE keys
    (manga_author, book_author, book_illustrator, comic_writer,
    comic_artist) long after the 2026-09-04 collapse deleted them, and was
    missing seiyuu as well. Its own comment warned that a hand-written copy
    with nothing enforcing the match is the pattern to avoid; nothing was
    enforcing the match. This is that enforcement.
    """
    import re
    from pathlib import Path

    from app.utils.credit_roles import PERSON_ROLES

    source = Path("frontend/src/config/fieldOptions.js").read_text(encoding="utf-8")
    block = re.search(
        r"export const PERSON_ROLES = \[(.*?)\];", source, re.DOTALL
    )
    assert block, "PERSON_ROLES literal not found in fieldOptions.js"
    listed = re.findall(r'"([^"]+)"', block.group(1))
    assert listed == list(PERSON_ROLES), (
        "fieldOptions.js PERSON_ROLES has drifted from app/utils/credit_roles.py: "
        f"frontend has {listed}, Python has {list(PERSON_ROLES)}"
    )


# ---------------------------------------------------------------------------
# The retired publisher vocabularies (Task 6 of the publisher entity migration)
# ---------------------------------------------------------------------------


def test_the_retired_vocabularies_are_gone():
    """
    publisher_tw and comic_publisher are `publisher` credits now, so neither
    tag field nor either system_option category survives.
    """
    assert "publisher_tw" not in cr.TAG_FIELD_KEYS
    assert "comic_publisher" not in cr.TAG_FIELD_KEYS
    assert "Publisher / Distributor TW" not in cr.OPTION_CATEGORIES
    assert "Comic Publisher" not in cr.OPTION_CATEGORIES


def test_each_type_keeps_the_sheet_header_it_has_always_used():
    """
    The whole point of the LEGACY_SHEET_COLUMN rewiring: the value moved from
    media_tag to media_credit, the header did not move at all.
    """
    assert cr.sheet_column_for("anime", "publisher") == "distributor_tw"
    assert cr.sheet_column_for("anime-movie", "publisher") == "distributor_tw"
    assert cr.sheet_column_for("manga", "publisher") == "publisher_tw"
    assert cr.sheet_column_for("book", "publisher") == "publisher_tw"
    assert cr.sheet_column_for("comic", "publisher") == "publisher"
    assert cr.sheet_column_for("game", "publisher") == "publisher"


@pytest.mark.parametrize("media_type", sorted(MEDIA_TYPE_KEYS))
def test_no_media_type_emits_a_sheet_header_twice(media_type):
    """
    A duplicated header is how a Backup -> Pull blanks a live column: restore
    matches by header NAME, so two columns of the same name make the second
    shadow the first. The coexistence window between Task 4 and Task 6 had
    exactly this on the Comic tab; closing it is what Task 6 is for.
    """
    from app.services.domain.credits import sheet_link_headers

    headers = sheet_link_headers(media_type)
    assert len(headers) == len(set(headers)), headers


def test_every_common_option_category_has_a_dedicated_scope():
    from app.utils.credit_roles import COMMON_OPTION_CATEGORIES, COMMON_OPTION_SCOPES

    assert tuple(COMMON_OPTION_SCOPES) == COMMON_OPTION_CATEGORIES


def test_a_note_category_is_scoped_to_the_owners_of_the_sections_naming_it():
    from app.utils.credit_roles import COMMON_OPTION_SCOPES
    from app.utils.note_sections import NOTE_SECTIONS

    readers = {
        owner
        for s in NOTE_SECTIONS
        if "Song Type" in (s.kind_category, s.link_text_category)
        for owner in s.owners
    }
    assert set(COMMON_OPTION_SCOPES["Song Type"]) == readers == {"anime"}
    assert COMMON_OPTION_SCOPES["Character Group"] == ("game", "h-game")


def test_guide_source_is_a_common_option_of_the_two_game_types():
    assert "Guide Source" in cr.COMMON_OPTION_CATEGORIES
    assert "Guide Source" in cr.OPTION_CATEGORIES
    assert cr.COMMON_OPTION_SCOPES["Guide Source"] == ("game", "h-game")


def test_the_needs_work_note_and_country_categories_are_unscoped():
    from app.utils.credit_roles import (
        COMMON_OPTION_SCOPES,
        COUNTRY_CATEGORY,
        NEEDS_WORK_NOTE_CATEGORY,
    )

    assert COMMON_OPTION_SCOPES[NEEDS_WORK_NOTE_CATEGORY] == ()
    assert COMMON_OPTION_SCOPES[COUNTRY_CATEGORY] == ()


# ---------------------------------------------------------------------------
# The Tags sub-tab and the filter-only vocabularies
# ---------------------------------------------------------------------------


def test_the_tags_sub_tab_holds_every_vocabulary_that_tags_the_work():
    """
    The genres and labels every mainstream type shares, the game genres and
    themes, the three gated H Genre vocabularies, a character's two tag
    lists and the H-Comic highlight Label: each value reads as a tag on the
    thing it is attached to.
    """
    assert cr.TAG_CATEGORIES == (
        "Genre Main",
        "Genre Sub",
        "Label",
        "Game Genre",
        "Game Theme",
        "H Game Genre",
        "H Game Theme",
        "H Genre Plot",
        "H Genre Appearance",
        "H Genre Relation",
        "Character Appearance",
        "Character Trait",
        "H-Comic Highlight Label",
    )
    assert set(cr.TAG_CATEGORIES) <= set(cr.OPTION_CATEGORIES)
    # A tag category, so its values are created by the save: never a common
    # option, whose values are only ever suggested.
    assert "H-Comic Highlight Label" not in cr.COMMON_OPTION_CATEGORIES
    # The ones naming an outside party, or a mode of play, stay under Options.
    for category in ("Game Mode", "Game Platform", "Platform", "Comic Era"):
        assert category not in cr.TAG_CATEGORIES


def test_franchise_for_filter_is_gone():
    """No list page ever filtered on it; the reference vocabulary is left."""
    assert cr.FILTER_ONLY_CATEGORIES == ("Reference Source",)
    assert "Franchise for Filter" not in cr.OPTION_CATEGORIES
