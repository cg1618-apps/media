"""
The Metacritic and HowLongToBeat reference rows on a game and an h-game.

Both are display-only links, so - like SteamDB - they are media_source
reference rows rather than columns, and both are fill-only: a hand-entered
row wins. Metacritic's url rides on the Steam storefront answer the Steam
autofill already fetches; HowLongToBeat's comes from the site's own search,
kept only for a confident match, and the same search result supplies the
three completion times.

Every fetch is patched out - these tests lock down behaviour, not the
network layer.
"""

import pytest

from app import models
from app.services.domain import autofill as autofill_module
from app.services.domain.autofill import autofill_game_from_steam, autofill_hltb_source
from app.services.domain.sources import find_main_source, upsert_main_source
from app.services.fetch_report import collecting
from app.services.integrations.hltb import HLTBUnavailable
from app.utils.source_fields import HOWLONGTOBEAT_VALUE, METACRITIC_VALUE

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
    """Steam and HowLongToBeat switched on, as on a machine that uses them;
    every fetch is patched, so nothing reaches either."""
    monkeypatch.setattr(autofill_module.settings, "steam_enabled", True)
    monkeypatch.setattr(autofill_module.settings, "hltb_enabled", True)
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


ELDEN_RING_HLTB = {
    "game_id": 68151,
    "game_name": "Elden Ring",
    "comp_main": 216000,  # 60.0 h
    "comp_plus": 360000,  # 100.0 h
    "comp_100": 482400,  # 134.0 h
}


@pytest.fixture
def hltb(monkeypatch):
    """find_hltb_game, recorded; answers `state["answer"]` - a record, None,
    or an exception to raise."""
    state = {"answer": dict(ELDEN_RING_HLTB), "calls": []}

    def fake_find(term, names, year, game_id=None):
        state["calls"].append((term, list(names), year, game_id))
        answer = state["answer"]
        if isinstance(answer, Exception):
            raise answer
        return answer

    monkeypatch.setattr(autofill_module, "find_hltb_game", fake_find)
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


class TestHowLongToBeat:
    def test_a_confident_match_writes_the_game_page(self, db_session, game, hltb):
        assert autofill_hltb_source(game, db_session) is True

        assert _url(db_session, game, HOWLONGTOBEAT_VALUE) == "https://howlongtobeat.com/game/68151"
        assert hltb["calls"] == [("Elden Ring", ["Elden Ring"], 2022, None)]

    def test_no_confident_match_writes_no_row(self, db_session, game, hltb):
        hltb["answer"] = None

        assert autofill_hltb_source(game, db_session) is False
        assert _url(db_session, game, HOWLONGTOBEAT_VALUE) is None

    def test_a_game_with_no_latin_name_is_not_looked_up(self, db_session, game, hltb):
        game.game_name_en = None
        game.game_name_cn = "艾爾登法環"

        assert autofill_hltb_source(game, db_session) is False
        assert hltb["calls"] == []

    def test_the_roman_and_alt_names_join_the_match(self, db_session, game, hltb):
        game.game_name_en = None
        game.game_name_roman = "Erudo Ringu"
        game.game_name_alt = "ER, Elden Ring"
        game.game_name_jp = "エルデンリング"
        game.release_date = None

        autofill_hltb_source(game, db_session)

        assert hltb["calls"] == [
            ("Erudo Ringu", ["Erudo Ringu", "ER", "Elden Ring", "エルデンリング"], None, None)
        ]

    def test_an_h_game_is_looked_up_on_its_own_names(self, db_session, h_game, hltb):
        assert autofill_hltb_source(h_game, db_session) is True

        assert hltb["calls"] == [("Zvornik Links", ["Zvornik Links", "ズヴォルニク"], 2021, None)]
        assert _url(db_session, h_game, HOWLONGTOBEAT_VALUE) == "https://howlongtobeat.com/game/68151"
        assert h_game.hltb_main == 60.0

    def test_switched_off_asks_nothing_and_remembers_no_miss(
        self, db_session, game, hltb, monkeypatch
    ):
        monkeypatch.setattr(autofill_module.settings, "hltb_enabled", False)
        hltb["answer"] = None

        assert autofill_hltb_source(game, db_session) is False
        assert hltb["calls"] == []
        assert game.hltb_missed_at is None


