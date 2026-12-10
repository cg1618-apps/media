# Dependencies

Last verified: 2026-12-10

Backend versions are exact pins (`==`) in `requirements.txt`; dev tools use
minimum bounds; npm uses caret ranges with `frontend/package-lock.json` as the
lock.

## Python runtime (`requirements.txt`)

Installed into the Docker image from `python:3.13-slim` (`dockerfile`) and in
CI with Python 3.13.

| Package | Version | Used by | Purpose |
|---|---|---|---|
| `fastapi` | 0.135.1 | `app/main.py`, all `app/routers/*` | Web framework: routing, dependency injection, response models |
| `pydantic` | 2.12.5 | `app/schemas/*` | Request/response validation and serialisation |
| `pydantic-settings` | 2.14.2 | `app/config.py` | Reads every env var once into `settings` (also loads `.env`) |
| `uvicorn` | 0.41.0 | `entrypoint.sh`, dev command | ASGI server that runs the app |
| `python-multipart` | 0.0.22 | `app/routers/auth.py` | Form parsing for `OAuth2PasswordRequestForm` on login |
| `sqlalchemy` | 2.0.48 | `app/database.py`, `app/models/*`, services | ORM and query layer |
| `psycopg2-binary` | 2.9.11 | `app/database.py` (via the URL) | PostgreSQL driver, prebuilt wheel |
| `alembic` | 1.18.4 | `alembic/`, `app/schema_guard.py`, `app/routers/health.py`, `app/utils/entity_vocab.py` | Schema migrations; `/api/health` compares the database's revision with the code's head |
| `bcrypt` | 5.0.0 | `app/services/security.py`, `app/models/account_code.py` | Password and account-code hashing, called directly |
| `PyJWT` | 2.11.0 | `app/services/security.py`, `app/services/rbac/resolver.py`, `app/services/rbac/cover_viewer.py` | Sign and verify the `access_token` cookie |
| `gspread` | 6.2.1 | `app/services/integrations/sheets.py` | Google Sheets client for Backup and Pull |
| `google-auth` | 2.48.0 | `app/services/integrations/sheets.py` | Service-account credentials for Google Sheets (Backup and Pull). Nothing else uses it. |
| `requests` | 2.32.5 | `app/services/integrations/{anilist,comicvine,dlsite,hltb,igdb,image_manager,omdb,openlibrary,steam,tenrai,tmdb}.py` | HTTP calls to the metadata APIs and cover downloads |
| `pytz` | 2026.1.post1 | `app/database.py` | `Asia/Taipei` timezone for `get_taipei_now()` |
| `tenacity` | 9.1.4 | `app/services/integrations/{comicvine,dlsite,igdb,imdb,omdb,openlibrary,steam,tenrai,tmdb}.py`, `app/services/domain/autofill.py` | Retry with backoff around external API calls |
| `Pillow` | 11.3.0 | `app/services/integrations/{image_manager,image_library}.py` | Image decoding, resizing and thumbnails |

## Python dev and test (`requirements-dev.txt`)

`pip install -r requirements-dev.txt` installs the runtime set too (`-r
requirements.txt`).

