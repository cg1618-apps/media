# R7. Counts and totals

## What the server checks on counts and totals

- Below 0 refused on every type by every edit form (Add, Modify, tracker, dashboard stepper) and by the server: episode, volume, chapter, arc, issue, page totals; previous episodes; runtime; progress; order step episodes, positions [prices, hours: R14]
- Progress above a known total: refused on every type by every edit form (Add, Modify, tracker, dashboard stepper) and by the server; total unknown ("?" or empty) → no limit
    - Pull, Fill and Replace do not refuse: a row already above its total (or whose total was lowered) is kept and listed by the check "Progress above total" (P3), run by Calculate All
- Episode total "?" = unknown
- Numbers the server does check: open request limit ≥ 0; exchange rates > 0, at least one; image upload size; image focus point (refused by the server, clamped by the form)

## Fractional counts

- Every progress count and total takes a fraction (2.5 episodes, 17.5 chapters), on every type: episodes, previous episodes, volumes, chapters, chapters in an arc, issues, pages; H-Comic chapters behind; order step episodes
- − / + go to the next whole number in that direction (1.2 + → 2, 1.2 − → 1, 2.5 + → 3); − stops at 0; + stops at the total, a fractional one included (2 + with total 2.5 → 2.5)
- Whole numbers only: a Manga page within a volume, a Book's arc being read, achievements total, runtime

## When a count is cleaned up or clamped to 0

- Count cleanup: negative → 0; not a number or "?" → empty
- Runs on every type, only on data no person typed: Pull, Autofill, Fill, Replace; and Calculate All's post-processing, which fixes counts already stored
- Never on a person's edit: below 0 is refused instead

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

1. **Previous-episode counts never corrected**: filled once; a changed episode total or season, or a deleted sibling (R4), leaves later seasons wrong — rec: recompute the whole group every run
2. **Previous-episode count never starts without "Season 1"**: a group's first entry with season part "Part 1", "Cour 1" or no number never gets 0, so the whole group stays empty — rec: the season 1, part 1 entry gets 0, whatever its spelling
3. **Previous-episode counts: same season and part chained in arbitrary order**: sequel seeding (R15) skips such a group — rec: skip it here too
