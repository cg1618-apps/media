# R16. Orders

## Who owns an order; Default and Most recommended

- Each order belongs to one franchise, series or collection (its owner); never moved to another
- Order list sorted: Most recommended first, then Default, then sort index, then name; Custom above Built-in
- Default and Most recommended: one each per owner; setting one clears it on the owner's other orders

## Built-in orders

| Built-in order | Steps include |
| --- | --- |
| Release Order | entries of every type under the owner |
| Release Order ({type}), one per media type | that type's media entries only |

- Steps built for the viewer: media entries hidden from them left out; a per-type order of a type hidden from them is itself hidden
- Steps rebuilt each time the order is read: sorted by release date (the type's main date), ties by name, undated last; numbered 1..N; all importance Normal; no episode / chapter ranges
- Needs at least 2 media entries under the owner (a per-type order: 2 of its type); a collection that opts out gets none, nor do its franchises or their series
- Built-ins kept by every save and every type's Sync (D1, Built-in orders); no Backfill button, no Release Order button on the owner's page; each run removes built-ins that should not exist (a per-type order on a single-type owner; any on a series under an opted-out collection), their follows and skips with them; a Release Order whose owner has dropped below 2 media entries is kept
- Per-type orders: franchise and series only, and only when the owner holds media entries of 2+ types; a collection gets Release Order only
- Built-in order: only name, type, remark and the Default / Most recommended flags editable, or the order deleted; step and part edits refused

## Building an order by hand

- Add a step
    1. Entry must exist and be visible; importance Essential, Recommended, Normal or Optional (default Normal)
    2. Not in a part → added at the end of the order; in a part → at the end of that part's steps
- Same entry may appear more than once (split run)
- Episode / chapter / issue range (Ep / Ch / #): Anime, TV Show, Cartoon, Comic only; numbered within the media entry (1..its own total), start 0 allowed (specials); end before start, or end beyond the media entry's known total → refused (order editor and server); a stored step already out of range does not block other edits of that step, and is listed by the check "Order steps beyond their total" (D2)
- Move steps and parts: a move that splits a part refused
- Steps hidden from the editor (their media entry hidden by the access mode) keep their positions; the visible steps take the remaining positions in their new order

## Following an order

- Importance followed: Every step / Normal and up (default) / Recommended and up / Essential only; a change applies at once
- One followed order per owner; following another of the same owner replaces it and drops its skips
- Unfollow deletes the follow and its skips
- Skip / Skipped per step: a skipped step is never next

| Step state | When |
| --- | --- |
| Done | Completed, Dropped or Temp Dropped; or the range's end reached (episodes, chapters, issues) |
| Now | Active / Passive Watching, Reading or Playing, and the range's start reached |
| Pending | everything else: no list row, Might, Plan to, Watch When …, Paused, Won't; active but before the range's start |

- Next step: first Pending, unskipped step at or above the followed importance
- Coming up: Normal / Optional next → next Recommended-or-Essential after it, then the next Essential if that one was Recommended; Recommended next → next Essential; Essential next → none
- Next step not released yet: stays next ("not released" per type: R6)
