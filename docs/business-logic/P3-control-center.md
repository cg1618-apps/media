# P3. Control Center

## Links at the top of the Control Center

- Data History, Review Queue, Clean Orphans; the last two are reached only from here
- For now every check gets its own Control Center button, so the full set is visible; which also run from Calculate All, a save or another trigger is settled later

## Which Control Center runs fetch from external sources

- Fill / Replace per type, Fill All, Replace All

## Autofill: one entry re-fetched from its sources

1. Entry not found → 404 (not found)
2. Read each source's id out of the entry's links (MAL id from the MAL link, …)
3. Fetch from the type's sources in order (table below; what each source writes: tab A)
4. Derive the type's fields locally, no fetch (R18)
5. Save (commit)
6. Run the type's after-syncs (R18): Sync: Anime rebuilds seasonal rows; most others add new values to the system options [rule → R18]
7. Result shown: green success; yellow "\<name\> saved, but: \<reasons\>" when a source failed or warned, with what the other sources wrote kept

- Crash before the commit → this Autofill's writes rolled back; the saved entry stands
- Crash in an after-sync → fetched values already committed, result still shown as an error
- Never written to the Data Control log, from any page
- Comic, Comic Vine's hourly request limit used up: nothing fetched, yellow warning

| Type | Sources, in order |
|---|---|
| Anime | MAL, AniList |
| Anime Movie | MAL, AniList |
| Movie | TMDB + OMDb |
| TV Show | TMDB + OMDb |
| Cartoon | TMDB + OMDb, by airing type |
| Manga | MAL, AniList |
| Book | MAL, AniList; no MAL link + Open Library id → Open Library only |
| Comic | Comic Vine |
| Game | IGDB, SteamDB row, Steam, HowLongToBeat (misses retried), Steam capsule, Steam header |
| H-Comic | MAL |
| H-Game | DLsite, IGDB (no cover), SteamDB row, Steam, HowLongToBeat, Steam capsule, IGDB cover, Steam header |
| Hentai | MAL |

## Fill: bulk fetch into blank fields, one type

1. Start step per type: Anime, Anime Movie, Manga, Book pre-load AniList scores; Game, H-Game forget the cached Steam library
2. Read every entry's source ids out of its links; save
3. Pick the entries to fetch by the type's rule (table: Fill selects, under Replace); none → "No entries need filling."
4. Per picked entry: page closed → stop; source's rate limit used up → stop; fetch; save
5. Local derivations (post-processing) over every entry of the type, not just those fetched; a failure is logged and skipped (R18)
6. The type's after-steps (R18)
7. One row written to the Data Control log

- Entry crash → that entry rolled back, counted failed, run goes on
- Source failure → other sources' writes kept, entry counted failed with its reasons
- Warning only → entry counted filled, warning kept in Details
- Log row status: Success; Partial (some failed); Failed (every tried entry failed, or a crash); Aborted (page left or Force Stop)
- Fill writes only into blank fields, except MAL rating / rank and AniList scores: overwritten whenever the source has a value (tab A decided: blank only)
- A date short of a day counts as blank: Fill picks the media entry, except a year-only Comic or Book date (Comic Vine and Open Library give only a year) and a date marked "No day" (R3); every source's date write (Tenrai, TMDB, IGDB, DLsite, Comic Vine, Open Library) replaces a partial date only with a fuller one that agrees on the parts already stored, never a less complete one; a partial TW date may be completed from the JP date where TW takes JP (anime TW from MAL's JP date, Book TW from Open Library's JP copy)
- Pause between entries: 1 s for MAL types and Comic; 0.5 s for Game, H-Game; none for TMDB types
- Genres (Genre Main, Genre Sub, Label; Game: Game Genre, Game Theme, Game Mode, Game Platform, Label not counted): a media entry is picked only when all those fields are empty and it has no source values; at the start of each run, a media entry with no pending source value loses all its source values; one whose source returns nothing or only blocked values is picked again each run
- Decided: Fill keeps its own per-type rule for what is incomplete (table below); never mixed with the completeness tier (R3)

## Replace: bulk re-fetch of every linked entry, one type

