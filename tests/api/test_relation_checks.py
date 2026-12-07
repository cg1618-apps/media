"""
The Control Center's relation checks:

- Sequels Not Linked (`/check/sequels-not-linked`): in the franchises Seed
  Sequel Relations skips because they hold a relation, every neighbouring
  pair its rule finds with no relation of any kind between them;
- Relations Breaking the Pair Rules (`/check/relation-pair-rules`): every
  stored relation in a pair related more than once, and every DLC with a
  media entry that is not a Game or an H-Game at either end.

Each is read-only, logs nothing, is gated on manage.pipelines and leaves out
a row naming a media entry the session cannot see. Both are Calculate All
steps, report only: steps 11 and 12.

Every "not listed" assertion sits beside a row the same check does list, so
a check that lists nothing cannot pass them.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import json
import uuid

import pytest

from app import models
from app.services import calculation

UNLINKED = "/api/data-control/check/sequels-not-linked"
PAIR_RULES = "/api/data-control/check/relation-pair-rules"


def _ok(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


def _franchise(db, franchise_type="Anime", name=None):
    f = models.Franchise(
        system_id=uuid.uuid4(),
        franchise_type=franchise_type,
        franchise_name_en=name or f"Franchise {uuid.uuid4().hex[:6]}",
    )
    db.add(f)
    db.flush()
    return f


def _series(db, franchise):
    s = models.Series(
        system_id=uuid.uuid4(),
        franchise_id=franchise.system_id,
        series_name_en=f"Series {uuid.uuid4().hex[:6]}",
    )
    db.add(s)
    db.flush()
    return s


def _anime(db, franchise, season_part, series=None, name=None):
    a = models.Anime(
        system_id=uuid.uuid4(),
        franchise_id=franchise.system_id,
        series_id=series.system_id if series else None,
        anime_name_en=name or f"Anime {season_part} {uuid.uuid4().hex[:6]}",
        airing_type="TV",
        airing_status="Finished Airing",
        season_part=season_part,
    )
    db.add(a)
    db.flush()
    return a


def _entry(db, model, franchise, **fields):
    entry = model(system_id=uuid.uuid4(), franchise_id=franchise.system_id, **fields)
    db.add(entry)
    db.flush()
    return entry


def _relate(db, left, kind, right):
    """A stored row, written past the API's pair rules on purpose."""
    row = models.MediaRelation(
        system_id=uuid.uuid4(),
        from_type=left.media_row.media_type, from_id=left.system_id,
        relation_type=kind,
        to_type=right.media_row.media_type, to_id=right.system_id,
    )
    db.add(row)
    db.flush()
    return row


# ---------------------------------------------------------------------------
# Sequels not linked
# ---------------------------------------------------------------------------


@pytest.fixture
def curated(db_session):
    """
    A curated franchise: Season 1 - Season 2 linked by hand, Season 3 added
    after and not linked; a second series whose two seasons are joined by a
    Related row (any kind counts); a tied series, which gives no pairs.
    Beside it an uncurated franchise with two unlinked seasons, which the
    seed links and this check never lists.
    """
    f = _franchise(db_session, name="Curated Franchise")
    s = _series(db_session, f)
    s1 = _anime(db_session, f, "Season 1", s)
    s2 = _anime(db_session, f, "Season 2", s)
    s3 = _anime(db_session, f, "Season 3", s)
    _relate(db_session, s2, "sequel", s1)

    other = _series(db_session, f)
    o1 = _anime(db_session, f, "Season 1", other)
    o2 = _anime(db_session, f, "Season 2", other)
    # Stored the "wrong" way round: either direction counts as linked.
    _relate(db_session, o1, "related", o2)

    tied = _series(db_session, f)
    _anime(db_session, f, "Season 1", tied)
    _anime(db_session, f, "Season 1 Part 1", tied)
    _anime(db_session, f, "Season 2", tied)

    fresh = _franchise(db_session)
    fs = _series(db_session, fresh)
    _anime(db_session, fresh, "Season 1", fs)
    _anime(db_session, fresh, "Season 2", fs)
    return {"franchise": f, "s2": s2, "s3": s3}


