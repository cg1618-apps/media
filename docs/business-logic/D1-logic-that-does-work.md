# D1. Logic that does work

## Post-processing parts

### Count cleanup

- Runs on: post-processing (D3); Pull
- Negative → 0; not a number or "?" → empty
- Only counts no person typed, never a person's progress on their list; a save refuses a bad count instead
- Anime special-episode number: a plain number in its shortest form (17.0 → 17, 007 → 7); anything else kept (R7)

### Bahamut link marked available

- Runs on: post-processing (D3)
- A Bahamut access link with no availability set → available; a set value never changed

### Season from Japanese release month

- Runs on: post-processing (D3)
- Only while the season is empty

### Season part from name

- Runs on: post-processing (D3)
- Only while season / part is empty; EN, then Roman, then CN

### "Season 1" when it is the franchise's only one

- Runs on: post-processing (D3), after season part from name
- Only while season / part is still empty

### SteamDB link from the Steam appid

- Runs on: post-processing (D3)
- Only when the media entry has none; a hand-entered one wins

### Anime Movie ONA dates

- Runs on: post-processing (D3)
- Anime Movie released as ONA, JP and TW release dates differ → TW copied to JP; TW empty → JP copied to TW (R6)

### Status default

- Runs on: post-processing (D3), before Completion agreement
- Every list row of the media entry: empty status → the type's default (Might Watch, Might Read, Might Play) (R12)

### Completion agreement

- Runs on: post-processing (D3), last part; tracker saves
- Every list row of the media entry, every account
- Types with a progress counter (R12); a media entry with no known total → skipped (listed by Media entries without a known total, D2)
    - Status Completed, a counter below its known total → that counter set to the total, as Mark completed does (P4)
    - Status Completed (解說) → counters left as they are
    - A counter at or above its known total, status not Completed / Completed (解說) → status Completed; Paused at cleared (R12)
- Completed row of an account that can edit the catalogue, work's release status not finished → set as Mark completed sets it (P4: Finished Airing, Released, 完結; 腰斬 kept); a member's row never changes the work
- Movie, Anime Movie, Game, H-Game (no counter): only the release status part
- Status Completed / Completed (解說) → Paused at cleared, every run
- Completed date never set; a row completed here keeps an empty date

## Sync parts

### Seasonal rows (Anime)

- Runs on: Sync: Anime (D3); every anime save, Add and Modify (part 1 only); a list row's status change (both parts, that person only)
- Parts, in order:
    1. Every person's row created for every season any anime holds
    2. Each row recounted from that person's own list

### Tag scopes

- Runs on: every type's Sync (D3), once per run: a run of several types' Syncs (Calculate, Fill All, Replace All) adds them once, after the last; whenever a tag is written (save, Fill, Replace, Autofill, Pull)
- A used, scoped value gains its media entry's type; never removes a scope, never scopes an unscoped value; every type's tags, not only the type whose Sync runs
- Never creates a value: a tag holds its option's id under a foreign key, so a tag naming no recorded option cannot exist, even after a direct database edit

### Book totals and reader's position

- Runs on: Sync: Book (D3); every Book save
- Parts, in order:
    1. Volume-only types (輕小說, 小說): arc and chapter totals cleared
    2. Reader's position folded through the arc rows (Sync: the installation owner's list row only)

### H-Comic region columns

- Runs on: Sync: H-Comic (D3); every H-Comic save
- The region's unused columns cleared, on the media entries and on the reader's counters; JP highlight orders dropped

### Built-in orders

- Runs on: every type's Sync (D3): that type's per-type built-ins and the Release Order of the franchises, series and collections holding its media entries; every save of a media entry (its franchise, series, collection); every group save (the groups it touches); no button of its own
- Missing built-ins created (R16: 2+ media entries; per-type only when the owner holds 2+ types; collection opt-out covers its series)
- Built-ins that should not exist removed, their follows and skips with them; a Release Order whose owner dropped below 2 media entries kept
- Hand-built orders never touched

### Labels

- Runs on: every type's Sync (D3), last part: that type's media entries, and the collections, franchises, series holding them
- Parts, in order:
    1. Gated label on a media entry of a type that cannot take it → removed; its nsfw stays (R9)
    2. Gated type's own label on every media entry of the type and every franchise of its franchise type
    3. A label that brings nsfw (ecchi, erotica, h-comic, h-game, hentai) → missing nsfw added; media entries, collections, franchises, series
    4. Label and its tag disagree (nsfw / NSFW, ecchi / 輕微色情, erotica / 擦邊肉番), the nine ungated types → the label wins

### Size groups

- Runs on: Sync: Anime, Movie, TV Show, Cartoon, Comic (D3); every save of an Anime, Movie, TV Show, Cartoon or Comic media entry (its franchise and series)
- Derive the group to be used in plan next

### Sync Cast

- Runs on: Calculate (D3, Sync step) only; no button of its own
- Parts, in order:
    1. Empty character and identity fields filled from their cast rows: character role, remark, photo; identity remark, photo
    2. Empty cast role and seiyuu filled from their character and identity
    3. Person roles: each credit's role, for its media type, added to the credited person's roles; never removed (R11)
- Nothing holding a value overwritten; a remark only goes up, from cast to character

### Sync Display Names (CN)

- Runs on: Calculate (D3, Sync step); every character save (Add, Modify) and character Autofill, that character only; no button of its own
- Every character and identity still on the default display name, with a CN name, set to CN

## Other

### Ids read from links

- Runs on: every save (Add, Modify) of every media type, person, studio, publisher, character; Fill (every entry, before the queue is built), Replace, Autofill; always before the fetch; Calculate (D3, step 1: every media entry, person, studio, publisher, character)
- Link that reads → id overwritten from it; link that does not read → id kept

| Type | Ids |
| --- | --- |
| Anime, Anime Movie, Manga, H-Comic | MAL |
| Movie, TV Show, Cartoon | IMDb |
| Book | MAL, Open Library |
| Comic | Comic Vine |
| Game, H-Game | IGDB, Steam appid |
| Hentai | MAL, AniDB |
| Studio | MAL, IGDB |
| Publisher | IGDB |
| Character | MAL |
| Person | MAL, IMDb |

### Previous-episode counts (Anime)

- Runs on: every anime save: Add, Modify, the Seasonal page's bulk edits (that media entry's franchise + series group); anime Fill, Replace, Autofill, Calculate (every anime franchise); always after post-processing, which fills the season / part it reads
- Fills only an empty count; a stored or typed value never overwritten (R7)

## Runs

### Setting the current season

- Shows the stored value, or "Not Set" when none is stored or it cannot be loaded
- Pickers start at the stored season, or at the one Next would set when none is readable (Winter / Spring / Summer / Fall + year)
- Pressing Set
    1. Season and year both needed, else yellow toast "Please select a season and type a year."
    2. Saves the value (R6)
    3. Green toast "Current Season successfully updated!"
- Not logged
- The box shows the current season and two buttons
    - Next: sets the season after the stored one (WIN → SPR → SUM → FAL → WIN of the next year); none stored → the season after today's
    - Set manually: a pop-up form (season + year pickers, Set)

### Exchange rates

- Not logged
- Base rate: no input box

1. Browser checks: each filled box > 0, else "\<CODE\> needs a rate greater than zero."; at least one, else "Enter at least one rate."
2. Toast "Exchange rates updated."; a refusal → the server's reason, or "Failed to save exchange rates" when it gives none
