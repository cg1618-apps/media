# P4. Reading pages

## Pages

| Page | Holds |
|---|---|
| [P4. Media entry, group and entity pages](P4-reading-pages/entries-and-groups.md) | the detail page, hubs, entity pages, orders |

## Home and search

### Dashboard (home page): what each viewer sees

- Which dashboard to draw decided only once the session has loaded
- Admin account: its own page
    - Overview: open requests, waiting registrations (always drawn); five latest pipeline runs, linking to /system
    - Announcements board; add / edit / delete for announcement managers
- Everyone else
    - Announcements: only while one is posted
    - Weekly Schedule: Broadcast Schedule (anime by broadcast day and time, Sunday first, today highlighted; collapsed by default); My Schedule (members; anime by my watch day)
        - Broadcast Schedule holds: airing anime, any season; current-season anime not yet aired
        - My Schedule holds: airing anime, any season and watching status; current-season anime not yet aired with Watch When Airs or Plan to Watch
        - No broadcast day / my watch day → not shown, aired or not; My Schedule never falls back to the broadcast day
        - Finished Airing, Canceled → not shown
    - Guest, shared account: Libraries links (the same rows as the nav)
    - Shared account: Recently added; newest visible entries per type (anime two rows, others one)
    - Editor: Summary line (registrations waiting; open requests, linking to Inbox); nothing drawn when both are zero
    - Members: Coming Next, Followed orders, Pinged, Watching, Reading, Playing
    - Headings: title alone, no description; amounts only on My Schedule, Broadcast Schedule, Coming Next and Followed orders
- Coming Next
    - Two blocks: This season · not yet out; Next season; each split into Watch when airs / released and Planned to; grouped by type; by release date
    - Not out yet: the type's own status (Not Yet Aired, Not Released, Unreleased); no status → primary release date after today
    - Year-only date: no season → left out; reading types and gated types never shown
