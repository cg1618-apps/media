# Testing

Last verified: 2026-12-04

## What this is for

This page tells you where the tests live, what each tier needs to run, which
fixtures you can lean on, how to run everything locally, how to cover a new
media type, and what CI actually executes. It is written for someone who wants
to add or run tests without first reverse-engineering the conftests. Numbers
below were measured on the commit named above; re-count before quoting them
elsewhere.

## Layout and counts

| Location | Files | Test functions | Needs |
|---|---|---|---|
| `tests/unit/` | 158 | 1953 | Python only, no database, no network |
| `tests/api/` | 390 | 4171 | PostgreSQL: the run's own database (see "One database per run") |
| `tests/services/` | 4 | 32 | Mostly Python only: pure checks on the pipelines (Clean's tab list, the no-personal-columns rule, the User Media List tab); the backfill check reads whatever database the suite points at and skips when it holds no list rows |
| `frontend/src/**/*.test.{js,jsx}` | 348 | 3307 `it`/`test` blocks | Node + jsdom |

Counts were taken with `grep -E '^\s*(async )?def test_'` on the Python files
and `grep -E '^\s*(it|test)\('` on the frontend files, so parametrised cases
count once. Backend tests use only two markers: `pytest.mark.parametrize`
(469 sites) and `pytest.mark.anyio` (in `tests/api/test_pipeline_runner.py`
and `tests/api/test_data_control_log_runs.py`).

Frontend tests are co-located with the source they cover
(`Nav.test.jsx` next to `Nav.jsx`, `lib/autofill.test.js` next to
`lib/autofill.js`). There is no `e2e/` directory and no Playwright.

## Configuration files

| File | Role |
|---|---|
| `pytest.ini` | `testpaths = tests`, `test_*.py` / `Test*` / `test_*` discovery, `addopts = -v --tb=short`. There is no `pyproject.toml`. |
| `tests/conftest.py` | Runs before any app import. Assigns `POSTGRES_DB` a fresh `media_test_<epoch>_<hex>` name and creates that database at import (see "One database per run"); drops it in `pytest_unconfigure`. Sets `POSTGRES_USER=postgres`, a throwaway `JWT_SECRET_KEY`, `ADMIN_PASSWORD=testadmin123`, `APP_ENV=development` and `HLTB_ENABLED=false` via `os.environ.setdefault`. The last keeps the game pipeline, which searches HowLongToBeat for the games it fills and replaces, off the live site; `tests/unit/test_hltb_client.py` switches it back on with `requests` patched out. `POSTGRES_PASSWORD` is deliberately not defaulted: it comes from your `.env` (pydantic-settings) or the CI job env. |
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
   *this* schema; it comes from the current models. That blind spot is why the
   migration chain went 145 revisions unable to build a database at all, so
   the migration guards do run it (see "Migration tests"). The RBAC roles that
   migration A would normally seed are created once here via
   `ensure_rbac_seed`, followed by `ensure_access_mode_seed`,
   `ensure_system_labels` and `ensure_shared_accounts`. The whole database is
   dropped at session end.

   **Anything the lifespan seeds must be seeded here too, committed.** This
   has caused a hang twice. `with TestClient(app)` runs the lifespan on its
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

The `anyio` marker in `test_pipeline_runner.py` is served by the `anyio`
plugin that ships with Starlette/httpx; `pytest-asyncio` was removed.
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
`@testing-library/user-event`; 22 files stub modules or fetch with
`vi.mock`/`vi.fn`/`vi.spyOn`. `src/config/bookUnitKinds.test.js` is a
drift guard in the `planNext.test.js` style — it reads
`app/utils/constants.py` off disk (not a duplicated JS copy) and fails if
`BOOK_UNIT_KINDS_BY_TYPE` in `lib/bookUnits.js` diverges from it, guarded
against a hollow pass by asserting the parsed map is non-empty and contains
all six book types before comparing. `components/forms/BookUnitsEditor.test.jsx`
covers the editor; `components/tracker/BookDashboardCard.test.jsx` covers
the two-stage cursor stepper.

## Fixtures in `tests/api/conftest.py`

| Fixture | Scope | What you get |
|---|---|---|
| `test_engine` | session | Engine on the run's own database with a fresh schema and seeded roles |
| `db_session` | function | SQLAlchemy session inside a rolled-back transaction (savepoint mode) |
| `_clear_permission_cache` | function, autouse | RBAC cache bumped before and after the test |
| `_clear_rate_limits` | function, autouse | The login and reset rate limiter (`app/services/rate_limit.py`) emptied before and after the test. It is a process-global dict and every test client calls from the same address, so without it the sixth wrong password in a run would be refused with a 429 |
| `client` | function | Unauthenticated `TestClient` with `get_db` overridden to `db_session` |
| `admin_client` / `admin_user` | function | `TestClient` for the **real admin**: a `testadmin` account on the `admin` role, with **no mode** (ceiling and default NULL, parked after the INSERT as the lifespan parks the seeded one), so it resolves the empty object set and holds exactly the admin's fixed set — accounts, roles, access modes, pipelines, the request inbox, announcements, the Note pages' reads, images, resources. It reads and writes no catalogue |
| `owner_client` / `owner_user` | function | `TestClient` for the **installation owner**: `aaa_testowner`, a `super` account in mode `unrestricted` with every account switch on. It is the installation owner by the fallback (the first active member account by username) and holds no `is_installation_owner` flag, which is unique - a test about the flag sets it on an account of its own. Every catalogue read and write, every personal feature, everything but `admin.authz`. `list_row`, `sample_anime` and `mode_client` hang their rows on this account, so a personal read through `owner_client` answers from them |
| `user_client` / `plain_user` | function | An authenticated client for an account on the `user` role, carrying a mode as `owner_client` does |
| `super_client` / `super_user` | function | The same for a `super` account that is not the owner - every `manage.*`, no `admin.authz`. **This is the account shape that keeps a library**, so it is what a test of a personal endpoint should use: an admin holds no `self.*` grant. Use the fixture rather than building one inline |
| `mode_client(key, user=None, denials=())` | function | A client sitting in one named access mode. The account's ceiling is raised to the mode if it sits below it, and the mode travels in the `access_mode` override cookie exactly as after a switch in production, so these exercise the real resolution path rather than a `Viewer` built by hand |
| `mode(key)` / `grant_mode(user, key, denials=(), is_default=False)` | function | The seeded modes, and making one available: raises the account's ceiling to it (never lowers it), optionally makes it the default, and adds label denials named by key - which, like every denial, apply in every mode the account uses |
| `nsfw_label` / `hidden_anime` | function | The `nsfw` label and an entry carrying it. Every code label exists in every test - the session seed runs `ensure_labels` - so `nsfw_label` finds the row rather than creating one. It is shown from `normal` up, so a logged-out visitor (`safe`) never sees what carries it |
| `catalog_writer(username=…, extra=…, label_keys=())` | function | An account holding `manage.catalog` whose effective set shows NO labels - i.e. a writer who cannot see the labelled entry. `make_viewer` builds it from a fixed mode and denials, as below. `tests/api/test_franchise_content_labels.py` and `tests/api/test_group_content_labels.py` build their `narrow` fixtures from this, and pair every refusal with the same call from `owner_client`: a mode-scoped 404 and an empty database are indistinguishable without the mirror |
| `sample_collection` | function | `Collection` "Test Collection" / "測試合集" |
| `sample_collected_franchise` | function | Anime `Franchise` linked to `sample_collection` |
| `sample_franchise` | function | Anime `Franchise` "Test Franchise" / "測試系列" |
| `sample_series` | function | `Series` under `sample_franchise` |
| `sample_anime` | function | TV `Anime` under `sample_franchise`, 12/12 episodes, Completed |
| `sample_comic` | function | `Comic` under `sample_franchise`, 6/6 issues, Completed |
| `migrated_head` | session | Name of a database built from empty by the real `alembic upgrade head`, once per run. **Read-only** - every generic migration guard reads it |
| `migrated_head_copy` | function | A private copy of `migrated_head` (`CREATE DATABASE ... TEMPLATE`, seconds rather than a chain replay), free to downgrade or seed |
| `created_from_models` | session | Name of a database built by `create_all`, once per run - the other side of every comparison with `migrated_head`. Read-only |
| `scratch_database` | function | One empty database, for a revision's own test that builds the chain to the revision before it |
| `run_alembic(database, *args)` | helper | Alembic as a subprocess pointed at one database; a subprocess because `alembic/env.py` reads the URL from `app.database` at import |
| `cover_on_disk` | function | Writes a cover file where the cover route looks, with the cover root moved under `tmp_path`; returns the gated URL. `COVER_PIXEL` is the bytes it writes |
| `role_id_for(db, name)` | helper, not a fixture | Looks up a seeded role's `system_id`; needed because `users.role` is a read-only mapping and fixtures must set `role_id` |
| `make_viewer(db, client, username, permissions, field_groups=None, label_keys=None)` | helper | Logs `client` in as a new account. `permissions` is the ROLE axis; the two keyword arguments are the OBJECT axis. The four modes are fixed, so `grant_bespoke_mode` narrows the way production does: it puts the account at the lowest mode whose derived sets contain the request, as both ceiling and default, and denies the difference per account. A request no mode can satisfy fails the test loudly rather than testing something else. Both default to "everything" (`unrestricted`, no denial), so a test that only cares about capabilities need not mention them |

**Which client: `admin_client` only for the admin's own work.** A test uses
`admin_client` when it calls an `admin.authz` route — `/api/users*`,
`/api/roles*`, `/api/access-modes*` — or when it asserts what the admin
itself is refused or allowed. Everything else — catalogue reads and writes,
a refusal's mirror, a personal row — uses `owner_client`. The admin holds no
`manage.catalog`, no `media_type.*` and no mode, so a catalogue test written
against `admin_client` fails on a 401 or an empty list that says nothing
about the code under test.

**A signed-in test client whose account has no mode, or whose token names a
mode above its ceiling, resolves the EMPTY object set**
and every gated field vanishes from every response. Never mint a token by
hand; use the fixtures above. This has cost two debugging cycles, each time
presenting as "my route 401s / my field is missing" with nothing wrong in the
code under test.

Sample rows are `flush()`ed, not committed, so they are visible to the request
under test and vanish at teardown. Anything you need for other media types you
create inline (most files do) or add here.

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
| `tests/api/test_migrations_build_the_schema.py` | `alembic upgrade head` on an empty database builds exactly what `create_all` builds - every named object, and every column's type, nullability and default. Reads `migrated_head` and `created_from_models` |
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

## Data migrations over JSON columns

An installed database holds JSON columns whose cell is the JSON scalar `null`
(`jsonb_typeof` is `'null'`), not SQL NULL — whole tables of them. Three
operators raise on a scalar: `jsonb_array_length`, `jsonb_array_elements`
(and its siblings), and `-` (delete a key). `->>`, `?` and `?|` answer NULL
or false and are safe. `||` onto a JSON null does not raise but builds an
array, `[null, {...}]`.

So a revision that reads a JSON column guards it with a **CASE, never an
AND**: PostgreSQL does not promise to evaluate an AND's operands left to
right, so `jsonb_typeof(x) = 'array' AND jsonb_array_length(x) > 0` can still
call `jsonb_array_length` on the scalar. `CASE WHEN jsonb_typeof(x) = 'array'
THEN jsonb_array_length(x) ELSE 0 END > 0` cannot. An operator in an UPDATE's
`SET` is evaluated only for rows its `WHERE` passed, so a `WHERE` guard is
enough there, provided the `WHERE` holds nothing that raises. JSON null is "no
value", like SQL NULL: it moves nothing, and a merge onto it starts from `{}`.

The planner, not the Python, picks the evaluation order, so calling a
revision's data steps on the test session does not prove a guard holds. That
takes the real command over seeded rows: the revision's own test takes
`scratch_database`, runs `run_alembic(db, "upgrade", <the revision before>)`
(found through `ScriptDirectory`, never written by hand), seeds JSON-null,
scalar, empty and real values, ANALYZEs, and runs `alembic upgrade` and
`downgrade` through the revision itself.

## The `media` supertable in tests

`tests/api/conftest.py` builds its schema with `Base.metadata.create_all` and
**never runs Alembic**, so anything a migration creates has to be attached to
the metadata as well or it simply does not exist under test. Two things in this
category, both in `app/models/media_sync.py`:

- the `delete_media_row()` function and the twelve `trg_<table>_delete_media`
  triggers, attached as `after_create` DDL;
- the twelve `<table>_public_id_seq` sequences, declared against the metadata now
  that no column hangs them.

Four guards keep the supertable honest, and a failure in any of them names the
media type that was missed rather than the symptom:

| Test | Guards |
|---|---|
| `tests/unit/test_media_constraints.py` | Every detail table declares the composite FK, the CHECK and the `media_type` column, and the FK is deferred. Alembic autogenerates none of these |
| `tests/api/test_media_supertable.py` | The same, in the database: the triggers really exist, a detail row cannot attach to a media row of the wrong type, and deleting either end cleans up both |
| `tests/api/test_display_name_drift.py` | `media.display_name` is denormalized; this walks every entry and compares the stored value with `compute_display_name` |
| `tests/api/test_public_id.py` | All nine detail routes resolve by `public_id` **and** by `system_id`, and a non-media route still resolves by its own |

A test that invents a `uuid4()` for a link row's `media_id` will now fail on the
foreign key: create a real entry and use its `system_id`. Every media entry gets
its `media` row automatically when it is constructed, so adding the entry is
enough.

## Adding tests for a new media type

Most cross-media coverage is table-driven, so a new media type is mostly a
matter of adding one row to each table and letting the parametrisation fan out.
Look at these files, in this order:

| File | Parametrised over | What to add |
|---|---|---|
| `tests/api/test_media_crud.py` | `CASES` list of `(route, name_field, status_field, model, deleted_record_label)` | One tuple. Covers create 201, get, 404, list, `search_query`, patch, delete + `DeletedRecord`. A create or update fetches nothing (`tests/api/test_save_fetches_nothing.py`), so no network call is made. |
| `tests/api/test_cover_image_bulk.py` | `MEDIA_MODELS` list of `(model, name_field)` | One tuple, otherwise the new table's covers are reported as orphans and deleted. |
| `tests/api/test_data_control_routes.py` | `MEDIA` list of route slugs | One slug (note the `comic` exclusion for routes comic does not have). |
| `tests/api/test_media_type_gating.py`, `tests/unit/test_field_groups.py`, `tests/unit/test_rbac_permissions.py` | `MEDIA_TYPE_KEYS` from the registry | Nothing to add by hand; registering the type in `MEDIA_TABLES` makes these run. |
| `tests/unit/test_link_fields_schema.py` | `LINK_FIELD_MIXINS` | Nothing if the response mixin is registered; a mismatch fails here. |
| `tests/unit/test_release_date_models.py` | `ALL_MEDIA_MODELS` | Nothing if the model is in the list. |
| `tests/unit/test_plan_next_kinds.py` | `EXPECTED_MEMBERS` / `EXPECTED_NON_MEMBERS` | Decide which list the type belongs to. |

A **gated type** needs more than rows in those tables: its label must be
present for its refusal tests to bite. The conftest seeds every label the code
defines session-wide (`ensure_labels`), as every real database has them, so a
narrow mode is never vacuously narrow; a test that counts labels or asserts
`visible_gated_types` has to allow for all of them. The hentai files are the
current template: `test_hentai_entries.py` (CRUD, label, who sees it,
franchises), `test_hentai_shared_records.py` (credits, shared vocabularies, a
session seeing one gated type but not the other - `mode_client` with the
other label in `denials`), `test_hentai_sheets.py`, `test_hentai_tenrai.py`
(the fetch patched, no network; Fill and Replace on an entry with an AniDB link
record every outgoing request and find none beyond Tenrai's) and
`tests/unit/test_hentai_domain.py`.

Type-specific behaviour (autofill mapping, completion rules, sheet formatter)
gets its own files following the comic precedent: `test_comic_model.py`,
`test_comic_schemas.py`, `test_comic_completion.py`, `test_comic_duplicates.py`,
`test_comic_fill_gate.py`, `test_formatter_comic.py` in `tests/unit/`, and
`test_comic_autofill.py` plus the `sample_comic` fixture in `tests/api/`. On the
frontend, `lib/autofill.test.js` pins one expected patch per media type and
`hooks/useFormDefaults.test.js` checks the defaults shape; extend both.
`hooks/useFormDefaults.query.test.jsx`, `pages/admin/FormDefaults.test.jsx` and
`pages/admin/Add.formDefaults.test.jsx` pin how the config is loaded: one shared
cache entry, a failure meaning the built-ins, save and reset writing the cache,
and Add loading it beside the suggestion lists before any form paints.

## Gates that compute over a set, and fixtures that look like decoration

**A fixture that exists to make a negative test bite is load-bearing and looks
like decoration.**

`tests/api/test_pipeline_mode_gate.py` asserts that a session in `safe` or
`normal` **reaches** a pipeline. Both tests take an `nsfw_label` fixture that
appears nowhere in their bodies. Remove it as "unused" and they still pass —
but they now pass because those modes are not actually narrow, which is not
what the tests claim to show.

The mechanism: a mode counts as narrow by comparison against **all** content
labels and **all** field groups. With no labels in the database the comparison
is `set() <= anything`, vacuously true, so `normal` carries everything there is
to carry and is not narrow at all. The label is what makes a narrow mode
narrow, and it is equally load-bearing whether the assertion is that the
narrow session is refused or that it gets through.

Generalised: **any gate that computes over a set is vacuously satisfied when
the set is empty, and an empty set is exactly what a fresh test database gives
you.** The dangerous version of this bug is not a loud failure — it is
`assert response.status_code == 401` against a gate that happens to refuse
everything for an unrelated reason, going green on day one and staying green
through the change that breaks it.

Two rules follow:

1. Populate whatever set the gate computes over, and say in the docstring that
   the fixture is doing that job.
2. Assert the **mirror** case with the *same* fixture — for a refusal, the
   wide session getting through; for a "reaches the handler", a refusal that
   still bites, such as `test_the_role_gate_still_refuses_an_account_without_the_permission`
   — so a green proves the axis under test did the work rather than something
   incidental about the route.

This is the same family as "when a loud refusal is being softened, put the
regression test on the read, not on the write": in both, the assertion runs,
ends green, and measures nothing.

**The deploy hook's refusal is the same shape outside the database.**
`deploy/migrations downgrade` must refuse any revision on the path declaring
`irreversible = True`. Which revisions declare it, and where they sit on the
chain, changes with every release, so a refusal test written against the real
chain would test whatever the chain happens to hold that day.
`tests/unit/test_deploy_scripts.py` therefore builds a
three-revision scratch Alembic chain in `tmp_path` and marks one of them; the
mirror runs the same builder unmarked and asserts the scan passes it through.
The marked revision is what makes the refusal possible, and the scan itself is
extracted from `deploy/migrations` rather than copied, so a change to the hook
cannot leave a green copy of its old behaviour behind.

## An exit code alone is not a pass

`returncode != 0` asserts that *something* went wrong, not that the thing under
test caught it. A refusal guard needs the specific message asserted, not just a
nonzero exit — a script can exit 1 for reasons that have nothing to do with the
guard being tested.

`deploy/backup/restore.sh`'s `--into production` path refuses to run while the
app container is up, because `create_all` at import would collide with
`pg_restore`. A test that only checked `returncode != 0` against a broken
version of that guard would have passed anyway: the broken script still exited
1, but from an unrelated downstream failure rather than from the guard
refusing. Only asserting the exact refusal text on stderr (`"Refusing: the app
service is running"`) tells the two apart.

The sibling hazard is comparing two *computed* values instead of one computed
value against a fixed literal. `verify.sh` compares its restored
`alembic_version` against the value stamped into the dump — but both are read
with a plain `psql -tAc`, and a query that returns zero rows or an unpopulated
column comes back as `""` on both sides just as easily as it comes back with a
real value. `"" == ""` passes, and the drill reports success having proven
nothing. Assert each side is non-empty, with a message naming which one was
empty, *before* comparing them to each other — and prefer comparing against a
fixed literal (like asserting a boolean column is exactly `"t"`) over comparing
two things that can both be empty in the same way.

## A test can assert the wrong copy of the thing it is guarding

A test is only as good as the artefact it reads. `test_backup_scripts.py`
asserts that every executed script under `deploy/backup/` is mode `100755`,
because `systemd`'s `ExecStart` needs the bit set. The first version read it
with `git ls-files -s`, which reports the **index**. It passed against a commit
where every one of those scripts was `100644`.

The index and the commit diverge for a specific and reachable reason. The
development machines are Windows with `core.fileMode` off, so `chmod +x` there
never reaches git; the bit has to be set with `git update-index --chmod=+x`,
which stages it. But committing with an explicit pathspec — `git commit -- <paths>`,
which this project requires so a session cannot sweep another's staged work —
**re-reads those paths from the working tree**, discarding a change that exists
only in the index. The index then says `100755`, the commit says `100644`, and
a test reading the index is green against a broken commit.

In CI the two always agree, because a fresh checkout makes the index equal
`HEAD`. So the failure is invisible exactly where the code is written and
invisible again where it is checked. The test now reads `git ls-tree -r HEAD`.

Two things generalise from it:

- **Assert the artefact that ships.** For anything git carries as metadata
  rather than content — a file mode, a symlink target, whether a path is
  tracked at all — read the commit, not the index or the working tree.
- **Nothing failed when this shipped.** The test passed locally, passed in CI,
  and was absent from the commit it was written to protect. It was caught
  because the pull request's changed-file count looked too small, and a
  `git show --stat` confirmed the mode changes were not in it. When a check and
  its delivery mechanism can fail independently, a green check is evidence about
  the check only.

## A green count test still needs to count the right things

`tests/api/test_credit_counts_are_batched.py` guards an N+1 by asserting the
number of queries a list endpoint issues does not grow with the number of rows.
Two things make that kind of test worth writing carefully.

- **Assert the count, not just the numbers.** An N+1 returns exactly the right
  `credit_count` for every row; it is only slow. A test that checks the values
  passes just as happily with the regression back in place, which is why the
  file asserts both and says so.
- **Do not count the harness.** The suite runs each test in a nested
  transaction, and its `SAVEPOINT` / `RELEASE` statements go through the same
  `before_cursor_execute` hook the counter listens on. Worse, the harness emits
  one *more* of them once the test has committed between two measurements — so
  the first version of this test failed 9 against 8 on its own scaffolding
  while the endpoint's real query count was flat. The counter filters
  transaction-control statements out.

Prove such a test bites before trusting it: stash the fix, run it, and check
it fails by a margin that grows (here 24 against 12 rather than 9 against 8).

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

## What CI runs

`.github/workflows/ci.yml` (workflow name `Tests`) runs on **every pull
request and every merge-queue run** (`pull_request` and `merge_group`), and on
nothing else: a push to a feature branch, to `dev` or to `main` runs no CI at
all, which is why every branch reaches `dev` by pull request (`CLAUDE.md`, "Git
Branches").

**A pull request's own run says the change works by itself; what lands is
tested again.** `test` is a required check on both `main` and `dev`, and what
makes the merged tree a tested tree differs by branch:

- **`dev` merges through a merge queue.** `gh pr merge <n> --auto` (or "Merge
  when ready") queues a pull request once its own run is green. The queue
  builds a temporary branch of `dev` plus every pull request queued ahead of
  it plus this one, runs `test` on that as a `merge_group` run, and merges
  only if it passes. Three pull requests queued together are tested as `dev
  + A`, `dev + A + B` and `dev + A + B + C` at once; if B fails, B leaves the
  queue and C is retested as `dev + A + C`. A branch is never brought up to
  date by hand, so landing one pull request does not re-run the others.
- **`main` has no queue and no up-to-date requirement.** A release is one
  pull request at a time and `main` moves only when one merges, so a release
  run - its head merged onto `main` - tests the tree that deploys. The strict
  rule is off on purpose: every release merge puts a merge commit on `main`
  that `dev` never receives, and the rule would count those commits and
  report the next release behind, with no file different.

Without one of those, merging a second pull request first would land a
combination nothing had tested.

There is one job, `test`:

1. Starts a `postgres:17` service with user/password `postgres`. Five variables reach the job env: those two,
   plus `APP_ENV=development` and throwaway values for `JWT_SECRET_KEY` and
   `ADMIN_PASSWORD`. There is no `POSTGRES_DB`: the run creates its own
   database, on CI exactly as on a laptop — the runner has no `.env`, and without them the startup
   secret check refuses to boot and every API test fails.
2. Checks out with the whole history and decides whether the pull request
   changes anything but documentation (below). Every later step runs only if
   it does.
3. Python 3.13 (same as the Docker image), `pip install -r requirements-dev.txt`.
4. **One Alembic head**: `alembic heads` must print exactly one line. Two
   revisions parented on one revision merge cleanly in git and collide only
   in Alembic's graph; in a merge-queue run that is the combination under
   test, and this step fails within seconds instead of at
   `test_migrations_build_the_schema.py` near the end. It reads the revision
   files and needs no database.
5. `ruff check .`
6. `shellcheck deploy/migrations deploy/backup/*.sh`
7. `pytest -q -p no:cacheprovider`: the full suite in a merge-queue run and
   on a pull request into `main`; on a pull request into `dev`, the selection
   below.
8. Node 20, `npm ci` in `frontend/`.
9. `npm run lint`
10. `npm run test:run`
11. `npm run build`

### A pull request into `dev` runs a selected backend suite

Only the merge-queue run tests the tree that lands on `dev`, so that is where
the full suite runs; a pull request's own run is the fast feedback.
`scripts/pr_tests.py <base> <head>` prints what it runs:

- `tests/unit` and `tests/services`, always;
- every file under `tests/api/` the pull request adds or edits;
- when it touches `alembic/` or `app/models/`: the two generic migration
  guards, and every API test file that names a revision the pull request
  adds - that revision's own test;
- **everything**, when it touches the harness: either conftest,
  `tests/databases.py`, `pytest.ini`, a requirements file, `ci.yml` or the
  script itself.

Everything else in the job - lint, shellcheck, the frontend - runs in full
every time. The cost is that an API failure the selection does not cover
surfaces when the pull request is queued rather than on the pull request, and
it still cannot land: the queue run gates the merge. A pull request into any
other base, and every merge-queue run, gets the full suite. The required check
is still the one job, `test`, so the ruleset needs nothing different.

### A documentation-only pull request skips the job

The job's first step after the checkout diffs the pull request against its base
(`git diff --name-only <base>...<head>`, with the checkout at `fetch-depth: 0`
so the base is present). A merge-queue run has no pull request payload, so it
diffs the merge group's own base and head instead — the whole queued
combination, which is documentation only when every pull request in it is.
When every changed path is under `docs/` or ends in
`.md` — `README.md` and `CLAUDE.md` included, wherever they sit — every other
step is skipped, and `test` reports passed within seconds. One changed file of
any other kind runs the whole job, and so does an empty diff: the fast path is
taken only on positive evidence that nothing but documentation moved.

The run's log says which way it went: the deciding step prints every changed
path, and on the fast path its last line is `Documentation only: every other
step is skipped.`, with each later step marked skipped.

**It is a step condition, not a workflow-level `paths-ignore`.** A workflow
that does not run reports nothing, and a required check that is never reported
leaves the pull request blocked for ever. Skipping the steps inside a job that
does run reports `test` as passed, which is what the ruleset waits for.

The `postgres:17` service still starts, because a service cannot depend on a
step's output; that is most of the few seconds a documentation-only run takes.
Nothing in the suites reads a file under `docs/` or a Markdown file, which is
what makes skipping them sound — a test that starts to would have to be
covered by narrowing the rule.

**The workflow deploys nothing**, and there is no second job. A red run is
therefore always a real test failure and never a failed release. Deploying is
`deploy.yml`, a separate workflow that triggers on a push to `main` and calls
the platform's pipeline on the box's own runner — `ci.yml` runs on
`ubuntu-latest`, holds no credentials for production and never reaches it. See
[deployment-selfhost.md](deployment-selfhost.md). CI's only relationship with
production is that the pull request is the gate everything passes through
first.

## Known gaps

- `tests/services/` holds four files of pure pipeline checks; the
  mocked-external service tests once planned there (Tenrai client, image
  manager, Sheets) were never written. Integration code is covered indirectly
  by API tests that drive the pipelines with the sources patched out; a save
  makes no external call at all.
- HTTP mocking is mixed: five unit files use `responses`
  (`test_comicvine_search.py`, `test_openlibrary_search.py`,
  `test_tenrai_lookup.py`, `test_tenrai_search.py`, `test_tmdb_search.py`), the
  rest patch with `monkeypatch`.
- No end-to-end browser tests (no Playwright) and no coverage threshold. The
  API tier builds its schema with `create_all`; a migration that diverges from
  the models is caught by the migration guards, not by the API tests.
- `frontend/src/theme-tokens.test.js` is a lint disguised as a test; it runs
  under vitest because there is no custom ESLint rule for it.
- Only Anime and Comic have `sample_*` row fixtures; other media types are
  built inline in each test file.
