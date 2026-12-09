# Calculate & Review counts with each logic's own list

Calculate & Review's summary shows one count per Calculate & Fix logic, and a
count opens that logic's pop-up. Each count is taken by calling the function
the logic's own route lists with (`REVIEW_LOGICS` in
`app/services/review_summary.py`) and measuring the result, with the caller's
viewer passed through.

Why: a count that disagrees with the list it opens reads as a bug, and the
gated-row rule (a session that cannot see a gated type sees none of its rows)
would have to be written twice. One function per logic keeps the count, the
list and the gate the same thing.

Rejected:

- **Dedicated `COUNT(*)` queries per logic.** Faster, but a second copy of
  every rule and every visibility filter, drifting the first time either
  changes.
- **Recounting everything after a pop-up closes.** Clean Orphans reads
  sixteen sheet tabs and the cover check walks the cover folders; recounting
  all of them because one character was removed is slow for nothing. The
  summary recounts only the logic it opened (`GET /check/review-counts?logic=`).
- **One failing logic failing the run.** The work steps have already
  committed by the time the counts run, so a failure there would throw away a
  summary that is otherwise good. A logic that raises is reported as failed
  and the rest are counted; Clean Orphans' unreadable sheet is its own state,
  not a failure.

Two filters stop short on purpose:

- **Orphaned cover files are not gated.** An orphaned file has no record, so
  there is no media entry whose type could hide it, and Delete All Orphaned
  Files deletes every one; listing fewer than it deletes would make its
  confirmation count wrong.
- **Clean Orphans' apply re-scans unfiltered.** The scan a session reviews
  leaves out gated media entries it cannot see, but no Control Center action
  is limited by the access mode, and the re-scan's job is only to confirm a
  ticked row is still an orphan.
