# Testing

Last verified: 2026-12-10

## Pages

| Page | Holds |
|---|---|
| [Writing tests](testing/writing-tests.md) | fixtures, JSON data migrations, the supertable, adding a media type |
| [Tests that pass for the wrong reason](testing/pitfalls.md) | empty gates, exit codes, wrong copies, wrong counts |
| [What CI runs](testing/ci.md) | the pull request, the merge queue, documentation-only changes |

## Layout and counts

The numbers were measured on the date above; re-count before quoting them
elsewhere.

| Location | Files | Test functions | Needs |
|---|---|---|---|
| `tests/unit/` | 172 | 2225 | Python only, no database, no network |
| `tests/api/` | 447 | 5319 | PostgreSQL: the run's own database (see "One database per run") |
| `tests/services/` | 4 | 32 | Mostly Python only: pure checks on the pipelines (Clean's tab list, the no-personal-columns rule, the User Media List tab); the backfill check reads whatever database the suite points at and skips when it holds no list rows |
| `frontend/src/**/*.test.{js,jsx}` | 455 | 4627 `it`/`test` blocks | Node + jsdom |

Counts were taken with `grep -E '^\s*(async )?def test_'` on the Python files
and `grep -E '^\s*(it|test)\('` on the frontend files, so parametrised cases
count once. Backend tests use only two markers: `pytest.mark.parametrize`
(696 sites) and `pytest.mark.anyio` (in `tests/api/test_pipeline_runner.py`,
`test_data_control_log_runs.py`, `test_auto_calculate.py`, `test_fill_picks.py`
and `test_source_value_settling.py`).

Frontend tests are co-located with the source they cover
(`Nav.test.jsx` next to `Nav.jsx`, `lib/autofill.test.js` next to
`lib/autofill.js`). There is no `e2e/` directory and no Playwright.

## Configuration files

| File | Role |
|---|---|
| `pytest.ini` | `testpaths = tests`, `test_*.py` / `Test*` / `test_*` discovery, `addopts = -v --tb=short`. There is no `pyproject.toml`. |
| `tests/conftest.py` | Runs before any app import. Assigns `POSTGRES_DB` a fresh `media_test_<epoch>_<hex>` name and creates that database at import (see "One database per run"); drops it in `pytest_unconfigure`. Sets `POSTGRES_USER=postgres`, a throwaway `JWT_SECRET_KEY`, `ADMIN_PASSWORD=testadmin123` and `APP_ENV=development` via `os.environ.setdefault`. `POSTGRES_PASSWORD` is deliberately not defaulted: it comes from your `.env` (pydantic-settings) or the CI job env. |
| `tests/databases.py` | Names, creates and drops every test database - the run's own and every scratch one - and drops leftovers from crashed runs. Imports nothing from `app` at module scope, so the root conftest can use it before the app reads the environment. |
| `tests/api/conftest.py` | Engine, session, client and sample-row fixtures for the API tier, the migrated-database fixtures, and `cover_on_disk` (see below). |
| `scripts/pr_tests.py` | Which backend tests a pull request's own CI run executes (see "What CI runs"). Tested by `tests/unit/test_pr_tests.py`. |
| `frontend/vitest.config.js` | `environment: "jsdom"`, `globals: true` (so `it`/`expect` need no import), `setupFiles: ["./src/test-setup.js"]`, React plugin. |
| `frontend/src/test-setup.js` | One line: `import "@testing-library/jest-dom"` for DOM matchers. |
| `ruff.toml` | Backend lint that CI runs before the tests (`E`, `F`, `I`, `B`; `tests/**` may shadow imported fixtures). |
| `frontend/eslint.config.js` | Frontend lint that CI runs before the tests. |

## Tiers

### Unit (`tests/unit/`)

Pure-Python tests of utilities, formatters, derivations, schemas, model
metadata and registries. No fixture in this tier opens a database connection;
the only file that touches `app.database` is `test_schema_guard.py`, which
reads model metadata. Time-sensitive JWT tests use `freezegun`.

Representative files: `test_utils.py`, `test_tenrai_utils.py`,
`test_tmdb_utils.py`, `test_comicvine_utils.py`, `test_formatter_*.py`,
`test_derivations.py`, `test_checking_rules.py`, `test_security.py`,
`test_release_date*.py`, `test_note_*.py`, `test_rbac_permissions.py`,
`test_rbac_viewer.py`, `test_field_groups.py`, `test_link_fields_schema.py`,
`test_sheets_retry.py`. Book units: `test_book_unit_model.py` (columns, kind vocabulary),
`test_book_unit_schemas.py` (`BookUnitWrite`/`Response`, `display_key`),
`test_book_progress.py` (`normalize_arc_progress` rollover,
`derive_book_catalog`, `derive_book_list`, `unit_display_key`), `test_book_completion.py`
(`mark_book_catalog` and `mark_book_list` with and without arc rows), `test_formatter_book_unit.py`
(`parse_book_unit_from_sheet`, the "Book Unit" sheet tab).
`test_book_vocabulary.py` covers the `type` vocabulary and the rules that
branch on it, and `legacy_names.py`'s mapping of an older sheet's values;
`test_copy_legacy_cover_folders.py` covers the startup copy of the old
`novel/` cover folders (copied, never moved or overwritten);
`test_book_volume_only_types.py` the types counted in volumes only. Their
API-tier partner is `test_pull_pre_book_sheet.py`, which Pulls a sheet still
carrying the `Novel` tab titles, headers and cell values. `test_upcoming_volumes.py` (API tier)
covers a unit's release dates and a manga's next volume's through the API,
each refusal of a malformed date beside the same write with a good one; a
unit's cover through the image library, refused to a writer who cannot see
its labelled book and taken from one who can; the Book Unit and Manga tabs
round-tripping through Backup and Pull, and each still pulling from a tab
without the columns.

### API (`tests/api/`)

Full HTTP round trips through FastAPI's `TestClient` against a real
PostgreSQL database. `tests/api/conftest.py` does the following:

1. `test_engine` (session scope) refuses to run unless the database name
   contains `test`, then runs `Base.metadata.create_all` on the run's own
   database, which `tests/conftest.py` created empty - so there is no stale
   schema to reset and no other run's tables to wipe. Alembic is not run for
   *this* schema; it comes from the current models, which is why the migration
   guards run it separately (see "Migration tests"). The RBAC roles a migration
   seeds are created once here via
   `ensure_rbac_seed`, followed by `ensure_access_mode_seed`,
   `ensure_labels` and `ensure_shared_accounts`. The whole database is
   dropped at session end.

   **Anything the lifespan seeds must be seeded here too, committed.**
   `with TestClient(app)` runs the lifespan on its
   OWN connection; if a test transaction has already inserted the same rows
   uncommitted, the lifespan's INSERT blocks on the unique key - the test
   waiting on the client, the client waiting on the test, forever. Seeding
   here first keeps the lifespan's copy to a SELECT. The symptom is a run that
   produces no output at all rather than a failure, so it reads as "slow"
   rather than "stuck"; `SELECT ... FROM pg_stat_activity` shows one session
   `idle in transaction` and one `active` on `Lock: transactionid`.
2. `db_session` (function scope) opens one connection, begins an outer
   transaction and builds a `sessionmaker(bind=connection,
   join_transaction_mode="create_savepoint")`. Any `commit()` or `rollback()`
   the app performs acts on a SAVEPOINT, so production code paths run
   unchanged while the outer transaction is rolled back at teardown. Nothing a
   test writes survives it.
3. `_clear_permission_cache` (autouse) bumps the process-global caches before
   and after every test, because they are not part of the rolled-back
   transaction. There are **three** of them - role permissions,
   access-mode items, per-account denials - and one `bump()` clears all three.
   If that ever stops being true, mode state leaks between tests and the
   failures are random and order-dependent.

The `anyio` marker is served by the `anyio` plugin that ships with
Starlette/httpx; there is no `pytest-asyncio`.
`test_book_units_api.py` covers `units` on `POST`/`PUT /api/book`
(insert/update/delete-by-omission via `write_book_units`, `display_key` on
the response, derived `ch_fin` with `arc_total`/`ch_total` left as typed, volume rows never
touching the volume counters, cascade delete on the parent book, and
`selectinload` avoiding N+1 on list), plus `PATCH` rolling the
`arc_fin`/`ch_fin_in_arc` cursor over an arc boundary.

### Frontend (`frontend/src/**/*.test.*`)

Vitest with jsdom and Testing Library. Roughly half the files test pure
modules (`lib/`, `utils/`, `config/`, `api/endpoints`), the rest render
components with `@testing-library/react` and drive them with
`@testing-library/user-event`; 309 files stub modules or fetch with
`vi.mock`/`vi.fn`/`vi.spyOn`. `src/config/bookUnitKinds.test.js` is a
drift guard in the `planNext.test.js` style — it reads
`app/utils/constants.py` off disk (not a duplicated JS copy) and fails if
`BOOK_UNIT_KINDS_BY_TYPE` in `lib/bookUnits.js` diverges from it, guarded
against a hollow pass by asserting the parsed map is non-empty and contains
all six book types before comparing. `components/forms/BookUnitsEditor.test.jsx`
covers the editor; `components/tracker/BookDashboardCard.test.jsx` covers
the two-stage cursor stepper.

## How to run

Use the project venv's interpreter, not the system Python.

```bash
# Nothing to create first: every run creates and drops its own database.

# Backend, all tiers
venv/Scripts/python -m pytest

# Backend, unit only (no database needed)
venv/Scripts/python -m pytest tests/unit

# Backend, API only
venv/Scripts/python -m pytest tests/api

# Coverage (pytest-cov)
venv/Scripts/python -m pytest --cov=app --cov-report=term-missing

# Lint, same as CI
venv/Scripts/ruff check .

# Frontend
cd frontend
npm run test:run        # one shot, what CI runs
npm test                # watch mode
npm run test:ui         # vitest browser UI
npm run lint            # eslint src
```

`POSTGRES_PASSWORD` must be set in `.env` for the API tier to connect. The
`test_engine` guard aborts if the configured database name lacks `test`, and
`tests/databases.py` refuses to create or drop a name it did not mint.

## One database per run

What makes two test runs collide is a shared database **name**, not the shared
server: a run that resets `media_test` wipes every other run using it, and the
result is spurious "relation does not exist" and unique-constraint failures
that look exactly like real breakage. So no test database here has a fixed
name. This is the platform's rule (`docs/registry.md` in the platform
repository, "How an app's tests use the shared server").