def test_lists_the_unlinked_neighbours_of_a_curated_franchise(owner_client, curated):
    body = _ok(owner_client.get(UNLINKED))
    assert body["count"] == 1
    (row,) = body["rows"]
    assert row["franchise"]["system_id"] == str(curated["franchise"].system_id)
    assert row["franchise"]["name"] == "Curated Franchise"
    assert row["media_type"] == "anime"
    assert row["earlier"]["system_id"] == str(curated["s2"].system_id)
    assert row["later"]["system_id"] == str(curated["s3"].system_id)
    assert row["later"]["public_id"] == curated["s3"].public_id


def test_tv_shows_are_read_by_the_same_rule(owner_client, db_session):
    f = _franchise(db_session, "TV")
    s = _series(db_session, f)
    shows = [
        _entry(db_session, models.TVShows, f, series_id=s.system_id,
               tv_name_en=f"Show {n}", airing_type="TV", season_part=f"Season {n}")
        for n in (1, 2)
    ]
    # A relation to a third media entry makes the franchise curated.
    film = _entry(db_session, models.Movies, f, movie_name_en="Film")
    _relate(db_session, film, "spin_off", shows[0])

    rows = _ok(owner_client.get(UNLINKED))["rows"]
    assert [(r["media_type"], r["earlier"]["name"], r["later"]["name"]) for r in rows] == [
        ("tv-show", "Show 1", "Show 2"),
    ]


def test_hides_a_pair_the_mode_cannot_see(mode_client, db_session, nsfw_label, curated):
    db_session.add(models.MediaContentLabel(
        system_id=uuid.uuid4(),
        media_id=curated["s3"].system_id,
        label_id=nsfw_label.system_id,
    ))
    db_session.flush()
    assert _ok(mode_client("safe").get(UNLINKED))["count"] == 0
    # The mirror: a mode that shows the label still lists the pair.
    assert _ok(mode_client("unrestricted").get(UNLINKED))["count"] == 1


# ---------------------------------------------------------------------------
# Relations breaking the pair rules
# ---------------------------------------------------------------------------


@pytest.fixture
def breaking(db_session, sample_franchise):
    """
    One pair related twice (Alternative and Corresponding), a DLC between an
    anime and a game, and the mirrors: a DLC between two games, a DLC between
    a game and an h-game, and a pair related once.
    """
    a = _anime(db_session, sample_franchise, "Season 1", name="Aaa Anime")
    b = _anime(db_session, sample_franchise, "Season 2", name="Bbb Anime")
    alt = _relate(db_session, a, "alternative", b)
    cor = _relate(db_session, b, "corresponding", a)

    game = _entry(db_session, models.Game, sample_franchise, game_name_en="Base Game")
    dlc_game = _entry(db_session, models.Game, sample_franchise, game_name_en="DLC Game")
    h_game = _entry(db_session, models.HGame, sample_franchise, h_game_name_en="H DLC")
    bad_dlc = _relate(db_session, a, "dlc", game)
    _relate(db_session, dlc_game, "dlc", game)
    _relate(db_session, h_game, "dlc", game)

    once = _anime(db_session, sample_franchise, "Season 3", name="Ccc Anime")
    _relate(db_session, once, "sequel", b)
    return {"alt": alt, "cor": cor, "bad_dlc": bad_dlc, "a": a, "b": b}


def test_lists_pairs_related_more_than_once_and_dlc_off_games(owner_client, breaking):
    body = _ok(owner_client.get(PAIR_RULES))
    assert body["count"] == 3
    (pair,) = body["pairs"]
    assert (pair["a"]["name"], pair["b"]["name"]) == ("Aaa Anime", "Bbb Anime")
    assert {r["system_id"] for r in pair["relations"]} == {
        str(breaking["alt"].system_id), str(breaking["cor"].system_id),
    }
    assert {r["label"] for r in pair["relations"]} == {"Alternative", "Corresponding"}
    (dlc,) = body["dlc"]
    assert dlc["system_id"] == str(breaking["bad_dlc"].system_id)
    assert dlc["from"]["media_type"] == "anime"
    assert dlc["to"]["name"] == "Base Game"


