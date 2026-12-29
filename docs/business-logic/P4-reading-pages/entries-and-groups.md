# P4. Media entry, group and entity pages

## Media entry page

### Entry detail page: header and cards

- Hidden or unknown entry → not found
- Header: title (CN → EN → Roman), subtitle, the entry's own content labels (never its franchise's), franchise / series links, scores (MAL, AniList on Anime, Anime Movie, Manga, Book; IMDb on Movie, TV Show, Cartoon) [rule → R5]
- Followed order panel (members, all twelve types): each followed order through this entry; Next, Coming up, Skip per step; an unreleased next step flagged, with the next released one shown; skipped steps hidden (following an order → below, Orders)
- Information, Genres, Production cards per type; studio / publisher links only with the permission to view that kind of page, else plain text
    - Publisher heading follows the type's credit label (台灣代理商, 台灣出版社, 發行商, 出版商)
- H-Comic JP: Animation Status shown with Derived from links (derivation → R9)
- System Info card with the system id (editors)

### Entry detail page: personal tracker card

- Shown to accounts with a personal list (member, editor); never guest, shared or admin
- Guest or nobody signed in: personal fields show empty, not the default status
- Status, progress, rating, Paused at, Pin, usefulness: saved on change to the viewer's row; finishing by count toasts "Marked as Completed!"
- Plan flags: viewer's own; tick adds, untick removes
- Game, H-Game with Play Next ticked: Platform group select (PC, Console, Handheld Console, Switch)
- Book: tracker shows each reader: TW volumes, original volumes, arc + chapter, chapters
- Failure: "Update failed", entry reloaded

### Entry detail page: editor buttons

- Edit → opens Modify
- Autofill & update → runs the type's single-entry Replace (fetches from external sources), then reloads (sources: [external-sources](../../external-sources/README.md))
    - A source's warnings shown in a yellow toast, naming the source; the entry still saved
- Game completion fields (Game: Completion Level, All Endings, All Collected, All Achievements; H-Game: Completion Level, All Endings, All CG): editors pick each from a select, saved one field at a time; other signed-in viewers see read-only chips; logged out sees nothing
- Book units: editors add, remove, reorder by drag, Save; everyone else sees a plain list

### Entry detail page: release-status button

- One, for the next step; absent when there is no next step
    1. Any step but the finishing one, with release details missing → dialog for each missing date (+ broadcast day / time, my watch day on a non-movie anime); all optional; Cancel writes nothing
    2. Work gets the new release status (+ details entered)
    3. Viewer's status: Mark airing turns Watch When Airs into Active Watching; a film's Mark released turns Watch When Released into Active Watching; a game's Mark released turns Play When Released into Active Playing; nothing else moves; viewer with no personal list → no move and no watch day

| Type | Release status before → button → after |
|---|---|
| Anime, TV Show, Cartoon | Not Yet Aired → Mark airing → Airing; Airing → Mark finished airing → Finished Airing |
| Anime, Cartoon with airing type Movie | Not Yet Aired → Mark released → Finished Airing; Airing → Mark finished airing → Finished Airing |
| Anime Movie, Movie | Not Released → Mark released → Released |
| Manga, Book | 未出 → Mark serializing → 連載中; 連載中 (also 不穩定, 有生之年) → Mark finished serializing → 完結 |
| Comic | 連載中 → Mark finished serializing → 完結 |
| Game | Unreleased, Early Access → Mark released → Released |
| H-Comic | 連載中 → Mark finished serializing → 完結 |
| H-Game | Unreleased, Early Access → Mark released → Released |
| Hentai | Same as TV Show |

- No button when the release status is: empty, Canceled / Cancelled, 停更, 腰斬, a game's Ongoing

### Entry detail page: Mark completed button

- Editors only; hidden while the viewer's status is Completed / Completed (解說)
- Game: also hidden when the playing status is Play Anytime or the release status is Ongoing - a game with no finish line
- Paused at cleared; completed date set [rule → R12]; editor with no personal list → only the work changes
- A member finishes by choosing Completed in the status select

| Type | Work's release status set to | Pressing editor's own list row set to |
|---|---|---|
| Anime, TV Show, Cartoon | Finished Airing (even while airing) | Completed; episodes = total when known |
| Anime Movie, Movie | Released | Completed |
| Manga | 完結 (finished) unless 腰斬 (axed) | Completed; chapters, volumes = totals when known; page in current volume = 0 |
| Book | 完結 (finished) unless 腰斬 (axed); volume, arc and chapter totals left as typed (R7) | Completed; volumes = the volume total the row displays (VOL TW → TW total, VOL JP / KR → original total); volume-only book → volumes only, arcs and chapters untouched; arc rows → every arc closed, chapters read = their chapter counts' sum (the reader's position); no arc rows → chapters = chapter total when known |
| Comic | 完結 (finished) unless 腰斬 (axed) | Completed; issues = larger of total and the row's own |
| Game | Unchanged | Completed |
| H-Comic | 完結 (finished) unless 腰斬 (axed) | Completed; the region's counter = the region's total |
| H-Game | Unchanged | Completed |
| Hentai | Finished Airing | Completed; episodes = total when known |

### Entry detail page: cast

