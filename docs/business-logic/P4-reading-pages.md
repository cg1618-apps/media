# P4. Reading pages

## Dashboard (home page): what each viewer sees

- Which dashboard to draw decided only once the session has loaded
- Admin account: its own page
    - Overview: open requests, waiting registrations (always drawn); five latest pipeline runs, linking to /system
    - Announcements board; add / edit / delete for announcement managers
- Everyone else
    - Announcements: only while one is posted
    - Weekly Schedule: Broadcast Schedule (anime by broadcast day and time, Sunday first, today highlighted; collapsed by default); My Schedule (members; airing anime by my watch day)
    - Guest, shared account: Libraries links (the same rows as the nav)
    - Shared account: Recently added; newest visible entries per type (anime two rows, others one)
    - Editor: Summary line (registrations waiting; open requests, linking to Inbox); nothing drawn when both are zero
    - Members: Coming Next, Followed orders, Pinged, Watching, Reading, Playing
- Coming Next
    - Two blocks: This season · not yet out; Next season; each split into Watch when airs / released and Planned to; grouped by type; by release date
    - Not out yet: the type's own status (Not Yet Aired, Not Released, Unreleased); no status → primary release date after today [FB]
    - Year-only date: no season → left out; reading types and gated types never shown
- Followed orders: one row per followed order; done / total; steps in progress; step up next (following an order → below, Orders)
- Pinged: every pinned entry, any status; grouped Watching / Reading / Playing
- Watching / Reading / Playing: entries whose viewer status is Active, Passive or Paused (games also Anytime); sorted by my rating S..F, then unrated

## Dashboard: type filter, view, progress stepper

- Type filter
    1. Every section shows only that type
    2. Divisions that cannot hold the type are not drawn (Game → only Playing)
    3. Clicking the active type again → All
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

## Search page: what it finds, in what order

1. Query and every name field lower-cased, spaces and punctuation removed ("re zero" finds "Re:Zero"); % removed from the query, _ kept
2. Substring match on every name field of every searchable type; whole-title matches first, then name order (seasons newest first)
3. A matching franchise also brings its anime
4. Cut to what the viewer may see: a media type the role lacks, a gated type the mode hides, studios / publishers / people / characters the viewer has no permission to view → left out entirely (no empty section, count or tab)
5. Collections, franchises, series always returned; seasons are the viewer's own rows (none for a guest)
6. Three tabs: Media, People & companies, Characters; characters only when searching all types (scope "all") and only for viewers who may see characters
7. Opens on the tab in the address when it has results, else the first non-empty tab

- Empty query → nothing ("No search term yet")
- Unknown scope (the media type searched, or "all") → refused; a scope typed into the address for a hidden type → nothing

## Library pages: search, sort, filters

