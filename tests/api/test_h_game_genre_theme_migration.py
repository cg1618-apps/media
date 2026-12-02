"""
API integration tests for revision h1g2genrthm3: h-game's genres and themes
leave the Game Genre and Game Theme vocabularies for their own gated H Game
Genre and H Game Theme categories.

Runs the shipped revision's own functions against the test session. A
revision's own test, deleted once the revision has deployed (docs/testing.md,
"Migration tests").

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
import uuid
from pathlib import Path

import pytest

from app import models
from app.services.domain.credits import tag_values

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "h1g2genrthm3_h_game_genre_and_theme.py"


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_h_game_genre_theme", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _option(db, category, value, scopes=(), sort_order=0, remark=None, aliases=()):
    option = models.SystemOption(
        category=category, value=value, sort_order=sort_order, remark=remark
    )
    db.add(option)
    db.flush()
    for scope in scopes:
        db.add(models.SystemOptionScope(option_id=option.system_id, scope=scope))
    for alias in aliases:
        db.add(models.SystemOptionAlias(option_id=option.system_id, source="igdb", value=alias))
    db.flush()
    return option


def _tag(db, media_id, field, options):
    """Tags stored exactly as given, the way the code before the split did."""
    for position, option in enumerate(options):
        db.add(
            models.MediaTag(
                media_id=media_id, field=field, option_id=option.system_id, position=position
            )
        )
    db.flush()


def _find(db, category, value):
    return db.query(models.SystemOption).filter_by(category=category, value=value).one_or_none()


def _scopes(db, category, value):
    option = _find(db, category, value)
    return {s.scope for s in db.query(models.SystemOptionScope).filter_by(option_id=option.system_id)}


def _aliases(db, category, value):
    option = _find(db, category, value)
    return {a.value for a in db.query(models.SystemOptionAlias).filter_by(option_id=option.system_id)}


def _tags(db, media_id):
    rows = db.query(models.MediaTag).filter_by(media_id=media_id).all()
    return sorted(
        (t.field, db.get(models.SystemOption, t.option_id).category, db.get(models.SystemOption, t.option_id).value, t.position)
        for t in rows
    )


@pytest.fixture
def before(db_session):
    """
    The data as the code before the split left it. Every shape the migration
    has to tell apart:
      冒險  Game Genre, game + h-game, aliased, tagged by an h-game AND a game
      點擊冒險  game + h-game, tagged by nothing - offered on h-game, unused
      動作  game only, yet tagged by an h-game (a tag outlives a scope)
      獨佔H  h-game only, no alias, tagged by an h-game
      獨佔A  h-game only WITH an alias - so it is game vocabulary in effect
      商業  Game Theme, game + h-game, tagged by an h-game
      射擊  game only, untagged by h-game - the value that must not move
    """
    db = db_session
    o = {
        "冒險": _option(db, "Game Genre", "冒險", ("game", "h-game"), 9, "remark", ("Adventure",)),
        "點擊冒險": _option(db, "Game Genre", "點擊冒險", ("game", "h-game"), 21, aliases=("Point-and-click",)),
        "動作": _option(db, "Game Genre", "動作", ("game",), 1, aliases=("Action",)),
        "獨佔H": _option(db, "Game Genre", "獨佔H", ("h-game",), 30),
        "獨佔A": _option(db, "Game Genre", "獨佔A", ("h-game",), 31, aliases=("Only A",)),
        "商業": _option(db, "Game Theme", "商業", ("game", "h-game"), 8, aliases=("Business",)),
        "射擊": _option(db, "Game Genre", "射擊", ("game",), 2, aliases=("Shooter",)),
        "plot": _option(db, "H Genre Plot", "Zvornik Plot", ("h-game",)),
    }
    h_game = models.HGame(system_id=uuid.uuid4(), h_game_name_cn="Zvornik Split H")
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Zvornik Split Game")
    db.add_all([h_game, game])
    db.flush()
    _tag(db, h_game.system_id, "game_genre", [o["動作"], o["冒險"], o["獨佔H"]])
    _tag(db, h_game.system_id, "game_theme", [o["商業"]])
    _tag(db, h_game.system_id, "h_genre_plot", [o["plot"]])
    _tag(db, game.system_id, "game_genre", [o["冒險"], o["射擊"]])
    _tag(db, game.system_id, "game_theme", [o["商業"]])
    return h_game.system_id, game.system_id


def test_the_upgrade_moves_h_games_values_and_tags(revision, db_session, before):
    db = db_session
    h_game, game = before
    game_tags = _tags(db, game)

    revision.apply_upgrade(db.connection())
    db.expire_all()

    # The H values: every Game value h-game was offered or tagged with, its
    # sort order and remark kept, scoped to h-game alone, with no alias.
    h_genre = {
        o.value: o
        for o in db.query(models.SystemOption).filter_by(category="H Game Genre")
    }
    assert set(h_genre) == {"冒險", "點擊冒險", "動作", "獨佔H", "獨佔A"}
    assert h_genre["冒險"].sort_order == 9
    assert h_genre["冒險"].remark == "remark"
    assert h_genre["點擊冒險"].sort_order == 21
    for value in h_genre:
        assert _scopes(db, "H Game Genre", value) == {"h-game"}
        assert _aliases(db, "H Game Genre", value) == set()
    assert {o.value for o in db.query(models.SystemOption).filter_by(category="H Game Theme")} == {"商業"}

    # The h-game's tags point at the H values, under the new keys, in order.
    assert _tags(db, h_game) == sorted(
        [
            ("h_game_genre", "H Game Genre", "動作", 0),
            ("h_game_genre", "H Game Genre", "冒險", 1),
            ("h_game_genre", "H Game Genre", "獨佔H", 2),
            ("h_game_theme", "H Game Theme", "商業", 0),
            ("h_genre_plot", "H Genre Plot", "Zvornik Plot", 0),
        ]
    )
    assert tag_values(db, h_game, "game_genre") == []

    # Game's vocabularies serve game alone; their aliases stay.
    assert _scopes(db, "Game Genre", "冒險") == {"game"}
    assert _aliases(db, "Game Genre", "冒險") == {"Adventure"}
    assert _scopes(db, "Game Genre", "點擊冒險") == {"game"}
    assert _scopes(db, "Game Theme", "商業") == {"game"}
    # A value only h-game was offered, tagged by nothing left and with no
    # alias, is gone - its H twin replaces it. One with an alias stays, for game.
    assert _find(db, "Game Genre", "獨佔H") is None
    assert _scopes(db, "Game Genre", "獨佔A") == {"game"}
    assert _aliases(db, "Game Genre", "獨佔A") == {"Only A"}

    # The mirror: a game's tags, an untouched value and h-game's other
    # vocabulary do not move.
    assert _tags(db, game) == game_tags
    assert _scopes(db, "Game Genre", "射擊") == {"game"}
    assert _scopes(db, "H Genre Plot", "Zvornik Plot") == {"h-game"}

    # Idempotent: a second run finds everything in place.
    snapshot = (_tags(db, h_game), _tags(db, game), db.query(models.SystemOption).count())
    revision.apply_upgrade(db.connection())
    db.expire_all()
    assert (_tags(db, h_game), _tags(db, game), db.query(models.SystemOption).count()) == snapshot


def test_the_downgrade_puts_h_games_tags_back(revision, db_session, before):
    db = db_session
    h_game, game = before
    h_tags = _tags(db, h_game)
    game_tags = _tags(db, game)

    revision.apply_upgrade(db.connection())
    # A value hand-entered after the split goes back as a Game Genre value
    # offered on h-game.
    added = _option(db, "H Game Genre", "Zvornik New H", ("h-game",), 40)
    db.add(
        models.MediaTag(media_id=h_game, field="h_game_genre", option_id=added.system_id, position=3)
    )
    db.flush()
    revision.apply_downgrade(db.connection())
    db.expire_all()

    assert _tags(db, h_game) == sorted(h_tags + [("game_genre", "Game Genre", "Zvornik New H", 3)])
    assert _tags(db, game) == game_tags
    assert (
        db.query(models.SystemOption)
        .filter(models.SystemOption.category.in_(("H Game Genre", "H Game Theme")))
        .count()
        == 0
    )
    for value in ("冒險", "點擊冒險", "獨佔H", "獨佔A", "Zvornik New H"):
        assert "h-game" in _scopes(db, "Game Genre", value), value
    assert _scopes(db, "Game Genre", "冒險") == {"game", "h-game"}
    assert _scopes(db, "Game Theme", "商業") == {"game", "h-game"}
    assert _aliases(db, "Game Genre", "冒險") == {"Adventure"}
    assert _find(db, "Game Genre", "獨佔H").sort_order == 30
    assert _find(db, "Game Genre", "Zvornik New H").sort_order == 40
    # Mirror: a value h-game never used gains no h-game scope.
    assert _scopes(db, "Game Genre", "射擊") == {"game"}
