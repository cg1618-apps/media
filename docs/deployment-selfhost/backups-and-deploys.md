# Backups and deploying

Last verified: 2026-12-10 (the box itself last checked on its cable and serving
at `media.cg1618.com` on 2026-09-24)

## Backups

Five systemd timers, all on the box and all sourcing `deploy/backup/lib.sh`,
serialise on one `flock` so two never run at once:

| Job | Schedule (Asia/Taipei) | Script | Does |
| --- | --- | --- | --- |
| `media-backup` | daily 04:00 | `backup.sh` | Stamps the database, `pg_dump`s it, uploads to R2, mirrors `static/library/`, prunes old dumps |
| `media-sheets` | daily 04:10 | `sheets.sh` | Runs the application's own Google Sheets Backup pipeline |
| `media-covers` | Wed 04:20 | `covers.sh` | Syncs `static/covers/` (283 MB) to R2, leaving out the `thumbs/` cache |
| `media-verify` | Wed 04:40 | `verify.sh` | Restores the newest R2 dump into a throwaway container and asserts it |
| `media-drift` | daily 10:00 | `drift.sh` | Checks that `main` has actually reached this box |

**`media-drift` is not a backup job**; it is here because it shares the lock
and the alerting. It covers the one deploy failure GitHub cannot report - a
merge that never deploys - and why it works the way it does is
[deploy/README.md](../../deploy/README.md#a-merge-that-never-deploys). It runs
at 10:00 rather than in the 04:00 window because it is meant to be acted on.

`media-sheets.service` and `media-verify.service` both declare
`After=media-backup.service` with no `Requires=` — ordering without coupling,
so a night `media-backup` fails still runs the other two and still reports to
their own alert, rather than one failure silently cancelling jobs that do not
depend on it.

**R2 layout**, one bucket:

```
db/daily/       nightly pg_dump, one object per run, 30-day retention
db/monthly/     the 1st-of-month dump, kept 12 months
library/        mirror of static/library/
covers/         mirror of static/covers/ (weekly), without the thumbs/ cache
_archive/       rclone --backup-dir target: anything a sync would delete
                lands here instead, under the run's timestamp
```

Retention (30 days, 12 months) is enforced in R2 by `rclone delete --min-age`,
not locally, so it lives in one place. It is a window, not a count — a box
that has been off for a week holds fewer than 30 dailies, not exactly 30.

**The stamp.** Every dump carries a `backup.stamp` table, written into the
database (not beside it as a separate file) so it travels inside the `.dump`
and cannot pair a fresh timestamp with a stale backup. It records when the
dump was taken, the git revision and Alembic head at that moment, and the
full list of `public` tables read from `pg_tables` — what production actually
had, not what the models say it should have, so a partial dump shows up as a
missing table name with no live app container required to detect it.

**The weekly drill (`media-verify`)** is what makes the backup provable rather
than assumed: it downloads the newest dump from R2, restores it with
`restore.sh` — the same script a person runs by hand in a disaster, not a
reimplementation of it — into a `postgres:17` container started with
`--network none`, and asserts three things: the stamp is under 48 hours old
and its Alembic head matches the restored `alembic_version`; the restored
table set matches `backup.stamp.source_tables` exactly; and `users` and
`role` each restore non-empty. Row counts for every table are reported in the
success ping, not asserted — they are read just before the dump's snapshot,
so a write landing in that gap would fail the drill for no real reason.

**What a green `media-verify` does not mean.** It compares table *names*
against `backup.stamp.source_tables`, not row counts, so a table that restored
empty still passes — `users` and `role` are the only two whose contents are
checked. And the freshness assertion is a 48-hour window, so a green drill on
Wednesday is compatible with Wednesday's own backup having failed: it only
proves a dump from the last two days restores. That night's failure is
`media-backup`'s alert to raise, not the drill's. Both are deliberate — a
stricter drill would cry wolf on ordinary writes and on a box that was off
overnight — but a green drill is evidence about the restore path, not a
statement that every table and last night's run are fine.

**Alerting.** Each job pings its own Healthchecks.io dead-man's switch —
`/start` on entry, success or `/fail` from an `EXIT` trap — using the
**OnCalendar** schedule type (not Simple), so the alarm is anchored to wall-clock
time rather than drifting later after every late run:

| Check | Grace | Fires when |
| --- | --- | --- |
| `media-backup` | 6 h | no successful nightly by 10:00 |
| `media-sheets` | 6 h | no successful sheet write by 10:10 |
| `media-covers` | 1 day | no successful cover sync by Thursday 04:20 |
| `media-verify` | 1 day | no successful drill by Thursday 04:40 |
| `media-drift` | 6 h | no successful drift check by 16:00 |

A dead-man's switch rather than an error reporter, because a job that never
ran — box off, network down, timer disabled — cannot report anything on its
own; only something outside the box notices the absence.

**A job that fails before it has loaded its configuration cannot ping either**,
and this is the backstop for that too. The `EXIT` trap that reports success or
failure is installed by `start_job`; a missing `.env` or `.env.backup`, a
variable that is unset or empty, or a lock still held after an hour all end the
run before that point — and in the `HC_*_URL` case the ping URL is the very
thing that is missing. Such a run therefore shows up as a **missed** check at
the end of the grace window, not as a failure alert, with the reason in
`journalctl -u <unit>`. `load_backup_env` makes that reason legible — it
refuses with a message naming the missing variable rather than aborting on
`unbound variable` — but the absence, not the alert, is what is visible from
outside.

**The asymmetry, stated so it cannot become a false belief.** The `pg_dump` in
R2 is the backup of record, and it is the only one of the two off-box copies
that is restore-verified, every week, by `media-verify`. The Google Sheets
Backup that `media-sheets` runs nightly is a current, independent second copy
of the same data — but nothing restores it and checks the result. Its only
verification is that the pipeline itself reported success. Reasoning about
recoverability from the sheet as if it carried the same guarantee as the R2
dump is wrong.

Why R2 rather than the sheet as the backup of record, why images stay on local
disk instead of object storage, and the rest of this design's reasoning is
[notes/decisions/2026-09-14-off-box-backups.md](../notes/decisions/2026-09-14-off-box-backups.md).
Restoring from R2 in an actual disaster is
[deploy/recovery.md](../../deploy/recovery.md).

## Deploying, and what CI does

**`ci.yml` deploys nothing** ([What CI runs](../testing/ci.md)). Deploying is a
second workflow, `deploy.yml`.

**A merge to `main` deploys itself.** `deploy.yml` triggers on a push to `main`
and runs on a **self-hosted runner on the box**, which long-polls GitHub
outbound. That is the only shape available: no service here publishes a port,
the only ingress is an outbound tunnel, and the box has no stable address — so
GitHub cannot push, `ssh` or webhook in, and the box has to reach out.

**`deploy.yml` is a trigger and nothing else.** It declares the branch and the
app name and calls the platform's reusable workflow:

```yaml
jobs:
  deploy:
    uses: cg1618-apps/platform/.github/workflows/deploy-app.yml@main
    with:
      app: media
```

Everything else — the classify job, the two lanes, the approval gate and the
exit-2-only rollback — is the platform's and is the same for every application
on the box. The deploy itself is `~/cg1618/bin/deploy media --ci`, still shell,
still versioned and shellchecked, so the unattended path and the path a person
walks at 2 a.m. are the same path.

**What this repository still owns is `deploy/migrations`**, the hook that
answers for this app's own schema
([deploy/README.md](../../deploy/README.md#deploymigrations--what-this-app-answers-about-its-own-schema)).

**It does not run from the runner's own workspace.** That is
`~/actions-runner/_work/...`, and the stack only works from `~/media` —
where `.env` lives and where `static/covers` and `static/library` are
bind-mounted. A deploy from the runner's checkout would come up with neither.

**A merge carrying an Alembic revision waits for approval** in the `production`
GitHub Environment; one that does not deploys unattended. Failure climbs a
three-tier ladder that reverses schema but never restores data — both are
[deploy/README.md](../../deploy/README.md#when-an-automatic-deploy-fails).

**Running it by hand is still supported and still correct**, and is what you do
when the runner is down. It runs from the platform checkout and names the app:

```bash
cd ~/cg1618 && ./bin/deploy media
```

What one run does, step by step, is
[deploy/README.md](../../deploy/README.md#running-it-by-hand).

**It does not reinstall the systemd units and does not write `.env`**: see
[deploy/README.md](../../deploy/README.md#two-things-a-deploy-does-not-do).

**The box builds its own image** rather than pulling one from a registry.
Building in CI and pulling from GHCR is the conventional answer and stays
available — the compose file already names the image, carries no build args and
bakes in no environment-specific values, so the switch is about two lines. It
is not done for a reason the connection decides rather than the tooling: a registry
deploy ships roughly a gigabyte to the box per release.
That is the same argument that already ruled out `docker save | ssh docker load`.
On the cable, which downloads at about 80 Mbps, that is under two minutes, so
the decision is open to revisit.

**The dump before the pull is the only protection against a bad migration.**
Migrations run on every start, so by the time one is visible it has already
happened, and `alembic downgrade` is not a restore: reversing a dropped column
recreates it empty. The rollback procedure is
[deploy/README.md](../../deploy/README.md#rollback).
