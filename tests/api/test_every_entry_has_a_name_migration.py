"""
API integration tests for revision n1a2meless3: the upgrade aborts, naming
each entry by type and public id, while any entry has no name - and lets a
database where every entry has one through.

Runs the shipped revision's own check against the test session. A revision's
own test, deleted once the revision has deployed (docs/testing.md, "Migration
tests").

The ORM refuses to flush a nameless entry, so the nameless row is made the
way an older database holds one: a named entry whose names are then blanked
in SQL, which no flush event sees.

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import text

from app import models

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "n1a2meless3_every_entry_has_a_name.py"


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_every_entry_has_a_name", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _entries(db):
    anime = models.Anime(anime_name_en="Zvornik")
    h_comic = models.HComic(h_comic_name_kr="자브로니크", region="KR")
    db.add_all([anime, h_comic])
    db.flush()
    return anime, h_comic


def test_a_nameless_entry_aborts_the_upgrade(revision, db_session):
    anime, h_comic = _entries(db_session)
    db_session.execute(
        text("UPDATE anime SET anime_name_en = '  ' WHERE system_id = :s"),
        {"s": anime.system_id},
    )

    with pytest.raises(RuntimeError) as raised:
        revision.assert_every_entry_has_a_name(db_session.connection())
    assert f"anime {anime.public_id}" in str(raised.value)
    assert f"h-comic {h_comic.public_id}" not in str(raised.value)


def test_every_entry_named_passes(revision, db_session):
    """The mirror: the same entries, both named - one only by its KR name,
    the column a narrower check would miss."""
    _entries(db_session)
    revision.assert_every_entry_has_a_name(db_session.connection())


def test_every_type_is_checked_against_its_model(revision):
    """The written-out column lists agree with the models they describe."""
    from app.models.media_sync import MEDIA_TYPE_FOR_MODEL

    by_type = {media_type: model for model, media_type in MEDIA_TYPE_FOR_MODEL.items()}
    checked = {
        media_type: (table, set(columns))
        for media_type, table, columns in revision.NAME_COLUMNS
    }
    assert set(checked) == set(by_type)
    for media_type, (table, columns) in checked.items():
        assert by_type[media_type].__tablename__ == table
        assert columns == set(by_type[media_type]._name_fields)
