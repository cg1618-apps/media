"""
The seeded game vocabulary.

Scope rows are the load-bearing part. SystemOptionScope's docstring says a
value with no scope rows is offered EVERYWHERE, so an unscoped 角色扮演 would
appear in anime's genre picker - the exact failure Ruling R27 was written
about. The leak is silent, so it is asserted directly.

tests/api/conftest.py builds the schema with create_all and never runs Alembic,
so the seed is applied here through the same helper the migration calls.
"""

import pytest

from app import models
from app.utils.game_vocabulary import seed_game_vocabulary

GAME_CATEGORIES = (
    "Game Genre",
    "Game Theme",
    "Game Mode",
    "Combat Mode",
    "Game Platform",
)


@pytest.fixture(autouse=True)
def seeded(db_session):
    seed_game_vocabulary(db_session)
    db_session.commit()


def test_every_seeded_game_value_is_scoped_to_game(db_session):
    options = (
        db_session.query(models.SystemOption)
        .filter(models.SystemOption.category.in_(GAME_CATEGORIES))
        .all()
    )
    assert options, "no game vocabulary seeded"
    for option in options:
        scopes = {s.scope for s in option.scopes}
        assert scopes == {"game"}, f"{option.category}/{option.value} scoped {scopes}"


def test_seeded_values_are_chinese_and_igdb_english_is_an_alias(db_session):
    rpg = (
        db_session.query(models.SystemOption)
        .filter_by(category="Game Genre", value="角色扮演")
        .one()
    )
    assert {(a.source, a.value) for a in rpg.aliases} == {("igdb", "Role-playing (RPG)")}


def test_combat_mode_has_no_igdb_aliases(db_session):
    """PvE/PvP is not an IGDB field; those values are hand-entered."""
    for option in (
        db_session.query(models.SystemOption).filter_by(category="Combat Mode").all()
    ):
        assert option.aliases == []


def test_game_reference_sources_are_seeded_and_scoped(db_session):
    """
    SteamDB, HowLongToBeat and Metacritic are display-only links, so they are
    media_source reference rows drawn from this vocabulary - not columns.
    """
    values = {
        o.value
        for o in db_session.query(models.SystemOption)
        .filter_by(category="Reference Source")
        .all()
        if any(s.scope == "game" for s in o.scopes)
    }
    assert {"SteamDB", "HowLongToBeat", "Metacritic", "Official site"} <= values


def test_games_seed_no_access_platforms(db_session):
    """
    Where a game can be played is the `game_platform` tag, not a media_source
    access row - so this seed adds nothing to the Platform vocabulary.
    """
    assert (
        db_session.query(models.SystemOption).filter_by(category="Platform").count()
        == 0
    )


def test_game_platform_offers_the_main_platforms_then_the_specific_ones(db_session):
    """
    IGDB names every model; the picker offers the six main platforms first,
    then every console grouped by family in the same order - no heading.
    """
    values = [
        o.value
        for o in db_session.query(models.SystemOption)
        .filter_by(category="Game Platform")
        .order_by(models.SystemOption.sort_order)
        .all()
    ]
    assert values[:6] == ["PC", "PlayStation", "Xbox", "Nintendo", "Mobile", "Browser"]
    assert values[6:15] == ["Windows", "Mac", "Linux", "DOS", "PS1", "PS2", "PS3", "PS4", "PS5"]
    assert values.index("Original Xbox") < values.index("Switch") < values.index("iOS")
    assert {"Switch", "Switch 2", "Original Xbox", "Windows", "iOS"} <= set(values)

    playstation = (
        db_session.query(models.SystemOption)
        .filter_by(category="Game Platform", value="PlayStation")
        .one()
    )
    igdb = {a.value for a in playstation.aliases if a.source == "igdb"}
    assert {"PlayStation 4", "PlayStation 5", "PlayStation Vita"} <= igdb


def test_one_igdb_platform_resolves_to_the_family_and_the_console(db_session):
    from app.routers.options import resolve_option_aliases

    found = resolve_option_aliases(db_session, "Game Platform", "igdb", "Nintendo Switch")
    assert [o.value for o in found] == ["Nintendo", "Switch"]
    found = resolve_option_aliases(db_session, "Game Platform", "igdb", "Xbox")
    assert [o.value for o in found] == ["Xbox", "Original Xbox"]


def test_seeding_twice_is_a_no_op(db_session):
    """
    The migration seeds once, but a Pull or a re-run must not double the rows -
    a second 角色扮演 would trip uq_system_option_value_normalised and fail the
    whole tab.
    """
    before = db_session.query(models.SystemOption).count()
    seed_game_vocabulary(db_session)
    db_session.commit()
    assert db_session.query(models.SystemOption).count() == before


def test_the_h_game_vocabularies_are_seeded_empty(db_session):
    """
    H Game Genre and H Game Theme are hand-entered gated vocabularies: the
    seed creates no value in either, and no seeded Game Genre or Game Theme
    value is offered on h-game. The game vocabulary is seeded (asserted), so
    the empty result is the seed's choice and not a seed that never ran.
    """
    assert db_session.query(models.SystemOption).filter_by(category="Game Genre").count()
    assert (
        db_session.query(models.SystemOption)
        .filter(models.SystemOption.category.in_(("H Game Genre", "H Game Theme")))
        .count()
        == 0
    )
    assert (
        db_session.query(models.SystemOptionScope)
        .join(models.SystemOption)
        .filter(
            models.SystemOption.category.in_(("Game Genre", "Game Theme")),
            models.SystemOptionScope.scope == "h-game",
        )
        .count()
        == 0
    )
