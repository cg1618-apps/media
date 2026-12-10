"""
The Metacritic reference row on a game and an h-game.

It is a display-only link, so - like SteamDB - it is a media_source reference
row rather than a column, and it is fill-only: a hand-entered row wins. Its
url rides on the Steam storefront answer the Steam autofill already fetches.

Every fetch is patched out - these tests lock down behaviour, not the
network layer.
"""

import pytest

from app import models
from app.services.domain import autofill as autofill_module
from app.services.domain.autofill import autofill_game_from_steam
from app.services.domain.sources import find_main_source, upsert_main_source
from app.utils.source_fields import METACRITIC_VALUE

ELDEN_RING_STEAM = {
    "is_free": False,
    "metacritic": {
        "score": 94,
        "url": "https://www.metacritic.com/game/pc/elden-ring?ftag=MCD-06-10aaa1f",
    },
}
ELDEN_RING_METACRITIC = "https://www.metacritic.com/game/elden-ring/"


@pytest.fixture(autouse=True)
def sources_on(monkeypatch):
    """Steam switched on, as on a machine that uses it; every fetch is
    patched, so nothing reaches it."""
    monkeypatch.setattr(autofill_module.settings, "steam_enabled", True)
    monkeypatch.setattr(autofill_module, "web_api_configured", lambda: True)


def _with_media(db_session, model, media_type, public_id, **columns):
    media = models.Media(
        media_type=media_type, public_id=public_id, display_name="Review links"
    )
    db_session.add(media)
    db_session.flush()
    entry = model(system_id=media.system_id, media_type=media_type, **columns)
    db_session.add(entry)
    db_session.flush()
    return entry


@pytest.fixture
def game(db_session):
    return _with_media(
        db_session,
        models.Game,
        "game",
        990101,
        game_name_en="Elden Ring",
        release_date="2022-02-25",
    )


@pytest.fixture
def h_game(db_session):
    return _with_media(
        db_session,
        models.HGame,
        "h-game",
        990102,
        h_game_name_en="Zvornik Links",
        h_game_name_jp="ズヴォルニク",
        release_date="2021",
    )


def _url(db_session, entry, value):
    row = find_main_source(db_session, entry.system_id, "reference", value)
    return row.url if row is not None else None


@pytest.fixture
def storefront(monkeypatch):
    """The storefront answers ELDEN_RING_STEAM for every region; the real
    mapper runs, so the url normalisation is exercised end to end."""
    state = {"us": dict(ELDEN_RING_STEAM)}

    monkeypatch.setattr(
        autofill_module,
        "fetch_steam_appdetails",
        lambda appid, cc="us": state["us"] if cc == "us" else None,
    )
    monkeypatch.setattr(autofill_module, "fetch_owned_games", lambda: {})
    monkeypatch.setattr(autofill_module, "fetch_player_achievements", lambda appid: None)
    return state


class TestMetacritic:
    def test_the_steam_answer_writes_the_canonical_link(self, db_session, game, storefront):
        game.steam_appid = 1245620

        autofill_game_from_steam(game, db_session)

        assert game.metacritic_score == 94
        assert _url(db_session, game, METACRITIC_VALUE) == ELDEN_RING_METACRITIC

    def test_an_h_game_gets_the_link_without_the_score_column(
        self, db_session, h_game, storefront
    ):
        h_game.steam_appid = 1245620

        autofill_game_from_steam(h_game, db_session)

        assert _url(db_session, h_game, METACRITIC_VALUE) == ELDEN_RING_METACRITIC

    def test_a_game_steam_has_no_metacritic_page_for_gets_no_row(
        self, db_session, game, storefront
    ):
        storefront["us"] = {"is_free": False}
        game.steam_appid = 1245620

        autofill_game_from_steam(game, db_session)

        assert _url(db_session, game, METACRITIC_VALUE) is None

    def test_a_hand_entered_row_is_left_alone(self, db_session, game, storefront):
        upsert_main_source(
            db_session,
            game.system_id,
            "reference",
            METACRITIC_VALUE,
            "https://www.metacritic.com/game/typed-by-hand/",
        )
        game.steam_appid = 1245620

        autofill_game_from_steam(game, db_session)

        assert (
            _url(db_session, game, METACRITIC_VALUE)
            == "https://www.metacritic.com/game/typed-by-hand/"
        )


class TestWiring:
    """The link is only worth anything where it actually runs."""

    @pytest.fixture
    def quiet_sources(self, monkeypatch):
        from app.services.domain import post_processing
        from app.services.pipelines import specs

        for module in (post_processing, specs):
            monkeypatch.setattr(module, "autofill_game_from_igdb", lambda e, db, **k: None)
            monkeypatch.setattr(module, "autofill_cover_from_steam", lambda e: None)
            monkeypatch.setattr(module, "autofill_cover_from_steam_header", lambda e: None)
            monkeypatch.setattr(module, "autofill_game_cover_from_igdb", lambda e: None)
            monkeypatch.setattr(module, "autofill_h_game_from_dlsite", lambda e, db: None)

    @pytest.mark.parametrize("kind", ["game", "h_game"])
    def test_replace_writes_the_link(self, request, db_session, storefront, quiet_sources, kind):
        from app.services.domain import post_processing

        entry = request.getfixturevalue(kind)
        entry.steam_appid = 1245620
        replace = (
            post_processing.apply_single_replace_game
            if kind == "game"
            else post_processing.apply_single_replace_h_game
        )

        replace(db_session, entry)

        assert _url(db_session, entry, METACRITIC_VALUE) == ELDEN_RING_METACRITIC

    @pytest.mark.parametrize("kind,spec_key", [("game", "game"), ("h_game", "h-game")])
    def test_fill_writes_the_link_for_a_queued_entry(
        self, request, db_session, storefront, quiet_sources, kind, spec_key
    ):
        from app.services.pipelines import specs

        entry = request.getfixturevalue(kind)
        entry.steam_appid = 1245620
        spec = specs.PIPELINES[spec_key]
        assert spec.fill_eligible(db_session, entry) is True

        spec.fill(db_session, entry)

        assert _url(db_session, entry, METACRITIC_VALUE) == ELDEN_RING_METACRITIC
