# Disaster recovery from R2

**This is a different operation from [rollback](README.md#rollback).** Rollback
reverses a bad deploy using a local dump that still exists on the box's own disk. This
rebuilds the box from copies that were never on it — the disk itself, or the
dumps in `~/backups/` alongside it, is gone or untrusted.

**Walked end to end**, against a scratch stack on the box: dump fetched from
R2, restored with the script below, application started against the restored
database and served real rows. What it has not been run against is an actual
loss, where the box itself is gone and `.env` is being retyped from a password
manager. Steps 1 and 8 are the parts that rehearsal cannot exercise.

To rehearse it again without touching production, see
[Rehearsing it](#rehearsing-it) below.

1. Get the two files this needs onto the box being recovered onto:

   - `~/.config/rclone/rclone.conf` with the `[r2]` remote (see
     [step 18](../docs/setup-selfhost/deploy.md#step-18--off-box-backups)), plus `rclone`
     itself — this is what reaches the dumps at all.
   - `~/media/.env`, written by hand per [`.env`](README.md#env).
     `restore.sh` reads `POSTGRES_USER` and `POSTGRES_DB` from it, and the
     stack cannot start without it.

   **`.env.backup` is not needed for a restore.** `restore.sh` loads only
   `.env`; the R2 credentials for *this* procedure live in `rclone.conf`.
   Recreate `.env.backup` afterwards, when the scheduled jobs are put back —
   they will not run without it, and `install.sh` refuses to run without it.
2. Pick a dump:

   ```bash
   rclone lsf r2:<bucket>/db/daily
   ```

3. Bring it down:

   ```bash
   rclone copyto r2:<bucket>/db/daily/<name>.dump /tmp/<name>.dump
   ```

4. Stop the app so `create_all` at import cannot collide with the restore:

   ```bash
   docker compose -f docker-compose.prod.yml stop app
   ```

5. Restore with the same script the weekly drill runs, not a hand-typed
   `pg_restore`:

   ```bash
   deploy/backup/restore.sh --dump /tmp/<name>.dump --into production --confirm
   ```

6. Bring the images back:

   ```bash
   rclone copy r2:<bucket>/covers static/covers
   rclone copy r2:<bucket>/library static/library
   ```

7. Start everything:

   ```bash
   docker compose -f docker-compose.prod.yml up -d
   ```

8. **Rotate both passwords afterwards**, the same as [step 15](../docs/setup-selfhost/deploy.md#step-15--first-full-start-then-rotate-the-passwords)
   of the setup — the restored dump carries whatever credentials were
   live when it was taken.

## What the walk-through turned up

- **Step 4 stops `app` only.** `db` must stay up — it is what `restore.sh`
  executes `pg_restore` inside, and it belongs to the platform's project, so it
  is untouched by anything done in this one. Stopping the whole stack leaves
  nothing to restore into.
- **The guard prints what it is about to destroy before it acts**, as row
  counts. On a real recovery that line is how you confirm the target is the
  database you meant. Against an empty scratch database it printed `(0 rows)`,
  which is the shape to expect when recovering onto a fresh box.
- **`/api/system/health` answers 200.** It does not exist — the catch-all route
  serves the SPA for any unmatched path, which is also why no service in
  `docker-compose.prod.yml` has an app healthcheck. Do not use an HTTP 200 on an
  arbitrary path as evidence the application came up. Check `Content-Type`:
  the real API answers `application/json`, the catch-all answers `text/html`.
  `/api/health` — the path `apps.yml` registers — is the one the platform
  probes, and it opens a database session rather than serving a file.
- **`/openapi.json` is the honest liveness check** if you are looking by hand.
  It is served by FastAPI itself rather than the catch-all, so a route count
  coming back proves the application loaded rather than that a file was served.

## Rehearsing it

The whole procedure can be run against a scratch stack that is incapable of
touching production, because `lib.sh` honours `REPO_DIR`. Point it at a
directory holding its own compose file and `.env`:

```bash
mkdir -p ~/rehearsal/static/covers ~/rehearsal/static/library
cd ~/rehearsal
cp ~/media/docker-compose.prod.yml ~/media/.env .
sed -i 's/^COMPOSE_PROJECT_NAME=.*/COMPOSE_PROJECT_NAME=rehearsal/' .env
```

Then edit the copied compose file to bind the app to loopback,
`127.0.0.1:8001:8000`, so nothing reaches the LAN. The tunnel is not in this
file to remove — it belongs to the platform's project and a rehearsal never
starts a second one.

**Verify the project name before creating or destroying anything.** The project
decides which volume Compose uses, so a wrong one aims `down -v` at production's
data:

```bash
docker compose -f docker-compose.prod.yml config --format json \
  | python3 -c 'import json,sys; print(json.load(sys.stdin)["name"])'
  # must print: rehearsal
```

Bring up its database, then run the ordinary steps 2, 3 and 5 above with
`REPO_DIR=$HOME/rehearsal` in front of `restore.sh`. Tear down with
`docker compose -f docker-compose.prod.yml down -v` after re-checking the
project name.

Restoring `covers/` is worth skipping in a rehearsal — it is 283 MB over a
metered connection and uses the same `rclone copy` the weekly sync already
proves. `library/` is worth restoring every time: it is small, and it is the
one store nothing can re-fetch.