- Followed orders: one row per followed order; done / total; steps in progress; step up next (following an order → [Orders](P4-reading-pages/entries-and-groups.md#orders-reading-and-following))
- Pinged: every pinned entry, any status; grouped Watching / Reading / Playing
- Watching / Reading / Playing: entries whose viewer status is Active, Passive or Paused (games also Anytime); sorted by my rating S..F, then unrated

### Dashboard: type filter, view, progress stepper

- Type filter
    1. Every section shows only that type
    2. Divisions that cannot hold the type are not drawn (Game → Pinged and Playing)
    3. Clicking the active type again → All
    4. Every click, All included, scrolls to Pinged, empty or not
- Cards / List view: one setting for the whole dashboard, this browser only; list view has no progress stepper
- Progress stepper on a card (−, typed value, +)
    1. − / + to the next whole number, stopping at the total; typed value saves on blur or Enter; Escape reverts
    2. Above the total → refused on the card ("Cannot exceed total …")
    3. Saved to the viewer's own list row (episodes, chapters, volumes / arcs, issues)
    4. Count reaches the total → server finishes the row [rule → R12]
    5. Failure → old value restored ("Network error. Progress reverted.")
    - Anime: cumulative count (previous episodes + watched) recomputed on screen
    - Film card: no stepper; Paused at and runtime in hours and minutes
    - Game card: franchise line without the hours estimate
    - Card chip row led by the type
    - Viewers without a personal list: read-only counter

### Search page: what it finds, in what order

1. Query and every name field lower-cased, spaces and punctuation removed ("re zero" finds "Re:Zero"); % removed from the query, _ kept
2. Substring match on every name field of every searchable type; whole-title matches first, then name order (seasons newest first)
3. A matching franchise also brings its anime
4. Cut to what the viewer may see: a media type the role lacks, a gated type the mode hides, studios / publishers / people / characters the viewer has no permission to view → left out entirely (no empty section, count or tab)
5. Collections, franchises, series always returned; seasons are the viewer's own rows (none for a guest)
6. Three tabs: Media, People & companies, Characters; characters only when searching all types (scope "all") and only for viewers who may see characters
7. Opens on the tab in the address when it has results, else the first non-empty tab

- Empty query → nothing ("No search term yet")
- Unknown scope (the media type searched, or "all") → refused; a scope typed into the address for a hidden type → nothing

## Libraries

### Library pages: search, sort, filters

- One library per media type, three group libraries (collection, franchise, series), four entity libraries (studio, publisher, person, character); filtering in the browser over loaded rows; nothing remembered on leaving
- Search, sort, filter
    1. Search: every name field, franchise / series names, release date and season (anime also "SPR2024" / "Spring2024"), genres, studio, label
    2. Filters: any ticked chip within one filter matches (OR); every filter must match (AND)
    3. Sort; direction button reverses it, tie-breaks included; changing sort resets direction
    - Seasonal filter "SPR 2024" → season SPR and JP release date in 2024
    - My Rating ties: the type's public score (MAL, IMDb, Metacritic), then title; Comic and the gated types straight to title
    - Status chip groups: Might (incl. no status), Planned, Watching / Reading, Stopped (Paused, Temp Dropped), Completed (incl. Completed (解說)), Dropped (incl. Won't …)
    - Advanced filters: genres, labels, exclusive source, runtime range, HowLongToBeat hours range, ownership; My Rating with an Unrated chip
- Viewer without a personal list (guest, shared account): every personal filter, sort and column removed (status, my rating, usefulness, progress, plan flags, ownership); a default sort that was removed → first remaining sort

### Library pages: status button and plan-flag column

- Status button on a card or row (members)
    1. Viewer's status one step along the type's cycle (+, …, ~, ✓, ✕)
    2. Leaving Completed or Completed (解說) → every finished count of the type reset to 0
    3. Saved to the viewer's own row; toast with the new status
    - Status from a select, the tracker or Modify: counts left alone
- Plan-flag column tick (Watch / Read / Play Next, To Rewatch / Reread / Replay; members): sets or clears the viewer's own entry-level mark

### Group libraries (collection, franchise, series)

- Collection: search and sort (title; my rating, expectation for members); cover from a member franchise's media entries of every type the viewer may see, in type order
- Franchise: franchise type (Other = none), Relation (has related franchises the viewer may see), Progress for members (any completed, any started; Paused / Dropped count as started)
- Series: media types held, Relation
- Sort ties broken by: expectation → my rating → title, or my rating → expectation → title

### Entity libraries (studio, publisher, person, character)

- Opens with no filter ticked; still hides a record credited only on restricted types; a record credited on nothing is listed
- Filters: entry type (Restricted parent chip), country, kind (publisher), person type, gender, role / appearance / trait / card kind / identities (character), content rating (only in modes serving more than Normal), relation, my rating (members)
- Seiyuu = a person with the 聲優 chip; /library/seiyuu opens the person library
- Character card followed by one dashed card per identity; an identity filters by its own gender, its character's tags, rating, role, entry types

## Seasons and releases

### Seasonal pages

- With a list (members)
    - Current Season: Completed / Watching / Planned / Might Watch / Dropped; rating distribution
    - Next Season: Watch When Airs / Plan to Watch / Might Watch / Other
    - All Seasons: year × WIN / SPR / SUM / FAL, each linking its season
    - Season page: prev / next, rating distribution, same status sections; cards with the MAL score
- Without a list: each season's visible anime in one grid, best MAL first, with counts; no rating
- Seasonal Rating (members)
    1. Finds the viewer's row for that season
    2. Saves the rating
    - (where the row comes from → R6)
- Episode stepper on a card: same rules as the dashboard's progress stepper
- Editors on a season page
    - Autofill & update (fetches from external sources): after a confirm, «Single replace: Anime» for each anime with a MAL link, one at a time; then reload; toast counts clean, with warnings (named), failed (named)
    - Mark finished airing (n): after a confirm, Finished Airing on every anime still Airing or Not Yet Aired; then reload
- No current season set → editors see a hint to set it in Control Center [P3]

### Future Releases page and its release button (bolt)

- Tabs: Anime, Anime Movies, Movies, TV Shows, Cartoons, Games, Books, Manga; a type the viewer cannot read shows nothing
    - Anime: Not Yet Aired from the current season on, grouped by season / year / TBD; TV Shows also Airing
    - Movies: unreleased as R6 reads it (Not Released; no status and the main date, TW else USA, after today); by that date; undated Not Released under TBD
    - Games: Unreleased (not Early Access, not Cancelled), by year, TBD last
    - Books, Manga: by date; a partial date stays upcoming to the end of its period; books also list upcoming units
    - With a personal list: anime and anime movies grouped by the viewer's status, then by franchise expectation, with a Planned chip; without one: sorted by release date, undated last
- Status on the card (members): the viewer's own
- Release button (bolt; editors)
    1. Same flow as the detail page's release-status button: missing release details asked first, then Airing (Anime, TV Show, Cartoon; anime with airing type Movie → Finished Airing) or Released (Anime Movie, Movie, Game)
    2. The editor's own status: Watch When Airs / Released → Active Watching; Play When Released → Active Playing; Plan to Watch → prompt (Active, Passive, No change); any other status stays

## Planning and statistics

### Plan page (/plan)

| Type | Do next tab grouped by |
|---|---|
| Anime | 12 EP, 24 EP, 30+ EP (TV, ONA with 6+ episodes; a TV anime with no episode total under 12 EP; size → R12); Movie; Other, below Movie (OVA, Special, ONA under 6 episodes, none; a row with no size) |
| Anime Movie | one list |
| Movie | size group |
| TV Show | size group |
| Cartoon | size group |
| Manga | serialization status (完結, 連載中, 腰斬, 停更; else 其他) |
| Book | book type (網路小說, 輕小說, 小說, 短篇集, 指南/設定集; else 其他) |
| Comic | entry: own issue total; series row: its size group |
| Game | the plan row's platform group (PC, Console, Handheld Console, Switch) |
| H-Comic | one list |
| Hentai | one list |
| H-Game | the plan row's platform group |

- Do next: rows within a group sorted by expectation (Highest, High, Medium, Low, unknown last); empty groups keep their heading; leftovers under Ungrouped; a franchise's cover from its media entries of every type the viewer may see
- To redo tab: Redo marks by type, in sections Franchises → Series → Entries
- Future releases section (Anime, Anime Movie, Movie, TV Show, Cartoon only), grouped by year, TBD last
    - Do when released filter: status Watch When Airs / Watch When Released
    - Plan to do filter: status Plan to Watch on a title Not Yet Aired / Not Released; anime of a season before the current one left out

### Random Picker and Picker Defaults

- Modes: Franchise, then one per visible type (Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Comic, Game, H-Comic, H-Game, Hentai)
- Open a mode
    1. Load its saved defaults; none or unreadable → every filter empty
    2. Drop saved filters the layout no longer has; for a shared account, every personal filter
- Pick
    1. Filter the pool (OR within a filter, AND across)
    2. Weighted (members, not Franchise): status group in fixed proportions (In Progress, Planned, Might, Completed, Stopped 0.3, Dropped 0.1; Watch / Play When … count as Might), then one entry within that group, weighted by my rating, plan marks (entry, series or franchise), release decade, and serialization status on Manga, Book, H-Comic; unknown values weigh 1
    3. Otherwise every entry equally likely
    4. Pick shown with its chance; Pick again never repeats the entry on screen while another remains
- Clear all: every filter and the pick; Reset to Default: saved filters and weighting
- Status on the picked card (members): the viewer's own, shown at once
- Shared account: same modes and filters minus personal ones; always equal chances
- Picker Defaults (editors): per mode, Save the chips that are on plus Weighted; Reset to none deletes them; leaving with unsaved changes asks first; unknown mode or a gated type the session cannot see → refused

### Statistics and Completions pages

- Catalogue sections (everyone who opens it): entries and franchises per type; anime by season (Show all); catalogue rating distributions (MAL, IMDb, AniList, Metacritic) with a type selector
- With a list
    - Favourite Media 3×3 grids; Favourite Entity grids (only with the permission to view both studio and person pages)
    - My rating distributions per type; Novel = only 輕小說, 小說, 網路小說, 短篇集 books; Comic, H-Comic, Hentai per entry, others per franchise
    - Game spend: Owned (copies with a price paid), Bought, Should spend (bought copies at the list price in the copy's currency, else US, JP, TW); converted figures only with exchange rates entered [D1]; Value = cost per hour, excluding titles without hours, a convertible price or a list price
    - No rates stored, or unreadable: per-currency subtotals, no converted total
- Completions (members): All plus one tab per visible type; newest first; ten per page; an entry counts when it has a completed status and a finish date

## Requests, Needs Work, announcements

### Reporting a problem, and handling requests

- Report a problem (members, editors, shared account; at the end of every entry, hub and entity breadcrumb) or New request on My requests (what is checked and stored → R18; limits → Access)
- My requests: own, newest first, with the handler's response
- Inbox (editor, admin account)
    - Filter: Open (default), Done, Declined, All
    - Done / Decline: confirm, optional response; records who and when
    - Reopen: back to open; handler cleared; author can edit again [rule → R18]
    - Delete: confirm; hard delete; only a log line remains [rule → R4]
- Target shown by its current name, or the copied name + "(deleted)" once gone

### Needs Work (待補充) marks

- Editor, admin account
- Badge on any entry or hub page (red with its note when marked; dashed + 待補充 when not)
    1. Popover: a common note chip or a typed note (stored as typed; never added to the common list) [rule → R18]
    2. Save → R18
- Needs Work page: only records the session may see; one section per common note (option order), then Other (custom notes), then No note
    - Edit note moves the row between sections; Clear removes the mark after a confirm (twice is harmless)

### Announcements (Announcements & Notes page)

- Announcement managers (editor, admin account); same board and editor as the dashboard
- Add, or Save while editing
    1. Title and note both filled, else yellow toast "Fill in both the title and the note."
    2. (server checks → R18)
    3. Green toast "Announcement added" / "Announcement saved"; every page showing announcements refreshes
- Delete: button turns into "Confirm delete"; second press deletes; moving away disarms it

## Other pages

### Quotes and Memes pages

- Accounts with the quotes-and-memes switch only
- Browse: grouped under a card for the record each belongs to ("Unlinked / deleted owner" when gone); quotes by media type (gated types only when visible), general, favourites, needs review (editors), search; memes by owner type, favourites, search; hidden quotes left out before paging, so every page is full; a meme's linked quote (speaker, translation) left out when the quote's media entry is hidden
- Copy text / image: everyone with the switch
- Favourite star (favourites switch): starring twice is harmless; item must be visible [rule → R17]
- Add, edit, delete (editors; on the pages and in an entry's Quotes / Memes sections) (what is stored → R17; what a delete keeps → R4)

### Resources page

- Editor and admin account only, reading included
- Item body: plain text as typed; only http(s) URLs become links (new tab, noopener noreferrer); a `javascript:` URL stays text
- Item editor grows with its text up to a maximum height; drag-resizable; a dragged height is kept

### External APIs, Business Logic and Guide pages

- External APIs: under the Note tab, not linked from /system
- External APIs: read-only: which service writes which field, fill-only or overwrite, which types have Fill / Replace / Fill All
- Business Logic: under the Note tab, manage.pipelines; read-only; concise: the steps of post-processing, Sync, Calculate All and each Data Control action (D1–D7), no detail
- Guide page: shows an Under Development card
