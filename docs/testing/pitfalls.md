# Tests that pass for the wrong reason

Last verified: 2026-12-10

## Gates that compute over a set, and fixtures that look like decoration

**A fixture that exists to make a negative test bite is load-bearing and looks
like decoration.**

`tests/api/test_pipeline_mode_gate.py` asserts that a session in `safe` or
`normal` **reaches** a pipeline. Both tests take an `nsfw_label` fixture that
appears nowhere in their bodies. Remove it as "unused" and they still pass —
but they now pass because those modes are not actually narrow, which is not
what the tests claim to show.

The mechanism: a mode counts as narrow by comparison against **all** content
labels and **all** field groups. With no labels in the database the comparison
is `set() <= anything`, vacuously true, so `normal` carries everything there is
to carry and is not narrow at all. The label is what makes a narrow mode
narrow, and it is equally load-bearing whether the assertion is that the
narrow session is refused or that it gets through.

Generalised: **any gate that computes over a set is vacuously satisfied when
the set is empty, and an empty set is exactly what a fresh test database gives
you.** The dangerous version of this bug is not a loud failure — it is
`assert response.status_code == 401` against a gate that happens to refuse
everything for an unrelated reason, going green on day one and staying green
through the change that breaks it.

Two rules follow:

1. Populate whatever set the gate computes over, and say in the docstring that
   the fixture is doing that job.
2. Assert the **mirror** case with the *same* fixture — for a refusal, the
   wide session getting through; for a "reaches the handler", a refusal that
   still bites, such as `test_the_role_gate_still_refuses_an_account_without_the_permission`
   — so a green proves the axis under test did the work rather than something
   incidental about the route.

This is the same family as "when a loud refusal is being softened, put the
regression test on the read, not on the write": in both, the assertion runs,
ends green, and measures nothing.

**The deploy hook's refusal is the same shape outside the database.**
`deploy/migrations downgrade` must refuse any revision on the path declaring
`irreversible = True`. Which revisions declare it, and where they sit on the
chain, changes with every release, so a refusal test written against the real
chain would test whatever the chain happens to hold that day.
`tests/unit/test_deploy_scripts.py` therefore builds a
three-revision scratch Alembic chain in `tmp_path` and marks one of them; the
mirror runs the same builder unmarked and asserts the scan passes it through.
The marked revision is what makes the refusal possible, and the scan itself is
extracted from `deploy/migrations` rather than copied, so a change to the hook
cannot leave a green copy of its old behaviour behind.

## An exit code alone is not a pass

`returncode != 0` asserts that *something* went wrong, not that the thing under
test caught it. A refusal guard needs the specific message asserted, not just a
nonzero exit — a script can exit 1 for reasons that have nothing to do with the
guard being tested.

`deploy/backup/restore.sh`'s `--into production` path refuses to run while the
app container is up, because `create_all` at import would collide with
`pg_restore`. A broken version of that guard still exits 1, from an unrelated
downstream failure, so a test checking only `returncode != 0` passes against
it. Only asserting the exact refusal text on stderr (`"Refusing: the app
service is running"`) tells the two apart.

The sibling hazard is comparing two *computed* values instead of one computed
value against a fixed literal. `verify.sh` compares its restored
`alembic_version` against the value stamped into the dump — but both are read
with a plain `psql -tAc`, and a query that returns zero rows or an unpopulated
column comes back as `""` on both sides just as easily as it comes back with a
real value. `"" == ""` passes, and the drill reports success having proven
nothing. Assert each side is non-empty, with a message naming which one was
empty, *before* comparing them to each other — and prefer comparing against a
fixed literal (like asserting a boolean column is exactly `"t"`) over comparing
two things that can both be empty in the same way.

## A test can assert the wrong copy of the thing it is guarding

A test is only as good as the artefact it reads. `test_backup_scripts.py`
asserts that every executed script under `deploy/backup/` is mode `100755`,
because `systemd`'s `ExecStart` needs the bit set, and it reads the mode with
`git ls-tree -r HEAD` — the commit — not `git ls-files -s`, which reports the
**index**. The two diverge on the development machines, where `core.fileMode`
is off and `git commit -- <paths>` re-reads the working tree; the platform's
`CLAUDE.md`, "Verifying a file's mode", has the mechanism. In CI they always
agree, because a fresh checkout makes the index equal `HEAD`, so a test
reading the index is green exactly where the defect is invisible.

**Assert the artefact that ships.** For anything git carries as metadata
rather than content — a file mode, a symlink target, whether a path is tracked
at all — read the commit, not the index or the working tree.

## A green count test still needs to count the right things

`tests/api/test_credit_counts_are_batched.py` guards an N+1 by asserting the
number of queries a list endpoint issues does not grow with the number of rows.
Two things make that kind of test worth writing carefully.

- **Assert the count, not just the numbers.** An N+1 returns exactly the right
  `credit_count` for every row; it is only slow. A test that checks the values
  passes just as happily with the regression back in place, which is why the
  file asserts both and says so.
- **Do not count the harness.** The suite runs each test in a nested
  transaction, and its `SAVEPOINT` / `RELEASE` statements go through the same
  `before_cursor_execute` hook the counter listens on. Worse, the harness emits
  one *more* of them once the test has committed between two measurements, so
  an unfiltered count moves while the endpoint's real query count is flat. The
  counter filters transaction-control statements out.

Prove such a test bites before trusting it: stash the fix, run it, and check
it fails by a margin that grows with the row count.
