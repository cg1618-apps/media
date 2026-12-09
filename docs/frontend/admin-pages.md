# Admin Pages

Last verified: 2026-12-09

**What this is for.** Every administrative route behind `ProtectedRoute` in
`frontend/src/App.jsx`: what each page loads, what it lets an admin do, and
the rules that are easy to get wrong (cascade deletes, enrichment, form
defaults). Public pages are in [pages.md](pages.md); the shared data layer,
theming and component catalog are in [components.md](components.md); the
server side of every action is in [../api.md](../api.md) and
[../data-actions.md](../data-actions.md).

All admin routes are lazy chunks (loaded on first navigation). Each sits
inside a `<ProtectedRoute>` naming its own key, and its nav row asks the
same one. The admin account holds no `manage.catalog`, so of these it
reaches the pipeline pages, the inbox, Needs Work, `/images`, the Note pages, the
label reference and the RBAC pages — never the catalogue editors.

| Route | File | Purpose | Key |
|---|---|---|---|
| `/system` | `pages/admin/Admin.jsx` | Control Center: pipelines, announcements, review modals | `manage.pipelines` |
| `/data-history` | `pages/admin/DataHistory.jsx` | Recent adds and edits, and deleted-record audit | `manage.pipelines` |
| `/request-inbox` | `pages/admin/RequestInbox.jsx` | Every account's requests and reports: mark done or declined, reopen, delete | `manage.requests` |
| `/needs-work` | `pages/admin/NeedsWork.jsx` | 待補充 Needs Work: every entry and group marked as not complete yet, a section per common note and one Other section for the rest; change a note, clear a mark | `manage.requests` |
| `/add` | `pages/admin/Add.jsx` + `pages/add-tabs/*` | Create entries, groups, options, quotes, memes | `manage.catalog` |
| `/images` | `pages/admin/Images.jsx` | Image library: upload, filter, detach, delete | `manage.images` |
| `/modify` | `pages/admin/Modify.jsx` + `pages/modify-tabs/*` | Edit an existing row (deep link `?id=`) | `manage.catalog` |
| `/delete` | `pages/admin/Delete.jsx` | Delete with cascade / orphan handling | `manage.catalog` |
| `/defaults` | `pages/admin/FormDefaults.jsx` + `pages/defaults-tabs/DefaultsTab.jsx` | Per-type form defaults | `manage.catalog` |
| `/random-defaults` | `pages/admin/PickerDefaults.jsx` | Per-mode Random Picker default filters | `manage.catalog` |
| `/orders` | `pages/admin/Orders.jsx` | Order lists editor | `manage.catalog` |
| `/relations` | `pages/admin/Relations.jsx` | Relations canvas | `manage.catalog` |
| `/options` | `pages/admin/SystemOptions.jsx` | Read-only view of the three option tiers | `manage.options` |
| `/aliases` | `pages/admin/Aliases.jsx` | Read-only view of the external-source names, inverted by source, with the types each covers and the blocked values | `manage.options` |
| `/alias-review` | `pages/admin/AliasReview.jsx` | Alias Review: the source values no alias resolves yet, by source and kind, each with Map, New option and Block, previewed before they are confirmed | `manage.options` |
| `/external-apis` | `pages/admin/ExternalApis.jsx` | Read-only view of which field each external API writes, and whether it fills or replaces it | `manage.options` |
| `/business-logic` | `pages/admin/BusinessLogic.jsx` + `pages/admin/businessLogicTopics.js` | Read-only account of what Calculate All changes, step by step: its four steps, and the parts of the Sync | `manage.pipelines` |
| `/roles`, `/users`, `/access-modes` | `pages/admin/{Roles,Users,AccessModes}.jsx` | RBAC administration | `admin.authz` |
| `/content-labels` | `pages/admin/ContentLabels.jsx` | The read-only label reference | `admin.authz` **or** `manage.catalog` |

---

## /system — Control Center (`Admin.jsx`)

- **Layout.** Titled **Control Center**, with one link on top: **Data
  History**. The Entry and Note pages, Needs Work and the Inbox are
  reached from the nav. Then, in order: pending registrations, Current
  Season beside Data Control Actions, Calculate & Fix, Announcement & Notes,
  Exchange Rates and the Data Control Log.
