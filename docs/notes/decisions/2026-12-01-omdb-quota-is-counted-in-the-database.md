# OMDb's daily quota is counted in the database, and a spent day never waits

OMDb's free key allows 1000 requests a day. The movie, TV show and cartoon
autofills spend that quota on IMDb ratings; TMDB, which supplies everything
else for those types, has no daily quota. The present-tense rules - the
counter, the Taipei day, the 401 handling, what a run and a single action do
when the day is spent - are in
[external-sources/tmdb-omdb.md](../../external-sources/tmdb-omdb.md#omdbs-daily-quota).
This file holds why.

## Why the count is in the database

An in-memory sliding window counts only the requests this process made since
it started. A restart, a deploy, or a second uvicorn worker each start from
zero, so the counter said "plenty left" exactly when it was least true. A
table row per (source, Taipei day) survives restarts, is shared by every
process on the database, and is claimed with one atomic
`INSERT … ON CONFLICT … DO UPDATE … WHERE … RETURNING`, so two processes
cannot both take the last unit.

The claim commits in a transaction of its own. The runner rolls an entry back
when its fill raises, but the request it made was still made and OMDb still
counted it; a claim inside the entry's transaction would be rolled back with
it and the counter would drift low.

## Why a spent day does not sleep

The in-memory limiter slept until its window had room - up to a day - inside
whatever request or run hit the limit. A run then hung with its SSE stream
open, and a single Autofill click could hang for hours. TMDB's half of every
entry does not need OMDb at all, so stopping the run was also wrong: a spent
day now skips only the OMDb request. A run carries on with TMDB and says how
many entries' ratings were not refreshed, without counting them failed - the
entry did everything it could that day. A single action saves the entry and
answers a warning.

## Why OMDb's own 401 is the real stop

Each database counts only its own requests, and the box and the development
machines may use one key. OMDb also counts its day by its own clock, not
Taipei's. So the local count can be under what the key has spent, and OMDb's
`401` with `Request limit reached!` is read as the spent quota - the day is
marked spent and no further request is made until the Taipei day turns -
rather than as a bad key. Any other 401 is still a rejected key, reported as
a failure: treating every 401 as quota would hide a key that is actually
wrong.

## Why the bulk Replace goes oldest first

A spent quota ends a Replace's rating refreshes part way. Without an order,
every run would refresh the same head of the table and never reach the rest.
`ratings_refreshed_at` records when OMDb last answered for an entry, and the
bulk Replace takes never-refreshed entries first, then the oldest; so
successive days cover the whole table. The stamp travels in Backup / Pull so
a machine that pulled keeps the same order; the counter does not, because a
count of one machine's requests means nothing on another.

## Rejected

- **Keep the in-memory limiter and persist it on shutdown.** Still per
  process, still lost on a crash, and still not shared between workers.
- **Use the budget hook that stops a run (`PipelineSpec.budget`)**, as Comic
  Vine does. It stops the whole entry, TMDB included, when only the ratings
  need OMDb.
- **Count a spent-quota entry as failed.** The log would fill with failures
  that are no one's fault and clear themselves the next day, and the real
  failures would be lost among them.
- **Ask OMDb on every single Replace.** The Autofill button on a complete
  entry would spend a request for a rating that rarely moves; OMDb is asked
  outside the bulk Replace only while a rating is empty, and refreshing a
  filled rating is the bulk Replace's job.
