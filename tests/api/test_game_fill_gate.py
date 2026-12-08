"""Which games Fill picks up."""

import uuid
from datetime import datetime

from app import models
from app.services.domain.credits import replace_credit_targets
from app.services.pipelines.specs import PIPELINES


def eligible(db, game):
    return PIPELINES["game"].fill_eligible(db, game)


def recorded(db, game):
    """The game stored, with IGDB's values already recorded and its studio
    and 發行商 credited, each with an IGDB id - so the source-value and credit clauses admit
    nothing and a test sees the clause it is about."""
    db.add(game)
    db.flush()
    for number, model, role in ((1, models.Studio, "studio"), (2, models.Publisher, "publisher")):
        company = model(name_en=f"{role} {game.system_id}", igdb_id=number)
        db.add(company)
        db.flush()
        replace_credit_targets(db, game.system_id, role, [company])
    db.add(
        models.SourceValue(
            media_id=game.system_id, media_type="game", source="igdb",
            kind="genre", value="Adventure",
        )
    )
    db.flush()
    return game


# HowLongToBeat already missed, so the HowLongToBeat clause admits nothing
# and a test sees the clause it is about.
MISSED = datetime(2026, 12, 1)


def test_a_game_with_no_igdb_id_is_skipped(db_session):
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Manual", hltb_missed_at=MISSED)
    assert eligible(db_session, game) is False


def test_an_igdb_link_with_no_id_is_eligible_for_the_slug_lookup(db_session):
    game = models.Game(
        system_id=uuid.uuid4(),
        game_name_en="Linked",
        igdb_link="https://www.igdb.com/games/elden-ring",
        hltb_missed_at=MISSED,
    )
    assert eligible(db_session, game) is True


def test_a_link_with_no_slug_is_not_looked_up(db_session):
    """The mirror: no slug, nothing to look the id up by."""
    game = models.Game(
        system_id=uuid.uuid4(),
        game_name_en="Linked",
        igdb_link="https://example.com/elden-ring",
        hltb_missed_at=MISSED,
    )
    assert eligible(db_session, game) is False


def test_empty_times_no_longer_make_igdb_eligible(db_session):
    """IGDB fills no time; an entry whose only gap is a time is HowLongToBeat's."""
    game = models.Game(
        system_id=uuid.uuid4(),
        game_name_en="Timeless",
        igdb_id=1,
        igdb_link="https://igdb/1",
        release_date="2022-02-25",
        cover_image_file="x.jpg",
        hltb_missed_at=MISSED,
    )
    assert eligible(db_session, recorded(db_session, game)) is False


def test_a_fully_filled_game_is_skipped(db_session):
    game = models.Game(
        system_id=uuid.uuid4(),
        game_name_en="Done",
        igdb_id=1,
        igdb_link="https://igdb/1",
        release_date="2022-02-25",
        cover_image_file="x.jpg",
        hltb_main=55.0,
        hltb_main_extra=100.0,
        hltb_completionist=133.0,
        hltb_missed_at=MISSED,
    )
    assert eligible(db_session, recorded(db_session, game)) is False


def test_a_full_game_whose_igdb_values_were_never_recorded_is_eligible(db_session):
    """The mirror of the two above: the same complete columns, nothing
    recorded - the first Fill after the alias rework fetches it once."""
    game = models.Game(
        system_id=uuid.uuid4(),
        game_name_en="Done",
        igdb_id=1,
        igdb_link="https://igdb/1",
        release_date="2022-02-25",
        cover_image_file="x.jpg",
        hltb_main=55.0,
        hltb_main_extra=100.0,
        hltb_completionist=133.0,
        hltb_missed_at=MISSED,
    )
    db_session.add(game)
    db_session.flush()
    assert eligible(db_session, game) is True


def test_a_linked_game_missing_a_column_is_eligible(db_session):
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Partial", igdb_id=1)
    assert eligible(db_session, game) is True