1. Run the type's start step (as Fill)
2. Pick every entry with the type's source id or link (table: Replace selects); none → Success row with 0 rows and "No … entries found to replace"
3. Per entry: page closed → stop; rate limit used up → stop; the type's Autofill minus its after-syncs (Anime: also minus the franchise-wide previous-episode pass); save
4. The type's after-steps, once for the run (R18)
5. One Data Control log row, same statuses as Fill

- Entry crash, source failure, warning: handled as in Fill
- Which fields Replace overwrites rather than fills only when blank: per source, tab A
- No bulk Replace: Comic (Autofill only); no Replace at all: Studio, Person (MAL), Person (TMDB), Character

| Type | Fill selects | Replace selects | Stops when rate limit used up |
|---|---|---|---|
| Anime | MAL id + a MAL field empty (rating, rank not while Not Yet Aired); or no previous-episode count on a TV / ONA with a season part | MAL id or link | — |
| Anime Movie | MAL id + a MAL field empty | MAL id or link | — |
| Movie | A TMDB / OMDb field empty, or no director; no id needed | IMDb id or link | — |
| TV Show | A field empty; no id needed | IMDb id or link | — |
| Cartoon | Airing type Movie / TV + a field of that set empty; no id needed | Movie / TV + IMDb id or link | — |
| Manga | MAL id + a field empty; or 完結 with neither total | MAL id or link | — |
| Book | MAL link + a MAL field empty; or no MAL link, Open Library id + JP date, cover or author empty | MAL or Open Library id or link | — |
| Comic | Comic Vine id + date, issue total or cover empty, or a credit missing | — | Comic Vine, hourly |
| Game | IGDB id + an IGDB column empty; or an appid and Steam has written nothing | Steam or IGDB id or link | Steam store window |
| Studio | MAL id + link, founded, JP name, website or logo empty | — | — |
| Person (MAL) | MAL id + link, EN, JP name or photo empty | — | — |
| Person (TMDB) | IMDb name id + EN name, photo or gender empty | — | — |
| Character | MAL id + link, EN, JP name or photo empty | — | — |
| H-Comic | MAL id + a field empty | MAL id or link | — |
| H-Game | As Game, or a DLsite link + date, cover or studio empty | As Game, or a DLsite link | Steam store window |
| Hentai | MAL id + a field empty | MAL id or link | — |

## Fill All / Replace All: every type in turn, then Backup

1. Run each type in order: Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Game, H-Comic, Hentai, H-Game; Fill All then Studio, Person (MAL), Person (TMDB), Character
2. Between types: page closed → stop
3. A type that crashes logs Failed; the run goes on
4. Any crashed type → no Backup; the run's log row Failed with the errors
5. Otherwise Backup runs, logged with trigger Auto; refused or failed → the run's log row Failed
6. The run's log row Success, or Partial when some entries failed; each type's row and the Backup row listed under it

- Comic never in Fill All; Replace All also leaves out Studio, both Persons, Character
- Gated types (H-Comic, H-Game, Hentai) always run, whatever the access mode of the person running them; the admin account (no access mode) does not see their buttons, but Fill All / Replace All still run them
- Person (MAL) before Person (TMDB), so MAL's values win

## When a source's rate limit is used up

- Comic Vine (~200 requests / hour) used up: Fill Comic stops, the remaining entries named as skipped; Autofill skips with a warning
- Steam store (~200 requests / 5 min) used up: Fill / Replace Game, H-Game stop, the remaining entries named as skipped; Autofill waits until the 5-min window frees
- OMDb (1000 requests / day, counted per server process): every path waits for a free slot, up to 24 h
- Every other source: paced, never stops a run
- Entries skipped for a used-up limit: named only in the closing status line; the log row stays Success

## Backup: database → Google Sheet

1. Refused while another Backup or a Pull runs, across every browser and the nightly job
2. Per tab, in Pull's order (67 tabs): read the table's rows (Users: pending registrations left out); drop columns that do not travel between databases (password hash, role id, session counter, entry media type, option id) and write a portable stand-in instead (role name, username, display name, option category + value); entry tabs add one column per credit role and tag field; Character adds its tag columns
3. Overwrite the sheet tab: new rows written from the top, old rows left below them cleared
4. Log row: Backup Success, or Failed with the error

