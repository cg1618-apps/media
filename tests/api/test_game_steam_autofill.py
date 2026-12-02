"""
autofill_game_from_steam: which columns it writes, and the two guards that
stop it overwriting a hand-typed number with a worse one.

The storefront and Web API calls are patched out - these tests lock down
behaviour, not the network layer.
"""

import uuid
from decimal import Decimal

import pytest

from app import models
from app.services.domain import autofill as autofill_module
from app.services.domain.autofill import autofill_game_from_steam
from app.services.fetch_report import collecting
from app.services.integrations.steam import RecordNotFound

MAPPED = {
    "metacritic_score": 96,
    "achievements_total": 42,
    "is_free": False,
    "price_original_us": Decimal("59.99"),
    "price_original_jp": Decimal("9000.00"),
    "price_original_tw": Decimal("1790.00"),
}


def make_game(db_session, **kwargs):
    game = models.Game(
        system_id=str(uuid.uuid4()),
        game_name_en="Test Game",
        **kwargs,
    )
    db_session.add(game)
    db_session.flush()
    return game


@pytest.fixture(autouse=True)
def steam_on(monkeypatch):
    """These tests describe an enabled integration with Web API credentials;
    pinned so a machine whose .env sets STEAM_ENABLED=false does not turn
    them green by doing nothing."""
    monkeypatch.setattr(autofill_module.settings, "steam_enabled", True)
    monkeypatch.setattr(autofill_module, "web_api_configured", lambda: True)


@pytest.fixture
def patched(monkeypatch):
    """Storefront answers for all three regions; the library reports 3 hours."""
    calls = {"appdetails": [], "achievements": 0}

    def fake_appdetails(appid, cc="us"):
        calls["appdetails"].append((appid, cc))
        return {"data": "irrelevant, the mapper is patched too"}

    def fake_achievements(appid):
        calls["achievements"] += 1
        return 7

    monkeypatch.setattr(autofill_module, "fetch_steam_appdetails", fake_appdetails)
    monkeypatch.setattr(autofill_module, "map_steam_to_game_data", lambda p: dict(MAPPED))
    monkeypatch.setattr(autofill_module, "fetch_owned_games", lambda: {1245620: 180})
    monkeypatch.setattr(autofill_module, "fetch_player_achievements", fake_achievements)
    return calls


class TestGating:
    def test_a_game_with_no_appid_makes_no_request_at_all(self, db_session, monkeypatch):
        def explode(*args, **kwargs):
            raise AssertionError("no appid means no Steam call")

        monkeypatch.setattr(autofill_module, "fetch_steam_appdetails", explode)
        game = make_game(db_session)

        autofill_game_from_steam(game, db_session)

        assert game.metacritic_score is None

    def test_all_three_regions_are_requested(self, db_session, patched):
        game = make_game(db_session, steam_appid=1245620)

        autofill_game_from_steam(game, db_session)

        assert [cc for _appid, cc in patched["appdetails"]] == ["us", "jp", "tw"]


class TestFillOnlyColumns:
    def test_the_list_price_is_written_when_empty(self, db_session, patched):
        game = make_game(db_session, steam_appid=1245620)

        autofill_game_from_steam(game, db_session)

        assert game.price_original_us == Decimal("59.99")
        assert game.price_original_jp == Decimal("9000.00")

    def test_a_hand_typed_list_price_is_kept(self, db_session, patched):
        game = make_game(
            db_session, steam_appid=1245620, price_original_us=Decimal("49.99")
        )

        autofill_game_from_steam(game, db_session)

        assert game.price_original_us == Decimal("49.99")

    def test_a_hand_typed_achievement_total_is_kept(self, db_session, patched):
        game = make_game(db_session, steam_appid=1245620, achievements_total=10)

        autofill_game_from_steam(game, db_session)

        assert game.achievements_total == 10


class TestOverwrittenColumns:
    def test_the_metacritic_score_is_rewritten(self, db_session, patched):
        game = make_game(db_session, steam_appid=1245620, metacritic_score=70)

        autofill_game_from_steam(game, db_session)

        assert game.metacritic_score == 96

    def test_the_metacritic_user_score_is_never_touched(self, db_session, patched):
        """Steam does not publish it; it stays whatever was typed."""
        game = make_game(db_session, steam_appid=1245620, metacritic_user_score=8.4)

        autofill_game_from_steam(game, db_session)

        assert game.metacritic_user_score == 8.4


