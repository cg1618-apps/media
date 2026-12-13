# Switching between development environments

Last verified: 2026-12-13

This app is developed on **two machines**: **company** and **home**. Work
often stops halfway on one of them and continues on the other, so both the
**code** and the **database contents** have to be handed over deliberately —
git carries the code, Google Sheets carries the data, and nothing carries the
local secrets.

Setup of a machine from scratch is [setup-local.md](setup-local.md); the
Backup and Pull actions themselves are
[external-sources/google-sheets.md](external-sources/google-sheets.md).

---

## 1. The two environments

| | **Company** | **Home** | `c1h2oitems3` - head, as of 2026-12-13 | **Rebuilt from production.** The database was dropped, rebuilt by `alembic upgrade head`, seeded by one app start, and filled by Pull All from the production sheet (`GOOGLE_PULL_SHEET_ID`), every tab restoring, so its rows are production's as of that sheet: 2,512 `media` rows. Account modes travel with the Users tab. `cg1618`, the installation owner, was created by Pull with no usable password and needs one set at `/users`. The pull skipped one credit: a Manga author naming two Person rows (`Rifujin na Magonote`), which production holds too |
|---|---|---|
| Project path | `C:\Users\q601513\Documents\personal\cg1618\media` | `C:\Users\cgent\Documents\cg1618\media` |
| OS | Windows 11 Pro (10.0.26200) | Windows 11 Home (10.0.26200) |
| PostgreSQL | the platform's `docker-compose.dev-db.yml` (`postgres:17`, container `cg1618-dev-db`, `127.0.0.1:5432`, volume `cg1618_dev_pgdata`). Start it with the platform's `.\dev-db.cmd`, or let any app's `dev.ps1` do it. No native PostgreSQL is installed here. | **docker-compose**, identical. Native PostgreSQL 17 and 18 are also installed here, with their services set to **Manual** start so they cannot claim 5432 ahead of the container. If the container will not bind the port, check that neither native service has been started by hand. |
| Database | `media` as `postgres` on `127.0.0.1:5432` | `media` as `postgres` on `127.0.0.1:5432` |
| Python | `venv/Scripts/python.exe` — **3.13.15**, built with `py -3.13`. 3.11 and 3.14 are also installed; neither is used here | `venv/Scripts/python.exe` — **3.13.6**, the version the project targets |
| Node / npm | v24.18.0 / 11.16.0 | v24.14.1 / 11.11.0 |
| Google Sheet | `GOOGLE_SHEET_ID=1d-rh8joD3xHhG58KdFyBDQ-g99xDfMnHNiBu7ECFemU` — the same sheet on both machines, and the only channel data travels through | same sheet |
| Reaching the box | **None, by choice.** No `cloudflared`, no `~/.ssh/config` entry, no key for the box, so nothing about it goes over the company network. Work that needs the box waits for home; do not set a route up here | `ssh homelab`, through the Cloudflare tunnel — the platform's [shared-stack.md](https://github.com/cg1618-apps/platform/blob/dev/docs/shared-stack.md#ssh-through-the-tunnel). `homelab-lan` only when the tunnel is down and both are on the home LAN |
| Remote | `origin` → `https://github.com/cg1618-apps/media.git`. Git's **global** identity on this machine is the work account, which has no write access to `cg1618-apps`, so this clone sets `user.name`, `user.email` and a `credential.helper` in its **local** config — see below | `origin` → `https://github.com/cg1618-apps/media.git` |

> Both columns are recorded from the machine itself. Keep it that way — record
> from the machine rather than from memory, and bump the `Last verified` line.

**Home still keeps its pre-migration tree**, `C:\Users\cgent\Documents\anime_site`,
a clone of the archived `cgentle1618/anime_site`, for nothing but its gitignored
`static/covers/`. Company has none. While it exists, be deliberate about it: it
shares the same PostgreSQL and the same `COMPOSE_PROJECT_NAME`, so a command run
there reaches the **real** development database while its remote is read-only.

Two things that are easy to lose in a fresh clone:

- **`static/covers/` is not in the clone.** It is gitignored and per-machine —
  about 2,000 files, 284MB on the home machine; 1,883 files, 235MB on company.
  Copy it from another checkout on the same machine; failing that, `/system` →
  Calculate → **download missing covers** rebuilds it from the APIs.

  **It belongs at `static/covers/<owner_type>/`, not under `static/library/`.**
  `image_manager.py` sets `COVER_DIR = "static/covers"`; `static/library/` is
  content-addressed upload storage. A copy that lands one level deep serves 404s
  for every cover while looking entirely plausible on disk, because the 13 owner
  folders are all there and all named correctly.