- Started from: Push All Data (Manual), the end of Fill All / Replace All (Auto), the nightly job on the box (Auto)
- Runs on the server to the end; leaving the page does not stop it
- A database table with no rows while its sheet tab has rows → refused; the whole Backup fails
- Failure part-way → tabs before it hold new data, tabs after it old data
- Sheet tabs no longer on the code's tab list stay in the sheet

## Pull All: Google Sheet → database, every tab

1. Refused while another Pull or a Backup runs
2. Pull every tab, in order (67 tabs): Users, the option tabs, Content Label, people, companies, characters, configs, groups, user ratings, Media, the 12 entry tabs, book units, game copies and choices, lists, orders, relations, plan-next, quotes, casting, memes, favourites, notes, Needs Work, Resources, Media Source, the five label link tabs, Seasonal
3. A tab Google will not return → noted, the run goes on
4. Any other tab error → the run stops; tabs pulled before it stay restored; that tab's rows rolled back
5. After all tabs: franchises still typed ACG (a retired type) retyped by the entries they hold; old remarks stashed during the Pull turned into Remark notes [rule → R1, R17]
6. Log row status, first rule that matches: crash → Failed; unread tabs → Failed; rows not restored → Failed; ambiguous credit names → Failed; otherwise Success

- Updates and inserts only (upsert): local rows the sheet lacks are never deleted (Clean Orphans does that)
- People / studios / publishers the Pull created: row still Success, each named in Details

## Pulling a single sheet tab

1. Unknown tab name → refused before anything starts
2. Refused while a Pull or a Backup runs
3. Label / account tab without admin.authz: skipped, yellow toast, no log row
4. Read the tab; unreadable → Failed; header row only → Success, 0 rows
5. Game, H-Game, Note rows sorted parent first (a DLC after its base game, a note after its parent note)
6. Per row: old (legacy) values translated; content rating unknown → unrestricted, named in the details; other values stored as they arrive, on their list or not (R8) [waits for its own review]; only the sheet's columns written (a blank cell clears the field); renamed headers read into their new columns; links to other records found by name or natural key, i.e. identifying fields other than the id (table); local row found by id, else natural key, else (row has no id) by EN or CN name → updated, or inserted when none found; credits and tags read from their columns, names found or created
7. Save the tab in one go; any failure rolls back every row of the tab, log row Failed
8. After-steps for the tab pulled: H-Comic: fields its region does not use cleared; gated types: content labels re-synced; Franchise pulled alone: retired ACG type split; label tags reconciled; stashed remarks turned into Remark notes [rule → R9, R1, R17]
9. Log row: Success with rows added and updated, also when rows were skipped

- An empty tab under its new name falls back to its old name (Novel, Novel Unit, Studio Relation, Watch Order …)
- Unknown header → reported as unresolved
- Ambiguous credit name → that link skipped, reported

| Sheet tab or cell | Local record found by | When not found |
|---|---|---|
| Users | Role by name | Row skipped, reported; an admin is never the owner; invalid mode pair keeps the local one |
| Content Label | Label key the code knows | Skipped, reported |
| User Media List, User Highlight Group Order | Username; entry by type + public id | Skipped, reported |
| Plan Next, Seasonal, Order Follow, Order Follow Skip, User Rating, User Book Unit Rating, Note Mark, User Favorite | Username; no username column → installation owner | Skipped, reported |
| Note, Meme, Quote | Author by username | Installation owner |
| Game Copy, Game Choice Mark | Always the installation owner | — |
| Media Relation | Both entries it links | Skipped, reported |
| Media Source option | Category + value | Skipped, not reported |
| Child row whose parent id comes from another database | Parent's natural key | Skipped, not reported |
| Resources | Checked first for rows that would make the save fail | Refused up front, reported |

- Rows for the entry's franchise cell, Anime's franchise cell, the franchise's collection and the series name: R1
- Installation owner (receives the owner-filed rows): the account flagged as owner, else the first active account that is not admin, guest or shared; none → owner-filed rows skipped and counted

## Calculate All: steps, in order

