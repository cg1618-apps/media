# Architecture

Last verified: 2026-12-12

Authentication (login, JWT cookie) is in `authentication.md`; permissions,
roles and content labels are in `authorization.md`; this page only says where
those hook in.

## Request flow

```
browser (React SPA, fetch /api/...)
  -> uvicorn on :8000  (or Vite dev proxy 5173 -> 8000)
  -> FastAPI app (app/main.py)
       global exception handler (500 -> {"detail": "An unexpected server error occurred."})
       /static/library|quotes/* -> StaticFiles            uploads, quote images (local disk)
       /api/covers/*            -> routers/covers.py      cover images, behind the visibility gate
       /assets/*   -> StaticFiles("frontend_dist/assets") Vite bundle
       /api/*      -> routers (app/routers/*)
            Depends(get_db)              one SQLAlchemy session per request
            Depends(get_viewer)          who is asking (cookie -> user -> role -> permissions)
            Depends(require_manage_catalog)  401 unless the viewer holds it
            -> services (domain / pipelines / integrations / rbac)
            -> models (SQLAlchemy) -> PostgreSQL
       /{path}     -> SPA catch-all (last route) serves frontend_dist/index.html
```

Routers are thin: validation via Pydantic schemas (`app/schemas`), DB access via
the session, business rules delegated to `app/services`. Responses are
Pydantic response models; errors are `HTTPException` with a `detail` string,
which is the one error shape the SPA understands.

## Package map

```
app/
  main.py          app factory, boot sequence, router registration, SPA catch-all
  config.py        Settings (pydantic-settings); the only place env vars are read
  database.py      engine, SessionLocal, Base, get_taipei_now()
  dependencies.py  get_db, get_current_user_id
  registry.py      MEDIA_REGISTRY: one MediaTypeSpec per media type
  schema_guard.py  ensure_schema(): decides whether to create_all on boot
  models/          SQLAlchemy models (one module per table group)
  schemas/         Pydantic request/response models
  routers/         one APIRouter per resource; _factory.py and _patching.py are shared
  services/
    domain/        pure business rules: hierarchy, derivation, checking, completion,
                   credits, duplicates, plan_next, search, seasonal, order ...
    pipelines/     Fill / Replace / Pull / Backup: runner.py, specs.py, tabs.py + per-op modules
    integrations/  outbound HTTP: tenrai, anilist, tmdb, omdb, imdb, comicvine, igdb,
                   steam, dlsite, openlibrary, sheets; image_manager and
                   image_library are local-disk image storage, not HTTP out
    rbac/          permissions, resolver (Viewer), enforcement, field_gate, cache, seed
    calculation.py cover-image bookkeeping used by Data Control "Calculate"
    fetch_report.py  what a fetch reports: a source's failure or a spent quota
    rate_limit.py  the login and reset rate limiter
    review_summary.py  the counts behind Calculate & Review
    security.py    bcrypt hashing, JWT create/decode
  utils/           stateless helpers: formatter (sheet row <-> model), parsers for each
                   external API, media_resolver (type key -> model), constants, release_date ...
alembic/           migrations (env.py reuses app.database.SQLALCHEMY_DATABASE_URL)
frontend/          React + Vite SPA; builds to frontend_dist/
tests/             unit (no DB) and api (PostgreSQL) tiers, see testing.md
```

### Routers and prefixes

All routers are registered in `app/main.py` in this order (order matters for
the catch-all, which is last, and for `seasonal`).

