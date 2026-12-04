# CLAUDE.md — the media tracker

**The generic rules are not in this file.** Git workflow, branch and pull
request discipline, concurrent sessions, how test runs share the server, the
credentials rule, worktrees and documentation discipline live in
`cg1618-apps/platform`'s `CLAUDE.md`, one directory up. Claude Code loads it
first and this file second, so everything there applies here unless this file
says otherwise.

What belongs here is what names this application: its stack, its commands, its
schema vocabulary and the mistakes that are specific to it.

## The business-logic review: two sessions (temporary)

**This section lasts until every section of the business-logic review has been
discussed, and is deleted then.** The review is the "Media business logic" doc
(https://claude.ai/artifact/FPFtGCCWfQCuZLGa9Wof27) and its Markdown copy in
`docs/business-logic/` on the branch `docs/business-logic-review`, worktree
`../media_business_logic`. Each section is a tab (R1–R18, P0–P4), and the doc
and its Markdown are always changed together and committed and pushed.

**Both describe the end state**: what the system will be once every listed
change is built, not what the code does today. A rule that has been decided but
not built is still written as plain present-tense rule text.

**The owner may edit the doc by hand.**
- **Information removed** to make the doc shorter: nothing to do. The Markdown
  keeps the complete information, and it is not trimmed to match.
- **Content changed** (the owner usually says so): change the Markdown to
  match, and discuss the change with the owner first if it needs it.

Two sessions run side by side:

- **The discussion session** goes through the review with the owner, section by
  section. It records each decision as rule text in its section, deletes the
  finding it settles, and adds a task to **Changes to make**. It never builds
  code.
- **The worker session** builds every task in **Changes implementing now** and
  updates the repo docs its work changes. Before it starts a batch, it asks the
  owner every question it needs answered. When the batch is built, it opens the
  release pull request (the owner approves the text and merges it by hand), and
  then clears that section, keeping the Code and Docs headings.
- **Hand-over:** once Changes implementing now is cleared, the discussion
  session moves the Code items from Changes to make into it and tells the
  worker session to start. The Docs list in Changes to make is the plan for
  merging the review into the repo docs at the end, and it stays where it is.
- **New changes found by the worker session:** the worker messages the
  discussion session, which records them. If no discussion session is running,
  the worker records them itself.
- Find the other session with `ListAgents`, and message it with `SendMessage`.
  Either session may be compacted or cleared, so the state lives in the doc,
  in git and in the Markdown, never only in a conversation.

**How the discussion session asks about findings.** Each section ends with
"Found while checking". The owner reads a section from top to bottom, so the
findings come last:

- Answer what the owner asks about, and do not ask about the findings along
  the way.
- When asking would be natural, remind the owner that the findings are still
  ahead instead of asking about them.
- Raise a finding as a question only when the owner says to go on to the next
  section and it is still unanswered.

## Project Overview

**CG1618 Media Tracker & Database** — a FastAPI web application for tracking a personal media collection. Data is organized in a three-tier relational hierarchy: `Collection → Franchise → Series → entry`. Media entry types: Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Comic, Game, H-Comic, H-Game, Hentai (all implemented; H-Comic, H-Game and Hentai are gated types, seen in the `unrestricted` access mode only). Access: guests browse (subject to role permissions and content labels), admins manage everything.

## Documentation Map

Start at **`docs/README.md`** — it indexes every doc. Docs are written for humans first and describe the code as it is; each carries a `Last verified` line. When to read what:

- Schema or column change → `docs/data-model.md`, then `docs/options.md` if a vocabulary moves.
- New or changed media type → `docs/entry-types.md`, `docs/data-actions.md`, `docs/frontend/components.md` ("adding a media type").
- Auth or visibility → `docs/authentication.md`, `docs/authorization.md`.
- Pipelines (Fill/Replace/Calculate) → `docs/data-actions.md`, `docs/external-sources/README.md`; Backup/Pull → `docs/external-sources/google-sheets.md`.
- Rules and derivations → `docs/business-rules.md`; per-subsystem detail → `docs/systems/*.md`.
- Endpoints → `docs/api.md`. UI → `docs/frontend/*.md`; any visual change → `docs/frontend/design-system.md` first. Tests → `docs/testing.md`. Production: what runs → `docs/deployment-selfhost.md`, deploying and rolling back → `deploy/README.md`, building a box from scratch → `docs/setup-selfhost.md`; `docs/deployment-gcp.md` is history.
- Decided work not built yet, in build order → **`docs/to-do-next.md`**.
- Known defects and unmade decisions → **`docs/open-items.md`**. Machine state — which database is at which revision, where the recovery dumps are → `docs/switching-environments.md`.

When you change behaviour, update the matching doc in the same change and bump its `Last verified` line.

**Docs describe the present. They are not a changelog.** A doc says what the
code does today, in the present tense, with the reasoning that is still load-
bearing — never how it got here. Delete on sight, in any doc you are editing:
phase and step names (`Since Phase B…`, `Step 3 made both tables per-user`),
dated announcements (`Added 2026-09-12`, `changed on 2026-09-12`), commit
shas, and the whole "it used to be X, and that was wrong because Y" shape. If
the old behaviour genuinely explains a constraint that still binds, state the
constraint and drop the history: write "`role_id` is minted per database, so
the role name travels instead", not "`role_id` used to travel until Step 4
broke the arriving machine". A reader of these files wants the system as it
is; the version they are reading is the only version there has ever been.

The record of how things changed lives in exactly one place: **`docs/notes/`**
(decision rationales, migration history, investigation notes —
`docs/README.md` defines it as material that explains the past). What shipped
and why lives in git history — the commits and the pull request. Those docs
keep their history. **Nothing under `docs/superpowers/` survives the task
that created it** — see "Finishing a plan" below. Everything else in `docs/` —
including `docs/authorization.md`,
`docs/data-model.md`, `docs/api.md` and every `systems/` and `frontend/`
page — is present-tense only.

One standing exception: **`docs/deployment-gcp.md`** deliberately records that
a GCP deployment existed, was removed, and could be rebuilt. Leave it as it is.
`docs/deployment-selfhost.md` used to be a second exception, written in the
future tense because it described something not built yet; the box is running,
so it is present-tense like everything else.

## Tech Stack

- **Backend**: FastAPI + SQLAlchemy + PostgreSQL, Python 3.13. All backend code lives under the `app/` package (run `uvicorn app.main:app`); services are split into `app/services/{domain,pipelines,integrations,rbac}`. Media routers come from `app/registry.py` + `app/routers/_factory.py`; pipelines from `app/services/pipelines/{runner,specs,tabs}.py`.
- **Config**: pydantic-settings — every env var is read once in `app/config.py` (`settings`); see `.env.example`.
- **Frontend**: React + Vite (SPA); pages call `/api/...` via `api/endpoints.js` + TanStack Query hooks. Tailwind CSS v4 with semantic colour tokens (`bg-surface`, `text-text-muted`, …) that drive light/dark mode — never add hard-coded grey utilities (`src/theme-tokens.test.js` fails the build on them).
- **Auth**: JWT in an HTTP-only cookie; RBAC via `Depends(get_current_admin)` / `get_viewer` in `app/dependencies.py`.
- **Migrations**: Alembic (single head; run on container start).
- **External services**: Tenrai v1 API (MAL metadata), TMDB, OMDb, Comic Vine, Google Sheets (backup/restore). Cover images are local disk under `static/covers/` — there is no object storage.
- **Deployment**: self-hosted. The app runs on a mini PC at home (`homelab`), in **two compose projects**: `cg1618` (checked out at `~/cg1618` from `cg1618-apps/platform`) runs the shared `postgres:17` and `cloudflared` for every application on the box, and `media` (at `~/media`) runs only the app built from `dockerfile`. They meet on the external docker network `cg1618`, where PostgreSQL answers to the alias `db` and the app to `media-app`; the tunnel serves `media.cg1618.com` with **no inbound port open anywhere**, from an ingress generated out of the platform's `apps.yml`. What runs and how it recovers is `docs/deployment-selfhost.md`; deploying and rolling back is `deploy/README.md`; building the box from scratch is `docs/setup-selfhost.md`. **CI deploys nothing**: `.github/workflows/ci.yml` (name `Tests`) runs ruff + shellcheck + pytest + eslint + vitest + the frontend build on **every pull request and every merge-queue run, and nothing else** — pytest in full in the merge queue and on a release, and as the selection `scripts/pr_tests.py` prints on a pull request into `dev` — skipping all of it, while still reporting `test` as passed, when the pull request changes only `docs/**` and `*.md` — a push to any branch, `main` included, runs nothing, which is why the PR is the gate — enforced, not conventional: a repository ruleset makes `test` a required check on `main` and `dev`. **`dev` merges through a merge queue** — `gh pr merge <n> --auto` queues a pull request once its own run is green, the queue tests it again on `dev` plus everything queued ahead of it, and it lands only if that passes; a branch is never brought up to date by hand. **`main` has neither a queue nor an up-to-date requirement**: a release is one pull request at a time and `main` moves only when one merges, so its run tested the tree that deploys — and the strict rule would only count the merge commits earlier releases left on `main`, which `dev` never receives. Either way, a green tick cannot refer to a base that has moved. **A merge to `main` deploys itself, through the platform's pipeline**: `.github/workflows/deploy.yml` is one job that calls `cg1618-apps/platform/.github/workflows/deploy-app.yml@main` with `app: media`, which runs `~/cg1618/bin/deploy media --ci` on a self-hosted runner on the box — dumping the database before it pulls, waiting for `/api/health`, and calling `~/cg1618/bin/rollback media` if it does not answer. **Deploying, health-checking and rolling back are not in this repository.** What is, is `deploy/migrations`, the hook the platform calls to ask this app about its own schema — `current`, `added <from> <to>`, `downgrade <target>`, the last of which refuses any revision declaring `irreversible = True`. The contract is the platform's `docs/registry.md`. A merge that adds an Alembic revision waits for the owner's approval in the `production` environment first. `docker-compose.yml` at the root is **development only** (a bare Postgres); production is `docker-compose.prod.yml`, and it sits beside `.env` at the root because Compose loads `.env` from the compose file's own directory. A GCP Cloud Run + Cloud SQL deployment did work until 2026-09-02; its code was removed on 2026-09-08, so reviving GCP means building it again — the record is `docs/deployment-gcp.md`.

## Development Commands

```bash
docker-compose up -d                # PostgreSQL 17 in a container (both machines)
cd frontend && npm run dev          # Vite dev server on :5173 (hot reload)
cd frontend && npm run build        # writes frontend_dist/ for uvicorn on :8000
uvicorn app.main:app --reload --reload-dir app   # (dev.ps1 does this + vite in one window)
alembic upgrade head
alembic revision --autogenerate -m "describe change"

venv/Scripts/python.exe -m pytest -q             # backend (each run creates and drops its own DB)
venv/Scripts/ruff.exe check .                    # backend lint
cd frontend && npm run test:run && npm run lint  # frontend tests + ESLint
```

**The full backend suite runs on CI, not here** — see the platform's
`CLAUDE.md`, "CI runs the full test suite; a session does not" - in the merge
queue and on a release; a pull request's own run is a selection (below).
Three rules follow:

- **Before the PR, run the tests the change touches, and not just `-k` on the
  one you wrote.** Include the test files for every module you edited: a
  scoped run cannot see a test three directories away that your change
  invalidated, and that is exactly what the CI run is there to catch. When CI
  goes red, fix it on the branch before merging.
- **Each run has its own database, so two `media` runs never collide.**
  `tests/conftest.py` creates `media_test_<epoch>_<hex>` and drops it at the
  end; scratch databases follow the same rule (`docs/testing.md`, "One
  database per run"), so any number of runs may go at once and there is no
  lock to take (the platform's `CLAUDE.md`, "Test runs are isolated by
  database"). A test that names a fixed database or writes outside `tmp_path`
  is a defect, because it brings the collisions back for every app.
- **When estimating work, include the CI runs.** A pull request into `dev`
  runs a selected backend suite (`scripts/pr_tests.py`: unit, services, the
  API files it touches, the migration guards when it touches the schema; the
  full suite when it touches the test harness), then the merge queue runs the
  full suite, about 20 minutes, and a red one costs another. Sizing the diff ("small — about
  15 lines") is not sizing the task.

## Frontend Ports and Rebuilds

- **:5173** — the Vite dev server; source edits show up immediately.
- **:8000** — uvicorn serves the prebuilt bundle in `frontend_dist/`, which only changes when `npm run build` runs.

**After any frontend change, run `cd frontend && npm run build`** so the change works on both ports. Do this before claiming a frontend change is done. If a change appears missing on one port only, suspect a stale build first. `frontend_dist/` is gitignored.

**Build and notify me BEFORE the PR, then keep going.** I review changes in the
running app on :8000 while CI runs, so a build that waits until the end wastes
that window. The order is: write the code → fast checks (`npm run build`,
`npm run test:run`, `npm run lint`, `ruff`, ~40s) → send me a push
notification saying it is viewable → the touched backend tests → commit, PR,
and CI. The notification is a signal,
not a question: **do not pause for my reply.** The fast checks come first
because notifying before anything is verified hands me a page that may not even
compile; 40 seconds buys that.

**If that order does not suit the task, say so and ask.** It is the default,
not a law. A change with no frontend half, a spike whose output is an answer
rather than a page, or work where the backend decides whether the UI is even
right — tell me that building and notifying early would waste the notification,
and ask whether to do it anyway, rather than following the sequence into
something useless.

## Required Environment Variables

See `.env.example` (authoritative) and `docs/setup-local.md`. Three things to know:

- `DATABASE_URL` is honoured **verbatim** when set (`app/config.py`); otherwise the URL is built from `POSTGRES_*` against localhost. A stale `DATABASE_URL` in a machine's `.env` will be used and will break that machine.
- `APP_ENV` (`development` or `production`) names the runtime, and **unset means production** — deliberately, so that forgetting it fails loudly on a dev machine rather than quietly on a public one. It drives the login cookie's `Secure` flag. Both dev machines need `APP_ENV=development` in `.env`.
- The app **refuses to start** while `JWT_SECRET_KEY` or `ADMIN_PASSWORD` still holds the value `.env.example` ships, in every environment. Fill both in before a fresh machine will boot.

## Common Points of Confusion

- Anime Movie (table `anime_movies`, route `/api/anime-movie`) is not the same as an Anime with `airing_type = "Movie"` (table `anime`).
- **"Related" and "relation" name two different systems.**
  - **"Related"** — "the related system", "related records", "related
    companies", "related franchises", "related series" — means the untyped
    two-way links between companies (`company_relation`: studios and
    publishers, in any mix), between franchises (`franchise_relation`) and
    between series (`series_relation`). They are written only by
    `app/services/domain/peer_relation.py`, each side keeps its own remark, and
    they show in the **Related companies**, **Related franchises** and
    **Related series** boxes (`RelatedRecords.jsx`). See
    `docs/notes/decisions/2026-11-20-peer-relations-are-two-rows.md`.
  - **"Relation"** means a media relation: a typed link between two entries
    (`media_relation`: Sequel, Adaptation, …), curated on the admin
    `/relations` canvas and read in each detail page's "Related Entries" card.
    See `docs/systems/relations.md`.
  - The media relation kind that is literally called `related` is *a
    relation*, not the related system. Write "a Related relation" or "the
    `related` kind" for it.
- "Reality" refers to franchises of type `TV` or `Movie`.
- "Group" refers to the grouping tiers collectively: collection, franchise, series.
- The Google Sheets tab for anime movies is named **"Anime Movie"** (singular); every tab name lives in `app/services/pipelines/tabs.py`.
- **"Superuser" means the `super` ROLE.** The everything-short-circuit in
  `Viewer.has()` is `role.is_root`, and it is held by **`admin`**, not by
  `super`. `super` is an ordinary role that holds `manage.catalog` and
  `manage.pipelines` by explicit grant. The flag was called `is_superuser`
  until it was renamed for exactly this reason: it named the wrong role.
  Say "the root flag" for the column and "the super role" for the role.
- Media-type keys: the registry uses underscores (`anime_movie`, `tv_show`) for router files; the data layer uses hyphens (`anime-movie`, `tv-show`, see `app/utils/media_resolver.py`). Use `spec.owner_type` when in doubt.

## Data travels by Google Sheets

The platform's `CLAUDE.md` says code travels by git and each app defines its own
channel for data. This is that channel.

- Admin `/system` → **Backup** writes the local database to the sheet; **Pull
  All** writes the sheet back into the local database.
- **The sheet holds exactly one version of the data.** Backup overwrites every
  tab and deletes every tab it does not write. Pull is an upsert: every row the
  sheet carries overwrites its local copy or is inserted, and nothing a Pull
  does deletes a row - only Clean removes the rows the sheet has forgotten. So
  back up *from* the machine whose database is newer, before touching the other
  one, and never Pull All over unsaved local changes. If both databases moved
  since the last backup, stop and reconcile by hand — there is no merge.
- **Passwords do not travel.** The `Users` tab carries who exists and what role
  they hold, but not the password hash. An account Pull created on this machine
  cannot be logged into until an admin sets a password at `/users`.
- `alembic upgrade head` always runs **before** a Pull: the sheet's columns
  follow the newest schema, and Pull matches columns by header name.

Full procedure, and the per-machine state that is not derivable from the code:
`docs/switching-environments.md`.

## Worktrees here

The doctrine is in the platform's `CLAUDE.md`. What is specific to this
repository:

- **`.\worktree.ps1 -Topic <topic> [-Type feat] [-From dev]`** does the whole
  setup: creates the tree, copies `.env` and `credentials.json`, pins
  `COMPOSE_PROJECT_NAME=media`, builds the venv from the root one, runs
  `npm install`, gives the tree its own `POSTGRES_DB`, runs `alembic upgrade
  head`, and prints the port to run on.
- **`dev.ps1` hard-codes `:8000`** and aborts if it is taken — deliberately, a
  second uvicorn would fail to bind and surface only as Vite proxy errors. A
  tree that has to *run* needs `uvicorn --port 8001` and Vite pointed at it.
- **A fresh database is built by `alembic upgrade head`.** That is only true
  since the chain was squashed onto a baseline; the old initial revision aborted
  its transaction on an empty database and rolled back to zero tables, for 145
  revisions, unnoticed because `tests/api/conftest.py` builds its schema with
  `create_all` and never ran Alembic.
  `tests/api/test_migrations_build_the_schema.py` now runs the real command
  against a scratch database and compares the result to the models.

## Migrations and branches

The generic hazard - two branches creating two heads - is in the platform's
`CLAUDE.md`. This is the Alembic version, with the commands that are true
here and the incidents that produced them.

- **Before creating a revision, run `venv/Scripts/python.exe
  scripts/open_migrations.py`.** It lists every open pull request that adds
  a revision, with its `down_revision`, and exits 1 when two of them claim
  the same parent. If one already claims the head you are about to build
  on, you merge second: queue the other first, then reparent onto its
  revision. It sees open pull requests only — a pushed branch with no pull
  request yet is invisible to it. CI's `One Alembic head` step is the
  backstop: in a merge-queue run it fails within seconds when the queued
  combination has two heads.

- **A branch carrying a migration needs `alembic heads` checked before it
  merges — a clean git merge proves nothing about it.** Two migrations that
  never touch the same file still collide, because both name the same
  `down_revision`. Two children of one revision is two heads, and
  `alembic upgrade head` refuses to run with more than one.

  **Nothing warns you.** The files do not overlap, so git merges them cleanly,
  GitHub reports no conflict, and `git merge-tree` says clean. Merging `dev`
  into your branch does not fix it either — the merge has nothing to resolve.
  The collision lives in the revision DAG, which only alembic can see:

  ```bash
  venv/Scripts/python.exe -m alembic heads     # more than one line = broken
  venv/Scripts/python.exe -m alembic history   # and this shows the fork
  ```

  Run it after rebasing or merging `dev` in, whenever your branch adds a
  revision and any other branch has landed since you branched. On 2026-09-12
  #147 landed `g1u2i3d4e5s6` while #145 was open; both claimed
  `b1n2amealign`, and #145 failed CI on
  `test_migrations_build_the_schema.py` — which is the safety net working,
  but only after a merge, a conflict fixed by hand on GitHub, and a full CI
  run had all said the branch was fine.

  **Fix by reparenting, not renumbering**: point `down_revision` at the new
  head. The revision *id* may already be applied to a database, and changing
  it strands that row in `alembic_version`.

  **`alembic heads` does not catch every version of this.** One evening
  produced three, and the command above only sees the first:

  1. **A revision file parented on a stale head** — the case above. `heads`
     catches it.
  2. **A stale `down_revision` written in PROSE** — a spec or plan naming the
     head it was drafted against. `heads` reads revision *files*, so a wrong
     id sitting in a plan is invisible to it, and the two heads appear later,
     when somebody executes the plan as written. Found on 2026-09-12 in an
     image-upload plan that still named `b1n2amealign`. **So when a plan
     names a `down_revision`, re-read it against `alembic heads` at the
     moment you execute it, not when you wrote it.**
  3. **`heads` plus an incremental `upgrade` is not proof the chain builds.**
     Both run against a database that already has the earlier revisions. The
     from-zero proof is `tests/api/test_migrations_build_the_schema.py`,
     which runs the real command against a scratch database and compares the
     result to the models. Say which of the two you actually ran — "I checked
     `heads` and upgraded incrementally" and "the chain builds from zero" are
     different claims, and the weaker one is worth stating honestly rather
     than rounding up.

  Same shape as the stacked-PR rule above: the failure is silent, so the
  cheap habit is to run the check rather than to trust that nothing
  complained.

## Rules specific to this repository

- Write a failing test before a bug fix or a behaviour change; keep
  `pytest`, `ruff`, `vitest` and `eslint` green. CI runs all four **on the
  pull request**.
- **The SPA has two independent permission surfaces.** `App.jsx`'s
  `<ProtectedRoute permission=...>` blocks and `frontend/src/config/navigation.js`,
  which calls `has(...)` directly. Changing what a permission means reaches the
  first and not the second.
- **Do not write a description for everything.** A title, a section or a group
  carries no lead-in sentence that says what it is or how to read it; the
  heading and the content say it. This holds for the app's pages and for
  anything else written for the owner to read on screen, such as an artifact
  or a review page. These are the kind to leave out:
  - a page subtitle: "Every rule, check, derivation, pipeline step and
    fallback found in the media app, grouped by area."
  - a section lede: "Which source fills what, when it runs, conversions and
    fallbacks. Review this first."
  - a group intro: "Read these once; the per-source groups below only state
    their exceptions."

  A sentence stays only when it states a fact the content does not ("Editors
  only", "One popup when both are new"), and then it is written as part of
  the content, not as a description above it. The app's existing pages have
  already been brought into line with this; it governs what is added from now
  on.
