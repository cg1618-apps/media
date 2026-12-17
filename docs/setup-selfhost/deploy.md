# Phase F: deploy the application

Last verified: 2026-12-10 (steps 1-11 followed on the box; phase F checked

## Phase F — Deploy the application

*At the dev machine, over SSH, except where a step says otherwise. The box is a
working Docker host at this point and holds nothing of ours.*

**`homelab` in these steps is the direct LAN connection, so run them at home.**
Once the box is built, `homelab-tunnel` in `~/.ssh/config` reaches it through
the Cloudflare tunnel from anywhere — the platform's
[shared-stack.md](https://github.com/cg1618-apps/platform/blob/dev/docs/shared-stack.md#ssh-through-the-tunnel).
Until the tunnel and its Access application are up, only the LAN exists.

### Step 12 — Clone the platform and the app, and write both `.env` files

The box's shared stack — PostgreSQL, the tunnel, the apex page, the log
collector — belongs to `cg1618-apps/platform`; this app joins it. Both
repositories are public, so no deploy key is needed. The app sits inside the
platform checkout's directory, as on a development machine:

```bash
ssh homelab
git clone --branch main https://github.com/cg1618-apps/platform.git ~/cg1618
git clone --branch main https://github.com/cg1618-apps/media.git ~/media
```

**`main`, not `dev`.** `main` is production and moves only by a release pull
request from `dev`, so cloning it is what makes that gate real: a merge to
`dev` reaches this box only once it has been promoted. The platform's
`bin/deploy` pulls whichever branch is checked out and does not name one, so
the branch chosen here is the whole of the decision.

**`~/cg1618/.env`** is the platform's: the PostgreSQL superuser and the tunnel.
Its variables are in the platform's `.env.example`. Leave `TUNNEL_ID` and
`CLOUDFLARED_CREDENTIALS` empty until [step 16](#step-16--the-tunnel).

**`~/media/.env`** is this app's. **Write it by hand. Do not copy one from a
development machine** — `DATABASE_URL` is honoured verbatim, so a stale
`localhost` value silently breaks the container. The full template is in
[deploy/README.md](../../deploy/README.md); generate each secret with:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"
```

Two values there decide more than they look like they do:

- **`COMPOSE_PROJECT_NAME=media`** names this app's compose project
  ([deployment-selfhost.md](../deployment-selfhost.md#the-project-name-is-pinned)).
- **`GOOGLE_SHEET_ID`** decides which spreadsheet Backup **overwrites**, and
  Backup overwrites every tab and deletes every tab it does not write. Leave
  it empty until
  [step 17](#step-17--the-production-google-sheet). A development sheet id here
  destroys the development backup.

`GOOGLE_CREDENTIALS_JSON` takes the service-account JSON as a single line. The
`credentials.json` file that works on a dev machine is not visible to the
container, so the environment variable is the production path.

Then lock both down:

```bash
chmod 600 ~/cg1618/.env ~/media/.env
```

### Step 13 — Start the database, and only the database

```bash
cd ~/cg1618
docker compose -f docker-compose.prod.yml up -d db
docker compose -f docker-compose.prod.yml ps
./bin/provision media
```

Expect `cg1618-db-1` to reach `running (healthy)` within about 30 seconds.
`bin/provision` creates the `media` database and its role, and writes
`POSTGRES_USER`, `POSTGRES_PASSWORD` and `POSTGRES_DB` into `~/media/.env`; the
platform's [registry.md](https://github.com/cg1618-apps/platform/blob/dev/docs/registry.md#adding-an-application)
is what else it does.

**Not the app yet.** The application container calls `create_all` at import, so
starting it now would create every table and make the restore in the next step
collide.

### Step 14 — Load the data

**On the dev machine**, dump the source database:

```bash
docker exec cg1618-dev-db pg_dump -U postgres -Fc -d media > seed.dump
```

Copy it and the cover images across. `rsync` is better than `scp` for the
covers — nearly two thousand small files — and a streamed `tar` works if the dev
machine has no `rsync`:

```bash
ssh homelab mkdir -p ~/backups ~/media/static/covers ~/media/static/library/thumbs
scp seed.dump homelab:~/backups/
tar -C static -cf - covers | ssh homelab 'tar -C ~/media/static -xf -'
```

**On the box**, restore:

```bash
cd ~/cg1618
docker compose -f docker-compose.prod.yml exec -T db \
  pg_restore -U postgres -d media --no-owner --clean --if-exists \
  < ~/backups/seed.dump
```

Then verify, and **stop if the numbers do not match the source**:

```bash
docker compose -f docker-compose.prod.yml exec -T db psql -U postgres -d media -tAc \
  "select (select count(*) from media), (select count(*) from users), (select count(*) from user_media_list), (select version_num from alembic_version);"
```

Confirm the covers arrived intact by comparing bytes, not `du` — block rounding
differs between filesystems and will mislead you:

```bash
find ~/media/static/covers -type f -printf '%s\n' | awk '{s+=$1} END {print s}'
```

### Step 15 — First full start, then rotate the passwords

```bash
cd ~/media
docker compose -f docker-compose.prod.yml up -d --build app
```

The build takes 5-15 minutes: `npm ci`, Vite, and pip wheels.

**Check that Alembic had nothing to do:**

```bash
docker compose -f docker-compose.prod.yml logs app | head -30
```

`[ALEMBIC SUCCESS] Database state is verified!` with no `Running upgrade` lines
is correct — it means the restore carried `alembic_version`. If it *runs*
migrations, the restore did not work and step 14 needs redoing.

**Now rotate both passwords.** The dump carried the development password
hashes, and the application seeds the admin account only when it is absent —
the log line `[System] Admin account verified.` is that branch. So
`ADMIN_PASSWORD` was never consulted and the box is running on development
credentials until you fix it.

Write a short script into the container and run it interactively — `getpass`
needs a terminal, and a script run from `/tmp` cannot import the application
because its own directory, not the working directory, goes on `sys.path`:

```bash
docker compose -f docker-compose.prod.yml exec -T app sh -c 'cat > /app/rotate.py' < rotate.py
docker compose -f docker-compose.prod.yml exec app python /app/rotate.py
```

The script should prompt twice per account, write nothing unless the two match,
and **verify each new password against the stored hash afterwards** — a rotation
that silently did nothing looks identical to one that worked. Delete it when
done.

### Step 16 — The tunnel

`cloudflared` is not in the Ubuntu archive. Use Cloudflare's apt repository so
the binary gets updates the same way Docker does:

```bash
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg | sudo tee /usr/share/keyrings/cloudflare-main.gpg >/dev/null
echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main" | sudo tee /etc/apt/sources.list.d/cloudflared.list
sudo apt update && sudo apt install -y cloudflared
```

**Log in.** On a headless box this prints a URL rather than opening a browser —
open it on any device, and **pick the right zone** on the authorization page. A
cert scoped to the wrong zone fails later at `route dns` with a permissions
error rather than anything obvious.

```bash
cloudflared tunnel login
cloudflared tunnel create homelab
```

**The container cannot read the credentials file that command just wrote.**
Cloudflare's image runs as the `nonroot` user `65532`, and the file is mode 600
owned by you, so the service crash-loops on `permission denied` — for a file
that plainly exists and is plainly mounted. Make a second copy owned by the
container's user:

```bash
cd ~/.cloudflared
cp <uuid>.json credentials.json
sudo chown 65532:65532 credentials.json
chmod 600 credentials.json
```

Put the tunnel id and that path into `~/cg1618/.env` as `TUNNEL_ID` and
`CLOUDFLARED_CREDENTIALS`, route the hostname, and start the service. The
ingress itself is generated from the platform's `apps.yml`
([shared-stack.md](https://github.com/cg1618-apps/platform/blob/dev/docs/shared-stack.md#the-tunnel)):

```bash
cloudflared tunnel route dns homelab media.cg1618.com
cd ~/cg1618
docker compose -f docker-compose.prod.yml up -d cloudflared
docker compose -f docker-compose.prod.yml logs cloudflared | grep "Registered tunnel connection"
```

Expect four registered connections. Then, from anywhere:

```bash
curl -sS -o /dev/null -w "%{http_code}\n" https://media.cg1618.com/
```

### Step 17 — The production Google Sheet

**Production gets its own spreadsheet and never reads the development one.**
Backup overwrites every tab and deletes every tab it does not write, so the
configuration in which production knows the development sheet's id is the one
that could destroy the development backup; it should not exist.

1. Create a new, empty Google Sheet. Its *name* is cosmetic — the application
   opens a spreadsheet by key, never by title — but the **tab** names inside are
   matched exactly, so never rename a tab.
2. Share it as **Editor** with the `client_email` from `credentials.json`.
   Without this the API reports an error that reads like a missing sheet.
3. Put its id in `.env` as `GOOGLE_SHEET_ID`, then recreate the container so it
   is picked up — `restart` does not re-read `env_file`:

   ```bash
   docker compose -f docker-compose.prod.yml up -d app
   ```

4. Log in to the site as admin, go to `/system`, and run **Backup**. Every tab
   is created as it goes and the spreadsheet's own first tab is deleted, so an
   empty spreadsheet is the right starting point.
5. **Open the development sheet and confirm it is untouched.** Comparing the two
   ids proves the configuration; looking at the sheet proves the outcome.

### Step 18 — Off-box backups

Two accounts, both outside this box, before anything here runs:

1. **A Cloudflare R2 bucket**, and a **bucket-scoped Object Read & Write** API
   token for it. A read-only token is not enough — that failure has already
   been hit here.
2. **A Healthchecks.io account** with five checks, one per job, each using the
   **OnCalendar** schedule type (not Simple) with the timezone set to
   `Asia/Taipei` — see [deployment-selfhost/backups-and-deploys.md](../deployment-selfhost/backups-and-deploys.md#backups)
   for the schedules and grace windows. Copy each check's ping URL.

Then two files, both mode 600, neither in git:

```
~/.config/rclone/rclone.conf
```

```ini
[r2]
type = s3
provider = Cloudflare
access_key_id = <the token's access key id>
secret_access_key = <the token's secret access key>
endpoint = https://<account-id>.r2.cloudflarestorage.com
region = auto
acl = private
no_check_bucket = true
no_head = true
```

**The last two lines are required, and both fail in ways that look like a
permissions problem.** The stanza works without them right up until the first
upload.

`no_check_bucket = true` — rclone verifies the bucket exists before uploading,
which is a *bucket-level* operation. The token is scoped to objects in one
bucket, so that pre-flight check returns **403 AccessDenied** and no upload is
attempted. The token is correct; the check it cannot perform is not.

`no_head = true` — rclone HEADs the object it just wrote to confirm it, and
addresses that HEAD by the `versionId` the PUT returned. R2 does not implement
object versioning, so the request returns **501 Not Implemented** and rclone
reports the transfer as failed. The upload itself has already succeeded, and
the retry finds the object present, so the job passes with a spurious `ERROR`
line in its log and its Healthchecks ping.

The upload is still verified: `backup.sh` and `covers.sh` both run
`rclone check --checksum` after syncing, which compares checksums taken from
the bucket listing, and the nightly dump is verified by the weekly restore
drill rather than by a HEAD.

```
~/media/.env.backup
```

```
R2_BUCKET=<bucket name>
HC_BACKUP_URL=<media-backup check's ping URL>
HC_SHEETS_URL=<media-sheets check's ping URL>
HC_COVERS_URL=<media-covers check's ping URL>
HC_VERIFY_URL=<media-verify check's ping URL>
HC_DRIFT_URL=<media-drift check's ping URL>
```

`.env.backup` is separate from `.env` on purpose: `docker-compose.prod.yml`
gives the `app` service `env_file: .env`, so anything in `.env` reaches the
web application, and nothing the web application does needs these.

Then, on the box:

```bash
sudo ./deploy/backup/install.sh
```

which installs `rclone`, installs every systemd unit under
`deploy/backup/units/` (five services and five timers), and enables every timer
but two.

**Enabling a timer does not run its job, so nothing is backed up when this
returns.** `Persistent=true` catches up a run missed while the machine was off,
which is why these timers use it — but only for a timer that has run before. On
first activation systemd writes the stamp as of that moment and has nothing to
catch up, so the first run is the next scheduled one.

Run the jobs by hand once, in this order. Each proves its job and arms its
Healthchecks check, which stays grey and unmonitored until its first ping:

```bash
./deploy/backup/backup.sh    # dump to R2 — first, because the drill needs one
./deploy/backup/sheets.sh    # OVERWRITES EVERY TAB of the production sheet, deletes the rest
./deploy/backup/verify.sh    # the drill: restores that dump and asserts it
./deploy/backup/drift.sh     # main has reached this box
```

**Two timers are deliberately left disabled**, each until its precondition is
met:

- **`media-covers.timer`** — its first run uploads 283 MB through the same
  upload the tunnel serves the site on, a cost worth spending on purpose rather than at whatever hour a
  timer happens to fire. Run the sync by hand once, then enable it.
- **`media-verify.timer`** — the weekly drill restores the newest dump in R2
  and cannot pass while the bucket holds none. Its scheduled Wednesday 04:40 run
  would then fail, making the first Healthchecks event you ever see a *failure*
  alert on the one job whose whole purpose is to be believed. Enable it once at
  least one dump exists in `db/daily/`.

```bash
./deploy/backup/covers.sh
sudo systemctl enable --now media-covers.timer

rclone lsf r2:<bucket>/db/daily        # at least one dump
sudo systemctl enable --now media-verify.timer
```

## Prove it recovers

None of this is finished until the box has been broken on purpose, while it
still holds nothing a re-restore could not replace.

**The power test.** Pull the plug, wait, plug it back in. The BIOS setting from
[step 3](prepare.md#step-3--bios-settings) should bring it up with nobody present, and the
containers should follow.

**The network test.** Turn off whatever the box's network depends on, wait two
minutes, turn it back on, and **touch nothing on the box**. WiFi should
reassociate, the tunnel should re-establish and the site should serve again. If
it needs a manual reconnect, that is a real fault to fix, not a caveat to note.

**The reboot test.** `sudo reboot`, then check from elsewhere that every
container came back and the site answers. Measure it with `systemd-analyze`: on
this machine it is about 24 seconds, and if it is two minutes longer than that,
[step 9a](configure.md#step-9a--mark-the-unused-interface-optional) has not been done.

**The rollback rehearsal.** Run `~/cg1618/bin/deploy media`, then follow the rollback
in [deploy/README.md](../../deploy/README.md) end to end and confirm the row counts
return. **Do not skip this one.** `git checkout` reverts the source, but the
code the container runs is baked into its image, so a rollback that skips the
rebuild restores old data under new code while the site stays up and every
count comes back correct. An untested rollback procedure is a guess.
