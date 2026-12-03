"""
Lists what revision a1l2iasetup3 (the reviewed MAL and TMDB aliases) would do
to a database, and writes nothing.

    venv/Scripts/python.exe scripts/alias_setup_dry_run.py [DATABASE_URL]

Runs the revision's own apply_alias_setup - the statements the upgrade runs -
inside a transaction it rolls back, and prints one line per option created,
alias added or widened, scope added, media entry tagged, value blocked, and
row skipped. The database must be at g1n2amesord3 (the revision's parent);
with no argument it is the one the app is configured for (app/config.py).
"""

import importlib.util
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[1]
REVISION = ROOT / "alembic" / "versions" / "a1l2iasetup3_alias_setup.py"


def _revision():
    spec = importlib.util.spec_from_file_location("_alias_setup", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv: list[str]) -> int:
    if len(argv) > 1:
        url = argv[1]
    else:
        sys.path.insert(0, str(ROOT))
        from app.config import settings

        url = settings.sqlalchemy_database_url
    revision = _revision()
    engine = create_engine(url)
    with engine.connect() as connection:
        at = connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
        if at != revision.down_revision:
            print(f"The database is at {at}; the dry run needs {revision.down_revision}.")
            return 1
        # The version query began the connection's transaction; everything
        # the revision writes happens in it and is rolled back.
        try:
            report = revision.apply_alias_setup(connection)
        finally:
            connection.rollback()
    for line in report:
        print(line)
    kinds = {}
    for line in report:
        kinds[line.split()[0]] = kinds.get(line.split()[0], 0) + 1
    print("--", ", ".join(f"{n} {k}" for k, n in sorted(kinds.items())), "- nothing written")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
