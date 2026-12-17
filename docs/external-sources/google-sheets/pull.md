# Pull (restore from Google Sheets)

Last verified: 2026-12-16

Steps: [D6](../../business-logic/D6-google-sheet.md#pull-all-google-sheet--database-every-tab); there is no Pull of a single tab, only Pull All and an area Pull.

**Pull is an upsert.** Each sheet row updates the local row it matches (by
id, or by the natural keys below) or is inserted; a local row the sheet does
not carry is left as it is. Nothing a Pull does deletes a row, so a database
can hold rows the sheet has forgotten - [Clean](../../data-actions/clean.md#8-clean-delete-rows-the-sheet-has-forgotten)
is the one action that removes them, after a review. The exceptions are the
link lists a row carries - credits, tags, a character's tags - which a
present cell replaces whole.

**The marker is read first.** Before any tab, Pull All and an area Pull read
the `Backup Info` tab of the sheet they pull from (`read_backup_info`, which
never creates it and never writes the pull sheet) and check it
(`check_marker` in `marker.py`):

| Marker | Pull |
|---|---|
| `started_at` and `completed_at` | pulls; a non-zero `skipped_tabs` is a warning, since those tabs hold an older copy |
| `started_at` and no `completed_at` | **refuses**: raises `IncompleteBackup` ("the sheet's last Backup started at ... and did not complete"), logs `Failed`, reads no tab |
| no `Backup Info` tab | pulls, with a warning: every sheet written before the marker existed |

**Which sheet.** Pull and Clean read `GOOGLE_PULL_SHEET_ID` when it is set, and
`GOOGLE_SHEET_ID` otherwise; Backup writes only `GOOGLE_SHEET_ID`. The pull
setting exists so a development machine can refresh from production's sheet
without being able to overwrite it, and it is refused outside
`APP_ENV=development`. A tab missing from the pull sheet makes that tab
unreadable (`sheet_unavailable`) rather than empty. Procedure:
[switching-environments.md](../../switching-environments.md#refreshing-a-development-database-from-production).

**One Pull at a time, and never during a Backup, a Fill, a Replace or a
Calculate.** `start_pull` takes `PULL_LOCK_KEY`, then refuses if
`BACKUP_LOCK_KEY` is held — a Backup rewrites the sheet tab by tab, so a Pull
reading it then would restore from a sheet half old and half new — or if
`PIPELINE_LOCK_KEY` is held, since a Fill, Replace or Calculate would write over
the rows the Pull restores ("A fill, replace or calculation is running. Pull
once it has finished."). Each refusal raises `PullAlreadyRunning` before any tab is
read, and the route answers **409**. The held lock is read from `pg_locks`
rather than by taking it, so checking never refuses the lock's owner. Of a
Pull and a Backup that start in the same instant, each takes its own lock
first and then sees the other's, so both refuse; neither can run beside the
other. A running Pull also refuses every Fill, Replace and Calculate, and
Clean Orphans' delete ([data-actions.md](../../data-actions.md#which-runs-refuse-which)).

**Calculate All follows a Pull.** A Pull derives nothing, so a Pull - all or
an area - that returned, neither crashed nor left a tab unread, is followed by
Calculate All, trigger `Auto`, on the same thread and still under the Pull's
lock: it is part of the Pull and never refused by it. Rows not restored,
ambiguous names and every other warning still trigger it; a crash or an unread
tab does not, and derived values wait for the next Calculate All. The stream
sends one more `processing` event, `current_entry` `Calculate All`, before the
result; a Calculate that fails turns the result into a `warning` whose message
ends `Calculate All failed: {error}`, and its own rows say which step.

**The routes stream, and the Pull outlives them.** A Pull All reads every tab
of the sheet, longer than the tunnel's ~100-second idle window, so `/pull` and
`/pull/areas/{area}` work as Backup's route does: `start_pull` checks the area
(an unknown one is **400** before anything starts), claims the lock, and runs
the Pull on a thread with its own session, and `_relay` streams what it emits
with the same 15-second keepalive. Both emit one `processing` event per tab
they pull (through `on_progress`). The last event is the run's own result
dict, unchanged - the shape under [Pull All](#pull-all--execute_pull_all) -
or `{"status": "error", "message"}` when the run raised. A dropped connection
stops the events, not the Pull, which finishes and writes its log rows
anyway.

## Pull All — `execute_pull_all`

Runs `execute_pull_specific` for every tab in `TABS_IN_ORDER` (= `TAB_NAMES`), each with `action_type="Manual"` and `log_action=True`, so **every tab logs its own row** in addition to the master `Pull All` row.

Each tab runs with `split_acg_types=False`, and `split_acg_franchise_types` runs **once, after the last tab**, and commits: the split decides by a franchise's entries, and the Franchise tab restores before the entry tabs, so splitting there would find no manga and type every franchise `Anime`. A tab that could not be read leaves the split working from what did restore; the next Pull brings the `ACG` back from the Franchise tab and splits it again.

Skip-unreadable policy: a tab whose result has `reason == "sheet_unavailable"` is recorded in `unread_tabs` and the run **continues**; any other error stops the run (`Exception("Pull failed on tab ...")`).

**Warnings.** A run that pulled every tab answers `"status": "warning"` -
"completed with warnings" - rather than `"success"` when any of these holds,
and its `message` counts each kind: `"Pull completed with warnings: 2
unresolved reference(s); those rows did not restore; 7 tab(s) skipped:
restoring them needs admin.authz."`

- the [marker](#pull-restore-from-google-sheets) could not vouch for the sheet;
- a row did not restore (`unresolved_refs`);
- a franchise, series or collection link was left empty and the row restored
  without it (`empty_links`);
- a content rating was not on its list and restored as `unrestricted`
  (`unknown_content_ratings`);
- a link was ambiguous and skipped (`credit_conflicts`);
- a tab was skipped because the caller lacks `admin.authz` (`skipped_tabs`).
  That tab logs its own row, `Pull <tab>` / `Skipped`, its reason in
  `error_message`, among the run's operations.

A name a credit cell created because it matched nothing, and a franchise or
series a group cell created the same way (`created_entities`), is reported in
the result and `details_json` but is not a warning: creating what the sheet
names is the restore working.

| Outcome | Master log row | Last event |
|---|---|---|
| every tab restored, nothing to warn about | `Pull` / `Pull All` / `Success`, totals, `details_json` = `{"pulled": {tab: processed}, ...}` | `{"status": "success", "message": "Pull complete.", "tabs": [...], "details": {...}, "warnings": [], ...}` |
| every tab pulled, with warnings | `Partial`, `error_message` = the message followed by every unresolved reference, empty link, unknown content rating, ambiguous link and skipped tab | `{"status": "warning", "message": "Pull completed with warnings: ...", "warnings": [...], "unresolved_refs": [...], "empty_links": [...], "unknown_content_ratings": [...], "credit_conflicts": [...], "skipped_tabs": [...], "created_entities": [...]}` |
| the last Backup did not complete | `Failed` | `IncompleteBackup` raised; `{"status": "error", "message"}` |
| one or more tabs unreadable | `Failed`, `error_message` = `"Pull All incomplete. Tabs not pulled: ..."`, `details_json` = `{"pulled": ..., "unread": ...}` | `SheetsUnavailableError` raised; `{"status": "error", "message"}` |
| any other error | `Failed` with the message - the session is rolled back first, so a flush that failed mid-tab cannot take the audit row down with it | re-raised; `{"status": "error", "message"}` |

The admin page shows a warning as a yellow toast with the message; the
individual rows are in the log row.

**A Pull after a merge done on the other machine rolls tabs back.** When one
machine merges characters that have identities, a Pull on the other machine
rolls back the `Character Identity` and `Character Casting` tabs: the deferred
`fk_casting_identity` fails at commit while the local cast rows still name the
old character. Repeat the merge locally before running Pull.

## An area — `execute_pull_area`

`POST /api/data-control/pull/areas/{area}` pulls one **area** of the sheet
(`app/services/pipelines/areas.py`) instead of all of it. The areas, in the
order the admin page offers them (`GET /api/data-control/pull/areas`):

| Area | Own tabs | Child tabs |
|---|---|---|
| each of the twelve entry types (`anime` … `h-game`) | `Media` (filtered to the type), the entry tab | `User Media List`, `Order Item`, `Media Relation`, `Plan Next`, `Quote`, `Character Casting`, `Character Casting Voice`, `Meme`, `User Favorite`, `Note`, `Note Mark`, `Needs Work`, `Media Source`, `Source Value`, `Media Content Label`; and `Book Unit` + `User Book Unit Rating` for a book, `Game Copy` + the four `Game Choice` tabs for a game and an h-game, `User Highlight Group Order` for an h-comic and an h-game |
| `groups` | `Collection`, `Franchise`, `Series` | `Franchise Relation`, `Series Relation`, `User Rating`, `Plan Next`, `Note`, `Note Mark`, `Needs Work`, the three tier `Content Label` tabs |
| `orders` | `Order List`, `Order Section`, `Order Item` | `Order Follow`, `Order Follow Skip` |
| `options` | `System Options`, `System Option Scope`, `System Option Usage`, `System Option Alias` | |
| `system-configs` | `System Configs` | |
| `seasonal` | `Seasonal` | |

A gated type's area is listed, and accepted, only for a session that may see
the type (`visible_gated_types`); for any other session it is an unknown
area (**400**). A tab that is only ever a child - `Order Item` outside the
orders area, `Note`, `Quote`, `Meme`, `Media Relation` - is not an area of
its own.

The run pulls, in restore order (`area_tabs`):

1. **The parent tabs, whole**: every tab the own and child tabs cite through
   `SheetTab.parents`, transitively - for an entry area `Users`, `System
   Options`, `Content Label`, `Person`, `Studio`, `Publisher`, `Character`,
   `Character Identity`, the three tiers, `Order List` and `Order Section`.
   `Media` and the entry tabs are never pulled as somebody else's parent:
   `Media` whole would add `media` rows with no entry behind them, and another
   type is its own area.
2. **The own tabs**, whole - except `Media`, which an entry area pulls
   filtered to its `media_type`.
3. **The child tabs, filtered** (`row_selector`): a row is kept when one of
   its links onto an own or child tab names a row that tab kept - a `Quote`
   by `media_id`, a `Media Relation` when **either** end is in the area, a
   `Character Casting` by `entry_id` and its voices by `casting_id`, a list
   row by `(media_type, public_id)`, a `Book Unit` by `book_id` and its
   ratings by `unit_id`, a `Note Mark` by `note_id`, a `User Favorite` by its
   quote or meme. A tab that cites itself keeps the rows hanging off a kept
   row to any depth, so a note nested under an entry's note comes with it.

The authorization tabs are skipped for a caller without `admin.authz`, as in
Pull All. Each tab logs its own row under the run's `Pull <area label>` row
(`Pull Anime`, `Pull Groups`, ...), and the run reports, warns and logs
exactly as Pull All does, adding the tabs it pulled (`tabs`). The ACG split
and the stashed-remark pass run once after the last tab, as in Pull All.