- Cast (Anime, Anime Movie, Manga, Book, Game, H-Comic, Hentai)
    1. Rows by role (Main, Core, Important Supporting, Supporting, Other, none), then position
    2. Collapsed to Main (Core when no Main); Show core cast widens; Show full cast opens all
    3. Identity rows hidden when their character has a main row; Show identities brings them back (not remembered)
    - Voiced types (Anime, Anime Movie, Game, Hentai): every seiyuu with its voice remark

### Entry detail page: Related Entries and chained relations

- Related Entries (not on Comic, Game, H-Game)
    1. Every relation touching the entry, both ends, oldest first
    2. Labelled by the far entry (A Sequel of B ⇒ B reads Prequel on A's page)
    3. Entries reached indirectly through a chain of Alternative / Corresponding relations also listed; the chain's weakest kind labels the row; marked as derived, "via" the neighbour
    4. Rows whose far entry the viewer may not see → dropped; chains walked through visible entries only
    5. Grouped by family (timeline, equivalence, branch, derivation); Prequel above Sequel
    - Unknown relation kind → its stored key shown
- Relations added by hand listed first, chained ones after; one added by hand hides a chained one of the same kind to the same entry
- Chained rows: no remark, no edit, entry pages only (never on the canvas)

### Notes: where each owner's notes are shown

- Entry page: the entry's own, then read-only copies of its series' and franchise's rows ("From series", "From franchise")
- Game, H-Game: 介紹, 新手, 玩法系統 in a 介紹 card above 評論; other owners: 介紹 at the top of 評論
- Game, H-Game: a section marked Not needed is not shown to anyone; a card left with no section, 待辦 in the Progress slip included, is not drawn, nor its entry in the page's contents [rule → R17]

## Group and entity pages

### Franchise, series and collection pages

- Page header: names, type, my rating and expectation (members), the group's own content labels (noted as hiding what is inside), plan marks, entry count, completed / total
    - Completed / total: every listed tab's entries with viewer status Completed / Completed (解說)
- Rating and Expectation (members; franchise, series, collection) (what is saved → R13)
- Plan next on a franchise (every list holder; the viewer's own)
    1. One tick per media type that the franchise's type lists, the franchise holds entries of, and plan-next allows at franchise level: tick adds the mark, untick removes it
    - (size groups → R12)
- To Redo / To Rewatch / To Reread marks on franchise and series (every list holder; the viewer's own)
- Related franchises / Related series (Related companies on studio and publisher pages)
    1. Reading: each related record the viewer may see, with this record's remark
    2. Editors edit in place: add, remove, write this side's remark
    3. Each record offers an Also related to tick for every other record on the list; ticking relates the pair, unticking unrelates it
    4. Save sends the whole list (what the server refuses and writes → R15)
- Media tabs: one per type held (Anime, Anime Movies, Manga, Book, Comic, Movies, TV Shows, Cartoons, Game; then H-Comic, H-Game, Hentai when visible); own sort, filters, Completed filter All / Yes / No (Game, H-Game: by completion level); kept while switching tabs
- Characters tab (viewers who may see characters): every character cast on the group's visible entries once, by role, with dashed identity cards; filter by kind, gender; sort by name or my rating
- Order, Relations (read-only graph; Edit relations for editors), Notes tabs; collection: Franchises tab
- Report a problem and the 待補充 badge at the end of the breadcrumb

### Character, person, studio, publisher pages

- Shows: profile, links, notes, credits by type and role (a person's 作家&畫家 shown as one group; a seiyuu's voiced roles), affiliated people, related companies, identities, appearances; empty group → "Nothing you can see here"
- Credits sorted by: Release date (default, newest first), My rating (members only), Public rating; missing values last; ties broken by release date
- Autofill & update button (editors): green "Autofill completed"; yellow "Autofill ran, but: <reasons>" when a source failed; red on an error (→ D4)
- Club members: Edit → remove, add, reorder by drag; Save sends the whole list
- Works gallery (author, illustrator): read here, edited in the person form
- Identity page: its own names, photo, gender, first mention / appearance / encounter, notes, rating; role, tags, links shown from the character
- Character page, Sync from cast (per cast row): that row's role and photo replace the character's (or the identity's, for a row naming one); the row's remark added once to the Remark list

### Orders: reading and following

- On the owner's page (its orders tab) or the /order page (breadcrumb and Other orders follow its owner: collection, franchise or series); steps in position order; a part drawn around its adjacent steps
- Each step: range, importance, type, release, the viewer's own list status (members only)
- Filters: All / Hide optional / Essentials only; type pills on a cross-type order; Hide skipped (when following); filtered steps keep their numbers in the whole order; Clear all while any filter is on
- An importance outside the four (possible after a sheet Pull) shown as Normal
- Skip / Skipped button per step: shown dimmed
- Next step: on the dashboard, counted from the order's start; in an entry page's panel, from after each place that entry appears
- Next step not released yet: shown with a "Not released" chip; the first released step after it also shown (same rules); none → "No released entry ahead"; on the dashboard and the entry panel
- Dashboard: done / total per followed order, over the steps the follow admits (at or above its importance, not skipped); a finished step below the follow's importance counts in neither
