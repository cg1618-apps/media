"""
API integration tests for revision u1q2relaxed3: the upgrade aborts, naming
every group of option values that differ only in case or surrounding spaces,
and the downgrade aborts, naming them, while two people, studios or
publishers share their names or one account holds a repeated game copy.

Runs the shipped revision's own checks against the test session. A revision's
own test, deleted once the revision has deployed (docs/testing.md, "Migration
tests").

The suite builds its schema with create_all, so the normalised index is
already on the table; the upgrade tests drop it inside their own transaction
to put the database back in the state the revision meets, and the rollback at
teardown restores it.

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

from app import models

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "u1q2relaxed3_uniqueness_constraints.py"


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_uniqueness_constraints", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def without_index(db_session):
    """The table as the upgrade finds it: only the exact pair is unique."""
    db_session.execute(text("DROP INDEX uq_system_option_value_normalised"))
    return db_session


def _option(db, category, value):
    db.add(models.SystemOption(category=category, value=value))
    db.flush()


# --- upgrade -----------------------------------------------------------------


def test_values_differing_only_in_case_or_spaces_abort_the_upgrade(
    revision, without_index
):
    db = without_index
    _option(db, "Streaming Platform", "Netflix")
    _option(db, "Streaming Platform", " netflix")
    _option(db, "Streaming Platform", "Hulu")

    with pytest.raises(RuntimeError) as raised:
        revision.assert_option_values_unique_ignoring_case(db.connection())
    assert "Streaming Platform: ' netflix', 'Netflix'" in str(raised.value)
    assert "Hulu" not in str(raised.value)


def test_the_same_value_in_another_category_passes(revision, without_index):
    """The mirror: the same spellings, one per category, must not abort."""
    db = without_index
    _option(db, "Streaming Platform", "Netflix")
    _option(db, "Distributor", " netflix")

    revision.assert_option_values_unique_ignoring_case(db.connection())


# --- downgrade ---------------------------------------------------------------


def _game(db):
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Hollow Knight")
    db.add(game)
    db.flush()
    return game


def _copy(db, game, user, storefront="Steam", copy_format="Digital"):
    db.add(
        models.GameCopy(
            system_id=uuid.uuid4(),
            game_id=game.system_id,
            user_id=user.id,
            storefront=storefront,
            copy_format=copy_format,
        )
    )
    db.flush()


def test_repeated_names_and_copies_abort_the_downgrade(
    revision, db_session, owner_user
):
    db_session.add_all(
        [
            models.Person(name_jp="同名"),
            models.Person(name_jp="同名"),
            models.Studio(name_en="Twin Studio"),
            models.Studio(name_en="Twin Studio"),
            models.Publisher(name_en="Twin Publisher"),
            models.Publisher(name_en="Twin Publisher"),
        ]
    )
    game = _game(db_session)
    _copy(db_session, game, owner_user)
    _copy(db_session, game, owner_user)

    with pytest.raises(RuntimeError) as raised:
        revision.assert_constraints_can_return(db_session.connection())
    message = str(raised.value)
    assert "person - / - / 同名 / - (2)" in message
    assert "studio Twin Studio / - / - / - (2)" in message
    assert "publisher Twin Publisher / - / - / - (2)" in message
    assert f"game copy {game.system_id} / Steam / Digital (2)" in message


def test_distinct_names_and_copies_pass_the_downgrade(
    revision, db_session, owner_user
):
    """The mirror: the same rows, each differing in one column, must pass -
    including two copies with a blank storefront, which the plain constraint
    never refused."""
    db_session.add_all(
        [
            models.Person(name_jp="同名"),
            models.Person(name_jp="同名", name_en="Another"),
            models.Studio(name_en="Twin Studio"),
            models.Studio(name_en="Twin Studio", name_alt="TS"),
            models.Publisher(name_en="Twin Publisher"),
            models.Publisher(name_cn="Twin Publisher"),
        ]
    )
    game = _game(db_session)
    _copy(db_session, game, owner_user)
    _copy(db_session, game, owner_user, copy_format="Physical")
    _copy(db_session, game, owner_user, storefront=None)
    _copy(db_session, game, owner_user, storefront=None)

    revision.assert_constraints_can_return(db_session.connection())
