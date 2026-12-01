"""
API integration tests for revision a1l2iascase3: before the normalised unique
index goes on, the upgrade aborts naming every group of aliases that differ
only in case or surrounding spaces - and lets everything else through.

Runs the shipped revision's own check against the test session. A revision's
own test, deleted once the revision has deployed (docs/testing.md, "Migration
tests").

The suite builds its schema with create_all, so the index is already on the
table; each test drops it inside its own transaction to put the database back
in the state the revision meets, and the rollback at teardown restores it.

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import text

from app import models

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "a1l2iascase3_alias_case_insensitive.py"


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_alias_case_insensitive", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def without_index(db_session):
    """The table as the revision finds it: nothing refuses a second spelling."""
    db_session.execute(text("DROP INDEX uq_system_option_alias_normalised"))
    return db_session


def _option(db, value):
    option = models.SystemOption(category="Game Genre", value=value)
    db.add(option)
    db.flush()
    return option


def _alias(db, option, value, source="igdb"):
    db.add(models.SystemOptionAlias(option_id=option.system_id, source=source, value=value))
    db.flush()


def test_aliases_differing_only_in_case_or_spaces_abort_the_upgrade(revision, without_index):
    db = without_index
    option = _option(db, "角色扮演")
    _alias(db, option, "RPG")
    _alias(db, option, " rpg")

    with pytest.raises(RuntimeError) as raised:
        revision.assert_aliases_unique_ignoring_case(db.connection())
    assert "' rpg', 'RPG'" in str(raised.value)
    assert "角色扮演" in str(raised.value)


def test_the_same_value_under_another_source_or_option_passes(revision, without_index):
    """The mirror case: the same rows minus the clash must not abort."""
    db = without_index
    rpg, action = _option(db, "角色扮演"), _option(db, "動作")
    _alias(db, rpg, "RPG")
    _alias(db, rpg, "rpg", source="steam")
    _alias(db, action, "rpg")

    revision.assert_aliases_unique_ignoring_case(db.connection())
