# Control Center: the checks and runs

Last verified: 2026-12-16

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
    [external-sources/cover-images.md](../../external-sources/cover-images.md).
  - **Single-Entry Groups** (`checkAloneGroups`, `GET
    /api/data-control/check/alone-groups`, `AloneGroupsModal` holding
    `RelationView`): three tabs, Franchise, Series and Collection, each with
    its count. A franchise or series row is the group (linked), its one
    media entry's type and that media entry (linked); a collection row is
    the collection, "Franchise" and its one franchise. Franchise lists only
    a franchise whose lone media entry is a Movie or Anime Movie (see
    [D2](../../business-logic/D2-will-create-reviewable-results.md#single-entry-groups)).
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
  - **Not-Needed Note Sections With Rows**
    (`endpoints.dataControl.checkNotNeededNoteSections`,
    `NotNeededNoteSectionsModal` in `pages/admin/NotNeededNoteSections.jsx`):
    each game and h-game section marked Not needed that still holds rows,
    the media entry linked to its Modify page in a new tab, with its type,
    the section's label and its row count. **Clear mark** on a row posts
    that one section to `endpoints.dataControl.clearNoteSectionMarks`; the
    server re-checks it, the row goes either way, the server's `message` is
    the toast (yellow when it skipped) and the log reloads. With none left,
    "Every note section marked not needed is empty." An h-game row is left
    out for a session that may not see the type, by the server and by
    `visibleByType`.
  - **Find Duplicates** (`GET /api/data-control/check/duplicates`,
    `DuplicatesModal` holding `DuplicatesView`, titled "Duplicate Check
    Results"): clusters per tab (`find_all_duplicates`; the key is
    [R2](../../business-logic/R02-duplicates-and-uniqueness.md#what-counts-as-a-duplicate)) — franchise, series,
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
    it as it is saves too ([options.md](../../options.md#fixed-choice-fields-refused-on-change)).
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
  `AnnouncementBoard` (`components/info/`) beside `AnnouncementEditor`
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
