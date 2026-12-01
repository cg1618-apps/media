# R6. Counts and totals

## What the server checks on counts and totals

- Server accepts negative numbers on every type: episode, volume, chapter, arc, issue, page totals; runtime; progress; order step episodes, positions [prices, hours: R13]
- Progress above the total: refused only by the Anime Add form
- Episode total "?" = unknown
- Numbers the server does check: open request limit ≥ 0; exchange rates > 0, at least one; image upload size; image focus point (refused by the server, clamped by the form)

## When a count is cleaned up or clamped to 0

- Count cleanup (post-processing): negative → 0; not a number or "?" → empty

| Type | Negative total set to 0 (clamp): on which saves |
| --- | --- |
| Anime | Episodes: Add (not Modify's partial save), Replace, Calculate |
| TV Show, Cartoon | Episodes: Replace, Calculate |
| Manga | Volumes, chapters: Replace, Calculate |
| Hentai | Episodes: Replace only |
| Every other type | Never |

- Progress on a person's own list never clamped

## Anime special-episode number

- A plain number is stored in shortest form (17.0 → 17, 007 → 7); anything else kept as typed

## Episodes before this season (Anime previous-episode count)

1. Per franchise: TV / ONA anime with a season part and no special-episode number, grouped by series (entries with no series = one group)
2. Order each group by season, then part (a missing number counts as 1)
3. Only empty counts filled: season part "Season 1" or "Season 1 Part 1" → 0; any other → the previous entry's count + its episode total
4. Group stops at the first entry whose episode total or count is unknown

## Book arc and chapter totals

- Work: arc total = number of arc rows, chapter total = sum of their chapter counts; no arc rows → totals and the reader's chapters kept as typed, chapter-in-arc 0
- Volume-only book types (輕小說, 小說): arc and chapter totals cleared, every reader's arc and chapter counters 0, on every save
- Calculate's Sync (P3): book type counted in volumes only → arc and chapter totals cleared; other book types → both recomputed from the book's arc rows; volume totals never touched

## Found while checking

1. **Negative numbers accepted everywhere**: totals, progress, prices, hours, order step episodes stored negative — rec: server refuses below 0 on every type; drop the clamps
2. **Clamp to 0 runs on different saves per type**: Anime on Add; TV Show, Cartoon, Manga on Replace and Calculate; Hentai on Replace only; others never — rec: settled by finding 1
3. **Progress above the total accepted**: only the Anime Add form refuses — rec: server refuses progress above a known total on every type (R15)
4. **No count range on the server**: negative counts and finished above total accepted from any caller — rec: counts ≥ 0 in the schemas; finished ≤ total where a total is known
5. **Previous-episode counts never corrected**: filled once; a changed episode total or season, or a deleted sibling (R3), leaves later seasons wrong — rec: recompute the whole group every run
6. **Previous-episode count never starts without "Season 1"**: a group's first entry with season part "Part 1", "Cour 1" or no number never gets 0, so the whole group stays empty — rec: the season 1, part 1 entry gets 0, whatever its spelling
7. **Previous-episode counts: same season and part chained in arbitrary order**: sequel seeding (R14) skips such a group — rec: skip it here too

Corrected from the inventory: Hentai's clamp runs on Replace only, not Calculate