| Package | Bound | Used by | Purpose |
|---|---|---|---|
| `pytest` | >=8.0 | `tests/` | Test runner (`pytest.ini` holds the config) |
| `pytest-cov` | >=5.0 | optional `--cov` runs | Coverage report; no threshold is enforced |
| `httpx` | >=0.27 | `fastapi.testclient.TestClient` (indirect) | Transport that Starlette's `TestClient` requires; its `anyio` plugin also serves the `pytest.mark.anyio` tests |
| `freezegun` | >=1.5 | `tests/unit/test_security.py`, `test_rate_limit.py` | Travel time to test JWT expiry and the rate limiter's window |
| `responses` | >=0.25 | seven `tests/unit/` search and lookup files ([testing.md](testing.md#known-gaps)) | Mocks `requests` |
| `ruff` | >=0.6 | `ruff.toml`, CI | Lint and formatter for the backend |
| `pyyaml` | >=6.0 | `tests/unit/test_prod_compose.py`, `test_deploy_workflow.py`, `test_backup_scripts.py` | Parses `docker-compose.prod.yml` and the workflows in their guard tests |

## npm runtime (`frontend/package.json` dependencies)

| Package | Range | Used by | Purpose |
|---|---|---|---|
| `react` | ^18.3.0 | everything under `frontend/src` | UI library |
| `react-dom` | ^18.3.0 | `frontend/src/main.jsx` | DOM renderer |
| `react-router-dom` | ^6.27.0 | `App.jsx`, cards, pages | Client-side routing |
| `@tanstack/react-query` | ^5.60.0 | `hooks/useApiQuery.js`, `hooks/useLibraryState.js`, `hooks/useMediaCacheUpdate.js`, `api/mutations/useMediaMutation.js` | Server-state cache: queries, mutations, cache patching after edits |
| `@xyflow/react` | ^12.11.3 | `components/relations/{RelationGraph,RelationNode,FanEdge}.jsx`, `components/game-choices/Choice{Graph,Node,Edge,Branch}.jsx` | Pan/zoom canvas, custom nodes and edges for `/relations` and a game's choice graph |

## npm dev (`frontend/package.json` devDependencies)

| Package | Range | Purpose |
|---|---|---|
| `vite` | ^6.0.0 | Dev server on :5173 and production bundler (`frontend_dist/`) |
| `@vitejs/plugin-react` | ^4.3.4 | JSX transform and Fast Refresh; also loaded in `vitest.config.js` |
| `tailwindcss` | ^4.2.2 | Utility CSS; theme tokens live in `src/index.css` |
| `@tailwindcss/vite` | ^4.0.0 | Tailwind v4 Vite plugin (no PostCSS config needed) |
| `vitest` | ^2.0.0 | Test runner (`test`, `test:run`, `test:ui` scripts) |
| `jsdom` | ^25.0.0 | DOM environment for vitest |
| `@testing-library/react` | ^16.0.0 | Render components and query the DOM in tests |
| `@testing-library/jest-dom` | ^6.0.0 | DOM matchers, loaded by `src/test-setup.js` |
| `@testing-library/user-event` | ^14.0.0 | Realistic clicks and typing in component tests |
| `eslint` | ^9.39.5 | Linter (`npm run lint`, run in CI) |
| `@eslint/js` | ^9.39.5 | ESLint's recommended rule set for `eslint.config.js` |
| `eslint-plugin-react` | ^7.37.5 | React rules |
| `eslint-plugin-react-hooks` | ^7.1.1 | Rules of hooks / exhaustive deps |
| `globals` | ^17.11.0 | Browser and Node global names for the flat ESLint config |
| `prettier` | ^3.9.6 | Formatter (`npm run format`, `format:check`; `.prettierrc`) |

## Deliberately not used

Do not reintroduce these without a reason.

| Package | Why |
|---|---|
| `jinja2` | The UI is the React SPA; nothing is rendered server-side |
| `passlib` | `bcrypt` is called directly in `security.py` |
| `python-dotenv` | `pydantic-settings` loads `.env` itself |
| `pytest-asyncio` | Async tests use the `anyio` plugin bundled with the httpx/Starlette stack |
| `factory-boy` | Sample rows are plain fixtures in `tests/api/conftest.py` |
| `@dagrejs/dagre` | Relation layout is the in-house `lib/relationLayout.js` |
| `google-cloud-storage` | Cover images are stored on local disk only, so there is no object-storage client. `gspread` and `google-auth` are for Google Sheets only |

## Vite dev proxy (`frontend/vite.config.js`)

```js
server: {
  port: 5173,
  proxy: {
    '/api':    { target: 'http://127.0.0.1:8000', changeOrigin: true },
    '/static': { target: 'http://127.0.0.1:8000' },
  },
},
build: { outDir: '../frontend_dist', emptyOutDir: true },
```

| Setting | Value | Why |
|---|---|---|
| Dev port | 5173 | Vite serves `frontend/src` with hot reload |
| `/api` proxy | `http://127.0.0.1:8000` | Forwards API calls to uvicorn so cookies stay same-origin |
| `/static` proxy | `http://127.0.0.1:8000` | Uploaded library images and quote images, served by FastAPI. Covers go through `/api/covers/` |
| Target host | `127.0.0.1`, not `localhost` | uvicorn binds IPv4 only; on Windows Node resolves `localhost` to `::1` first and the proxy fails |
| `outDir` | `../frontend_dist` | Bundle uvicorn serves on :8000; gitignored, rebuilt with `npm run build` |
| `emptyOutDir` | `true` | Old bundle is cleared on each build |

Plugins: `react()` and `tailwindcss()`. There is no test block here; vitest has
its own `frontend/vitest.config.js`.