- **The run's own database.** `tests/conftest.py` assigns `POSTGRES_DB` a
  fresh `media_test_<epoch>_<hex>` and creates it **while it is being
  imported** - not in a fixture and not in `pytest_configure`, because
  `app.main` checks the schema at import (`ensure_schema`) and pytest imports
  `tests/api/conftest.py`, which imports `app.main`, while it loads the
  initial conftests, before `pytest_configure` runs. `pytest_unconfigure`
  drops it `WITH (FORCE)`. A server that does not answer is not an error at
  that point: the unit tier needs none, and an API test fails on its first
  connection anyway.
- **Every scratch database** comes from the same module
  (`databases.scratch()`), under the same kind of name, and is dropped when
  its fixture ends.
- **Leftovers.** At start, a run drops every `media_test_*` database that has
  no connections **and** is older than two hours. The epoch in the name is
  what makes that safe: a run that has just created its database and not yet
  connected to it cannot lose it to a neighbour's cleanup.
- **Files.** No test writes outside `tmp_path`. `cover_on_disk` moves the
  cover root under it; the two static-mount tests in
  `test_cover_images_are_gated.py` `chdir` into it, because `StaticFiles`
  resolves its relative directory at request time. `app.main` itself still
  creates the empty `static/covers/<owner>/`, `static/quotes` and
  `static/library/thumbs` folders at import, with `exist_ok` - idempotent, and
  the same folders every run.