- One library per media type, three group libraries (collection, franchise, series), four entity libraries (studio, publisher, person, character); filtering in the browser over loaded rows; nothing remembered on leaving
- Search, sort, filter
    1. Search: every name field, franchise / series names, release date and season (anime also "SPR2024" / "Spring2024"), genres, studio, label
    2. Filters: any ticked chip within one filter matches (OR); every filter must match (AND)
    3. Sort; direction button reverses it, tie-breaks included; changing sort resets direction
    - Seasonal filter "SPR 2024" → season SPR and JP release date in 2024
    - My Rating ties: the type's public score (MAL, IMDb, Metacritic), then title; Comic and the gated types straight to title
    - Status chip groups: Might (incl. no status), Planned, Watching / Reading, Stopped (Paused, Temp Dropped), Completed (incl. Completed (解說)), Dropped (incl. Won't …)
    - Advanced filters: genres, labels, exclusive source, runtime range, HowLongToBeat hours range, ownership; My Rating with an Unrated chip
- Viewer without a personal list (guest, shared account): every personal filter, sort and column removed (status, my rating, usefulness, progress, plan flags, ownership); a default sort that was removed → first remaining sort [FB]

## Library pages: status button and plan-flag column

- Status button on a card or row (members)
    1. Viewer's status one step along the type's cycle (+, …, ~, ✓, ✕)
    2. Leaving Completed or Completed (解說) → every finished count of the type reset to 0
    3. Saved to the viewer's own row; toast with the new status
    - Status from a select, the tracker or Modify: counts left alone
- Plan-flag column tick (Watch / Read / Play Next, To Rewatch / Reread / Replay; members): sets or clears the viewer's own entry-level mark

## Group libraries (collection, franchise, series)

- Collection: search and sort (title; my rating, expectation for members); cover from a member franchise's entries, never a game or gated entry
- Franchise: franchise type (Other = none), Relation (has related franchises the viewer may see), Progress for members (any completed, any started; Paused / Dropped count as started)
- Series: media types held, Relation
- Sort ties broken by: expectation → my rating → title, or my rating → expectation → title

## Entity libraries (studio, publisher, person, character)

- Opens with no filter ticked; still hides a record credited only on restricted types; a record credited on nothing is listed
- Filters: entry type (Restricted parent chip), country, kind (publisher), person type, gender, role / appearance / trait / card kind / identities (character), content rating (only in modes serving more than Normal), relation, my rating (members)
- Seiyuu = a person with the 聲優 chip; /library/seiyuu opens the person library
- Character card followed by one dashed card per identity; an identity filters by its own gender, its character's tags, rating, role, entry types

## Entry detail page: header and cards

- Hidden or unknown entry → not found
- Header: title (CN → EN → Roman), subtitle, the entry's own content labels (never its franchise's), franchise / series links, scores (MAL, AniList on Anime, Anime Movie, Manga, Book; IMDb on Movie, TV Show, Cartoon) [rule → R5]
- Followed order panel (members, all twelve types): each followed order through this entry; Next, Coming up, Skip per step; an unreleased next step flagged, with the next released one shown; skipped steps hidden (following an order → below, Orders)
- Information, Genres, Production cards per type; studio / publisher links only with the permission to view that kind of page, else plain text
    - Publisher heading follows the type's credit label (台灣代理商, 台灣出版社, 發行商, 出版商)
- H-Comic JP: Animation Status shown with Derived from links (derivation → R9)
- System Info card with the system id (editors)

## Entry detail page: personal tracker card

- Shown to accounts with a personal list (member, editor); never guest, shared or admin
- Guest or nobody signed in: personal fields show empty, not the default status
- Status, progress, rating, Paused at, Pin, usefulness: saved on change to the viewer's row; finishing by count toasts "Marked as Completed!"
- Plan flags: viewer's own; tick adds, untick removes
- Game, H-Game with Play Next ticked: Platform group select (PC, Console, Handheld Console, Switch)
- Book: tracker shows each reader: TW volumes, original volumes, arc + chapter, chapters
- Failure: "Update failed", entry reloaded

## Entry detail page: editor buttons

- Edit → opens Modify
- Autofill & update → runs the type's single-entry Replace (fetches from external sources), then reloads (sources: tab A)
    - A source's warnings shown in a yellow toast, naming the source; the entry still saved
- Game completion fields (Game: Completion Level, All Endings, All Collected, All Achievements; H-Game: Completion Level, All Endings, All CG): editors pick each from a select, saved one field at a time; other signed-in viewers see read-only chips; logged out sees nothing
- Book units: editors add, remove, reorder by drag, Save; everyone else sees a plain list

## Entry detail page: release-status button

- One, for the next step; absent when there is no next step
    1. Any step but the finishing one, with release details missing → dialog for each missing date (+ broadcast day / time, my watch day on a non-movie anime); all optional; Cancel writes nothing
    2. Work gets the new release status (+ details entered)
    3. Viewer's status: Mark airing turns Watch When Airs into Active Watching; a film's Mark released turns Watch When Released into Active Watching; nothing else moves; viewer with no personal list → no move and no watch day

