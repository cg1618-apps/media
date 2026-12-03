"""
autofill_game_from_igdb: fill-only semantics, alias translation, DLC parenting.

The IGDB fetch and the cover download are both patched out - these tests lock
down behaviour, not the network layer.
"""

import uuid

import pytest
from tenacity import RetryError

from app import models
from app.services.domain import autofill as autofill_module
from app.services.domain.autofill import autofill_game_from_igdb, autofill_igdb_id_from_link
from app.services.domain.credits import credit_names, tag_values
from app.services.fetch_report import collecting
from app.services.integrations.igdb import RecordNotFound
from app.utils.game_vocabulary import seed_game_vocabulary

MAPPED = {
    "summary": "A vast world.",
    "release_date": "2022-02-25",
    "cover_image_url": "https://images.igdb.com/big.jpg",
    "developers": ["FromSoftware"],
    "publishers": ["Bandai Namco"],
    "genres": ["Role-playing (RPG)"],
    "themes": ["Fantasy"],
    "game_modes": ["Single player"],
    "platforms": ["PlayStation 4", "PlayStation 5", "PC (Microsoft Windows)"],
    "parent_igdb_id": None,
}


@pytest.fixture(autouse=True)
def vocabulary(db_session):
    seed_game_vocabulary(db_session)
    db_session.flush()


@pytest.fixture
def patched(monkeypatch):
    calls = {"download": []}
    monkeypatch.setattr(
        autofill_module, "fetch_igdb_game", lambda igdb_id: {"id": igdb_id}
    )
    monkeypatch.setattr(
        autofill_module, "map_igdb_to_game_data", lambda raw: dict(MAPPED)
    )
    monkeypatch.setattr(
        autofill_module,
        "download_cover_image",
        lambda url, owner_type, sid: calls["download"].append(url) or "stored.jpg",
    )
    return calls


def make_game(db_session, **kwargs):
    defaults = dict(system_id=uuid.uuid4(), game_name_en="Elden Ring", igdb_id=1029)
    defaults.update(kwargs)
    game = models.Game(**defaults)
    db_session.add(game)
    db_session.flush()
    return game


def test_fills_every_blank_column(db_session, patched):
    game = make_game(db_session)
    autofill_game_from_igdb(game, db_session)
    assert game.release_date == "2022-02-25"
    assert game.cover_image_file == "stored.jpg"


def test_igdb_writes_no_completion_time(db_session, patched):
    """The three times are HowLongToBeat's; IGDB leaves them blank."""
    game = make_game(db_session)
    autofill_game_from_igdb(game, db_session)
    assert (game.hltb_main, game.hltb_main_extra, game.hltb_completionist) == (
        None,
        None,
        None,
    )


def test_does_not_overwrite_what_the_user_typed(db_session, patched):
    game = make_game(db_session, release_date="2021")
    autofill_game_from_igdb(game, db_session)
    assert game.release_date == "2021"


def test_never_touches_the_english_name(db_session, patched):
    game = make_game(db_session, game_name_en="ER (shorthand)")
    autofill_game_from_igdb(game, db_session)
    assert game.game_name_en == "ER (shorthand)"


def test_igdb_english_is_translated_through_the_alias_table(db_session, patched):
    game = make_game(db_session)
    autofill_game_from_igdb(game, db_session)
    assert tag_values(db_session, game.system_id, "game_genre") == ["角色扮演"]
    assert tag_values(db_session, game.system_id, "game_theme") == ["奇幻"]


def test_an_igdb_platform_tags_its_family_and_its_console(db_session, patched):
    """
    PS4 and PS5 share one PlayStation tag, each with its own console tag;
    the duplicate family is dropped. The main platforms are stored first, in
    the fixed order: IGDB lists "PlayStation 4", "PlayStation 5",
    "PC (Microsoft Windows)", and PC still goes ahead of PlayStation.
    """
    game = make_game(db_session)
    autofill_game_from_igdb(game, db_session)
    assert tag_values(db_session, game.system_id, "game_platform") == [
        "PC",
        "PlayStation",
        "PS4",
        "PS5",
        "Windows",
    ]


def test_an_unmatched_igdb_value_is_skipped_not_stored_raw(
    db_session, patched, monkeypatch, caplog
):
    """A new IGDB genre must surface as a gap to fill, never as English data."""
    patched_map = dict(MAPPED, genres=["Roguelite"])
    monkeypatch.setattr(
        autofill_module, "map_igdb_to_game_data", lambda raw: dict(patched_map)
    )
    game = make_game(db_session)
    autofill_game_from_igdb(game, db_session)
    assert tag_values(db_session, game.system_id, "game_genre") == []
    assert "Roguelite" in caplog.text


