# R7. Counts and totals

## What the server checks on counts and totals

- Below 0 refused on every type by every edit form (Add, Modify, tracker, dashboard stepper) and by the server: episode, volume, chapter, arc, issue, page totals; previous episodes; runtime; progress; order step episodes, positions; book unit chapter counts, unit positions [prices, hours: R14]
- Progress above a known total: refused on every type by every edit form (Add, Modify, tracker, dashboard stepper) and by the server; total unknown ("?" or empty) → no limit
    - Each list row checked against the total it displays (its progress display, else the type's default); values the display does not show not checked
    - Book: VOL JP / KR → volumes read vs original volume total; VOL TW → volumes read vs TW volume total; CH → chapters read vs chapter total; ARC → arcs read vs the number of arc rows; ARC + CH → arcs read vs the number of arc rows, chapters in the current arc vs that arc's chapter count
    - Reading past the last arc row (next arc not entered yet) allowed: arcs read = row count is not above it, and that arc has no chapter count
    - Manga: volumes read vs volume total, chapters read vs chapter total; page within a volume only ≥ 0
    - Switching a row's display to one whose total is below the volumes read → refused
    - Book with arc rows: chapters above a chapter total that is there refused, no exception; a blank total refuses nothing; an ongoing book's chapter total not enforced
    - Modify lowering a total below the editor's own list row progress → refused; other accounts' rows never block it, listed by the check
    - Pull, Fill and Replace do not refuse: a row already above its total (or whose total was lowered) is kept and listed by the check "Progress above total" (P3), its own Control Center button; as a Calculate All step [waits for its own review]
- Episode total "?" = unknown
- Numbers the server does check: open request limit ≥ 0; exchange rates > 0, at least one; image upload size; image focus point (refused by the server, clamped by the form)

## Fractional counts

- Every progress count and total takes a fraction (2.5 episodes, 17.5 chapters), on every type: episodes, previous episodes, volumes, chapters, chapters in an arc, issues, pages; H-Comic chapters behind; order step episodes
- − / + go to the next whole number in that direction (1.2 + → 2, 1.2 − → 1, 2.5 + → 3); − stops at 0; + stops at the total, a fractional one included (2 + with total 2.5 → 2.5)
- Whole numbers only: a Manga page within a volume, a Book's arc being read, achievements total, runtime

## When a count is cleaned up or clamped to 0

- Count cleanup: negative → 0; not a number or "?" → empty
- Runs on every type, only on data no person typed: Pull, Autofill, Fill, Replace; and Calculate All's post-processing, which fixes counts already stored [waits for its own review]
- Never on a person's edit: below 0 is refused instead

## Anime special-episode number

- A plain number is stored in shortest form (17.0 → 17, 007 → 7); anything else kept as typed

## Episodes before this season (Anime previous-episode count)

- A number mostly typed by hand: it matches the episode numbering some streaming services show
- Filled by Calculate only while empty, never recomputed
1. Per franchise: TV / ONA anime with a season part and no special-episode number, grouped by series (entries with no series = one group)
2. Order each group by season, then part (a missing number counts as 1)
3. The Season 1 Part 1 entry gets 0, whatever its spelling ("Season 1", "Season 1 Part 1", "Part 1", "Cour 1", no number); any other → the previous entry's count + its episode total
4. Group stops at the first entry whose episode total or count is unknown, or whose episode total is 0
5. Group with two entries of the same season and part → skipped, as sequel seeding (R15) does

## Book arc and chapter totals

- Arc total and chapter total: typed, or filled from an external source; never worked out from the arc rows, on a save or by Calculate (a book's unit information is often incomplete)
- Check "Book totals and unit rows": lists a book whose typed totals disagree with its unit rows (P3); which disagreements it lists: open; its own Control Center button; as a Calculate All step [waits for its own review]
- Volume totals: typed, or filled from an external source
- Volume-only book types (輕小說, 小說): arc and chapter totals cleared, every reader's arc and chapter counters 0, on every save and by Calculate's Sync: Book (P3)
- Reader's position on a book with arc rows: arcs finished + chapters read in the current arc; chapters read = the finished arcs' chapter counts + chapters in the current arc
    - Past the end of an arc → carried into the next; below 0 → back into the previous arc
    - Carry stops at the last arc row (an ongoing web novel is read into an arc not added yet) and at an arc with no chapter count
    - No arc rows: chapters read kept as typed, chapters in the arc 0
    - Kept in step on every save and by Calculate's Sync: Book (the installation owner's row only)

Corrected from the inventory: the per-type clamp also covers Manga's volume and chapter counts

## Found while checking

1. **Book with ARC + CH display shows two different arc totals**: the dashboard tracker shows "arc N / arc total (else the row count)"; the library card's ARC display uses the row count — rec: one source (display; not this batch)
2. **Check "Book totals and unit rows": which disagreements** — rec: only the impossible direction: more arc rows than the arc total, or unit chapter counts summing above the chapter total; not any difference
