# /system — Control Center (`Admin.jsx`)

Last verified: 2026-12-16

- **Layout.** Titled **Control Center**, with one link on top: **Data
  History**. The Entry and Note pages, Needs Work and the Inbox are
  reached from the nav. Then, in order: pending registrations, Current
  Season beside Data Control Actions, Calculate & Fix, Announcement & Notes,
  Exchange Rates and the Data Control Log.
Behaviour: [P3](../../business-logic/P3-control-center.md); what each run
fetches is [D4](../../business-logic/D4-autofill-fill-and-replace.md), Pull and
Backup are [D6](../../business-logic/D6-google-sheet.md), running and the log are
[D7](../../business-logic/D7-running-and-logging.md).

- **Pipelines.** Buttons start `POST /api/data-control/fill/<type>`,
  `/replace/<type>`, `/fill/all`, `/replace/all` as Server-Sent Event streams
  (`startStream`). The reader parses `data: {...}` events (`processing`,
  `success`, `error`) into a status line; each type's `success` reloads the
  log, and an `error` reloads it too. A Fill or Replace of one type goes on to
  Calculate All on the server, reported by `calculating`, `calculated` and
  `calculate_error` events. **Force Stop** aborts the fetch via an
  `AbortController`, and the page aborts any running stream on unmount; a
  Calculate All already started on the server is not stopped by either. Only one stream runs at a time
  on the page, and the server's pipeline lock keeps it one at a time
  everywhere: a refusal is a 409 carrying the server's message. The gated
  types' buttons (`/fill/h-comic`, `/replace/h-comic`, `/fill/h-game`,
  `/replace/h-game`, `/fill/hentai`, `/replace/hentai`) are drawn only for a
  session that can see the type. The Fill box ends on the five entity
  buttons, which have no Replace twin: `/fill/studio`, `/fill/publisher`,
  `/fill/person-mal`, `/fill/person-tmdb` and `/fill/character`.
- **Sync actions.** **Pull All**, Pull `<area>` and **Push All Data**
  (Backup) run `runPull` / `runBackup` from `api/sheets.js`, which read the
  endpoint's event stream; the busy button counts tabs out of every sheet
  tab. The area dropdown is the server's list (`GET
  /api/data-control/pull/areas`, `endpoints.dataControl.pullAreas`, query key
  `["pull-areas"]`), already
  narrowed to the types the session may see. A stream that drops before the
  run ends leaves the run going on the server; the log table reloads either
  way. A Pull ends with Calculate All on the server, so its button stays busy
  through it. Calculate All, Calculate & Review and the cover-image
  maintenance endpoints are plain JSON calls with a busy state.
- **Calculate & Fix.** Three groups of buttons (`CalcGroup`, each button a
  `CalcButton`: icon over label, a spinner while it loads), in this order:
  - **Calculate** — Calculate All, Calculate & Review, Data Completeness,
    Music To Track.
  - **Runs** — Remove Uncast Characters, Seasonal Rows No Anime Holds, Check
    & Download Covers, Single-Entry Groups, Media Entries Without a Known
    Total, MAL Names Not Matched, Game Price Checks, Not-Needed Note
    Sections With Rows, Find Duplicates, Clean Orphans.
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
  no button of their own; the steps are listed on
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
