# Writing tests

Last verified: 2026-12-10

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
hand; use the fixtures above. It presents as "my route 401s / my field is
missing" with nothing wrong in the code under test.

Sample rows are `flush()`ed, not committed, so they are visible to the request
under test and vanish at teardown. Anything you need for other media types you
create inline (most files do) or add here.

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

Because the API tier's schema comes from `create_all`, anything a migration
creates has to be attached to the metadata as well or it does not exist under
test. Two things in this category, both in `app/models/media_sync.py`:

- the `delete_media_row()` function and the twelve `trg_<table>_delete_media`
  triggers, attached as `after_create` DDL;
- the twelve `<table>_public_id_seq` sequences, declared against the metadata
  because no column hangs them.

Four guards keep the supertable honest, and a failure in any of them names the
media type that was missed rather than the symptom:

| Test | Guards |
|---|---|
| `tests/unit/test_media_constraints.py` | Every detail table declares the composite FK, the CHECK and the `media_type` column, and the FK is immediate (not deferrable). Alembic autogenerates none of these |
| `tests/api/test_media_supertable.py` | The same, in the database: the triggers really exist, a detail row with no media row, or one of the wrong type, is refused at its INSERT, and deleting either end cleans up both |
| `tests/api/test_display_name_drift.py` | `media.display_name` is denormalized; this walks every media entry and compares the stored value with `compute_display_name` |
| `tests/api/test_public_id.py` | All nine detail routes resolve by `public_id` **and** by `system_id`, and a non-media route still resolves by its own |

A test that invents a `uuid4()` for a link row's `media_id` fails on the
foreign key: create a real media entry and use its `system_id`. Every media
entry gets its `media` row automatically when it is constructed, so adding the
media entry is enough.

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