1. Post-processing: Anime, Anime Movie, TV Show, Cartoon, Manga, every entry; then previous-episode counts for every anime franchise [rule → R18]
2. Seed Sequel Relations (R15)
3. Sync: Anime, Anime Movie, TV Show, Cartoon, Manga, Book, Comic, H-Comic, Hentai, Gated labels, Size groups
4. Sync Cast
5. Sync Display Names
6. Check Cover Images: report only
7. Progress above total: report only
8. Values not on their list: report only
9. Book totals and unit rows: report only

- Each step its own log row under the Calculate All row; Details carry sequel counts, the no-owner line, cast and display-name counts, missing / unused cover counts
- Seeded sequels: toast and log report relations created, franchises given sequels, groups skipped for a tie
- Book sync, no installation owner: the count reported by name in the toast and the log
- Failed step: its uncommitted changes rolled back, row logged Failed, run stops; Calculate All logged Failed "\<step\>: \<error\>"
- Post-processing and Sync commit type by type, so a failure keeps the types already done
- Success toast: "Full calculation complete. Created N sequel relation(s) in M franchise(s); K group(s) skipped (tied season/part)." + the no-owner line
- Failure toast: "Error: An unexpected server error occurred."; the step only in the log
- Button spins; no other progress
- Can start while a Fill, Replace, Pull or Backup is running

## Check & Download Covers

- Check button
    1. Every stored file compared with what the database references: entry covers, person photos, characters, identities, publishers, studios; a casting's own photo counts as referenced
    2. File whose record exists but does not point at it → "not linked"
    3. File no record owns → "orphaned"
    4. Entry of any of the 12 types with a cover recorded but no file → "missing"
    5. Opens "Cover Image Check" with the three lists and "Checked N entries with a cover image record."
- Set All Cover Image Fields: every entry with an empty cover field whose image file exists → field set to that file; toast "Set N cover image fields."; entry covers only
- Delete All Orphaned Files: re-check, then delete every file no record owns; toast "Deleted N orphaned images."
- Download Selected / Download All
    1. Skip an entry whose file has appeared since the check
    2. Skip an uploaded cover (cannot be fetched again); counted
    3. Skip an entry with no source (table below); counted
    4. Clear the cover field and re-run the type's fill, which also fills any other blank field
    5. Save once at the end
    6. Toast "Downloaded X of Y missing cover images." + the two skip counts
- One entry's error fails the whole download; nothing saved; files already fetched stay on disk
- None of the four actions logs

| Type | Fetched from | Skipped when |
|---|---|---|
| Anime | Tenrai | airing type outside TV, Movie, ONA, OVA, Special |
| Anime Movie | Tenrai | never |
| Movie, TV Show, Cartoon | TMDB / OMDb | never |
| Manga | Tenrai | never |
| Book | Tenrai | no MAL link |
| Comic | Comic Vine | no Comic Vine id |
| Game | IGDB, then Steam | no IGDB id or Steam appid |
| H-Comic | Tenrai | no MAL id |
| Hentai | Tenrai | no MAL id |
| H-Game | DLsite, Steam, IGDB | none of the three |

## Clean Orphans: deleting local rows the sheet no longer has