| Type | Release status before → button → after |
|---|---|
| Anime, TV Show, Cartoon | Not Yet Aired → Mark airing → Airing; Airing → Mark finished airing → Finished Airing |
| Anime, Cartoon with airing type Movie | Not Yet Aired → Mark released → Finished Airing |
| Anime Movie, Movie | Not Released → Mark released → Released |
| Manga, Book | 未出 → Mark serializing → 連載中; 連載中 (also 不穩定, 有生之年) → Mark finished serializing → 完結 |
| Comic | 連載中 → Mark finished serializing → 完結 |
| Game | Unreleased, Early Access → Mark released → Released |
| H-Comic | 連載中 → Mark finished serializing → 完結 |
| H-Game | Unreleased, Early Access → Mark released → Released |
| Hentai | Same as TV Show |

- No button when the release status is: empty, Canceled / Cancelled, 停更, 腰斬, a game's Ongoing

## Entry detail page: Mark completed button

- Editors only; hidden while the viewer's status is Completed / Completed (解說)
- Paused at cleared; completed date set [rule → R12]; editor with no personal list → only the work changes
- A member finishes by choosing Completed in the status select

| Type | Work's release status set to | Pressing editor's own list row set to |
|---|---|---|
| Anime, TV Show, Cartoon | Finished Airing (even while airing) | Completed; episodes = total when known |
| Anime Movie, Movie | Released | Completed |
| Manga | 完結 (finished) unless 腰斬 (axed) | Completed; chapters, volumes = totals when known; page in current volume = 0 |
| Book | 完結 (finished), even over 腰斬 (axed); volume, arc and chapter totals left as typed (R7) | Completed; volumes = the volume total the row displays (VOL TW → TW total, VOL JP / KR → original total); arc rows → every arc closed, chapters read = their chapter counts' sum (the reader's position); no arc rows → chapters = chapter total when known |
| Comic | 完結 (finished), even over 腰斬 (axed) | Completed; issues = larger of total and the row's own |
| Game | Unchanged | Completed |
| H-Comic | 完結 (finished) unless 腰斬 (axed) | Completed; the region's counter = the region's total |
| H-Game | Unchanged | Completed |
| Hentai | Finished Airing | Completed; episodes = total when known |

## Entry detail page: cast

- Cast (Anime, Anime Movie, Manga, Book, Game, H-Comic, Hentai)
    1. Rows by role (Main, Core, Important Supporting, Supporting, Other, none), then position
    2. Collapsed to Main (Core when no Main); Show core cast widens; Show full cast opens all
    3. Identity rows hidden when their character has a main row; Show identities brings them back (not remembered)
    - Voiced types (Anime, Anime Movie, Game, Hentai): every seiyuu with its voice remark

## Entry detail page: Related Entries and chained relations