class TestProgressGuards:
    def test_playtime_is_written_in_hours(self, db_session, patched):
        game = make_game(db_session, steam_appid=1245620)

        autofill_game_from_steam(game, db_session)

        assert game.hours_played == 3.0
        assert game.achievements_earned == 7

    def test_playtime_overwrites_a_hand_typed_value(self, db_session, patched):
        game = make_game(db_session, steam_appid=1245620, hours_played=1.0)

        autofill_game_from_steam(game, db_session)

        assert game.hours_played == 3.0

    def test_the_lock_stops_both_progress_writes(self, db_session, patched):
        """Owned on Steam, played on a console: 200 hours must survive."""
        game = make_game(
            db_session,
            steam_appid=1245620,
            hours_played=200.0,
            achievements_earned=30,
            steam_progress_sync=False,
        )

        autofill_game_from_steam(game, db_session)

        assert game.hours_played == 200.0
        assert game.achievements_earned == 30

    def test_the_lock_does_not_stop_prices_or_metacritic(self, db_session, patched):
        game = make_game(db_session, steam_appid=1245620, steam_progress_sync=False)

        autofill_game_from_steam(game, db_session)

        assert game.metacritic_score == 96
        assert game.price_original_us == Decimal("59.99")

    def test_zero_playtime_never_overwrites(self, db_session, monkeypatch, patched):
        """Owned but never launched on Steam. 42 hours were played elsewhere."""
        monkeypatch.setattr(autofill_module, "fetch_owned_games", lambda: {1245620: 0})
        game = make_game(db_session, steam_appid=1245620, hours_played=42.0)

        autofill_game_from_steam(game, db_session)

        assert game.hours_played == 42.0

    def test_an_unknown_achievement_count_never_overwrites(
        self, db_session, monkeypatch, patched
    ):
        """None is not zero: a private profile must not zero the column."""
        monkeypatch.setattr(
            autofill_module, "fetch_player_achievements", lambda appid: None
        )
        game = make_game(db_session, steam_appid=1245620, achievements_earned=12)

        autofill_game_from_steam(game, db_session)

        assert game.achievements_earned == 12


class TestFailureIsContained:
    def test_a_fetch_error_does_not_propagate(self, db_session, monkeypatch):
        def boom(appid, cc="us"):
            raise RuntimeError("Steam is down")

        monkeypatch.setattr(autofill_module, "fetch_steam_appdetails", boom)
        game = make_game(db_session, steam_appid=1245620)

        autofill_game_from_steam(game, db_session)  # must not raise

        assert game.metacritic_score is None

    def test_no_storefront_answer_writes_nothing(self, db_session, monkeypatch):
        monkeypatch.setattr(
            autofill_module, "fetch_steam_appdetails", lambda appid, cc="us": None
        )
        game = make_game(db_session, steam_appid=1245620)

        autofill_game_from_steam(game, db_session)

        assert game.metacritic_score is None


class TestFillIsFillOnly:
    """Fill (overwrite=False) writes the Metacritic score and the progress
    only where empty; Replace (the default) overwrites them."""

    def test_fill_keeps_a_metacritic_score(self, db_session, patched):
        game = make_game(db_session, steam_appid=1245620, metacritic_score=70)
        autofill_game_from_steam(game, db_session, overwrite=False)
        assert game.metacritic_score == 70

    def test_fill_writes_an_empty_metacritic_score(self, db_session, patched):
        game = make_game(db_session, steam_appid=1245620)
        autofill_game_from_steam(game, db_session, overwrite=False)
        assert game.metacritic_score == 96

    def test_fill_keeps_the_progress(self, db_session, patched):
        game = make_game(
            db_session, steam_appid=1245620, hours_played=1.0, achievements_earned=2
        )
        autofill_game_from_steam(game, db_session, overwrite=False)
        assert (game.hours_played, game.achievements_earned) == (1.0, 2)

    def test_fill_writes_empty_progress(self, db_session, patched):
        game = make_game(db_session, steam_appid=1245620)
        autofill_game_from_steam(game, db_session, overwrite=False)
        assert (game.hours_played, game.achievements_earned) == (3.0, 7)

    def test_replace_overwrites_the_progress(self, db_session, patched):
        """The mirror of test_fill_keeps_the_progress, same entry."""
        game = make_game(
            db_session, steam_appid=1245620, hours_played=1.0, achievements_earned=2
        )
        autofill_game_from_steam(game, db_session, overwrite=True)
        assert (game.hours_played, game.achievements_earned) == (3.0, 7)


