"""
API integration tests for revision w1e2apgear3: `weapons_and_gear` rows, its
option category and its Not needed marks split over 裝備 Gear, 武器 Weapons and
飾品 Accessories. Also Pull reading a sheet backed up before it.

Runs the shipped revision's own statements against the test session. A
revision's own test, deleted once the revision has deployed (docs/testing.md,
"Migration tests").

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
import json
import uuid
from pathlib import Path

import pytest

from app import models
from app.utils import formatter

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "w1e2apgear3_split_weapons_and_gear.py"
OLD = "weapons_and_gear"
NEW = ("equipment", "weapons", "accessories")


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_split_weapons_and_gear", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _game(db, marks=None):
    entry = models.Game(
        system_id=uuid.uuid4(), game_name_en=f"G {uuid.uuid4()}", note_section_marks=marks
    )
    db.add(entry)
    db.flush()
    return entry


def _note(db, game, section, title, kind=None):
    row = models.Note(media_id=game.system_id, section=section, title=title, kind=kind)
    db.add(row)
    db.flush()
    return row


def _sections(db, game):
    db.expire_all()
    return {n.title: n.section for n in db.query(models.Note).filter_by(media_id=game.system_id)}


def _categories(db):
    db.expire_all()
    return sorted(
        (o.category, o.value)
        for o in db.query(models.SystemOption).filter(
            models.SystemOption.category.in_(
                ["Weapon & Gear Type", "Gear Type", "Weapon Type", "Accessory Type"]
            )
        )
    )


def test_worn_types_become_gear_the_rest_weapons_and_others_stay(revision, db_session):
    game = _game(db_session)
    _note(db_session, game, OLD, "Sword")
    _note(db_session, game, OLD, "Shield", "盾牌")
    for kind in ("服裝", "面具", "鞋子", "手套", "頭飾", "護臂"):
        _note(db_session, game, OLD, kind, kind)
    _note(db_session, game, "items", "Mask", "面具")

    assert revision.split_rows(db_session.connection()) == (6, 2)

    assert _sections(db_session, game) == {
        "Sword": "weapons", "Shield": "weapons", "Mask": "items",
        "服裝": "equipment", "面具": "equipment", "鞋子": "equipment", "手套": "equipment",
        "頭飾": "equipment", "護臂": "equipment",
    }


def test_the_option_values_become_weapon_types(revision, db_session):
    db_session.add(models.SystemOption(category="Weapon & Gear Type", value="Blade"))
    db_session.flush()
    revision.split_options(db_session.connection())
    assert _categories(db_session) == [("Weapon Type", "Blade")]


def test_a_not_needed_mark_covers_all_three(revision, db_session):
    marked = _game(db_session, {OLD: "not_needed", "lore": "not_needed"})
    other = _game(db_session, {"lore": "not_needed"})
    unmarked = _game(db_session)

    revision.split_marks(db_session.connection())
    db_session.expire_all()

    assert marked.note_section_marks == {
        "lore": "not_needed", **{key: "not_needed" for key in NEW},
    }
    assert other.note_section_marks == {"lore": "not_needed"}
    assert unmarked.note_section_marks is None


def test_downgrade_joins_the_three(revision, db_session):
    game = _game(db_session, {key: "not_needed" for key in NEW})
    partly = _game(db_session, {"weapons": "not_needed"})
    for key in NEW:
        _note(db_session, game, key, key)
        db_session.add(models.SystemOption(category="Gear Type", value=key))
    db_session.add(models.SystemOption(category="Weapon Type", value="Weapons"))
    db_session.flush()

    bind = db_session.connection()
    revision.join_rows(bind)
    revision.join_options(bind)
    revision.join_marks(bind)

    assert set(_sections(db_session, game).values()) == {OLD}
    assert _categories(db_session) == [
        ("Weapon & Gear Type", "Weapons"),
        ("Weapon & Gear Type", "accessories"),
        ("Weapon & Gear Type", "equipment"),
    ]
    assert game.note_section_marks == {OLD: "not_needed"}
    assert partly.note_section_marks is None


def test_an_older_sheet_pulls_as_the_migration_filed_it():
    boots = {"section": OLD, "title": "Boots", "kind": "鞋子"}
    assert formatter.parse_note_from_sheet(boots)["section"] == "equipment"
    assert formatter.parse_note_from_sheet({"section": OLD, "title": "Sword"})["section"] == "weapons"
    option = formatter.parse_system_option_from_sheet(
        {"category": "Weapon & Gear Type", "value": "Blade"}
    )
    assert option["category"] == "Weapon Type"
    marks = formatter._note_section_marks_from_sheet(json.dumps({OLD: "not_needed"}))
    assert marks == {key: "not_needed" for key in NEW}
