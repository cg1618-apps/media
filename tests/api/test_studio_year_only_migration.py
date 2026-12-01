"""
API integration tests for revision s1t2udioyr3: a studio founded_date equal
to MAL's padded 'YYYY-01-01' becomes 'YYYY'; every other value is left alone.

Runs the shipped revision's own statement against the test session. A
revision's own test, deleted once the revision has deployed (docs/testing.md,
"Migration tests").

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
import uuid
from pathlib import Path

import pytest
from sqlalchemy import text

from app import models

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "s1t2udioyr3_studio_year_only_founded_date.py"


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_studio_year_only", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _studio(db, founded):
    studio = models.Studio(system_id=uuid.uuid4(), name_en=f"S {uuid.uuid4()}", founded_date=founded)
    db.add(studio)
    db.flush()
    return studio


def test_a_padded_january_first_becomes_the_year(revision, db_session):
    padded = _studio(db_session, "2011-01-01")
    # The mirror: the same table's other shapes stay as they are.
    kept = [_studio(db_session, v) for v in ("2011-06-14", "2011-01", "2011", "2011-01-02", None)]

    db_session.execute(text(revision.YEAR_ONLY))
    db_session.expire_all()

    assert padded.founded_date == "2011"
    assert [s.founded_date for s in kept] == ["2011-06-14", "2011-01", "2011", "2011-01-02", None]
