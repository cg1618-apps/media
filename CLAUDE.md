# CLAUDE.md — the media tracker

**The generic rules are not in this file.** Git workflow, sessions, worktrees,
credentials and documentation rules are in the platform's `CLAUDE.md`, one
directory up, which loads first. This file holds only what is specific to this
app, as rules; the linked pages hold the detail.

## Project Overview

**CG1618 Media Tracker & Database**: FastAPI + SQLAlchemy + PostgreSQL
(Python 3.13) under `app/`, and a React + Vite SPA under `frontend/`. Data is a
hierarchy: `Collection → Franchise → Series → media entry`. Twelve media types:
Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Comic, Game, H-Comic,
H-Game, Hentai. The last three are gated, seen in the `unrestricted` access
mode only.

## Documentation Map

**`docs/README.md` indexes every doc.** Open the one page you need, not the
folder. Most used:

| Change | Read |
| --- | --- |
| Where code lives, boot, config | `docs/architecture.md` |
| Table or column, vocabulary | `docs/data-model.md`, `docs/options.md` |
| Alembic revision | `docs/migrations.md` |
| Media type | `docs/entry-types.md` |
| Auth or visibility | `docs/authentication.md`, `docs/authorization.md` |
| Fill / Replace / Calculate, Backup / Pull | `docs/data-actions.md`, `docs/external-sources/` |
| A rule, derivation or check | `docs/business-logic/` |
| A subsystem (notes, orders, aliases, …) | `docs/systems/` |
| Endpoint | `docs/api.md` |
| UI | `docs/frontend/`; any visual change starts at `design-system.md` |
| Tests, CI | `docs/testing.md` |
| Production | `docs/deployment-selfhost.md`, `deploy/README.md` |
| What is next, what is broken | `docs/to-do-next.md`, `docs/open-items.md` |

- **Update the matching doc in the same change** and bump its `Last verified`
  line.
- **Docs describe the present and are not a changelog.** No phase names, dated
  announcements, commit shas or "it used to be". If old behaviour explains a
  constraint that still binds, state the constraint. History lives in git and
  `docs/notes/` only. The exception is `docs/deployment-gcp.md`, the record of
  a removed deployment; leave it as it is.

## Development Commands

```bash
..\dev-db.cmd                                    # the platform's PostgreSQL 17
.\dev.ps1                                        # uvicorn :8000 and Vite :5173
alembic upgrade head
cd frontend && npm run build                     # writes frontend_dist/ for :8000

venv/Scripts/python.exe -m pytest -q <files>     # backend; own database per run
venv/Scripts/ruff.exe check .
cd frontend && npm run test:run && npm run lint
python scripts/check_docs.py                     # doc sizes and links
```

## Before a pull request

1. Write the code, then the fast checks: `npm run build`, `npm run test:run`,
   `npm run lint`, `ruff`.
2. **After any frontend change, build, and send me a push notification that it
   is viewable.** I review on :8000 while CI runs. It is a signal, not a
   question: do not wait for a reply. If the order does not suit the task (no
   frontend half, or the backend decides whether the UI is right), say so and
   ask.
3. Run the test files for **every module you edited**, not only the test you
   wrote. The full suite is CI's job.
4. Commit and open the PR. `gh pr merge <n> --auto` queues it for `dev`. CI
   runs a selected suite on the PR, then the full one in the merge queue (about
   20 minutes); include that in any estimate.

:5173 is hot-reloaded source; :8000 serves the last build. A change missing on
one port is usually a stale build.

## Rules specific to this repository

- **Before creating an Alembic revision, run
  `venv/Scripts/python.exe scripts/open_migrations.py`**, and check
  `alembic heads` again before merging. More than one head is broken even when
  git merges cleanly. See `docs/migrations.md`.
- **Environment variables are read once, in `app/config.py`.** `DATABASE_URL`
  is used verbatim when set, so a stale one breaks the machine. `APP_ENV` unset
  means production. The app refuses to start on the example
  `JWT_SECRET_KEY` or `ADMIN_PASSWORD`.
- **Never add hard-coded grey utilities**; use the semantic colour tokens
  (`bg-surface`, `text-text-muted`). A test fails the build on them.
- **The SPA has two permission surfaces**: `<ProtectedRoute permission=...>` in
  `App.jsx`, and `frontend/src/config/navigation.js`, which calls `has(...)`
  itself. Changing what a permission means reaches only the first.
- **No descriptions on screen.** A title, section or group carries no lead-in
  sentence saying what it is or how to read it. This covers the app's pages,
  artifacts and review pages. A sentence stays only when it states a fact the
  content does not ("Editors only").
- **A gated type usually has a counterpart** (Hentai ↔ Anime, H-Comic ↔ Manga,
  H-Game ↔ Game). When a change would fit the other one too, ask.

## Data travels by Google Sheets

Admin `/system` → **Backup** writes the database to the sheet, **Pull All**
writes the sheet into the database. The sheet holds one version:

- Back up from the machine with the newer data before touching the other, and
  never Pull All over unsaved local changes. If both moved, stop and reconcile
  by hand.
- Run `alembic upgrade head` **before** a Pull.
- Passwords do not travel; set one at `/users` after a Pull creates an account.

Procedure: `docs/switching-environments.md`.

## Worktrees here

`.\worktree.ps1 -Topic <topic> [-Type feat] [-From dev]` does the whole setup.
`dev.ps1` hard-codes :8000 and aborts if it is taken, so a second tree that has
to run needs `uvicorn --port 8001` and Vite pointed at it.

## Common Points of Confusion

- **Anime Movie** (table `anime_movies`) is not an Anime with
  `airing_type = "Movie"` (table `anime`).
- **"Related"** means the untyped two-way links between companies, franchises
  or series (`company_relation`, `franchise_relation`, `series_relation`).
  **"Relation"** means a typed link between two media entries
  (`media_relation`, `docs/systems/relations.md`). Write "a Related relation"
  for the relation kind called `related`.
- **"Group"** means the grouping tiers: collection, franchise, series.
- **"Reality"** means franchises of type `TV` or `Movie`.
- **"Superuser"** means the `super` role, which holds every permission but
  `admin.authz`. No role short-circuits `Viewer.has()`.
- **Media-type keys**: the registry uses underscores (`anime_movie`), the data
  layer hyphens (`anime-movie`). Use `spec.owner_type` when in doubt.
- Every Google Sheets tab name lives in `app/services/pipelines/tabs.py`.
