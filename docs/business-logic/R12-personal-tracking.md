# R12. Personal tracking

## Personal list row (each account's own status and progress)

- One row per account and entry; the catalogue holds only the work's totals
- Guest or nobody signed in: no row
- Member with no row yet: default status, counters 0, episodes empty
- Written only by the account itself, through the tracker or an editor's entry form; no route writes another account's row
- Add: acting user's list row written even when empty; Modify: list row written
- Refused: a field the type does not have; an entry the caller cannot see (as not found)
- Values not checked: status, rating, completed date, counters (only usefulness is checked)
- Status cleared (or blank on Modify) → type's default: Might Watch, Might Read, Might Play
- Pull and Calculate write list rows to the installation owner (the account flagged as owner, else the first active member by username; never admin, shared or guest); no such account → rows skipped and reported

| Type | Progress counter / total (reaching it completes the row) | Has Paused at | Can be pinned | Has usefulness | Plan flags (tick boxes) |
| --- | --- | --- | --- | --- | --- |
| Anime | Episodes / episode total | Yes | Yes | — | Watch Next |
| Anime Movie | — | Yes | Yes | — | Watch Next, To Rewatch |
| Movie | — | Yes | Yes | — | Watch Next, To Rewatch |
| TV Show | Episodes / episode total | Yes | Yes | — | Watch Next, To Rewatch |
| Cartoon | Episodes / episode total | Yes | Yes | — | Watch Next |
| Manga | Chapters / chapter total | — | Yes | — | Read Next, To Reread |
| Book | Chapters / chapter total | — | Yes | — | Read Next, To Reread |
| Comic | Issues / issue total | — | Yes | — | Read Next, To Reread |
| Game | — | — | Yes | — | Play Next, To Replay |
| H-Comic | JP: pages / page total; KR: chapters / chapter total; no region: none | — | — | Yes | Read Next, To Reread |
| H-Game | — | — | — | Yes | Play Next, To Replay |
| Hentai | Episodes / episode total | Yes | — | Yes | Watch Next, To Rewatch |

- Anime only: a My watch day field
- Usefulness: one of 非常實用 / 實用 / 特定情況實用 / 不實用; other values refused
- Plan flags: a flag the type lacks refused

## Reaching the total completes the row

- Save that moves the counter from below the total up to the total → row completed as Mark completed does to the viewer's row, with a completed date (dashboard progress stepper too, P4: Completed, finish dated)
- Only on crossing: counter already at the total, or total unknown → nothing happens
- Save that also sends a status → the status sent wins
- Tracker: completes the viewer's row only, never the work's status; an editor's catalogue save (partial update) also sets the work's status, as Mark completed does
- Progress above a known total: refused on every edit (R7); a row already above it (Pull, a lowered total) kept and listed by the check "Progress above total" (P3)

| Editor's save | PUT: whole record sent | PATCH: partial update |
| --- | --- | --- |
| Types | Movie, TV Show, Game | Anime, Anime Movie, Cartoon, Manga, Book, Comic, H-Comic, H-Game, Hentai |
| Progress reaches the total | List row not marked finished | List row marked finished |

## Completed date and Paused at

- Completed date set when the row moves into Completed or Completed (解說), or is saved completed with no date
- Re-saving a completed row keeps the date; finishing again after reopening sets a new date
- Editor's Add / Modify save never sets it; tracker, Mark completed and reaching the total do
- Paused at: free text, not a date; trimmed, blank = empty; cleared on moving into Completed; cleared when episodes go up unless the same save sends a new Paused at

## Book progress through arcs and chapters

- Reader's position (arc + chapter within it) re-balanced against each arc's chapter count, on every save and by Calculate (Control Center)
    1. Chapter-in-arc below 0 → moves back into earlier arcs; never before the first arc's start
    2. Chapter-in-arc past the arc's chapter count → moves on into the next arc, while that count is known
    3. Arc with unknown or zero chapter count → moving on stops there; position past the last arc kept
    4. Chapters read = finished arcs' chapters + position in the current arc
- Calculate's Sync: the installation owner's list row (if any): arcs read, chapter in arc, chapters read recomputed; volume-only types → counters 0; no arcs → only chapter in arc reset; no installation owner → step skipped

## Book units (volumes, arcs, stories, chapters)

- Save that does not send units → units unchanged; empty list → all deleted; a unit left out of the list → deleted, with every reader's rating of it
- Chapter count only on arc units; release dates YYYY, YYYY-MM or YYYY-MM-DD
- Catalogue save never writes a unit's rating, remark or cover
- Unit label: its own label (unit key), else "Vol / Arc / Story / Ch \<position\>"
- Allowed unit kinds per book type (輕小說 / 小說 volumes; 網路小說 arcs; others volume, story, chapter): enforced in the editor only, not on the server

## Game choice graph (Game, H-Game): data

- Marks (member, editor): done + note on a block or branch, viewer's own; not done and no note → deleted
- Block and branch need a title; a link needs a target block, has no title, never points to its own block; both ends must be blocks of the same game
- Next part added only to a branch, and only one not yet leading somewhere
- A branch's kind switches only between choice and condition; never to or from a link
- Game saves (存檔) may name a block of this game as their At node; a block of another game → refused

## Found while checking

1. **List values not checked**: status, rating, completed date, counters accept anything on the tracker and the form; a bad date fails the save — rec: check status and rating vocabularies, dates, counters ≥ 0, as ratings already do
2. **Volume-read books and manga never complete by reaching a total**: counter is chapters; 輕小說 / 小說 have no chapter total — rec: volume counter for volume-only books; manga finishes on chapters or volumes
3. **Reaching the total sets the work's status only through an editor's catalogue save**: tracker leaves the work alone — rec: one rule; personal only, Mark completed for the work
4. **Anime, Cartoon have no To Rewatch** — rec: add it, as every other type has the pair
5. **Unit kinds per book type unchecked on the server** — rec: refuse a kind the type does not take

Corrected from the inventory: the tracker never sets the work's status on finishing by count (only an editor's catalogue save does); usefulness is the one list value checked.
