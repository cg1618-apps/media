# A HowLongToBeat miss is stored on the entry

When a game's HowLongToBeat search finds no result that is the game, the
entry's `hltb_missed_at` is stamped; a later match clears it. Fill does not
search again for a stamped entry, while a bulk Replace, the Autofill button
and Save & Replace always search, and so retry it. The rules are in
[external-sources/howlongtobeat.md](../../external-sources/howlongtobeat.md#when-it-runs-and-how-often-it-asks).
This file holds why the miss is a column and not process memory.

## Why a column

- **Fill now selects on the times, not only on the link.** A game is queued
  while its HowLongToBeat link or any of its three times is empty, so far more
  entries are candidates for a search than when the link alone was asked for.
  A miss that is forgotten turns into a search on every Fill.
- **Process memory forgets at the wrong moments.** A restart and every deploy
  start the process with no misses remembered, so the first Fill after each
  release searched again for every game that had already missed - the same
  failure the in-memory OMDb counter had
  ([2026-12-01-omdb-quota-is-counted-in-the-database.md](2026-12-01-omdb-quota-is-counted-in-the-database.md)).
- **It travels.** The column is backed up and pulled with the rest of the
  row, so a machine that pulled does not search again for what the other
  machine already found nothing for.
- **A failure is not a miss.** A search that could not be made (a 429, no
  token, an unreadable answer) is reported and stamps nothing, so a site that
  was down for one run does not silence its games for every later Fill.

## Why Replace still retries

HowLongToBeat adds games, and a game whose name is corrected may match where
it did not. Replace is the action the admin presses on purpose, so it always
asks; Fill is the bulk action that should not spend a search on an answer it
already has.

## Rejected

- **Remember misses per process, as before.** Lost on every restart and
  deploy, not shared between workers, and not carried by Backup and Pull. The
  migration it saved was a small, reversible one: two nullable columns.
- **A boolean "missed" flag.** The time costs nothing more and says how old
  the miss is, which is what a later rule that retries old misses would need.
- **Stamp a failed search too.** A temporary outage would then look like a
  permanent miss and stop Fill asking until someone pressed Replace.
