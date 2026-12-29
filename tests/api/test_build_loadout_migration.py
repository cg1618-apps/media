"""
API integration tests for revision b1l2oadout3: the lists of a 配裝&流派 build
take the type / name / remark shape, and Items becomes Consumables.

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
from app.schemas.note import NoteBase, validate_note_payload

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "b1l2oadout3_build_loadout_lists.py"

OLD = {
    "stats": [{"name": "Vigor", "min_value": "20", "rec_value": "30"}],
    "armor": [
        {"body_part": "Head", "name": "Helm", "special": "heavy"},
        {"body_part": "", "name": "Boots", "special": ""},
    ],
    "weapons": [
        {"range_type": "melee", "type": "刀", "name": "Katana", "special": "main"},
        {"range_type": "ranged"},
    ],
    "items": [{"type": "buff", "name": "Grease", "amount": "3"}],
    "skills": [{"type": "parry", "name": "Guard"}],
}
NEW = {
    "stats": OLD["stats"],
    "armor": [
        {"type": "Head", "name": "Helm", "remark": "heavy"},
        {"type": "", "name": "Boots", "remark": ""},
    ],
    "weapons": [{"type": "刀", "name": "Katana", "remark": "main"}],
    "consumables": [{"type": "buff", "name": "Grease"}],
    "skills": OLD["skills"],
}


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_build_loadout", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def note(db_session):
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Lies of P")
    db_session.add(game)
    db_session.flush()

    def add(section, title, fields=None, kind=None):
        row = models.Note(
            media_id=game.system_id, section=section, title=title, fields=fields, kind=kind
        )
        db_session.add(row)
        db_session.flush()
        return row

    return add


def test_builds_take_the_new_lists_and_nothing_else_is_touched(
    revision, db_session, note
):
    build = note("builds_and_styles", "full", OLD)
    only_weapon = note("builds_and_styles", "one", {"weapons": [{"name": "方舟劍聖"}]})
    bare = note("builds_and_styles", "bare")
    # Another section holding a key of the same name.
    team = note("team_composition", "team", {"items": [{"name": "x"}]})

    assert revision.convert(db_session.connection(), revision.new_fields) == 1
    db_session.expire_all()

    assert build.fields == NEW
    assert only_weapon.fields == {"weapons": [{"name": "方舟劍聖"}]}
    assert bare.fields is None
    assert team.fields == {"items": [{"name": "x"}]}
    # The converted row is one the API would take back.
    validate_note_payload(
        NoteBase(
            owner_type="game",
            owner_id=uuid.uuid4(),
            section="builds_and_styles",
            title="full",
            fields=build.fields,
        )
    )


def test_the_downgrade_puts_the_old_keys_back(revision, db_session, note):
    build = note(
        "builds_and_styles",
        "full",
        {**NEW, "accessories": [{"name": "Ring"}], "talents": [{"name": "T"}]},
        kind="技巧",
    )
    revision.restore(db_session.connection())
    db_session.expire_all()
    assert build.kind is None
    assert build.fields["armor"][0] == {
        "body_part": "Head", "name": "Helm", "special": "heavy",
    }
    assert build.fields["items"] == [{"type": "buff", "name": "Grease"}]
    assert not {"accessories", "talents", "consumables"} & set(build.fields)
