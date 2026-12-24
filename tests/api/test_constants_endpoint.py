"""The Tier 1 closed-enum endpoint."""

from app.utils import constants as c


def test_endpoint_is_public(client):
    assert client.get("/api/constants").status_code == 200


def test_serves_watching_statuses_in_declaration_order(client):
    body = client.get("/api/constants").json()
    assert body["watching_status"] == [s.value for s in c.WatchStatus]


def test_serves_my_ratings(client):
    body = client.get("/api/constants").json()
    assert body["my_rating"] == ["S", "A+", "A", "B", "C", "D", "E", "F"]


def test_serves_the_gender_vocabulary_without_a_null_value(client):
    body = client.get("/api/constants").json()
    assert body["gender"] == ["男", "女", "中性/無性", "雙性混和", "其他"]
    assert body["person_gender"] == ["男", "女"]


def test_serves_weekdays_monday_first(client):
    body = client.get("/api/constants").json()
    assert body["day_of_week"][0] == "Monday"
    assert len(body["day_of_week"]) == 7


def test_serves_order_importance(client):
    from app.services.domain.order import ITEM_IMPORTANCE

    body = client.get("/api/constants").json()
    assert body["order_importance"] == list(ITEM_IMPORTANCE)


def test_every_value_is_a_list_of_strings(client):
    body = client.get("/api/constants").json()
    assert body
    for key, values in body.items():
        assert isinstance(values, list), key
        assert all(isinstance(v, str) for v in values), key


def test_dub_preference_is_gone(client):
    body = client.get("/api/constants").json()
    assert "dub_preference" not in body


def test_seiyuu_status_is_gone(client):
    body = client.get("/api/constants").json()
    assert "seiyuu_status" not in body


def test_serves_the_person_role_vocabulary(owner_client):
    # owner_client: `unrestricted`, which sees every gated type, so nothing
    # is narrowed. A narrow session's payload is covered below.
    """
    OptionsAddTab.jsx hand-duplicated this list with nothing enforcing the
    match against credit_roles.py - the exact two-copies pattern the options
    redesign exists to delete.
    """
    from app.utils.credit_roles import PERSON_ROLES

    body = owner_client.get("/api/constants").json()
    assert body["person_role"] == list(PERSON_ROLES)


def test_serves_the_hyphenated_media_type_keys(owner_client):
    # owner_client: `unrestricted`, which sees every gated type, so nothing
    # is narrowed. A narrow session's payload is covered below.
    """What the Options form's scope picker offers. NOT person-role scopes."""
    from app.utils.media_resolver import MEDIA_TYPE_KEYS

    body = owner_client.get("/api/constants").json()
    assert body["media_type"] == list(MEDIA_TYPE_KEYS)
    assert "anime-movie" in body["media_type"]
    assert "anime_movie" not in body["media_type"]


def test_serves_the_declared_option_categories(owner_client):
    # owner_client: `unrestricted`, which sees every gated type, so nothing
    # is narrowed. A narrow session's payload is covered below.
    """
    The Options form cannot build its category list from the options already
    in the database alone: a category declared in TAG_FIELDS but not yet
    populated would be unpickable, and its first value typed blind.
    """
    from app.utils.credit_roles import OPTION_CATEGORIES

    body = owner_client.get("/api/constants").json()
    assert body["option_categories"] == list(OPTION_CATEGORIES)
    assert "Combat Mode" in body["option_categories"]
    assert "Quality" not in body["option_categories"]


def test_serves_the_tag_categories_as_a_subset_of_option_categories(client):
    """
    The admin Options UI groups its category picker into Tags and Options.
    A category listed as a tag but absent from OPTION_CATEGORIES would show
    up in the Tags sub-tab and nowhere else, so the two must stay in step.
    """
    from app.utils.credit_roles import OPTION_CATEGORIES, TAG_CATEGORIES

    assert set(TAG_CATEGORIES) <= set(OPTION_CATEGORIES)

    body = client.get("/api/constants").json()
    # The anonymous session sees no gated type, so the three H Genre, the two
    # H Game and the H-Comic Highlight Label tag categories are withheld; the
    # unrestricted test below gets all of them.
    assert body["tag_categories"] == [
        c for c in TAG_CATEGORIES if not c.startswith(("H Genre", "H Game", "H-Comic"))
    ]
    assert set(body["tag_categories"]) <= set(body["option_categories"])
    assert "Label" in body["tag_categories"]
    assert "Game Genre" in body["tag_categories"]
    assert "Character Trait" in body["tag_categories"]
    assert "Quality" not in body["tag_categories"]
    assert "Comic Era" not in body["tag_categories"]
    assert "Franchise for Filter" not in body["option_categories"]


def test_serves_playing_statuses_in_declaration_order(client):
    body = client.get("/api/constants").json()
    assert body["playing_status"] == [s.value for s in c.PlayStatus]
    assert len(body["playing_status"]) == 11
    assert body["playing_status"][0] == "Might Play"
    assert body["playing_status"][-1] == "Won't Play"


def test_serves_the_seven_other_game_vocabularies(client):
    body = client.get("/api/constants").json()
    assert body["game_type"] == list(c.GAME_TYPES)
    assert body["completion_level"] == list(c.COMPLETION_LEVELS)
    assert body["game_release_status"] == list(c.GAME_RELEASE_STATUSES)
    assert body["game_storefront"] == list(c.GAME_STOREFRONTS)
    assert body["game_ownership"] == list(c.GAME_OWNERSHIP_KINDS)
    assert body["game_copy_format"] == list(c.GAME_COPY_FORMATS)
    assert body["game_acquisition"] == list(c.GAME_ACQUISITION_KINDS)