def _companies(db_session):
    studio = models.Studio(name_en="FromSoftware")
    publisher = models.Publisher(name_en="Bandai Namco")
    db_session.add_all([studio, publisher])
    db_session.flush()
    return studio, publisher


def test_an_existing_developer_and_publisher_are_credited(db_session, patched):
    _, publisher = _companies(db_session)
    game = make_game(db_session)
    autofill_game_from_igdb(game, db_session)
    assert credit_names(db_session, game.system_id, "studio") == ["FromSoftware"]
    assert credit_names(db_session, game.system_id, "publisher") == [
        "Bandai Namco"
    ]
    # Crediting still offers the publisher on game.
    db_session.refresh(publisher)
    assert "game" in {s.scope for s in publisher.scopes}


def test_igdb_never_creates_a_developer_or_publisher(
    db_session, patched, monkeypatch, caplog
):
    """An unknown name is skipped and logged; the known one beside it is
    credited, so an empty credit proves the skip and not an empty table."""
    _companies(db_session)
    monkeypatch.setattr(
        autofill_module,
        "map_igdb_to_game_data",
        lambda raw: dict(
            MAPPED,
            developers=["FromSoftware", "Zvornik Unknown Dev"],
            publishers=["Zvornik Unknown Pub", "Bandai Namco"],
        ),
    )
    studios = db_session.query(models.Studio).count()
    publishers = db_session.query(models.Publisher).count()

    game = make_game(db_session)
    autofill_game_from_igdb(game, db_session)

    assert credit_names(db_session, game.system_id, "studio") == ["FromSoftware"]
    assert credit_names(db_session, game.system_id, "publisher") == ["Bandai Namco"]
    assert db_session.query(models.Studio).count() == studios
    assert db_session.query(models.Publisher).count() == publishers
    assert "Zvornik Unknown Dev" in caplog.text
    assert "Zvornik Unknown Pub" in caplog.text


def test_an_ambiguous_igdb_developer_is_skipped_not_guessed(
    db_session, patched, monkeypatch, caplog
):
    _companies(db_session)
    db_session.add_all(
        [models.Studio(name_en="Zvornik Twin"), models.Studio(name_jp="Zvornik Twin")]
    )
    db_session.flush()
    monkeypatch.setattr(
        autofill_module,
        "map_igdb_to_game_data",
        lambda raw: dict(MAPPED, developers=["Zvornik Twin", "FromSoftware"]),
    )
    game = make_game(db_session)
    autofill_game_from_igdb(game, db_session)
    assert credit_names(db_session, game.system_id, "studio") == ["FromSoftware"]
    assert "Zvornik Twin" in caplog.text


def test_a_dlc_is_linked_to_a_base_game_already_in_the_database(
    db_session, patched, monkeypatch
):
    base = make_game(db_session, game_name_en="Elden Ring", igdb_id=1029)
    monkeypatch.setattr(
        autofill_module,
        "map_igdb_to_game_data",
        lambda raw: dict(MAPPED, parent_igdb_id=1029),
    )
    dlc = make_game(
        db_session,
        game_name_en="Shadow of the Erdtree",
        igdb_id=2000,
        game_type="DLC",
    )
    autofill_game_from_igdb(dlc, db_session)
    assert dlc.base_game_id == base.system_id


def test_a_base_game_is_never_given_igdbs_parent(db_session, patched, monkeypatch):
    """
    IGDB sets parent_game on a remaster or an edition too - Spider-Man
    Remastered names Spider-Man - but a Base Game with a parent violates
    ck_games_base_no_parent, and the failed flush rolls back the whole fill,
    cover included. The parent row in the database is what makes this bite;
    the DLC test above is its mirror.
    """
    make_game(db_session, game_name_en="Marvel's Spider-Man", igdb_id=19565)
    monkeypatch.setattr(
        autofill_module,
        "map_igdb_to_game_data",
        lambda raw: dict(MAPPED, parent_igdb_id=19565),
    )
    remaster = make_game(
        db_session,
        game_name_en="Marvel's Spider-Man Remastered",
        igdb_id=138949,
        game_type="Base Game",
    )
    autofill_game_from_igdb(remaster, db_session)
    db_session.flush()
    assert remaster.base_game_id is None
    assert remaster.cover_image_file == "stored.jpg"


def test_an_unknown_parent_leaves_base_game_id_null(db_session, patched, monkeypatch):
    monkeypatch.setattr(
        autofill_module,
        "map_igdb_to_game_data",
        lambda raw: dict(MAPPED, parent_igdb_id=999999),
    )
    dlc = make_game(db_session, igdb_id=2000, game_type="DLC")
    autofill_game_from_igdb(dlc, db_session)
    assert dlc.base_game_id is None


