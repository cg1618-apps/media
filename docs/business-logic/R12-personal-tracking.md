# R12. Personal tracking

## Personal list row (each account's own status and progress)

- One row per account and entry; the catalogue holds only the work's totals
- Guest or nobody signed in: no row
- Member with no row yet: default status, counters 0, episodes empty
- Written only by the account itself, through the tracker or an editor's entry form; no route writes another account's row
- Add: acting user's list row written even when empty; Modify: list row written
- Refused: a field the type does not have; an entry the caller cannot see (as not found)
- Status and my rating not on their list → refused (R8); counters below 0 or above a known total → refused (R7); completed date not a valid date or date-time → refused (422)
- Status cleared (or blank on Modify) → type's default: Might Watch, Might Read, Might Play; an empty status left by Pull set by post-processing (D1)
- Pull and Calculate write list rows to the installation owner (the account flagged as owner, else the first active member by username; never admin, shared or guest); no such account → rows skipped and reported

| Type | Progress counter / total (reaching it completes the row) | Has Paused at | Can be pinned | Has usefulness | Plan flags (tick boxes) |
| --- | --- | --- | --- | --- | --- |
| Anime | Episodes / episode total | Yes | Yes | — | Watch Next, To Rewatch |
| Anime Movie | — | Yes | Yes | — | Watch Next, To Rewatch |
| Movie | — | Yes | Yes | — | Watch Next, To Rewatch |
| TV Show | Episodes / episode total | Yes | Yes | — | Watch Next, To Rewatch |
| Cartoon | Episodes / episode total | Yes | Yes | — | Watch Next, To Rewatch |
| Manga | Chapters / chapter total, or volumes / volume total | — | Yes | — | Read Next, To Reread |
| Book | Chapters / chapter total; volume-only types (輕小說 / 小說): volumes / the volume total the row shows | — | Yes | — | Read Next, To Reread |
| Comic | Issues / issue total | — | Yes | — | Read Next, To Reread |
| Game | — | — | Yes | — | Play Next, To Replay |
| H-Comic | JP: pages / page total; KR: chapters / chapter total; no region: none | — | — | Yes | Read Next, To Reread |
| H-Game | — | — | — | Yes | Play Next, To Replay |
| Hentai | Episodes / episode total | Yes | — | Yes | Watch Next, To Rewatch |

- Anime only: a My watch day field
- Usefulness: one of 非常實用 / 實用 / 特定情況實用 / 不實用; other values refused
- Plan flags: a flag the type lacks refused

## Reaching the total completes the row

- Save that moves a counter from below its total up to the total → row completed as Mark completed does to the viewer's row, with a completed date (dashboard progress stepper too, P4: Completed, finish dated)
- Counter already at or above a known total, status not completed → completed by Completion agreement (D1) on the next post-processing or tracker save, without a completed date
- Status Completed, counter below a known total → counter set to the total by Completion agreement (D1); Completed (解說) keeps its counters
- No known total → nothing happens; listed by Media entries without a known total (D2)
- Save that also sends a status → the status sent wins
- Viewer who can edit the catalogue (tracker, dashboard stepper or catalogue save): the work's status also set, as Mark completed does (Anime: Finished Airing; others: 完結; 腰斬 kept on every type, Book and Comic included); any other member: their own row only
- Progress above a known total: refused on every edit (R7); a row already above it (Pull, a lowered total) kept and listed by the check "Progress above total" (D2)

| Editor's save | PUT: whole record sent | PATCH: partial update |
| --- | --- | --- |
| Types | Movie, TV Show, Game | Anime, Anime Movie, Cartoon, Manga, Book, Comic, H-Comic, H-Game, Hentai |
| Progress reaches the total | List row not marked finished | List row marked finished |

## Completed date and Paused at

- Completed date set when the row moves into Completed or Completed (解說), or is saved completed with no date
- Completed date keeps its time of day, so the completion page orders finishes on the same day
- Moving into Completed sets today's date; a row already completed keeps its date, even when switched between Completed and Completed (解說)
- Editor's Add / Modify save never sets it; tracker, Mark completed and reaching the total do; Completion agreement (D1) never does
- Paused at: free text, not a date; trimmed, blank = empty; cleared on moving into Completed; cleared when episodes go up or down unless the same save sends a new Paused at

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
- Allowed unit kinds per book type (輕小說 / 小說 volumes; 網路小說 arcs; others volume, story, chapter): refused by the editor and the server

## Game choice graph (Game, H-Game): data

- Every item is a block (kind start, part or ending), a choice or a condition; only a block has a kind; every item needs a title
- Groups: the main story is the items in no group; a named group needs a name; an item never changes group
- A connection joins two items of the same game and the same group; never an item to itself; two items at most once
- Marks (member, editor): done + note on one item, viewer's own; not done and no note → deleted
- Unlinking an item alone (also before a single delete): when it leads to exactly one item, what led to it leads on there (A → B → C becomes A → C), never as a self-loop or a duplicate; when it leads to none or several, the connections into it go. Its own connections out go too
- What follows an item: the item and every item of its group reachable from it that no root (its starts, else items nothing leads to, else its first item) reaches without passing through it; a shared item and a loop back to an ancestor are not part of it
- Unlinking with what follows: the connections into it from outside go; its own stay
- Linking under another item: keeping its connections adds one; moving unlinks it first, alone or with what follows; under an item in what follows it → refused
- Game saves (存檔) may name an item of this game, of any type and group, as their At node; an item of another game → refused

## Plan marks (Next / Redo)

- Every Next / Redo mark is the viewer's own
- A mark on a missing or hidden target is refused alike ("No {scope} …"); a duplicate is refused

| Type | Next mark allowed on | Redo mark allowed on |
| --- | --- | --- |
| Anime | entry, series, franchise | entry, franchise |
| Anime Movie | entry | entry |
| Movie | entry, series, franchise | entry, series, franchise |
| TV Show | entry, series, franchise | entry, series, franchise |
| Cartoon | entry, series, franchise | entry, franchise |
| Manga | entry | entry |
| Book | entry | entry, series, franchise |
| Comic | entry, series | entry, series |
| Game | entry | entry, series, franchise |
| H-Comic | entry | entry |
| Hentai | entry | entry |
| H-Game | entry, series, franchise | entry, series, franchise |

## Size groups: how big a franchise, series or media entry is

| Type | Counted | Count → group | Set on |
| --- | --- | --- | --- |
| Anime | episode totals of TV anime and of ONA anime with 6+ episodes (movies, OVAs, specials, shorter ONAs not counted); franchise / series: summed; media entry: its own | up to 12 → 12 EP; 13–29 → 24 EP; 30+ → 30+ EP; a TV anime media entry with no episode total → 12 EP | franchise, series; media entry (computed only) |
| Movie | number of movies | 1 → Standalone; 2–3 → 2-3 Movies; 4+ → 4+ Movies | franchise, series |
| TV Show | number of TV show entries | 1 / 2 / 3+ Seasons | franchise, series |
| Cartoon | number of cartoon entries | 1 / 2 / 3+ Seasons | franchise, series |
| Comic | summed issue totals; media entry: its own | 1-3 / 4-10 / 11+ Issues | series; media entry (computed only) |

- Franchise and series: set by Calculate's Sync only («Sync: Size groups»); count missing or zero → no group
- Franchise and series: a group set by hand (per type) wins over the derived one; Calculate never touches it; clearing it falls back to the derived one
- Anime and Comic media entry: group computed from its own total when shown; never stored, never set by hand
- Other types' media entries: take their series' group, else their franchise's
