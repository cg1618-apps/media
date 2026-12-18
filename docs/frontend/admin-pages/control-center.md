# /system — Control Center (`Admin.jsx`)

Last verified: 2026-12-16

Rules and messages: [P3](../../business-logic/P3-control-center.md). What each
run fetches is [D4](../../business-logic/D4-autofill-fill-and-replace.md), Pull
and Backup are [D6](../../business-logic/D6-google-sheet.md), locks, Force Stop
and the log are [D7](../../business-logic/D7-running-and-logging.md).

## Layout

Titled **Control Center**, with one link on top: **Data History**. The Entry
and Note pages, Needs Work and the Inbox are reached from the nav. Then, in
order: pending registrations, Current Season beside Data Control Actions,
Calculate & Fix, Announcement & Notes, Exchange Rates and the Data Control Log.

## Pipelines

Buttons start `POST /api/data-control/fill/<type>`, `/replace/<type>`,
`/fill/all`, `/replace/all` as Server-Sent Event streams. The page reads the
`processing`, `success` and `error` events into a status line, and reloads the
log on each `success` and on an `error`. A Fill or Replace of one type goes on
to Calculate All on the server, reported by `calculating`, `calculated` and
`calculate_error` events.

- **Force Stop**, and leaving the page, stop the running stream; a Calculate All
  already started on the server is stopped by neither
  ([D7](../../business-logic/D7-running-and-logging.md#force-stop-and-leaving-the-page)).
- Only one stream runs at a time on the page, and the server's pipeline lock
  keeps it one at a time everywhere: a refusal is a 409 carrying the server's
  message.
- The gated types' buttons (`h-comic`, `h-game`, `hentai`, Fill and Replace) are
  drawn only for a session that can see the type.
- The Fill box ends on the five entity buttons, which have no Replace twin:
  `/fill/studio`, `/fill/publisher`, `/fill/person-mal`, `/fill/person-tmdb`
  and `/fill/character`.

## Sync actions

**Pull All**, Pull `<area>` and **Push All Data** (Backup) run `runPull` /
`runBackup` from `api/sheets.js`; the busy button counts tabs out of every
sheet tab.

- The area dropdown is the server's list
  (`GET /api/data-control/pull/areas`), already narrowed to the types the
  session may see.
- A stream that drops before the run ends leaves the run going on the server;
  the log table reloads either way.
- A Pull ends with Calculate All on the server, so its button stays busy
  through it.

## Calculate & Fix

Three groups of buttons (`CalcGroup`), in this order:

- **Calculate** — Calculate All, Calculate & Review, Data Completeness, Music
  To Track.
- **Runs** — Remove Uncast Characters, Seasonal Rows No Anime Holds, Check &
  Download Covers, Single-Entry Groups, Media Entries Without a Known Total,
  MAL Names Not Matched, Game Price Checks, Not-Needed Note Sections With Rows,
  Find Duplicates, Clean Orphans.
- **Checks** — the `CHECKS` array, each a read-only `GET`: Media Entries and
  Series Without a Franchise, Franchises Without a Type, Empty Franchises and
  Series, Progress Above Total, Book Totals and Unit Rows, Values Not on Their
  List, Companies on Games Without an IGDB Link, Relations Breaking the Pair
  Rules, Order Steps Beyond Their Total, Sequels Not Linked.

Every button but Calculate All and Calculate & Review opens its results in a
pop-up, and what a run changes is done from its pop-up. Most pop-ups are
`ListCheckModal`
(`components/modals/ListCheckModal.jsx`: a title, a close button, a scrolling
body, and a footer holding Close plus the run's own action). The three tabbed
runs - Find Duplicates, Music To Track, Single-Entry Groups - open in the wider
`ReviewModal`, whose header counts what was found, and share
`components/review/ReviewBlock.jsx`. A failed fetch is an error toast.

The Runs' and Checks' pop-ups are in
[Control Center: the checks and runs](control-center-runs.md); the Calculate
group's are below.

### Calculate All

`POST /api/data-control/calculate/all`: a spinner while it runs, the server's
`message` as the toast, then the log reloads. A failed step is a red toast
"Calculate All failed: <step>: <error>", as its log row reads.

The message names the sequel relations seeded, and the books left without a
reader's half when there is no installation owner. Its four steps are Ids Read
from Links, Post-processing, Seed Sequel Relations and Sync, each saved whole;
the checks are not among them. The Sync ends in the cast sync and the CN
display names, which have no button of their own. What each step does:
[data-actions/calculate.md](../../data-actions/calculate.md).

### Data Completeness

A `ListCheckModal` holding `DataCompletenessList`
(`components/review/DataCompletenessList.jsx`), over
`GET /api/data-control/check/completeness`:

- A **Type** dropdown (All types, then every media type the session can see),
  which refetches the list.
- One collapsible section per tier - Complete, Sufficient, Temporarily complete,
  Minimum, Incomplete - its header the tier and its count. Complete starts
  collapsed, the rest open. 50 rows a page, with **Previous** / **Next** only
  past one page. An empty section says "No media entry."
- One row per media entry: its name linking to its Modify page in a new tab, its
  type label and its own tier beside it, and below them one line per tier above
  its own, naming the tier and one chip per field it still needs for it, each
  with a **Does not exist** button - **No day** on a date short of a day, which
  is named with "(no day)". A Complete row has no line.
- The button saves the mark, then moves the row to the section of the tier it now
  reaches, both counts adjusted, without reloading the list. A failed mark is a
  toast.

A gated type's rows are left out twice over, by the server and by
`visibleByType`.

### Music To Track

`GET /api/data-control/check/music` (`MusicModal`): every anime whose music is
waiting, with only its flagged song lists and songs (name, episode, status).
Three chips - Need, Pending, No Full Version, all on at first - narrow the rows
to the statuses picked; an anime stays while any of its flagged items matches. A
row opens the anime's detail page, where its music notes are.

### Calculate & Review

`POST /api/data-control/calculate/review` runs Calculate All's work steps and
counts every run and check without acting on any, then opens **Review summary**
(`pages/admin/ReviewSummary.jsx`): the three groups above, one row per logic
with its numbers.

- Every logic has one number but these: Data Completeness has one per tier;
  Check & Download Covers missing / not linked / orphaned; Single-Entry Groups
  franchises / series / collections; Media Entries Without a Known Total
  finished / not finished; MAL Names Not Matched none found / several found. The
  two game price lists are rows apart.
- A number above 0 opens that logic's own pop-up, as its button does, and the
  summary hides behind it; 0 is greyed and does nothing. Closing the pop-up
  returns to the summary and counts that logic again
  (`GET /check/review-counts?logic=…`; both game price lists for their shared
  pop-up), so what was acted on shows its new count.
- Clean Orphans with an unreadable sheet reads "Sheet unreadable", a logic that
  failed "Failed", each with the reason as its tooltip; the rest are counted
  either way. A failed step is a red toast "Calculate & Review failed: <step>:
  <error>".
- The counts leave out what the pop-ups leave out.

## Announcements

Create, edit and delete on the dashboard board (`/api/announcements/`; the title
is the identifier — see [api.md](../../api.md)). The card is
`AnnouncementBoard` beside `AnnouncementEditor`, the same editor the admin's
dashboard draws, and a write on either page refreshes the other. Drawn only for
`has("manage.announcements")`, the key the writes ask — the admin and super both
hold it beside `manage.pipelines`.

## Current season

Shows the stored season (`/api/system/config/current_season`, `"FAL 2026"`), or
"Not Set", with two buttons:

- **Next (`<season>`)** sets the season after the stored one, named on the
  button; `FAL` rolls over into `WIN` of the next year. With nothing stored, or
  a stored value not in the `"CODE YYYY"` form, it sets the season after
  today's, by calendar quarters (`followingSeason` in `lib/season.js`).
- **Set manually** opens a pop-up with a season select (`WIN`, `SPR`, `SUM`,
  `FAL`) and a year input, starting on the stored season (or the one Next would
  set); **Set** saves `"<CODE> <YEAR>"` and closes it.

The server accepts only that form, a 422 otherwise. Neither button writes to the
Data Control Log.

## Exchange Rates

`FxRatesEditor.jsx`: the rates the game spend block on `/statistics` converts
with (`/api/fx-rates`), for USD, TWD and JPY only (`FX_CURRENCIES` in
`config/fieldOptions.js`). A Base select, an As of date (today whenever the
rates are edited) and one box per currency other than the base, which converts
to itself.

- A rate is how many units of that currency one base unit buys.
- A box left blank is saved as no rate, and spend recorded in that currency is
  left out of the converted totals.
- A rate stored for any other currency is not shown, and the next save drops it.
- A save the server refuses is a red toast with the server's message.

## Data Control Log

The runs from `GET /api/system/logs`, paged on the server ten at a time; the
footer's **Total Logs** is the `X-Total-Count` header, every run. A batch run
(Fill All, Replace All, Pull All, Calculate All, Calculate & Review) is one row;
the operations it ran are not listed beside it.

**Each row**: action, trigger, time and status, with the error as the Failed
status's tooltip, the failed count as a Partial one's and the reason as a
Skipped one's (a Pull tab left out for want of `admin.authz`). The trigger is
Manual, or Auto for the nightly Backup, the Backup ending Fill All / Replace All
and the Calculate All after a Fill, Replace or Pull.

**Details**, a button naming the run's operation count, opens `LogDetailsModal`
(`GET /api/system/logs/{id}`):

- Each operation's trigger, time, how long it took (blank for a row that
  recorded no start) and status: every Fill or Replace of a type and the Backup
  a Fill All or Replace All ends in, every tab of a Pull All, or every step of a
  Calculate All.
- Beneath each, its error and its stored details, one labelled list per kind
  (`lib/logDetails.js`): failed entries, unread tabs, unresolved references,
  ambiguous links, entities created from the sheet, skipped tabs and each
  Calculate All step's notes and counts.
- A run's own error and details go above the list. A row that ran no operations
  lists itself.

**Deleting.** A row's × asks to confirm, as Clear Old does, then deletes it with
its operations. **Clear Old** keeps the ten newest runs and returns to page 1.