- **Git's identity and credentials are per-repository on company.** That
  machine's global `.gitconfig` is the work account, and it also serves an Azure
  DevOps remote and an internal Git server, so it must not be repointed. Each
  personal clone sets its own instead:

  ```bash
  git config --local user.name cgentle1618
  git config --local user.email cgentle1618@gmail.com
  git config --local --replace-all credential.helper ""
  git config --local --add credential.helper "!gh auth git-credential"
  ```

  Without the identity, commits are authored as the work account. Without the
  credential lines the Windows Credential Manager answers first with that
  account, and the push fails `403 Permission to cg1618-apps/... denied` naming
  an account that has nothing to do with this project. `--add` after
  `--replace-all ""` matters: a helper set with a plain `git config` is appended
  to the inherited list rather than replacing it, and the first helper to answer
  wins.

**This repository is cloned inside the platform repository.**
`C:\Users\cgent\Documents\cg1618` on home, and
`C:\Users\q601513\Documents\personal\cg1618` on company, is itself a clone of
`cg1618-apps/platform`, which holds `apps.yml`, the shared development and
production PostgreSQL, the tunnel ingress and the deploy scripts. It ignores
`/media/`, so the two histories never meet and a `git status` in either one
shows only its own files.

Which directory a session starts in is therefore a real choice: `cg1618\` for
infrastructure and cross-app work, `cg1618\media\` for the tracker. A session in
the tracker still loads the platform's `CLAUDE.md`, because Claude Code walks
the filesystem upwards rather than stopping at a repository boundary.

Each machine has its **own local database**, and the two diverge the moment
either one is edited. Production is a third thing entirely and never
participates in this handover. It is the homelab box,
[deployment-selfhost.md](deployment-selfhost.md), it has its own sheet, and it
takes data from its own dumps rather than from the one below.

### Where each database is

| | Revision | Notes |
|---|---|---|
| **Home** | `u1p2coming3` — head, as of 2026-11-18 | Upgraded from `s1t2atistics3` with no dump taken; `n1l2inkpairs3` and `c1o2micrmk3` in that range declare `irreversible = True`, so this machine cannot go back past them, and going back before the notes rework means restoring a dump. The installation owner is `cg1618`; 2,342 `media` rows |
| **Company** | `c1o2igdblink3` as of 2026-12-10 | **Rebuilt from production.** The database was dropped, rebuilt by `alembic upgrade head`, seeded by one app start, and filled by Pull All from the production sheet (`GOOGLE_PULL_SHEET_ID`), every tab restoring, so its rows are production's as of that sheet. Mode grants do not travel, so `admin`'s and `cg1618`'s were inserted by hand: all four modes each, defaults `unrestricted` and `borderline`. `cg1618` was created by Pull with no usable password and needs one set at `/users`. It is past `n1l2inkpairs3`, `c1o2micrmk3`, `f1r2filterrm3` and `e1h2entairm3`, which declare `irreversible = True`; going back past them means restoring a dump |

Read it from the machine rather than from memory:

```bash
docker exec cg1618-dev-db psql -U postgres -d media \
  -tAc "SELECT version_num FROM alembic_version"