def test_a_dlc_in_a_pair_related_twice_is_counted_once(owner_client, db_session, breaking):
    _relate(db_session, breaking["b"], "dlc", breaking["a"])
    body = _ok(owner_client.get(PAIR_RULES))
    assert len(body["pairs"][0]["relations"]) == 3
    assert len(body["dlc"]) == 2
    assert body["count"] == 4


def test_hides_a_rule_breaker_the_mode_cannot_see(mode_client, db_session, nsfw_label, breaking):
    db_session.add(models.MediaContentLabel(
        system_id=uuid.uuid4(),
        media_id=breaking["a"].system_id,
        label_id=nsfw_label.system_id,
    ))
    db_session.flush()
    assert _ok(mode_client("safe").get(PAIR_RULES))["count"] == 0
    assert _ok(mode_client("unrestricted").get(PAIR_RULES))["count"] == 3


# ---------------------------------------------------------------------------
# Both checks
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("route", [UNLINKED, PAIR_RULES])
def test_writes_no_log_row(owner_client, db_session, route):
    before = db_session.query(models.DataControlLog).count()
    _ok(owner_client.get(route))
    assert db_session.query(models.DataControlLog).count() == before


@pytest.mark.parametrize("route", [UNLINKED, PAIR_RULES])
def test_needs_manage_pipelines(user_client, owner_client, route):
    assert user_client.get(route).status_code in (401, 403)
    assert owner_client.get(route).status_code == 200


def test_calculate_all_reports_both(owner_client, curated, breaking):
    body = owner_client.post("/api/data-control/calculate/all").json()
    assert body["sequels_not_linked"] == 1
    assert body["relations_breaking_pair_rules"] == 3
    assert (
        "1 neighbouring season pair with no relation - see Sequels Not Linked."
        in body["message"]
    )
    assert (
        "3 relations breaking the pair rules - see Relations Breaking the Pair Rules."
        in body["message"]
    )


def test_calculate_all_says_nothing_when_both_are_clear(owner_client):
    body = owner_client.post("/api/data-control/calculate/all").json()
    assert body["sequels_not_linked"] == 0
    assert body["relations_breaking_pair_rules"] == 0
    assert "Sequels Not Linked" not in body["message"]
    assert "pair rules" not in body["message"]


def test_calculate_all_logs_both_as_steps(db_session, curated, breaking, monkeypatch):
    """The last two steps each log a row of their own, with their count."""
    for name in ("run_post_processing", "run_derive_ep_previous", "run_sync_cast"):
        monkeypatch.setattr(calculation, name, lambda db: {"counts": {}})
    monkeypatch.setattr(calculation, "run_seed_sequel_relations", lambda db: {
        "relations_created": 0, "franchises_seeded": 0, "groups_skipped_tied": 0,
    })
    monkeypatch.setattr(calculation, "run_sync_types", lambda db: {"owner_missing": 0})
    monkeypatch.setattr(calculation, "run_sync_character_display_names",
                        lambda db: {"counts": {}})
    monkeypatch.setattr(calculation, "bulk_check_cover_image",
                        lambda db: {"missing_count": 0, "should_use_count": 0})
    calculation.run_calculate_all(db_session)
    logged = db_session.query(models.DataControlLog).filter(
        models.DataControlLog.action_specific.in_(
            ["Sequels Not Linked", "Relations Breaking the Pair Rules"]
        )
    ).all()
    details = {r.action_specific: json.loads(r.details_json) for r in logged}
    assert details == {
        "Sequels Not Linked": {"sequels_not_linked": 1},
        "Relations Breaking the Pair Rules": {"relations_breaking_pair_rules": 3},
    }
