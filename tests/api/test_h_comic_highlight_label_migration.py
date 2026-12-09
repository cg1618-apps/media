"""
API integration tests for revision h1l2labeltag3: an H-Comic highlight's
free-text Label becomes a tag of the `H-Comic Highlight Label` category, and
the downgrade puts it back.

Runs the shipped revision's own statements against the test session. A
revision's own test, deleted once the revision has deployed (docs/testing.md,
"Migration tests").

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
import uuid
from pathlib import Path

import pytest

from app import models

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "h1l2labeltag3_h_comic_highlight_label_tags.py"
CATEGORY = "H-Comic Highlight Label"


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_h_comic_label_tags", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def comic(db_session):
    entry = models.HComic(system_id=uuid.uuid4(), h_comic_name_cn="Zvornik", region="KR")
    db_session.add(entry)
    db_session.flush()
    return entry


def _note(db, author, owner, section, kind):
    row = models.Note(
        system_id=uuid.uuid4(),
        media_id=owner.system_id,
        author_id=author.id,
        section=section,
        kind=kind,
        fields={"female_characters": ["Ana"]},
    )
    db.add(row)
    db.flush()
    return row


def _labels(db):
    return sorted(
        o.value for o in db.query(models.SystemOption).filter_by(category=CATEGORY)
    )


def test_labels_become_tags_of_the_category(revision, db_session, owner_user, comic):
    office = _note(db_session, owner_user, comic, "h_comic_highlights", " Office ")
    office_again = _note(db_session, owner_user, comic, "h_comic_highlights", "office")
    blank = _note(db_session, owner_user, comic, "h_comic_highlights", "  ")
    game_row = _note(db_session, owner_user, comic, "h_game_highlights", "Office")

    assert revision.move_labels_to_tags(db_session.connection()) == 2
    db_session.expire_all()

    # One value per label, whatever its case.
    assert _labels(db_session) == ["Office"]
    for row in (office, office_again):
        assert row.kind is None
        assert row.fields == {"female_characters": ["Ana"], "label": ["Office"]}
    assert blank.kind is None
    assert "label" not in blank.fields
    # H-Game's Label stays free text.
    assert game_row.kind == "Office"
    assert "label" not in game_row.fields


def test_the_downgrade_puts_the_labels_back(revision, db_session, owner_user, comic):
    row = _note(db_session, owner_user, comic, "h_comic_highlights", "Office")
    revision.move_labels_to_tags(db_session.connection())
    db_session.expire_all()
    row.fields = {**row.fields, "label": ["Office", "Night"]}
    db_session.flush()

    revision.move_tags_to_labels(db_session.connection())
    db_session.expire_all()

    assert row.kind == "Office, Night"
    assert row.fields == {"female_characters": ["Ana"]}
    assert _labels(db_session) == []
