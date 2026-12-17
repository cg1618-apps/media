# Migrations

Last verified: 2026-12-17

Schema changes are Alembic revisions under `alembic/versions/`, a single chain
with one head, run when the container starts. Why a branch and its database
drift apart, and why a clean git merge proves nothing about the chain, is the
platform's `docs/git-workflow.md`, "Migrations and branches". Testing one is
[testing.md](testing.md#migration-tests).

## Adding a revision

1. Look for an open pull request that already claims the head you are about to
   build on:

   ```bash
   venv/Scripts/python.exe scripts/open_migrations.py
   ```

   It lists every open pull request that adds a revision, with its
   `down_revision`, and exits 1 when two claim the same parent. If one claims
   your head, you merge second: queue the other first, then reparent onto its
   revision. It sees open pull requests only; a pushed branch with no pull
   request is invisible to it.
2. Create it:

   ```bash
   alembic revision --autogenerate -m "describe change"
   ```

3. Mark a revision that cannot be undone with `irreversible = True`.
   `deploy/migrations downgrade` refuses to cross one.
4. Before running an irreversible revision, or one whose downgrade loses data,
   take a dump of the local database.

## Checking the chain

```bash
venv/Scripts/python.exe -m alembic heads     # more than one line = broken
venv/Scripts/python.exe -m alembic history   # shows the fork
```

Run it after rebasing or merging `dev` in, whenever your branch adds a revision
and any other branch has landed since you branched. CI's `One Alembic head`
step is the backstop: in a merge-queue run it fails within seconds when the
queued combination has two heads.

**Fix a fork by reparenting, not renumbering**: point `down_revision` at the new
head. The revision id may already be in a database's `alembic_version`.

`heads` does not catch everything:

- **A `down_revision` named in a plan or spec** is prose, and goes stale. Check
  it against `alembic heads` when you execute the plan.
- **`heads` plus an incremental `upgrade` does not prove the chain builds from
  zero.** `tests/api/test_migrations_build_the_schema.py` does: it runs the
  real command against a scratch database and compares the result to the
  models. The other API tests build their schema with `create_all` and never
  run Alembic. Say which of the two you ran.

## In production

A merge to `main` that adds a revision waits for the owner's approval in the
`production` environment before it deploys. See
[deploy/README.md](../deploy/README.md).
