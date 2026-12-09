# Google Sheets

Last verified: 2026-12-09

Sheets is the backup target and restore source. This page is the one place for both: the client (`app/services/integrations/sheets.py`, which contains no database logic — it only moves matrices in and out of tabs), [Backup](#backup), the [tab registry](#sheet-tab-registry-tabspy) and [Pull](#pull-restore-from-google-sheets). How data crosses between the two machines on it is [switching-environments.md](../switching-environments.md).

| Item | Value |
|---|---|
| Library | `gspread` (pinned `6.2.1` in `requirements.txt`) with `google-auth`. Scopes: `spreadsheets` and `drive`. |
| Credentials | `settings.google_credentials_json` (a JSON string) → `Credentials.from_service_account_info`; if unset, `Credentials.from_service_account_file("credentials.json")`. **The two branches are split by environment and neither is tested** — see below. |
| Spreadsheet | opened by key: writes from `settings.google_sheet_id`; reads (`get_google_sheet_tab(..., for_read=True)`, which is what `get_all_raw_rows` asks for) from `settings.google_pull_sheet_id` when it is set, else the same `google_sheet_id`. Neither set → `ValueError`. |
| Tabs | `get_google_sheet_tab(tab_name)` creates a missing tab with `rows=1000, cols=50` - except in the pull sheet, which is never written: a tab missing there raises `SheetsUnavailableError`, so Pull reports it rather than reading the table as empty. |
| Read | `get_all_raw_rows(tab_name)` → `worksheet.get_all_values()`. `[]` means an empty tab; an unreadable tab raises `SheetsUnavailableError` so Pull cannot mistake an outage for "no data". |
| Write | `bulk_overwrite_sheet(tab_name, matrix)` refuses an empty matrix, and raises `WouldBlankTab` for a header-only write over a tab that holds data; otherwise it writes the new data at `A1` **first**, then `batch_clear`s the leftover rows/columns beyond it — a failed write leaves the previous backup intact. |
| Whole sheet | `delete_unlisted_tabs(keep)` deletes every tab of the backup sheet not in `keep`; `read_backup_info()` reads the `Backup Info` tab of the sheet Pull reads, `None` when it has none, and never creates it. |

**Which branch runs depends on the machine, and each is proven only where the
other never executes.** The development machines hold a `credentials.json` in
the project root and leave `GOOGLE_CREDENTIALS_JSON` unset, so they take the
file branch. The production box has no such file and sets the variable — the
container already receives `.env`, and a file would need its own bind mount, so
`.dockerignore` excludes it — so it takes the `from_service_account_info`
branch. CI sets neither, and no test exercises either: the Sheets tests mock
above credential loading.

The consequence for anyone editing that function: **local success proves only
half of it.** A change that breaks the variable branch passes everything
reachable from a development machine and fails first on the box, where the
nightly `media-sheets` job is what surfaces it — as a Healthchecks failure
alert, not as silence.

## Error classification and retry (`_execute_with_retry`)

Every gspread call goes through `_execute_with_retry(func, *args, max_retries=3)`. `_status_code` digs the HTTP status out of a gspread `APIError` from `error.response.status_code`, then `error.code`, then the message (`[503]` or `'code': 503`, anchored so a "503" inside ordinary text is not mistaken for a status).

| Status | Treatment |
|---|---|
| 429 (quota) | wait `60 × (attempt + 1)` seconds, up to 3 attempts |
| 500 / 502 / 503 / 504 (`TRANSIENT_STATUS_CODES`) | wait `2 ** (attempt + 1)` seconds, up to 3 attempts |
| anything else | raised immediately — it is about the request, not Google |
| retries exhausted | `SheetsUnavailableError` |

No sleep happens after the final attempt.

## The `USER_ENTERED` apostrophe rule

Backup writes with `value_input_option="USER_ENTERED"`, under which Sheets parses a bare `2024-05-17` into a date cell and `get_all_values` later returns the locale rendering (`5/17/2024`), corrupting every release date on the first backup-then-pull cycle. So `format_model_for_sheet` in `app/utils/formatter.py` prefixes each value in a release-date column (`release_date.DATE_COLUMNS[tablename]`) with a leading apostrophe: `'2024-05-17`. Sheets stores that as text and the apostrophe is not part of the value on read.

## Backup

Steps: [D6](../business-logic/D6-google-sheet.md#backup-database--google-sheet).

`execute_backup(db, action_type)` in `backup.py`. Called automatically at the end of Fill All / Replace All (`action_type="Auto"`) and by the nightly `deploy/backup/sheets.sh`. `POST /api/data-control/backup` (`action_type="Manual"`) goes through `start_backup` instead, which runs the same steps on a worker thread (below).

**One Backup at a time, and never during a Pull, a Fill, a Replace or a Calculate.** Every Backup first takes a PostgreSQL session-level advisory lock (`BACKUP_LOCK_KEY`, declared in `worker.py`) on a connection of its own, so the web app and the separate `sheets.sh` process exclude each other. A second Backup — or any Backup while a Pull holds `PULL_LOCK_KEY`, since it would write a half-restored database over the sheet the Pull is reading, or while a Fill, Replace or Calculate holds `PIPELINE_LOCK_KEY`, since it would write half-filled or half-derived values — raises `BackupAlreadyRunning` before it reads or writes anything and logs no row; the route answers it with **409** ("A fill, replace or calculation is running. Back up once it has finished." for the last), and the nightly job's run fails with the same message. The Backup ending Fill All / Replace All is part of that run and passes `part_of_run=True`, so the pipeline lock its own run holds does not refuse it; a Fill All / Replace All that reaches its Auto Backup while another Backup or a Pull runs ends `Failed` with that message. Two writers on one sheet would each trim what the other wrote and share one per-minute Sheets quota. PostgreSQL drops the lock with its connection, so a process that dies cannot leave it held.

**The wrong-database guard comes first.** A database whose `Media` table is
empty is never this installation's catalogue - it is an empty worktree
database or the wrong `DATABASE_URL` - so Backup raises `EmptyDatabase` and
logs `Failed` before it writes anything, the marker included.

**A marker brackets the run.** Backup writes its own tab, `Backup Info`
(`BACKUP_INFO_TAB` in `sheets.py`; `marker.py` holds its format): two
columns, `key` and `value`, with the rows `started_at`, `completed_at`,
`skipped_tabs` (a count) and `skipped` (the names). It is written **first**,
with `started_at` and a blank `completed_at`, and **last**, with both and the
skipped tabs. A Backup that dies halfway therefore leaves a marker that says
it started and did not complete, and Pull refuses that sheet
([Pull](#pull-restore-from-google-sheets)). The tab is not in `SHEET_TABS`:
Pull never restores it and Backup never deletes it.

**The manual route streams, and the Backup outlives it.** Production sits behind a Cloudflare Tunnel, which answers 524 to a request that sends nothing for about 100 seconds, and a full Backup (67 tabs at a few seconds each, longer through a Sheets 429 pause) takes longer than that. So `POST /backup` claims the lock, starts the Backup on a thread with its own session, and relays its progress as SSE: one `processing` event per tab (`current_entry` = tab name, `processed` / `total`), then `success`, `warning` or `error`, with a `: keepalive` comment every 15 seconds (`STREAM_KEEPALIVE_SECONDS`) while a tab is slow. The relay is `_relay` in `data_control.py`, which Pull uses too. The thread never waits on its listener: a reloaded page or a dropped connection stops the events, not the Backup, which finishes and writes its log row anyway — a sheet with some tabs new and some old is a worse restore point than either. The thread carries the request's context, so its log lines keep the starting request's `request_id`.

Steps, for each tab in `SHEET_TABS` order ([the tab list](#the-tab-list)):

1. `tab.rows(db)` — every row of the table, narrowed by the tab's `row_filter` where it has one. Only `Users` has one: it leaves out `pending` accounts.
2. Headers are the model's column names (`tab.model.__table__.columns`); each row is formatted with `format_model_for_sheet`.
3. If the tab has a `media_type` (the twelve entry tabs), the credit and tag link columns are appended **after** the plain columns: `sheet_link_headers(media_type)` gives the legacy header names (studio, director, genre_main, ...) and `sheet_link_rows(db, media_type, rows)` fills them in a fixed number of queries. Each cell is a **JSON list** (`sheet_list_cell` in `app/utils/name_normalize.py`): a credit as `{"name": ..., "remark": ...}`, so the credit's remark travels, a tag as its value - `[{"name": "MAPPA", "remark": null}]`, `["Action", "Comedy"]`, `[]` for none. A name holding a comma stays one name. The `Character` tab's `appearance` and `trait` cells are JSON lists of values the same way. Pull matches these by header name, never by position, so appending them is safe.
4. `bulk_overwrite_sheet(tab.name, [headers] + matrix)` (`app/services/integrations/sheets.py`): **write first, trim after**. It updates from `A1` with `USER_ENTERED`, then `batch_clear`s only the cells beyond the new data (rows below, columns to the right). A failed write therefore leaves the previous backup intact rather than a blank tab. **Two refusals.** An empty matrix raises `ValueError`, and a **header-only** write over a tab that already has data raises `WouldBlankTab` before writing anything. The second is the one that matters: Backup always calls this as `[headers] + matrix`, which is never falsy, so an **empty table** arrives as a header-only write, and written and trimmed it would erase every row beneath the header - the shape of a Backup run against the wrong database (an empty worktree database, the wrong `DATABASE_URL`). An empty *table* is not by itself wrong — `Character`, `Character Identity`, `Character Casting` and `Media Content Label` can be legitimately empty — so the rule is not “refuse every header-only write” but **“refuse to blank a tab that currently has data”**, probed with one small read and only when the matrix has no data rows. The probe asks whether any **cell** in the first data row holds a value, not merely whether the API returned something: gspread answers an empty cell with `[[]]`, which is truthy, so a bare truthiness check would refuse every legitimately empty tab. Backup catches `WouldBlankTab`: that one tab is **skipped** and keeps its older copy, the rest are backed up, and the run reports it.

**The Does not exist marks travel as one column per entry tab.** Each of the
twelve entry tables has a `field_marks` column, so it is one of the plain
columns of step 2: a media entry's marks are one cell holding the JSON object,
`{"mal_link": "does_not_exist"}`, and a media entry with none has a blank cell.
Pull reads it back through `_field_marks_from_sheet` (`app/utils/formatter.py`)
in every entry tab's parser: the object's `"does_not_exist"` pairs are restored
as they are, and a blank cell, or one a hand edit left holding anything other
than an object, restores as no marks rather than refusing the row. Pull writes
them verbatim - it does not drop a mark whose field the row also fills
([R3](../business-logic/R03-data-completeness.md#does-not-exist-mark)).

After the last tab, `delete_unlisted_tabs` deletes every tab of the backup
sheet (`GOOGLE_SHEET_ID`, never the pull sheet) that is neither in
`SHEET_TABS` nor `Backup Info` - a tab under a title the registry no longer
uses, the spreadsheet's own first tab, anything added by hand. So the sheet
holds exactly the tabs Pull reads. Then the marker is written with
`completed_at`.

Outcome:

| Result | Log row | HTTP |
|---|---|---|
| all tabs written | `Backup` / `Backup` / `Success`, `details_json` = `{"skipped_tabs": [], "deleted_tabs": [...]}` | `execute_backup` returns `{"status": "success", "message": "All tabs backed up to Google Sheets", "skipped_tabs": [], "deleted_tabs": [...]}`; the route streams it as the final `success` event |
| a tab skipped (`WouldBlankTab`) | `Partial`, `error_message` naming the skipped tabs | `{"status": "warning", "message": "Backup completed with warnings: N tab(s) skipped ...", "skipped_tabs": [...], "deleted_tabs": [...]}`; the admin page shows it as a yellow toast |
| the `Media` table is empty | `Failed` | `EmptyDatabase`; nothing written, not even the marker |
| any other exception | `Backup` / `Backup` / `Failed` with `error_message` | `execute_backup` re-raises; the route streams a final `error` event with the message. The marker is left saying the run started and did not complete |
| another Backup, a Pull, or a Fill, Replace or Calculate running | none | `BackupAlreadyRunning`; the route answers **409** |

---

## Sheet tab registry (`tabs.py`)

**Pipelines write catalogue columns only.** Fill, Replace, Pull and the
autofill hooks may not touch anybody's `user_media_list` row - status, rating
and progress are one person's, and a pipeline that rewrote them would be
silent data loss the moment there is more than one user. It is silent for a
second reason: a pipeline setting an attribute the model does not declare
raises on `Model(**dict)` but **not** on `setattr`, and Pull upserts with
`setattr`. The rule is enforced statically by
`tests/services/test_pipelines_write_no_personal_columns.py`, which derives
the forbidden names from `LIST_FIELDS` so a new column on `user_media_list` is
guarded from the day it lands. The personal values travel in the **User Media
List** tab instead, and the twelve media tabs' parsers do not emit them. The
same holds one level out: a rating or expectation of a collection, franchise,
series, character, identity, person, studio or publisher travels in the **User Rating**
tab, a book unit's rating and remark in **User Book Unit Rating**, an
h-comic's or h-game's highlight group order in **User Highlight Group
Order**, an account's favourite quotes and memes in **User Favorite**, and
the tier, entity, Book Unit, H-Comic, H-Game, Quote and Meme tabs carry none
of them.

The restore order follows from that: `users` and every media tab must land
before **User Media List**, because a list row is keyed by `(user_id,
media_id)` and resolves both by natural key. **Game Copy** and
**Game Choice Mark** are restored to the installation owner rather than to
whatever `user_id` the sheet carries, since a uuid in the sheet names
whichever database wrote it.

`SHEET_TABS` is the single list Backup writes and Pull restores.

**Every tab declares what it cites.** `SheetTab.parents` is a tuple of
`Link`s, each naming the citing tab's sheet columns, the parent tab, and the
parent's columns they hold: most are one uuid column onto the parent's
`system_id` (`L("media_id", "Media")`), a per-user tab names `Users` by
`username` (`BY_USERNAME`), a list row names `Media` by `(media_type,
public_id)`, and a link with no columns (`CELL_LINK`) is one named inside a
cell - an entry tab's credit and tag cells name `Person`, `Studio`,
`Publisher` and `System Options`, and the Character tab's tag cells `System
Options`. `tests/api/test_sheet_restore_order.py` holds the declarations to
the models: every foreign key onto another tab's table is declared, nothing
else is except those cell links, every declared parent restores first, and every column a
link names is one Backup writes. The one foreign key left undeclared is
`collection.cover_franchise_id`, which points forward (collection and
franchise cite each other). The area Pull reads the same declarations
([An area](#an-area--execute_pull_area)).

### The restore-order contract

Its order is the **restore** order and is **strict**. Most references are
real foreign keys, so an out-of-order restore raises a `ForeignKeyViolation`
at the tab's commit and rolls back **every row on that tab** — for
`User Media List`, every user's entire list. Adding a tab means placing it
correctly, not placing it last.

The chains that must hold:

```
Users            ->  before  User Media List   (user_media_list.user_id)
Media            ->  before  User Media List   (user_media_list.media_id)
Media            ->  before  the twelve media tabs (detail.system_id -> media)
Collection -> Franchise -> Series -> Media
Order List -> Order Section -> Order Item -> Order Follow -> Order Follow Skip
Person / Studio / Publisher / Character / Content Label -> the media tabs
Character -> Character Identity -> Character Casting
Users, Collection / Franchise / Series, Character / Character Identity / Person / Studio / Publisher -> User Rating
Users, Book Unit -> User Book Unit Rating
Users, Media, H-Comic, H-Game -> User Highlight Group Order
Users, Note      -> Note Mark
Users, Quote, Meme -> User Favorite
Collection, Franchise, Series, Media -> Needs Work
```

`Users` is first because nothing in the sheet points at it, and `Plan Next`,
`Seasonal`, `Order Follow`, `User Rating`, `User Book Unit Rating`, `User Highlight Group Order`, `Game Copy`, `Game Choice Mark`, `Note Mark` and `User Favorite` all carry a NOT NULL `user_id`, and `Order Follow Skip` names its follow by `username`. The enforcement is
`tests/api/test_sheet_restore_order.py`; move the tab rather than weaken the
test. It is first for a second reason too: every tab that files a row under
the [installation owner](#the-installation-owner) reads the owner from the
`users` table, and the owner is data on the Users tab, so restored any later
the sheet's owner would arrive after the rows that needed it.
`tests/api/test_pull_users_first.py` asserts the order Pull All actually
iterates.

#### The installation owner

`installation_owner_id(db)` (`app/services/domain/user_list.py`) is whose
account a restore or Calculate files a personal row under when the row itself
does not say. It answers, in order:

1. the account holding `users.is_installation_owner`, whatever its status,
   unless its role is `admin` - no admin account is the owner;
2. else the first `active` account, by username, whose role is not `admin`,
   `guest` or `shared` (`NEVER_OWNER_ROLE_NAMES`);
3. else **None** — never the admin, which keeps no personal data.

**None skips the row, and the report says so by name.** Every row Pull could
not file for want of an owner — `User Media List`, `Plan Next`, `Seasonal`,
`Order Follow`, `User Rating` and `User Book Unit Rating` on a sheet
with no `username` header, a `Note`, `Quote` or `Meme` row whose author is
unknown here, and every `Game Copy` and `Game Choice Mark` row — is counted in the tab's `owner_missing`, as well as in
`rows_skipped`, and the tab adds one line to `unresolved_refs`:

```
<tab>: no installation owner: N row(s) skipped
```

(`user_list.no_owner_message`). Those rows are not bad: they restore once an
owner exists — the Users tab's `is_installation_owner`, or an active member
account — so set one and Pull again. Because the line is in
`unresolved_refs`, a Pull that hit it answers `warning` and logs its master
row `Partial` ([Pull All](#pull-all--execute_pull_all)). Calculate derives no
reader's half without an owner and says so the same way
([6](../data-actions.md#6-calculate-all)).

### The tab list

| # | Tab name | Model | `media_type` key |
|---|---|---|---|
| 1 | `Users` | `User` |  |
| 2 | `System Options` | `SystemOption` |  |
| 3 | `System Option Scope` | `SystemOptionScope` |  |
| 4 | `System Option Usage` | `SystemOptionUsage` |  |
| 5 | `System Option Alias` | `SystemOptionAlias` |  |
| 6 | `Content Label` | `ContentLabel` |  |
| 7 | `Person` | `Person` |  |
| 8 | `Person Role` | `PersonRole` |  |
| 9 | `Person Membership` | `PersonMembership` |  |
| 10 | `Studio` | `Studio` |  |
| 11 | `Publisher` | `Publisher` |  |
| 12 | `Company Relation` | `CompanyRelation` |  |
| 13 | `Person Affiliation` | `PersonAffiliation` |  |
| 14 | `Publisher Scope` | `PublisherScope` |  |
| 15 | `Character` | `Character` |  |
| 16 | `Character Identity` | `CharacterIdentity` |  |
| 17 | `System Configs` | `SystemConfigs` |  |
| 18 | `Collection` | `Collection` |  |
| 19 | `Franchise` | `Franchise` |  |
| 20 | `Franchise Relation` | `FranchiseRelation` |  |
| 21 | `Series` | `Series` |  |
| 22 | `Series Relation` | `SeriesRelation` |  |
| 23 | `User Rating` | `UserRating` |  |
| 24 | `Media` | `Media` |  |
| 25 | `Anime` | `Anime` | `anime` |
| 26 | `Anime Movie` | `AnimeMovies` | `anime-movie` |
| 27 | `Movies` | `Movies` | `movie` |
| 28 | `TV Shows` | `TVShows` | `tv-show` |
| 29 | `Cartoons` | `Cartoon` | `cartoon` |
| 30 | `Manga` | `Manga` | `manga` |
| 31 | `Book` | `Book` | `book` |
| 32 | `Book Unit` | `BookUnit` |  |
| 33 | `User Book Unit Rating` | `UserBookUnitRating` |  |
| 34 | `Comic` | `Comic` | `comic` |
| 35 | `Game` | `Game` | `game` |
| 36 | `Game Copy` | `GameCopy` |  |
| 37 | `Game Choice Node` | `GameChoiceNode` |  |
| 38 | `Game Choice Edge` | `GameChoiceEdge` |  |
| 39 | `Game Choice Mark` | `GameChoiceMark` |  |
| 40 | `H-Comic` | `HComic` | `h-comic` |
| 41 | `Hentai` | `Hentai` | `hentai` |
| 42 | `H-Game` | `HGame` | `h-game` |
| 43 | `User Media List` | `UserMediaList` |  |
| 44 | `User Highlight Group Order` | `UserHighlightGroupOrder` |  |
| 45 | `Order List` | `OrderList` |  |
| 46 | `Order Section` | `OrderSection` |  |
| 47 | `Order Item` | `OrderItem` |  |
| 48 | `Order Follow` | `OrderFollow` |  |
| 49 | `Order Follow Skip` | `OrderFollowSkip` |  |
| 50 | `Media Relation` | `MediaRelation` |  |
| 51 | `Plan Next` | `PlanNext` |  |
| 52 | `Quote` | `Quote` |  |
| 53 | `Character Casting` | `CharacterCasting` |  |
| 54 | `Character Casting Voice` | `CharacterCastingVoice` |  |
| 55 | `Meme` | `Meme` |  |
| 56 | `User Favorite` | `UserFavorite` |  |
| 57 | `Note` | `Note` |  |
| 58 | `Note Mark` | `NoteMark` |  |
| 59 | `Needs Work` | `NeedsWork` |  |
| 60 | `Resources` | `ResourceNode` |  |
| 61 | `Media Source` | `MediaSource` |  |
| 62 | `Source Value` | `SourceValue` | `media_id` is an entry id; `id` is minted per database |
| 63 | `Media Content Label` | `MediaContentLabel` |  |
| 64 | `Franchise Content Label` | `FranchiseContentLabel` |  |
| 65 | `Collection Content Label` | `CollectionContentLabel` |  |
| 66 | `Series Content Label` | `SeriesContentLabel` |  |
| 67 | `Seasonal` | `Seasonal` |  |

`Media` sits immediately before the twelve entry tabs: every entry table has a
composite FK `(system_id, media_type)` up to `media`, and although that FK is
deferred, Pull commits tab by tab, so an entry tab restored first would fail at
its own commit. Each of the twelve entry tabs drops its constant `media_type`
column and appends a derived, read-only `display_name` for the human reader;
Pull drops any header that is not a column of the model (`drop_non_columns`).

**`Movies`** and **`Anime Movie`** carry `release_status`, in the film
vocabulary (`Not Released` / `Released` / `Canceled`), and `Anime Movie` also
`release_type`. A tab written before a film's `airing_status` became
`release_status` carries `airing_status` and no `release_status`:
`parse_movie_from_sheet` and `parse_anime_movie_from_sheet` read it into
`release_status`, mapping `Not Yet Aired` and `Rumored` to `Not Released` and
`Airing` and `Finished Airing` to `Released`, and Pull puts the derived key
back after its header filter, only when the sheet carries no `release_status`.
`RENAMED_HEADERS` in `pull.py` lists `airing_status` for both tabs, so
`unexpected_headers` does not report it. Such a tab has no `release_type`
column either, so a row it inserts is `Cinema` and a row it updates keeps the
type it had. On the airing types (`Anime`, `TV Shows`, `Cartoons`, `Hentai`)
a `Rumored` cell reads as `Not Yet Aired`, and on `User Media List` a movie's
or an anime movie's `Watch When Airs` reads as `Watch When Released`. Backup
writes the current headers from A1 and clears the columns past them, so the
next Backup leaves no old header on the sheet.

**`Book Unit`** carries each unit's `release_date_jp`, `release_date_tw` and
`cover_image_file`, and **`Manga`** its next volume's
`next_vol_release_date_jp` and `next_vol_release_date_tw`. The four dates are
written as text cells, as every release date is (`DATE_COLUMNS` in
`app/utils/release_date.py`), and read back through `release_date.normalize`.
A tab backed up before these columns existed has no such header: its parser
reads each missing cell as `null`, so the tab still restores, with those
values empty.

A tab backed up before a column was renamed still restores. `RENAMED_COLUMNS`
in `pull.py` names the old header and the columns its parser reads it into -
the Anime tab's single `release_date` into both `release_date_jp` and
`release_date_tw` and its `original_or_remake` into the boolean `is_remake`
(`Remake` is `true`, anything else `false`), the Cartoons tab's `length_ep_min` into `runtime_min`, the
Book tab's `novel_name_*` into `book_name_*` and its single `release_date`
into `release_date_jp` only (it was always the original's date, so
`release_date_tw` starts empty), and the Book Unit tab's `novel_id` into
`book_id` - and Pull keeps those values past its header filter only when the
sheet carries none of the new headers, so a current sheet is read exactly as
written. Every old header is in `RENAMED_HEADERS`, and the Book tab's dropped
`read_order` is in `RETIRED_HEADERS`, so `unexpected_headers` reports none of
them.

**Headers and cells from before the Book type still restore.** Backup
writes only the current names and deletes every tab it does not write, so
Pull reads each tab under its current title and no other. A sheet's headers
and cells are still as old as its last Backup, so Pull maps two kinds of
older name onto the current ones before anything parses a row
(`app/services/pipelines/legacy_names.py`):

- **Headers**, through `RENAMED_COLUMNS` above.
- **Cell values** (`legacy_cell_values`). The media-type key `novel` becomes
  `book` in the type, scope and owner columns of Media, User Media List, User
  Highlight Group Order, Plan Next, Character Casting, Character Casting
  Voice, Media Relation (both ends), Person Role, Publisher Scope, System
  Option Scope, Note and Meme; a `novel/` cover path on Media and Book becomes
  `book/`; the Book tab's old `type` vocabulary maps `Light Novel` → `輕小說`,
  `Novel` → `小說`, `Web` → `網路小說`, `Other` → `其他`, and its English
  `region` codes their Chinese names, `Western` → `歐美`, `JP` → `日本`,
  `CN` → `中國`, `KR` → `韓國`, `TW` → `台灣` (`BOOK_REGION_RENAMES`); the
  Franchise tab's
  `Novel` franchise-type token becomes `Book` (token-wise, never listed twice)
  and a `type_covers` choice under `Novel` moves to `Book` unless one is
  already filed there; and System Configs' `form_defaults:novel` and
  `random_picker_defaults:novel` become `...:book`, with the field names
  (`novel_name_*`, `release_date`) and `type` values inside renamed. A row
  already in the current spelling comes back unchanged.
A TV Shows tab with no `airing_type` header leaves an existing show's value
as it is and gives a new one the column default, `TV`.

**`Users`** carries `id`, `username`, `is_installation_owner`, `status`, `open_request_limit`, `mode_ceiling`, `mode_default`, the four feature switches (`feature_quotes_memes`, `feature_favourites`, `feature_music_status`, `feature_mod_status`) and `role`.
An older sheet whose Users tab still has a `list_is_public` header Pulls
cleanly: `RETIRED_HEADERS` in `pull.py` names it, so `unexpected_headers` does
not report it among the run's `unresolved_refs` the way it reports a stale
header, and the value is not read.
`hashed_password`, `role_id` and `session_version` are dropped.
`session_version` because it is this machine's revocation counter: carried
across, it would sign people out on the other machine for nothing, or roll a
counter back and revive a token revoked here. `role_id` because
`role.system_id` is minted per database by `ensure_rbac_seed`, so the role
**name** travels instead and Pull resolves it locally - the same arrangement
`Media Source` has with `option_id`; a role name this database does not know
skips the row and lands in `unresolved_refs`, because `users.role_id` is NOT
NULL with `ondelete="RESTRICT"` and one bad row must not cost every other
account. `hashed_password` because it is credential material for other
people's accounts and a Backup writes the sheet outside this database's trust
boundary; Pull stamps `UNUSABLE_PASSWORD_HASH` on an account it creates and
**never** touches an existing account's hash. The identity is `username`
(UNIQUE), not `id`: the lifespan mints the `admin` account on every machine,
so the same person holds a different uuid here and there.

The tab carries **`status`** for `active` and `disabled`, so a Pull does not
re-activate an account disabled on the other machine. Any other value, and a
sheet with no `status` column, sets nothing: an existing account keeps its own
status and a new one starts `active`, the column default. `pending` does not
travel - a registration is approved on the machine it arrived on - and Backup
writes no row at all for a pending account.

The tab also carries **`is_installation_owner`**, so the two machines agree
about whose collection this is. A restored `true` clears the flag from
whatever other local account held it first: `ix_one_installation_owner` is
unique across the whole table, and without the clearing step the tab would
raise at its commit and roll back **every** account. The row's own account
(by username) is not cleared, so a sheet naming the local owner leaves it the
owner. **An admin-role row is restored without the flag** - no admin account
is the owner - and the tab adds `Users: '<name>' is an admin account and
cannot be the installation owner; restored without the flag` to
`unresolved_refs`; the clearing step does not run for it, so the local holder
keeps its flag. `parse_user_from_sheet` is an
explicit projection, so a column added to the User model does not travel until
it is named there. `open_request_limit` is named there; a blank cell is NULL
(no limit), and a sheet with no header for it leaves the local value alone.
The four feature switches are named there too: a blank cell is false, a
sheet with no header for one leaves the local value alone, and an account the
Pull creates gets false. A switch restored onto an account that is not `user`
or `super` is stored but opens nothing, because the feature gate asks the role
as well as the column ([authorization.md](../authorization.md#per-account-feature-switches)).

**Requests are not on the sheet.** `user_request` has no tab, so Backup and
Pull never touch it: the inbox lives on the box and in its own dumps, and a
Pull would otherwise overwrite it with a development machine's.

**OMDb's request counter is not on the sheet.** `external_api_usage` has no
tab, so Backup and Pull never touch it: it counts this database's own OMDb
requests per Taipei day, and a Pull would otherwise hand one machine another's
count ([tmdb-omdb.md](tmdb-omdb.md#omdbs-daily-quota)). The `ratings_refreshed_at`
column on the Movies, TV Shows and Cartoons tabs does travel, so the bulk
Replace's oldest-first order survives a machine switch. So does
`hltb_missed_at` on the Game and H-Game tabs, read back by
`parse_game_from_sheet` / `parse_h_game_from_sheet`: a machine that pulled
does not search HowLongToBeat again, on Fill, for a game the other machine
already found nothing for ([howlongtobeat.md](howlongtobeat.md#when-it-runs-and-how-often-it-asks)).

**The image library is not on the sheet, and neither is a person's gallery of
works.** `image` and `image_attachment` have no tab. An owner's single picture
still travels as a key - `photo_file`, `cover_image_file` and the rest are
columns on their own tabs - but the file behind it does not, so on the other
machine it is a reference with no bytes until the image is uploaded or
downloaded there. A gallery has no column on `person` at all, so nothing of it
travels: it lives on the machine that took the uploads (the box, in
production) and in its database dump and the nightly `static/library/` sync ([deployment-selfhost.md](../deployment-selfhost.md#backups)).

**`User Media List`** carries every user's list rows. `user_id`, `media_id`
and `system_id` are dropped for `username`, `media_type` and `public_id` -
both pairs are exact (`users.username` UNIQUE, `uq_media_type_public_id`), and
a human reads this tab during an environment switch. Its natural key is
`(user_id, media_id)` = `uq_user_media`, compared after both have been
resolved to local uuids. A reference that resolves to nothing skips the row
and lands in `unresolved_refs`.

`time_fin` (Paused at) is written as a **text cell**: Backup prefixes it with
an apostrophe (`TEXT_CELL_COLUMNS` in `app/utils/formatter.py`, the same
treatment release dates get), because under `USER_ENTERED` Sheets would read
`14:35` or `1:10:00` as a time of day and hand back its own rendering on the
next Pull. Pull drops one leading apostrophe if a cell still carries it
(`_text_cell_from_sheet`), and restores the value verbatim - neither clearing
rule in [R12](../business-logic/R12-personal-tracking.md#completed-date-and-paused-at)
runs on a restore.

`is_pinged` travels as `TRUE` / `FALSE`. The column is NOT NULL, so a blank
cell - a sheet backed up before the column existed - restores as `false`.

**`Plan Next`, `Seasonal`, `Order Follow`, `User Rating` and `User Book Unit Rating`** drop `user_id` for `username` too, for the same
reason (the follow and the two rating tabs have carried `username` from their first day, so they meet the fallback below only for a hand-built sheet). **`Order Follow Skip`** drops `follow_id` and writes `username` and `list_id` in its place: a follow is matched by its natural key, so its uuid may differ between databases, and Pull finds the local follow of that order by that user. A row whose follow is not here is skipped and reported. `Order Follow`'s `importance` restores as written, coerced to `Normal` when blank or unknown; a sheet backed up before the column existed leaves a local follow's importance alone and gives a new one `Normal`. Pull falls back to `_restore_owner_id` — the [installation owner](#the-installation-owner), and with none the row is skipped and counted — **only** when the header is absent
altogether, which means a sheet written before the column existed and in which
everything did belong to one person. A `username` that is present and names
nobody skips the row and lands in `unresolved_refs` rather than being quietly
filed under somebody else. `seasonal`'s
primary key **is** the `(user_id, seasonal)` pair, so the user is not
decoration there: without it a Pull updates whichever user's row for that
season happened to be first.

**`User Rating`** carries every account's rating and expectation rows. Its
natural key is `uq_user_rating_owner` - `user_id` plus the eight owner
columns, exactly one of them set. The tier, character and identity owner ids
travel as they are; `person_id`, `studio_id` and `publisher_id` are minted per database
and are translated through their own tabs (`DERIVED_IDENTITY_PARENTS`).
**`User Book Unit Rating`** keys on `(user_id, unit_id)` =
`uq_user_book_unit`; `unit_id` travels unchanged.
**`User Highlight Group Order`** carries every account's order of the
highlight groups on an h-comic or h-game, keyed naturally as `User Media
List` is: Backup drops `system_id`, `user_id` and `media_id` and writes
`media_type`, `public_id` and `username`, and Pull resolves them back
(`resolve_user_media_list_key`) and matches on `(user_id, media_id)` =
`uq_user_highlight_group_order`. `group_order` travels as JSON text and is
normalised as the write path does; a row naming an entry of another type, an
unknown entry or an unknown user, or an order that is not a list of names, is
skipped and named in `unresolved_refs`, and an empty order is skipped.
**`Media Relation`** rows whose `from` or `to` end names no entry of that type
here are skipped and named in `unresolved_refs`
(`_missing_relation_endpoint`): both ends are foreign keys onto `media`, so
writing one would roll back every relation in the tab at its commit.
**`Character Casting`** and **`Character Casting Voice`** rows whose
`(media_type, entry_id)` names no media entry here are skipped and named in
`unresolved_refs` the same way (`_missing_cast_entry`): a cast row's pair is
`fk_casting_media` onto `media`, and a voice's is a key onto its cast row.

**An H-Comic highlight's labels travel in `fields`** (`fields.label`, a
list). A sheet backed up while the Label was free text holds it in `kind`;
Pull files that text as the row's one label and clears `kind`, as revision
`h1l2labeltag3` moved the local rows. Pull does not add it to the
`H-Comic Highlight Label` category - the System Option tab restores the
category - so a label the sheet's category lacks joins it on the row's next
save.

**The Note tab's owner columns** are every owner column of `note`, the five
entity columns (`studio_id`, `publisher_id`, `person_id`, `character_id`,
`identity_id`) after `series_id`.

**The Note tab carries `personal`**, after `section`, and a `public` column
at its end. In 優點, 缺點 and 優缺點, whose writer picks each row's kind
(`kind_choice`), the kind is read from `public` instead: Backup writes TRUE on
a public row of those sections and a blank everywhere else, and Pull restores
one of their rows as public only when `public` says TRUE. Those sections were
personal-scope before, so an older sheet holds their rows with `personal`
FALSE and no `public` column, and every one restores personal - reading
`personal` would have published them. Elsewhere `personal` decides. A personal row of a
mixed section restores under its author by `username`, like every Note row,
and keeps its kind; a blank cell reads false. A backup taken before the
column existed has no `personal` header, and every row it holds restores as
catalogue - the column's default, and all such a backup can hold. A personal
row is never retargeted at a local row by content: the twin match reads
catalogue rows only, on both sides, since a personal row is never minted per
database.

**`Note Mark`** carries every account's personal values on catalogue note
rows (collected, the amount collected, beaten, completion, my value, the
music and mod statuses - see [systems/notes.md](../systems/notes.md)). Backup
drops `user_id` for `username`; `note_id` is the note's uuid and `values`
travels as JSON text. Pull resolves the name (an unknown one skips the row
and names it in `unresolved_refs`), matches on `(user_id, note_id)` =
`uq_note_mark_user_note`, and translates a `note_id` this database does not
hold through the Note tab (`DERIVED_IDENTITY_PARENTS`): a `music_status` row
by owner and list, any other row by its content twin, exactly as the Note tab
itself folds them - so a mark follows a row each database minted under its
own uuid. A cell with no non-blank value is not restored.

**A backup taken before `n1o2temarks3` still Pulls its personal note
values.** Its Note tab carries them on the rows - the `status` column on the
sections whose status is personal, `fields.my_value` on 屬性&配點 - and has no
Note Mark tab. They are told apart from catalogue values by the row's section,
which is exact: on those sections that column or key only ever held the
personal value, and a current backup carries it null. Pull takes them off the
row before matching it to a local one, through `legacy_personal.py`
(`pop_legacy_note_values` in `app/services/domain/note_marks.py`), and files
them in the installation owner's mark for the row it lands on, merged with
whatever that mark already holds.

**A backup taken before `h1i2ghlights3` still Pulls its group orders.** Its
H-Comic and H-Game tabs carry `highlight_group_order`, and no `User Highlight
Group Order` tab. `legacy_personal.py` names that header for both tabs too,
and files the value as the installation owner's `user_highlight_group_order`
row; a cell that is not a list of names is named in `unresolved_refs`.

**`User Favorite`** carries every account's favourite quotes and memes.
Backup drops `user_id` for `username`; `quote_id` and `meme_id` are the Quote
and Meme tabs' uuids and travel unchanged. Pull resolves the name (an unknown
one skips the row and names it in `unresolved_refs`) and matches on
`(user_id, quote_id, meme_id)` - `uq_user_favorite_quote` /
`uq_user_favorite_meme`, exactly one of the two item columns set - so a
second Pull adds nothing.

**A backup taken before `f1a2vourites3` still Pulls its favourites.** Its
Quote and Meme tabs carry `is_favorite`, and it has no User Favorite tab.
`legacy_personal.py` names that header for both tabs, and a row's value is
filed as the installation owner's favourite of the row restored - true
favours it, false or blank clears it - exactly as the opinions below.

**A backup taken before `u1r2atings3` still Pulls its opinions.** Such a sheet
carries `my_rating` (and the tier's `*_expectation`) on its Collection,
Franchise, Series, Character, Person, Studio and Publisher tabs, and
`my_rating` and `remark` on Book Unit, and has no rating tabs. Pull asks
`app/services/domain/legacy_personal.py` which of a tab's headers are these
(`legacy_personal_headers`), takes their values out of the row
(`pop_legacy_personal`), and once the row is restored files them as the
**installation owner's** `user_rating` / `user_book_unit_rating` row
(`restore_legacy_personal`). Only the headers a row carries are applied, so a
blank cell clears that value and a header the sheet never had leaves it
alone. With no installation owner the row still restores and its personal
values are skipped: they are counted into the tab's one `no installation
owner` line (`no_owner_message`), not named row by row. The header names live in that module rather than in
`pull.py` because no pipeline module may name a personal column.

**A backup taken before `e1n2tremark3` still Pulls its entity remarks.** Its
Studio, Publisher, Person, Character and Character Identity tabs carry a
`remark` header, which is not reported as unexpected. Each non-blank cell is
held aside, stashed under the row's own id once the row exists
(`stash_legacy_remark`, `app/services/domain/entity_remarks.py`), and turned
into a Remark row of that entity when the entity's Remark list is still empty
(`convert_stashed_remarks`) - after each entity tab, and again after Pull
All's tab loop. The Note tab restores the lists themselves, so either order
ends with each remark once.

**`Needs Work`** is the 待補充 Needs Work marks (`needs_work`), every column
as it stands. Its four owner columns are real foreign keys onto `media` and the
three tiers, whose uuids are the same in every database, so they travel
unchanged, and the tab sits after every tab they name. One mark per owner: a
row whose `system_id` is unknown here is matched by its owner
(`DERIVED_IDENTITY_KEYS` in `pull.py`, the four owner columns, a NULL part
comparing as IS NULL), so the same owner marked on both machines is one row,
updated to the sheet's note, rather than a collision that rolls back the tab.
Like every tab, Pull inserts and updates and never deletes: a mark cleared on
one machine is still there on the other after a Pull, and is cleared there by
hand. Unlike requests, the marks are catalogue bookkeeping written by whoever
edits the catalogue, on whichever machine, so they travel with it.

**`Resources`** is the Resources page (`resource_node`), every column as it
stands. It cites nothing outside itself, so its position is free; its one
reference is its own `parent_id`, and that FK is `DEFERRABLE INITIALLY
DEFERRED`, so a child row may precede its parent on the tab and the tab's one
commit decides. What a deferred check cannot save is a row that will never be
valid, and one such row would roll back the whole page - so Pull reads the tab
once before its row loop (`_unrestorable_resource_rows` in `pull.py`) and
**skips and reports** in `unresolved_refs` every row that breaks a shape CHECK
(a group with no title or with content, an item with no content, an unknown
`kind`), whose parent is neither on the tab nor already here, or whose parent
is an item - and, transitively, every row under one of those.

Note the tab for the `anime_movies` table is named `Anime Movie` (singular), while `Movies`, `TV Shows` and `Cartoons` are plural. Derived lookups: `TAB_BY_NAME`, `TAB_NAMES`, `TAB_MODELS`, `TAB_PARSERS`, `MEDIA_TYPE_FOR_TAB` (only the twelve entry tabs).

`Media Source` sits after `Note` (both endpoints — the entry, and, when set,
the option — must already exist), and `Media Content Label` after it (both
*its* endpoints — the entry, and the label on the `Content Label` tab — must
already exist too), then `Franchise Content Label`, `Collection Content
Label` and `Series Content Label`, whose owner columns (`franchise_id`,
`collection_id`, `series_id`) are real FKs and whose `label_id` is translated
the same way — all five of them before `Seasonal`.

The three tabs games added sit where their foreign keys put them.
`System Option Alias` follows `System Option Usage`, because `option_id` is a
real FK into `system_option` and the parent tab must restore first — the same
position, and the same derived-identity treatment, its two siblings have.
Its natural key compares `value` ignoring case and surrounding spaces, as
`uq_system_option_alias_normalised` does, so a sheet's `nintendo switch`
updates the local `Nintendo Switch` rather than inserting beside it and
rolling the tab back on the index. A **block** - an alias with no option -
is a row with a blank `option_id`; the natural key compares the blank as
`IS NULL`, so it updates the local block of the same value
(`uq_system_option_alias_blocked`). Every row also carries a `media_types`
cell, a JSON list of the media types the alias is limited to (`[]` for every
type), written by the tab's extra column `_alias_types_cell`. It backs
`system_option_alias_type`, a table with no tab of its own because its
`alias_id` is minted per database: Pull pops the cell, writes the row, and
then makes the row's types exactly the cell's (`replace_alias_types`). A
sheet written before the column existed leaves a row's types as they are.

`Source Value` sits after every entry tab, beside `Media Source`, because its
`media_id` is a real FK into `media`. It records what MAL, TMDB and IGDB
returned for each entry ([systems/aliases.md](../systems/aliases.md)): the
entry id travels unchanged, while the integer `id` is minted per database, so
Pull drops it (`DERIVED_IDENTITY_MINTED_PK`) and matches a row by
(`media_id`, `source`, `kind`, `value` ignoring case) - the
`uq_source_value_normalised` key, normalised in `_NORMALISED_KEY_COLUMNS`. An
area Pull of an entry type restores it as a child of the area.

**Which alias gave a tag does not travel.** Tags travel as values in the
entry tabs' tag cells, and Pull writes them through `replace_tags`, which
keeps `media_tag.alias_id` on every option the local field already held and
writes the rest with none - so on a database built by Pull alone they read as
set by hand, and a later block removes none of them.

**An older sheet's h-game genres land in the gated vocabularies.** A sheet
backed up while h-game still drew its genre and theme from game's `Game
Genre` and `Game Theme` differs from a current one in two places, and Pull
reads both into the present shape:

- Its `H-Game` tab carries the genre and theme under `game_genre` and
  `game_theme`. Pull reads those columns into `h_game_genre` and
  `h_game_theme` - so the values resolve in `H Game Genre` and `H Game
  Theme`, created there on a miss like any tag value - whenever the tab has
  no column under the current key; when it has both, the current one wins.
  The two older headers are not reported as unexpected. Backup writes only
  the current ones. Declared in `OLDER_SHEET_HEADERS`
  (`app/utils/credit_roles.py`) and read in `execute_pull_specific`'s tag
  loop.
- Its `System Option Scope` tab scopes the `Game Genre` and `Game Theme`
  values h-game used to `h-game` as well as `game`. Pull skips those
  `h-game` rows (`RETIRED_OPTION_SCOPES` in
  `app/services/pipelines/pull.py`), quietly and counted in `rows_skipped`,
  because game's vocabularies serve game alone and restoring them would
  offer game's genres on h-game beside its own. Every other row of the tab
  restores as usual - the same value's `game` scope, its aliases on `System
  Option Alias`, and an `h-game` scope on any category that still serves
  h-game. A `Game Genre` or `Game Theme` value the sheet scoped to `h-game`
  alone therefore restores with no scope row, which offers it on game; the
  value itself is still restored, since the `System Options` tab cannot tell
  which of its rows only h-game used.

What such a sheet does not carry is the `H Game Genre` and `H Game Theme`
values themselves, so a Pull of it into an empty database creates them from
the `H-Game` tab's cells, unscoped - which for a category only h-game reads
offers them on h-game alone - and with the sort order a new value gets.
`Game` follows `Comic` at the end of the media tabs, and `Game Copy` follows
`Game`. `game_copy.game_id` is a real FK onto `media.system_id` - a copy
belongs to a game or an h-game - so it is the `Media` tab that must land
first, and a copy naming an h-game restores from the same tab as any other. `Game Copy` is not a `media_type` tab: it carries no
credit or tag link columns, since a copy is a purchase record rather than an
entry. A sheet backed up before `sell_price`, `sell_currency` and
`hours_played` existed lacks those headers, and its rows restore with the
three empty.

The choice graph's three tabs follow `Game Copy`, for the same reason: each
table's `game_id` is a real FK onto `media.system_id`. `Game Choice Node`
comes first, `Game Choice Edge` after it (both ends are FKs onto nodes), and
`Game Choice Mark` last (it names one node or one edge). Nodes and edges
travel with their uuid - they are written by hand on one machine, and a
save's `fields.choice_node` names a node by that uuid, so the `Note` tab
further down needs nothing translated. The edge tab's columns are
`system_id, game_id, kind, from_node_id, to_node_id, title, content,
sort_index, created_at, updated_at`; a blank `to_node_id` is a branch that
leads nowhere yet. A tab written before edges had a kind carries `option` and
neither `kind` nor `title`: `parse_game_choice_edge_from_sheet` reads the
option text as the title and derives the kind - text was a `choice`, none a
`link`, as the revision that renamed the column did to the stored rows - and
Pull puts those two derived keys back after its header filter, only when the
sheet carries neither. `RENAMED_HEADERS` in `pull.py` lists `option` for the
tab, so `unexpected_headers` does not report it as stale. The node tab is
translated too: `parse_game_choice_node_from_sheet` reads a block of the old
kind `choice` or `scene` as a `part`, as the revision did. Marks are personal and are written on
each machine, so the same person's mark carries a different `system_id` here
and there: Pull files every mark under the installation owner, as it does a
copy, and `Game Choice Mark` is in `DERIVED_IDENTITY_KEYS` with the natural
key `(user_id, node_id, edge_id)`, the pair the two partial unique indexes
name (the unset one compares `IS NULL`). A mark whose uuid is unknown here is
therefore matched to the local mark on the same block or edge rather than
inserted beside it. Parsers: `parse_game_choice_node_from_sheet`,
`parse_game_choice_edge_from_sheet`, `parse_game_choice_mark_from_sheet` in
`app/utils/formatter.py`.

`H-Comic` follows `Game Choice Mark`, and `Hentai` follows `H-Comic`, both still
before `User Media List`. Hentai's credit and tag columns (`studio`,
`director`, `author`, `h_genre_plot`, `h_genre_appearance`, `h_genre_relation`) travel
under their own keys the same way. Its `ep_total` is an ordinary column of the
`Hentai` tab, and the viewer's `ep_fin` and `time_fin` travel on
`User Media List`, as cartoon's do. Its credit and
tag columns (`illustrator`, `author`, `club`, `original_source`,
`h_genre_plot`, `h_genre_appearance`, `h_genre_relation`) have no legacy
header, so each travels under its own key. `H-Game` follows `H-Comic`, the same way: its credit and
tag columns (`studio`, `h_game_genre`, `h_game_theme`, `h_genre_plot`,
`h_genre_appearance`, `h_genre_relation`) travel under their own keys, and its
six list fields (`dialogue_audio`, `sound_effect`, `h_presentation`,
`art_style`, `h_art_style`, `platform`) as JSON
text. A tab whose header still reads `audio_availability` - one last backed up
before the column took its present name - restores into `dialogue_audio`. The parser also reads a comma-separated cell for a list, keeps only
values inside the field's vocabulary (logging the rest, never failing the tab)
and orders them as the vocabulary does; a single-choice cell outside its
vocabulary restores as blank. `Person Membership` follows `Person Role`: both of its
ends cite a person by uuid, and since a person's uuid is minted per database,
each end is translated through the Person tab by natural key before the row is
stored (`DERIVED_IDENTITY_PARENTS` maps one tab to several `(column, parent
tab)` pairs); its own natural key is `(member_id, club_id)`. `Company Relation` follows `Studio` and `Publisher` the same way: each end
is a studio or a publisher, translated through its own tab, and its natural
key is all four id columns. `Person Affiliation` cites a person and a studio, each
translated through its own tab, with the natural key `(person_id,
studio_id)`. Each row is one side of a relation with that
side's `remark`, so a relation restores as the two rows it was backed up as. `Franchise Relation`
follows `Franchise` with the same shape, but a franchise's uuid travels with
its tab, so both ends are stored as written; its natural key is
`(franchise_id, related_franchise_id)`. `Series Relation` follows `Series` the same way: a series'
uuid travels with its tab too, and its natural key is `(series_id,
related_series_id)`.

`Person` and `Character` fold `gender`, and an old sheet's `my_rating` (filed
under the installation owner, above), onto their closed
vocabularies on the way in rather than refusing the row: `male` / `female`
(trimmed, any case) become `男` / `女`, a rating is trimmed and upper-cased,
and anything still outside the vocabulary restores as blank — on `Person`
that includes the character-only genders (`中性/無性`, `雙性混和`, `其他`),
since a person's vocabulary is `男` / `女`
(`app/utils/entity_vocab.py`, the same rules the revision that closed the
vocabularies applied to the stored rows), so a backup from before then cannot
bring the free text back.

`Person`, `Studio` and `Publisher` carry `content_rating`, restored onto the
three ratings (`normalize_content_rating`, `app/utils/content_rating.py`): a
blank cell - or a sheet with no such column - is `normal`, and a value none
of `normal`, `borderline` and `unrestricted` reads as is `unrestricted`, the
narrowest reach, so a record whose rating cannot be read is shown only where
every rating is. Each such row is named in the run's details
(`unknown_content_ratings`): `Person: row 12 (Name) - content rating 'adult'
is not normal, borderline or unrestricted; restored as unrestricted`.

`Person` and `Character` both carry `photo_fallback_entry_id`, a plain
entry uuid like `cover_entry_id`; a cell that is not a uuid restores as blank.
`Person` carries its link columns too — `mal_id`, `mal_link`, `anilist_link`, `imdb_id`,
`imdb_link`, `twitter_link`, `ig_link` and `pixiv_link` — restored as they are, and the Person parser names every
column the tab writes (`tests/api/test_person_tmdb.py` walks the model to
prove it), so none is dropped on a Pull.
`Studio`, `Person` and `Character` each carry `anilist_link`, the entity's
AniList page, restored as it is - except that a sheet with no such column, a
backup from before it existed, leaves the local value as it is rather than
clearing it (`formatter._anilist_link_from_sheet`).
`Studio` and `Publisher` carry `igdb_id` and `igdb_link` the same way: a
sheet with neither column leaves the local values as they are
(`formatter._igdb_company_from_sheet`).
`Franchise` and `Series` carry `alone_reviewed_media_id`, and `Collection`
`alone_reviewed_franchise_id`, the same way (the Control Center's
Single-Entry Groups): Backup writes the column, and a sheet with no such
column - a backup from before it existed - leaves the local value as it is
rather than clearing it; a cell that is not a uuid restores as blank
(`formatter._alone_reviewed_from_sheet`).
`Character` also carries `role` (`CHARACTER_ROLES`); a value outside the list
restores as blank. It carries `mal_id`, `mal_link` and `anilist_link` too,
restored as they are, as on `Person`, and the three free-text firsts, `first_mention`,
`first_appearance` and `first_encounter`. Each first restores only when the
sheet has its column: a backup from before they existed leaves the local
values as they are rather than clearing them, as `alone_reviewed_media_id`
does (`formatter._firsts_from_sheet`, shared with `Character Identity`).

`Character` ends with two cells no column backs, `appearance` and `trait`:
the character's tags (`character_tag`), each a JSON list in stored order,
written by Backup after the plain columns (`SheetTab.character_tags`). Pull
reads them once the character row exists and replaces each list through
`replace_character_tags`, which resolves a value onto the existing option of
its category (`Character Appearance`, `Character Trait`) by normalized name
and creates one that is missing. A present but empty cell clears the list; a
sheet without the header leaves the list as it is, and neither header is
reported as unexpected. `System Options` restores before `Character`, so the
cells land on the restored vocabulary.

`Character Identity` sits immediately after `Character` and before the media
tabs: `character_id` is a real FK, and `Character Casting`'s `identity_id` must
find its identity when it restores. It carries every column of
`character_identity` (`public_id`, names, `display_name_field`, `gender`,
`first_mention`, `first_appearance`, `first_encounter`, `photo_file`,
`photo_focus`, `position`, timestamps), and
`character_id` round-trips as a plain uuid
(`formatter.parse_character_identity_from_sheet`). `public_id` restores
unchanged, so the identity page's URL is the same on both machines, and Pull
then moves `character_identity_public_id_seq` past the restored ids
(`resync_public_id_sequence`), as on every entity tab.
`gender` is restored as the sheet has it, so an empty cell stays "the same as
the character's". An empty table is legitimate here, as `Character` is.

`Character Casting` sits after every media tab, because a casting reaches its
entry by the FK-less `(media_type, entry_id)` pair, and carries no seiyuu
column. It carries `identity_id`, a plain uuid, blank for the main identity; a sheet written before the column existed has no such header, and Pull restores every row of it as a main-identity row (`identity_id` NULL). It carries `credited_name` too, the name the character goes by in that entry, as plain text; a blank cell, or a sheet with no such header, restores as NULL - no override. A casting's seiyuu are the `Character Casting Voice` tab, restored
immediately after it because each voice cites its casting by `casting_id`:
one row per voice, with `casting_id`, the casting's `media_type` and
`entry_id`, `person_id`, `position` and `remark`
(`formatter.parse_character_casting_voice_from_sheet`). `casting_id` and
`entry_id` round-trip as plain uuids. `person_id` is translated through the
Person tab, as `Person Role` and `Person Membership` cite a person: a person
Pull matched by name keeps this database's uuid, so the sheet's uuid for them
names nobody here, and left untranslated it fails the tab's commit.

**Entry tables carry no source columns.** There is no `source_baha`,
`baha_link`, `source_netflix`, `source_other`, `official_link`,
`twitter_link` or `anilist_link` on `anime`, `anime_movies`, `manga`,
`book`, `movies`, `tv_shows`, `cartoons` or `comic`, and `formatter.py`
round-trips none of them on any media tab. `media_source` rows (the
`Media Source` tab) are the only mechanism for this data, on every read and
write path.

**A sheet with no `Media Source` tab restores no sources at all** — there is
nothing for them to fall back on. Per
[switching-environments.md](../switching-environments.md), Backup and Pull All
carry the *whole* database state each way with no merge, so a machine holding
such a sheet must run Backup from the machine with the newer data before the
other machine runs Pull All.

**`publisher_scope` has its own tab, `Publisher Scope`,** sitting between
`Publisher` and the media tabs exactly as `Person Role` sits after `Person`, and
carrying the same three columns minus the role (`id`, `publisher_id`, `scope`).
It shipped a release *after* the publisher migration itself, closing a gap in
which scopes survived only by luck: Pull applies each entry's `publisher`
credits through `replace_credits`, which calls
`resolve_publisher(..., scope=media_type)` and re-adds the scope row additively,
so a publisher credited on a manga was scoped to manga again on the way in — but
a scope with **no credit behind it** was lost. That is the `anime` scope
hand-seeded onto `bilibili` and `Crunchyroll` (see
[options.md](../options.md#tier-2-system-options)), which are credited nowhere, and
any scope an admin sets through the Publisher Modify tab ahead of the first
credit. Since zero scope rows means offered *nowhere*, losing them made those
publishers invisible in every picker. The tab carries them now.

Two consequences of restoring by `(publisher_id, scope)` rather than by the
sheet's integer `id`: a second Pull of the same sheet adds nothing (no
`uq_publisher_scope` collision), and, like every other tab, Pull only upserts —
a scope **removed** on the other machine is not deleted here, so unscope it on
both or delete the row from the admin page.

**A sheet backed up before this tab existed has no `Publisher Scope` rows.**
Pull creates the tab empty and reports success, leaving whatever scopes the
credits re-add — the pre-tab behaviour. Run a Backup from the machine with the
newer data first, as [switching-environments.md](../switching-environments.md)
already requires.

**The publisher migration did not change any sheet header.** The `publisher`
credit writes under `distributor_tw` on the Anime and Anime Movie tabs,
`publisher_tw` on Manga and Book, and `publisher` on Comic and Game — the
headers the retired `publisher_tw` and `comic_publisher` tag fields used, so a
Backup taken after the migration is column-identical to one taken before. Only
what sits behind the header moved, from `media_tag` to `media_credit`. The one
new column is `distributor_tw` on the **Anime Movie** tab, which never carried a
distributor. The Comic tab lost its always-empty `publisher_tw` column. (The
`Publisher Scope` tab above is additional, not a header change: no existing
tab's columns moved for it.)

**One restore hazard, from splitting names.** The migration split four
vocabulary values into `name_en` + `name_cn` (`Muse木棉花`, `Proware普威爾`,
`曼迪 Mightymedia`, `羚邦 Ani-One`), and a Backup taken *after* it writes the
new display name. A Pull from a sheet backed up **before** the migration asks
`find_publisher` for the old mashed spelling: `Muse木棉花` and `羚邦 Ani-One`
still resolve (their pre-migration spelling survives in `name_cn` and
`name_alt` respectively), but `Proware普威爾` and `曼迪 Mightymedia` do not, and
Pull will mint a second entity for each. The mitigation is the rule
[switching-environments.md](../switching-environments.md) already states — Backup
immediately after migrating, so no stale sheet is ever the newest version. If a
duplicate does appear, `POST /api/publisher/{id}/merge` repoints the credits
before deleting the loser.

`system_option_usage` has had its own tab since it started drifting between
machines — a `usage` row set through the Options page now round-trips exactly
like its `system_option_scope` sibling. See
[data-model.md](../data-model.md#system_option_usage) and
[options.md](../options.md#tier-2-system-options).

`content_label` and the four assignment tables (`media_content_label` and the
three group tables) have tabs for the same reason, and a
sharper one: they are the only tables whose absence from the sheet fails
**open**. A Pull All on a machine that had never been told which entries carry
`nsfw` restored every one of them unlabelled — visible to every viewer — and
nothing in the run reported a problem. All five tables mint their `system_id`
per database (each machine's `ensure_labels` inserts its own label rows), so
all of them are derived-identity tabs: `Content Label` is identified by its unique `key`,
`Media Content Label` by `(media_id, label_id)`, `Franchise Content Label`
by `(franchise_id, label_id)`, `Collection Content Label` by
`(collection_id, label_id)` and `Series Content Label` by
`(series_id, label_id)`, and the `label_id` a sheet carries is translated
through the `Content Label` tab before it is stored — the same treatment
`System Option Scope` gets. `Collection Content Label` fails open the widest:
one missing row reveals a collection **and every franchise, series and entry
under it**; a missing `Franchise Content Label` row reveals a franchise, its
series and its entries, and a missing `Series Content Label` row a series and
its entries. A labelling whose label cannot be resolved is skipped and
named in `unresolved_refs` rather than failing the tab.

**The labels themselves are code** (`app/services/rbac/labels.py`), so the
`Content Label` tab travels for its uuids, which are what the four assignment
tabs cite, and not to carry a vocabulary. A row whose `key` the code does not
name is skipped and named in the run's `unresolved_refs` — never inserted.
The tab carries `system_id` and `key` only; an older sheet's `label`,
`description`, `sort_order` and stamp columns are ignored without being
reported (`RETIRED_HEADERS`), because the code defines those.

Still outside the sheet, deliberately: `role` and `role_permission`
(`ensure_rbac_seed` recreates the five roles on any machine, but a role
narrowed by hand is per-machine), `data_control_logs` and
`deleted_record`. `users` **is** in the sheet, minus its
`hashed_password` - see the per-tab note below.

---

## Pull (restore from Google Sheets)

Steps: [D6](../business-logic/D6-google-sheet.md#pull-all-google-sheet--database-every-tab); there is no Pull of a single tab, only Pull All and an area Pull.

**Pull is an upsert.** Each sheet row updates the local row it matches (by
id, or by the natural keys below) or is inserted; a local row the sheet does
not carry is left as it is. Nothing a Pull does deletes a row, so a database
can hold rows the sheet has forgotten - [Clean](../data-actions.md#8-clean-delete-rows-the-sheet-has-forgotten)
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
[switching-environments.md](../switching-environments.md#refreshing-a-development-database-from-production).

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
Clean Orphans' delete ([data-actions.md](../data-actions.md#which-runs-refuse-which)).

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

### One tab — `execute_pull_specific`

Returns a status dict to the Pull All or area Pull that called it; no route calls it directly.

1. **Unknown tab** → `{"status": "error", "message": "Unknown tab: ..."}` (nothing logged). Only Pull All and an area Pull call this, each with tabs from the registry.
2. **Read** `get_all_raw_rows(tab_name)`. A `SheetsUnavailableError` (any read failure) logs `Pull {tab}` / `Failed` and returns `{"status": "error", "reason": "sheet_unavailable"}`. An outage is never mistaken for an empty tab.
3. **Empty tab** (fewer than 2 rows) → logs `Success` and returns `processed: 0`.
   **Area filter**: an area Pull passes `select_rows`, which narrows the tab to the rows it keeps, and `kept`, which receives each kept row so the tabs after it can be filtered by it ([An area](#an-area--execute_pull_area)).
   **Parents first**: a tab in `SELF_REFERENCES` (`Game` and `H-Game` on `base_game_id`, `Note` on `parent_id`) is reordered by `parents_first` so a row comes after any row of the same tab it cites. Those foreign keys are checked at once, not at commit, and Pull flushes as it goes, so a DLC the sheet lists above its base game would otherwise fail the whole tab. Rows with nothing to wait for keep the sheet's order. `Resources` is not reordered: its `parent_id` is deferred, and it reports skipped rows by sheet row number.
4. For every non-blank data row:
   - `parse_row_to_dict(headers, row)` then the tab's parser from `TAB_PARSERS`.
   - **Header filter**: keep only keys that were in the sheet's header row. Parsers emit their full key set, so without this a sheet predating a migration would null the new column on every Pull. A blank cell under a present header is kept and still means "clear this value".
   - **Image focal points** travel with their images: `cover_image_focus` on the `Media` tab (the entry parsers name it too, beside `cover_image_file`), `photo_focus` on `Person`, `Character` and `Character Casting`, `logo_focus` on `Studio` and `Publisher`. Backup writes them with no code of its own — they are table columns. Pull checks each cell against the API's rule (`coerce_image_focus`: `"X% Y%"` with whole numbers 0-100, optionally followed by a zoom or `fit`) and restores a blank or malformed cell as NULL — centred — rather than refusing the row, the way `gender` and `my_rating` fold an unknown value. See [data-model.md](../data-model.md#image-focal-points).
   - **Link columns read from the row**: for entry tabs, each credit role and tag field header (`sheet_column_for(media_type, key)`) the sheet carries is read straight from the raw row into `pending_credits` / `pending_tags`, whatever the tab's parser emits, and dropped from the payload - they are not columns on the model. A cell whose trimmed text starts with `[` and parses as a JSON list is read as one (`named_items_from_cell`): a credit's `{"name", "remark"}` objects give its names and remarks, and `replace_credits(..., remarks=...)` stores each remark on its credit. Any other cell is an older sheet's comma-joined names, split by `split_names`, and its credits are written without remarks. A header the sheet lacks leaves those links as they are; a present but empty cell (or `[]`) clears them.
   - **An entry row needs a name.** On the twelve entry tabs, a row that would leave the entry with no name - every name cell blank after trimming, in the type's `_name_fields`, EN, CN and Alt on movie, TV show, cartoon and comic, those plus Romaji and JP on the other AniManga and game types, and KR in place of Romaji on h-comic - is skipped and reported, never stored (`_row_is_nameless`). Every entry needs at least one name ([R5](../business-logic/R05-names-shown.md#names-required)), and Pull is not lenient about it: the row is neither inserted, which the flush would refuse and so roll back the whole tab, nor allowed to blank the names of the entry already stored under its `system_id` - that entry keeps the names it has. The row is judged the way the write routes judge a write (`names_after_write`): its own cell for each name column the sheet carries, and the stored entry's value for one it does not. Backup writes every name column, so on a tab it wrote the cells decide alone; a narrow tab that carries no name column only updates the entry stored under the row's `system_id`, whose names stay, and is skipped only when no entry is stored under that id - it would be a new entry with no name. It runs before parent resolution below, so no franchise is created for a row that is not stored. The line reads `<tab>: row <n> (<system_id>) has no name; row skipped`, counts in `rows_skipped`, logs the tab `Partial`, and makes Pull All answer `warning`. The Collection, Franchise and Series tabs follow the same rule over their five name columns (EN, CN, Romaji, JP, Alt): a row that would leave its group with no name is skipped and reported with the same line ([R5](../business-logic/R05-names-shown.md#names-required)).
   - **Parent resolution** (names in the sheet → UUIDs). One rule for
     every group cell, the write routes' own
     ([R1](../business-logic/R01-catalogue-structure.md#pull-franchise-series-and-collection-found-by-name)),
     and nothing done silently: a group created because a name matched none
     is reported in `created_entities`, and a link left empty is reported
     in `empty_links`.

     | Cell | How |
     |---|---|
     | an entry tab's `franchise_id` (all twelve, `Anime` included) | `resolve_franchise` - a name matches only a franchise of the media entry's own family; a blank cell falls back to the media entry's own names. None matching → a franchise is created, typed for the media type (`Anime` for an anime, `Anime Movie` for an anime movie, `H-Comic` - labelled `h-comic` - for an h-comic, and so on) and reported (`<tab>: franchise 'X' created (Type)`). Two or more matching → left empty and reported |
     | an entry tab's `series_id` | `resolve_series` within the franchise just resolved (on a tab without a franchise cell, the stored media entry's). A name matching none → a series is created under the franchise, named from the row's own names as a new franchise is (the text alone when the row carries none), and reported (`<tab>: series 'Name' created for 'text'`); two or more, a series id of another franchise, or no franchise → left empty and reported. `Anime Movie` has no series |
     | the `Series` tab's `franchise_id` | a uuid passes through; a name matching exactly one franchise is used; blank, unknown or matching two or more → the series restores **without a franchise**, reported, and none is created |
     | any other tab's string `franchise_id` | exactly one franchise by en/cn/jp/alt name; none or several → **row skipped and reported** |
     | string `collection_id` | exactly one `Collection` by any of its five names; none or several → set to `None`, row kept and reported (collection is optional) |
     | any other tab's string `series_id` | exactly one `Series` by en/cn/alt name; none or several → **row skipped and reported** |

     Every lookup goes through `find_all_by_names` (`hierarchy.py`): exact and case-insensitive, with an `*_alt` column matching on any one of its comma-separated fragments - never on its whole value.

     Two checks guard what a row stores. A `Franchise` row whose type names anything outside the twelve franchise types (`check_franchise_types`; the retired `ACG` is allowed and split after the entries) is skipped and reported; a blank type restores untyped, listed by the Control Center's Franchises Without a Type check. A `Series` row sharing a name with another series of its franchise (`series_name_clash`) is skipped and reported.

   - **Every skipped row is reported.** A row Pull cannot store is skipped rather than allowed to fail the tab's single commit, and named in the tab's `unresolved_refs`: an entry row with no name, an unknown user, role or entry, a franchise or series name on a non-entry tab that matches none or several, a franchise typed outside the twelve, a series sharing a name in its franchise, a cited uuid no parent tab translates (`DERIVED_IDENTITY_PARENTS`), and a `Media Source` option `(category, value)` this database lacks. A tab that skipped any logs its row `Partial`, with the lines in `error_message`.
   - **Primary key field**: the tab's model's own primary-key column (`_primary_key_column`) - `id` for the autoincrement integer tabs (`System Configs`, `Person Role`, `Publisher Scope`, `System Option Scope`, `System Option Usage`, `System Option Alias`, `Source Value`) and for `Users` (`users.id` is a uuid, but it is spelled `id`), `system_id` for everything else - except `Seasonal`, whose key is `(user_id, seasonal)` and whose rows are matched on `seasonal`. On a tab whose integer id is minted per database (`DERIVED_IDENTITY_MINTED_PK`) the sheet's id is dropped and the row is matched by natural key, so a match keeps its local id and a new row takes the next one from the sequence.
   - **A uuid unknown here** is matched by natural key on the tabs `DERIVED_IDENTITY_KEYS` names, keeping the local uuid. `System Options` matches `(category, value)` ignoring case and surrounding spaces, as `uq_system_option_value_normalised` does, so a sheet's ` netflix` updates the local `Netflix`. `Person`, `Studio` and `Publisher` match on their four names, which are not unique, so the match pairs one sheet row with one local row (`_match_name_twin`): the first local row of the same names, lowest public id first, that the sheet does not carry under its own uuid and that no earlier sheet row has taken. Two namesakes therefore stay two on either side; a sheet namesake left with no local row to pair with is inserted under its own uuid. A child tab translating a cited uuid through these tabs pairs them the same way (`_name_uuid_map`). `Game Copy` is matched by its `system_id` only: one account may hold several copies of a game on one storefront and format, so a copy under an unknown uuid is a copy of its own and is inserted.
   - **Id-less matching**: when the PK cell is blank the row is matched to an existing local row by a natural key so a re-import updates instead of duplicating:

     | Tab | Matched on |
     |---|---|
     | `Franchise` | `franchise_name_en` or `franchise_name_cn` |
     | `Collection` | `collection_name_en` or `collection_name_cn` |
     | `System Configs` | `config_key` (UNIQUE — a blind insert would roll back the whole tab) |
     | `Order List` | `list_name` + `franchise_id` + `collection_id` |
     | `Meme` | whichever owner column is set + `text` |
     | `Note` | whichever owner column is set + `section` + `content` (content may be `None`) |
     | `Quote` | `media_id` + `text` |
     | `Series` | `series_name_en` or `series_name_cn` |
     | `Anime`, `Anime Movie`, `Movies`, `TV Shows`, `Cartoons`, `Manga` | the type's `*_name_en` or `*_name_cn` |
     | everything else (incl. `Book`, `Comic`, `Order Item`) | no natural key — an id-less row always inserts |

     If matched, the local PK is used; otherwise the PK key is dropped so the database mints one.
   - **Singleton notes**: a `Note` row in a `singleton` section is retargeted at the existing row in that section for the same owner, whoever wrote it, keeping the local `system_id`. No registry section is a singleton at present; `remark` is a list, so every remark row in the sheet lands as a row of its own.
   - **Music status notes** (`music_status`): the same, per owner **and list** - a row is retargeted at the anime's existing `music_status` row with the same `kind` (`ix_note_one_music_status_per_kind` allows one per list), keeping the local `system_id`. Revision `m1s2ongstat3` minted those rows separately on every database, so this is what folds the two machines' copies together instead of failing the tab at commit. `ost` rows are songs and are never folded.
   - **Old-shape music rows**: an `ost` row carrying a type comes from a backup taken while the OST was one row per anime (an OST song has no type); it is read as that anime's `music_status` row for `ost`, its status kept when it is one of `MUSIC_STATUSES` (Need, Pending, No Full Version, Done) and `Not Done` otherwise, and folded as above. Note links that arrive as URL strings, on any section, are read as titled links with no title, and a `fields` blob on a section that is not `structured` is dropped.
   - **Old-shape note rows**: a row of 操作 Controls, 職業 Classes, 地理 Geography, 各集評論, 主線劇情, 支線劇情, 角色劇情 or 小知識 from a backup taken before revision `n1l2inkpairs3` is reshaped as that revision reshaped the local rows - see [systems/notes.md](../systems/notes.md), Google Sheets, "Old-shape note rows". A row already in the new shape pulls unchanged.
   - **Note twins under another uuid**: a `Note` row whose `system_id` is unknown locally is retargeted at a local row with the same owner, section and content (`parent_id`, `locator`, `kind`, `status`, `title`, `content`, `links`, `entries`, `fields`), keeping the local `system_id` (`_match_note_twin` in `pull.py`). It exists because the OP and ED rows were minted by a migration once per database, so the same row has a different uuid on every machine and would otherwise arrive as a second copy. Two guards keep genuinely separate identical rows apart: a local row whose own id is in the sheet is never a candidate, and each local row is claimed by at most one sheet row.
   - **The Note and Meme tabs carry owner columns**, not an
     `owner_type` / `owner_id` pair: `media_id`, `collection_id`,
     `franchise_id` and `series_id`, and on Note also `studio_id`,
     `publisher_id`, `person_id`, `character_id` and `identity_id`, exactly
     one set per row and a CHECK enforcing it. All three of `Note`, `Quote` and `Meme` carry `author_id`.
     Consequences for a round trip:
     - **A sheet carrying the old pair still Pulls.** `parse_note_from_sheet` and
       `parse_meme_from_sheet` read the old pair as `_legacy_owner_type` /
       `_legacy_owner_id`, and `_resolve_owner_columns` in `pull.py` turns it
       into the right column against `media` and the three tier tables. A row
       whose owner resolves to nothing is **skipped and reported** in
       `unresolved_refs` rather than written, because the CHECK would reject it.
     - **The author travels as `username`, not as `author_id`.** Backup
       drops the uuid and writes the author's name, the way `Plan Next`,
       `Seasonal` and `Order Follow` drop `user_id`: `users.id` is minted
       per database — `admin` above all, which `app/main.py`'s lifespan mints
       on every machine — so the uuid would name nobody on the other one. Pull
       resolves the name back to the local account. A blank cell is an
       unattributed row - Backup writes one for a row whose author's account
       was deleted - and restores unattributed (`author_id` null), except a
       personal note, which belongs to somebody by definition. A name nobody
       here holds, a blank cell on a personal note, or a sheet written before
       the column existed (which carries `author_id` and no `username` header,
       and is tried by uuid) files the row under the **installation owner**
       rather than skipping it: a line whose author is uncertain is still the
       line, and without the fallback the tab's commit fails with a
       `ForeignKeyViolation` that rolls back every row in it. With no owner
       either, the row is skipped and counted as
       [no installation owner](#the-installation-owner), so the rest of the
       tab still commits.

   - **Sequences, right after the tab commits.** Rows restore with the
     sheet's own keys, and PostgreSQL does not advance a sequence when an
     INSERT supplies the value, so each sequence is moved to `MAX + 1`
     (`is_called = false`, and 1 for an empty table) - otherwise the next
     row that lets the sequence choose fails on a key the restore already
     used, one collision at a time.
     - `resync_id_sequence`: every **integer primary-key column** of the
       tab's model is asked about with `pg_get_serial_sequence`, and the
       sequence it names, if any, is resynced. The set is derived, never
       listed: a UUID key (`system_id`, which most tables and
       `system_option` have) and an integer key with no sequence are
       skipped, and a new table with a serial key is covered the day it gets
       a tab. Today that is `system_configs`, `person_role`,
       `publisher_scope`, `system_option_scope`, `system_option_usage` and
       `system_option_alias`; `tests/api/test_pull_id_sequences.py` fails if
       any tab's sequence-backed integer key is not resynced.
     - `resync_public_id_sequence`: the same for the `public_id` sequence of
       every entity tab, named by the column's declared `Sequence` (a media
       type's by `PUBLIC_ID_SEQUENCE`); `media` itself owns none.

   - **After the tab commits**, two passes, each over the whole table and each
     committed. A restore writes rows straight to the tables, so neither the
     region rule nor the label would otherwise hold for it.
     - When the tab is one of `H_COMIC_INVARIANT_TABS` (`H-Comic`,
       `User Media List`, `User Highlight Group Order`),
       `enforce_h_comic_invariants`: each h-comic's unused region columns are
       cleared, every reader's unused counter is cleared, and every account's
       highlight group order on a JP h-comic is deleted.
     - When the tab is one of `GATED_LABEL_INVARIANT_TABS` - every gated
       type's entry tab (`H-Comic`, `H-Game`, `Hentai`), `Franchise`, `Content Label`,
       `Media Content Label`, `Franchise Content Label`,
       `Collection Content Label` and `Series Content Label` -
       `enforce_gated_label_invariants` (`app/services/domain/gated_labels.py`):
       first `ensure_labels` rewrites every label row's name, description and
       display order to the code's, then `remove_misplaced_gated_labels`
       deletes every gated label stored on an entry of another type (the
       `nsfw` beside it stays), then every gated type's label is re-attached
       to every entry of the type and every franchise of its franchise type
       (`h-comic` on every h-comic and every `H-Comic` franchise, `h-game` on
       every h-game and every `H-Game` franchise, `hentai` on every hentai and
       every `Hentai` franchise), then `add_missing_nsfw` attaches `nsfw`
       beside every label that brings it (`brings_nsfw`) on every entry,
       collection, franchise and series that lacks it. A hand-edited sheet
       that dropped a label cannot make a gated entry public.
       The set is derived from `REQUIRED_LABEL_FOR_TYPE`, so a new gated type's
       tab joins it by being registered. Last, `reconcile_label_tags`.
     - Otherwise, when the tab is one of `LABEL_TAG_RECONCILE_TABS` - the
       entry tab of every type with the Label field, and `Media Content
       Label` - `reconcile_label_tags` (`app/services/domain/label_tags.py`)
       alone: every such entry's NSFW, 輕微色情 and 擦邊肉番 tags are made to
       match its `nsfw`, `ecchi` and `erotica` labels, **the label winning** -
       a missing tag is added and a tag with no label behind it is removed,
       because the label decides visibility and the sheet's tag column is a
       copy of it.
     - When the tab is `Franchise` and the call's `split_acg_types` is True
       (the default), `split_acg_franchise_types`
       (`app/services/domain/hierarchy.py`): a franchise an older sheet still
       types `ACG` is retyped `Anime`, `Manga` or `Anime, Manga` by the entries
       this database holds for it, and a `type_covers` choice under `ACG`
       moves to the chosen entry's type ([R1](../business-logic/R01-catalogue-structure.md#franchise-type-field)).

### Pull All — `execute_pull_all`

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

### An area — `execute_pull_area`

`POST /api/data-control/pull/areas/{area}` pulls one **area** of the sheet
(`app/services/pipelines/areas.py`) instead of all of it. The areas, in the
order the admin page offers them (`GET /api/data-control/pull/areas`):

| Area | Own tabs | Child tabs |
|---|---|---|
| each of the twelve entry types (`anime` … `h-game`) | `Media` (filtered to the type), the entry tab | `User Media List`, `Order Item`, `Media Relation`, `Plan Next`, `Quote`, `Character Casting`, `Character Casting Voice`, `Meme`, `User Favorite`, `Note`, `Note Mark`, `Needs Work`, `Media Source`, `Source Value`, `Media Content Label`; and `Book Unit` + `User Book Unit Rating` for a book, `Game Copy` + the three `Game Choice` tabs for a game and an h-game, `User Highlight Group Order` for an h-comic and an h-game |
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
