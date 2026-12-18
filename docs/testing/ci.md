# What CI runs

Last verified: 2026-12-10

`.github/workflows/ci.yml` (workflow name `Tests`) runs on **every pull
request and every merge-queue run** (`pull_request` and `merge_group`), and on
nothing else: a push to a feature branch, to `dev` or to `main` runs no CI at
all, which is why every branch reaches `dev` by pull request (the platform's
`CLAUDE.md`, "Git Branches").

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

1. Starts a `postgres:17` service with user/password `postgres`. Five variables
   reach the job env: those two, plus `APP_ENV=development` and throwaway
   values for `JWT_SECRET_KEY` and `ADMIN_PASSWORD` — the runner has no `.env`,
   and without them the startup secret check refuses to boot and every API test
   fails. There is no `POSTGRES_DB`: the run creates its own database.
2. Checks out with the whole history and decides whether the pull request
   changes anything but documentation ([below](#a-documentation-only-pull-request-skips-the-job)).
   Every later step but the docs check runs only if it does.
3. `python3 scripts/check_docs.py`: no page over its word limit, no broken
   relative link or anchor. It runs on every pull request, documentation-only
   ones included, because they are the ones that change what it checks.
4. Python 3.13 (same as the Docker image), `pip install -r requirements-dev.txt`.
5. **One Alembic head**: `alembic heads` must print exactly one line. Two
   revisions parented on one revision merge cleanly in git and collide only
   in Alembic's graph; in a merge-queue run that is the combination under
   test, and this step fails within seconds instead of at
   `test_migrations_build_the_schema.py` near the end. It reads the revision
   files and needs no database.
6. `ruff check .`
7. `shellcheck deploy/migrations deploy/backup/*.sh`
8. `pytest -q -p no:cacheprovider`: the full suite in a merge-queue run and
   on a pull request into `main`; on a pull request into `dev`, the selection
   below.
9. Node 20, `npm ci` in `frontend/`.
10. `npm run lint`
11. `npm run test:run`
12. `npm run build`

## A pull request into `dev` runs a selected backend suite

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
other base, and every merge-queue run, gets the full suite.

## A documentation-only pull request skips the job

The job's first step after the checkout diffs the pull request against its base
(`git diff --name-only <base>...<head>`, with the checkout at `fetch-depth: 0`
so the base is present). A merge-queue run has no pull request payload, so it
diffs the merge group's own base and head instead — the whole queued
combination, which is documentation only when every pull request in it is.
When every changed path is under `docs/` or ends in
`.md` — `README.md` and `CLAUDE.md` included, wherever they sit — every other
step but the docs check is skipped, and `test` reports passed within seconds. One changed file of
any other kind runs the whole job, and so does an empty diff: the fast path is
taken only on positive evidence that nothing but documentation moved.

The run's log says which way it went: the deciding step prints every changed
path.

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
[deployment-selfhost/backups-and-deploys.md](../deployment-selfhost/backups-and-deploys.md#deploying-and-what-ci-does).
