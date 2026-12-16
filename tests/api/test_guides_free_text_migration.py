"""
API integration tests for revision g1u2freetxt3: `main` guide rows become
free-text `other` ones, in media_source and in the stored form defaults, and
Guide Source values are scoped to the two game types. Also Pull reading a
sheet backed up before it, which carries the rows in the old shape.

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
from app.services.pipelines.legacy_names import legacy_cell_values

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "g1u2freetxt3_guides_free_text.py"


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_guides_free_text", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def game(db_session):
    entry = models.Game(system_id=uuid.uuid4(), game_name_en="Guided")
    db_session.add(entry)
    db_session.flush()
    return entry


@pytest.fixture
def game8(db_session):
    option = models.SystemOption(category="Guide Source", value="Game8")
    option.scopes = [models.SystemOptionScope(scope="game")]
    db_session.add(option)
    db_session.flush()
    return option


def _source(db, game, **fields):
    row = models.MediaSource(media_id=game.system_id, **{"kind": "guide", **fields})
    db.add(row)
    db.flush()
    return row


def _guides(db, game):
    db.expire_all()
    return sorted(
        (r.bucket, r.name, r.url, r.option_id)
        for r in db.query(models.MediaSource).filter_by(media_id=game.system_id, kind="guide")
    )


def test_a_main_guide_keeps_its_name_and_link(revision, db_session, game, game8):
    _source(db_session, game, bucket="main", option_id=game8.system_id, url="https://g8.test")
    _source(db_session, game, bucket="restricted", name="Hidden")
    reference = _source(
        db_session, game, kind="reference", bucket="main", option_id=game8.system_id
    )

    assert revision.move_main_guides(db_session.connection()) == 1

    assert _guides(db_session, game) == [
        ("other", "Game8", "https://g8.test", None),
        ("restricted", "Hidden", None, None),
    ]
    # Only guides move: another kind's main row still cites its value.
    assert (reference.bucket, reference.option_id) == ("main", game8.system_id)


@pytest.mark.parametrize(
    "main_url, other_url, expected",
    [
        ("https://a.test", None, [("Game8", "https://a.test")]),
        (None, "https://b.test", [("Game8", "https://b.test")]),
        (
            "https://a.test",
            "https://b.test",
            [("Game8", "https://b.test"), ("Game8 (2)", "https://a.test")],
        ),
    ],
)
def test_a_name_already_there_loses_no_link(
    revision, db_session, game, game8, main_url, other_url, expected
):
    _source(db_session, game, bucket="main", option_id=game8.system_id, url=main_url)
    _source(db_session, game, bucket="other", name="Game8", url=other_url)
    revision.move_main_guides(db_session.connection())
    assert [(name, url) for _, name, url, _ in _guides(db_session, game)] == expected


def _defaults(bucket):
    return {
        "defaults": {
            "sources": [
                {"kind": "guide", "bucket": bucket, "name": "Game8", "url": ""},
                {"kind": "reference", "bucket": "main", "name": "SteamDB", "url": ""},
            ]
        },
        "autofill": ["sources"],
    }


def test_the_form_defaults_move_too(revision, db_session):
    db_session.add_all(
        [
            models.SystemConfigs(
                config_key="form_defaults:game", config_value=json.dumps(_defaults("main"))
            ),
            models.SystemConfigs(config_key="form_defaults:h-game", config_value="not json"),
        ]
    )
    db_session.flush()
    revision.move_default_guides(db_session.connection())
    db_session.expire_all()
    stored = {r.config_key: r.config_value for r in db_session.query(models.SystemConfigs)}
    assert json.loads(stored["form_defaults:game"]) == _defaults("other")
    assert stored["form_defaults:h-game"] == "not json"


def test_guide_source_values_are_scoped_to_both_game_types(revision, db_session, game8):
    other = models.SystemOption(category="Reference Source", value="Wiki")
    db_session.add(other)
    db_session.flush()
    revision.scope_guide_values(db_session.connection())
    db_session.expire_all()
    assert sorted(s.scope for s in game8.scopes) == ["game", "h-game"]
    assert other.scopes == []


def test_pull_reads_an_older_sheets_main_guide_as_free_text():
    row = {
        "kind": "guide", "bucket": "main", "name": "", "url": "https://g8.test",
        "option_category": "Guide Source", "option_value": "Game8",
    }
    assert legacy_cell_values("Media Source", row) == {
        "kind": "guide", "bucket": "other", "name": "Game8", "url": "https://g8.test",
        "option_category": "", "option_value": "",
    }
    reference = {**row, "kind": "reference", "option_category": "Reference Source"}
    assert legacy_cell_values("Media Source", reference) == reference


def test_pull_reads_an_older_sheets_form_defaults():
    raw = {"config_key": "form_defaults:game", "config_value": json.dumps(_defaults("main"))}
    moved = legacy_cell_values("System Configs", raw)
    assert json.loads(moved["config_value"]) == _defaults("other")
    current = {**raw, "config_value": json.dumps(_defaults("other"))}
    assert legacy_cell_values("System Configs", current) == current