- **The host is `127.0.0.1`.** The URL `app/config.py` builds names the IPv4
  loopback, which is where the dev database publishes; `localhost` resolved
  to `::1` first on Windows and cost every new connection a 21-second
  timeout - and the suite opens one per scratch database and per Alembic
  subprocess.

So any number of runs may go at once, in this app or alongside the others on
the same server, and there is no lock to take (the platform's `CLAUDE.md`,
"Test runs are isolated by database"). A new test that names a fixed
database, writes outside `tmp_path` or creates a cluster-wide object brings
the collisions back for every app, so it is a defect.

## Migration tests

Two kinds, with different lifetimes (the platform's rule, same page as above).

**Generic guards stay for ever.** They run on every pull request that touches
`alembic/` or `app/models/`, and in every full run:

| Test | Guards |
|---|---|
| `tests/api/test_migrations_build_the_schema.py` | `alembic upgrade head` on an empty database builds exactly what `create_all` builds - every named object, every column's type, nullability and default, and every constraint's deferrability. Reads `migrated_head` and `created_from_models` |
| `tests/api/test_migration_round_trip.py` | **The release comes back.** Downgrades a copy of `migrated_head` to the revision `origin/main` is at - what a rollback of the release does - upgrades again, and compares the schema with the one it started from. One step (`-1`) when the branch holds no revision beyond `main`. A revision declaring `irreversible = True` cannot be stepped through, so the walk stops above it, and the test skips when that is the head. Also checks the marker's spelling, which `deploy/migrations` reads |
| CI's `One Alembic head` step | Exactly one head, before anything else runs |
| `tests/unit/test_migration_order.py`, `test_migration_imports.py`, `test_open_migrations.py`, `test_deploy_scripts.py` | The chain's order and imports, the open-pull-request collision check, and the deploy hook |

The round trip reads `origin/main` and fails rather than guessing when it
cannot (`git fetch origin`). Several revisions from concurrent sessions often
land in one release, and stepping back only the head would leave the earlier
ones' `downgrade()` unrun until the day a rollback needs it.

**A revision's own test** - what one revision does to existing data - is
written in the same branch as the revision, and finds the revision before its
own through `ScriptDirectory`, never a hard-coded id (reparenting onto a new
head would otherwise make it test the wrong step without failing). It is
deleted once the revision is **deployed** - the box at that revision, not
merely `main` holding it - in a separate test-only pull request swept once per
release, never by the branch that adds the revision. The box is at `main`'s
head when the latest `Deploy` run for that commit finished green
(`gh run list -w deploy.yml -L 1`): a deploy runs the migrations and reports
success only once the app answers its health check. Nothing has to be read on
the box itself.

## The theme token guard

`frontend/src/theme-tokens.test.js` walks every `.js`, `.jsx` and `.css` file
under `frontend/src` (skipping `*.test.*`) and fails if it finds a hard-coded
grey utility such as `bg-gray-100`, `text-slate-500`, `border-zinc-200`,
`divide-neutral-*`, `ring-*` or `placeholder-*` in those palettes, with or
without variant prefixes (`dark:`, `hover:`). Colour must come from the
semantic tokens in `index.css` (`bg-surface`, `text-text-muted`,
`border-border`, ...) so both themes render. Two exceptions are built in: the
files `Nav.jsx` and `NavSearch.jsx` (the nav is always on the ink surface) and
the classes `bg-gray-900/800/700` anywhere (dark overlays over cover art). Add
to `ALLOWED_FILES` or `ALLOWED_CLASSES` only for a deliberate exception.

## Known gaps

- `tests/services/` holds four files of pure pipeline checks and no
  mocked-external service tests (Tenrai client, image manager, Sheets).
  Integration code is covered indirectly
  by API tests that drive the pipelines with the sources patched out; a save
  makes no external call at all.
- HTTP mocking is mixed: seven unit files use `responses`
  (`test_comicvine_search.py`, `test_openlibrary_search.py`,
  `test_tenrai_lookup.py`, `test_tenrai_search.py`, `test_tmdb_person.py`,
  `test_tmdb_person_search.py`, `test_tmdb_search.py`), the rest patch with
  `monkeypatch`.
- No end-to-end browser tests (no Playwright) and no coverage threshold.
- `frontend/src/theme-tokens.test.js` is a lint disguised as a test; it runs
  under vitest because there is no custom ESLint rule for it.
- Only Anime and Comic have `sample_*` row fixtures; other media types are
  built inline in each test file.
