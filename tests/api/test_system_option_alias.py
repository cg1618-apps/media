"""
What an external source calls a vocabulary value.

The third sibling of system_option_scope ("in which media types") and
system_option_usage ("for what"). Unlike those two, absence of alias rows does
NOT mean "matches everything" - an alias is a lookup, not a filter.
"""

import pytest
from sqlalchemy.exc import IntegrityError

from app import models
from app.services.domain.aliases import resolve_source_value


def _resolve(db, kind, value):
    """The option values IGDB's `value` of `kind` resolves to on a game."""
    found = resolve_source_value(db, "igdb", kind, value, "game")
    return [option.value for option, _ in found.hits]


@pytest.fixture
def genre_option(db_session):
    option = models.SystemOption(category="Game Genre", value="角色扮演")
    db_session.add(option)
    db_session.flush()
    db_session.add(
        models.SystemOptionAlias(
            option_id=option.system_id, source="igdb", value="Role-playing (RPG)"
        )
    )
    db_session.commit()
    return option


def test_alias_resolves_to_the_chinese_value(db_session, genre_option):
    assert _resolve(db_session, "genre", "Role-playing (RPG)") == ["角色扮演"]


def test_an_unknown_alias_resolves_to_nothing(db_session, genre_option):
    assert _resolve(db_session, "genre", "Roguelite") == []


def test_alias_lookup_is_scoped_by_the_values_kind(db_session, genre_option):
    """A platform lands only in Game Platform, so a genre's alias is not its."""
    assert _resolve(db_session, "genre", "Role-playing (RPG)") == ["角色扮演"]
    assert _resolve(db_session, "platform", "Role-playing (RPG)") == []


def test_one_string_may_name_several_options_in_a_category(db_session):
    """Game Platform's family and console both carry IGDB's console name."""
    family = models.SystemOption(category="Game Platform", value="Nintendo", sort_order=0)
    console = models.SystemOption(category="Game Platform", value="Switch", sort_order=1)
    db_session.add_all([console, family])
    db_session.flush()
    for option in (console, family):
        db_session.add(
            models.SystemOptionAlias(
                option_id=option.system_id, source="igdb", value="Nintendo Switch"
            )
        )
    db_session.commit()
    assert _resolve(db_session, "platform", "Nintendo Switch") == ["Nintendo", "Switch"]


def test_one_option_may_carry_several_aliases(db_session, genre_option):
    db_session.add(
        models.SystemOptionAlias(
            option_id=genre_option.system_id, source="igdb", value="RPG"
        )
    )
    db_session.commit()
    assert len(genre_option.aliases) == 2