def test_does_nothing_without_an_igdb_id(db_session, patched):
    game = make_game(db_session, igdb_id=None)
    autofill_game_from_igdb(game, db_session)
    assert game.release_date is None


def test_swallows_fetch_errors_so_one_bad_entry_cannot_abort_a_run(
    db_session, monkeypatch, patched
):
    def boom(_id):
        raise RuntimeError("IGDB is down")

    monkeypatch.setattr(autofill_module, "fetch_igdb_game", boom)
    autofill_game_from_igdb(make_game(db_session), db_session)  # must not raise


def test_the_steam_appid_and_link_are_written_from_igdb(db_session, patched, monkeypatch):
    monkeypatch.setattr(
        autofill_module,
        "map_igdb_to_game_data",
        lambda raw: dict(
            MAPPED,
            steam_appid=1245620,
            steam_link="https://store.steampowered.com/app/1245620/",
        ),
    )
    game = make_game(db_session, igdb_id=119133)

    autofill_game_from_igdb(game, db_session)

    assert game.steam_appid == 1245620
    assert game.steam_link == "https://store.steampowered.com/app/1245620/"


def test_a_hand_typed_steam_link_is_not_replaced_by_igdb(db_session, patched, monkeypatch):
    """Fill-only: the admin's link is the identity, exactly as igdb_link is."""
    monkeypatch.setattr(
        autofill_module,
        "map_igdb_to_game_data",
        lambda raw: dict(
            MAPPED,
            steam_appid=999,
            steam_link="https://store.steampowered.com/app/999/",
        ),
    )
    game = make_game(
        db_session,
        igdb_id=119133,
        steam_link="https://store.steampowered.com/app/1245620/",
    )

    autofill_game_from_igdb(game, db_session)

    assert game.steam_link == "https://store.steampowered.com/app/1245620/"
    assert game.steam_appid is None, (
        "IGDB's appid must not be paired with a link that names another app"
    )


def test_a_hand_typed_appid_is_not_given_igdbs_link(db_session, patched, monkeypatch):
    """The mirror case: the pair is adopted only when BOTH are empty."""
    monkeypatch.setattr(
        autofill_module,
        "map_igdb_to_game_data",
        lambda raw: dict(
            MAPPED,
            steam_appid=999,
            steam_link="https://store.steampowered.com/app/999/",
        ),
    )
    game = make_game(
        db_session,
        igdb_id=119133,
        steam_appid=1245620,
    )

    autofill_game_from_igdb(game, db_session)

    assert game.steam_appid == 1245620
    assert game.steam_link is None


def test_a_game_with_no_steam_presence_keeps_null_columns(db_session, patched):
    """MAPPED carries no steam keys, which is the console-only case."""
    game = make_game(db_session, igdb_id=119133)

    autofill_game_from_igdb(game, db_session)

    assert game.steam_appid is None
    assert game.steam_link is None


def test_extracting_ids_reads_both_links(db_session):
    from app.services.domain.derivation import apply_extract_game_ids

    game = make_game(
        db_session,
        igdb_link="https://api.igdb.com/v4/games/119133",
        steam_link="https://store.steampowered.com/app/1245620/",
    )

    apply_extract_game_ids(game)

    assert game.igdb_id == 119133
    assert game.steam_appid == 1245620


class TestCompanyWarnings:
    """A studio or publisher IGDB names that matches no company, or several,
    is skipped with a warning on the result, not only a log line."""

    def test_an_unknown_company_is_a_warning(self, db_session, patched, monkeypatch):
        _companies(db_session)
        monkeypatch.setattr(
            autofill_module,
            "map_igdb_to_game_data",
            lambda raw: dict(
                MAPPED,
                developers=["FromSoftware", "Zvornik Unknown Dev"],
                publishers=["Zvornik Unknown Pub", "Bandai Namco"],
            ),
        )
        with collecting() as report:
            autofill_game_from_igdb(make_game(db_session), db_session)
        assert report.failures == []
        assert report.warnings == [
            "IGDB: 'Zvornik Unknown Dev' matches no studio; not credited",
            "IGDB: 'Zvornik Unknown Pub' matches no publisher; not credited",
        ]

    def test_an_ambiguous_company_is_a_warning(self, db_session, patched, monkeypatch):
        _companies(db_session)
        db_session.add_all(
            [models.Studio(name_en="Zvornik Twin"), models.Studio(name_jp="Zvornik Twin")]
        )
        db_session.flush()
        monkeypatch.setattr(
            autofill_module,
            "map_igdb_to_game_data",
            lambda raw: dict(MAPPED, developers=["Zvornik Twin", "FromSoftware"]),
        )
        with collecting() as report:
            autofill_game_from_igdb(make_game(db_session), db_session)
        assert report.warnings == [
            "IGDB: 'Zvornik Twin' matches several studios; not credited"
        ]

    def test_companies_that_all_match_warn_nothing(self, db_session, patched):
        """The mirror: the same fixture credited cleanly is silent."""
        _companies(db_session)
        with collecting() as report:
            autofill_game_from_igdb(make_game(db_session), db_session)
        assert report.reasons == []