- **Pipelines.** Buttons start `POST /api/data-control/fill/<type>`,
  `/replace/<type>`, `/fill/all`, `/replace/all` as Server-Sent Event streams
  (`startStream`). The reader parses `data: {...}` events (`processing`,
  `success`, `error`) into a status line. Each type's end (`success`) sets
  the status line to its message and counts and reloads the log; a run of one
  type toasts "Pipeline streaming completed." (a Replace with nothing linked
  too: it ends with 0 rows as a finished run). Fill All and Replace All toast
  once, at the end, with the run's last message - "Fill All and Backup
  completed.", with the failed count when entries failed - and none per type;
  a run whose closing Backup fails is one red toast with that error. A crash
  (`error`) is a red status line and, for a run of one type, a red toast; the
  log reloads either way. **Force
  Stop** aborts the fetch via an `AbortController`, and the page aborts any
  running stream on unmount. Only one stream runs at a time on the page, and
  the server's pipeline lock keeps it one at a time everywhere: a run refused
  because a Fill, Replace, Calculate, Pull or Backup is running (409) is a
  yellow toast with the server's message, and nothing starts. A Fill or
  Replace of one type that ends Success or Partial goes on to Calculate All on
  the server: the status line adds **Calculating...** (`calculating`) until
  it ends (`calculated`), and the log reloads then; a failed one
  (`calculate_error`) is a red status line and toast. Force Stop or leaving
  the page while it calculates drops only the events - the status line says
  Calculate All keeps running on the server. The Fill box's
  **H-Comic** buttons (`/fill/h-comic`, `/replace/h-comic`) are drawn only for
  a session that can see the type; both fetch Tenrai's manga record over the
  h-comic table, fill-only, and end in the region clears and the label. The
  **H-Game** buttons (`/fill/h-game` in the Fill box, `/replace/h-game` in the
  Replace box) are gated the same way; they run DLsite and then Game's IGDB,
  Steam and HowLongToBeat fill and Game's Replace (IGDB fill-only, then Steam
  and HowLongToBeat) over the h-game table. The
  **Hentai** buttons (`/fill/hentai`, `/replace/hentai`) are gated the same
  way too; both fetch Tenrai's airing status, release date and cover over the
  hentai table, and both are fill-only - Replace completes what is blank and
  overwrites nothing. The Fill box ends on the five entity buttons, which have
  no Replace twin: **Studio** (`/fill/studio`, a studio's logo and founding
  facts from MAL's producer record, then what is still blank from IGDB's
  company record), **Publisher** (`/fill/publisher`, a publisher's logo,
  country, founding date and website from IGDB's company record), **Person (MAL)** (`/fill/person-mal`,
  every person with a MAL link, whatever their role, from MAL's people
  record), **Person (TMDB)** (`/fill/person-tmdb`, every person with an IMDb
  link, from TMDB's person record, filling only what MAL left blank) and
  **Character** (`/fill/character`, characters with a MAL link, from MAL's
  character record). Fill All runs all five, Publisher right after Studio and Person (MAL)
  before Person (TMDB).
- **Sync actions.** **Pull All**, Pull `<area>` and **Push All Data**
  (Backup) run `runPull` / `runBackup` from `api/sheets.js`, which read the
  endpoint's event stream: the busy button counts tabs (`12/67`, out of every sheet tab). The area
  dropdown is the server's list (`GET /api/data-control/pull/areas`): the
  twelve entry types - a gated one only for a session that may see it -
  then Groups, Order lists, Options, System Configs and Seasonal. The toast
  is green on success; a yellow **warning** - never a failure - carrying the
  server's message when the run completed with warnings ("Pull completed
  with warnings: …": rows or tabs skipped, no Backup Info marker; "Backup
  completed with warnings: …": a tab skipped), when the other run or a
  second one already holds the sheet, or a Fill, Replace or Calculate is
  running (409), or when the stream drops before
  the run ends, since the run keeps going on the server and its result lands
  in the log table, which reloads either way; and red naming the server's
  message on an error (a failing tab, an unknown area, a sheet whose last
  Backup did not complete). A Pull ends with Calculate All on the server, so
  its button stays busy through it and the log it reloads holds that run too.
  Calculate All, Calculate & Review and the cover-image maintenance
  endpoints are plain JSON calls with a busy state; Calculate All or
  Calculate & Review refused by the pipeline lock (409) is a yellow toast.
- **Calculate & Fix.** Three groups of buttons (`CalcGroup`, each button a
  `CalcButton`: icon over label, a spinner while it loads), in this order:
  - **Calculate** — Calculate All, Calculate & Review, Data Completeness,
    Music To Track.
  - **Runs** — Remove Uncast Characters, Seasonal Rows No Anime Holds, Check
    & Download Covers, Single-Entry Groups, Media Entries Without a Known
    Total, MAL Names Not Matched, Game Price Checks, Find Duplicates, Clean
    Orphans.
  - **Checks** — the `CHECKS` array, each a read-only `GET` fetched through
    `runCheck`: Media Entries and Series Without a Franchise, Franchises
    Without a Type, Empty Franchises and Series, Progress Above Total, Book
    Totals and Unit Rows, Values Not on Their List, Companies on Games
    Without an IGDB Link, Relations Breaking the Pair Rules, Order Steps
    Beyond Their Total, Sequels Not Linked.

  Every button but Calculate All and Calculate & Review opens its results
  in a pop-up, and what a
  run changes is done from its pop-up. Most pop-ups are `ListCheckModal`
  (`components/modals/ListCheckModal.jsx`: a title, a close button, a
  scrolling body, and a footer holding Close plus the run's own action;
  `wide` for Clean Orphans). The three tabbed runs - Find Duplicates, Music
  To Track, Single-Entry Groups - open in the wider `ReviewModal`, whose
  header counts what was found, and share the tab bar and empty tab of
  `components/review/ReviewBlock.jsx`. A failed fetch is an error toast.

  **Calculate All** (`POST /api/data-control/calculate/all`) runs through
  `runCalculateAll`: a spinner while it runs, the server's `message` as the
  toast, then the log reloads. A failed step is a red toast "Calculate All
  failed: <step>: <error>", as its log row reads, and the log reloads. The message names the sequel relations seeded, and
  the books left without a reader's half when there is no installation
  owner. Its four steps are Ids Read from Links, Post-processing, Seed
  Sequel Relations and Sync, each saved whole; the checks are not among
  them. The Sync ends in the cast sync and the CN display names, which have
  no button of their own; the rules are on
  `/business-logic`.

  **Data Completeness** opens a `ListCheckModal` holding
  `DataCompletenessList` (`components/review/DataCompletenessList.jsx`): a
  **Type** dropdown (All types, then every media type the session can see),
  then one collapsible section per tier - Complete, Sufficient, Temporarily
  complete, Minimum, Incomplete - its header the tier and its count.
  Complete starts collapsed, the rest open. The list is
  `endpoints.dataControl.checkCompleteness({ mediaType })`
  (`GET /api/data-control/check/completeness`), refetched on every change of
  the dropdown; a section holds 50 rows a page, and its **Previous** /
  **Next** (drawn only past one page) fetch that tier's page alone. One row
  per media entry: its name linking to its Modify page in a new tab, its
  type label and its own tier beside it, and below them one line per tier
  above its own, naming the tier and one chip per field it still needs for
  it, each with a **Does not exist** button - **No day** on a date short of
  a day, which is named with "(no day)". A Complete row has no line. The
  button PUTs the media entry's marks plus that field
  (`endpoints.completeness.marks`), then refetches that one row
  (`endpoints.dataControl.checkCompletenessEntry`, `GET
  /api/data-control/check/completeness/{media_type}/{entry_id}`) and moves
  it to the section of the tier it now shows, both counts adjusted, without
  reloading the list. A failed mark is a toast. An empty section says "No
  media entry." A gated type's rows are left out twice over, by the server
  and by `visibleByType`.

  **Music To Track** (`GET /api/data-control/check/music`, `MusicModal`
  holding `MusicView`): every anime whose music is waiting, with only its
  flagged song lists and songs (name, episode, status). Three chips - Need,
  Pending, No Full Version, all on at first - narrow the rows to the
  statuses picked; an anime stays while any of its flagged items matches. A
  row opens the anime's detail page, where its music notes are.

  **Calculate & Review** (`POST /api/data-control/calculate/review`,
  `runCalculateAndReview`) runs Calculate All's work steps and counts every
  run and check without acting on any, then opens **Review summary**
  (`ReviewSummaryModal` in `pages/admin/ReviewSummary.jsx`): the three groups
  above, one row per logic with its numbers (`REVIEW_GROUPS`) - Data
  Completeness one per tier, Check & Download Covers missing / not linked /
  orphaned, Single-Entry Groups franchises / series / collections, Media
  Entries Without a Known Total finished / not finished, MAL Names Not
  Matched none found / several found, the two game price lists apart, every
  other logic one number. A number above 0 opens that logic's own pop-up, as
  its button does, and the summary hides behind it; 0 is greyed and does
  nothing. Closing the pop-up returns to the summary and counts that logic
  again (`GET /check/review-counts?logic=…`; both game price lists for their
  shared pop-up), so what was acted on shows its new count. Clean Orphans
  with an unreadable sheet reads "Sheet unreadable", a logic that failed
  "Failed", each with the reason as its tooltip; the rest are counted
  either way. A failed step is a red toast "Calculate & Review failed:
  <step>: <error>". The counts leave out what the pop-ups leave out.

  The runs:
  - **Remove Uncast Characters** fetches
    `endpoints.dataControl.checkUncastCharacters` and opens a pop-up listing
    every character with no casting. Every row starts ticked and links to
    the character's page in a new tab, with its identity count and a picture
    icon when it has a portrait. Unticking a row keeps that character.
    Remove Selected asks to confirm - "Remove N uncast characters?", naming
    every identity that goes with the ticked ones - then posts the ticked ids to
    `endpoints.dataControl.removeUncastCharacters`, toasts the server's
    `message` and reloads the log. With nothing uncast, the pop-up just says
    so.
  - **Seasonal Rows No Anime Holds** (`checkOrphanSeasonalRows`, `GET
    /api/data-control/check/orphan-seasonal-rows`,
    `OrphanSeasonalRowsModal`): every person's seasonal row whose season no
    anime holds, with all four counts zero and no rating, as the season and
    the username. Every row starts ticked; unticking one keeps it. Remove
    Selected posts the ticked `{user_id, seasonal}` pairs to
    `removeOrphanSeasonalRows`, toasts the server's `message` and reloads
    the log. With none, the pop-up says so. Not a Calculate All step.
  - **Check & Download Covers** (`GET
    /api/data-control/calculate/check-cover-image`, `CoverImageModal`): the
    count of media entries checked, the missing covers - each ticked or not,
    badged with the type the check sends (an anime's airing type, else the
    media entry's type), with **Download Selected** and **Download All** -
    the stored images no row records, with **Set All Cover Image Fields**,
    and the orphaned files, with **Delete All Orphaned Files**, which asks
    to confirm with the count first. The server leaves out a media entry of
    a gated type the session cannot see, missing covers included. What each does is in
    [../external-sources/cover-images.md](../external-sources/cover-images.md).
  - **Single-Entry Groups** (`checkAloneGroups`, `GET
    /api/data-control/check/alone-groups`, `AloneGroupsModal` holding
    `RelationView`): three tabs, Franchise, Series and Collection, each with
    its count. A franchise or series row is the group (linked), its one
    media entry's type and that media entry (linked); a collection row is
    the collection, "Franchise" and its one franchise. Franchise lists only
    a franchise whose lone media entry is a Movie or Anime Movie (see
    [../business-rules.md](../business-rules.md#9a-single-entry-groups-alone_groupspy)).
    **Reviewed – keep** POSTs
    `/check/alone-groups/{kind}/{system_id}/reviewed` and drops the row; the
    group comes back by itself once its lone member is replaced. A 409 (the
    group changed since the list loaded) is shown above the table. The
    server leaves out a group the session cannot see; a row whose lone media
    entry is of a gated type the session cannot see is not drawn either.
  - **Media Entries Without a Known Total** (`checkWithoutKnownTotal`, `GET
    /api/data-control/check/without-known-total`, `WithoutKnownTotalModal`):
    two sections, Finished and Not finished, each with its count, each row
    the media entry's name linking to its Modify page in a new tab, its type
    label and its release status (`—` when blank). With none, "Every media
    entry with a progress counter has a known total."
  - **MAL Names Not Matched** (`checkMalNamesNotMatched`, `GET
    /api/data-control/check/mal-names-not-matched`, `MalNamesNotMatchedModal`
    in `pages/admin/MalNamesNotMatched.jsx`): two sections, None found and
    Several found, each with its count. A row is MAL's name (linking to its
    MAL page) with its MAL id, the media entry (linking to its Modify page)
    with its type and role. **Create** posts `/{id}/create`; **Link** beside
    each candidate the fetch found, or beside each studio or person a name
    search below the row finds, posts `/{id}/link` with that target. Either
    way the row goes and a toast says the studio or person is credited on
    the media entry (or was already); a refusal (409) is a yellow toast with
    the server's reason. With none left, "Every name MAL gave was matched."
    The server leaves out a row of a gated type the session cannot see.
  - **Game Price Checks** fetches
    `endpoints.dataControl.checkFreeGamesWithListPrice` and
    `checkBoughtCopiesWithoutListPrice` together and opens one
    `GamePriceChecksModal` holding both lists, over the installation
    owner's copies, whoever pressed it. **Free Games With a List Price**:
    every game and h-game the owner holds a Free copy of whose list price is
    not 0 in all three regions. Each row starts ticked, links to the media
    entry in a new tab and shows the Free copies' storefronts and the US /
    JP / TW list price (`—` for a blank region). **Bought Copies Without a
    List Price**: one row per bought copy whose game has no list price in
    any region, linked to the media entry, with its storefront, format and
    price paid. Every copy the game spend block on `/statistics` counts
    under Should spend as having no list price is on it, so filling those
    list prices in is what clears that note; it also lists h-game copies and
    bought copies with no price paid, which that block does not count.
    **Set Selected to 0**, in the footer while the first list has rows,
    posts the ticked ids to `endpoints.dataControl.zeroFreeGamesListPrice`,
    toasts the server's `message`, closes the pop-up and reloads the log.
    With no installation owner, the pop-up says only "No installation
    owner, so there are no copies to check." An h-game row is left out for a
    session that may not see the type, by the server and by
    `visibleByType`, so a hidden row is never ticked or posted.
  - **Find Duplicates** (`GET /api/data-control/check/duplicates`,
    `DuplicatesModal` holding `DuplicatesView`, titled "Duplicate Check
    Results"): clusters per tab (see `find_all_duplicates` in
    [../business-rules.md](../business-rules.md)) — franchise, series,
    collection, character, every media type, system options (`[id]
    option_value` per member) and people & companies (the `entities`
    clusters: `kind` and each member's name). Above each cluster, the key
    columns its members share; a blank franchise or series shows as `—`,
    since media entries and series with no franchise are compared with each
    other. A gated type the session cannot see has no tab, and the server
    leaves it out of the answer too. Read only; a cluster is resolved on
    `/modify`, `/delete` or a merge (people, studios, publishers,
    characters).
  - **Clean Orphans** (`pages/admin/CleanOrphans.jsx`, default export
    `CleanOrphansModal({ onClose, onApplied })`, in the wide
    `ListCheckModal`): scans (`GET /api/data-control/clean/scan`, through
    `useApiQuery`, never cached) each time it opens. An aborted scan shows
    the server's message and lists nothing. Otherwise the report
    (`CleanOrphansReport`): the last successful Backup's time, any anomalies,
    then one section per tab with candidates, each row with its name, type,
    `public_id` and every count its deletion takes ("2 relations, 3 order
    steps, 1 cover file") and what it unlinks ("detaches 2 quotes (they
    survive)"); a tier row shows how many children survive it. Nothing
    starts ticked. "Select all older than the last Backup" skips rows created
    after it, each marked "Created after the last Backup - probably yours,
    not garbage."; with no Backup ever it selects nothing. **Delete N
    selected** asks to confirm with the count, then posts the ticked `{tab,
    system_id}` pairs to `/clean/apply`, calls `onApplied` with the
    server's `{deleted, per_tab, skipped}`, lists each row the re-scan
    spared by name and tab with the server's reason, and scans again,
    starting with nothing ticked. The server leaves out a media entry of a
    gated type the session cannot see. A delete refused while a Pull or a Backup runs (409) is a yellow
    toast with the server's message: nothing is deleted and the list stays
    as it was. With no candidates, "Nothing to clean. Every local row is still
    named in the sheet." There is no page or route of its own.

  The checks. Nothing in them writes, none writes a log row of its own, and
  each says so when it finds nothing. The structure checks' rows
  (`StructureRows`) link to the record's Modify page in a new tab
  (`/modify?id=<system_id>&type=<type>`, the deep link Modify opens straight
  into the editor):
  - **Media Entries and Series Without a Franchise**
    (`endpoints.dataControl.checkWithoutFranchise`, `GET
    /api/data-control/check/without-franchise`, `WithoutFranchiseModal`): a
    count line ("2 media entries without a franchise") and one row per media
    entry of any of the twelve types, its type label beside it, then a count
    line and one row per series (`type=series`). Saving a media entry there
    gives it a franchise again - the one picked, or one found or created from
    its names; a series needs one picked. With none of either, "Every media
    entry and series belongs to a franchise."
  - **Franchises Without a Type** (`checkFranchisesWithoutType`, `GET
    /api/data-control/check/franchises-without-type`,
    `FranchisesWithoutTypeModal`): one row per untyped franchise
    (`type=franchise`). With none, "Every franchise has a type."
  - **Empty Franchises and Series** (`checkEmptyGroups`, `GET
    /api/data-control/check/empty-groups`, `EmptyGroupsModal`): franchises,
    then series, holding no media entry. With none, "Every franchise and
    series holds a media entry."
  - **Progress Above Total** (`checkProgressAboveTotal`, `GET
    /api/data-control/check/progress-above-total`, `ProgressAboveTotalModal`):
    a count line ("2 list rows above their total") and one row per value
    above its total, linked to the media entry's detail page, with the
    account, the type and "Episodes watched 15 / 12". With none, "No list
    row is above its total."
  - **Book Totals and Unit Rows** (`checkBookTotals`, `GET
    /api/data-control/check/book-totals`, `BookTotalsModal`): one row per
    book whose unit rows do not fit its totals or its type, linked to its
    detail page, with "3 arc rows / arc total 2", "30 chapters in arcs /
    chapter total 25" and/or "arc rows on a 輕小說" (the kinds held that the
    book type does not take). With none, "No book has more arc rows or
    chapters than its totals, or unit rows its type does not take."
  - **Values Not on Their List** (`checkValuesNotOnList`, `GET
    /api/data-control/check/values-not-on-list`, `ValuesNotOnListModal`): a
    count line ("2 values not on their list") and one row per stored
    fixed-choice value its list does not offer - the media entry or record's
    name, linked to its Modify page when it has one, what holds it ("Media
    entry", "List row (owner)", "Game copy", ...), the field, the value and
    the list. Changing the value to one on its list there fixes it; leaving
    it as it is saves too ([options.md](../options.md#fixed-choice-fields-refused-on-change)).
    With none, "Every value is on its list."
  - **Companies on Games Without an IGDB Link**
    (`checkCompaniesWithoutIgdbLink`, `GET
    /api/data-control/check/companies-without-igdb-link`,
    `CompaniesWithoutIgdbModal`): a count line ("2 companies without an IGDB
    link") and one row per studio or publisher credited on an IGDB-linked
    Game or H-Game with no IGDB id of its own, marked Studio or Publisher,
    linked to its detail page, with the media entries it is credited on
    linked beneath. With none, "Every studio and publisher on an IGDB-linked
    game has an IGDB link."
  - **Relations Breaking the Pair Rules** (`checkRelationPairRules`, `GET
    /api/data-control/check/relation-pair-rules`, `RelationPairRulesModal`):
    "N pairs related more than once", each pair's relations as sentences
    ("A is the Sequel of B", both media entries linked), and "N DLCs with a
    media entry that is not a game", one sentence each. With neither, "Every
    pair holds one relation, and every DLC joins two games."
  - **Order Steps Beyond Their Total** (`checkOrderStepsBeyondTotal`, `GET
    /api/data-control/check/order-steps-beyond-total`,
    `OrderStepsBeyondTotalModal`): a count line ("2 order steps") and one
    row per step, "order name · media entry name" linking to the order in a
    new tab, where the step's range is edited, above "episode 3–14 / total 12"
    (the unit, the range, `—` for an open end, and the media entry's
    total). With none, "Every order step's range is within its media
    entry's total."
  - **Sequels Not Linked** (`checkSequelsNotLinked`, `GET
    /api/data-control/check/sequels-not-linked`, `SequelsNotLinkedModal`): a
    count line ("2 neighbouring season pairs with no relation") and one row
    per pair - the franchise, linked to its page, with the media type, then
    the earlier and the later media entry, each linked to its detail page.
    With none, "Every neighbouring season pair is related."

  A gated type's media entries are left out for a session that cannot see
  the type twice over: the server does not list them, and the pop-up
  filters with `visibleByType`. A franchise or series carrying a label the
  session's mode hides is left out by the server. None of the three
  structure checks is part of Find Duplicates, which compares media entries
  with no franchise with each other but does not list them. The relation
  checks link and delete nothing - the fix is made on `/relations`.
  None of the checks is a Calculate All step; Calculate & Review counts
  every one.
- **Announcements.** Create / edit / delete the dashboard board
  (`/api/announcements/`; title is the identifier — see api.md). The card is
  `AnnouncementBoard` beside `AnnouncementEditor`
  (`components/dashboard/`), the same editor the admin's dashboard draws, and
  both read the `["announcements"]` query, so a write on either page
  refreshes the other. Drawn only for `has("manage.announcements")`, the key
  the writes ask — the admin and super both hold it beside
  `manage.pipelines`.
- **Current season.** Shows the stored season (`/api/system/config/current_season`,
  `"FAL 2026"`), or "Not Set", with two buttons:
  - **Next (`<season>`)** sets the season after the stored one, named on
    the button; `FAL` rolls over into `WIN` of the next year. With nothing
    stored, or a stored value not in the `"CODE YYYY"` form, it sets the
    season after today's, by calendar quarters (`followingSeason` in
    `lib/season.js`).
  - **Set manually** opens a pop-up with a season select (`WIN`, `SPR`,
    `SUM`, `FAL`) and a year input, starting on the stored season (or the
    one Next would set); **Set** saves `"<CODE> <YEAR>"` and closes it.

  The server accepts only that form, a 422 otherwise. Neither button writes
  to the Data Control Log.
- **Exchange Rates** (`FxRatesEditor.jsx`). The rates the game spend block on
  `/statistics` converts with (`/api/fx-rates`), for USD, TWD and JPY only
  (`FX_CURRENCIES` in `config/fieldOptions.js`): a Base select, an As of date
  (today whenever the rates are edited) and one box per currency other than
  the base, which converts to itself. A rate is how many units of that
  currency one base unit buys. A box left blank is saved as no rate, and
  spend recorded in that currency is left out of the converted totals. A rate
  stored for any other currency is not shown, and the next save drops it.
  A save the server refuses is a red toast with the server's message.
- **Data Control Log.** The runs from `GET /api/system/logs`, paged on the
  server ten at a time (`limit=10&offset=…`); the footer's **Total Logs**
  is the `X-Total-Count` header, every run. Each row: action, trigger
  (Manual, or Auto for the nightly Backup, the Backup ending Fill All /
  Replace All and the Calculate All after a Fill, Replace or Pull), time and
  status, the error as the Failed status's tooltip, the failed count as a
  Partial one's and the reason as a Skipped one's (a Pull tab left out for
  want of `admin.authz`). A batch
  run (Fill All, Replace All, Pull All, Calculate All, Calculate & Review) is one row; the operations it ran are not listed beside it. Each row's
  **Details** button, which names the run's operation count, opens
  `LogDetailsModal` (`components/modals`), which reads
  `GET /api/system/logs/{id}` and lists each operation's trigger, time, how
  long it took (blank for a row that recorded no start) and status: every
  Fill or Replace of a type and the Backup a Fill All or Replace All ends in,
  every tab of a Pull All, or every step of a Calculate All. Beneath each
  operation go its error and its stored details, one labelled list per kind
  (`lib/logDetails.js`): failed entries, unread tabs, unresolved references,
  ambiguous links, entities created from the sheet, skipped tabs and each
  Calculate All step's notes and counts. A run's own error and details go
  above the list. A row that ran no operations lists itself. Escape or Close
  dismisses it. A row's × asks to confirm, as Clear Old does, then deletes it with its operations and reloads the
  page (the one before it, when that was the page's last row), and **Clear
  Old** keeps the ten newest runs and returns to page 1.

## /data-history (`DataHistory.jsx`)

Two lists, each eight to a page:

- **Recent adds and edits** - `GET /api/system/history`, the newest 50 adds
  and edits across every media type, group (collection, franchise, series)
  and entity (studio, publisher, person, character), newest first, one list
  from the server. Each row: time, Added or Edited, type, CN and EN name; a
  row opens the record's page (`entityPath(route, …)`). Not filtered by the
  viewer's mode, so the admin account sees it too.
- **Recently deleted records** - `GET /api/system/deleted`, the newest 50
  rows of `deleted_record`: the groups, media entries and entities (person,
  character, character identity, studio, publisher) deleted by Delete, a
  merge's loser, Remove Uncast or Clean Orphans; a deleted identity shows its
  character, a deleted entry its franchise and series. A row's × asks to
  confirm, then deletes it (`DELETE /api/system/deleted/{id}`), and **Clear Old** keeps the five
  newest.

## /request-inbox (`RequestInbox.jsx`)

The handler's side of requests and reports
([../systems/requests.md](../systems/requests.md)). The route asks
`manage.requests` — super and the admin, each by lock — and so does its
**Inbox** row, which sits in the System tab with its own `requires`.
Data: `useRequestInbox(status)` from `api/mutations/useRequestMutations.js`
(`GET /api/requests?status=`, key `["requests", "inbox", status]`).

- **Status filter**: Open, Done, Declined, All, as `aria-pressed` buttons
  around a `Chip` (brand when chosen, ink otherwise — the `/images` filter
  pattern). The page opens on Open.
- **Table**: kind, who filed it ("deleted account" when `author_username` is
  null), what it is about (`RequestTarget`, as on My requests), description,
  remark, status, response, who handled it and when, and the filing date.
- **Done** and **Decline** on an open row open `ConfirmModal` holding an
  optional response textarea, then `PUT /api/requests/{id}/status` with
  `{status, response}` (an empty response is sent as null). **Reopen** on a
  done or declined row sends `{status: "open"}` straight away, which lets the
  author edit the request again.
- **Delete** asks in `ConfirmModal` (danger) before `DELETE
  /api/requests/{id}`; the server keeps no other record of it.
- Every write invalidates the `["requests"]` prefix, so the inbox and My
  requests refetch together. Outcomes are toasts.

`GET /api/requests/summary` has no page yet; it is there for the dashboard.

## /needs-work (`NeedsWork.jsx`)

待補充 Needs Work: every media entry and group the session may see whose data
is not complete yet - a sequel not added, names missing, an official name not
released. The route
asks `manage.requests`, the inbox's key - super and the admin - and so does
its **待補充** row in the System tab. Server side:
[../api.md](../api.md#needs-work--apineeds-work).

- **Data**: `useNeedsWorkList()` (`GET /api/needs-work`, key
  `["needs-work", "list"]`) from `api/mutations/useNeedsWork.js`. Every write
  invalidates the `["needs-work"]` prefix, so the page, the editor control
  and the detail-page badge refetch together.
- **A section per common note, then Other, then No note**
  (`needsWorkSections` in `lib/needsWork.js`, over the server's
  one-group-per-note list and `useNeedsWorkCommonNotes()`). A note equal to
  one of the `Needs Work Note` option values gets its own section, in the
  option's sort order; a common note no mark carries has none. Every other
  note - custom text - goes into one **Other** section, its rows in the
  server's order (so marks sharing a custom note stay adjacent), and only
  that section has a **Note** column showing each row's own note. The marks
  with no note come last, in **No note**. The page waits for both reads; if
  the common notes fail to load, every noted mark is listed under Other.
- Each section is a table of type (a `Chip`, brand for a tier), name (a link
  to the owner's page - a series too, at `/series/<uuid>`), the note in
  Other, and when it was marked. A common note's heading is drawn in
  `text-text`, Other's and No note's in `text-text-faint`.
- **Edit note** opens `ConfirmModal` with the note field
  (`NeedsWorkNoteInput`, below), then
  `PUT /api/needs-work/{owner_type}/{owner_id}` with `{note}` - a
  blank note is sent as null and lands the row in No note; a common note
  moves it to that note's section, any other note to Other.
- **Clear** asks in `ConfirmModal` (danger) before `DELETE
  /api/needs-work/{owner_type}/{owner_id}`.
- Empty: "Nothing is marked", pointing at the badge on a record's page and at Add and Modify.

The page is not narrowed by the viewer's access mode: the admin, who reaches
no catalogue object, reads every name too
([../authorization.md](../authorization.md#accepted-residuals)). A row's link
still answers 404 for a session that may not see the owner.

A mark is set in three places: on `/add`, as a field of the form saved by
the create (below); on `/modify`, as the same field of the editor's form,
saved by **Save** (below); and from the **badge** on its own page. This page
changes its note and clears it. The badge
(`components/needs-work/NeedsWorkBadge.jsx`) sits on the fifteen owner
pages - the twelve media detail pages and the collection, franchise and
series hubs - beside **Report a problem**: a danger `Chip` reading 待補充 and
the note while the owner is marked, a dashed **+ 待補充** `Chip` while it is
not. Either opens a popover holding `NeedsWorkControl`, which writes the
mark the moment it is toggled, and a link here; a click outside it or Escape closes it. It is drawn
only for a `manage.requests` holder, once the mark has been read; it asks
`GET /api/needs-work/{owner_type}/{owner_id}` for nobody else.

**The note field** (`components/needs-work/NeedsWorkNoteInput.jsx`) is the
same in all three places and in this page's Edit note: the values of the
`Needs Work Note` option category - common notes, curated on the System
Option tab's Common Options sub-tab - as `QuickPicks` chips ("Common
notes"; clicking the pressed chip clears), above a `SuggestInput` offering
the same values and nothing else. The notes other marks carry are not
suggested: a note typed that is not a common note is stored as typed, and
is never added to the category.

## /add (`Add.jsx`)

A two-level tab bar (`config/adminTabs.js`): **Entries** (anime, anime movie,
movie, TV show, cartoon, manga, book, comic, game, and the gated h-comic,
h-game and hentai, each for a session that can see it), **Structure** (collection,
franchise, series, quote, meme), **Entity** (studio, publisher, person,
character) and **System** (system option, alias). Each
tab is a form component in `pages/add-tabs/`; the page owns the state objects,
submit handlers and the shared modals.

**Every image has a focal point.** Each entry, person, character, studio and
publisher form's `ImagePicker` carries the image's focus beside its key
(`cover_image_focus`, `photo_focus`, `logo_focus`), so **Adjust position &
zoom** opens `FocusPicker` and the chosen point, zoom or fit is saved with
the rest of the form, on Add as on `/modify`. Picking, uploading or removing an image clears
it to null in the form, matching the server, which resets the focus whenever
an owner's picture changes. A cast row's photo has its own `photo_focus` the
same way.

**Restricted sources start prefilled.** A new entry's Sources block starts
with one restricted row for every name its type prefills, and the restricted
name field suggests all of that type's names as you type (`SuggestInput`,
over `lib/restrictedSources.js`). The names are fixed in code; which of them are
prefilled is picked per type on `/defaults`, and the table below is the
built-in pick. The names are suggestions, not a vocabulary: choosing one only
fills that row's text, which can still be edited for this entry, and any
other name is accepted.

| Type | Prefilled (built-in) | Offered as well |
| --- | --- | --- |
| anime, anime movie | `Gimy`, `Anime1` | - |
| movie, TV show, cartoon | `Gimy` | - |
| manga | `漫畫櫃 (電腦版)`, `漫畫櫃 (手機版)`, `漫畫人` | `包子漫畫` |
| book | - | `bili嗶哩輕小說`, `無限輕小說`, `無限小說`, `輕小說文庫`, `真白萌`, `和圖書`, `小說狂人`, `全本小說` |
| comic | `BatCave` | `GlobalComix`, `Read Comics Online` |
| game, h-game | - | - |
| h-comic | `禁漫天堂`, and six more on KR (below) | - |
| hentai | `Hanime1` | - |

Modify starts from the entry's stored rows and adds nothing, but the editor's
**Prefill suggested** button adds whichever prefilled names are missing. The
restricted rows a new entry starts with are always the pick's: a `sources`
default set on `/defaults` supplies the main, reference and other rows, and
none of its own restricted rows.

The **System** group holds the vocabulary tables themselves rather than
anything a visitor browses. System Option moved here out of Structure, which
had come to mean "grouping tiers plus a vocabulary editor"; Alias is new.

The **Entity** group holds things that are credited *on* entries rather than
being entries: studios, publishers, characters, and the people credited as
director, producer, composer, author or illustrator. Both were sub-tabs of System Options and both
moved out once each became a public entity with pages of its own. They are in
`FORM_TABS`: an entity is not a media entry, but each has an Add form whose
starting values are configurable on `/defaults`. Only options, alias, quote
and meme are excluded — those four have no factory in
`config/formFactories.js`.

**Paused at** (`time_fin`) is a free-text input in the My Tracker section of
the six watching types' forms - beside the episode pair on anime, TV show,
cartoon and hentai, under status and rating on movie and anime movie. It
posts as typed, a blank as `null`; the server strips it and clears it when
`ep_fin` goes up or down or the entry becomes Completed, and the Modify form's echo
of the stored value does not count as a new one
([business-rules.md](../business-rules.md#a-paused-position-is-cleared-by-progress)).
It takes no default and auto-fill never copies it (`defaultable: false`,
`autofillable: false` in `fieldMeta.js`): it is one viewer's place in one
work.

**Genres & Labels.** Anime, anime movie, movie, TV show, cartoon, manga,
book and comic each carry a **Genres & Labels** section — Genre Main, Genre
Sub and Label — drawn by `forms/GenreLabelFields.jsx` after Information
(`GENRE_LABEL_TYPES` in `lib/genreLabelFields.js`). Each picker offers only its
category's values scoped to that type or to no type, so a genre added on a
manga is not offered on a movie; game keeps its own Genre, Theme and Label,
the Label scoped to `game`. The
three are tags on the credits endpoint (`CREDITS_FIELD_MAP` in
`lib/payloads.js`), so Modify prefills them from `GET /api/credits` and the
save writes them with the other tags, in the media entry's one request. A
typed value that does not exist yet is created by that save, scoped to the
type (`add_new_tag_values` in `app/services/domain/record_save.py`). A typed
value that exists but is scoped to other types only — 奇幻 typed on a movie
while it is a manga genre — is widened instead: the save adds the type to its
scopes. Widening is additive and never touches an unscoped value, which is already
offered everywhere and would be narrowed by gaining a scope. Auto-fill from an existing entry copies Genre Main and
Genre Sub, as anime's does, and not the label.

Below the three pickers, **Replace genres & labels from…** (`forms/TagReplace.jsx`)
lists the other media entries of the form's series, then of the rest of its
franchise, of the same type; picking one overwrites all three fields with that
media entry's tags as they are stored now - read afresh at the pick, so a media
entry saved a moment ago on this page gives its saved tags - clearing any it
has empty, and nothing is saved until the form is. Beside it, **Compare with…**
offers the same media entries and replaces nothing: once one is picked, each
field shows that media entry's tags and this form's current, unsaved ones as
read-only chips in three runs, **Shared**, **Only here** and **Only there**
(`forms/TagCompare.jsx`). The comparison follows the form as it is edited, and
is dropped when the franchise, the series or the media entry being edited
changes, when the compared media entry is no longer offered, or on the picker's
blank option. Game offers both for its Genre and Label, and h-game, h-comic and
hentai for their genres, as **Replace genres from…** and **Compare genres
with**; a game's theme is in neither.

**Data loaded on mount.** Collections, franchises and series (read by every
tab's pickers and by `buildAutofillPatch`), the form defaults and the
suggestion sources — all started together, in one wave.

### Every entry needs a name

The server refuses any write that would leave an entry with no name at all
(422, "<A/An> <Label> entry needs at least one name.";
[business-rules.md](../business-rules.md#every-entry-needs-at-least-one-name)).
The forms check the same rule before sending, Add and Modify alike: Save
(and Modify's Save & Replace) refuse a form whose name fields are all blank,
before anything is sent - before a franchise or series is quick-created for
it, too - with the yellow toast "<A/An> <Label> entry needs at least one
name." ("A Movie entry ...", "An H-Comic entry ..."), the server's wording
(`entryNameRefusal`, `lib/naming.js`). Any one name counts, in any of the
type's name fields: `entryHasName` checks every column `NAMING_CONFIGS` lists
for the type - EN, CN and Alt on movie, TV show, cartoon and comic; EN, CN,
JP, Romaji and Alt on the other AniManga and game types; and JP and KR both
on h-comic, whichever its region shows - and a value of only spaces is blank.

**A franchise is required** the same way, on every media type: a form whose
franchise is neither picked nor typed is refused with the yellow toast
"Franchise is required." (`franchiseMissing`, `lib/entrySave.js`), and the
server refuses an Add or Modify that would leave the media entry with no
franchise with the same words (422).

On either page, a 422 that comes back anyway is shown as the server's
message as text (`errorMessage`, `api/client.js`), not the raw JSON detail.

### Entry form layout

Each of the twelve media types has **one form body**, shared by its Add and
Modify tabs. `pages/add-tabs/<Type>AddTab.jsx` exports `<Type>FormBody` (every
field below the franchise pickers) and `<Type>LineageFields` (the franchise and
series pickers: `FamilyLineageFields` with the type's franchise filter); its
default export is the Add wrapper, and `pages/modify-tabs/<Type>ModifyTab.jsx`
imports both. So the two pages show the same fields, in the same order, with
the same labels, and a field added to one appears on the other.

**The franchise and series pickers rank what is typed**: an exact name match
first, then names starting with it, then names containing it (ComboBox
`rankMatches`). Within each rank the franchise or series with more entries
comes first, because `useEntryLists` holds those two lists sorted by the
server's `entry_count`, highest first (`busiestFirst`; ties keep A-Z). The
same order reaches every franchise and series picker on Add, Modify and
Delete.

**The marks section** opens both pages: one card (`FormMarksSection`,
styled like the editor card) drawn by `Add.jsx` and `Modify.jsx` rather than
by the bodies. It holds, in order, each piece only on the tabs that have it:

- **the flags** (`EntryFlags`, the twelve media types) — one checkbox each,
  labelled **Pin to dashboard** (`is_pinged`), **Plan Next** (`watch_next`,
  `read_next`, `play_next`) and **Redo** (`to_rewatch`, `to_reread`,
  `to_replay`). Which a type has is `ENTRY_FLAGS` in `config/entryFlags.js`:
  cartoon has no Redo, and the gated types have no pin. They are fields of
  the tab's form and save with it;
- **待補充** (`NEEDS_WORK_OWNER_TYPES`: the twelve media types and the three
  tiers) — see "待補充 Needs Work" under each page below;
- **the data completeness tier** (Modify only, the twelve media types) —
  see "Data completeness" under /modify below;
- **the content labels** (`LABELLABLE_TABS`; on Modify, once the open record
  has an id).

So a collection, franchise or series tab shows 待補充 and the labels only,
and a tab with none of the three (options, the entity tabs) draws no
section.

The pages differ otherwise only in their wrappers and in `ownerId`:

- **Add wrapper** — a card holding the auto-fill box (`EntryAutofillSearch`)
  and the type's external search box(es), then the **Titles & Naming** header,
  the lineage fields and the body. The marks section sits above this card.
- **Modify wrapper** — the **Titles & Naming** header, the lineage fields, the
  body with `ownerId` (the open entry's `system_id`), then **Structured
  Notes**. Above the card, drawn by `Modify.jsx`: the marks section under the
  Back bar, then the franchise ribbon.
- **`ownerId`** is the only thing a body does differently between the pages:
  it goes to `ImagePicker` (and decides whether an upload is held as
  `pending_image_id` until the entry exists), to `CastEditor`'s `entryId`, and
  to `useTagSources` / `GenreLabelFields` as `entryId`, so a media entry is
  never offered as its own source. Game and h-game also pass the entry to leave out
  of their Base Game picker. There is no mode flag.

What stays in the pages, never in a body: Add's name requirement and the
duplicate warning; the type a new franchise
is created as; enrichment; content labels; the starting state (`freshForm`
plus `/defaults` on Add, `<type>ToForm` on Modify); and h-comic's Add-only
region updater, which re-suggests restricted sources.

**One save body per type, too.** Add's `submit<Type>` and Modify's
`save<Type>` build the entry body through the same function in
`lib/payloads.js` (`<type>FieldsPayload`, or `buildAnimePayload` /
`buildAnimeMoviePayload`), then add the franchise and series ids they
resolved, so a field added to a form is added to one payload, not two. A
blank finished count — episodes watched, manga's volumes, pages and chapters
read, book's volumes, arcs and chapters read, comic's issues read, h-comic's
pages or chapters read — is sent as `null` ("not recorded") from both pages,
on every type.

**Sections**, in the detail page's order, with the same title and icon on
every type; a type leaves out what it lacks:

1. **Titles & Naming** (`fa-tag`) — h-comic's serialization status and
   region first; franchise | series
   (anime movie: franchise only); names, CN always top-left: `cn | en`, then
   `roman | jp` where the type has them (h-comic: its region's JP or KR name),
   then `alt` full width. The romanised name is labelled **Romaji** everywhere.
2. **Scores** (`fa-star`) — MAL and AniList, IMDb, or Metacritic. A TV show or
   cartoon has two IMDb fields: **IMDb Rating** (hint "this season's avg ep
   score") and **IMDb Show Rating** (hint "all seasons"). MAL and AniList
   (`MalAnilistScores`) are two rows: MAL Rating | MAL Rank, then AniList
   Rating | AniList Rank | AniList Popularity Rank.
3. **My Tracker** (`fa-chart-bar`) — status | my rating (| usefulness on the
   gated types), each progress count beside its total (`ep_fin | ep_total`,
   `ch_fin | ch_total`, …), Paused at and the type's extras. The flags are
   not here: they are in the marks section.
4. **Information** (`fa-info-circle`) — classification, status, release dates,
   lone totals and lengths.
5. **Genres & Labels** (`fa-tags`; **Genres** on the gated types, which carry
   no Label), with the **Replace … from…** picker below; h-game adds
   **Presentation** (`fa-layer-group`).
6. **Production** (`fa-pen-nib`) — the studio, publisher and people credits.
7. **Cast** (`fa-users`).
8. Type extras — **Prices** and **Copies** (game, h-game), **Read Order**
   (comic), **Units** (book). The game form is the one exception to 7 before
   8: its **Cast** comes after **Copies**, by the owner's choice.
9. **Links & Sources** (`fa-external-link-alt`) — each external id beside its
   link, the official or exclusive source, then the Sources editor.
10. **Cover** (`fa-image`).
11. **Structured Notes** — Modify only.

`SectionHeader` carries its title as `data-form-section`, and
`pages/add-tabs/FormLayout.test.jsx` renders every type's Add and Modify tab
and asserts the section order and that both pages label the same fields in
the same order.

### Suggestion order

The tags fields of the Add and Modify forms (one `MultiSelect` each) order
their suggestions by **appearances**: how many entries of the form's media
type use the value, most first, ties alphabetical. The counts are
`GET /api/credits/usage`, fetched once with the suggestion sources
(`fetchAllSources`) and refetched only when those are; typing never asks the
server anything. The tab gets the bag with its media type attached
(`withMediaType(sources, activeTab)`), and `lib/suggestionOrder.js` picks the
counts.

| Field | Values from | Ordered by |
| --- | --- | --- |
| Studio (anime, anime-movie, game, h-game, hentai), manga's Anime Studio | `/api/studio/`, every studio | studio credits on entries of the type — anime for manga's Anime Studio, since it names the adaptation's studio |
| Distributor / Publisher | `/api/publisher/?scope=<type>` (only publishers whose scope names the type) | publisher credits on the type |
| Director, Producer, Music / Composer, and every other person field | `/api/person/?role=&scope=<type>` | credits **in that role** on the type |
| Genre Main, Genre Sub, Label, Game Genre, H Game Genre, the three H genres | `/api/options/`, by category | `media_tag` rows on the type, any field |
| Every other vocabulary (platforms, imprints, themes …) | `/api/options/`, by category | unchanged: the vocabulary's own `sort_order`, which an admin curates |

**A studio field scopes its empty box.** Before anything is typed it offers
only the studios credited on a visible entry of the form's type
(`getIdleSourceValues`): a studio that has only made hentai is not offered on
an anime with an empty box. Typed text searches **every** studio, so that one
is a few letters away. Publishers and people need no such rule — their lists
are already narrowed server-side by `publisher_scope` and `person_role`, so an
out-of-scope one is not offered even when typed.

**Typed text** ranks the matches exact, then prefix, then contains (on the
same punctuation-blind match `MultiSelect` always used), keeping the
appearances order inside each tier — so on an anime, "st" offers the studios
starting with it, most-credited first, then those merely containing it, and an
uncredited studio last within its tier.

When the counts cannot be read, every list keeps the order its endpoint gave
it and a studio field offers every studio. `/defaults` reads the same bag
without a media type attached, so only its fields whose descriptor names a
type (people, publishers, scoped vocabularies) are ordered this way, and its
studio fields are not narrowed. The library, search and header search pages
never read the counts.

**The twelve media lists are fetched per tab**, by `hooks/useEntryLists.js`: the
visible tab's list goes out first, and another tab's list is fetched the first
time that tab is opened and never again. Which lists a tab reads is
`config/adminEntryLists.js`. Every list, the three eager ones included, still
carries `limit=2000` — the API
default of 500 would silently truncate the auto-fill search.

**The page paints once the sources are in**, not once every list is. While a
tab's own list is still arriving its auto-fill box is disabled and says so,
because an enabled box searching an empty list would report "no matches" for
entries that do exist.

**Form defaults.** A fresh form comes from `freshForm(type)`
(`config/formFactories.js`) merged with the admin's saved defaults
(`hooks/useFormDefaults.js`, `GET /api/form-defaults/`). The config is the
form-defaults query, the one `/defaults` and Modify read too: the page loads it
with `loadFormDefaults` inside the same `Promise.all` as `fetchAllSources()`,
and seeds every form from it before the spinner lifts, so no form paints with
built-in values first. A config still fresh in the cache - `/defaults` opened a
moment ago, or saved - is used without a request. One that cannot be read (an
error status, or a body that is not JSON) means the built-ins.

**Notes for the entry just added (every media tab).** Notes hang off an
entry's `system_id`, so the form cannot hold them before the entry exists.
Once a media submit succeeds, the page keeps the created row beside the
"Added" banner and renders `add-tabs/AddedEntryNotes.jsx` under it: the same
`NotesTemplate` the Modify tabs embed, pointed at the new entry, so every
section that type has is listed and each saves on its own. For h-comic and h-game the created row feeds
`owner_where`, and the viewer's own 亮點 Highlights group order, which a
holder of `self.personal_notes` saves by a header drag through
`PUT /api/me/highlight-group-order/{system_id}`. Each section's write
controls follow its scope, as on the detail pages: an admin adding an entry
writes the catalogue sections and reads the personal ones. The panel shows only on the tab the entry was added from, is
replaced by the next media add, and goes when the banner is dismissed or a
non-media row (collection, person, …) is added.

**Autofill search box (anime, anime movie, movie, TV show, cartoon, manga,
book, comic, game, h-comic, h-game, hentai).** Typing filters that tab's list
client-side; picking a row copies its fields into the form (`lib/autofill.js`,
driven by `config/formFields/fieldMeta.js` and the auto-fill ticks on
`/defaults`). Nothing is fetched from external APIs by this box. Every tab
draws it with `EntryAutofillSearch`, which holds its own query and dropdown,
and hands a pick to its `apply<Type>EntryAutofill` handler, built in `Add.jsx`
by `applyEntryAutofill(setForm, type)`. On h-comic a
copied region carries the untouched suggested restricted sources over to it
(`mergeHComicAutofill`), as choosing the region by hand does, unless the
sources were copied too.

**External search box.** Directly below the auto-fill box (and, on the person
and character tabs, the only box), `components/forms/ExternalSearchBox.jsx`
links the new entry to its record on an outside source. Which source each tab
searches, and what a pick writes:

| Tab | Source | Endpoint (`api/endpoints.js`) | Writes |
| --- | --- | --- | --- |
| Anime | MAL | `anime.searchMal` | `mal_id`, `mal_link`, blank `anime_name_roman`, then the MAL prefill (below) |
| Anime Movie | MAL (Movie and ONA) | `animeMovie.searchMal` | `mal_id`, `mal_link`, blank `anime_movie_name_roman`, then the MAL prefill |
| Manga | MAL (no novels) | `manga.searchMal` | `mal_id`, `mal_link`, blank `manga_name_roman`, then the MAL prefill |
| Book | MAL (light novels and novels) **and** Open Library, two boxes | `book.searchMal`, `book.searchOpenLibrary` | MAL: `mal_id`, `mal_link`, blank `book_name_roman`, then the MAL prefill; Open Library: `openlibrary_id` (a string), `openlibrary_link`, blank `book_name_en` |
| Movie / TV Show / Cartoon | TMDB | `movie` / `tvShow` / `cartoon` `.searchTmdb` | `imdb_id`, `imdb_link`, blank `*_name_en`, after a resolve (below) |
| Comic | Comic Vine, **on Enter** | `comic.searchComicVine` | `comicvine_id`, `comicvine_link`, blank `comic_name_en` |
| Game / H-Game | IGDB | `game.searchIgdb` / `hGame.searchIgdb` | `igdb_id`, `igdb_link`, blank `game_name_en` / `h_game_name_en`, then a blank CN and JP name from IGDB (below) |
| Person / Character | MAL | `person.searchMal` / `character.searchMal` | `mal_link`, blank `name_jp` from the native name, blank `name_en` from the name in western order |

Every search answers the same rows (`external_id`, `link`, `title`,
`title_alt`, `year`, `detail`, `cover_url`), so one component draws them all:
cover (or a placeholder block), title, second title, year and a detail line.
As-you-type it debounces 350 ms, fires nothing under two characters, and marks
an in-flight answer cancelled when the term changes, so a slow reply to an
earlier query never overwrites a newer one. Enter never submits the Add form
from the box. A failing source answers 502 with a human `detail`, which the
dropdown shows (a network failure gets a generic line); "No matches" is shown
only for a genuine empty answer. **Comic Vine searches on Enter only**
(`submitOnEnter`, with a hint under the box): it allows 200 requests an hour.

The box never touches form state; a pick goes to a handler built in `Add.jsx`
from `lib/externalPick.js`. `makeExternalPick` writes the id (an integer for
MAL, IGDB and Comic Vine, a string for Open Library and IMDb), the link and
the one name column the table names, each **only where the form holds
none**, and toasts "Linked to <source>: <title>". A form already linked to a
different record of that source - an id that is not the picked one, or a link
to another page (`pickConflict`; scheme, `www.`, query, fragment, a trailing
slash and a trailing slug are ignored when comparing links) - is left as it
is, and a yellow toast says "Already linked to <source> <held> - clear it
first to link another." A form holding one half of the picked record (its id
or its link) gets the other half. The name column is the
column the source's title actually is: MAL's `title` is the romaji one.
Person and character take their pick through `makeEntityMalPick`: MAL's
native name into a blank `name_jp`, and MAL's `title`, family-name-first
("Hanazawa, Kana"), turned to western order ("Kana Hanazawa"; a name with no
comma or with several stays as MAL wrote it) into a blank `name_en` - no
further request. On the person form the English name is skipped when the
four names would then be another person's (the person table is unique on the
four together, `personNamesTaken` over `GET /api/person/`), with a yellow
toast saying so; the link and the Japanese name still land. Person and
character forms carry only `mal_link`; the server derives `mal_id` from it on
save and, on the create, fills names and photo from MAL then, whatever role a
person holds. The person form also
carries an **IMDb Link** field under **MAL Link** (`imdb_link`, placeholder
`https://www.imdb.com/name/...`, no picker): the server derives `imdb_id`
from it and, after MAL, fills what is still blank — the English name, the
photo, and the gender when TMDB says male or female — from TMDB.

**A MAL pick on anime, anime movie, manga and book prefills the form.**
On a form already linked to a different MAL record it writes nothing, fetches
nothing and shows the "Already linked" toast. Otherwise
`makeMalPick` writes the id, link and romaji name at once, as above, then
fetches `GET /api/<type>/mal-prefill/{mal_id}` (`endpoints.<type>.malPrefill`)
and merges the answer into **only the fields the admin has not filled**: a
field that is `null`, empty or whitespace, or that still holds the type's
starting value (`freshForm`, so a `/defaults` value or anime's `airing_status`
"Not Yet Aired"). A value the admin typed or changed is never replaced. The answer carries what
the type's MAL autofill would write (dates, status, totals, ratings, airing
type and season; an anime movie's length and release type, which replaces only
the form's untouched `Cinema` - MAL's ONA is `ONA`, any type but Movie
`Other`), MAL's English and Japanese titles, its synonyms as the
alternative name, and the studio or author
credits as comma-joined names; the field list per type is in
[api.md](../api.md#mal-prefill). An answer that arrives after the admin picked
another result - the form's `mal_id` has moved on - is dropped. On success the
toast says how many fields were filled; when the prefill fails, the id and
link stay and an error toast says the details could not be loaded. Every other
source's pick copies nothing beyond its id, link and name: the rest is the
enrichment that runs after the create (see **Submit**), or, for a person or
character, the create's own MAL autofill. The IGDB pick is the one other
exception (below).

**An IGDB pick on game and h-game fills the CN and JP names.**
`makeIgdbPick` (`lib/externalPick.js`) writes the id, the link and the
English name at once, exactly as `makeExternalPick` does - only where blank,
and nothing at all, with the "Already linked to IGDB …" toast, on a form
already linked to a different IGDB game, in which case nothing is fetched
either. It then calls `GET /api/game/igdb-names/{igdb_id}` or
`/api/h-game/igdb-names/{igdb_id}` (`endpoints.game.igdbNames` /
`endpoints.hGame.igdbNames`), which answers `{name_cn, name_jp}` - the
Traditional Chinese and Japanese names IGDB holds, either `null`
([api.md](../api.md#igdb-names); the rule is in
[external-sources/igdb.md](../external-sources/igdb.md#cn-and-jp-names-for-a-pick)).
Each goes into the form's CN field (`game_name_cn` / `h_game_name_cn`) or JP
field (`game_name_jp` / `h_game_name_jp`) **only while that field is blank**;
a name the admin typed is kept. The green toast says what was filled:
"Linked to IGDB: <title> (CN and JP names filled)", "(CN name filled)",
"(JP name filled)", or "(no CN or JP name filled)" when IGDB held neither or
both fields were already filled. An answer that arrives after the admin
picked another game - the form's `igdb_id` has moved on - is dropped with no
toast. When the request fails (a 404 or 502, or the network), the id, link
and English name stay and an error toast says "Linked to IGDB: <title>, but
its CN and JP names could not be loaded." followed by the server's `detail`
when there is one. The picker search itself asks IGDB for no names, so the
extra request is spent only on the picked result.

**TMDB picks resolve before they write.** Movie, TV show and cartoon rows are
keyed by IMDb, and a TMDB result's `external_id` is a TMDB ref (`movie/603`,
`tv/1399`; a person's is `person/6384`). `makeTmdbPick` first calls
`GET /api/<prefix>/tmdb-imdb-id?ref=<ref>` (`endpoints.<type>.tmdbImdbId`)
and only on `{imdb_id, imdb_link}` writes the two fields, under the same
rules: only where blank, and nothing on a form already holding a different
IMDb id or link ("Already linked to IMDb ..."). A 404 (TMDB holds no
IMDb id) or a 502 writes nothing and shows an error toast telling the admin to
enter the IMDb link by hand.

**Comic Vine writes `comicvine_id` too.** The save path does not derive it
from `comicvine_link` (only Fill does), so the pick sets it, the form carries
it (`defaultComic`; hidden on `/defaults`) in a **Comic Vine ID** input beside
the link, and both pages send it as typed, with or without a link.

**Franchise / series pickers.** `ComboBox` over the loaded lists, narrowed to
the type's franchises (`FamilyLineageFields`; the rule per type is in
[business-rules.md](../business-rules.md)); the Series picker offers only the
series under an offered franchise, or under the picked one, or none while a
new franchise is typed; a series picked with the franchise blank fills the
franchise with its parent. Both pages build
one series list with `seriesPickerItems` and hand it to every tab;
`ComboBox.onSelect` receives `(id, label)`. Text typed that matches no
existing group is kept, and the save creates the group before it writes the
entry.

**The duplicate warning.** Every media type's Add save and Modify save asks
`useDuplicateWarning` (`hooks/useDuplicateWarning.jsx`) once the form's own
checks pass and before any franchise or series is created; so do the
Collection, Franchise and Series tabs' Add and Modify saves. It posts the
form's name columns (`config/namingConfigs.js`) to `POST
/api/<type>/name-matches` (a group's to `POST /api/<tier>/name-matches`),
which answers the other records of the type or tier sharing any name with
them - each Alt piece a name of its own, case, width, spaces and punctuation
ignored, nothing else compared; Modify sends the record's own `system_id` so
it never matches itself. No match saves straight on. A match shows
`DuplicateWarningModal` ("Potential Duplicate"): each match with its
franchise and season (a series with its franchise), and **Proceed Anyway**
or **Cancel**. Cancel stops the save with nothing written; Proceed Anyway
carries on as though nothing had matched. A check that fails lets the save
go on: the warning only asks. The rule is
[business-rules.md](../business-rules.md), section 9.

**Creating the missing franchise and series.** Every media type's Add save
and Modify save, the Series tab's Add and Modify saves (for their franchise)
and the Franchise tab's (for its collection) go through `useGroupQuickCreate`
(`hooks/useGroupQuickCreate.jsx`). For each collection, franchise or series
the form names by typing rather than picking, in that order:

1. **The match check.** The new group's names are posted to `POST
   /api/<tier>/name-matches`. A franchise match counts only when it is of
   the new franchise's family (`franchiseMatchesOfFamily`; a franchise with
   no implied type - the Series tab's - keeps every match); a series match
   only when it sits under the franchise the series goes under
   (`seriesMatchesUnder`), so a series under a franchise this save just
   created has none. A check that fails counts as no match.
2. **On a match**, `GroupMatchModal` ("Existing franchise", …) lists each
   match - a franchise with its type, a series with its franchise - and
   asks: **Use existing** (one button per match) points the form at that
   group and creates nothing; **Create new** goes on to step 3; **Cancel**
   stops the save.
3. **The create dialog**, `GroupCreateModal` ("Create new franchise",
   "Create new series", "Create new collection"), confirms the group and
   creates it.

When both a franchise and a series are new, the franchise's questions come
first and the series' only after the franchise is settled. A new franchise
with an existing series is refused before anything is asked ("That series
belongs to another franchise"). The create dialog:

- **The names that will be used, editable.** Each dialog shows its group's
  five name fields (EN, CN, Roman, JP, Alt), filled from the record's names
  (`entryGroupNames`, `lib/groupQuickCreate.js`): a franchise and a series
  from all five of the media entry's names, the Series tab's franchise from
  the series' names, the Franchise tab's collection from the franchise's.
  A name the type does not carry starts blank. Confirm stays disabled while
  the group has no name at all; names are trimmed and a blank one is sent as
  `null`. The dialog also quotes the text typed in the picker.
- **The franchise's types.** The type the media type implies (Anime for anime,
  Anime Movie for anime movie, Manga, Book, TV, Movie, Cartoon, Comic, Game, H-Comic,
  H-Game, Hentai) is ticked and cannot be unticked; any other franchise type
  of the same family may be ticked as well (`offeredFranchiseTypes`), since
  the server refuses a `franchise_type` spanning two families. Gated types
  the session cannot see are not offered. The ticked types are sent
  comma-joined in vocabulary order (`"Anime, Manga"`). The Series tab has no
  implied type: none is ticked, and at least one must be.
- **Confirm** POSTs the group (`/api/collection/`, `/api/franchise/`,
  `/api/series/` - a series under the franchise, the new one when the
  franchise was just created), each its own request ahead of the record's
  save. The record is then saved into them.
- **Cancel** creates nothing, asks nothing more, and the record is not
  saved. **Cancel** on the series, after the franchise was created, keeps
  that franchise and does not save the media entry. A failed create says
  which group failed and stops the save the same way.
- **The form is pointed at each group used or created**: its `franchise_id`
  / `franchise_text` (and `series_id` / `series_text`, `collection_id` /
  `collection_text`) are set to it, so a save that stopped after the
  franchise was created - the series cancelled or failed, or the record's
  own save refused - leaves the picker on that franchise, and saving again
  asks only about the series rather than creating the franchise twice.

**New characters in the cast.** The cast editor creates nothing (see
`CastEditor` in [components.md](components.md)): a character typed or
imported from MAL that the database lacks is only marked new on its row. Once
the form's checks pass, a save whose cast holds one asks `useCastCreate`
(`hooks/useCastCreate.jsx`), which shows `CastCreateModal`:

- **Quick create** takes each new character as its row holds it - a typed
  name as its CN name, MAL's names and id - with the cast row's remark
  carried over as the character's remark.
- **Fill in details** shows one form per new character - gender, remark and
  the EN, CN, JP and Alt names, starting from what Quick create would send -
  "n of N", **Back** and **Next** (**Create and proceed** on the last), and
  **Quick create the rest**, which finishes from any step with the rest as
  they stand.
- **Cancel** stops the save. Nothing has been created.

Rows naming the same new character (its identity rows) share one answer and
one created character. New identities and seiyuu are never asked about. The
answer rides in the save's `cast`, and the server creates every new
character, identity and seiyuu inside the save; a refused save creates none
of them.

**Submit.** Checks first, each a warning toast with nothing written: an
h-comic's region ("Choose a region first: JP or KR."), at least one name
(`entryHasName` / `entryNameRefusal`, `lib/naming.js`), a franchise picked or
typed ("Franchise is required.", `franchiseMissing` in `lib/entrySave.js`),
the cast's identity rows, and the counts (`lib/progressLimit.js`). The
server refuses the same three with the same words. Then the content-label
confirm, as Modify asks it: with labels picked, "Adding the content label …
hides this entry from every access mode that does not carry it - possibly
the one you are in now. Save anyway?"; then the new-character question
above, the duplicate warning and the franchise and series creation. Then
**one** `POST` (`api/endpoints.js resource(type).create()`) whose body
`entrySaveBody` (`lib/entrySave.js`) builds: the media entry's columns, its
`credits` and `tags`, its `cast` (on the types with one), `cover_image_id`
(the image the `ImagePicker` picked before the media entry existed),
`needs_work` and `content_labels`. The server writes all of it in one commit
- new vocabulary values and typed people and companies created inside it,
the labels last - and fetches nothing; any refusal is one error toast and
nothing is saved. Then, for **every media entry type**, enrichment via
`lib/enrich.js` (`enrichEntry`: `POST /api/data-control/replace/<type>/<id>`,
the detail page's Autofill route, then re-read the media entry), a separate
step after the save, so the sources see the saved credits and a blank credit
field cannot erase what a source writes. The media entry stays saved
whatever the enrichment answers: a success shows "<Type> added
successfully." (`saveToast`); a warning shows the server's "<name> saved,
but: <reasons>" in yellow; an error shows "Saved, but autofill failed:
<message> - run Autofill later." in yellow (`showEnrichToast`). The re-read
row, when there is one, is what the page keeps as the last-added media
entry, and the pickers' values are fetched again so anything the save
created is offered. Content labels and the 待補充 field reset only after a
successful submit; a refused save keeps the form as it was.

**The viewer's own rating.** The Collection, Franchise and Series tabs draw a
**My Rating** select (`MY_RATINGS`) and an **Expectation** select
(`FRANCHISE_EXPECTATIONS`, the one vocabulary all three tiers share), under
Other Information; the Person, Character, Identity, Studio and Publisher tabs draw
**My Rating** alone - an entity has no expectation - in the right-hand column
of a row it shares: beside **Display Name** on a person, beside **Gender** on
a character (`GenderField`'s `beside`), beside **Logo** on a studio and beside
**Offered On** on a publisher, on Add and Modify alike. Both come
from `MyRatingFields`, and only for a viewer who keeps a list
(`useViewScope().ownData`, `self.list`). They are the viewer's own, not
columns of the record. A collection, franchise, series, studio, publisher,
person or character Add carries them under `rating` in its one request
(`ratingSaveExtra`, `lib/recordRating.js`), only the values chosen, and the
server writes them in the record's commit; nothing is sent when none was
chosen. The Identity tab sends its rating once the create has returned the
new id, as `PUT /api/me/ratings/identity/<id>` (`useFormRatingSaver`); if
that PUT fails the identity is still created, and an error toast says
"Identity saved, but your rating did not save."

**Collection, Franchise and Series tabs.** Each needs one of its five names
("At least one <Tier> Name must be provided."). The save is one `POST`
(`groupSaveBody`, `lib/entrySave.js`) carrying the group, `rating`,
`needs_work` and `content_labels`; the server refuses with a 422 and a plain
message, and answers any other failure with a plain 500, never the
database's own error. Before it: the duplicate warning, and on the Franchise
tab a typed collection goes through the match check and the create dialog
above; on the Series tab the parent franchise is picked, or typed - a new
franchise, its dialog prefilled from the series' names - and a blank one is
refused ("Franchise is required."). A success toasts "<Tier> added
successfully."

**待補充 Needs Work.** The twelve media tabs and the three tier tabs
(`NEEDS_WORK_OWNER_TYPES`) draw `NeedsWorkAddField` in the marks section,
between the flags and the content labels, for a `manage.requests` holder
only: a checkbox labelled just **待補充** and, once ticked, the note field (`NeedsWorkNoteInput`, common notes as chips).
Like the content labels it is held on the page (`needsWork`, `{flagged,
note}`), not in a tab's form. Nothing is written while editing: the create's
one request carries it as `needs_work`, and nothing when the box is
unticked. The field resets after a successful save, so the next record does
not inherit it.

**Studio, Publisher and Person tabs: a known name is refused.** The create
refuses a first name (EN, CN, JP, then the first Alt piece) that a studio,
publisher or person of that kind already answers to, ignoring case, width and
spaces: a 422 naming the record, and nothing written. The page shows the
server's words as an error toast and, from `POST /api/<kind>/name-matches`,
an **Already known:** line above the form linking to each record the name
belongs to, until dismissed or the next save. Typing a name into a media
entry's credit field is different: there the save finds the record or
creates it. A character is never refused for its name - character names
recur across unrelated works. Each entity Add carries `rating` and
`image_id` (the logo or photo picked before the record existed) in its one
request.

**Game tab.** `GameAddTab.jsx`. Two boxes, like every media tab:
`EntryAutofillSearch` over the loaded games (`applyEntryAutofill(setGmf,
"game")`, so the Game tab's auto-fill ticks on `/defaults` decide what it
copies), and under it the IGDB `ExternalSearchBox`
(`GET /api/game/search-igdb?q=&limit=10`). IGDB is Fill's only handle on a
game, so the admin links the right entry here before saving.

An IGDB pick (`applyGameIgdbPick` in `Add.jsx`, built by `makeIgdbPick`) sets
`igdb_id`, `igdb_link` and `game_name_en`, each **only where the form holds
none**, and writes nothing on a form already linked to another IGDB record
(the external search box's rule above). It then fetches the CN and JP names
IGDB holds and fills `game_name_cn` and `game_name_jp` where blank (above).
Nothing else is copied — the rest is the IGDB, Steam and HowLongToBeat fetch
that runs after the create.

**`igdb_id` has its own input, beside `igdb_link`**, and both ids are typed
rather than derived. The picker stores IGDB's public `www.igdb.com/games/<slug>`
URL, while the backend's `extract_igdb_id` only parses the API shape
`api.igdb.com/v4/games/<id>` — so the picker carries the id itself. A public
link pasted by hand with the id left blank saves with `igdb_id` null; the
enrichment after the save (and Fill) then looks the id up from IGDB by the
link's slug, one request, before the IGDB fetch
([external-sources/igdb.md](../external-sources/igdb.md#the-id-from-a-public-link)). `steam_appid` sits beside `steam_link` for the same
reason — there is no Steam picker at all, so a hand-typed `steam_link` still
needs its own id extracted before Fill can use it — but unlike `igdb_id` it
rarely stays null in practice: `steam_appid` is also written automatically,
either by `extract_steam_appid` parsing a store URL out of a hand-typed
`steam_link` before every Fill, or by Fill Game itself, whose IGDB half reads
the appid from `external_games` and writes the pair when the entry has
neither yet. Steam itself never writes `steam_appid`/`steam_link` — it only
reads the appid IGDB (or the admin) already supplied. `gameFieldsPayload`
coerces both to ints
(`lib/payloads.js`); `fieldMeta.js` marks them `defaultable: false`, since an
identifier is per-entry by definition.

The rest of the form is `GameFormBody`, exported from the same file, in the
canonical order (see "Entry form layout" above): the five names; the two
Metacritic scores; status, rating, hours, achievements, completion and the
Play Next / To Replay flags; Information - **Main / Remake** (`is_main` over
`GAME_IS_MAIN`, starting on Main), game type, a **Base Game** `ComboBox`
that never offers the row being edited (`ck_games_not_self_parent`), release
status, release date, current patch, the three HLTB tiers and the platform,
mode and combat vocabularies - the platform list offers the six main
platforms first, picking a platform console picks its family too, the main
platforms stay ahead of the consoles in the field, and a family stays picked
while one of its consoles is (`lib/gamePlatforms.js`); Genre, Theme and Label; Production (Developer
is a **studio** row, Publisher a **publisher** row offered from the
`game`-scoped list; a typed name that matches no company creates it on save,
as Anime's studio does;
director and composer are people scoped to `game`); the three **Prices** (the MSRP per region); **Copies**; **Cast** (`CastEditor`
with `mediaType="game"`, seiyuu included - and no `franchiseId` or `malLink`,
so neither **Import cast from…** nor the MAL import is offered; **Sync from
original** is); the IGDB and Steam
ids and links with the sources; cover. Submit is the one `POST /api/game/`
every media tab sends, the credits, tags and cast inside it (the save
creates the credit and tag values the form typed that do not exist yet, the
Developer and Publisher included), then the enrichment every Add tab runs
(IGDB, Steam, HowLongToBeat) - see **Submit** above.

**H-Comic tab.** `HComicAddTab.jsx`, offered only to a session that can see
the gated type (`AdminTabBar` filters every tab list through `visibleByType`,
so Add, Modify, Delete and Form Defaults agree). **Region comes first**: until
JP or KR is chosen only the fields both regions share are offered, and choosing
one reveals its own (`lib/hComicRegion.js`) - JP the originality, animation
status, series number, page total and pages read; KR the chapter total,
chapters read, chapters behind the official source, author and official
source. The region's own name field (JP or KR) shows beside the shared EN / CN
/ Alt names. Both regions carry serialization status, club, 繪師 (artists),
the three H Genre tag fields, reading status, rating, usefulness, release /
end date, the cast (`CastEditor`, no seiyuu column) and sources. The franchise
picker (`FamilyLineageFields`, shared with the Hentai and H-Game tabs) offers
the restricted family's franchises - **H-Comic, Hentai and H-Game**, so an
h-comic can join the franchise of the hentai that adapts it, or a doujin
franchise holding all three - and a new franchise typed there is created as
`H-Comic`; the server refuses an h-comic in any other family. Submit
needs a region, blanks what the region does not use (`clearedForRegion` -
names are kept), then sends the one `POST /api/h-comic/` carrying the
credits, tags, cast and labels (the typed people and genre values are created
inside it); the enrichment then fills from Tenrai when a MAL link was
given. The restricted
sources h-comic prefills are picked per region, and the form starts with what
both regions prefill - built-in, `禁漫天堂` on JP, and that plus the six KR
names (`污汙漫畫`, `漫小肆ikanhm`, `ToonGod`, `Anime Planet`, `MANGA18`,
`MANGADNA`) on KR. Choosing a region adds its missing names and drops the old
region's while they are still untouched (a prefilled name with no url);
anything typed stays (`lib/restrictedSources.js`). A `region` default starts
the form on that region's prefill. Modify offers the same names through the
editor's **Prefill suggested** button instead. The Links section holds the
MAL Link, the MAL ID beside it - read-only: the single-entry Replace, Fill
and Replace derive it from the link. The
content-label picker shows the `h-comic` label checked and locked: every entry
carries it, and the save adds it back. The form never sends
`highlight_group_order` - it is each viewer's own, written through
`PUT /api/me/highlight-group-order`.

**H-Game tab.** `HGameAddTab.jsx`, gated like the H-Comic tab. It is the Game
tab reshaped for `h_game`: the same two boxes at the top (`EntryAutofillSearch`
over the loaded h-games, then the IGDB `ExternalSearchBox` pointed at
`/api/h-game/search-igdb`, filling the id, the link and a blank EN name, then
a blank CN and JP name from `/api/h-game/igdb-names/{igdb_id}`), then `HGameLineageFields` and `HGameFormBody`, which the Modify tab
renders too. `HGameLineageFields` is `FamilyLineageFields` over the restricted
family, so the franchise picker offers **H-Game, H-Comic and Hentai**
franchises - an h-game can join a doujin franchise holding h-comics and
hentai - and a new franchise typed there is created as `H-Game`
(`H_GAME_FRANCHISE_TYPE`); the server refuses an h-game in a mainstream
franchise. The **Base Game**
picker offers h-games only (the self-FK is on `h_game`) and never the row
being edited. The body has the five names; My Tracker - status, rating and
**usefulness**, achievements and Steam progress sync, completion level, **All
Endings** and **All CG**, the flags; Information - Main / Remake, game type,
base game, release status, release date, current patch, the three HLTB tiers,
**play style**, series number, **Language** (one choice) and **Platform**
(`ChoiceChips`: where it is sold; not Game's hardware Platform tag, and never
filled from IGDB); **Genres** - **Genre** (`h_game_genre`) and **Theme**
(`h_game_theme`), drawn from the gated `H Game Genre` and `H Game Theme`
vocabularies - h-game's own, not game's `Game Genre` / `Game Theme`, and
hand-entered: no source fills them, and a value typed that the vocabulary
lacks is created on save - and the three H Genre fields, all five tags
scoped to `h-game`; the Genres section's tag replace covers Genre and the
three H Genre fields; **Presentation** - art style, H 演出 art style, H
演出形式, dialogue audio and sound effect, each a `ChoiceChips` list with None
(`[]`) and Unknown (`null`) as separate answers; one credit, the
**Developer** (a studio row); the six prices; **Copies** (Game's
`GameCopiesEditor`, gated on `self.list` as on Game); IGDB id and link, Steam
appid and link, the two **DLsite** links and the sources; cover.
No hours played,
Metacritic, All Achievements or All Collected - `h_game` has none of them.
Submit sends the one `POST /api/h-game/` carrying the credits, tags and
labels (the developer and tag values typed are created inside it), then the
enrichment (DLsite, IGDB, Steam, HowLongToBeat); the `h-game` label is checked and locked in the
picker.

**Hentai tab.** `HentaiAddTab.jsx`, gated like the H-Comic tab. It exports
`HentaiLineageFields` and `HentaiFormBody`, which the Modify tab renders too,
and it is simpler than h-comic's: no region, and cartoon's episode pair for
progress (**Total Episodes** and **Episodes Finished**, no previous or special
count). The form starts with the restricted source `Hanime1` (the
built-in pick), which the Sources editor also offers as a suggestion (and Modify through **Prefill
suggested**) - `lib/restrictedSources.js`. Its **Cast** section is `CastEditor` with the seiyuu column, as
on anime, saved inside the media entry's own Add or Modify request. The franchise picker is `FamilyLineageFields` over the
restricted family (**Hentai, H-Comic and H-Game** franchises), so a hentai can
join the franchise of the h-comic it adapts; a new franchise typed there is created as
`Hentai` (`HENTAI_FRANCHISE_TYPE`). The body has the five names;
classification (source material, originality, series number and the three H
Genre fields); credits (**Studio**, **Director** and **Author**); airing status and
release date; watching status, rating and **usefulness**; total and
finished episodes and **Paused at**; the **MAL link** -
there is no MAL id input, since the single-entry Replace, Fill and Replace
derive `mal_id` from the link and `hentaiFieldsPayload` sends an id only
beside one; sources, Watch Next /
To Rewatch and cover. Submit sends the one `POST /api/hentai/` carrying the
credits, tags, cast and labels (the studio, director, author and genre values
typed are created inside it), then the enrichment (Tenrai; the AniDB Link is kept as typed and nothing fetches from
it); the `hentai` label is checked and locked in
the picker.

**Copies editor.** `components/forms/GameCopiesEditor.jsx`, one row per copy
owned or wanted (storefront, ownership, format, acquisition, price paid +
currency, acquired date, sell price + currency, hours played, remark), with a drag grip (`components/ui/Sortable.jsx`; ArrowUp / ArrowDown on it moves a row one place) and remove. It is fully
controlled on the `BookUnitsEditor` contract: no internal state, the parent
owns `items`, the array handed in is never mutated, and every change goes out
through `onChange` with `position` renumbered 1..n. `acquired_date` is free text,
not `<input type="date">`, because it carries the same partial precision
`release_date` does (invalid values are flagged with a danger border). The
entry's Ownership is derived from these rows, not typed.

**Media entry, collection, franchise and series tabs: Merge.** Under a
selected record, **Merge Into Another <type>** (`components/forms/RecordMerge.jsx`)
opens a picker over the same list, offering only what the server accepts:
never the record itself, a franchise only franchises of its own family, a
series only series of its own franchise. The picked target's card follows,
captioned "Survives", above a Confirm Merge row that names both records and
says that an account's row on both keeps the survivor's, that a one-per-record
set both hold (a Needs Work mark; a book's units; a game's or h-game's
choice graph) keeps the survivor's, and on a franchise that its types join
the survivor's.
Confirm sends `POST <type>/{target}/merge` with the selected record as
`source_id` ([business-rules.md](../business-rules.md#9b-merging-a-duplicate-media-entry-or-group-record_mergepy));
a refused merge shows the server's message in the dialog, under the Confirm
Merge row, and as a toast, and a merge that succeeds clears
the selection and reloads the lists.

**Person tab (Entity).** `PersonAddTab.jsx`. Two `ExternalSearchBox`es sit
over the form (see "External search box" above): **MAL**, which links
`mal_link` and fills a blank Japanese name, then **IMDb**, which searches
TMDB's people (`/api/person/search-imdb`; IMDb has no public search) and
resolves the pick through `makeTmdbPick` with `idField: null` - only
`imdb_link` is written, the server reading the `nm` id from it - plus a blank
English name. The Modify editor has neither: external search is an Add-tab
tool. No
`PersonSubTabBar` here — the
bar filters a list, and Add has no list; the role × scope matrix inside the
form already says which types a new person holds. `PersonFields` holds the four name fields (`EntityNameFields`, the layout every entity form - studio, publisher, person, character, identity, Add and Modify - shares: Chinese beside English, then Japanese beside Alternative; `STUDIO_NAME_FIELDS` keeps its en, cn, jp, alt order, the display-name fallback) with a
"Display name" select, the **role × scope matrix**, then gender
(`GenderField` from `components/forms/EntityProfileFields.jsx` with
`kind="person"`, followed by **Affiliation** - the studios the person
belongs to, a seiyuu's agency as much as a director's studio, picked by id
from every studio in `StudioAffiliationField` and sent with the person as
`studio_ids`: **男** and **女** as `QuickPicks` chips beside a closed
select of "—", 男 and 女 — `PERSON_GENDERS`, a person's whole vocabulary — one
click picks, clicking the pressed chip clears, and the select follows either
way; unset saves as null), and a **Content rating** select
(`ContentRatingField`, the same file: Normal, Borderline (15+), Unrestricted
(18+) over `CONTENT_RATINGS`, starting on Normal - the `defaultPerson()`
value - and sent as `content_rating`). A person carries no content labels:
the form has no label picker, and a person is not in `LABELLABLE_TABS`, so
the marks section above the tab draws none either. Then the photo. Its links sit in a
**Links** section of their own after the profile, two to a row: a **MAL Link** (`mal_link`; the server reads the MAL id from
its `myanimelist.net/people/<id>` path, so there is no id field), an
**AniList Link** (`anilist_link`, placeholder `https://anilist.co/staff/...`;
stored as typed, a blank one as null, nothing derived or filled from it), the
IMDb link, then **Twitter Link**, **Instagram Link** and **pixiv Link**
(`twitter_link`, `ig_link`, `pixiv_link`, `PERSON_SOCIAL_LINKS`; stored as
typed, a blank one as null). Ticking a type holds it
with **no media type selected** - `{role, scope: null}`, listed under the type
and offered in no dropdown; ticking a media type replaces that with scoped
rows, and unticking the last one goes back to it. The legal types per role come
from `GET /api/person/role-scopes`, so the form cannot offer a pair the API
rejects, and a type that endpoint leaves out is **not drawn**: `club`, for a
session that cannot see h-comic, whose checkbox would otherwise have nothing
to select. The club is also the one exception to ticking unscoped: a type with
a `gatedType` in `PERSON_SUB_TABS` selects that scope when ticked, and its last
scope cannot be unticked, because the API refuses an unscoped club. Submit is blocked until at least one name is filled, matching
`ck_person_has_a_name`. `POST /api/person/` refuses a name a person already
holds, as studio's does (**Studio, Publisher and Person tabs: a known name is
refused**, above), and carries the rating and the photo in the same request.
The save fetches nothing. Once it answers, the page runs the person's
Autofill (`POST /api/person/{id}/autofill`, `autofillAfterAdd` in
`lib/enrich.js`) on the record it answered with, when that record has a MAL
or IMDb id; a record with neither is
not fetched. The toast (`showEntityAddToast`) is green "Person appended
successfully.", yellow "Person appended, but: <reasons>" when a source failed,
and yellow "Saved, but autofill failed: <message> - run Autofill later." when
the call did - the media entry wording.
`PersonFields` is exported so the Modify tab renders the same inputs.

**Identity tab (Entity).** `IdentityAddTab.jsx`, self-contained: it saves through its own button, and `Add.jsx`'s page-wide submit is hidden on it. An identity is always created under an existing character, so the tab opens with a required **Character** picker (a `ComboBox` over `GET /api/character/?name=`; the character is fixed once the identity is saved), then `IdentityFields`: the four names, one three-column row of **Display Name**, **Gender** (an empty choice means the same as the character) and, for a list keeper, **My Rating** (`MyRatingFields kind="identity"`, `PUT /api/me/ratings/identity/<id>` once the identity exists - see "The viewer's own rating"), **Photo** and the identity's own **First Appearances** (`CharacterFirstsFields`: First Mention, First Appearance, First Encounter, free text, a blank one sent as null). Picking a character prefills the four names and **Display Name** from it, as a starting point (`prefillFromCharacter`): a field is filled only while it is empty or still holds what the previous pick filled in, so nothing typed is overwritten and picking another character re-fills the untouched ones; clearing the character leaves the fields as they are, and gender, photo and the firsts are never prefilled. At least one name is required. The photo is attached after the create, by its own request, and Enter in a text input submits. `IdentityFields` is exported for the Modify tab. It has no `/defaults` tab (`identity` is outside `FORM_TABS`). Saves `POST /api/character-identity/`.

**Character tab (Entity).** `CharacterAddTab.jsx`. Its only search box is the
MAL `ExternalSearchBox`, over the form. `CharacterFields` is the
person form without the role × scope matrix: the four name fields, the
"Display name" select, a **Role** as `QuickPicks` chips — one per
`CHARACTER_ROLES` value, Main, Core, Important Supporting, Supporting, Other, with no select beside
them since all four fit at any width; clicking the pressed chip clears it to
none — the same Gender field, over a character's five `GENDERS` rather than a person's two, **Appearance** and **Trait**
(`MultiSelect`s suggesting from the `Character Appearance` and `Character
Trait` option categories — one vocabulary each, for every character, no
scope; `lib/characterForm.js` turns the comma-joined form strings into the
arrays the `POST` sends, `[]` for an empty list, and a typed value the
vocabulary lacks is created by the character write itself; the sources are
refetched after the save), then a
**Links & Photos** section: a **MAL Link** (`mal_link`, the character's `myanimelist.net/character/<id>`
page; the server reads the MAL id from it on save, and the Autofill the page
runs after the save, as on the person tab, fills the blank names and the
photo from MAL — see [api.md](../api.md#character--apicharacter)),
an **AniList Link** (`anilist_link`, placeholder
`https://anilist.co/character/...`; stored as typed, a blank one as null,
nothing filled from it) side by side, the photo and, on Modify, the photo fallback; then a **First Appearances** section
(`CharacterFirstsFields`): **First Mention**, **First Appearance** and
**First Encounter**, free text in the work's own notation (placeholder
`第1卷 第13章, 1-13, S1 ep 8`), a blank one sent as null. The Role is the character's own. Left blank, it
is filled from the highest-ranked role the character's castings give it on
the next cast save or Calculate All; once set it is never overwritten. It starts
with gender unset; only a character created by a media entry's cast save starts
with one (女 on an h-comic or a hentai — `NEW_CAST_CHARACTER_GENDER`, see
`CastEditor` in [components.md](components.md)). `CharacterFields` is exported
so the Modify tab renders the same inputs.

Every cast section — anime, anime movie, manga, book, h-comic and hentai, on
Add and on Modify — passes the form's own `mal_link` to `CastEditor`, so
**Import from MAL** and **Import main cast from MAL** appear once the entry has
a MAL link (see `CastEditor` in
[components.md](components.md)). A character's other identities are rows of
their own, added with **+ Identity** on its main row. On both pages the
submit first checks the active tab's cast (`castIdentityProblem`): an identity
row with no identity picked stops the save with a warning toast, before the
entry itself is written. Modify loads an entry's cast in the detail page's
order — role rank, then position (`orderLoadedCast`) — and reloads it in that
order after a save, once the cast has been refetched; it does not re-sort
while the admin is editing.

**Options tab.** Three sub-tabs (`OPTION_SUB_TABS` in `OptionSubTabBar`,
shared with Modify and Delete): **Options**, **Tags** and **Common
Options**, all creating system options (category + value + scopes). They
are the same form posting to the same endpoint; only the categories the
Category picker offers differ (`categoriesForSubTab` in
`lib/optionCategoryGroups.js`: Tags takes `TAG_CATEGORIES`, Common Options
takes `COMMON_OPTION_CATEGORIES`, Options takes what neither claims; see
[../options.md](../options.md)). All three pages show the same three, and
there is no Add-only variant. People and studios are **not** here — each has
its own Entity tab.

On Modify and Delete, a chosen category's values are listed grouped by the
media type each is scoped to (`forms/OptionValueGroups.jsx` over
`lib/optionScopeGroups.js`), so a shared vocabulary such as Label reads as
Anime's values and Game's values rather than one list. A type's group holds
only the values scoped to that type alone, in `MEDIA_TYPES` order. A value
scoped to two or more types is listed once, under **Shared**, in a sub-group
headed by its exact set of types (`Anime · Manga · Book`) — Genre Main serves
eight types, and a copy of 奇幻 under each would bury every type's own values.
Values with no scope — offered everywhere — come last under **All types**. A
category whose values all fall in one type's group renders as a plain grid
with no heading; the Shared group always keeps its headings, since they are
the only place a value's types are shown.

Below the scope and usage pickers sits `forms/AliasPicker.jsx`, repeating
`source` + external-value rows, each with a row of media type chips
(`AliasTypePicker`) for the types the alias is limited to - none chosen reads
*every type*. It takes the option's `category`, and offers that category's
sources and types alone (`ALIAS_CATEGORY_SOURCES` and `aliasTypesFor`,
mirroring `app/utils/source_fields.py` and `alias_media_types`): All, MAL and
TMDB with every ungated type but game on Genre Main and Genre Sub; All, IGDB,
MAL and TMDB with the nine ungated types on Label; IGDB alone, and no chips,
on the four game categories. A new row starts at the category's first
source, All or IGDB. The sources read `All`, `IGDB`, `MAL`, `TMDB`
(`SOURCE_LABELS`). A stored source the category does not take still shows on
its row, so the row reads as it is; the server refuses saving it. Its hint says the opposite
of the scope and usage pickers' on purpose: no scopes means *offered
everywhere* and no usages means *every usage*, but no aliases means *nothing
maps to this*. `cleanAliases` sends a row's types as `media_types` only when it
is limited.

The usage picker (`forms/UsagePicker.jsx`) appears **only for `Platform`**
(`USAGE_CATEGORIES`, mirroring `app/utils/source_fields.py`), hidden for the
same reason; its hint spells out the two choices — `watch` is Main Sources
only, `origin` is Official Source only, none is both. Both pages send an empty
`usages` list for any other category, so a usage picked before switching the
category away from Platform is dropped rather than refused.

The alias picker appears **only for the categories in `ALIAS_CATEGORIES`** — Game
Genre, Game Theme, Game Mode, Game Platform, Genre Main, Genre Sub and Label
(`forms/AliasPicker.jsx`, mirroring `app/utils/source_fields.py`; see
[../options.md](../options.md) for why the list is code). `H Game Genre` and `H Game Theme` are not among them: a gated
vocabulary is hand-entered and carries no aliases. Hidden rather than disabled: unlike the multi-value case below,
nothing the admin does to this form would make it apply. It **is** disabled,
and explained, while more than one option value is being added — the form
creates N values at once and an alias belongs to one value, not to the
category.

**Alias tab (System).** `forms/AliasTab.jsx`, shared verbatim with Modify.
A `system_option_alias` row has no endpoint of its own, so the tab picks the
option that owns it (category select, then value select) and `PUT`s that whole
option. The category select offers only `ALIAS_CATEGORIES`, and only those of
them that have values, in that constant's order rather than alphabetically. The body carries the option's `scopes`, `usages`, `sort_order` and
`remark` back unchanged — the `PUT` replaces those lists wholesale too, so an
aliases-only body would silently unscope the value. Choosing a different value
re-seeds the picker rather than carrying the previous option's rows over. The
page-level **Append Entry** button is hidden on this tab; the tab saves through
its own. A save mapping a value on a type it is blocked on is refused with
the server's message, which the toast shows.

Below the form, **Blocked values** (`forms/BlockedAliases.jsx`) folds open on
demand and only then reads `GET /api/aliases/blocked`. Each block reads its
source, its value and one chip per type it is blocked on; a chip unblocks that
type (`POST /api/aliases/unblock`). **Block a value** takes a source, the
source's spelling and at least one type; **Block…** asks for a preview
(`POST /api/aliases/block` with `preview: true`) and a confirm dialog lists
what the cleanup does - the tags an alias gave that are removed, and each
alias of the value that is narrowed or deleted - before the block is sent.
Every block or unblock asks the nav badge to read its count again.

**Alias tab (Delete).** Not the shared component — the Delete page keeps its
own list/confirm shape. A category filter over `ALIAS_CATEGORIES`, then one
card per alias **row** (an option with three aliases yields three cards, since
the row is what gets deleted), each opening the page's usual confirmation
modal. Confirming calls `optionWithoutAlias(option, source, value)` from
`AliasPicker.jsx` and `PUT`s the result: the row goes, the option and its
scopes and usages stay. Deleting a conversion never deletes the value it points
at — only the external name, after which a fetch meeting that name records it
as pending review. The match is on the `(source, value)` **pair**, not
the external value alone, so a second API knowing a value by the same string
keeps its own row.

Category is a closed picker (`forms/OptionCategorySelect.jsx`), the same
component and the same grouping the Modify and Delete pages browse with. It is
deliberately not a text box with a `datalist`: that lets a category be coined
by typing, and a typo then makes a category of its own that no other page
lists. `POST /api/system-option` accepts any category string; the restriction
is the form's. The picker
arranges its categories with `groupTier2Categories` (`lib/optionsPageGroups.js`,
see [/options](#options-systemoptionsjsx)) into `<optgroup>`s, with unclaimed
categories under **Other**; a list that yields a single section renders flat
rather than under one heading over every option. The Tags sub-tab's picker
reads as five groups: **Tags** (`Genre Main`, `Genre Sub`, `Label`), **Game**
(`Game Genre`, `Game Theme`, game's alone), **H Game** (`H Game Genre`,
`H Game Theme`, h-game's gated genre and theme, offered only to a session
that can see h-game), **H Genre** (the three gated H Genre categories,
offered only to a session that can see a type they serve) and **Character**
(`Character Appearance`, `Character Trait`). The Common Options sub-tab's picker
reads as four groups: **Note Suggestion** (the seven game guide
categories), **Music** (`Song Type`, `Song Source`), **Needs Work**
(`Needs Work Note`) and **Studio & Publisher** (`Country`). The sub-tab's
form has no **Scopes** picker on Add, and the Modify editor has none for a
common option: a common option's scope is its category's
(`COMMON_OPTION_SCOPES`, see [options.md](../options.md)), which the API
applies on create and leaves untouched on update.

**Studio tab (Entity).** `StudioAddTab.jsx`. Four name fields (English,
Chinese, Japanese, Alternative) with a "Display name" select naming which one
to show, plus logo key, countries (`CountryInput`: any number, a `MultiSelect`
suggesting the `Country` common options as it is typed into; a country not
in the list is kept as typed and never added to it), founded/defunct dates
(`ReleaseDateInput`, so partial precision is allowed), website, MAL
id/link, **AniList Link** (`anilist_link`, placeholder
`https://anilist.co/studio/...`; stored as typed, a blank one as null,
nothing filled from it) and **IGDB Link** (`igdb_link`, placeholder
`https://www.igdb.com/companies/...`; the server derives `igdb_id` from an
API link, and Autofill looks it up by a page link's slug), a **Content rating** select (`ContentRatingField`,
as on the person tab, sent as `content_rating`), with **My Rating** for a list
keeper (see "The viewer's own rating" above). Submit is blocked client-side until at least one name is filled,
matching `ck_studio_has_a_name` and the schema's 422. `POST /api/studio/`
carries the rating and the logo picked before the studio existed in the same
request, and refuses a name a studio already holds with a 422 naming it,
writing nothing - the page then links to that studio (**Studio, Publisher and
Person tabs: a known name is refused**, above). The save fetches nothing; the page then runs the studio's Autofill on the
record it answered with, as on the person tab, when that record has a MAL id
or an IGDB id or link.
`StudioFields` is exported from this file so the Modify tab renders the exact
same inputs.

**Publisher tab (Entity).** `PublisherAddTab.jsx`, the publisher twin of the
studio tab and split the same way (`PublisherFields` exported beside the page
wrapper, so `PublisherModifyTab` renders the identical inputs). Same four name
fields with the "Display name" select — it is the third consumer of the shared
`STUDIO_NAME_FIELDS` list in `lib/naming.js`, after studio and person — plus
logo key, country (one, free text: a `SuggestInput` suggesting the
`Country` common options the studio Countries field reads, with no chip
picks; what is typed is stored, and never added to the list),
founded/defunct `ReleaseDateInput`s, website, the **Content rating**
select the studio tab has, and the studio tab's **IGDB Link**. **MAL ID and
MAL Link are deliberately absent**: the `publisher` table carries no MAL
columns, because MAL has no record of a games publisher or a Taiwanese
distributor. Submit is blocked until at least one name is filled,
matching `ck_publisher_has_a_name`. Below the name fields sits
`PublisherScopePills` (`components/forms/PublisherScopePills.jsx`): one row of
media-type pills — Anime, Anime Movie, Manga, Book, Comic, Game — writing the
`scopes` list the request body carries, which decides where this publisher is
offered in the entry forms' pickers. A publisher with no pill lit is offered
**nowhere**, which is the deliberate rule, not an oversight; the studio tab has
no counterpart, because studios carry no scope. `POST /api/publisher/`
refuses a known name and carries the rating and logo exactly as studio's
does. The save fetches nothing; the page
then runs the publisher's Autofill on the record it answered with, when that
record has an IGDB id or link, with the studio tab's toast.

**Quote / Meme tabs.** `QuoteForm` / `MemeForm` with `QuoteEntryPicker` /
`MemeOwnerPicker`, and an `ImagePicker` for the image itself (see
[components.md](components.md) for the shared picker) — see
[../systems/quotes-memes.md](../systems/quotes-memes.md).

## /images (`Images.jsx`)

The image library: every file ever uploaded, from this machine or another,
behind `manage.images` — the route, the Entry tab's Images row and every
`/api/images` call. The admin holds it without `manage.catalog`, so Images is
the one Entry row it sees; attaching an image to an entry still asks the
entry's visibility, which the admin, reading no catalogue, never has. A drop zone accepts multiple files at once
(`POST /api/images` per file); a grid below shows each image's thumbnail,
size, dimensions and what it is attached to.

Three filters, each answering one question: **Unused** (no attachment and
no cast row using it as a photo),
**Not on this machine** (the row exists but the file does not — the normal
state of an uploaded image after a machine switch, since uploads never travel
through Backup or Pull), and **Duplicates** (same checksum; always empty in
practice — checksum is unique — and kept to prove dedup rather than to find
anything to fix).

**Deletion is unused-only by design.** The API still accepts
`DELETE /api/images/{id}?force=true` against an attached image, but no button
here sends it — removing an image that is still in use is a decision made at
the place that uses it (detach there first), not a blanket "delete anyway"
from the library. Each tile's **Detach** button removes one attachment
(`DELETE /api/images/{id}/attach/{attachment_id}`); an uploaded image stays in
the library, a downloaded one goes with its last attachment (see
[api.md](../api.md#images--apiimages)). A cast photo shows as **Cast photo
×N**; it has no attachment to detach, and is changed in the entry's cast
editor instead. **Delete** is disabled until every attachment and cast photo
is gone.

## /modify (`Modify.jsx`)

Same tab bar and the same per-type forms (`pages/modify-tabs/*`), plus
**Fav 3x3** (`Fav3x3ModifyTab.jsx`: the favourite grids of
`config/favoriteGrids.js`, under two headings as on the statistics page -
**Favourite Media**, nine grids and eleven for a session that can see h-game,
then **Favourite Entity**, the ten studio and people grids - each stored as a
`type_slots` map on the row it holds — a franchise, a series, an entry, a
studio or a person; see
[pages.md](pages.md#statistics--statistics--completions--completions)).
Beside each grid a ranked list of its nine slots reorders it: a row dragged
onto another slot **swaps** the two (`swapSlots`; nothing else moves, and an
empty slot simply takes the row), ArrowUp / ArrowDown on a focused row swaps
it with its neighbour, and each grid has its own drag context, so a row can
only land in its own grid. The swap is a draft until **Save Grid**.

This tab is the only place a slot is set: the franchise and series forms
carry no slot field. What a group form still owns is the cover a grid
borrows — the franchise form's per-type **3x3 Cover** (`type_covers`) and a
group's `cover_entry_id`. The franchise form's Main Cover and 3x3 Cover
pickers, and its Rewatch toggles, offer the franchise's media entries of all
twelve types; a gated type's only to a session that can see the type. Clicking a card opens the picker, which assigns a
row or clears the slot; a filled card and a filled ranked row also carry a
**×** that empties the slot directly, without opening the picker or starting
a drag. Save then PATCHes every row whose slot in that grid changed — a
removed row is written back with the grid's key dropped from its
`type_slots` (`null` when no key is left), the other grids' keys untouched.
The 3×3 has a fixed width, so a grid with nothing in it still shows nine
full-size empty slots to click. A studio or person row is saved through its
own `PATCH /api/studio/{id}` / `PATCH /api/person/{id}`, the only writer of
those tables' `type_slots`; the tab fetches the two lists with the rest
(`MODIFY_TAB_LISTS.fav3x3`, `ENTITY_LIST_TYPES` in `useEntryLists`).

- **Data loading** is `hooks/useEntryLists.js`, as on `/add`: collections,
  franchises and series eagerly, the media lists per tab. The three
  grouping-tier tabs are the ones that read more than their own — **franchise**
  pulls the eight lists that are neither game, h-comic, h-game nor hentai for
  its ribbon, **series** the seven (a series never lists anime movies), and
  **fav3x3** every list but h-comic and hentai, because two of its grids hold
  game rows, two hold h-game rows and none holds an h-comic or a hentai.
  `config/adminEntryLists.js` holds the map; games, h-comics, h-games and
  hentai appear in no tier ribbon. The two
  h-game grids are drawn only for a session that can see the type
  (`visibleFavoriteGrids`).
- **Finding a row.** A search box over that tab's list, or a deep link
  `/modify?id=<system_id>[&type=<type>]` used by the dashboard cards and
  detail-page "Quick Edit" buttons. The deep-link effect runs once on mount,
  and is the one path that may fetch a list the visible tab does not: a link
  naming its type costs that one list, and only if the id is not in it does it
  fall back to searching anime, collection, franchise, series and anime movie
  in that order. A link naming `type=character`, `type=person`,
  `type=studio` or `type=publisher` — the four entity detail pages' Quick
  edit — (`ENTITY_DEEP_LINK_TYPES` in `config/adminEntryLists.js`, which also lists
  `identity`, opened by the Identity tab's own links) fetches no
  list:
  the page opens on that tab from the first paint and hands the id to it as
  `initialId`, and the tab loads that record's editor itself. The id is handed
  over once — switching tabs drops it, so coming back shows the picker.
- **Opening a row** seeds the form (`<type>ToForm(...)`), then loads its
  credits/tags (`GET /api/credits/<type>/<id>`) and content labels. A late
  credits response for a row that is no longer open is ignored (request
  counter), and the label picker clears the previous selection before
  fetching, so a slow or failed fetch can never save one entry's credits or
  labels onto another.
- **待補充 Needs Work.** In the marks section, for the twelve
  media types and the three tiers (`NEEDS_WORK_OWNER_TYPES` in
  `lib/needsWork.js`) and a `manage.requests` holder only:
  `NeedsWorkAddField`, the field Add draws - a checkbox labelled just
  **待補充** and, once ticked, the note field (`NeedsWorkNoteInput`: the
  common notes as chips and as its only suggestions). It is a field of the
  form: seeded from the stored mark when the record opens
  (`GET /api/needs-work/<owner_type>/<id>`, drawn once that has answered),
  written by **Save** in the save's one request as `needs_work` - set with
  its note, or cleared - and only when the form changed it. Ticking or
  typing writes nothing. See [/needs-work](#needs-work-needsworkjsx).
- **Data completeness.** In the marks section, for the twelve media types
  (`CompletenessTier.jsx`): the eyebrow **Data completeness**, the tier the
  media entry would reach on Save as a chip followed by "on Save", and a line
  naming the next tier up and the fields it still needs ("Sufficient needs
  MAL Link, Cast"); nothing once Complete. A date holding only a year or a
  year and month is named with "(no day)" ("Complete needs Release Date JP
  (no day)"). `hooks/useCompleteness.js` reads
  the stored tier and marks on opening the media entry
  (`GET /api/completeness/<type>/<id>`) and, 400 ms after the form or the
  marks last changed, asks for the tier the form would reach
  (`POST .../preview`, the form read by `lib/completeness.js` for the keys
  the answer names), so the field tables stay on the server. The editor card
  sits inside a `CompletenessProvider`
  (`contexts/CompletenessContext.jsx`), and every field of the type's table
  that applies to the media entry and holds no value draws a **Does not
  exist** button beside its label (`MarkButton`, `components/forms/FieldMark.jsx`):
  a `Field` given a `markKey`, the Cast and Units blocks (`MarkableBlock`),
  and the Main Sources and Reference Sources labels in `SourcesEditor`. A
  field whose condition is not met, or that holds a value, draws none - but
  a date short of a day is not a value, so it draws a **No day** button.
  Pressed, the field shows "<label> — does not exist", dashed and greyed, in
  place of its input, and the button reads **Unmark**; a date short of a day
  keeps its input and says "Day does not exist" beneath it. Anime's Season / Part
  is one field, marked from Season. The marks are the form's until **Save**:
  `finishEntrySave` PUTs them (`PUT /api/completeness/<type>/<id>/marks`)
  after the media entry's save and before the enrichment, and re-reads the tier after a Save & Replace. A failed marks
  write leaves the media entry saved and says so in a warning toast. Add has
  no provider, so no button and no tier.
- **Other entries in this franchise.** Between the marks section and the
  editor card, a media entry
  in a franchise gets a ribbon of that franchise's other entries of the same
  type, grouped by series (a "No Series" group last), each a chip that opens
  its editor. Every media type draws it with `FranchiseRibbon`
  (`components/forms/`); `Modify.jsx` picks the list, the franchise and the
  chip badge per type, from the open form, so re-picking the franchise
  updates the ribbon at once. A movie in a catch-all franchise
  (`isCatchAllMovieFranchise`) gets none: its "siblings" are unrelated films.
- **Save.** The checks Add runs come first, each a warning toast with
  nothing sent: a name ([Every entry needs a
  name](#every-entry-needs-a-name)), a franchise picked or typed
  ("Franchise is required."), the cast's identity rows, the exclusive
  source, the counts. Then the duplicate warning, the content-label confirm
  (below) and the new-character question (`useCastCreate`, as on Add), then
  the franchise and series creation. Then **one** `PUT` - every media entry
  type, through `entrySaveBody` (`lib/entrySave.js`): the form's columns,
  its `credits` and `tags`, its `cast` on the types with one, `needs_work`
  when the form changed it, and `content_labels` once the picker has loaded
  them. The server writes all of it in one commit, the labels last, and
  fetches nothing; any refusal is one error toast and nothing is saved.
  `PATCH` is not used here: it stays for the tracker, the detail pages'
  inline edits and the Seasonal page's bulk edits. Then `finishEntrySave`:
  the Does not exist marks, the pickers' values fetched again (so a value
  or person the save created is offered), and with **Save & Replace**
  enrichment via `lib/enrich.js` (`enrichEntry`, the single-entry Replace,
  then a re-read), after which the page shows the *enriched* row (not the
  pre-enrichment one).
- **Save, or Save & Replace.** Every media entry type (`REPLACE_ON_SAVE`, all
  twelve) shows two buttons. **Save & Replace** is the form's submit button,
  so it is also what Enter in a field does: the save above, Replace included.
  Its toast is green "<Type> updated and enriched successfully." on
  success, the server's "<name> saved, but: <reasons>" in yellow on a
  warning, and "Saved, but autofill failed: <message> - run Autofill later."
  in yellow on an error; the edit is saved in every case. **Save** runs the
  same save without Replace - no `lib/enrich.js` call - so nothing external
  touches the edit, and the toast says "<Type> updated successfully."
  (`saveToast`). A plain Save therefore derives no id from a link and runs
  no post-processing or system-option sync; Save & Replace, Fill and Replace
  do. Collections, franchises and series have one **Save Changes** button;
  the studio, publisher, person and character tabs have **Save** and **Save
  & Replace** (below).
- **Collection, franchise and series.** Modify runs Add's checks - one of the
  tier's names, and on a series a franchise picked or typed - then the
  duplicate warning against the tier's others, the content-label confirm,
  and the franchise editor's typed collection (or the series' typed
  franchise, its dialog prefilled from the series' names) through the match
  check and the create dialog. Then one `PUT` (`groupSaveBody`) carrying the
  group, the editor's `rating` and expectation (only what changed), the
  `needs_work` mark when it changed and `content_labels`; a refusal is a 422
  with a plain message, anything else a plain 500. A series' save stamps its
  last-modified time. The toast is "<Tier> updated successfully."
- **Labels go last because a label can hide the record from the session
  that saves it.** An admin is narrowed by their active access mode like
  anyone else, and a hidden record answers 404. The server writes the labels
  last inside the save's commit, so nothing in the save is refused for it;
  after the save, `afterLabelledSave` reads the media entry once more
  (below).
- **The label picker and the Label field move together**, on the nine
  types with that field, because the server keeps a label and its tag in step
  (NSFW `nsfw`, 輕微色情 `ecchi`, 擦邊肉番 `erotica`). Ticking a label adds its
  tag at the end of the field and unticking removes it; adding one of the
  three tags ticks its label, with the `nsfw` rule on both sides - 輕微色情
  alone brings NSFW. Removing the NSFW chip while 輕微色情 or 擦邊肉番 stays
  is refused with a toast, as the picker locks NSFW. Other tags keep their
  place. `hooks/useLabelTagSync.js` does it for both pages: `editLabels` takes
  a tick, `syncUpdater` wraps the tab's field updater, so TagReplace's edits
  sync too. On Add, switching tabs or the reset after a create sets the
  picker from the open tab's tags. On Modify, the form takes the labels it
  sent as the loaded set and re-reads the credits after the save, because
  the label write can rewrite the tags; a tick leaves the field alone if the credits
  never loaded, so a save cannot wipe tags it did not read.
- **Adding a label asks first.** When the ticked set holds a label the entry
  (or franchise) did not carry when it was opened — `labelsAdded` against the
  set the picker reported through `onLoaded` — Save asks for confirmation
  before anything is written. It cannot say whether the admin's *own* mode
  will lose the entry: `/api/auth/me` deliberately does not publish which
  labels a mode carries. So after the save, the page reads the
  media entry once more (`entryHiddenFromSession`); a 404 there means the save hid
  it, and the page says so, naming the active mode, and closes the editor.
  Any other failure of that read is not taken as hidden.
- **Game tab.** `GameModifyTab.jsx` renders `GameAddTab`'s exported
  `GameLineageFields` and `GameFormBody`, like every media tab (see "Entry
  form layout" under /add); besides the entry's id it passes `excludeGameId`,
  which drops the row being edited from its own Base Game picker. The Modify
  tab has **no IGDB search box** — identification happens once, on Add — and
  it saves with `PUT /api/game/{id}`, as above.
- **H-Comic tab.** `HComicModifyTab.jsx` renders `HComicAddTab`'s exported
  `HComicRegionField`, `HComicLineageFields` and `HComicFormBody`, the game
  pattern. It loads the cast like the other cast-carrying tabs, and saves with
  the one `PUT /api/h-comic/{id}` - credits, cast and labels inside it - then
  the enrichment on Save & Replace.
  `hComicToForm` carries the row's `animation_status_source`: while it is
  `"derived"` (a hentai adapts the entry) the form shows the animation status
  as a disabled, read-only input with the hint "Derived from a linked hentai
  adaptation - remove the relation to set it by hand", and
  `hComicFieldsPayload` leaves the field out of the save, since the server
  refuses (422) any other value. A hand-set status is an ordinary select.
- **H-Game tab.** `HGameModifyTab.jsx` renders `HGameAddTab`'s exported
  `HGameLineageFields` and `HGameFormBody`, the game pattern, with the row
  being edited left out of its own Base Game picker. `hGameToForm` keeps an
  unrecorded list `null` rather than `[]`. No IGDB box, as on Game; it saves
  with the one `PUT /api/h-game/{id}` - credits and labels inside it - then
  the enrichment on Save & Replace.
- **Hentai tab.** `HentaiModifyTab.jsx` renders `HentaiAddTab`'s exported
  `HentaiLineageFields` and `HentaiFormBody`, the game pattern. `hentaiToForm` seeds the columns and the credit and genre fields
  arrive through `loadCreditsIntoForm`; a new franchise typed there is created
  as `Hentai`. It saves with the one `PUT /api/hentai/{id}` - credits, cast
  and labels inside it - then the enrichment on Save & Replace.
- **Structured Notes.** Every media type's tab ends with the entry's notes
  page (`<Type>Notes`) under a **Structured Notes** header, below the form
  body, with the whole open row as the owner, so the KR-only 亮點 Highlights
  appears on a KR h-comic alone. Remarks are written there, in the Notes
  card, like every list section. Highlights groups show in their stored
  order; reordering them is the detail page's.
- **Franchise / Series tabs** also expose the plan-next / rewatch toggles
  (`PlanKindToggles`) and size-group overrides (`SizeGroupControls`). The
  Franchise tab ends with the detail page's **Related franchises** box and
  the Series tab with its **Related series** box (`RelatedRecords` with
  `onChange`), a part of the form: it opens straight into editing with no
  buttons of its own, its changes are held on the page, and the record's
  Save sends the whole list as `related` in its one `PUT` (an "Also related
  to" tick goes once per pair). Leaving without saving drops them; nothing
  is sent when the box was left as it was. The Plan Next and Rewatch
  toggles still save on their own.
- **The viewer's own rating.** The Collection, Franchise and Series tabs draw
  **My Rating** and **Expectation** under Other Information for a viewer who
  keeps a list, as on `/add`; the Person, Character, Studio and Publisher
  tabs draw **My Rating** alone. `collectionToForm`, `franchiseToForm` and
  `seriesToForm` seed them from the row's `my_rating` and its tier's
  `*_expectation`, and the four entity tabs' `*ToForm` from the record's
  `my_rating`. The record's own save carries them, under `rating`, with only
  the keys that differ from the stored row (`ratingSaveExtra` in
  `lib/recordRating.js` over `myRatingChanges`; a cleared value is `null`;
  an entity diffs against the record as last loaded or saved) - none, no
  key - and the server writes them in the record's commit and answers the
  record with the stored rating, which the form reloads from. Nothing goes
  to `/api/me/ratings`. The Identity tab is the exception: its rating is a
  `PUT /api/me/ratings/identity/<id>` after the identity's own save
  (`useFormRatingSaver`), and a failed one leaves the identity saved and
  toasts "Identity saved, but your rating did not save."
- **An entity's notes.** Every entity editor - studio, publisher, person,
  character, identity - ends with the entity's **Structured Notes**
  (`EntityModifyNotes`): the same `NotesTemplate` block its detail page
  draws, owner type the entity's, holding its 備註 Remark list, 個人筆記
  Personal Notes and 資源 Resources. It sits in a card of its own **outside**
  the editor's `<form>` - each row saves as it is edited, never with Save
  Changes - and is keyed on the record, so opening another never shows the
  last one's rows. The Add tabs have none: an unsaved record has no notes.
- **Studio tab (Entity).** `StudioModifyTab.jsx` bypasses the search / open /
  save machinery above, which is shaped around media entries and the grouping
  tiers: it owns its own `useQuery` over `/api/studio/`, its own picker and
  its own `PUT /api/studio/{id}` (the rating inside it), rendering
  `StudioFields` from the Add tab. It ends in **Save** and **Save & Replace**
  (`SaveAndReplaceButtons`), as the person tab does: Save fetches nothing;
  Save & Replace, the form's submit, then runs the studio's Autofill
  (`POST /api/studio/{id}/autofill`, blank columns only) and the form takes
  what it wrote.
  The picker **lists every studio up front** in a grid of display names, the
  way the System Option tab lists a category's values — an admin does not have
  to already know a name to reach the record. The search box filters that grid
  in place over **all four** name fields, not just the one
  `display_name_field` points at, so a studio configured to display its
  English name is still findable by its Japanese one. Above the search sit
  **scope chips** (`ScopeChips`) over the media types the studios are
  credited on — a studio stores no scope, so its `media_types` stand in — and
  they narrow the grid the way the person tab's do. The editor shows the
  stored record as it is: a studio with no `countries` opens empty and saves
  `null`, so removing every country is how they are unset. No value is
  seeded on load, because a seed cannot be told apart from a stored value
  and would be written back on the next save of any field. Under the form
  sits the detail page's **Related companies** box (`RelatedRecords
  type="studio"` with `onChange`), a part of the save: no buttons of its
  own, its changes held on the page and sent whole as `related` in the
  studio's one `PUT`; leaving without saving drops them.
- **Publisher tab (Entity).** `PublisherModifyTab.jsx`, self-contained the
  same way over `/api/publisher/` (query key `["publishers-admin"]`): its own
  picker listing every publisher up front, the same all-four-names filter,
  scope chips over the publishers' **stored** `scopes` (what each is offered
  on, not where it happens to be credited), and
  its own `PUT /api/publisher/{id}` rendering `PublisherFields` from the Add
  tab, `PublisherScopePills` included — and this is the **only** path that
  narrows a publisher's scopes, since `PUT` replaces the set wholesale while
  the other writer, crediting a publisher on a media entry, is additive. It
  ends in **Save** and **Save & Replace** as the studio tab does, Save &
  Replace running `POST /api/publisher/{id}/autofill`. Two `activeTab !== "publisher"` guards on the page suppress the generic
  entry search bar and save footer, as the studio and person tabs do. Like
  the studio tab it seeds no default country, and it carries the same
  **Related companies** box, saved by the form's Save in the same way.
- **Person tab (Entity).** `PersonModifyTab.jsx`, self-contained the same way
  over `/api/person/`. A `PersonSubTabBar` picks the role — the analogue of
  the option tab's category. It opens on **All**, first in the bar, which
  sends no `?role=` and so lists every person, including one holding no type
  at all; nothing requires a person to hold one, and no type tab would ever
  list them. All offers no scope chips. Every person holding the picked role is listed in the
  same grid of display names, filtered in place by the same all-four-names
  search. Above that search sits a row of **scope chips** — the role's legal
  media types, from `/api/person/role-scopes` — which narrow the grid to the
  people holding the role in one of the ticked scopes; the match is OR, so a
  director scoped to `anime` alone still shows under {anime, anime-movie}.
  None ticked means any scope, switching sub-tab clears them, and a role with
  a single legal scope (producer, composer) gets no chip row. The filtering is
  client-side over the `roles` each listed person already carries, not the
  endpoint's single-valued `?scope=`. The form then edits the person's whole
  record, every type they hold and not just the sub-tab's one, because `PUT` replaces the role set
  wholesale. Below the photo sits **Photo fallback** (`PhotoFallbackField`):
  "— Auto (latest with cover) —" or one of the person's entries from
  `GET /api/person/{id}/entries`, listed once each as `name (year) [type]`;
  the pick is `photo_fallback_entry_id` on the `PUT`, and the public pages
  show that entry's cover when the person has no photo. Below that, while the
  form's roles hold `author` or `illustrator`, sits **Works**
  (`WorkImagesEditor`): the person's gallery of works, which saves as it is
  edited rather than with the form, as the photo does - each picture has its
  caption and its own **Content rating** select, PATCHed on change - see
  [components.md](components.md#entity-components-person-studio-and-character).
  The form ends in **Save** and **Save & Replace** (`SaveAndReplaceButtons`):
  **Save** is the one `PUT`, the rating inside it, and fetches nothing -
  green "Person updated."; **Save & Replace**, the form's submit, then calls
  `POST /api/person/{id}/autofill` (MAL, then TMDB, blank columns only;
  `runEntityAutofill` in `lib/enrich.js`) and loads what it answers - green
  "Person updated and autofilled.", or yellow "Person saved, but: <reasons>"
  when a source failed (`autofill_warnings`) and "Saved, but autofill
  failed: <message> - run Autofill later." when the call did (a person with no MAL or IMDb link is
  a 422).
- **Identity tab (Entity).** `IdentityModifyTab.jsx`, self-contained over `GET /api/character-identity/` (query key `["identities-admin"]`): `IdentityPicker`, a search box over every name of the identity and its character plus a grid of every identity showing "identity of <character>", then the `IdentityFields` form with the owning character shown read-only. At the very top of the editor, **Other identities of the character** (`IdentityRibbon`, drawn like the media editors' "Other entries in this franchise") lists the character's other identities from the same admin list, each a chip that opens that identity's editor; an identity with no sibling has none. Save is `PUT /api/character-identity/{id}`, then the viewer's changed rating through `useFormRatingSaver` (the listed row carries the stored one). A deep link `type=identity` hands the id to it as `initialId`.
- **Character tab (Entity).** `CharacterModifyTab.jsx`, self-contained the
  same way over `/api/character/` (query key `["characters-admin"]`) and
  picked the way people are: a `SubTabBar` of **All** then one tab per
  `CHARACTER_ROLES` value (Main, Core, Important Supporting, Supporting, Other — a character holds
  at most one), scope chips over the media types the shown characters are
  cast in, and a grid of every match up front filtered by the all-four-names
  search. All lists characters with no type too. Above the editor card,
  **Identities of this character** (`IdentityRibbon`, from the loaded
  character's `identities`) names each of its identities in position order,
  as plain chips rather than links - leaving would drop the form's unsaved
  edits - and is not drawn for a character with none. The pick
  loads `CharacterFields` with the same **Photo fallback** select over
  `GET /api/character/{id}/entries`; for a character the chosen entry lends
  its casting photo first and its cover only when the casting has none, and
  the hint says so. The form loads `appearance` and `trait` from the
  response's arrays (`characterTagsToForm`) and its pickers suggest from the
  `sources` bag `Modify.jsx` already holds. Save is `PUT /api/character/{id}`,
  carrying both lists (an emptied one as `[]`, which clears it); it then calls
  `refreshSources` so a value the save created is offered at once. The
  buttons are the person tab's: **Save** fetches nothing, **Save & Replace**
  then calls `POST /api/character/{id}/autofill` (MAL, blank columns only)
  and toasts as the person tab does, with "Character".
  Below the form, **Sync from cast** lists the character's cast rows from the
  same `/entries` query (query key `["character-entries", id]`), each as
  entry, year, "as <identity>" when the row names one, and type. Picking one
  and pressing **Sync** `POST`s `{casting_id}` to
  `/api/character/{id}/sync-from-cast`: the row's role and photo replace
  the character's — or, on an identity's row, that identity's photo — its
  remark is added to that record's Remark list (never twice), and what the
  row leaves blank is kept. The hint reads "Replace the role and photo with
  this cast row's, and add its remark to the Remark list (an identity's row
  updates that identity). What the row leaves blank is kept." The form then reloads
  from the returned character and `["characters-admin"]` is invalidated;
  outcomes are toasts. The sync writes straight to the server and reloads the
  form, so while the form differs from what was last loaded or saved the
  select and button are disabled and the hint asks to save first.

## /delete (`Delete.jsx`)

**Identity tab.** `IdentityDeleteTab.jsx` bypasses the per-type search/confirm pattern: it picks an identity with `IdentityPicker`, shows it in a `RecordSummaryCard` (names, character, gender, cast-row count and the entries it is cast in), then confirms with the number of cast rows that will move to the character's main identity (`casting_count`). That count travels as `DELETE /api/character-identity/{id}?castings=N`; a 409 means it moved, and the tab shows the server's message. Deleting never deletes cast history - the rows fold into the main identity ([api.md](../api.md#character-identity--apicharacter-identity)).

Loads the five entity lists (options, studios, publishers, people,
characters) and the three group lists (collection, franchise, series) on
mount, and the entry lists per tab, the same way `/add` does. Every list
carries `limit=2000`; the API default of 500 would silently truncate the
search and the checks below. Each tab is a search box over its list; picking
a row shows its card, and the card's Delete button opens a confirmation modal
with the consequences:

| Deleting | What is offered |
|---|---|
| Collection | Never cascades; member franchises become uncollected. |
| Franchise | **Cascade** (checkbox): deletes every series and every media entry of *every* type listed under it in one request, all or nothing, or leaves them with `franchise_id = NULL` if unchecked. Unchecked, and holding any media entry or series, the dialog says "N media entries and M series will be left without a franchise. They show in the Media Entries and Series Without a Franchise check on the Control Center." - N being the media entries listed under it, of every type the session sees, and M its series, a count of 0 left out; ticking Cascade removes the sentence, since nothing is then left behind. This delete is the one way a media entry ends up without a franchise outside a Pull ([business-rules.md](../business-rules.md#every-entry-belongs-to-a-franchise)). |
| Series | **Cascade** over every media entry listed under it, of every type, in one request, all or nothing; unchecked, they keep their franchise and lose the series. **Orphan franchise** offer when it is its franchise's only series and the franchise holds no media entry outside a series; a failure of that follow-up delete is reported. |
| Any media entry, every type | **Last Media Entry in Series** offer when it is the last media entry of any type in its series; **Last Media Entry in Franchise** offer when it is the last media entry of any type in the franchise and the franchise has no series left (the one ticked for deletion aside). A follow-up delete that fails is reported in an error toast naming it, after the media entry's own delete. |

**The picked record is summarised in full** (`components/info/RecordSummaryCard.jsx`,
captioned "To delete"), on every tab, so a duplicate can be told from the
record it duplicates before anything is confirmed:

| Picked | The card shows |
|---|---|
| Media entry | Cover, every name, media type with its type columns (airing type, game type, region, …), primary release date, status columns, franchise and series, plus the comic's publisher and issues and the game's hours played. The game and h-game cards keep their copy-row warning. |
| Collection, franchise, series | Every name, the franchise type, a series' franchise, then what it holds (below). |
| Person | Photo, every name, gender, each role with its media types, affiliated studios, filled links (IMDb, MyAnimeList, AniList, …), credit count, and the entries credited. |
| Character | Photo, every name, gender, role, media types, identities, first appearance, MAL/AniList links, casting count, and the entries cast in. |
| Studio | Logo, every name, countries, founded – defunct, media types, filled links, credit count, and the entries credited. |
| Publisher | Logo, every name, country, founded – defunct, scopes, website, credit count, and the entries credited. |

An entity's entries come from its own `/entries` endpoint: a count of distinct
entries, the newest five by name with their type, year and - for a person -
credit label, each linking to its page, then "+N more".

**Collection, franchise and series show what they hold.** Selecting one reads
its members from the server (`hooks/useGroupMembers.js`), not from the page's
entry lists, which on these tabs are never loaded: a collection's franchises
(`/api/franchise/?collection_id=`), a franchise's series
(`/api/series/?franchise_id=`) and its entries of all twelve media types, a
series' entries of eleven - each type's list endpoint filtered by
`franchise_id` or `series_id`. Anime movies are not asked for a series, since
`anime_movies` has no `series_id` and the endpoint would ignore the filter
and answer with every anime movie. The card and the modal both show a count
per type, then every member by name, grouped by type and linking to its
page. The search dropdown shows names only; the counts are on the card.

**What is shown is what a cascade deletes.** Cascade Delete is one request,
`DELETE /api/franchise/{id}?cascade=true` or `/api/series/{id}?cascade=true`:
the server deletes every media entry of the group the editor can see, each as
a media entry's own delete does, then a franchise's series, then the group,
in one commit - any failure deletes nothing, and the server's message is the
error toast. A ticked orphan franchise follows a series' delete as a request
of its own; its failure is reported. Confirm
Delete stays disabled while the members are loading or if they failed to load.
The modal also says that the group's memes, notes and orders are
deleted with it: each is `ON DELETE CASCADE` on the collection, franchise or
series that owns it.

The **Game tab**'s panel adds one line of its own: when the selected game has
copy rows it warns how many will be deleted with it. Its DLC and expansion rows
are not cascaded — they survive with `base_game_id` set to `NULL`.

The **H-Game tab** (gated like its Add tab) warns about copy rows as the
Game tab does; its DLC rows likewise survive with `base_game_id` set to
`NULL`.

**Every Delete button only opens this modal** — franchise and series
included; nothing is deleted until **Confirm Delete** is pressed, and Cancel
deletes nothing. The studio, publisher, person and character panels, and the
quote and meme tabs, confirm inline instead (Delete, then Confirm Delete).

A media entry's orphan offers are computed across all twelve media types
(`entriesIn`), so **opening an entry's confirmation waits for every media
list to be in** — lazily loaded ones included. A list that was never fetched
reads as empty, which would offer to delete a franchise that still holds
entries. The modal says "Checking what else this would delete…" while that
completes. Deletion order is the media entry, then the series, then the
franchise the admin ticked. Every delete goes through the type's `DELETE` endpoint, which also
removes plan rows, credit links, relations, cast rows, image attachments and the cover file (kept while anything else uses it) and writes a `deleted_record`.

**The quote and meme tabs list nothing until asked.** They render
`QuoteManageTab` and `MemeManageTab` with `mode="delete"`, which query
`/api/quote/` or `/api/meme/` only once there is a search or a picked entry
(owner, for memes), and debounce the search by 250 ms
(`hooks/useDebouncedValue.js`). Until then the tab says "Search or pick an
entry to find quotes." (or an owner, for memes). Modify renders the same
components with `mode="modify"`, which list on mount and filter on every
keystroke.

**Entity pickers are filtered the way the Modify tab's are.** Person and
Character carry the same type tabs — All first, which lists records holding
no type — and Person, Studio, Publisher and Character carry the same scope
chips (`lib/entityScopes.js`), narrowing what the search dropdown offers.
The entity merge-target pickers are not filtered: a duplicate's survivor can be of
any type. Both pickers draw each candidate with its picture and one line of
its other names, its type (a person's roles, a character's role) and its
count, not the name alone. Once a merge target is picked, its card sits beside
the record being merged away - two columns from `md` up, stacked below it -
captioned "Merged away" and "Survives", above the Confirm Merge row.

**Person tab (Entity).** A `PersonSubTabBar` filters the picker to the people
holding one type, or to everyone on All, then the selected person's whole record is edited through
`PersonFields` — every type they hold, not just the sub-tab's one, because
`PUT` replaces the role set wholesale. The picker searches all four name
columns, not just the displayed one. The panel mirrors the studio one below:
credit count, a warning that credits and seiyuu voices are `ON DELETE CASCADE`
while the characters voiced stay in each cast (the delete also removes the
person's photo and gallery, each file kept while anything else uses it),
**Merge Into Another Person** offered before Delete, and the confirmed credit
count sent as `?credits=N` so a count that moved while the dialog was open
comes back as a 409 rather than a silent over-deletion.

**Studio tab (Entity).** A picker over `/api/studio/` showing each studio's
picture, names and credit count, then a warning that says exactly what
deleting costs: `media_credit.studio_id` is `ON DELETE CASCADE`, so deleting
destroys this studio's *n* credits on every entry linked to it, and its relations to other studios (both sides). The panel
therefore offers **Merge Into Another Studio** beside Delete — merge
(`POST /api/studio/{keep}/merge` with the selected studio as `source_id`)
repoints the credits onto the survivor first, fills the survivor's blank
fields from the duplicate, and is the correct fix for a duplicate. Every
Merge Into Another confirmation says so, and a refused merge shows the
server's message. Delete itself is two-step (confirm, then execute), sends
the credit count the panel showed as `?credits=N` - as the person tab does,
a count that moved comes back as a 409 and its message is shown - writes a
`deleted_record`, and removes the studio's downloaded logo file unless
anything else uses it.

**Publisher tab (Entity).** The same shape as the studio tab above: a picker
over `/api/publisher/` showing picture, names and credit count; a warning
that `media_credit.publisher_id` is `ON DELETE CASCADE`, so deleting destroys
this publisher's *n* credits; **Merge Into Another Publisher**
(`POST /api/publisher/{keep}/merge` with the selected publisher as
`source_id`) offered beside Delete as the correct fix for a duplicate; and a
two-step delete sending the credit count as `?credits=N`, writing a `deleted_record` and removing the publisher's
downloaded logo file unless anything else uses it — see
[../api.md](../api.md#publisher--apipublisher).

## /defaults (`FormDefaults.jsx`)

One tab per `FORM_TABS` entry (`DefaultsTab.jsx`) — every media type, the
three grouping tiers, and the three Entity tabs. Fields come from
`config/formFields/fieldMeta.js` (label, control, option source, `coerce`
rule); values are stored per type via `/api/form-defaults/<type>` and applied
by `useFormDefaults` when an Add form is created. The page reads the config
through the form-defaults query (`useFormDefaults()`) beside the suggestion
lists, and opens once both are in; a config that cannot be read opens it on the
built-ins with an error toast. Each tab keeps its unsaved draft while another is
open, a dot marks every tab with one, and leaving the page with any asks first.
**Save** (`PUT`) writes the type's config into the query cache, and "Reset"
(`DELETE`) deletes the stored defaults for that type and drops it from the
cache, so Add and Modify open on the change without a stale read. No image field takes a default - `cover_image_file`,
`logo_file` and `photo_file`, and their focal points `cover_image_focus`,
`logo_focus` and `photo_focus`, are all `control: "none"`,
`defaultable: false`, since an image is set through `ImagePicker` and a
default would stamp one picture (or one crop) on every new record - and `useFormDefaults` skips a stored value for
any field marked `defaultable: false`, so one saved before the field became
undefaultable stops applying rather than lingering where the page cannot
clear it. It likewise skips a stored value for a `control: "select"` field
whose options do not include it - a gender saved as `Female`, outside
`GENDERS` - because the select shows such a value as blank while the form
would still post it and be refused with a 422. Note `coerce: "tristate"` is implemented but unused
by any field.

**The auto-fill column.** Each auto-fillable field has a tick in the third
column, under one heading at the top of the tab, **Fill when choosing an
existing entry**: a ticked field is one a pick in the Add tab's
"Auto-fill from existing entry" box may fill. The pick is fill-only
(`fillOnlyAutofillPatch` in `lib/autofill.js`, the same rule as a MAL pick's
`blankOnlyPatch`): a ticked field takes the picked entry's value only while
the form's field is blank, an empty list, or still at the type's starting
default, and a value the picked entry lacks clears nothing. A franchise,
series or collection picker fills its id and its name together, and only
when both are blank. The toast says whether anything was filled ("no blank
field to fill" when nothing was). The ticks carry no text of
their own; each has the accessible name "Fill <field> when choosing an
existing entry", which is all that names it below `md`, where the grid
collapses and the heading is hidden. A field that cannot be auto-filled shows
a dash in the column. Each group header offers **Select all** while any of
its fields is unticked, and drops it once all are; there is no group-wide
untick - a field is unticked by its own box.

**Restricted Prefill** sits under the Sources field on every type that has
one: which restricted source names a new entry is prefilled with
(`restricted_prefill` in the stored config). h-comic has one per region, JP
and KR; every other type has one. game and h-game have no built-in names, so
theirs starts empty and offers nothing while typing, but any name typed is
prefilled like the others. Each is edited as a list of
names, with every name the type (or region) has suggested as you type and a
**Prefill suggested** button that adds the missing ones. Unpicked, it shows
the built-in prefill; a pick applies to new entries, to the Prefill button
on Add and Modify, and to h-comic's region change, and the undo button returns
it to the built-in. The Sources field on this page leaves the restricted group
out, since those rows are the pick's.

`h-comic`, `h-game` and `hentai` are present here for a session that can see
them, and their auto-fill ticks drive each Add form's copy-an-existing-entry
box. `h-game`'s four multi-choice lists offer no default, since their unset
state is `null`, "not recorded"; auto-fill copies them as they are, `null`
included (`buildAutofillPatch` keeps any field whose blank form value is
`null`). `hentai`'s `mal_id` and `anidb_id` are hidden (the single-entry Replace
the Add page runs after a create derives each from its link), and `mal_link`
and `anidb_link` are auto-filled by default - copying a link copies its id,
which that Replace derives again.
`h-comic`'s `mal_id` is hidden the same way and its `mal_link` is auto-filled by
default. A stored auto-fill list for either type carries the links too,
since a list saved before they could be ticked was given them; switching one
off here stops it being copied.

`game` is present here like any other media type, and its auto-fill ticks
drive the Game Add form's copy-an-existing-entry box (`BUILTIN_AUTOFILL.game`
until a set is saved for it).

**Repeater defaults (sources, game copies).** `sources` on every media tab and
`copies` on the Game tab are lists of rows, not single values, so
`DefaultValueControl` renders the Add form's own editors — `SourcesEditor` and
`GameCopiesEditor` — inline, laid out across the full row rather than squeezed
into the value column. What the admin builds here is what a new entry starts
with: a game can default to one "Steam / Owned" copy instead of no copies at
all. The Game tab hides the main-access block exactly as its Add form does
(`showAccess: false`), since a game is owned rather than streamed. Rows are
templates, so `useFormDefaults` strips any `system_id` off them on read — a
default row must insert, never update someone else's row. Modify is unaffected:
it reads `sources` and `copies` off the saved entry and takes only scalar
fallbacks from the defaults.

**My Rating** takes a default on every tab whose Add form draws one - each
media type, the three grouping tiers and the four Entity tabs - so a new
record can start rated. On a tier or an entity it is the viewer's own rating,
saved by the record's own create request (`MyRatingFields`), and
it is never auto-filled: another record's rating is not the new one's.

**Types & Scopes (person).** The person tab's `roles` field is the person
form's own `PersonRoleMatrix`, fed the same `GET /api/person/role-scopes`, and
laid out across the full row like a repeater. A configured set is the roles a
new person starts holding: the Add form keeps them in its person form
(`personForm.roles`) and posts them as `roles`.

The Entity tabs (studio, publisher, person, character) are defaults-only: their Add forms
have no "auto-fill from an existing record" search, so every one of their
fields is `autofillable: false` and `DefaultsTab` drops the auto-fill column
for them entirely.

## /random-defaults (`PickerDefaults.jsx`)

What each Random Picker mode opens with. A mode strip (`components/picker/ModeStrip.jsx`,
the picker's own, as buttons) offers Franchise, then every type the session may see, in the picker's order, and opens on Franchise;
each mode loads through `usePickerData`, the same hook the picker uses, so the
panel shows exactly the picker's filters - including the chips of a dynamic
filter, derived from the current lists - opened on what is saved. The footer
counts the chips on and how many entries match them now, marks unsaved
changes, and offers a **Weighted** checkbox (whether the mode draws
weighted, on unless saved off), **Save** (`PUT /api/random-picker-defaults/<mode>`
with only the chips that are on, and `weighted`) and **Reset to none**
(`DELETE`, after a confirm, which leaves the mode unfiltered and weighted). The Franchise mode has no Weighted checkbox: it always draws evenly. Saving writes the new defaults into the picker's query cache, so
the picker opens on them at once. One mode is edited at a time: leaving a
mode with unsaved changes asks first, and discards them on yes.

## /orders (`Orders.jsx`)

Lists every order list (`GET /api/order/lists`, with the
`auto=exclude|only` filter for generated Release Orders), opens
`OrderEditor` for items, sections and reordering, and can duplicate or
delete lists. Built-in orders are kept in line by the Sync and by every
save, so the page has no button for them. The scoped owner and the open order are `?owner=` and `?order=`
in the URL, which is how a hub's or the full page's "Edit" opens one order.
Details in [../systems/orders.md](../systems/orders.md).

## /relations (`Relations.jsx`)

Picks a lens (franchise or collection) and renders `RelationGraph`
(`GET /api/media-relation/graph`), with drag-to-connect, the edge inspector,
undo and scope reset. The picked lens is `?owner=<tier>:<system_id>` in the
URL - the key `/orders` uses - so a reload or a hub's "Edit relations"
link opens on that scope. Details in [../systems/relations.md](../systems/relations.md).

## /options (`SystemOptions.jsx`)

Read-only, in four tiers. The page has no description under its title; each
tier carries one note saying where its lists are edited.

| Tier | Title | Holds | Edited |
|---|---|---|---|
| 1 | Internal Keys | every `/api/constants` list, the ungrouped ones under **Other** included, then an **Entities** table | in code; entity records on their own Add / Modify tabs |
| 2 | System Options | the `system_option` categories of the Options sub-tab | System → System Option → Options on Add / Modify |
| 3 | Tags | the categories in `TAG_CATEGORIES` | the Tags sub-tab |
| 4 | Common Options | the categories in `COMMON_OPTION_CATEGORIES` | the Common Options sub-tab |

Tiers 2-4 are one table split the way the Add / Modify sub-tabs split it
(`groupOptionTiers`, over `categoriesForSubTab` in
`lib/optionCategoryGroups.js`), so the page and the forms agree on where a
category lives without either listing category names. The page's tiers are
its own arrangement; [../options.md](../options.md) defines the three
architectural ones (code, `system_option`, entity tables) that the first
tier and the other three map onto.

**Entities** draws the rows `/api/options/entity-records` serves, one per
record kind - Studio, Publisher, each person role (Director, Producer,
Music / Composer, Author, Illustrator, Club, Seiyuu) and Character - with its
label, table and role, scopes and count; the page holds no row, label or note
of its own. The route - like `/aliases` and `/external-apis` - asks
`manage.options`, because the admin holds none of the entity view keys, and
returns no record's name. A role that exists only for a gated type the
session cannot see (Club) is not served, so it is not drawn, and a hidden
type is no row's scope.

No tier is one alphabetical wall: `lib/optionsPageGroups.js` sorts each into
named groups, with everything unclaimed under a final **Other**. Tier 1
(`TIER1_GROUPS`, keyed by enum name) reads **Franchise**, **Media Type**
(`media_type`, `person_role`), **Entry Type** (the "what kind of work is
this" lists), **Entities**, **Region**, **Publication Status**, **My
Progress**, **Game**, **Production Status**, then Other. It files the game
lists by the question they answer (`game_release_status` under Publication
Status, `playing_status` under My Progress) and keeps only the game_copy
vocabularies in Game. The three category lists (`option_categories`,
`tag_categories`, `common_option_categories`, `TIER1_HIDDEN_KEYS`) are not
shown: the split of tiers 2-4 already is what they say. Entities is drawn
whatever `/api/constants` serves. Tiers 2-4 (`TIER2_GROUPS`, keyed by
`system_option.category`) read as Tags, Game, **H Game**, **H Genre**, Comic, Source &
Platform, **Character**, then the common options' **Note Suggestion**,
**Music**, **Needs Work** and **Studio & Publisher** - each tier showing the
groups whose categories it holds. Publishers and distributors are not among
them: they are entities.

A group the data leaves with a single member is demoted into Other rather
than printed as a heading over one card; a group declared with one member is
the exception, and stands whenever its category is present. The left-hand
section index lists the tiers and their group headings, not every card and
table; individual cards and tables keep their ids for saved links, but only
the tiers and their groups carry `data-section-anchor`, since those are the
entries the index can highlight. Grouping is presentation only - no business
logic reads it. `TIER2_GROUPS` is not this page's alone: the Add / Modify /
Delete category picker (`forms/OptionCategorySelect.jsx`) arranges its
dropdown with the same `groupTier2Categories`.

Each category table numbers its values by position in the dropdown, 1 to
n - not by the stored `sort_order`, which most rows leave at 0. A category
of more than ten values (`VISIBLE_VALUES`) shows its first ten and a **Show
all (n)** button that opens every value in a popup; Escape, Close or a click
outside closes it.

## /aliases (`Aliases.jsx`)

Read-only, and the inverse of `/options`: that page answers "what values does
this category offer?", this one answers the question Fill actually asks -
"IGDB just said *Role-playing (RPG)*; what does that become?". Both read the
same `GET /api/options/?limit=5000`; `lib/aliasGroups.js` turns the rows inside
out into source -> category -> rows of `{external, value, family, types}`.

A category appears under a source only if at least one of its values carries a
row for it - otherwise every category would list under `igdb` with all its
values unconverted, which says nothing. Within a listed category **every value
is a row**, in the vocabulary's own order (so Game Platform's main platforms
come first): one row per alias, and a value with none reads **No conversion -
set by hand**. Those are the gap the page exists for, invisible from the
options side. There is no scopes column. An **On** column names the media
types a conversion is limited to, or *every type*. Last, a **Blocked** table
lists every block from `GET /api/aliases/blocked` - source, the source's
value and the types it is blocked on - drawn only when there is one.

## /alias-review (`AliasReview.jsx`)

The source values no alias resolves yet, and the three actions that settle
one. `manage.options`, the key `/api/aliases` and the route ask; listed under
the **System** tab with a count badge. The rules behind every action are
[../systems/aliases.md](../systems/aliases.md).

- **Reads** `GET /api/aliases/pending` (`useAliasPending`,
  `api/mutations/useAliasReview.js`) and, for the Map form's option list,
  `GET /api/options/?limit=5000`.
- **Layout**: a header with the pending count, then one table per source and
  kind (`pendingSections`, `lib/aliasReview.js`: `MAL genre`, `MAL theme`,
  `TMDB genre`, `IGDB genre`, ...), in the API's order. A row is the value,
  **Seen on** (the entry count, a button that opens a row of links to the
  entries, each labelled with its type), the types as chips, when it was last
  seen, and **Map**, **New option** and **Block**. Nothing pending reads
  *Nothing is pending*.
- **The action form** opens in a dialog whose confirm reads **Preview**.
  Map offers a category - the ones the value's kind may land in and its
  source may alias into (`categoriesForKind(kind, source)`), starting at `defaultCategory`: Game Genre or Game
  Theme for a value seen on games alone, Game Mode or Game Platform for a mode
  or a platform, Genre Main otherwise - and a checkbox per value of that
  category. New option offers the category and the new value, starting at the
  source's spelling. Map and New option both offer a **Source**
  (`reviewSourcesFor(category, source)`): All first, and the default, then
  the value's own source, each only where the category takes it - a game
  category offers IGDB alone. Changing the category keeps the chosen source
  when the new category takes it and falls back to the first otherwise. Block
  keeps the value's own source. Every form has the media type chips - on Map and New
  option the chosen category's types (`aliasTypesFor`), and none on a game
  category, which is on game alone: Map and New option
  start at none (*every type*) unless the value is blocked somewhere, when
  they start at the types it is pending on; Block starts at those types and
  needs at least one. A value blocked somewhere says on which types.
- **The preview** - the same request with `preview: true` - opens a second
  dialog listing what would change (`previewLines`): a new option and its
  scope, each option's scope additions, the tags added and to how many
  entries, or for a block the tags removed and each alias narrowed or
  deleted. Its confirm carries the action out; cancelling it returns to
  nothing written. A refusal (a 422) is shown as a toast.
- **After an action** the pending list and every options list are refetched,
  and the nav badge reads its count again (`announceAliasReviewChanged`).

**Game Platform stores two values.** A console arrives with its main platform,
main platform first (`with_platform_families`, see
[../options.md](../options.md#game-platform-families-and-consoles)), so IGDB's
`Android` is stored as `Mobile, Android`. A short note above that table says
so, and **What it becomes** (`storedValues`) lists the stored values minus the
one that only repeats the API's name: `Android` reads `Mobile`, `PlayStation 4`
reads `PlayStation, PS4`. A value left alone (a main platform) is shown even
when it repeats the name.

## /external-apis (`ExternalApis.jsx`)

Read-only, and the third of the inventory pages: `/options` says what the
vocabulary offers, `/aliases` says what an API's English becomes, and this one
says which **columns** an external API writes at all — and whether it fills
each or replaces it. Served by `GET /api/constants/external-apis` from
`app/services/integrations/catalog.py`; the prose version, with the mapping
rules the catalog omits, is [../external-sources/README.md](../external-sources/README.md).

The page has no subtitle; under the title, links to System Options, Alias
Conversion, Alias Review and the Control Center. Then two lists up front:

- **When a source is asked** — the catalog's `when_asked` rows: a save
  fetches nothing, on every media type and entity;
  Autofill & update is the single Replace the Add page and Save & Replace
  also call; Fill takes entries with something missing; Replace takes every
  linked entry; Download missing covers runs Fill on each media entry whose
  cover file is gone.
- **Overwritten by Replace** — every field whose rule is `overwrite`, with
  the sources that write it, computed from the catalog rather than written
  into the page.

The page is not laid out as a Fill column beside a Replace column:
`apply_single_replace_*` calls the same `autofill_*` function Fill calls, so
nearly every value would print twice. It states one rule per field; the
`overwrite` rule says that Replace rewrites the field and Fill writes it only
when empty.

One section per media type, in `PIPELINES` order, each holding the id it is
keyed on, the requests it costs per entry, chips for the pipelines it actually
has, a note on when its sources run, and one table per source. A type with
several sources says how they combine: Anime / Anime Movie / Manga / Game /
H-Game are `merged` (every source the entry has an id for is asked), Movie /
TV Show / Cartoon are `as-needed` (TMDB asked only while a column it fills is
empty or its genres were never recorded, and OMDb only while an IMDb rating
is, except under the bulk Replace, which asks both), Book is `either-or` (a
`mal_link` routes to Tenrai and AniList, otherwise Open Library). Below the
sections, a service table with the env var and rate limit behind each API and
what a missing key does, and a legend for the seven rules.

Colour carries one thing only: `overwrite` takes the brand chip, everything
else is muted — design rule 1, and the whole point of the page in one glance.
The media-type key reuses `config/scopeColors.js`; Studio has no hue because
it is not a media entry.

The four pipeline chips (`in Fill All`, `bulk Replace`, `fill only`, `stops on
quota`) are derived server-side from `PIPELINES`, never declared in the
catalog, so flipping `in_replace_all` on a spec lights the page up without
anyone remembering this file.

## /business-logic (`BusinessLogic.jsx`)

Read-only, listed under the Note tab, but gated on `manage.pipelines` rather
than the `manage.options` its neighbours ask: it explains the Control
Center's actions, so it takes their gate - the super role and the admin both
hold it. Both surfaces ask it: the row carries `requires: "manage.pipelines"` in
`config/navigation.js`, and the route sits in `App.jsx`'s
`<ProtectedRoute permission="manage.pipelines">` block beside `/system`.

The content is data. `businessLogicTopics.js` exports `BUSINESS_LOGIC_TOPICS`,
one topic per slip, each a list of steps (`title`, `fn` - the function behind
it, shown small - `summary`, `points`, titled `groups`, nested `substeps`);
`BusinessLogic.jsx` only numbers and lays them out (4, 4.1, 4.2, ...). A new
topic is a new entry in that array.

The one topic is **Calculate All**, in `run_calculate_all`'s call order:
per-entry checks, episodes before each season, the sequel-relation seed, the
sync run (anime seasonal rows and counts, the option-scope refreshes, book
arc position, the h-comic region rule, restricted-type labels, size groups, then the
cast sync with its three groups - cast rows fill the character or identity,
the original fills its cast rows, and how the original seiyuu are chosen,
then the CN display names), the
cover check whose result is discarded, the Progress Above Total, Values Not
on Their List, Book Totals and Unit Rows, Companies on Games Without an IGDB
Link, Sequels Not Linked and Relations Breaking the Pair Rules counts, and the log row. Each step is written
for an admin - what it changes and why - and the page states the code as it
is, so it changes in the same commit as `app/services/calculation.py`. The
prose twin is [../data-actions.md](../data-actions.md#6-calculate-all).

## /roles, /users, /access-modes, /content-labels

- **Roles** — the five fixed roles, with no way to add or remove one;
  replace a role's permission set from the catalog
  (`/api/roles/catalog`). Boxes a role may not change are drawn disabled from
  the `locked_on` / `locked_off` the role itself carries, and a role with
  nothing left to decide (`super`, `admin`) gets no Save button. The `admin`
  row is locked in every cell — its seven grants ticked, everything else
  clear — so it draws wholly disabled. Each role in the list shows its grant
  count; no role is drawn as holding everything. The same
  table answers 409 on the write path, so a box that looks editable is one the
  server will accept. Each permission family is one bordered block headed by its
  label and an icon from `FAMILY_ICONS` (`fa-key` for a family with none);
  the Viewing family (`view.*` - the four entity kinds (studios, publishers,
  people, characters), search and the Random Picker, the member-only
  reading surfaces) is drawn with `fa-eye`. On `user`, `guest` and `shared`
  the three gated media types are drawn locked (on for `user`, off for the
  other two), through the same `locked_on` / `locked_off`. Each box is
  drawn by the permission's label alone: the catalog serves a description
  per permission, and this page does not draw it. The selected role's
  heading carries the role's stored `description` as one line under it, and
  nothing when that is empty. Neither Roles nor Users has an explanatory
  line under its title.
- **Users** — create users with a role, and edit, disable or delete them;
  the server refuses deleting or disabling your own account, and those
  refusals surface as toasts. The create form's role select offers only
  **User** and **Super**. A **Status** column shows each account's
  `status` as a chip (`active`, `disabled` in danger, `pending`). The
  **Access** column is a read-only summary with no controls in it: the
  account's `<ceiling> / <default>` (with `(narrowed)` when it has
  denials), `no mode — sees nothing` in danger for an account with no
  ceiling, or `No mode (admin)` for the admin account; and, on a `user` or
  `super` row, a chip for each feature switch that is on (`No features
  on` when none is). Each row offers only what the server would accept:
  - **Edit** on every row opens the account's edit dialog, which holds
    everything the row can change:
    - **Role** — a select offering only **User** and **Super**; an `admin`
      or `shared` account shows its role as text, since the server answers
      409 to changing either.
    - **Password** — optional, with no hint under it; setting one signs the
      account out everywhere.
    - **Open request limit** — a number field (blank is no limit) for any
      account whose role has one: not for `super`, which is never limited
      (the server answers 422), and not for `admin`, which files nothing.
      The field follows the role chosen in the same dialog, and
      `open_request_limit` is sent only when it changed — left out of a save
      that changes the role, the server resets the limit to the new role's
      default.
    - **Features**, on a `user` or `super` account: four checkboxes —
      **Quotes & memes**, **Favourites**, **Music status**, **Mod status** —
      each its `feature_<name>` field. An `admin` or `shared` account has
      none, since the server answers 409 to switching one on there. Only
      Quotes & memes opens anything today; the other three are stored for
      the personal-data pages.
    - **Access mode**, on every account but the admin, `shared` accounts
      included: the **ceiling** (any ranked mode, narrowest first, or none),
      the login **default** (only modes at or below the ceiling), and the
      ceiling's own labels and field groups as tick-to-show boxes, unticked
      to deny, with no instruction line above them. Lowering the ceiling below the default moves the default down
      and drops denials the new ceiling does not show. The admin account has
      no mode — the server answers 409 to giving it one — so its dialog says
      so instead.

    **Save** sends the changed role, password, limit and switches as one
    `PATCH /api/users/{id}`, and a changed mode as one
    `PUT /api/users/{id}/access-modes` with `ceiling`, `default`,
    `denied_label_keys` and `denied_field_group_keys`; each is sent only
    when something in it changed, and a save that changed nothing sends
    nothing. **Cancel** or Escape closes the dialog without saving.
  - **Delete** on any account but an `admin` or `shared` one — the server
    answers 409 to deleting either — behind a `ConfirmModal` naming what goes
    with the account (list rows, ratings, plans, seasonal ratings, followed
    orders, game copies and choices, personal notes and marks, favourites)
    and what stays, unattributed (its requests, uploaded images, and the
    catalogue notes, quotes and memes it wrote). Nothing is sent until the
    confirm; then `DELETE /api/users/{id}`.
  - **Disable** on an active account other than your own, behind a
    `ConfirmModal` saying it signs the account out everywhere and nothing in
    it is lost; **Enable** on a disabled one, straight away. Both are
    `PATCH /api/users/{id}` with `status`. A pending account gets neither.
  - **Reset link** on an active account whose role is not `shared`:
    `POST /api/users/{id}/reset-link`, then `OnceLinkModal` with the link, a
    **Copy link** button and the expiry, saying the link is shown only once -
    the server keeps only a hash, and making another stops this one working.
- **Access Modes** — one card per mode, narrowest first: its name and
  description, editable; how many accounts' ceilings reach it; and the labels
  and field groups it shows, read-only, because those are derived in code.
  Nothing on the page creates, deletes or regrants a mode.
- **Content Labels** — the read-only label reference: each label's name, key
  and description, a chip for every mode that shows it, whether it also
  carries NSFW, and how many entries, collections, franchises and series
  carry it directly, in the code's order. Labels, with their names and
  descriptions, are defined in code, so the page creates, renames and deletes
  nothing. It is
  read by `admin` and `super` (`admin.authz` **or** `manage.catalog`) and sits
  under Note in the nav; **assigning** a label is on Add/Modify, which is
  `manage.catalog`.

Rules and enforcement are in [../authorization.md](../authorization.md). Roles
and Users have one-click deletes with no confirm dialog.