def test_a_duplicate_alias_is_rejected(db_session, genre_option):
    db_session.add(
        models.SystemOptionAlias(
            option_id=genre_option.system_id, source="igdb", value="Role-playing (RPG)"
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_the_lookup_ignores_case_and_surrounding_spaces(db_session):
    """IGDB's "  Action " and a stored "action" are one alias."""
    option = models.SystemOption(category="Game Genre", value="動作")
    db_session.add(option)
    db_session.flush()
    db_session.add(
        models.SystemOptionAlias(option_id=option.system_id, source="igdb", value="action")
    )
    db_session.commit()

    assert _resolve(db_session, "genre", "  Action ") == ["動作"]


def test_two_aliases_differing_only_in_case_are_rejected(db_session, genre_option):
    """uq_system_option_alias_normalised compares lower(btrim(value))."""
    db_session.add(
        models.SystemOptionAlias(
            option_id=genre_option.system_id, source="igdb", value=" role-PLAYING (rpg) "
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_the_same_alias_under_another_source_is_allowed(db_session, genre_option):
    db_session.add(
        models.SystemOptionAlias(
            option_id=genre_option.system_id, source="steam", value="role-playing (rpg)"
        )
    )
    db_session.commit()
    assert len(genre_option.aliases) == 2


def test_deleting_the_option_deletes_its_aliases(db_session, genre_option):
    db_session.delete(genre_option)
    db_session.commit()
    assert db_session.query(models.SystemOptionAlias).count() == 0


def test_aliases_round_trip_through_the_options_api(owner_client, db_session):
    created = owner_client.post(
        "/api/options/",
        json={
            "category": "Game Mode",
            "value": "單人",
            "scopes": ["game"],
            "aliases": [{"source": "igdb", "value": "Single player"}],
        },
    ).json()
    assert created["aliases"] == [
        {"source": "igdb", "value": "Single player", "media_types": []}
    ]

    updated = owner_client.put(
        f"/api/options/{created['system_id']}",
        json={
            "category": "Game Mode",
            "value": "單人",
            "scopes": ["game"],
            "aliases": [{"source": "igdb", "value": "Singleplayer"}],
        },
    ).json()
    assert updated["aliases"] == [
        {"source": "igdb", "value": "Singleplayer", "media_types": []}
    ]


def test_an_unknown_alias_source_is_rejected(owner_client):
    """
    A typo'd source is the one alias mistake nothing else catches: the row
    saves, and then resolve_source_value never matches it because Fill asks
    for "igdb". Validated for the same reason scopes and usages are.
    """
    response = owner_client.post(
        "/api/options/",
        json={
            "category": "Game Mode",
            "value": "多人",
            "scopes": ["game"],
            "aliases": [{"source": "IGDB", "value": "Multiplayer"}],
        },
    )
    assert response.status_code == 422
    assert "IGDB" in response.text


def test_duplicate_alias_rows_in_one_payload_are_dropped(owner_client):
    """
    uq_system_option_alias_normalised would 500 the whole save. Scopes and
    usages drop their duplicates in the validator; aliases do the same, on the
    pair.
    """
    created = owner_client.post(
        "/api/options/",
        json={
            "category": "Game Theme",
            "value": "奇幻",
            "scopes": ["game"],
            "aliases": [
                {"source": "igdb", "value": "Fantasy"},
                {"source": "igdb", "value": "Fantasy"},
            ],
        },
    ).json()
    assert created["aliases"] == [
        {"source": "igdb", "value": "Fantasy", "media_types": []}
    ]


def test_aliases_differing_only_in_case_or_spaces_are_refused(owner_client):
    """
    Not dropped like an exact repeat: which spelling to keep is the admin's
    call, so the save is refused and the message names both.
    """
    response = owner_client.post(
        "/api/options/",
        json={
            "category": "Game Genre",
            "value": "角色扮演",
            "scopes": ["game"],
            "aliases": [
                {"source": "igdb", "value": "RPG"},
                {"source": "igdb", "value": "rpg "},
            ],
        },
    )
    assert response.status_code == 422
    assert "'RPG'" in response.text and "'rpg'" in response.text


def test_saved_alias_values_are_trimmed(owner_client):
    created = owner_client.post(
        "/api/options/",
        json={
            "category": "Game Genre",
            "value": "射擊",
            "scopes": ["game"],
            "aliases": [{"source": "igdb", "value": "  Shooter "}],
        },
    ).json()
    assert created["aliases"] == [
        {"source": "igdb", "value": "Shooter", "media_types": []}
    ]


def test_one_alias_may_name_two_options(owner_client):
    """The normalised key includes option_id: two options may share a name."""
    for value in ("任天堂", "Switch"):
        response = owner_client.post(
            "/api/options/",
            json={
                "category": "Game Platform",
                "value": value,
                "scopes": ["game"],
                "aliases": [{"source": "igdb", "value": "Nintendo Switch"}],
            },
        )
        assert response.status_code == 200, response.text


def test_an_alias_on_an_unlisted_category_is_rejected(owner_client):
    """
    Only the categories a pipeline actually reads may carry aliases.

    Nothing asks what a Comic Imprint is called by a source, so a row here
    would sit in the table doing nothing forever with no way to tell. Opening
    a category means teaching a pipeline to read it, which is a code change -
    hence ALIAS_CATEGORIES rather than an admin setting.
    """
    response = owner_client.post(
        "/api/options/",
        json={
            "category": "Comic Imprint",
            "value": "Vertigo",
            "aliases": [{"source": "igdb", "value": "Vertigo"}],
        },
    )
    assert response.status_code == 422
    assert "Comic Imprint" in response.text


def test_genre_main_takes_mal_and_tmdb_aliases(owner_client):
    """The mirror: Genre Main is an alias category now, fed by MAL and TMDB."""
    response = owner_client.post(
        "/api/options/",
        json={
            "category": "Genre Main",
            "value": "動作",
            "aliases": [
                {"source": "mal", "value": "Action"},
                {"source": "tmdb", "value": "Action", "media_types": ["movie"]},
            ],
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["aliases"] == [
        {"source": "mal", "value": "Action", "media_types": []},
        {"source": "tmdb", "value": "Action", "media_types": ["movie"]},
    ]


def test_an_unlisted_category_may_still_be_saved_without_aliases(owner_client):
    """The restriction is on the alias rows, not on the category itself."""
    response = owner_client.post(
        "/api/options/",
        json={"category": "Comic Imprint", "value": "Image", "aliases": []},
    )
    assert response.status_code == 200
    assert response.json()["aliases"] == []


def test_game_platform_takes_several_aliases_for_one_value(owner_client):
    """
    Platform is the category whose family value carries every one of its
    consoles' IGDB names, which is exactly why it must be editable - a new
    console should not need a code change.
    """
    created = owner_client.post(
        "/api/options/",
        json={
            "category": "Game Platform",
            "value": "PlayStation",
            "scopes": ["game"],
            "aliases": [
                {"source": "igdb", "value": "PlayStation 4"},
                {"source": "igdb", "value": "PlayStation 5"},
            ],
        },
    ).json()
    assert [a["value"] for a in created["aliases"]] == [
        "PlayStation 4",
        "PlayStation 5",
    ]


def test_combat_mode_carries_no_aliases(owner_client):
    """PvE/PvP is hand-made; IGDB has no field for it."""
    response = owner_client.post(
        "/api/options/",
        json={
            "category": "Combat Mode",
            "value": "PvE",
            "scopes": ["game"],
            "aliases": [{"source": "igdb", "value": "PvE"}],
        },
    )
    assert response.status_code == 422


def _blocked(db_session, source, value, types):
    block = models.SystemOptionAlias(option_id=None, source=source, value=value)
    db_session.add(block)
    db_session.flush()
    for media_type in types:
        db_session.add(models.SystemOptionAliasType(alias_id=block.id, media_type=media_type))
    db_session.flush()
    return block


def test_an_alias_on_a_type_its_value_is_blocked_on_is_refused(owner_client, db_session):
    _blocked(db_session, "mal", "Fantasy", ["anime"])
    response = owner_client.post(
        "/api/options/",
        json={
            "category": "Genre Main",
            "value": "奇幻",
            "aliases": [{"source": "mal", "value": "fantasy"}],
        },
    )
    assert response.status_code == 422
    assert "blocked on anime" in response.text


def test_an_alias_limited_to_other_types_saves_beside_a_block(owner_client, db_session):
    """The mirror, against the same block."""
    _blocked(db_session, "mal", "Fantasy", ["anime"])
    response = owner_client.post(
        "/api/options/",
        json={
            "category": "Genre Main",
            "value": "奇幻",
            "aliases": [{"source": "mal", "value": "Fantasy", "media_types": ["manga"]}],
        },
    )
    assert response.status_code == 200, response.text


def test_a_second_block_of_one_value_is_rejected(db_session):
    """uq_system_option_alias_blocked: one block per (source, value)."""
    _blocked(db_session, "mal", "Fantasy", ["anime"])
    db_session.add(models.SystemOptionAlias(option_id=None, source="mal", value=" fantasy"))
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_saving_an_option_keeps_its_aliases_and_their_tags(owner_client, db_session):
    """The PUT diffs the alias rows, so a tag an alias gave keeps pointing at
    it - a delete-and-reinsert would turn it into a hand-set tag."""
    created = owner_client.post(
        "/api/options/",
        json={
            "category": "Genre Main",
            "value": "奇幻",
            "aliases": [{"source": "mal", "value": "Fantasy"}],
        },
    ).json()
    alias = db_session.query(models.SystemOptionAlias).filter_by(source="mal").one()
    entry = models.Anime(anime_name_en="A")
    db_session.add(entry)
    db_session.flush()
    db_session.add(
        models.MediaTag(
            media_id=entry.system_id,
            field="genre_main",
            option_id=alias.option_id,
            alias_id=alias.id,
        )
    )
    db_session.flush()

    response = owner_client.put(
        f"/api/options/{created['system_id']}",
        json={
            "category": "Genre Main",
            "value": "奇幻",
            "aliases": [
                {"source": "mal", "value": "fantasy", "media_types": ["anime"]},
                {"source": "tmdb", "value": "Fantasy"},
            ],
        },
    )
    assert response.status_code == 200, response.text
    tag = db_session.query(models.MediaTag).filter_by(media_id=entry.system_id).one()
    db_session.refresh(tag)
    assert tag.alias_id == alias.id
    assert response.json()["aliases"][0] == {
        "source": "mal", "value": "fantasy", "media_types": ["anime"]
    }