- Scan
    1. Reads the sheet's Collection, Franchise, Series, Media and 12 entry tabs; any unreadable or empty tab aborts the whole scan with a message; nothing listed
    2. Local entry offered for deletion when no sheet row matches its id, its type + public id, or its display name (an empty name never matches)
    3. Per candidate: what deleting it removes (credits, tags, sources, labels, notes, memes, Needs Work, every person's list rows) and what it unlinks (quotes)
    4. Entry-type row (e.g. an anime row) with no shared Media row → reported as an anomaly, never offered
    5. Collection, franchise, series offered when no sheet row matches its id, public id, EN name or CN name; member count shown (members kept, unlinked) [rule → R4]
    6. Last successful Backup's time shown
- Page: nothing pre-ticked; "Select all older than the last Backup" skips rows created after it ("Created after the last Backup - probably yours, not garbage."); no Backup ever → selects nothing; none → "Nothing to clean. Every local row is still named in the sheet."
- Delete N selected
    1. Re-scan
    2. Delete entries, then series, then franchises, then collections
    3. Skip a row no longer a candidate or already gone
    4. Each recorded under deleted records, then deleted
    5. Saved together; logged "Clean Orphans" with counts per tab
    6. Page scans again
- Scan abort logs nothing

## Sync Cast and Sync Display Names (CN)

- Also on buttons of their own, outside Calculate All
- Toasts: "Cast synced: N character/identity field(s) and M cast field(s) filled."; "Display name set to CN on N character(s) and M identity(ies)."; failure → generic red toast
- Each run logged, as Sync Cast and Sync Display Names

## Remove Uncast Characters (on no cast)

1. Lists every character on no entry's cast: name, identity count, whether it has a portrait; all ticked; none → "Every character is cast on something."
2. Remove Selected: each re-checked; cast on something since, or already gone → skipped
3. Detach every image of the characters and their identities; delete downloaded files nobody else uses [rule → R10]
4. Delete the characters; identities go with them [rule → R4]
5. Toast "Removed N uncast characters." (+ "Skipped M no longer uncast or already gone."); log entry with the count

## Review Queue

- Each section loads when its button is pressed; nothing logged
- Entries With Remarks: every entry of the 12 types with a non-empty section remark, newest first, with the viewer's own list status
- Potential Duplicates: as Find Duplicates (below)
- Music To Track: anime whose song list or song carries the viewer's own music status Need, Pending or No Full Version; empty without the music-status feature
- Single-Entry Groups: franchises and series holding exactly one entry
    - "Reviewed - keep": records the current lone entry; the group stays hidden until that entry is replaced
    - Refused when the group no longer holds exactly one entry, or is gone

## Setting the current season

- Shows the stored value, or "Not Set" when none is stored or it cannot be loaded
- Pickers start at the season after today (Winter / Spring / Summer / Fall + year)
- Pressing Set
    1. Season and year both needed, else yellow toast "Please select a season and type a year."
    2. Saves the value (R6)
    3. Green toast "Current Season successfully updated!"
- Not logged
- The box shows the current season and two buttons
    - Next: sets the season after the stored one (WIN → SPR → SUM → FAL → WIN of the next year); none stored → the season after today's
    - Set manually: a pop-up with today's form (season + year pickers, Set)

## Game price checks

- Reads only the caller's own copies (the admin account holds none → always empty)
- Free Games With a List Price
    1. Lists Games and H-Games with a Free copy whose list price is not 0 in every region (blank counts as not 0), with storefronts and prices; all ticked; none → "Every free game's list price is already 0."
    2. Set Selected to 0: each re-checked; no longer qualifying → skipped; else US, JP, TW list prices set to 0
    3. Toast with the count (+ skipped); log entry "Zero Free Games' List Price" with the count
- Bought Copies Without a List Price: lists each Bought copy whose game's list price is blank or 0 in every region, with a link; read-only, not logged
- H-Game rows hidden from a viewer who cannot see H-Game, in the browser only

## Exchange rates

- Not logged
- Base rate: no input box

1. Browser checks: each filled box > 0, else "\<CODE\> needs a rate greater than zero."; at least one, else "Enter at least one rate."
2. Toast "Exchange rates updated."; any refusal → "Failed to save exchange rates"

## Entries and series without a franchise

- Lists every entry (all 12 types) and every series with no franchise; gated rows hidden from a viewer who cannot see them
- Each row links to its Modify page; the fix is a Modify save, which requires a franchise (R1)
- Read-only, not logged
- Counts also shown in Calculate All's report

## Franchises without a type

- Lists every franchise with no type; gated rows hidden from a viewer who cannot see them
- Each row links to its Modify page; the fix is a Modify save, which requires a type (R1)
- Read-only, not logged
- Count also shown in Calculate All's report

## Empty franchises and series

- Lists every franchise and series with no entries; gated rows hidden from a viewer who cannot see them
- Each row links to its Modify page; nothing deleted automatically
- Read-only, not logged
- Counts also shown in Calculate All's report

## Progress above total

- Lists every list row whose progress is above the total it displays (R7): person, media entry, count, total; gated rows hidden from a viewer who cannot see them
- Each row links to the media entry; nothing changed automatically
- Read-only, not logged
- Count also shown in Calculate All's report

## Book totals and unit rows

- Lists every book with more arc rows than its arc total, or whose arcs' chapter counts add up to more than its chapter total (R7): book, total, row count or chapter sum; fewer rows than the total not listed; gated rows hidden from a viewer who cannot see them
- Each row links to the book; nothing changed automatically
- Read-only, not logged
- Count also shown in Calculate All's report

## Values not on their list

- Lists every fixed-choice value not on its list (R8): media entry or record, field, value, the list it belongs to (fixed in code); tags left out; gated rows hidden from a viewer who cannot see them
- Each row links to the media entry or record; nothing changed automatically
- Read-only, not logged
- Count also shown in Calculate All's report

## Find Duplicates

- Read-only, not logged: two records flagged when they are duplicates by the key (R2); A = B and B = C → one group A, B, C; gated rows hidden from a viewer who cannot see them
- Also checks entries and series without a franchise, collections, characters (R2)
- Never checks: untyped franchises

## Which runs are refused while another runs

| Started | While running | Result |
|---|---|---|
| Backup | Backup | Refused: "A backup is already running. Its result will appear in the Data Control log." |
| Backup | Pull | Refused: "A pull is running. Back up once it has finished." |
| Pull | Pull | Refused: "A pull is already running. Its result will appear in the Data Control log." |
| Pull | Backup | Refused: "A backup is running. Pull once it has finished." |
| Fill or Replace | Fill or Replace on the same page | Refused: "A pipeline is already running. Please stop it first." |
| Fill, Replace, Calculate, Clean Orphans | Anything, from another tab or account | Runs |

- Backup / Pull refused → yellow toast, nothing written, no log row; the lock spans every browser and the nightly job; two started at the same moment → both refused
- The Backup ending Fill All / Replace All holds the same Backup lock
- Calculate & Fix buttons disable only themselves while their own request runs

## Fill and Replace boxes: type lists and messages

- Fill box's type list: Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Comic, Game, Studio, Person (MAL), Person (TMDB), Character, H-Comic, H-Game, Hentai
- Replace box's type list: Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Game, H-Comic, H-Game, Hentai
- Status line "[n/total] Processing: \<entry\>", restarting per type under Fill All / Replace All
- Type done: status line "\<Type\> complete." with counts of entries failed and skipped for a rate limit; green toast "Pipeline streaming completed."; log reloads
- Fill All / Replace All done: "Fill All and Backup completed." / "Replace All and Backup completed.", plus "N entries failed; their names are in the log."
- Fill / Replace crash: red status line "Error: …", no toast, no log reload
- Replace with no linked entries: Success row with 0 rows; the page stays on "Initiating connection…"

## Force Stop and leaving the page

1. While a Fill or Replace runs, a Force Stop button takes the place of the box's buttons
2. Pressed → the page drops its connection to the run
3. The server notices before the next entry or step; the entry being fetched finishes first
4. Entries already committed stay; the entry in flight rolled back
5. The type's row logged Aborted; under Fill All / Replace All the run row too, and no Backup
6. Status "Pipeline stopped forcefully.", no toast

- Leaving or reloading /system stops a running Fill or Replace the same way
- Backup and Pull have no stop; they run on after the page is left

## Pull and Push boxes: tab lists and messages

- Pull All button, and a one-tab picker of 20 tabs: Anime, Anime Movie, Movies, TV Shows, Cartoons, Manga, Book, Comic, Collection, Franchise, Series, Order List, Order Item, Media Relation, Quote, Meme, Note, System Options, System Configs, Seasonal
- Game, people, studios, characters, accounts and the other tabs: pulled from the page only by Pull All
- While a Pull runs: button spins and counts tabs (n / 67); both Pull buttons disabled
- Push All Data = Backup, logged with trigger Manual; button counts tabs (n / 67)

| Outcome | Pull message | Push message |
|---|---|---|
| Done | Green "Pull complete." | Green "All tabs backed up to Google Sheets" |
| Done, rows not restored or ambiguous names | Green "Pull complete."; Pull All row Failed, one-tab row Success | — |
| Done, label / account tabs skipped | Green; skip in Details only | — |
| Tab Google would not serve | Red "Pull failed: Full Pull Pipeline incomplete. Tabs not pulled: …" | — |
| Other error | Red "Pull failed: Pull failed on tab \<Tab\>: …" | Red "Backup failed: …" |
| Refused | Yellow, the refusal | Yellow, the refusal |
| Connection lost | Yellow "Lost contact with the pull. It keeps running on the server; …" | Yellow "Lost contact with the backup. …" |

## Data Control log: run history on the Control Center

- One row per run, newest first, ten per page; a run's operations (each type under Fill All, each tab under Pull All, each Calculate step) counted beside Details, not listed as rows
- Fetches the newest 50 runs; footer "Total Logs: N" counts those
- Columns: action, sub-action, trigger (Manual from a button; Auto from the nightly backup or the Backup ending Fill All / Replace All), time, status
- Status: Success; Partial (hover counts failed); Aborted; anything else reads Failed, error as hover text
- Details: every operation in order with trigger, time, duration, status, error and stored details (failed entries and reasons, warnings, created entities, skipped tabs, unresolved references)
- x on a row: deletes it and its operations, no confirm
- Clear Old: asks to confirm, keeps the ten newest runs
- Reloads after each run started from this page, and on the refresh icon
- Never logged: Autofill, Approve / Decline, Current Season, Cover Image Check and its actions, Find Duplicates, With Remarks, the list-only checks, announcements, exchange rates

## Data History page: recent changes and deletes

- Four tables of the 15 newest: Modified Franchise, Added Franchise, Modified Anime, Added Entry (series, anime, book, comic only)
- Read through the ordinary entry lists, so they follow the viewer's role and mode; the admin account (no permission to read the catalogue) sees them empty
- Recently Deleted Records: records removed by Delete and Clean Orphans (decided, R4: groups, media entries and entities only), eight per page, newest 50 fetched
- x on a record: deletes it, no confirm; Clear Old: confirm, keeps the 5 newest

## Where the repository docs disagree with the code

- external-sources README says "timeout 15 s on every call"; AniList uses 20 s
- DLsite page says the id is "six or eight digits"; the code accepts 6–8
- IGDB_PAUSE setting defined in the code, used nowhere
- data-actions, Fill All, says "sub-pipelines write no rows of their own"; each type logs a row, linked under the run
- data-actions: its list of Replace after-steps stops at Book; Game, H-Comic, Hentai, H-Game missing
- data-actions says a Quote row with no id is matched by media type + entry id + text; the code matches entry + text
- data-actions, Clean Orphans, says "fifteen tabs"; there are 16
- admin-pages: its "Stop" button is Force Stop; its tab counter "12/60" is n / 67

## Found while checking

1. **After-sync error reported as an Autofill failure**: fetched values are already saved, yet the answer is an error — rec: report it as a warning naming the sync
2. **Movie, TV Show, Cartoon Fill select entries with no IMDb id**: queued, fetch nothing, every run — rec: require the id, as every other type (decided in A3–A4)
3. **Entries skipped for a rate limit not logged**: Comic, Game, H-Game rest named only in the status line (overwritten by the next type under Fill All); row Success — rec: Partial row with the left-over count in Details
4. **Autofill and runs wait out rate limits instead of skipping**: Game / H-Game Autofill waits for the Steam window (up to 5 min); OMDb waits up to 24 h, holding a run — rec: skip with a warning, as Comic does (decided in A8, A3–A4)
5. **Backup columns Pull never reads back**: Game credits and tags among them, since its tab parser leaves them out — rec: read every column Backup writes; one round-trip test over every tab (decided in A13)
6. **One empty table stops every Backup**: deleting the last entry of a type fails each Backup until the sheet tab is cleared by hand — rec: skip that tab with a warning; refuse only an empty Media table (decided in A13)
7. **Backup not atomic, retired tabs kept**: a failure leaves a half-new sheet that Pull will read; old tabs linger — rec: completion marker Pull checks; Backup removes tabs not on the list (decided in A13)
8. **Pull reports green when rows did not restore**: Pull All row Failed but screen "Pull complete."; one tab logs Success even with skipped rows — rec: yellow "completed with warnings" and a Partial row, both paths (decided in A13)
9. **Pull drops rows without telling anyone**: unknown franchise, series, Media Source option or foreign id → row dropped silently — rec: counted and named as warnings (decided in A13)
10. **One-tab Pull of a label / account tab without admin.authz writes no log row** — rec: log it Skipped, as Pull All names it
11. **Calculate failure keeps half a step**: Post-processing and Sync commit type by type — rec: one transaction per step
12. **Calculate not guarded** against a running Fill, Replace, Pull or Backup — rec: the same "already running" refusal (409) Backup and Pull use
13. **Calculate All failure toast generic** — rec: name the step and its error, as the log
14. **Cover check type badge always "?"**: the page reads a field the check does not send — rec: show the type sent
15. **Set All Cover Image Fields ignores people, characters, identities, publishers, studios**: they stay "not linked" every check — rec: record their files too
16. **Delete All Orphaned Files: no confirm** — rec: confirm with the count, as Delete old logs
17. **One cover failure fails the whole download** and saves nothing — rec: report the entry, keep going, save the rest (decided in A: failures reported)
18. **Book cover download needs a MAL link**: an Open Library book is skipped though Fill fetches it there — rec: Open Library when there is no MAL link, as Fill
19. **Cover actions not logged** — rec: a log row each, as Calculate's steps
20. **Clean aborts on an empty entry tab**: a type with no entries blocks the whole scan — rec: abort only when the sheet tab is empty and the local table is not
21. **Clean preview leaves out what also goes**: relations, order steps, plan rows, copies, ratings, book units; the cover file stays on disk — rec: count every cascade; delete the cover file, as entry delete (R4)
22. **Clean delete: no confirm; spared rows not shown** — rec: confirm with the count; list rows the re-scan spared and why
23. **Remove Uncast deletes the character's uncast identities without listing them**: list shows only the identity count — rec: list identity names in the dialog
24. **Price checks need manage.pipelines but read the caller's copies**: the admin account always sees nothing; a member with copies cannot run them — rec: move both to the member's own Statistics game spend page
25. **H-Game price rows hidden in the browser only** — rec: filter on the server by the viewer's types
26. **Exchange-rate refusal reason dropped** — rec: show the server's message
27. **Find Duplicates misses untyped franchises** (entries, series without a franchise, collections, characters decided: R2) — rec: compare an untyped franchise by name against every franchise
28. **No server lock on Fill, Replace, Calculate, Clean Orphans**: a second tab or account runs them at once, or during a Pull; Clean Orphans can scan a sheet a Backup is half-way through — rec: one pipeline lock for Fill / Replace / Calculate, refused with a yellow toast as Backup and Pull are; Clean Orphans refused while a Backup or Pull runs
29. **Replace with nothing to replace leaves the page hanging**: "Initiating connection…", no toast, no log reload — rec: treat it as a finished run
30. **A toast per type under Fill All / Replace All**: about fifteen green toasts in one Fill All — rec: one toast at the end of the run
31. **Fill / Replace crash, or failed Backup ending Fill All / Replace All: no toast, no log reload** — rec: red toast and reload, as Pull
32. **Data Control log counts only 50**: footer "Total Logs" reads as all — rec: page from the server and show the real total
33. **Deletes without confirm**: x on a log row or a deleted record — rec: confirm, as Clear Old
34. **Data History partial and viewer-scoped**: Movie, TV Show, Cartoon, Manga, Game, gated types and entities never appear; the admin sees it empty — rec: one server list of recent adds and edits across every type, not filtered by mode
35. **Docs out of date** (Where the repository docs disagree with the code, above) — rec: fix with the next change to each page

Corrected from the inventory: a source failure now fails the entry in Fill / Replace and is a yellow warning on Autofill; AniDB and E-Hentai removed (#579), so Hentai and H-Comic fill from MAL alone; Book Replace and Autofill use Open Library when there is no MAL link; Comic's spent budget is a warning, not a refusal; an after-sync error is not rolled back; the installation owner falls back to the first active member account; Fill Comic's row is logged (only the budget-skipped entries are not); a failed Calculate step keeps the types it already committed; the cover download skips H-Comic and Hentai without a MAL id (E-Hentai and AniDB are gone); Sync Cast and Sync Display Names log on success and failure; the Sync Cast doc items already match the code