- Related Entries (not on Comic, Game, H-Game)
    1. Every relation touching the entry, both ends, oldest first
    2. Labelled by the far entry (A Sequel of B ⇒ B reads Prequel on A's page)
    3. Entries reached indirectly through a chain of Alternative / Corresponding relations also listed; the chain's weakest kind labels the row; marked as derived, "via" the neighbour
    4. Rows whose far entry the viewer may not see → dropped
    5. Grouped by family (timeline, equivalence, branch, derivation); Prequel above Sequel
    - Unknown relation kind → its stored key shown [FB]
- Relations added by hand listed first, chained ones after; one added by hand hides a chained one of the same kind to the same entry
- Chained rows: no remark, no edit, entry pages only (never on the canvas)

## Franchise, series and collection pages

- Page header: names, type, my rating and expectation (members), the group's own content labels (noted as hiding what is inside), plan marks, entry count, completed / total
    - Completed / total: every listed tab's entries with viewer status Completed / Completed (解說)
- Rating and Expectation (members; franchise, series, collection) (what is saved → R13)
- Plan next on a franchise (editors)
    1. One tick per media type that the franchise's type lists, the franchise holds entries of, and plan-next allows at franchise level: tick adds the mark, untick removes it
    - (size groups → R16)
- To Redo / To Rewatch / To Reread marks on franchise and series (editors)
- Related franchises / Related series (Related companies on studio and publisher pages)
    1. Reading: each related record the viewer may see, with this record's remark
    2. Editors edit in place: add, remove, write this side's remark
    3. Each record offers an Also related to tick for every other record on the list; ticking relates the pair, unticking unrelates it
    4. Save sends the whole list (what the server refuses and writes → R15)
- Media tabs: one per type held (Anime, Anime Movies, Manga, Book, Comic, Movies, TV Shows, Cartoons, Game; then H-Comic, H-Game, Hentai when visible); own sort, filters, Completed filter All / Yes / No (Game, H-Game: by completion level); kept while switching tabs
- Characters tab (viewers who may see characters): every character cast on the group's visible entries once, by role, with dashed identity cards; filter by kind, gender; sort by name or my rating
- Order, Relations (read-only graph; Edit relations for editors), Notes tabs; collection: Franchises tab
- Report a problem and the 待補充 badge at the end of the breadcrumb

## Character, person, studio, publisher pages

- Shows: profile, links, notes, credits by type and role (a person's 作家&畫家 shown as one group; a seiyuu's voiced roles), affiliated people, related companies, identities, appearances; empty group → "Nothing you can see here"
- Credits sorted by: Release date (default, newest first), My rating (members only), Public rating; missing values last; ties broken by release date
- Autofill & update button (editors): a failed fetch is swallowed and the page still says completed
- Club members: Edit → remove, add, reorder by drag; Save sends the whole list
- Works gallery (author, illustrator): read here, edited in the person form
- Identity page: its own names, photo, gender, first mention / appearance / encounter, notes, rating; role, tags, links shown from the character
- Character page, Sync from cast (per cast row): that row's role and photo replace the character's (or the identity's, for a row naming one); the row's remark added once to the Remark list

## Seasonal pages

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

## Future Releases page and its release button (bolt)

- Tabs: Anime, Anime Movies, Movies, TV Shows, Cartoons, Games, Books, Manga; a type the viewer cannot read shows nothing
    - Anime: Not Yet Aired from the current season on, grouped by season / year / TBD; TV Shows also Airing
    - Games: Unreleased (not Early Access, not Cancelled), by year, TBD last
    - Books, Manga: by date; a partial date stays upcoming to the end of its period; books also list upcoming units
    - With a personal list: anime and anime movies grouped by the viewer's status, then by franchise expectation, with a Planned chip; without one: sorted by release date, undated last
- Status on the card (members): the viewer's own
- Release button (bolt; editors)
    1. Writes the release: Airing (Anime, TV Show, Cartoon) or Released (Anime Movie, Movie, Game)
    2. The editor's own status: Watch When Airs / Released → Active Watching; Play When Released → Active Playing; Plan to Watch → prompt (Active, Passive, No change); any other status stays

## Statistics and Completions pages

- Catalogue sections (everyone who opens it): entries and franchises per type; anime by season (Show all); catalogue rating distributions (MAL, IMDb, AniList, Metacritic) with a type selector
- With a list
    - Favourite Media 3×3 grids; Favourite Entity grids (only with the permission to view both studio and person pages)
    - My rating distributions per type; Novel = only 輕小說, 小說, 網路小說, 短篇集 books; Comic, H-Comic, Hentai per entry, others per franchise
    - Game spend: Owned (copies with a price paid), Bought, Should spend (bought copies at the list price in the copy's currency, else US, JP, TW [FB]); converted figures only with exchange rates entered [P3]; Value = cost per hour, excluding titles without hours, a convertible price or a list price
    - No rates stored, or unreadable: per-currency subtotals, no converted total
- Completions (members): All plus one tab per visible type; newest first; ten per page; an entry counts when it has a completed status and a finish date

## Random Picker and Picker Defaults

- Modes: Franchise, then one per visible type (Anime, Anime Movie, Movie, TV Show, Cartoon, Manga, Book, Comic, Game, H-Comic, H-Game, Hentai)
- Open a mode
    1. Load its saved defaults; none or unreadable → every filter empty [FB]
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

## Quotes and Memes pages

- Accounts with the quotes-and-memes switch only
- Browse: grouped under a card for the record each belongs to ("Unlinked / deleted owner" when gone); quotes by media type (gated types only when visible), general, favourites, needs review (editors), search; memes by owner type, favourites, search
- Copy text / image: everyone with the switch
- Favourite star (favourites switch): starring twice is harmless; item must be visible [rule → R17]
- Add, edit, delete (editors; on the pages and in an entry's Quotes / Memes sections) (what is stored → R17; what a delete keeps → R4)

## Notes: where each owner's notes are shown

- Entry page: the entry's own, then read-only copies of its series' and franchise's rows ("From series", "From franchise")
- Game, H-Game: 介紹, 新手, 玩法系統 in a 介紹 card above 評論; other owners: 介紹 at the top of 評論

## Reporting a problem, and handling requests

- Report a problem (members, editors, shared account; at the end of every entry, hub and entity breadcrumb) or New request on My requests (what is checked and stored → R17; limits → Access)
- My requests: own, newest first, with the handler's response
- Inbox (editor, admin account)
    - Filter: Open (default), Done, Declined, All
    - Done / Decline: confirm, optional response; records who and when
    - Reopen: back to open; handler cleared; author can edit again [rule → R17]
    - Delete: confirm; hard delete; only a log line remains [rule → R4]
- Target shown by its current name, or the copied name + "(deleted)" once gone [FB]

## Needs Work (待補充) marks

- Editor, admin account
- Badge on any entry or hub page (red with its note when marked; dashed + 待補充 when not)
    1. Popover: a common note chip or a typed note (stored as typed; never added to the common list) [rule → R17]
    2. Save → R17
- Needs Work page: one section per common note (option order), then Other (custom notes), then No note
    - Edit note moves the row between sections; Clear removes the mark after a confirm (twice is harmless)

## Announcements (Announcements & Notes page)

- Announcement managers (editor, admin account); same board and editor as the dashboard
- Add, or Save while editing
    1. Title and note both filled, else yellow toast "Fill in both the title and the note."
    2. (server checks → R17)
    3. Green toast "Announcement added" / "Announcement saved"; every page showing announcements refreshes
- Delete: button turns into "Confirm delete"; second press deletes; moving away disarms it

## Resources page

- Editor and admin account only, reading included
- Item body: plain text as typed; only http(s) URLs become links (new tab, noopener noreferrer); a `javascript:` URL stays text
- Item editor grows with its text up to a maximum height; drag-resizable; a dragged height is kept

## External APIs page and Guide page

- External APIs: under the Note tab, not linked from /system
- External APIs: read-only: which service writes which field, fill-only or overwrite, which types have Fill / Replace / Fill All
- Guide page: shows an Under Development card

## Orders: reading and following

- On the owner's page (its orders tab) or the /order page; steps in position order; a part drawn around its adjacent steps
- Each step: range, importance, type, release, the viewer's own list status (members only)
- Filters: All / Hide optional / Essentials only; type pills on a cross-type order; Hide skipped (when following); filtered steps keep their numbers in the whole order; Clear all while any filter is on
- An importance outside the four (possible after a sheet Pull) shown as Normal
- Skip / Skipped button per step: shown dimmed
- Next step: on the dashboard, counted from the order's start; in an entry page's panel, from after each place that entry appears
- Next step not released yet: shown with a "Not released" chip; the first released step after it also shown (same rules); none → "No released entry ahead"; on the dashboard and the entry panel
- Dashboard: done / total per followed order

## Plan page (/plan)

| Type | Do next tab grouped by |
|---|---|
| Anime | TV: size group (12 EP, 24 EP, 30+ EP); Movie; Others (ONA, OVA, Special, none; a group row with no size) |
| Anime Movie | one list |
| Movie | size group |
| TV Show | size group |
| Cartoon | size group |
| Manga | serialization status (完結, 連載中, 腰斬, 停更; else 其他) |
| Book | book type (網路小說, 輕小說, 小說, 短篇集, 指南/設定集; else 其他) |
| Comic | entry: own issue total; series row: Ungrouped |
| Game | the plan row's platform group (PC, Console, Handheld Console, Switch) |
| H-Comic | one list |
| Hentai | one list |
| H-Game | the plan row's platform group |

- Do next: rows within a group sorted by expectation (Highest, High, Medium, Low, unknown last); empty groups keep their heading; leftovers under Ungrouped
- To redo tab: Redo marks by type, in sections Franchises → Series → Entries
- Future releases section (Anime, Anime Movie, Movie, TV Show, Cartoon only), grouped by year, TBD last
    - Do when released filter: status Watch When Airs / Watch When Released
    - Plan to do filter: status Plan to Watch on a title Not Yet Aired / Not Released; anime of a season before the current one left out

## Found while checking

1. **Dashboard done / total counts every step**: steps below the follow's importance and skipped steps included — rec: count only steps the follow admits, minus skipped
2. **Collection cover never from a game or gated entry**: the library loads only eight types for cover fallback — rec: every visible type, in type order
3. **Related Entries "via" can name a hidden entry**: a derived row is dropped only when its far entry is hidden, not its via neighbour — rec: drop it when either is hidden
4. **Game release step moves no Play When Released** while airing and film steps move their waiting status — rec: Play When Released → Active Playing, as the Future Releases bolt
5. **Mark completed on a volume-only book with arc rows**: writes arc and chapter progress the next save clears — rec: skip arcs for volume-only types, as derivation does
6. **Comic, Book: 腰斬 becomes 完結**: Manga, H-Comic keep 腰斬 — rec: keep 腰斬 on every type
7. **Franchise / series plan marks are editors-only, though each is the viewer's own**: a member can set no franchise- or series-level plan mark anywhere — rec: draw them for every list holder, as entry-level plan flags (R16)
8. **Release bolt never asks for missing release dates**: the detail page's release step does — rec: one flow for both
9. **Release bolt writes Airing on an anime whose airing type is Movie**: the detail page writes Finished Airing — rec: Finished Airing, as the detail page (R6)
10. **Quote pages come back short**: hidden quotes dropped after the page is cut — rec: filter in the query, before paging
11. **A meme shows its linked quote unchecked**: speaker and translation shown even when the quote's entry is hidden — rec: leave out the quote's fields when its entry is hidden
12. **Needs Work page lists hidden records**: not narrowed by the viewer's mode — rec: drop rows the session cannot see, as every catalogue list
13. **/order page for a series-owned order**: breadcrumb and "Other orders" treat it as a collection → broken link, wrong list — rec: resolve all three owners, as the /orders links do
14. **ONA anime filed under Others**: seeding and previous-episode counts treat TV and ONA alike — rec: size ONA as TV
15. **Comic series rows always Ungrouped**: the series' comic size group is derived and can be overridden but nothing reads it — rec: a series row uses its size group, as other types
16. **Franchise covers on the Plan page skip Comic, Game and gated types** — rec: read every type
17. **Future Releases Movies tab**: fetches release status Not Released, but hides undated Not Released films and misses films with no status and a future date; groups by USA date before TW — fix with the date fallback (R6); details settled when P4 is reviewed

Corrected from the inventory: Autofill sources no longer include E-Hentai or AniDB (Tenrai alone for H-Comic and Hentai); Future releases covers the five watching types only; Recently added is not ungated (its read narrows by the role's media types and the mode, as every catalogue list); editors always hold a list, so no editor is refused a plan mark; Season Autofill & update counts warnings apart from failures; film cards show runtime in hours and minutes; game cards drop the hours estimate