def test_serves_the_two_completion_vocabularies(client):
    body = client.get("/api/constants").json()
    assert body["game_completion_flag"] == ["Yes", "No", "Inapplicable"]
    assert body["game_achievement_flag"] == ["Fully", "Yes", "No", "Inapplicable"]


def test_serves_the_h_comic_vocabularies_to_unrestricted(owner_client):
    body = owner_client.get("/api/constants").json()
    assert body["h_comic_region"] == list(c.H_COMIC_REGIONS)
    assert body["h_comic_originality"] == list(c.H_COMIC_ORIGINALITY)
    assert body["h_comic_animation_status"] == list(c.H_COMIC_ANIMATION_STATUSES)
    assert body["h_comic_usefulness"] == list(c.H_COMIC_USEFULNESS)
    assert "H-Comic" in body["franchise_type"]
    assert "h-comic" in body["media_type"]
    assert "club" in body["person_role"]
    assert "H Genre Plot" in body["option_categories"]
    assert "H Game Genre" in body["option_categories"]
    assert "H Game Theme" in body["option_categories"]
    from app.utils.credit_roles import TAG_CATEGORIES

    assert body["tag_categories"] == list(TAG_CATEGORIES)


def test_a_session_that_cannot_see_h_comic_is_not_told_it_exists(client, db_session):
    """
    The refusal. The `h-comic` label exists (seeded session-wide) and the
    anonymous `safe` mode lacks it - asserted, so the narrowing has a hidden
    set to compute over. The mirror is the test above, same endpoint.
    """
    from app import models

    assert db_session.query(models.ContentLabel).filter_by(key="h-comic").count() == 1

    body = client.get("/api/constants").json()
    for key in (
        "h_comic_region",
        "h_comic_originality",
        "h_comic_animation_status",
        "h_comic_usefulness",
    ):
        assert key not in body, key
    assert "H-Comic" not in body["franchise_type"]
    assert "h-comic" not in body["media_type"]
    assert "club" not in body["person_role"]
    for category in (
        "H Genre Plot",
        "H Genre Appearance",
        "H Genre Relation",
        "H Game Genre",
        "H Game Theme",
    ):
        assert category not in body["option_categories"]
        assert category not in body["tag_categories"]
    assert "Game Genre" in body["tag_categories"]
    assert "Game Theme" in body["tag_categories"]
    # Everything else is untouched.
    assert "Game" in body["franchise_type"]
    assert "illustrator" in body["person_role"]
    # A role with no scopes at all is not a role whose every scope is hidden.
    assert "cosplayer" in body["person_role"]


def test_serves_both_music_status_vocabularies(client):
    """
    The per-song status and the per-list status are different vocabularies;
    both come from constants.py, which the note registry also reads.
    """
    body = client.get("/api/constants").json()
    assert body["music_status"] == ["Need", "Pending", "No Full Version", "Done"]
    assert body["music_type_status"] == [
        "All Done",
        "Done",
        "Need",
        "Pending",
        "No Full Version",
        "Not Done",
    ]


def test_offers_the_note_option_categories(client):
    """Song Type and Song Source back no entry column; the music note
    sections read them as suggestions, so the Options form must offer them
    before either has a value."""
    body = client.get("/api/constants").json()
    assert "Song Type" in body["option_categories"]
    assert "Song Source" in body["option_categories"]


def test_offers_the_needs_work_note_category(client):
    """The 待補充 note field suggests from it; like Song Type it backs no
    column, so the Options form must offer it before it has a value."""
    from app.utils.credit_roles import NEEDS_WORK_NOTE_CATEGORY

    body = client.get("/api/constants").json()
    assert NEEDS_WORK_NOTE_CATEGORY == "Needs Work Note"
    assert "Needs Work Note" in body["option_categories"]


def test_serves_the_common_option_categories(client):
    """The suggestion-only vocabularies - the game note sections' field
    suggestions, the music sections' Song Type and Song Source, the names
    Guides and Notes suggest, and the 待補充 note's common values - served apart so the admin pages can give
    them a sub-tab of their own, and still inside option_categories, so every
    picker knows them."""
    from app.utils.credit_roles import COMMON_OPTION_CATEGORIES

    body = client.get("/api/constants").json()
    assert sorted(body["common_option_categories"]) == sorted(
        [
            "Gear Type",
            "Weapon Type",
            "Accessory Type",
            "Gameplay System Type",
            "Item Type",
            "Consumable Group",
            "Material Type",
            "Collectible Type",
            "Character Group",
            "Enemy Tier",
            "Side Quest Type",
            "Geography Group",
            "Song Type",
            "Song Source",
            "Easter Egg Group",
            "Guide Resource Group",
            "Resource Group",
            "Guide Source",
            "Needs Work Note",
            "Country",
        ]
    )
    assert body["common_option_categories"] == list(COMMON_OPTION_CATEGORIES)
    assert set(body["common_option_categories"]) <= set(body["option_categories"])
    # A common option is never a tag: the two sub-tabs split the list.
    assert not set(body["common_option_categories"]) & set(body["tag_categories"])
    # The old key is gone with the sub-tab it named.
    assert "note_suggestion_categories" not in body