```

### Recovery dumps

Taken by hand before a migration that could not be undone, and kept on the
machine named. They are **not** a backup system — production has one
([deployment-selfhost.md](deployment-selfhost.md#backups)); these two machines
have nothing beyond the Google Sheet. Delete a dump once its database has run
cleanly past the upgrade it protected, and take a fresh one before the next
irreversible migration. Read them from the machines rather than from memory: a
dump the page asserts and the disk does not have reads as a rollback somebody
has.

| Dump | Machine | Taken before |
|---|---|---|
| `C:\Users\cgent\Documents\cg1618-dumps\media-before-rework-upgrade-20261114-1811.dump` (`pg_dump -Fc`) | home | the upgrade from `i1m2dbseason34` to `o1r2iginal35`: the account rework's data moves and the originality rename |
| `C:\Users\q601513\media_company_pre_pull_20261113.sql` | company | the rebuild from production's sheet; `media` at `v1i2ewperms34` |
| `C:\Users\q601513\media_company_pre_upgrade_20261119.sql` | company | the upgrade from `v1i2ewperms34` to `n1w2needswork3` through the irreversible `n1l2inkpairs3` and `c1o2micrmk3` |
| `C:\Users\q601513\media_company_pre_upgrade_20261124.sql` | company | the upgrade from `p1r2oscons3` to `r1e2lcascade3`, which deleted the 4 relations that named a missing media entry and whose downgrade does not restore them |
| `C:\Users\q601513\media_company_pre_upgrade_20261201.sql` | company | the upgrade from `g1m2ainplat3` to `e1h2entairm3` through the irreversible `f1r2filterrm3` and `e1h2entairm3` |
| `C:\Users\q601513\media_company_pre_upgrade_20261208.sql` | company | the upgrade from `a1l2rework3` to `c1o2igdblink3`; none irreversible, but downgrades lose data (`p1l2abelrm3` drops `person_content_label`, `l1a2belkeys3` drops label columns) |

**Test databases are not tracked.** Every test run creates its own
`media_test_<epoch>_<hex>` and drops it at the end, and a crashed run's is
dropped by a later run once it is two hours old with nothing connected
([testing.md](testing.md#one-database-per-run)). A worktree's own development
database comes from `worktree.ps1` and is dropped when its branch is torn down.

---

## 2. What travels, and how

| Thing | Channel | Notes |
|---|---|---|
| Code, migrations, docs | git (`origin`) | commit + push before leaving; pull on arrival |
| Database contents | Google Sheets | **Backup** writes local DB → sheet; **Pull All** upserts sheet → local DB |
| `.env`, `credentials.json` | **nothing** | per-machine, gitignored; never commit them. Deliberately different per machine: **company** sets `STEAM_ENABLED=false` and leaves `STEAM_API_KEY` / `STEAM_ID` unset, because the company network inspects TLS to Steam's hosts and would log the key from the Web API's URL; **home** omits the line entirely (the default is `true`) so prices, Metacritic and playtime all fill. Nothing else about the two files should diverge — see [external-sources/steam.md](external-sources/steam.md#turning-steam-off-entirely) |
| `CLAUDE.local.md` | **nothing** | per-machine notes for Claude Code, gitignored. Each machine holds its own and each one names the machine it is on — home says home, company says company — so a copied file is worse than a missing one. Keep it to what identifies the machine; everything else about the pair belongs in this page |
| `venv/`, `node_modules/`, `frontend_dist/` | **nothing** | rebuilt locally on each machine |
| Cover images (`static/covers/`) | **nothing** | Local disk is the only cover storage there is, and the folder is gitignored, so each machine holds its own copy (a few hundred MB). They are not in the sheet either. Rebuild them where they are missing with `/system` → Calculate → **download missing covers**, which re-runs the autofills for every row whose file is gone |
| Accounts and everybody's list rows | Google Sheets | the `Users` and `User Media List` tabs. **Passwords do not travel** — an account restored here needs a password set at `/users` before it can be logged into |
| Roles and their grants | **nothing** | `ensure_rbac_seed` recreates the five roles anywhere, and `ensure_shared_accounts` the two shared accounts; a grant removed by hand is per-machine. Content labels are code, and which entries, collections, franchises and series carry them does travel — see [google-sheets.md](external-sources/google-sheets.md#sheet-tab-registry-tabspy) |

### The one hard rule

**Google Sheets holds exactly one version of the data.** Backup overwrites every
tab and deletes every tab it does not write. Pull is an **upsert**: every row
the sheet carries updates its local copy or is inserted, and a row only this
database holds is left alone - nothing a Pull does deletes a row, and only
[Clean](data-actions.md#8-clean-delete-rows-the-sheet-has-forgotten) removes
the rows the sheet has forgotten. So:

- Back up **from** the machine whose database is newer, *before* touching the
  other machine's database.
- Never run Pull All on a machine that holds unsaved data changes — every row
  the sheet also carries is overwritten with the sheet's values.
- If both databases were edited since the last backup, stop and reconcile by
  hand. There is no merge.
- Pull refuses a sheet whose last Backup started and did not complete (its
  `Backup Info` tab says so). Run Backup again on the machine it came from.

### Refreshing a development database from production

Production backs itself up to **its own** spreadsheet every night at 04:10
(`media-sheets`, [deployment-selfhost.md](deployment-selfhost.md#backups)), so
that sheet holds production's data as of last night. A development machine
reads it through `GOOGLE_PULL_SHEET_ID` and never through `GOOGLE_SHEET_ID`:
the second is also where Backup writes, and Backup overwrites every tab and
deletes every tab it does not write.

1. Add `GOOGLE_PULL_SHEET_ID=<the production sheet's id>` to this machine's
   `.env` (the id is `GOOGLE_SHEET_ID` in the box's `.env`). The production
   sheet is shared with the `client_email` in `credentials.json`
   ([setup-selfhost.md](setup-selfhost.md#step-17--the-production-google-sheet)
   step 17); if Pull reports it cannot open the sheet, share it with this
   machine's service account, as Viewer - reading is all it needs.
2. `alembic upgrade head`, then restart uvicorn so the setting is read.
3. `/system` → **Pull All**. Every row production's sheet carries overwrites
   its local copy, so a change made here to such a row is gone; a row only
   this machine holds stays until Clean removes it, and Clean diffs
   against production's sheet too.
4. Remove the line (or leave it, while this machine only ever mirrors
   production). A **Backup** from here still writes the development sheet.

---

## 3. Leaving an environment (handoff out)

1. **Finish or park the code.** Stage only the files belonging to your task (see
   the concurrent-sessions rule in `CLAUDE.md`), commit, and push the branch.
2. **Leave the handover in the pull request body.** The other machine starts
   with an empty conversation and sees only what is written down. Every
   unfinished branch has a pull request (a draft if it is not ready), and its
   body opens with a **Status** line and a numbered **Next** list: what is
   done, what is left, and anything owed after it merges. Status never goes
   into a `docs/` page (the platform's `CLAUDE.md`, "Tracking work").
3. **Back up the database** if you changed any data: admin page `/system` →
   **Backup** (or `POST /api/data-control/backup`). Wait for the success log row;
   a failed write leaves the previous backup intact, so a failure means the sheet
   is still *old* and must not be pulled.
4. **Note in the commit that a backup was taken**, so the next environment
   knows the sheet is fresh.

## 4. Arriving in an environment (handoff in)

**Read the handover before anything else.** When the owner says "continue"
on a machine with no conversation behind it, the work in progress is in the
open pull requests. Run `gh pr list --state open` and read every body: each
one says its status and what comes next. The merged pull requests since the
last release (`gh pr list --state merged --base dev`) give the rest of the
picture.

1. `git fetch origin`, then `git checkout <branch>` — the branch you left work
   on exists only on `origin` and on the other machine, so a plain `git pull`
   on whatever this machine last had checked out silently leaves you on the
   wrong branch with the right-looking history. Every task has its own branch
   (`CLAUDE.md`, "Git Branches"), so the branch name is part of the handover:
   write it down before leaving.
2. Start PostgreSQL: the platform's `.\dev-db.cmd`, or let `dev.ps1` do it.
   **Check that `DATABASE_URL` is commented out in this machine's `.env`.**
   `app/config.py` uses `DATABASE_URL` verbatim whenever it is set, so a
   leftover line wins over the `POSTGRES_*` parts and the app dies with
   `password authentication failed`. `venv\Scripts\python.exe -c "from
   app.config import settings; print(settings.sqlalchemy_database_url)"`
   prints the URL actually in use.
3. Re-install dependencies **if they changed**: `pip install -r requirements.txt`,
   `cd frontend && npm install`.
4. `alembic upgrade head` — always, before any Pull. The sheet's columns follow
   the newest schema, and Pull matches columns by header name.
5. **Pull All** from `/system` if the data changed on the other machine, then
   run **Calculate All** if derivations matter for what you are about to do.

   > **Passwords do not travel.** The `Users` tab carries who exists and what
   > role they hold, and the `User Media List` tab carries
   > everybody's statuses, ratings and progress - but **not** the password
   > hash. It is credential material, and the sheet leaves this database's
   > trust boundary on every Backup. An account Pull created on this machine
   > cannot be logged into until an admin sets a password on it at `/users`.
   > Your own admin account is unaffected: Pull matches by `username` and
   > never overwrites an existing account's password.
   >
   > Check the `Pull All` row in the admin log afterwards. A `Partial` row
   > saying *"Pull completed with warnings: N unresolved reference(s)"* means
   > those rows did **not** restore - a role, a username or an entry the sheet
   > named that this database does not have. See
   > [google-sheets.md](external-sources/google-sheets.md#pull-all--execute_pull_all).
6. If `static/covers/` still holds loose `<uuid>.jpg` files rather than
   owner-typed folders, run
   `venv/Scripts/python.exe -m scripts.migrate_cover_layout` and then the same
   with `--apply`. `static/covers/` is gitignored, so each machine holds its own
   copy of the images and each has to be moved once; the column values arrive
   already migrated through Pull All, so the script only moves files here.
7. `cd frontend && npm run build` before checking anything on `:8000`.
8. Re-read the doc for the area you were in.

## 5. Quick checklist

**Before switching away**

- [ ] committed and pushed (only my files) on the task branch
- [ ] handover in the pull request body: **Status** line, **Next** list, branch name
- [ ] Backup run and succeeded (only if data changed)

**After switching to**

- [ ] `git fetch origin` and `git checkout <branch>` — not a bare `git pull`
- [ ] database up, and `DATABASE_URL` commented out in `.env`
- [ ] deps installed if `requirements.txt` / `package.json` moved
- [ ] `alembic upgrade head`
- [ ] Pull All (only if data changed elsewhere), then Calculate All if needed
- [ ] admin log checked: the `Pull All` row names no unresolved references
- [ ] a password set at `/users` for any account Pull restored here
- [ ] `scripts/migrate_cover_layout.py --apply` if the covers are still flat here
- [ ] `npm run build`