| Module | Prefix | Notes |
| --- | --- | --- |
| `auth` | `/api/auth` | login / logout / me |
| `health` | `/api/health` | the deploy's health probe: database reachable and at the code's Alembic head |
| `options` | `/api/options` | system options (three tiers) |
| `aliases` | `/api/aliases` | source values and aliases |
| `constants` | `/api/constants` | enum vocabularies for the SPA |
| `fx_rates` | `/api/fx-rates` | |
| `collection` | `/api/collection` | |
| `franchise` | `/api/franchise` | |
| `series` | `/api/series` | |
| `anime` | `/api/anime` | factory router nested in a prefix-less router that adds `GET /api/anime/search-mal` and `/mal-prefill/{mal_id}` |
| `anime_movie` | `/api/anime-movie` | factory, no series; adds `GET /api/anime-movie/search-mal` and `/mal-prefill/{mal_id}` |
| `cartoon` | `/api/cartoon` | factory; adds `GET /api/cartoon/search-tmdb` and `/tmdb-imdb-id` |
| `movie` | `/api/movies` | factory; adds `GET /api/movies/search-tmdb` and `/tmdb-imdb-id` |
| `tv_show` | `/api/tv-shows` | factory; adds `GET /api/tv-shows/search-tmdb` and `/tmdb-imdb-id` |
| `manga` | `/api/manga` | factory; adds `GET /api/manga/search-mal` and `/mal-prefill/{mal_id}` |
| `note` | `/api/notes` | |
| `book` | `/api/book` | factory; adds `GET /api/book/search-mal`, `/mal-prefill/{mal_id}` and `/search-openlibrary` |
| `comic` | `/api/comic` | factory router nested in a prefix-less router that adds `GET /api/comic/search-comicvine` |
| `game` | `/api/game` | factory router nested in a prefix-less router that adds `GET /api/game/search-igdb` and `GET /api/game/igdb-names/{igdb_id}` |
| `h_comic` | `/api/h-comic` | factory; adds `GET /api/h-comic/search-mal` and `/mal-prefill/{mal_id}`, 404 to a mode that hides the type (`_gated_type.py`); a gated type |
| `hentai` | `/api/hentai` | factory; adds `GET /api/hentai/search-mal` and `/mal-prefill/{mal_id}`, 404 to a mode that hides the type (`_gated_type.py`); a gated type |
| `h_game` | `/api/h-game` | factory router nested in a prefix-less router that adds `GET /api/h-game/search-igdb` and `GET /api/h-game/igdb-names/{igdb_id}`, 404 to a mode that hides the type (`_gated_type.py`); a gated type |
| `order` | `/api/order` | |
| `media_relation` | `/api/media-relation` | |
| `game_choice` | `/api/game-choice` | a game's choice graph and each viewer's marks on it |
| `game_note_section` | `/api/game-note-sections` | the note sections one game defines for itself |
| `plan_next` | `/api/plan-next` | |
| `quote` | `/api/quote` | |
| `meme` | `/api/meme` | |
| `resources` | `/api/resources` | the site-wide Resources page |
| `seasonal` | `/api/seasonal` | two routers: `catalogue_router` (the current season and the catalogue's seasons, ungated), registered first so its `/catalogue` is not taken by `router`'s `/{seasonal_id}`, and `router` (an account's own rows, `self.list`) |
| `statistics` | `/api/statistics` | counts of the catalogue |
| `dashboard` | `/api/dashboard` | the handler's summary; recently added |
| `search` | `/api/search` | server-side search endpoint |
| `announcements` | `/api/announcements` | |
| `images` | `/api/images` | the image library |
| `covers` | `/api/covers` | cover files, behind the visibility gate |
| `form_defaults` | `/api/form-defaults` | |
| `random_picker_defaults` | `/api/random-picker-defaults` | |
| `data_control` | `/api/data-control` | Fill / Replace / Pull / Backup / Clean / Calculate / Check |
| `system` | `/api/system` | |
| `person` | `/api/person` | includes `GET /api/person/search-mal` |
| `person_work_images` | `/api/person` | |
| `character` | `/api/character` | |
| `character_identity` | `/api/character-identity` | |
| `publisher` | `/api/publisher` | |
| `studio` | `/api/studio` | |
| `credits` | `/api/credits` | |
| `completeness` | `/api/completeness` | |
| `casting` | `/api/casting` | |
| `roles` | `/api/roles` | RBAC admin |
| `access_modes` | `/api/access-modes` | RBAC admin |
| `users` | `/api/users` | RBAC admin |
| `account` | `/api/account` | the signed-in account's own settings |
| `me_list`, `me_ratings`, `me_favorites`, `me_highlights`, `me_copies` | `/api/me` | the signed-in account's personal rows |
| `content_labels` | `/api/content-labels` | visibility labels |
| `requests` | `/api/requests` | requests and reports |
| `needs_work` | `/api/needs-work` | |

To print the live route table:

```powershell
venv\Scripts\python.exe -c "from app.main import app;[print(sorted(r.methods),r.path) for r in app.routes if hasattr(r,'methods')]"
```

Endpoint-level detail (parameters, bodies) is in `api.md`.

## The media-type registry and router factory

All twelve media types share one router shape. What differs per type is declared
once in `app/registry.py` as a frozen `MediaTypeSpec`; `app/routers/_factory.py`
(`make_media_router(spec)`) turns it into an `APIRouter`. Every type, anime
and anime movie included, is an ordinary registry entry; types differ only in
the hooks they declare.

### `MediaTypeSpec` fields

| Field | Meaning |
| --- | --- |
| `key` | internal key, e.g. `tv_show`; the `MEDIA_REGISTRY` dict key |
| `owner_type` | hyphenated key used by notes, remarks, credits, plan-next and visibility (`OWNER_TABLES`), e.g. `tv-show`. Never use `key` for those. |
| `label` | human label for messages and OpenAPI tags (`"<label> Management"`) |
| `route` | URL segment: `/api/<route>` (`movies`, `anime-movie`, ...) |
| `model`, `create_schema`, `update_schema`, `response_schema` | SQLAlchemy model and the three Pydantic schemas |
| `status_field` | `watching_status` or `reading_status`; used by the complete endpoint |
| `list_filters` | column names accepted as equality query params on the list endpoint |
| `hierarchy_names` | semantic key (`en`, `cn`, `roman`, `jp`, `alt`) -> name column, passed to the hierarchy resolver |
| `search_fields` | columns matched by `?search_query=`; empty tuple disables search |
| `resolve_hierarchy` | `(db, franchise_id, series_id, names) -> (franchise_id, series_id)`; creates or finds parents |
| `mark_completed` | `(entry) -> None`, sets status/timestamps on `POST /{id}/complete` |
| `has_series` | `False` for anime movie, whose table has no `series_id` |
| `extra_filters` | optional `(query, query_params) -> query` for non-equality filters (anime: `?airing_season=SPR 2024`) |

### Routes the factory generates per type

| Method | Path | Auth | Behaviour |
| --- | --- | --- | --- |
| GET | `/api/<route>/` | viewer | list; `list_filters`, `extra_filters`, `search_query`; visibility applied via `apply_entry_visibility`; link fields and plan flags attached |
| GET | `/api/<route>/{id}` | viewer | 404 for missing **and** for hidden entries (indistinguishable by design) |
| POST | `/api/<route>/` | admin | resolve parents, pop plan flags, write the list row, `run_save_derivations` (`app/services/domain/save_derivations.py`: ids from links, post-processing, built-in orders, size groups, anime's `ep_previous` and seasonal rows), commit. No save fetches from an external source: the Add and Modify pages call the single-entry Replace route after it |
| PUT | `/api/<route>/{id}` | admin | full update, then the same `run_save_derivations` |
| PATCH | `/api/<route>/{id}` | admin | column patch through `_patching.apply_column_patch` (whitelisted columns), then the same `run_save_derivations` |
| POST | `/api/<route>/{id}/complete` | admin | `mark_completed` on the entry + `finish_list_row` on the caller's list row, which stamps `completed_at`; POST / PUT / PATCH write the personal half without that stamp |
| DELETE | `/api/<route>/{id}` | admin | deletes credit links, plans, relations and cast rows (foreign keys), its image attachments, and its cover file unless anything else uses it; logs to the deleted-record table |

Field-level gating (`app/services/rbac/field_gate.gate`) is applied to
responses so viewers without a permission do not receive the gated columns;
see `authorization.md`.

### Adding a media type

1. Model in `app/models`, schemas in `app/schemas`, Alembic migration.
2. Hierarchy resolver and the two completion halves, `mark_*_catalog` and
   `mark_*_list`, in `app/services/domain` (or reuse existing ones).
3. A `MediaTypeSpec` in `MEDIA_REGISTRY`; a two-line `app/routers/<type>.py`
   calling `make_media_router`; `include_router` in `main.py`.
4. Register the type in `app/utils/media_resolver.MEDIA_TABLES` (and
   `OWNER_TABLES`) so notes, credits and visibility can address it.
5. A `PipelineSpec` in `app/services/pipelines/specs.py` and a `SheetTab` in
   `tabs.py` if it has Fill/Replace/Backup.
6. Tests: see [testing/writing-tests.md](testing/writing-tests.md#adding-tests-for-a-new-media-type).

## The pipeline runner

`app/services/pipelines/runner.py` is the single Fill/Replace loop. Per-type facts live in
`specs.py` as a frozen `PipelineSpec`:

| Field | Meaning |
| --- | --- |
| `key`, `label`, `model` | hyphenated type key (`anime-movie`), label, model |
| `extract_id` | per entry, before queueing (e.g. parse a MAL/TMDB/Comic Vine id from a link) |
| `fill_eligible(db, entry)` / `fill(db, entry)` | which entries to fetch, and the fetch+write |
| `fill_sleep` | pause between fetches (`MAL_PAUSE = 1`, `COMICVINE_PAUSE = 1`) |
| `post_process(entry, db)` | every entry after the queue (derivations) |
| `fill_after`, `replace_after` | `(progress message, fn(db))` steps run after the loop |
| `budget()` | `False` stops early and reports the rest - Comic Vine's hourly budget (comic) and the Steam storefront's window (game, h-game). OMDb's daily quota is not a budget: a spent day skips only the ratings, inside the autofill, and the run carries on with TMDB |
| `in_fill_all`, `in_replace_all` | whether "Fill All"/"Replace All" include this type |
| `replace_select(db)` / `replace(db, entry, bulk)` | bulk Replace; `None` means no bulk Replace |
| `single_after` | steps after a single-entry Replace |

`run_fill`, `run_replace`, `run_replace_single` and `run_all` are async
generators yielding `data: {json}\n\n` SSE frames
(`status=processing|complete|error`, `current_entry`, `processed`, `total`).
External fetches are synchronous `requests` calls, so each one runs in
`run_in_threadpool`; the `await` keeps the SSE stream and every other request
alive. `request.is_disconnected()` is checked between entries and raises
`CancelledError` so a closed tab stops the run. Each entry's fetch runs
inside a fetch report (`collecting`, `app/services/fetch_report.py`): an
autofill that catches its source's failure records it there, so the entry
counts as failed in a Fill or Replace and the single-entry Replace answers a
warning, while what the other sources wrote is kept. A source skipped because
its daily quota is spent (OMDb, `fetch_quota_spent`) is neither: a run counts
the entry as not refreshed and says how many, and the single-entry Replace
answers a warning. One row is written to the
data-control log per run the user actually started (`log_action=False` for
sub-pipelines under Fill All / Replace All).

`tabs.py` is the matching registry for Google Sheets: `SHEET_TABS` declares
each tab's name, model, parser and **restore order** once; Backup writes and
Pull restores from that list.

### How `/api/data-control` routes are generated

`app/routers/data_control.py` declares literal routes first (`/fill/all`,
`/replace/all`, `/backup`, `/pull`, `/pull/areas`, `/clean/scan` and
`/clean/apply`, the Calculate and Check endpoints), then loops:

- `for spec in PIPELINES.values()`: `POST /fill/<key>`, `POST /replace/<key>`
  (only if `replace_select` is set), `POST /replace/<key>/{entry_id}`.

`POST /pull/areas/{area}` takes its area from `AREAS`
(`app/services/pipelines/areas.py`), which holds one per entry tab in
`MEDIA_TYPE_FOR_TAB` plus five more. Fill/Replace/Backup/Pull return
`StreamingResponse` (SSE); Calculate returns JSON, with a 404/400 mapped from
the result dict. Adding a type to
`PIPELINES` therefore adds its routes with no router edit.

## Boot sequence (`app/main.py`)

At import time:

1. One `static/covers/<owner_type>/` directory per entry in
   `image_manager.COVER_OWNERS`, plus `static/quotes` (quote images are
   local-only and keep their own flat directory).
2. `ensure_schema(engine)` (`app/schema_guard.py`): `migrated` -> nothing;
   `empty` -> `create_all` + warning to stamp Alembic; `unmanaged` (tables
   but no `alembic_version`) -> warning, nothing created. Alembic owns the
   schema; this only stops a dropped database from silently reappearing.
3. `FastAPI(...)` is created with the `lifespan` below, `/static/library`,
   `/static/quotes` and (if `frontend_dist/` exists) `/assets` are mounted -
   `static/covers/` deliberately is not, since a cover URL is constructible
   from an entry id and `routers/covers.py` serves it behind the visibility
   gate instead - routers included, catch-all
   added last.

In the lifespan (before the first request), after `settings.validate_secrets()`
and `copy_legacy_cover_folders(COVER_DIR)` (the old `novel/` cover folders
copied to `book/`, see
[external-sources/cover-images.md](external-sources/cover-images.md);
an `OSError` there is logged and does not stop the start):

1. `ensure_rbac_seed(db)` -- idempotent role/permission seed
   (`app/services/rbac/seed.py`).
2. `ensure_access_mode_seed(db)` and `ensure_labels(db)`, then
   `ensure_shared_accounts(db)` -- creates `shared-normal` and
   `shared-borderline` if missing, and re-asserts each one's role (and its
   seeded mode, if it has no mode at all).
3. Admin user: create `admin` with `ADMIN_PASSWORD` if missing; attach the
   admin role to an `admin` row that has `role_id IS NULL` (one restored from
   a backup); then `ensure_admin_accounts_modeless` and
   `ensure_no_admin_installation_owner`. Exceptions here are logged, not
   raised.

## Configuration

`app/config.py` defines `Settings(BaseSettings)` reading `.env` (encoding
utf-8, case-insensitive, unknown keys ignored) and exposes a cached module
singleton `settings`. There is one derived property left,
`sqlalchemy_database_url`: `DATABASE_URL` verbatim when set, otherwise a
localhost URL assembled from the `POSTGRES_*` parts. It is taken at face value
and deliberately not second-guessed, so a stale `DATABASE_URL` in `.env`
breaks the app rather than being quietly skipped. Never call `os.getenv`
elsewhere. Full variable table: `setup-local.md`.

## Database engine and sessions

`app/database.py`: `create_engine(url, pool_size=10, max_overflow=20,
pool_pre_ping=True, pool_recycle=1800)`, `SessionLocal =
sessionmaker(autocommit=False, autoflush=False)`, `Base = declarative_base()`.
`get_taipei_now()` returns a naive Asia/Taipei datetime used as the default
for timestamp columns. All ids are UUID `system_id` columns.

## Dependency injection (`app/dependencies.py`, `app/services/rbac/resolver.py`)

| Dependency | Returns | Use |
| --- | --- | --- |
| `get_db` | one `Session` per request, closed in `finally` | every DB route |
| `get_viewer` | `Viewer` (username, role, permission set, active access mode); anonymous viewer if no/invalid cookie. Cached per request by FastAPI's dependency cache. | read routes that filter by visibility |
| `require_permission(perm)` | dependency factory for a single permission; raises **401** (never 403). Consults the user row, so a deleted user or a role that lost the grant is rejected even with a valid token. | every gate |
| `require_admin_authz`, `require_manage_catalog`, `require_manage_pipelines` | the three capabilities, bound once at import. There is deliberately no single "is an admin" dependency — grepping for a capability has to find every route holding it. | write and admin routes |
| `get_current_user_id` | `viewer.user_id` or **401**. Asks for a person rather than a permission. | routes that scope a row to the caller |

Permission sets per role are cached in-process (`rbac/cache.py`) and bumped on
every grant change; the cache assumes a single process, which every runtime
here is (`entrypoint.sh` starts one uvicorn worker).

## SPA catch-all

`GET /{full_path:path}` is the last route and is excluded from the schema.
If `frontend_dist/index.html` is missing it returns a JSON hint to run
`npm run build`. Otherwise it resolves `frontend_dist/<full_path>` and serves
it **only if** the resolved path is inside the dist directory, is not the
directory itself, and is a regular file; everything else (client-side routes,
`..%2F` traversal attempts) gets `index.html`. Unit test:
`tests/unit/test_spa_catch_all.py`.

**Caching.** `index.html` is served with `Cache-Control: no-cache`, so the
browser revalidates it on every load. Everything under `/assets/` is served by
`HashedAssets` with `public, max-age=31536000, immutable`, because Vite names
those files after their content hash: a name never changes meaning, and a
deploy deletes the names the previous build used. Without the `no-cache` on
`index.html`, a browser reusing a stale copy after a deploy requests assets
that no longer exist - a 404 on `/assets/index-<hash>.js` in the access log -
and draws a blank page until a hard refresh. A 404 under `/assets/` is not
marked immutable, since the next deploy may bring that file. Other files at
the dist root (the favicons) keep their names across builds and carry no
cache header.

## Logging

Standard `logging`; each module uses `logging.getLogger(__name__)`, and
`app/logging_config.py` configures it once at startup. The global exception
handler logs unhandled exceptions with a traceback and returns a generic 500 so
stack traces never reach the client. The line format, the request id and how
production is read are [logging.md](logging.md).

## Frontend in one paragraph

`frontend/src` is a React 18 SPA (react-router 6, TanStack Query for data
fetching, Tailwind v4 with semantic colour tokens, `@xyflow/react` for the
relation graph and a game's choice graph). Pages call `/api/...` with native `fetch` through
`src/api/endpoints.js`; auth state comes from the `me` endpoint
(`contexts/AuthContext`). Vite proxies `/api` and `/static` to :8000 in dev
and builds to `frontend_dist/` for uvicorn. Files in `frontend/public/`
(the site favicons) are copied unchanged to the root of `frontend_dist/`
by Vite's default `publicDir`, so the SPA catch-all above serves them as
real files rather than falling through to `index.html`. Page and component
detail:
`frontend/pages.md`, `frontend/components.md`, `frontend/admin-pages.md`.
