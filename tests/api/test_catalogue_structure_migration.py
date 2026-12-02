"""
API integration tests for revision c1a2tstruct3: the upgrade aborts, naming
each one, while a franchise carries a type outside the twelve or two series of
one franchise share a name - and lets a database that keeps both rules
through.

Runs the shipped revision's own check against the test session. A revision's
own test, deleted once the revision has deployed (docs/testing.md, "Migration
tests").

The rows are written straight to the session, the way an older database
holds them: no write route would store either.

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
import uuid
from pathlib import Path

import pytest

from app import models
from app.utils.constants import FranchiseType

ROOT = Path(__file__).resolve().parents[2]
REVISION = (
    ROOT / "alembic" / "versions" / "c1a2tstruct3_catalogue_structure_precheck.py"
)


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_catalogue_structure", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _franchise(db, franchise_type):
    f = models.Franchise(
        system_id=uuid.uuid4(), franchise_name_en="Saga", franchise_type=franchise_type
    )
    db.add(f)
    db.flush()
    return f


def _series(db, franchise, **names):
    s = models.Series(system_id=uuid.uuid4(), franchise_id=franchise.system_id, **names)
    db.add(s)
    db.flush()
    return s


def test_a_franchise_typed_outside_the_twelve_aborts_the_upgrade(revision, db_session):
    bad = _franchise(db_session, "Movie, Anime Film")
    good = _franchise(db_session, "Anime, Anime Movie")
    with pytest.raises(RuntimeError) as raised:
        revision.assert_catalogue_structure(db_session.connection())
    assert f"franchise {bad.public_id} (Movie, Anime Film)" in str(raised.value)
    assert f"franchise {good.public_id} " not in str(raised.value)


def test_two_series_of_one_franchise_sharing_an_alt_piece_abort_it(
    revision, db_session
):
    franchise = _franchise(db_session, "Anime")
    first = _series(db_session, franchise, series_name_en="Bebop", series_name_alt="CB, BB")
    second = _series(db_session, franchise, series_name_cn="cb")
    with pytest.raises(RuntimeError) as raised:
        revision.assert_catalogue_structure(db_session.connection())
    assert f"series {first.public_id} and {second.public_id} (cb)" in str(raised.value)


def test_typed_franchises_and_distinct_series_pass(revision, db_session):
    """The mirror: every type among the twelve, an untyped franchise, and the
    same series name in two different franchises."""
    _franchise(db_session, None)
    one = _franchise(db_session, "H-Comic, Hentai")
    two = _franchise(db_session, "Anime")
    _series(db_session, one, series_name_en="Bebop")
    _series(db_session, two, series_name_en="Bebop")
    revision.assert_catalogue_structure(db_session.connection())


def test_the_written_out_types_are_the_twelve(revision):
    assert set(revision.FRANCHISE_TYPES) == {t.value for t in FranchiseType}
