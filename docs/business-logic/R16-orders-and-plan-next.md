# R16. Orders and plan next

## Who owns an order; Default and Most recommended

- Each order belongs to one franchise, series or collection (its owner); never moved to another
- Order list sorted: Most recommended first, then Default, then sort index, then name; Custom above Built-in
- Default and Most recommended: one each per owner; setting one clears it on the owner's other orders

## Built-in orders

| Built-in order | Steps include |
| --- | --- |
| Release Order | entries of every type under the owner |
| Release Order (Anime) | anime entries only |

- Steps rebuilt each time the order is read: sorted by release date (the type's main date), ties by name, undated last; numbered 1..N; all importance Normal; no episode / chapter ranges
- Needs at least 2 entries under the owner; a collection that opts out gets none, nor do its franchises
- Built-in order: only name, type, remark and the Default / Most recommended flags editable, or the order deleted; step and part edits refused

## Building an order by hand

- Add a step
    1. Entry must exist and be visible; importance Essential, Recommended, Normal or Optional (default Normal)
    2. Not in a part → added at the end of the order; in a part → at the end of that part's steps
- Same entry may appear more than once (split run)
- Episode / chapter / issue range (Ep / Ch / #): Anime, TV Show, Cartoon, Comic only; never checked against the entry's total or each other
- Move steps and parts: a move that splits a part refused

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

## Plan marks (Next / Redo)

- Every Next / Redo mark is the viewer's own
- A mark on a missing or hidden target is refused alike ("No {scope} …"); a duplicate is refused

| Type | Next mark allowed on | Redo mark allowed on |
| --- | --- | --- |
| Anime | entry, series, franchise | franchise |
| Anime Movie | entry | entry |
| Movie | entry, series, franchise | entry, series, franchise |
| TV Show | entry, series, franchise | entry, series, franchise |
| Cartoon | entry, series, franchise | franchise |
| Manga | entry | entry |
| Book | entry | entry, series, franchise |
| Comic | entry, series | entry, series |
| Game | entry | entry, series, franchise |
| H-Comic | entry | entry |
| Hentai | entry | entry |
| H-Game | entry, series, franchise | entry, series, franchise |

## Size groups: how big a franchise or series is

| Type | Counted | Count → group | Set on |
| --- | --- | --- | --- |
| Anime | summed episode totals of every anime in the group | up to 12 → 12 EP; 13–24 → 24 EP; 25+ → 30+ EP | franchise, series |
| Movie | number of movies | 1 → Standalone; 2–3 → 2-3 Movies; 4+ → 4+ Movies | franchise, series |
| TV Show | number of TV show entries | 1 / 2 / 3+ Seasons | franchise, series |
| Cartoon | number of cartoon entries | 1 / 2 / 3+ Seasons | franchise, series |
| Comic | summed issue totals | 1-3 / 4-10 / 11+ Issues | series |

- Set by Calculate's Sync only («Sync: Size groups»); count missing or zero → no group
- A group set by hand (per type) wins over the derived one; Calculate never touches it; clearing it falls back to the derived one
- An entry takes its series' group, else its franchise's; a comic entry uses its own issue total

## Found while checking

1. **Collection opt-out ignored for series**: Backfill and the hub button still give a series under an opted-out collection its built-ins — rec: opt-out covers every series in its franchises
2. **Step ranges never checked**: end before start, beyond the entry's total; Manga, Book and Hentai have no range inputs though progress reads their chapters / episodes — rec: refuse end < start; offer ranges wherever progress reads units
3. **"30+ EP" holds 25–29 episodes** — rec: label it "25+ EP", or move the band to 30
4. **Anime size group counts every anime in the group** (movies, OVAs, specials) while Do next sizes only TV anime — rec: measure TV / ONA entries only

Corrected from the inventory: TV Show and Cartoon size by number of entries, not summed episodes; there are two built-in kinds (Release Order and Release Order (Anime))