class TestTimes:
    """The three times come off the matched search result: Replace
    overwrites them, Fill writes them only where empty; 0 is no data."""

    def test_a_match_writes_the_three_times_in_hours(self, db_session, game, hltb):
        autofill_hltb_source(game, db_session)

        assert (game.hltb_main, game.hltb_main_extra, game.hltb_completionist) == (
            60.0,
            100.0,
            134.0,
        )

    def test_replace_overwrites_the_times(self, db_session, game, hltb):
        game.hltb_main, game.hltb_main_extra, game.hltb_completionist = 1.0, 2.0, 3.0

        autofill_hltb_source(game, db_session, overwrite=True)

        assert (game.hltb_main, game.hltb_main_extra, game.hltb_completionist) == (
            60.0,
            100.0,
            134.0,
        )

    def test_fill_keeps_a_time_and_fills_the_empty_ones(self, db_session, game, hltb):
        """The mirror of the test above, same answer."""
        game.hltb_main = 1.0

        autofill_hltb_source(game, db_session, overwrite=False)

        assert (game.hltb_main, game.hltb_main_extra, game.hltb_completionist) == (
            1.0,
            100.0,
            134.0,
        )

    def test_zero_is_never_written(self, db_session, game, hltb):
        hltb["answer"] = dict(ELDEN_RING_HLTB, comp_100=0)
        game.hltb_completionist = 90.0

        autofill_hltb_source(game, db_session, overwrite=True)

        assert game.hltb_completionist == 90.0

    def test_the_link_row_stays_fill_only(self, db_session, game, hltb):
        """A stored link is kept even on Replace; the times come from the
        result with the stored link's id."""
        upsert_main_source(
            db_session, game.system_id, "reference", HOWLONGTOBEAT_VALUE,
            "https://howlongtobeat.com/game/68151",
        )

        assert autofill_hltb_source(game, db_session) is False
        assert hltb["calls"][0][3] == 68151
        assert game.hltb_main == 60.0
        assert _url(db_session, game, HOWLONGTOBEAT_VALUE) == "https://howlongtobeat.com/game/68151"

    def test_a_stored_link_missing_from_the_results_keeps_everything(
        self, db_session, game, hltb
    ):
        """Not a failure, not a miss: what is stored stays."""
        upsert_main_source(
            db_session, game.system_id, "reference", HOWLONGTOBEAT_VALUE,
            "https://howlongtobeat.com/game/1",
        )
        game.hltb_main = 5.0
        hltb["answer"] = None

        with collecting() as report:
            autofill_hltb_source(game, db_session)

        assert report.reasons == []
        assert game.hltb_main == 5.0
        assert game.hltb_missed_at is None
        assert _url(db_session, game, HOWLONGTOBEAT_VALUE) == "https://howlongtobeat.com/game/1"

    def test_fill_asks_nothing_for_a_game_with_a_link_and_every_time(
        self, db_session, game, hltb
    ):
        upsert_main_source(
            db_session, game.system_id, "reference", HOWLONGTOBEAT_VALUE,
            "https://howlongtobeat.com/game/68151",
        )
        game.hltb_main, game.hltb_main_extra, game.hltb_completionist = 1.0, 2.0, 3.0

        autofill_hltb_source(game, db_session, overwrite=False)

        assert hltb["calls"] == []


class TestFailures:
    """A search that could not be made is a failure; one that found nothing
    is a miss, and is not reported."""

    def test_a_failed_search_is_reported(self, db_session, game, hltb):
        hltb["answer"] = HLTBUnavailable("rate limited (429)")

        with collecting() as report:
            assert autofill_hltb_source(game, db_session) is False

        assert report.failures == ["HowLongToBeat: fetch failed (rate limited (429))"]
        assert game.hltb_missed_at is None, "a failure is not a miss"

    def test_a_miss_is_not_reported(self, db_session, game, hltb):
        hltb["answer"] = None

        with collecting() as report:
            autofill_hltb_source(game, db_session)

        assert report.reasons == []
        assert game.hltb_missed_at is not None


class TestMissPolicy:
    """
    A miss is stored on the entry (hltb_missed_at): Fill does not ask again,
    Replace does, and a match clears it.
    """

    def test_a_miss_is_stamped(self, db_session, game, hltb):
        hltb["answer"] = None
        autofill_hltb_source(game, db_session, overwrite=False)
        assert game.hltb_missed_at is not None

    def test_fill_does_not_repeat_a_miss(self, db_session, game, hltb):
        hltb["answer"] = None
        autofill_hltb_source(game, db_session, overwrite=False)

        autofill_hltb_source(game, db_session, overwrite=False)

        assert len(hltb["calls"]) == 1

    def test_replace_retries_a_miss_and_a_match_clears_it(self, db_session, game, hltb):
        hltb["answer"] = None
        autofill_hltb_source(game, db_session, overwrite=False)
        hltb["answer"] = dict(ELDEN_RING_HLTB)

        assert autofill_hltb_source(game, db_session) is True
        assert len(hltb["calls"]) == 2
        assert game.hltb_missed_at is None

    def test_fill_asks_for_a_game_that_never_missed(self, db_session, game, hltb):
        """The mirror of the first test: the stamp is per game, not global."""
        assert autofill_hltb_source(game, db_session, overwrite=False) is True
        assert len(hltb["calls"]) == 1