class TestFailureReporting:
    def test_an_unknown_id_is_no_such_record(self, db_session, patched, monkeypatch):
        def missing(igdb_id):
            raise RecordNotFound(f"game {igdb_id}")

        monkeypatch.setattr(autofill_module, "fetch_igdb_game", missing)
        with collecting() as report:
            autofill_game_from_igdb(make_game(db_session), db_session)
        assert report.failures == ["IGDB: fetch failed (no such record)"]

    def test_igdb_answering_nothing_is_unavailable(self, db_session, patched, monkeypatch):
        monkeypatch.setattr(autofill_module, "fetch_igdb_game", lambda igdb_id: None)
        with collecting() as report:
            autofill_game_from_igdb(make_game(db_session), db_session)
        assert report.failures == ["IGDB: fetch failed (unavailable)"]

    def test_exhausted_retries_are_unavailable(self, db_session, patched, monkeypatch):
        def exhausted(igdb_id):
            raise RetryError(None)

        monkeypatch.setattr(autofill_module, "fetch_igdb_game", exhausted)
        with collecting() as report:
            autofill_game_from_igdb(make_game(db_session), db_session)
        assert report.failures == ["IGDB: fetch failed (unavailable)"]

    def test_a_game_with_no_igdb_id_reports_nothing(self, db_session, patched, monkeypatch):
        """The mirror: no id, nothing asked, nothing to report - even with a
        fetch that would have failed."""
        monkeypatch.setattr(autofill_module, "fetch_igdb_game", lambda igdb_id: None)
        with collecting() as report:
            autofill_game_from_igdb(make_game(db_session, igdb_id=None), db_session)
        assert report.reasons == []

    def test_a_good_fetch_reports_nothing(self, db_session, patched):
        _companies(db_session)
        with collecting() as report:
            autofill_game_from_igdb(make_game(db_session), db_session)
        assert report.failures == []


class TestIdFromLink:
    """An entry with an IGDB link and no id gets the id by the link's slug."""

    @pytest.fixture
    def slugs(self, monkeypatch):
        state = {"calls": [], "answer": 119133}

        def fake(slug):
            state["calls"].append(slug)
            answer = state["answer"]
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(autofill_module, "fetch_igdb_id_by_slug", fake)
        return state

    def test_the_id_is_looked_up_by_the_slug(self, db_session, slugs):
        game = make_game(
            db_session, igdb_id=None, igdb_link="https://www.igdb.com/games/elden-ring"
        )
        autofill_igdb_id_from_link(game)
        assert game.igdb_id == 119133
        assert slugs["calls"] == ["elden-ring"]

    def test_an_entry_with_an_id_asks_nothing(self, db_session, slugs):
        game = make_game(
            db_session, igdb_id=1029, igdb_link="https://www.igdb.com/games/elden-ring"
        )
        autofill_igdb_id_from_link(game)
        assert game.igdb_id == 1029
        assert slugs["calls"] == []

    def test_a_link_with_no_slug_asks_nothing(self, db_session, slugs):
        game = make_game(db_session, igdb_id=None, igdb_link="https://example.com/x")
        autofill_igdb_id_from_link(game)
        assert game.igdb_id is None
        assert slugs["calls"] == []

    def test_an_unknown_slug_is_reported(self, db_session, slugs):
        slugs["answer"] = RecordNotFound("slug")
        game = make_game(
            db_session, igdb_id=None, igdb_link="https://www.igdb.com/games/nope"
        )
        with collecting() as report:
            autofill_igdb_id_from_link(game)
        assert game.igdb_id is None
        assert report.failures == ["IGDB: fetch failed (no such record)"]

    def test_an_unreachable_igdb_is_reported(self, db_session, slugs):
        slugs["answer"] = None
        game = make_game(
            db_session, igdb_id=None, igdb_link="https://www.igdb.com/games/elden-ring"
        )
        with collecting() as report:
            autofill_igdb_id_from_link(game)
        assert report.failures == ["IGDB: fetch failed (unavailable)"]
