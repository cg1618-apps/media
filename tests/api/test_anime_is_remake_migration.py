"""
API integration tests for revision r1e2makeflag3: anime.original_or_remake
becomes the boolean anime.is_remake, and a downgrade writes the text back.

Runs the real chain against a private copy of the migrated head: down to the
revision before this one, old-shape rows written, then up and down again. A
revision's own test, deleted once the revision has deployed (docs/testing.md,
"Migration tests").

Requires PostgreSQL. See tests/api/conftest.py.
"""

from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

from tests import databases
from tests.api.conftest import run_alembic

ROOT = Path(__file__).resolve().parents[2]
REVISION = "r1e2makeflag3"


def _previous() -> str:
    script = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    return script.get_revision(REVISION).down_revision


def _run(database, *args):
    result = run_alembic(database, *args)
    assert result.returncode == 0, f"{result.stdout[-2000:]}\n{result.stderr[-2000:]}"


def _execute(database, statements):
    engine = create_engine(databases.server_url(database))
    try:
        with engine.begin() as conn:
            out = [conn.execute(text(sql)) for sql in statements]
            return [list(r) if r.returns_rows else None for r in out]
    finally:
        engine.dispose()


def _anime(number, name, value):
    """An anime row and the media row its composite FK names."""
    system_id = f"00000000-0000-0000-0000-{number:012d}"
    return [
        "INSERT INTO media (system_id, media_type, public_id, display_name) "
        f"VALUES ('{system_id}', 'anime', {900000 + number}, '{name}')",
        "INSERT INTO anime (system_id, anime_name_en, original_or_remake) "
        f"VALUES ('{system_id}', '{name}', '{value}')",
    ]


def test_a_remake_becomes_true_and_everything_else_false(migrated_head_copy):
    """An Original row sits beside the Remake one, so a green says the
    upgrade set exactly the remake true."""
    db = migrated_head_copy
    _run(db, "downgrade", _previous())
    _execute(db, _anime(1, "A", "Remake") + _anime(2, "B", "Original"))

    _run(db, "upgrade", REVISION)
    (rows,) = _execute(
        db, ["SELECT anime_name_en, is_remake FROM anime ORDER BY anime_name_en"]
    )
    assert rows == [("A", True), ("B", False)]

    _run(db, "downgrade", _previous())
    (rows,) = _execute(
        db, ["SELECT anime_name_en, original_or_remake FROM anime ORDER BY anime_name_en"]
    )
    assert rows == [("A", "Remake"), ("B", "Original")]