class TestFailureReporting:
    def test_no_record_in_any_region_is_no_such_record(self, db_session, monkeypatch, patched):
        def delisted(appid, cc="us"):
            raise RecordNotFound(f"app {appid} ({cc})")

        monkeypatch.setattr(autofill_module, "fetch_steam_appdetails", delisted)
        with collecting() as report:
            autofill_game_from_steam(make_game(db_session, steam_appid=1), db_session)
        assert report.failures == ["Steam: fetch failed (no such record)"]

    def test_no_answer_is_unavailable(self, db_session, monkeypatch, patched):
        monkeypatch.setattr(
            autofill_module, "fetch_steam_appdetails", lambda appid, cc="us": None
        )
        with collecting() as report:
            autofill_game_from_steam(make_game(db_session, steam_appid=1), db_session)
        assert report.failures == ["Steam: fetch failed (unavailable)"]

    def test_exhausted_retries_are_unavailable(self, db_session, monkeypatch, patched):
        from tenacity import RetryError

        def exhausted(appid, cc="us"):
            raise RetryError(None)

        monkeypatch.setattr(autofill_module, "fetch_steam_appdetails", exhausted)
        with collecting() as report:
            autofill_game_from_steam(make_game(db_session, steam_appid=1), db_session)
        assert report.failures == ["Steam: fetch failed (unavailable)"]

    def test_one_region_without_a_record_is_not_a_failure(
        self, db_session, monkeypatch, patched
    ):
        def region_locked(appid, cc="us"):
            if cc == "jp":
                raise RecordNotFound("jp")
            return {"d": 1}

        monkeypatch.setattr(autofill_module, "fetch_steam_appdetails", region_locked)
        with collecting() as report:
            autofill_game_from_steam(make_game(db_session, steam_appid=1245620), db_session)
        assert report.reasons == []

    def test_missing_credentials_are_reported_when_progress_is_wanted(
        self, db_session, monkeypatch, patched
    ):
        monkeypatch.setattr(autofill_module, "web_api_configured", lambda: False)
        game = make_game(db_session, steam_appid=1245620)
        with collecting() as report:
            autofill_game_from_steam(game, db_session)
        assert report.failures == ["Steam: fetch failed (Web API credentials not set)"]
        assert game.metacritic_score == 96, "the storefront half still lands"

    def test_missing_credentials_are_not_reported_for_a_game_played_elsewhere(
        self, db_session, monkeypatch, patched
    ):
        """The mirror: steam_progress_sync False needs no credentials."""
        monkeypatch.setattr(autofill_module, "web_api_configured", lambda: False)
        game = make_game(db_session, steam_appid=1245620, steam_progress_sync=False)
        with collecting() as report:
            autofill_game_from_steam(game, db_session)
        assert report.reasons == []

    def test_an_unreachable_library_is_reported(self, db_session, monkeypatch, patched):
        monkeypatch.setattr(autofill_module, "fetch_owned_games", lambda: None)
        with collecting() as report:
            autofill_game_from_steam(make_game(db_session, steam_appid=1245620), db_session)
        assert report.failures == ["Steam: fetch failed (library unavailable)"]

    def test_a_good_fetch_reports_nothing(self, db_session, patched):
        with collecting() as report:
            autofill_game_from_steam(make_game(db_session, steam_appid=1245620), db_session)
        assert report.reasons == []

    def test_steam_switched_off_is_silent_and_asks_nothing(
        self, db_session, monkeypatch, patched
    ):
        """STEAM_ENABLED=false is Steam being off, not Steam failing."""
        monkeypatch.setattr(autofill_module.settings, "steam_enabled", False)
        monkeypatch.setattr(autofill_module, "web_api_configured", lambda: False)
        game = make_game(db_session, steam_appid=1245620)
        with collecting() as report:
            autofill_game_from_steam(game, db_session)
        assert report.reasons == []
        assert patched["appdetails"] == []