class TestTheSavePath:
    """
    A save fetches nothing, HowLongToBeat included. The Autofill button (the
    single Replace route) is where the search runs, and it retries a game
    whose lookup already missed.

    The game is created with a name only, so IGDB and Steam have nothing to
    key on and the HowLongToBeat search is the only fetch Autofill makes.
    """

    def test_a_save_asks_nothing_and_autofill_retries_a_miss(
        self, owner_client, hltb, franchise_for
    ):
        hltb["answer"] = None

        franchise_id = str(franchise_for("game").system_id)
        created = owner_client.post(
            "/api/game/", json={"game_name_en": "Miss Sentinel", "franchise_id": franchise_id}
        )
        assert created.status_code == 201, created.text
        game_id = created.json()["system_id"]
        updated = owner_client.put(
            f"/api/game/{game_id}",
            json={"game_name_en": "Miss Sentinel", "franchise_id": franchise_id},
        )
        assert updated.status_code == 200, updated.text
        assert hltb["calls"] == []

        for expected in (1, 2):
            autofill = owner_client.post(f"/api/data-control/replace/game/{game_id}")
            assert autofill.status_code == 200, autofill.text
            assert len(hltb["calls"]) == expected

    def test_a_miss_is_saved_with_the_entry(self, owner_client, db_session, hltb, franchise_for):
        hltb["answer"] = None
        created = owner_client.post(
            "/api/game/",
            json={"game_name_en": "Miss Stamp", "franchise_id": str(franchise_for("game").system_id)},
        )
        game_id = created.json()["system_id"]

        owner_client.post(f"/api/data-control/replace/game/{game_id}")

        from app import models

        stored = db_session.get(models.Game, game_id)
        db_session.refresh(stored)
        assert stored.hltb_missed_at is not None


class TestWiring:
    """Both links are only worth anything where they actually run."""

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
    def test_replace_writes_both(self, request, db_session, storefront, hltb, quiet_sources, kind):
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
        assert _url(db_session, entry, HOWLONGTOBEAT_VALUE) == "https://howlongtobeat.com/game/68151"

    @pytest.mark.parametrize("kind,spec_key", [("game", "game"), ("h_game", "h-game")])
    def test_fill_writes_both_for_a_queued_entry(
        self, request, db_session, storefront, hltb, quiet_sources, kind, spec_key
    ):
        from app.services.pipelines import specs

        entry = request.getfixturevalue(kind)
        entry.steam_appid = 1245620
        spec = specs.PIPELINES[spec_key]
        assert spec.fill_eligible(db_session, entry) is True

        spec.fill(db_session, entry)

        assert _url(db_session, entry, METACRITIC_VALUE) == ELDEN_RING_METACRITIC
        assert _url(db_session, entry, HOWLONGTOBEAT_VALUE) == "https://howlongtobeat.com/game/68151"

    @pytest.mark.parametrize("kind,spec_key", [("game", "game"), ("h_game", "h-game")])
    def test_fill_selects_an_entry_whose_times_are_empty(
        self, request, db_session, hltb, kind, spec_key
    ):
        from app.services.pipelines import specs

        entry = request.getfixturevalue(kind)
        spec = specs.PIPELINES[spec_key]
        assert spec.fill_eligible(db_session, entry) is True

        entry.hltb_missed_at = __import__("datetime").datetime(2026, 12, 1)
        assert spec.fill_eligible(db_session, entry) is False, "a miss is not asked again"

    def test_fill_skips_a_complete_entry(self, db_session, game, hltb):
        """The mirror: link and every time present - nothing to look up."""
        from app.services.pipelines import specs

        upsert_main_source(
            db_session, game.system_id, "reference", HOWLONGTOBEAT_VALUE,
            "https://howlongtobeat.com/game/68151",
        )
        game.hltb_main, game.hltb_main_extra, game.hltb_completionist = 1.0, 2.0, 3.0
        assert specs.PIPELINES["game"].fill_eligible(db_session, game) is False

    def test_fill_does_not_repeat_a_miss_but_replace_does(
        self, db_session, game, storefront, hltb, quiet_sources
    ):
        from app.services.domain import post_processing
        from app.services.pipelines import specs

        hltb["answer"] = None
        spec = specs.PIPELINES["game"]
        spec.fill(db_session, game)
        spec.fill(db_session, game)
        assert len(hltb["calls"]) == 1

        post_processing.apply_single_replace_game(db_session, game)
        assert len(hltb["calls"]) == 2
