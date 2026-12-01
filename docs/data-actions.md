# Data actions (admin Data Control)

Last verified: 2026-12-01

## What this is for

The admin Data Control page is where the whole database gets maintained in bulk: **Backup** copies every table to Google Sheets, **Pull** restores tables from those sheets, **Fill** fetches missing metadata from the external APIs, **Replace** re-fetches metadata and overwrites what is there, **Calculate All** re-runs every derivation, and a few smaller actions maintain cover images and surface duplicates and remarks. This page explains what each action does step by step, what it logs, and the exact routes behind it. It does not repeat table definitions (see [data-model.md](data-model.md)), derivation rules (see [business-rules.md](business-rules.md)) or the external services themselves (see [external-sources/README.md](external-sources/README.md)).

Code map:

| File | Owns |
|---|---|
| `app/routers/data_control.py` | every `/api/data-control/...` route |
| `app/services/pipelines/runner.py` | the one Fill / Replace loop (`run_fill`, `run_replace`, `run_replace_single`, `run_all`) and the SSE messages |
| `app/services/pipelines/specs.py` | `PIPELINES` — what varies per media type (`PipelineSpec`) |
| `app/services/pipelines/fill.py`, `replace.py` | named entry points (`execute_fill_anime`, `execute_replace_single_movie`, ...) bound to a spec |
| `app/services/pipelines/tabs.py` | `SHEET_TABS` — the one registry of sheet tabs, in restore order |
| `app/services/pipelines/worker.py` | the advisory locks Backup and Pull hold (`claim`, every lock key) and the worker thread they run on (`start_worker`) |
| `app/services/pipelines/backup.py` | `execute_backup`, `start_backup` |
| `app/services/pipelines/clean.py` | `scan_orphans`, `apply_clean` — the diff against the sheet, and the reviewed delete |
| `app/services/pipelines/pull.py` | `execute_pull_specific`, `execute_pull_all`, `start_pull` |
| `app/services/calculation.py` | `run_calculate_all` and the cover-image bulk actions |
| `app/utils/data_control_utils.py` | `log_data_control` (the audit row) and `log_deleted_record` |

All routes need **one** gate, declared on the router: `Depends(require_manage_pipelines)` — may this account run pipelines. The session's access mode is not consulted, so `admin` and `super` run pipelines from whatever mode they are in. Router level rather than per handler, because most of these routes are registered in a loop over `PIPELINES` and a per-handler gate would miss them silently.

---

## 1. Backup

`execute_backup(db, action_type)` in `backup.py`. Called automatically at the end of Fill All / Replace All (`action_type="Auto"`) and by the nightly `deploy/backup/sheets.sh`. `POST /api/data-control/backup` (`action_type="Manual"`) goes through `start_backup` instead, which runs the same steps on a worker thread (below).

**One Backup at a time, and never during a Pull.** Every Backup first takes a PostgreSQL session-level advisory lock (`BACKUP_LOCK_KEY`, declared in `worker.py`) on a connection of its own, so the web app and the separate `sheets.sh` process exclude each other. A second Backup — or any Backup while a Pull holds `PULL_LOCK_KEY`, since it would write a half-restored database over the sheet the Pull is reading — raises `BackupAlreadyRunning` before it reads or writes anything and logs no row; the route answers it with **409**, and a Fill All / Replace All that reaches its Auto Backup while another runs ends `Failed` with that message. Two writers on one sheet would each trim what the other wrote and share one per-minute Sheets quota. PostgreSQL drops the lock with its connection, so a process that dies cannot leave it held.

**The manual route streams, and the Backup outlives it.** Production sits behind a Cloudflare Tunnel, which answers 524 to a request that sends nothing for about 100 seconds, and a full Backup (67 tabs at a few seconds each, longer through a Sheets 429 pause) takes longer than that. So `POST /backup` claims the lock, starts the Backup on a thread with its own session, and relays its progress as SSE: one `processing` event per tab (`current_entry` = tab name, `processed` / `total`), then `success` or `error`, with a `: keepalive` comment every 15 seconds (`STREAM_KEEPALIVE_SECONDS`) while a tab is slow. The relay is `_relay` in `data_control.py`, which Pull uses too. The thread never waits on its listener: a reloaded page or a dropped connection stops the events, not the Backup, which finishes and writes its log row anyway — a sheet with some tabs new and some old is a worse restore point than either. The thread carries the request's context, so its log lines keep the starting request's `request_id`.

Steps, for each tab in `SHEET_TABS` order (section 2 lists it):

1. `tab.rows(db)` — every row of the table, narrowed by the tab's `row_filter` where it has one. Only `Users` has one: it leaves out `pending` accounts.
2. Headers are the model's column names (`tab.model.__table__.columns`); each row is formatted with `format_model_for_sheet`.
3. If the tab has a `media_type` (the twelve entry tabs), the credit and tag link columns are appended **after** the plain columns: `sheet_link_headers(media_type)` gives the legacy header names (studio, director, genre_main, ...) and `sheet_link_rows(db, media_type, rows)` fills them as comma-joined names in a fixed number of queries. Pull matches these by header name, never by position, so appending them is safe.
4. `bulk_overwrite_sheet(tab.name, [headers] + matrix)` (`app/services/integrations/sheets.py`): **write first, trim after**. It updates from `A1` with `USER_ENTERED`, then `batch_clear`s only the cells beyond the new data (rows below, columns to the right). A failed write therefore leaves the previous backup intact rather than a blank tab. **Two refusals.** An empty matrix raises `ValueError`, and a **header-only** write over a tab that already has data raises too. The second exists because the first could not fire: Backup always calls this as `[headers] + matrix`, which is never falsy, so an **empty table** produced a header-only write that was written and then trimmed. That is what erased the backup sheet on 2026-09-12 — 16,774 rows across 40 tabs, from a Backup run against a database that was not the one being backed up (the empty-worktree-database hazard in CLAUDE.md). An empty *table* is not by itself wrong — `Character`, `Character Identity`, `Character Casting` and `Media Content Label` are legitimately empty here — so the rule is not “refuse every header-only write” but **“refuse to blank a tab that currently has data”**, probed with one small read and only when the matrix has no data rows. The probe asks whether any **cell** in the first data row holds a value, not merely whether the API returned something: gspread answers an empty cell with `[[]]`, which is truthy, so a bare truthiness check refuses every legitimately empty tab and so blocks every Backup on this installation.

Outcome:

| Result | Log row | HTTP |
|---|---|---|
| all tabs written | `Backup` / `Backup` / `Success` | `execute_backup` returns `{"status": "success", "message": "All tabs backed up to Google Sheets"}`; the route streams it as the final `success` event |
| any exception | `Backup` / `Backup` / `Failed` with `error_message` | `execute_backup` re-raises; the route streams a final `error` event with the message |
| another Backup, or a Pull, running | none | `BackupAlreadyRunning`; the route answers **409** |

---

## 2. Sheet tab registry (`tabs.py`)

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

### 2.1 The restore-order contract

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
`unresolved_refs`, a Pull All that hit it logs its master row `Failed`
([3.2](#32-pull-all--execute_pull_alldb-action_type)). Calculate derives no
reader's half without an owner and says so the same way
([6](#6-calculate-all)).

### 2.2 The tab list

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
| 12 | `Company Relation` | `CompanyRelation` | Read from `Studio Relation` on a sheet backed up before publishers could relate (`LEGACY_TAB_NAMES`) |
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
| 45 | `Order List` | `OrderList` | Read from `Watch Order List` on a sheet backed up before orders were renamed (`LEGACY_TAB_NAMES`) |
| 46 | `Order Section` | `OrderSection` | Read from `Watch Order Section` likewise |
| 47 | `Order Item` | `OrderItem` | Read from `Watch Order Item` likewise |
| 48 | `Order Follow` | `OrderFollow` | Read from `Watch Order Follow` likewise |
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
| 62 | `Media Content Label` | `MediaContentLabel` |  |
| 63 | `Franchise Content Label` | `FranchiseContentLabel` |  |
| 64 | `Collection Content Label` | `CollectionContentLabel` |  |
| 65 | `Series Content Label` | `SeriesContentLabel` |  |
| 66 | `Person Content Label` | `PersonContentLabel` | `person_id` translated through `Person` |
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
`release_date_tw`, the Cartoons tab's `length_ep_min` into `runtime_min`, the
Book tab's `novel_name_*` into `book_name_*` and its single `release_date`
into `release_date_jp` only (it was always the original's date, so
`release_date_tw` starts empty), and the Book Unit tab's `novel_id` into
`book_id` - and Pull keeps those values past its header filter only when the
sheet carries none of the new headers, so a current sheet is read exactly as
written. Every old header is in `RENAMED_HEADERS`, and the Book tab's dropped
`read_order` is in `RETIRED_HEADERS`, so `unexpected_headers` reports none of
them.

**A sheet from before the Book type still restores.** Backup writes only the
current names, but a sheet is as old as its last Backup, so Pull maps three
kinds of older name onto the current ones before anything parses a row
(`app/services/pipelines/legacy_names.py`):

- **Tab titles.** `LEGACY_TAB_NAMES` lists the titles a tab may carry on an
  older sheet: `Book` may be `Novel`, `Book Unit` may be `Novel Unit`, `User
  Book Unit Rating` may be `User Novel Unit Rating`, `Company Relation` may be
  `Studio Relation`, and each `Order …` tab may be `Watch Order …`. The
  current title wins
  whenever it holds any row, because a sheet backed up since may keep the old
  tab beside it and that one is stale. The old title is read only when the
  current one is empty **and** the sheet lists the old one
  (`sheet_tab_titles`), because reading a title the sheet lacks would create
  it (`read_sheet_tab` in `pull.py`).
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
as well as the column ([authorization.md](authorization.md#per-account-feature-switches)).

**Requests are not on the sheet.** `user_request` has no tab, so Backup and
Pull never touch it: the inbox lives on the box and in its own dumps, and a
Pull would otherwise overwrite it with a development machine's.

**The image library is not on the sheet, and neither is a person's gallery of
works.** `image` and `image_attachment` have no tab. An owner's single picture
still travels as a key - `photo_file`, `cover_image_file` and the rest are
columns on their own tabs - but the file behind it does not, so on the other
machine it is a reference with no bytes until the image is uploaded or
downloaded there. A gallery has no column on `person` at all, so nothing of it
travels: it lives on the machine that took the uploads (the box, in
production) and in its database dump and the nightly `static/library/` sync ([deployment-selfhost.md](deployment-selfhost.md#backups)).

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
rule in [business-rules.md](business-rules.md#a-paused-position-is-cleared-by-progress)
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
music and mod statuses - see [systems/notes.md](systems/notes.md)). Backup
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
the same way, and `Person Content Label`, whose `person_id` is the other
database's person uuid and is translated through the `Person` tab as well —
all six of them before `Seasonal`.

The three tabs games added sit where their foreign keys put them.
`System Option Alias` follows `System Option Usage`, because `option_id` is a
real FK into `system_option` and the parent tab must restore first — the same
position, and the same derived-identity treatment, its two siblings have.
Its natural key compares `value` ignoring case and surrounding spaces, as
`uq_system_option_alias_normalised` does, so a sheet's `nintendo switch`
updates the local `Nintendo Switch` rather than inserting beside it and
rolling the tab back on the index.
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
tag columns (`studio`, `game_genre`, `game_theme`, `h_genre_plot`,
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
key is all four id columns. A sheet backed up before publishers could relate
carries the tab as `Studio Relation`, with no publisher columns; Pull reads it
under that title. `Person Affiliation` cites a person and a studio, each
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
bring the free text back. Both tabs carry `photo_fallback_entry_id`, a plain
entry uuid like `cover_entry_id`; a cell that is not a uuid restores as blank.
`Person` carries its link columns too — `mal_id`, `mal_link`, `anilist_link`, `imdb_id`,
`imdb_link`, `twitter_link`, `ig_link` and `pixiv_link` — restored as they are, and the Person parser names every
column the tab writes (`tests/api/test_person_tmdb.py` walks the model to
prove it), so none is dropped on a Pull.
`Studio`, `Person` and `Character` each carry `anilist_link`, the entity's
AniList page, restored as it is - except that a sheet with no such column, a
backup from before it existed, leaves the local value as it is rather than
clearing it (`formatter._anilist_link_from_sheet`).
`Franchise` and `Series` carry `alone_reviewed_media_id` the same way (the
review queue's single-entry check); a sheet with no such column - a backup
from before it existed - leaves the local value as it is rather than
clearing it.
`Character` also carries `role` (`CHARACTER_ROLES`); a value outside the list
restores as blank. It carries `mal_id`, `mal_link` and `anilist_link` too,
restored as they are, as on `Person`, and the three free-text firsts, `first_mention`,
`first_appearance` and `first_encounter`. Each first restores only when the
sheet has its column: a backup from before they existed leaves the local
values as they are rather than clearing them, as `alone_reviewed_media_id`
does (`formatter._firsts_from_sheet`, shared with `Character Identity`).

`Character` ends with two cells no column backs, `appearance` and `trait`:
the character's tags (`character_tag`), each comma-joined in stored order,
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
[switching-environments.md](switching-environments.md), Backup and Pull All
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
[options.md](options.md#tier-2-system-options)), which are credited nowhere, and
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
newer data first, as [switching-environments.md](switching-environments.md)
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
[switching-environments.md](switching-environments.md) already states — Backup
immediately after migrating, so no stale sheet is ever the newest version. If a
duplicate does appear, `POST /api/publisher/{id}/merge` repoints the credits
before deleting the loser.

`system_option_usage` has had its own tab since it started drifting between
machines — a `usage` row set through the Options page now round-trips exactly
like its `system_option_scope` sibling. See
[data-model.md](data-model.md#system_option_usage) and
[options.md](options.md#tier-2-system-options).

`content_label` and the five assignment tables (`media_content_label`, the
three group tables and `person_content_label`) have tabs for the same reason, and a
sharper one: they are the only tables whose absence from the sheet fails
**open**. A Pull All on a machine that had never been told which entries carry
`nsfw` restored every one of them unlabelled — visible to every viewer — and
nothing in the run reported a problem. All six tables mint their `system_id`
per database (each machine's `ensure_labels` inserts its own label rows), so
all of them are derived-identity tabs: `Content Label` is identified by its unique `key`,
`Media Content Label` by `(media_id, label_id)`, `Franchise Content Label`
by `(franchise_id, label_id)`, `Collection Content Label` by
`(collection_id, label_id)`, `Series Content Label` by
`(series_id, label_id)` and `Person Content Label` by
`(person_id, label_id)`, and the `label_id` a sheet carries is translated
through the `Content Label` tab before it is stored — the same treatment
`System Option Scope` gets. `Collection Content Label` fails open the widest:
one missing row reveals a collection **and every franchise, series and entry
under it**; a missing `Franchise Content Label` row reveals a franchise, its
series and its entries, and a missing `Series Content Label` row a series and
its entries; a missing `Person Content Label` row reveals one person, not
the entries they are credited on. A labelling whose label cannot be resolved is skipped with a
warning rather than failing the tab.

**The labels themselves are code** (`app/services/rbac/labels.py`), so the
`Content Label` tab travels for its uuids, which are what the five assignment
tabs cite, and not to carry a vocabulary. A row whose `key` the code does not
name is skipped and named in the run's `unresolved_refs` — never inserted. A
known key's `label` and `description` are restored to the code's after the
tab, because `enforce_gated_label_invariants` runs `ensure_labels` first.

Still outside the sheet, deliberately: `role` and `role_permission`
(`ensure_rbac_seed` recreates the five roles on any machine, but a role
narrowed by hand is per-machine), `data_control_logs` and
`deleted_record`. `users` **is** in the sheet, minus its
`hashed_password` - see the per-tab note below.

---

## 3. Pull (restore from Google Sheets)

**Which sheet.** Pull and Clean read `GOOGLE_PULL_SHEET_ID` when it is set, and
`GOOGLE_SHEET_ID` otherwise; Backup writes only `GOOGLE_SHEET_ID`. The pull
setting exists so a development machine can refresh from production's sheet
without being able to overwrite it, and it is refused outside
`APP_ENV=development`. A tab missing from the pull sheet makes that tab
unreadable (`sheet_unavailable`) rather than empty. Procedure:
[switching-environments.md](switching-environments.md#refreshing-a-development-database-from-production).

**One Pull at a time, and never during a Backup.** `start_pull` takes
`PULL_LOCK_KEY`, then refuses if `BACKUP_LOCK_KEY` is held — a Backup rewrites
the sheet tab by tab, so a Pull reading it then would restore from a sheet half
old and half new. Either refusal raises `PullAlreadyRunning` before any tab is
read, and the route answers **409**. The held lock is read from `pg_locks`
rather than by taking it, so checking never refuses the lock's owner. Of a
Pull and a Backup that start in the same instant, each takes its own lock
first and then sees the other's, so both refuse; neither can run beside the
other.

**The routes stream, and the Pull outlives them.** A Pull All reads every tab
of the sheet, longer than the tunnel's ~100-second idle window, so `/pull`,
`/pull/{key}` and `/pull/{tab_name}` work as Backup's route does: `start_pull`
checks the tab name (an unknown one is **400** before anything starts), claims
the lock, and runs the Pull on a thread with its own session, and `_relay`
streams what it emits with the same 15-second keepalive. Pull All emits one
`processing` event per tab in `TABS_IN_ORDER` (through `execute_pull_all`'s
`on_progress`); a single tab emits one (1/1). The last event is the pipeline's
own result dict, unchanged — the shapes in 3.1 and 3.2 — or `{"status":
"error", "message"}` when Pull All raised. A dropped connection stops the
events, not the Pull, which finishes and writes its log rows anyway.

### 3.1 One tab — `execute_pull_specific(db, tab_name, action_type, log_action)`

Returns a status dict; the route streams it as the last event, `"status": "error"` included.

1. **Unknown tab** → `{"status": "error", "message": "Unknown tab: ..."}` (nothing logged). The route never gets this far: `start_pull` refuses an unknown tab with **400** first.
2. **Read** `get_all_raw_rows(tab_name)`. A `SheetsUnavailableError` (any read failure) logs `Pull {tab}` / `Failed` and returns `{"status": "error", "reason": "sheet_unavailable"}`. An outage is never mistaken for an empty tab.
3. **Empty tab** (fewer than 2 rows) → logs `Success` and returns `processed: 0`.
   **Parents first**: a tab in `SELF_REFERENCES` (`Game` and `H-Game` on `base_game_id`, `Note` on `parent_id`) is reordered by `parents_first` so a row comes after any row of the same tab it cites. Those foreign keys are checked at once, not at commit, and Pull flushes as it goes, so a DLC the sheet lists above its base game would otherwise fail the whole tab. Rows with nothing to wait for keep the sheet's order. `Resources` is not reordered: its `parent_id` is deferred, and it reports skipped rows by sheet row number.
4. For every non-blank data row:
   - `parse_row_to_dict(headers, row)` then the tab's parser from `TAB_PARSERS`.
   - **Header filter**: keep only keys that were in the sheet's header row. Parsers emit their full key set, so without this a sheet predating a migration would null the new column on every Pull. A blank cell under a present header is kept and still means "clear this value".
   - **Image focal points** travel with their images: `cover_image_focus` on the `Media` tab (the entry parsers name it too, beside `cover_image_file`), `photo_focus` on `Person`, `Character` and `Character Casting`, `logo_focus` on `Studio` and `Publisher`. Backup writes them with no code of its own — they are table columns. Pull checks each cell against the API's rule (`coerce_image_focus`: `"X% Y%"` with whole numbers 0-100, optionally followed by a zoom or `fit`) and restores a blank or malformed cell as NULL — centred — rather than refusing the row, the way `gender` and `my_rating` fold an unknown value. See [data-model.md](data-model.md#image-focal-points).
   - **Link columns popped**: for entry tabs, each credit role and tag field header (`sheet_column_for(media_type, key)`) is popped out of the dict into `pending_credits` / `pending_tags` — they are no longer real columns on the model. Pull keeps only the keys the tab's parser emits, so a link header reaches this step only if the parser names it; `genre_main`, `genre_sub` and `label` are named by the parser of every tab that writes them (`tests/api/test_credits_sheets.py` walks the tabs to hold that).
   - **Parent resolution** (names in the sheet → UUIDs):

     | Tab | How |
     |---|---|
     | `TV Shows`, `Cartoons`, `Manga`, `Book`, `Comic`, `Movies`, `Game`, `H-Comic`, `Hentai`, `H-Game` | `resolve_*_parent_hierarchy(db, franchise, series, name_fields)` — auto-creates the franchise if missing (type `Game` for a game, `H-Comic` - labelled `h-comic` - for an h-comic, `Hentai` - labelled `hentai` - for a hentai, `H-Game` - labelled `h-game` - for an h-game), looks up the series. A name matches only a franchise of the entry's own family: an h-comic, hentai or h-game name only an `H-Comic` / `Hentai` / `H-Game` franchise, every other type's name only a franchise holding none of them |
     | `Anime Movie` | `resolve_anime_movie_parent_hierarchy(db, franchise, name_fields)` when `franchise_id` is `None` or a string (auto-creates the franchise; no series) |
     | any other tab with a string `franchise_id` | look up `Franchise` by en/cn/jp/alt name; **not found → row skipped** |
     | string `collection_id` | look up `Collection` by any of its five names; not found → set to `None`, row kept (collection is optional) |
     | string `series_id` | look up `Series` by en/cn/alt name; **not found → row skipped** |

     The three lookups above go through `find_by_names` (`hierarchy.py`), as the resolvers do: exact and case-insensitive, with an `*_alt` column matching on any one of its comma-separated fragments - never on its whole value.

   - **Primary key field**: the tab's model's own primary-key column (`_primary_key_column`) - `id` for the autoincrement integer tabs (`System Configs`, `Person Role`, `Publisher Scope`, `System Option Scope`, `System Option Usage`, `System Option Alias`) and for `Users` (`users.id` is a uuid, but it is spelled `id`), `system_id` for everything else - except `Seasonal`, whose key is `(user_id, seasonal)` and whose rows are matched on `seasonal`. On a tab whose integer id is minted per database (`DERIVED_IDENTITY_MINTED_PK`) the sheet's id is dropped and the row is matched by natural key, so a match keeps its local id and a new row takes the next one from the sequence.
   - **Id-less matching**: when the PK cell is blank the row is matched to an existing local row by a natural key so a re-import updates instead of duplicating:

     | Tab | Matched on |
     |---|---|
     | `Franchise` | `franchise_name_en` or `franchise_name_cn` |
     | `Collection` | `collection_name_en` or `collection_name_cn` |
     | `System Configs` | `config_key` (UNIQUE — a blind insert would roll back the whole tab) |
     | `Order List` | `list_name` + `franchise_id` + `collection_id` |
     | `Meme` | whichever owner column is set + `text` |
     | `Note` | whichever owner column is set + `section` + `content` (content may be `None`) |
     | `Quote` | `media_type` + `entry_id` + `text` |
     | `Series` | `series_name_en` or `series_name_cn` |
     | `Anime`, `Anime Movie`, `Movies`, `TV Shows`, `Cartoons`, `Manga` | the type's `*_name_en` or `*_name_cn` |
     | everything else (incl. `Book`, `Comic`, `Order Item`) | no natural key — an id-less row always inserts |

     If matched, the local PK is used; otherwise the PK key is dropped so the database mints one.
   - **Singleton notes**: a `Note` row in a `singleton` section is retargeted at the existing row in that section for the same owner, whoever wrote it, keeping the local `system_id`. No registry section is a singleton at present; `remark` is a list, so every remark row in the sheet lands as a row of its own.
   - **Music status notes** (`music_status`): the same, per owner **and list** - a row is retargeted at the anime's existing `music_status` row with the same `kind` (`ix_note_one_music_status_per_kind` allows one per list), keeping the local `system_id`. Revision `m1s2ongstat3` minted those rows separately on every database, so this is what folds the two machines' copies together instead of failing the tab at commit. `ost` rows are songs and are never folded.
   - **Old-shape music rows**: an `ost` row carrying a type comes from a backup taken while the OST was one row per anime (an OST song has no type); it is read as that anime's `music_status` row for `ost`, its status kept when it is one of `MUSIC_STATUSES` (Need, Pending, No Full Version, Done) and `Not Done` otherwise, and folded as above. Note links that arrive as URL strings, on any section, are read as titled links with no title, and a `fields` blob on a section that is not `structured` is dropped.
   - **Old-shape note rows**: a row of 操作 Controls, 職業 Classes, 地理 Geography, 各集評論, 主線劇情, 支線劇情, 角色劇情 or 小知識 from a backup taken before revision `n1l2inkpairs3` is reshaped as that revision reshaped the local rows - see [systems/notes.md](systems/notes.md), Google Sheets, "Old-shape note rows". A row already in the new shape pulls unchanged.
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
       resolves the name back to the local account. A name nobody here holds,
       a blank cell, or a sheet written before the column existed (which
       carries `author_id` and no `username` header, and is tried by uuid)
       files the row under the **installation owner** rather than skipping it:
       the column is `NOT NULL`, a line whose author is uncertain is still the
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
       display order to the code's, then `add_missing_nsfw` attaches `nsfw`
       beside any other label on every entry, collection, franchise and series
       that lacks it, then every gated type's label is re-attached to every entry of the type and
       every franchise of its franchise type (`h-comic` on every h-comic and
       every `H-Comic` franchise, `h-game` on every h-game and every `H-Game`
       franchise, `hentai` on every hentai and every `Hentai` franchise). A
       hand-edited sheet that dropped a label cannot make a gated entry public.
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
       moves to the chosen entry's type (business-rules.md, "Franchise").

### 3.2 Pull All — `execute_pull_all(db, action_type)`

Runs `execute_pull_specific` for every tab in `TABS_IN_ORDER` (= `TAB_NAMES`), each with `action_type="Manual"` and `log_action=True`, so **every tab logs its own row** in addition to the master `Pull All` row.

Each tab runs with `split_acg_types=False`, and `split_acg_franchise_types` runs **once, after the last tab**, and commits: the split decides by a franchise's entries, and the Franchise tab restores before the entry tabs, so splitting there would find no manga and type every franchise `Anime`. A tab that could not be read leaves the split working from what did restore; the next Pull brings the `ACG` back from the Franchise tab and splits it again.

Skip-unreadable policy: a tab whose result has `reason == "sheet_unavailable"` is recorded in `unread_tabs` and the run **continues**; any other error stops the run (`Exception("Pull failed on tab ...")`).

| Outcome | Master log row | Response |
|---|---|---|
| every tab restored | `Pull` / `Pull All` / `Success`, totals, `details_json` = `{tab: processed}` | last event `{"status": "success", "details": {...}}` |
| one or more tabs unreadable | `Failed`, `error_message` = `"Full Pull Pipeline incomplete. Tabs not pulled: ..."`, `details_json` = `{"pulled": ..., "unread": ...}` | raises `SheetsUnavailableError`; last event `{"status": "error", "message"}` |
| every tab pulled, some references unresolved | `Failed`, `error_message` = `"Full Pull Pipeline completed with N unresolved reference(s); those rows did not restore..."`, `details_json` = `{"pulled": ..., "unresolved_refs": [...], ...}` | last event `{"status": "success", ..., "unresolved_refs": [...]}` |
| any other error | `Failed` with the message - the session is rolled back first, so a flush that failed mid-tab cannot take the audit row down with it | re-raised; last event `{"status": "error", "message"}` |

`unresolved_refs` is checked **before** `credit_conflicts`, and like it the run
is not raised: the caller needs the list to act on, and a raise would replace
it with a generic error. The row is red so the gap is visible on the admin
page, which otherwise shows only a generic toast. Every `execute_pull_all`
return carries the key, empty when there was nothing to report.

**A Pull after a merge done on the other machine rolls tabs back.** When one
machine merges characters that have identities, a Pull on the other machine
rolls back the `Character Identity` and `Character Casting` tabs: the deferred
`fk_casting_identity` fails at commit while the local cast rows still name the
old character. Repeat the merge locally before running Pull.

---

## 4. Fill (fetch what is missing)

`run_fill(spec, db, request, ...)` in `runner.py` is an SSE generator. What varies per type comes from `PIPELINES[key]` in `specs.py`.

Steps:

1. If the spec has `pre_run`, run it first — anime, anime-movie, manga and book use it to bulk-prime the AniList cache (`prime_anilist_cache`, see [external-sources/README.md](external-sources/anilist.md)) before any entry is selected, so it fires even on a Fill of one or two entries. Load every row of `spec.model`. If the spec has `extract_id`, run it on **every** entry (parse the MAL / IMDb / Comic Vine / IGDB id out of the pasted link) and commit.
2. Queue = entries where `spec.fill_eligible(db, entry)` is true. Empty queue → one progress message `"No entries need filling."`.
3. Per queued entry: check the client is still connected; if `spec.budget` exists and returns `False`, stop and remember how many were left; emit progress with the entry's `display_name`; run `spec.fill` in a worker thread (`run_in_threadpool`, so the event loop and other requests stay alive during the synchronous `requests` calls) inside a fetch report (`collecting`, `app/services/fetch_report.py`) and commit. An entry whose fill raised is rolled back, logged and its `display_name` kept with the error as its reason. An entry whose sources reported a failure (`fetch_failed`, recorded by an autofill that caught its source's exception) keeps what the other sources wrote - it is committed - and is counted failed with those reasons; a warning alone (`fetch_warning`) does not fail it. The run continues either way. Then `asyncio.sleep(spec.fill_sleep)` if set.
4. If `spec.post_process` exists, emit `"Running post-processing..."` and run it on **every** entry of the type (not just the queue), then commit.
5. Run each `fill_after` step in order, emitting its message first.
6. Log `Fill` / `Fill {label}` with `rows_updated` = entries filled and `started_at` = when the run began. The status is `Success`, or `Partial` when some entries failed and some filled, or `Failed` when every entry it tried failed; failed entries are counted in `rows_failed`, and `details_json` holds `{"failed": [names], "reasons": {name: [reasons]}, "warnings": {name: [warnings]}}` - `failed` and `reasons` when an entry failed, `warnings` when a source warned. A reason reads `"<source>: fetch failed (<detail>)"`. Final SSE `success` message, carrying `failed` (the count), with `"N entries skipped - the external API's budget was reached. Run again later to finish."` appended when the budget stopped the loop and `"N entries failed; their names are in the log."` when entries failed.

Per type (verbatim from `specs.py`):

| Key | Eligible when | Autofill | Sleep | Post-process (every entry) | After steps (in order) | Budget |
|---|---|---|---|---|---|---|
| `anime` | `mal_id` set and `has_missing_values_anime` | `autofill_anime_from_mal(e, force_replace_ratings=True, db=db)`, then `autofill_from_anilist(e, ANIME, db)` | `MAL_PAUSE` = 1 s | `anime_post_processing` | `"Deriving episode counts..."` → `derive_ep_previous_all_anime`; `"Syncing seasonal data..."` → `run_sync_anime` | — |
| `anime-movie` | `mal_id` set and `has_missing_values_anime_movie` | `autofill_anime_movie_from_mal(e, force_replace_ratings=True, db=db)`, then `autofill_from_anilist(e, ANIME, db)` | 1 s | `anime_movie_post_processing` | `"Syncing system options..."` → `run_sync_anime_movie` | — |
| `movie` | `has_missing_values_movie` | `autofill_movie_from_imdb(e, db)` | 0 | — | — | — |
| `tv-show` | `has_missing_values_tv_show` | `autofill_tv_show_from_imdb(e, db)` | 0 | `tv_show_post_processing` | `"Syncing system options..."` → `run_sync_tv_show` | — |
| `cartoon` | `airing_type in {"Movie", "TV"}` and `has_missing_values_cartoon` | `autofill_cartoon_from_imdb(e, db)` | 0 | `cartoon_post_processing` | `"Syncing system options..."` → `run_sync_cartoon` | — |
| `manga` | `mal_id` set and `has_missing_values_manga` | `autofill_manga_from_mal(e, force_replace_ratings=True, db=db)`, then `autofill_from_anilist(e, MANGA, db)` | 1 s | `manga_post_processing` | `"Syncing system options..."` → `run_sync_manga` | — |
| `book` | Two branches: `mal_link` set and `has_missing_values_book`; **or** `mal_link` unset, `openlibrary_id` set, and `has_missing_values_book_openlibrary(db, e)` | `autofill_book_from_mal(e, force_replace_ratings=True, db=db)` then `autofill_from_anilist(e, MANGA, db)` when `mal_link` is set, else `autofill_book_from_openlibrary(e, db)` alone | 1 s | — | `"Syncing system options..."` → `run_sync_book` | — |
| `comic` | `comicvine_id` set and `has_missing_values_comic(db, e)` | `autofill_comic_from_comicvine(e, db)` | `COMICVINE_PAUSE` = 1 s | — | `"Syncing system options..."` → `run_sync_comic` | `comicvine_rate_limiter.has_capacity` |
| `game` | `igdb_id` set and `has_missing_values_game(e)`, **or** `has_missing_values_game_steam(e)` | `_fill_game`: `autofill_game_from_igdb(e, db)`, `autofill_game_from_steam(e, db)`, then `autofill_cover_from_steam(e)` and `autofill_cover_from_steam_header(e)` - Steam's library capsule only when IGDB left the cover empty, and its header image only when the capsule did too | `STEAM_PAUSE` = 0.5 s | — | `"Syncing system options..."` → `run_sync_game` | `steam_store_rate_limiter.has_capacity` |
| `h-comic` | `mal_id` set and `has_missing_values_h_comic` (`serialization_status`, `release_date`, `end_date` or the cover blank, or `ch_total` on a `完結` KR entry), **or** `has_missing_values_h_comic_ehentai(db, e)` (`ehentai_link` names a gallery and the cover or the illustrator credit is blank) | `_fill_h_comic`: `autofill_h_comic_from_mal(e, db=db)` then `autofill_h_comic_from_ehentai(e, db)` - no AniList | `MAL_PAUSE` = 1 s | — | `"Syncing h-comic invariants..."` → `run_sync_h_comic`, `"Syncing gated labels..."` → `run_sync_gated_labels` | — |
| `h-game` | as game | `_fill_h_game`: DLsite, then game's two autofills generalised over the model, then the Steam and IGDB covers (below) | `STEAM_PAUSE` = 0.5 s | `game_post_processing` | `"Syncing system options..."` → `run_sync_game`, `"Syncing gated labels..."` → `run_sync_gated_labels` | `steam_store_rate_limiter.has_capacity` |
| `hentai` | `mal_id` set and `has_missing_values_hentai` (`airing_status`, `release_date`, `ep_total` or the cover blank), **or** `has_missing_values_hentai_anidb` (AniDB enabled, `anidb_id` set, one of the same four blank) | `_fill_hentai`: `autofill_hentai_from_mal(e, db=db)` - also the Official site / Twitter reference rows; no AniList - then `autofill_hentai_from_anidb(e, db=db)` for what MAL left blank | `MAL_PAUSE` = 1 s, plus AniDB's own 4 s spacing | — | `"Syncing system options..."` → `run_sync_hentai`, `"Syncing gated labels..."` → `run_sync_gated_labels` | `anidb.has_capacity` (false after an AniDB error answer); `pre_run` `anidb.start_run` lifts it |
| `studio` | `mal_id` set and `has_missing_values_studio` | `autofill_studio_from_mal(e)` | `MAL_PAUSE` = 1 s | — | — | — |
| `person-mal` | `mal_id` set and `has_missing_values_person` — whatever role the person holds | `autofill_person_from_mal(e, db)` | `MAL_PAUSE` = 1 s | — | — | — |
| `person-tmdb` | `imdb_id` set and `has_missing_values_person_tmdb` (`name_en`, `photo_file` or `gender` blank) | `autofill_person_from_tmdb(e, db)` | 0 (`tmdb_rate_limiter` throttles each call) | — | — | — |
| `character` | `mal_id` set and `has_missing_values_character` | `autofill_character_from_mal(e)` | `MAL_PAUSE` = 1 s | — | — | — |

`extract_id` per type: `apply_extract_mal_id_anime` (anime, anime-movie), `apply_extract_hentai_ids` (hentai — runs `apply_extract_mal_id_anime` and `apply_extract_anidb_id`, from `anidb_link`, unconditionally, as game's does), `apply_extract_imdb_id` (movie, tv-show, cartoon), `apply_extract_mal_id_manga_book` (manga, h-comic), `apply_extract_book_ids` (book — runs both `apply_extract_mal_id_manga_book` and `apply_extract_openlibrary_id`, unconditionally, since one entry can carry both a MAL link and an Open Library link at once), `apply_extract_comicvine_id` (comic), `apply_extract_game_ids` (game — runs both `apply_extract_igdb_id`, from `igdb_link`, and `apply_extract_steam_appid`, from `steam_link`, unconditionally, since a game can carry an IGDB link, a Steam link, or both; a `www.igdb.com` **slug** URL or a `steamcommunity.com` hub link carries no id and leaves any existing one untouched, mirroring `extract_comicvine_id`'s rejection of issue URLs). `apply_extract_mal_id_studio` (studio — a producer URL is `myanimelist.net/anime/producer/<id>/<slug>`, which needs its own pattern; see [external-sources/README.md](external-sources/tenrai.md)). `apply_extract_mal_id_person` (person-mal — a people URL is `myanimelist.net/people/<id>/<slug>`), `apply_extract_imdb_id_person` (person-tmdb — a name URL is `imdb.com/name/nm<digits>/`, stored as the string `nm<digits>`). Every person write derives both, through `apply_extract_person_ids`. `apply_extract_mal_id_character` (character — a character URL is `myanimelist.net/character/<id>/<slug>`).

**Book's two Fill sources.** `mal_link` wins when both ids are present — Tenrai returns strictly more (`serialization_status`, `end_date`, volume/chapter totals, ratings) than Open Library ever will. Open Library only ever fills a book that has no `mal_link`, and it writes only `release_date_jp`, `release_date_tw` (TW copies the JP date when blank), `cover_image_file` and the `author` credit, each only where blank (see [external-sources/README.md](external-sources/open-library.md)). Replace routes the same way: bulk Replace for `book` selects books linked to either source, and `apply_single_replace_book` fills one linked only to Open Library from Open Library — see section 5.

**AniList is a second source on anime, anime movie, manga and book**, run after Tenrai (or, for book, only on the Tenrai branch) inside the same fill/replace step, keyed on the `mal_id` the entry already carries — no separate eligibility check or id extraction is needed. It writes `anilist_rating`, `anilist_rank` and `anilist_popularity_rank`, and upserts an AniList `reference` row into `media_source` when the record carries a link. Manga and book's own Tenrai autofills (`autofill_manga_from_mal`, `autofill_book_from_mal`) write no `media_source` rows of their own; for these two types the AniList row is the only one. See [external-sources/README.md](external-sources/anilist.md).

**The four MAL autofills credit studios and authors.** Anime and anime movie take MAL's studios into an empty `studio` role; manga and book take MAL's Story and Art people into an empty `author` / `illustrator` role. A role that already has credits is left as it is. This runs wherever the autofill does with a session - Fill, Replace (bulk, and the single-entry route the Add and Modify pages call after a save), and the cover re-download below - and the matching (MAL id, then name) is [business-rules.md](business-rules.md#mal-credits). A missing credit does not by itself make an entry Fill-eligible: the `has_missing_values_*` checks are unchanged.

**Game had a spec before it had a source.** `PIPELINES["game"]` shipped with
the games backend as a spec that fetched nothing — registration demands one,
because `MEDIA_TABLES` membership is asserted by `test_sheet_tabs` and by the
data-control route builder, which generates `/api/data-control/fill/game` and
`/replace/game/...` from the registry. Fill Game calls
`autofill_game_from_igdb`, then `autofill_game_from_steam` (which also writes
the Metacritic reference row from the same answer), then
`autofill_hltb_source` (the HowLongToBeat row, not asked again for a game
whose search already missed in this process), and derives the SteamDB row in `post_process` (`game_post_processing`) rather than in `fill` —
it fetches nothing, and post-processing runs over every entry in the run
rather than only the queue, which is what lets it reach a game whose columns
`fill_eligible` already considers complete. Games are in Fill All. **Game's
Replace runs both sources too** (`replace_select = _linked(Game,
Game.steam_appid, Game.steam_link, Game.igdb_id, Game.igdb_link)`,
`in_replace_all=True`): IGDB first and still fill-only — nothing in an IGDB
record drifts, so Replace keeps what is set, as the MAL Replace keeps
everything but its scores — then Steam, whose Metacritic score and two
progress columns are what Replace overwrites (its list prices are
fill-only), then the HowLongToBeat search, retried
here for a game whose last search missed (Fill does not retry it). IGDB runs because it can supply the appid
Steam keys off, so one Replace (or one press of the detail page's Autofill
button) finishes an entry that carries only an IGDB link.

**IGDB's half of Fill Game has no budget guard**, unlike Comic. IGDB's limit
is 4 requests/second with no hourly quota, so the client's sliding-window
limiter paces the run and nothing ever has to abandon it part-way;
`has_missing_values_game` looks only at `GAME_FIELDS_TO_FILL` (`igdb_link`,
`release_date`, `cover_image_file`, `hltb_main`, `hltb_main_extra`,
`hltb_completionist`) — deliberately **not** at the genre/theme/mode tags,
because an IGDB value with no `system_option_alias` row is logged and skipped
rather than stored, so a game with an un-aliased genre would otherwise be
"needs filling" forever. **Steam's half does have a budget guard**: its
storefront allows ~200 requests per 5 minutes per IP, observed rather than
published, so `steam_store_rate_limiter.has_capacity` is wired as the game
spec's `budget` and stops a run cleanly once the window is spent, reporting
the remainder — the same bargain Comic Vine makes with its hourly quota.
`STEAM_PAUSE` (0.5 s) is polite spacing on top of that limiter, not the guard
itself, and it now paces the whole game pipeline since Steam's window is far
tighter than IGDB's. See [external-sources/README.md](external-sources/igdb.md) and
[external-sources/README.md](external-sources/steam.md).

**IGDB credits existing companies and creates none.** A game's (and an
h-game's) developer and publisher from IGDB are credited only when a studio
or publisher of that name is already on file; one matching no row, or
several, is logged as a warning and skipped, like an un-aliased genre. That
holds wherever IGDB runs - Fill, Replace and the single-entry Replace the Add
and Modify pages call after a save - so a linked game never mints a company. Companies are made from
the Studio and Publisher tabs ([external-sources/README.md](external-sources/igdb.md)).

**H-Comic reads Tenrai's manga record.** `PIPELINES["h-comic"]` is manga's
spec minus AniList and the ratings, which `h_comic` has no column for:
`fetch_tenrai_manga_novel_data` and `map_tenrai_to_manga_data`, writing
`serialization_status`, `release_date`, `end_date` (all fill-only) and the
cover (only when the entry has none). `ch_total` follows manga's rule - only
once the serialization is `完結` - and only on KR, the region that counts
chapters; MAL reports no page count, so a JP entry's `page_total` is never
filled. **E-Hentai follows it**: `_fill_h_comic` and
`apply_single_replace_h_comic` run `autofill_h_comic_from_mal` and then
`autofill_h_comic_from_ehentai`, which takes the cover and the illustrator
credit from the gallery in `ehentai_link` where MAL left them empty
([external-sources/README.md](external-sources/e-hentai.md)). The spec's `fill_eligible`
ORs `has_missing_values_h_comic_ehentai` onto the MAL clause, so an entry with
only an E-Hentai link is filled. Every run and the single-entry Replace end in
`run_sync_h_comic` and `run_sync_gated_labels`. Nothing either source writes
is overwritten, so its bulk Replace completes what is blank.

**Hentai reads Tenrai for four fields and two links.** `PIPELINES["hentai"]`
is anime's spec minus AniList: `fetch_tenrai_anime_data` and
`map_tenrai_to_anime_data`, which serve Rx titles like any other, and only
`airing_status`, `release_date`, `ep_total` (MAL's `episodes`; all three
fill-only), the cover (downloaded only when the entry has none) and the
`Official site` / `Twitter` reference rows (added only where the entry has
none) are written - no names, studio, scores or AniList. Fill eligibility
looks at the four fields alone, so an entry whose four fields are set gains
its links on a Replace, not a Fill. Replace ends in
`apply_validate_episode_math`, cartoon's `ep_total` clamp. Because nothing
it writes is overwritten, its bulk Replace completes what is blank and
changes nothing else. Every run, and the single-entry Replace, ends in
`run_sync_hentai` (system options) and `run_sync_gated_labels`, which keeps
the `hentai` label on.

**AniDB fills what MAL left blank on a hentai.** `_fill_hentai` and
`apply_single_replace_hentai` run `autofill_hentai_from_anidb` after the Tenrai
autofill, keyed on `anidb_id` (extracted from `anidb_link`). It fills the
airing status, the release date, the episode count (`episodecount`, never
its unknown `0`), the cover and the Official site row, all fill-only, so
MAL's value wins wherever both have one; it asks AniDB nothing when MAL
filled all four columns. An entry with only an AniDB link is
fill-eligible while AniDB is enabled (`ANIDB_CLIENT` and `ANIDB_CLIENTVER`
set) and never while it is not, and Replace selects it. AniDB bans clients
that flood it, so the client paces itself 4 s apart, asks each anime at most
once a day, and treats any error answer but a not-found as a stop: the spec's
`budget` turns false and the run ends with the rest reported as left for the
next run. See [external-sources/README.md](external-sources/anidb.md).

**H-Game runs Game's pipeline on its own table, with DLsite in front.**
`PIPELINES["h-game"]` has game's extractor, pacing, budget and
post-processing; `autofill_game_from_igdb` and `autofill_game_from_steam`
take the entry's model and owner type, so they write the credits, tags and
cover under `h-game`, skip a credit or tag whose scope lacks it (`publisher`,
`game_mode`, `game_platform`), write a column only when `h_game` has it (no
`hours_played`, no Metacritic score), and look the DLC parent up among
h-games. Its own fill, `_fill_h_game`, and Replace,
`apply_single_replace_h_game`, run `autofill_h_game_from_dlsite` first, IGDB
with its cover held back, Steam, then `autofill_cover_from_steam`,
`autofill_game_cover_from_igdb` and `autofill_cover_from_steam_header` - so
the cover comes from DLsite, then Steam's library capsule, then IGDB, then
Steam's header image ([external-sources/README.md](external-sources/dlsite.md)). Its
`fill_eligible` adds a third clause, `has_missing_values_h_game_dlsite`, so an
entry with only a DLsite link is filled. It has no invariant pass of its own:
`run_sync_gated_labels` follows `run_sync_game` after a Fill, a Replace and
the single-entry Replace.

**Comic Vine budget stop**: the limiter allows 200 requests per rolling hour. Before each comic, `has_capacity()` is checked; when it is `False` the loop breaks instead of blocking, and the remaining count is reported in the final message. The run still logs `Success`. The single-entry Replace does not stop: it skips the fetch and answers a warning (section 5.2).

**Studio, Person (MAL), Person (TMDB) and Character are the four non-media types in the registry.** Studio fills from MAL's producer endpoint (logo, `mal_link`, `founded_date`, `name_jp`, `website_url` — all fill-only; see [external-sources/README.md](external-sources/tenrai.md#mapping-for-studio--map_tenrai_to_studio_data)). Person (MAL) walks the `person` table and fills **every person with a `mal_id`**, whatever role they hold, from MAL's people endpoint (photo, `mal_link`, `name_en`, `name_jp`, `name_alt` — all fill-only, the names skipped together when they would collide with another person's; see [external-sources/README.md](external-sources/tenrai.md#mapping-for-person-mal--map_tenrai_to_person_data)). Person (TMDB) walks it again, after Person (MAL), and fills every person with an `imdb_id` from TMDB's person record, found through `/find` (`name_en` under the same collision check, the photo, and `gender` only when TMDB says male or female — all fill-only, so only what MAL left blank; see [external-sources/README.md](external-sources/tmdb-omdb.md#mapping-for-person-tmdb--map_tmdb_to_person_data)). Character walks the `character` table and fills any character with a `mal_id` from MAL's characters endpoint (portrait, `mal_link`, `name_en`, `name_jp`, `name_alt` — all fill-only, with no name-collision check, since character names are not unique; see [external-sources/README.md](external-sources/tenrai.md#mapping-for-character--map_tenrai_to_character_data)). Only the character row is filled: a `character_identity` carries no `mal_link` or `mal_id`, so an identity has nothing to fill from, and there is no separate identity Fill. All four carry `fill_only=True`, so `_register_replace_routes` is skipped for them entirely: there is no bulk or single Replace, because none of those records holds a score or rank that drifts. The same autofills also run on save — inside `POST` / `PUT /api/studio`, inside `POST` / `PUT /api/person` (MAL, then TMDB, each when its id is present), and inside `POST` / `PUT /api/character` — so an entity entered with a MAL or IMDb link is filled without visiting this page at all; and each detail page's **Autofill & update** runs them on demand through `POST /api/{studio|person|character}/{system_id}/autofill` ([api.md](api.md)), not through this router.

**Fill All** (`execute_fill_all` → `run_all("Fill", FILL_ALL, ...)`) runs the specs with `in_fill_all=True` in `PIPELINES` order — anime, anime-movie, movie, tv-show, cartoon, manga, book, game, h-comic, hentai, h-game, studio, person-mal, person-tmdb, character — and **excludes comic** (`in_fill_all=False`, because its budget is hourly). Then it runs `execute_backup(db, action_type="Auto")` and logs one master row `Fill` / `Fill All`. Sub-pipelines run with `log_action=False` and write no rows of their own. If any sub-pipeline emitted an `error` event, the master row is `Failed` with the joined messages, Backup is skipped, and the stream ends with an `error` event `"Fill All completed with errors: ..."`.

---

## 5. Replace (re-fetch and overwrite)

### 5.1 Bulk — `run_replace(spec, ...)` (SSE)

0. If the spec has `pre_run`, it runs first — game's `_start_game_run` drops the cached Steam owned-games library so the run reads today's playtime rather than a stale in-memory copy (also wired ahead of Fill Game, for the same reason).
1. `spec.replace_select(db)` picks the entries: for most types `_linked(Model, id_col, link_col)` — rows with `mal_id`/`mal_link` (anime, anime-movie, manga, book, h-comic, hentai; book also `openlibrary_id`/`openlibrary_link`, h-comic also `ehentai_link`, hentai also `anidb_id`/`anidb_link`), `imdb_id`/`imdb_link` (movie, tv-show), or any of `steam_appid`/`steam_link`/`igdb_id`/`igdb_link` (game; h-game also `dlsite_link_jp`/`dlsite_link_tw`) not null. Cartoon additionally requires `airing_type in ["Movie", "TV"]`. Comic has `replace_select=None` — **no bulk Replace** for it.
2. Zero entries → logs `Success` with `rows_updated=0` and emits an `info` event `"No {type} entries found to replace"`.
3. Per entry: connection check, progress event, `spec.replace(db, entry, bulk=True)` in a worker thread inside a fetch report, commit; an entry that raised is rolled back, logged and its name kept, and one whose sources reported a failure is committed and counted failed, as in Fill's step 3; the run continues; then `replace_sleep` (1 s for the MAL types - anime, anime-movie, manga, book, h-comic, hentai - 0 for TMDB/OMDb types, `STEAM_PAUSE` = 0.5 s for game and h-game).
4. `replace_after` steps: same as the type's `fill_after` for anime (`derive_ep_previous_all_anime`, `run_sync_anime`), anime-movie, tv-show, cartoon, manga, book; none for movie.
5. Log `Replace` / `Replace {label}`, `rows_updated` = replaced count, with the status, `rows_failed`, `details_json` and `started_at` Fill's step 6 describes.

`spec.replace` per type: `apply_single_replace_anime(db, e, bulk=bulk)`, `apply_single_replace_anime_movie(db, e)`, `apply_single_replace_movie(db, e, bulk=bulk)`, `apply_single_replace_tv_show(db, e, bulk=bulk)`, `apply_single_replace_cartoon(db, e, bulk=bulk)`, `apply_single_replace_manga(db, e, bulk=bulk)`, `apply_single_replace_book(db, e, bulk=bulk)` — derives both ids (`apply_extract_book_ids`), then a book with no `mal_link` and an `openlibrary_id` runs `autofill_book_from_openlibrary` (fill-only) and every other book `autofill_book_from_mal` (ratings forced) and `autofill_from_anilist`, `apply_single_replace_game(db, e, bulk=bulk)` — both sources, as Fill: it derives `igdb_id` and `steam_appid` from their links (`apply_extract_game_ids`), runs `autofill_game_from_igdb` (fill-only), derives the SteamDB `media_source` row (`derive_steamdb_source`), then runs `autofill_game_from_steam` (prices, Metacritic score and Metacritic link) and `autofill_hltb_source` (the HowLongToBeat link, for a game without one). The SteamDB row costs no request and comes before the Steam fetch, so the link lands even on a run where the storefront is out of budget; it comes after IGDB, so an appid IGDB just supplied gets its row. In a bulk run the `budget` gate (the Steam limiter) is checked for every entry, IGDB-only ones included, because IGDB can hand Steam an appid mid-entry.

**Replace All** (`execute_replace_all` → `run_all("Replace", REPLACE_ALL, ...)`) covers the eleven types with `in_replace_all=True` — game, h-comic, h-game and hentai included — (comic, studio, person-mal, person-tmdb and character excluded), then Backup (`Auto`), one master row `Replace` / `Replace All`, same error handling as Fill All.

### 5.2 Single entry — `run_replace_single(spec, db, entry_id, ...)`

The detail page's **Autofill & update**, and what the Add page (after a create) and Modify's **Save & Replace** (after a save) call. Returns a status dict, never raises. `action_specific` is `"Replace for single {label} entry"`.

1. Look up `spec.model.system_id == entry_id`; missing → logs `Failed` (`"{label} not found 404"`) and returns `status_code: 404`.
2. If the spec has `replace`, run it with `bulk=False` in a worker thread inside a fetch report; commit. A source that failed or warned does not undo what the others wrote.
3. Run every `single_after` function: `run_sync_anime` (anime), `run_sync_anime_movie`, `run_sync_cartoon`, `run_sync_manga`, `run_sync_book`, `run_sync_comic`, `run_sync_game`, `run_sync_h_comic` then `run_sync_gated_labels` (h-comic), `run_sync_game` then `run_sync_gated_labels` (h-game), `run_sync_hentai` then `run_sync_gated_labels` (hentai). Movie and TV Show have none. Comic's `replace` is `_replace_comic`: one Comic Vine fetch, fill-only; when the hourly budget is spent it sends nothing, leaves the entry as saved and records a `fetch_warning` (`"Comic Vine: hourly budget spent; try again later"`).
4. With nothing reported: log `Replace` / `Success` with `rows_updated=1`; return `{"status": "success", "message": "Successfully updated {display_name}."}`. With a failure or warning reported: log `Partial` (a failure) or `Success` (warnings only) with the reasons in `details_json`, and return `{"status": "warning", "message": "{display_name} saved, but: {reasons joined by '; '}", "warnings": [...]}`. Any exception → rollback, log `Failed`, `status_code: 500`.

**A save fetches nothing.** The media routers' `POST` and `PUT` write the row and run no source (`app/routers/_factory.py`). The Add page, after a create and its cover, credits, labels and cast, and Modify's **Save & Replace**, after the save, its credits and its cast, call this route (`enrichEntry`, `frontend/src/lib/enrich.js`) and re-read the entry; Modify's **Save** does not. So deriving ids from links, the type's post-processing and its `single_after` syncs happen on that route, on Fill and on Replace - not on a plain save. Anime alone keeps a `pre_commit_hook` (`prepare_anime_write`, `app/services/domain/anime_write.py`), which runs inside the create/update transaction and fetches nothing: the MAL id from `mal_link`, `anime_post_processing` (the episode clamp, the Bahamut verdict, the season from the release month and the title, Season 1), `ep_previous` for the entry's own franchise and series, and any seasonal row the entry now needs. Anime movie has no hook.

The route `POST /replace/{key}/{entry_id}` calls it with `action_type="Manual"`, `log_action=False` — so a single Replace never writes a `DataControlLog` row, whichever page triggers it.

---

## 6. Calculate All

`run_calculate_all(db)` in `app/services/calculation.py` runs six steps, in this order. Each logs a `Calculate` row of its own, named in the first column, under the `Calculate All` run's row (`parent_id`), the way Fill All's types do, and its stored details in `details_json`:

| Step | Function | What it does |
|---|---|---|
| Post-processing | `run_post_processing` | `anime_post_processing` for every Anime, `anime_movie_post_processing` for every AnimeMovies, `tv_show_post_processing` for every TVShows, `cartoon_post_processing` for every Cartoon, `manga_post_processing` for every Manga; commit after each type. (Movies, Book and Comic have no post-processing.) |
| Post-processing | `run_derive_ep_previous` | `derive_ep_previous_all_anime(db)` — anime is the only type with a franchise-wide derived field left |
| Seed Sequel Relations | `run_seed_sequel_relations` | `seed_sequel_relations(db)` + commit — in every Anime franchise no `media_relation` row touches yet, one `sequel` row per adjacent pair of TV/ONA anime in each series, ordered by season/part; a group with a tied season/part is skipped. A seeded franchise has rows, so later runs skip it ([systems/relations.md](systems/relations.md#sequel-seed--seed_sequel_relations-in-appservicesdomainmedia_relationpy)). Details: `sequel_relations`, its counts |
| Sync | `run_sync_types` | `run_sync_anime` (`create_missing_seasonal`, `sync_seasonal_counts`, `extract_system_options`), then `run_sync_anime_movie`, `run_sync_tv_show`, `run_sync_cartoon`, `run_sync_manga`, `run_sync_book`, `run_sync_comic` (each just `extract_system_options`), `run_sync_h_comic` (`extract_system_options`, then `enforce_h_comic_invariants` - the region clears over the whole table - and a commit), `run_sync_hentai` (just `extract_system_options`), `run_sync_gated_labels` (`enforce_gated_label_invariants` - every gated type's label on every entry of the type and every franchise of its franchise type - and a commit), `run_sync_size_groups` (`derive_size_groups` + commit). Details: `no_installation_owner`, when there is none (below) |
| Sync Cast | `run_sync_cast` | `fill_cast_and_characters`, `app/services/domain/casting_sync.py` - empty character and identity role and photo from their cast rows, and the first row of an empty Remark list from the highest-ranked cast row's remark, then empty cast role and seiyuu from their originals, never overwriting - a cast row's remark is never filled, since a remark travels from cast row to original and not back; see [systems/credits-and-tags.md](systems/credits-and-tags.md#a-cast-row-and-its-original) - and a commit. Details: `cast`, the fields filled |
| Sync Display Names | `run_sync_character_display_names` | `prefer_cn_display_names`, `app/services/domain/character_display_names.py` - every character and identity with a NULL `display_name_field` and a filled `name_cn` is set to `cn`; an explicit choice is never changed - and a commit. Details: `display_names`, the rows set |
| Check Cover Images | `bulk_check_cover_image(db)` | runs the cover check. Details: `missing_covers` and `unused_covers`, its two counts |

`run_sync` is the same Sync, Sync Cast and Sync Display Names in one call, for a caller that wants every sync and no log.

Each step's row records `started_at`. A step that raises is rolled back and logged `Failed` with its error, the run's row is logged `Failed` with `{step}: {error}` as its message, and the exception re-raises (500); the later steps do not run, since they read what the earlier ones derive. Otherwise the run's row is `Calculate` / `Calculate All` / `Manual` / `Success`. Response on success: `{"status": "success", "message": "Full calculation complete. Created N sequel relation(s) in M franchise(s); K group(s) skipped (tied season/part).", "owner_missing": 0}`, the counts coming from step 3; the admin page shows the message as its toast.

**With no [installation owner](#the-installation-owner)**, `run_sync_book` still derives every book's catalogue half but files no reader's half — the owner's list row is whose progress it derives — and counts each book it could not. The run still succeeds, but `owner_missing` carries the count, the message gains `no installation owner: N row(s) skipped (book list rows).`, and the Sync step's row carries the same line in `details_json` under `no_installation_owner`. Rules behind each step are in [business-rules.md](business-rules.md).

---

## 7. Cover-image maintenance

All in `calculation.py`; storage helpers come from `app/services/integrations/image_manager.py` (`cover_image_exists`, `list_all_cover_images`, `delete_cover_image`). "Storage" means the local filesystem: every image is a file at `static/covers/{owner_type}/{system_id}.jpg`, and every column holds that whole `{owner_type}/{system_id}.jpg` key. The helpers take the owner type alongside the id. None of these write a `DataControlLog` row.

| Function | Route | What it does | Response keys |
|---|---|---|---|
| `bulk_check_cover_image(db, entry_type)` | `GET /calculate/check-cover-image` | Lists entries whose `cover_image_file` is set but whose file is missing in storage. With `entry_type` only Anime rows with that `airing_type` are checked; without it all twelve types are. Also embeds `bulk_check_unused_cover_images`: keys in storage referenced by no row, split into `should_use` (the key names an existing row) and `orphaned` (no row owns it). That scan walks every table that owns an image, `COVER_OWNER_TABLES` — the twelve media types plus staff, character, publisher and studio, and casting override photos. Leaving a table out of it reported all of its images as orphaned, and the delete action below then deleted them. | `total_checked`, `missing_count`, `missing[]` (`system_id`, `name`, `entry_type`), `entry_type`, `should_use[]`, `should_use_count`, `orphaned[]`, `orphaned_count` |
| `bulk_set_cover_image_fields(db)` | `POST /calculate/set-cover-image-fields` | For every entry (all twelve types) with `cover_image_file` null whose file exists in storage, sets `cover_image_file = "{owner_type}/{system_id}.jpg"`. Covers only: the four entity tables in `COVER_OWNER_TABLES` keep their image in `photo_file` / `logo_file` and are skipped. | `updated_count` |
| `bulk_delete_orphaned_cover_images(db)` | `DELETE /calculate/delete-orphaned-covers` | Deletes every `orphaned` key from the check above, splitting the key back into owner type and id. **Blind spot:** `list_all_cover_images` only walks the owner folders, so an image left at the `static/covers/` root belongs to no owner and this action cannot see it. `scripts/migrate_cover_layout.py --prune-orphans --apply` sweeps both kinds. | `deleted_count` |
| `bulk_download_missing_covers(db, system_ids)` | `POST /calculate/download-missing-covers` | For entries with `cover_image_file` set but the file missing (optionally limited to `system_ids`), clears the field and re-runs the type's autofill so the cover is downloaded again (`force_replace_ratings=False` for MAL types). Skipped: Anime whose `airing_type` is not in `ALLOWED_AIRING_TYPES`, Book without `mal_link`, Comic without `comicvine_id`, Game with neither `igdb_id` nor `steam_appid`, H-Game with no DLsite product id, `steam_appid` or `igdb_id`, H-Comic with neither a `mal_id` nor an `ehentai_link` that parses to a gallery, Hentai with neither a `mal_id` nor (while AniDB is enabled) an `anidb_id`, and any entry whose cover attachment points at an **uploaded** `image` row (`uploaded_by` set) — re-fetching over an upload would destroy the only reference to a file no API can supply, so it is counted separately instead. Game takes its cover in the fill's order: `autofill_game_from_igdb`, then `autofill_cover_from_steam` and `autofill_cover_from_steam_header` while the cover is still empty. H-Game takes its covers in the fill's order: `autofill_h_game_from_dlsite`, `autofill_cover_from_steam`, `autofill_game_cover_from_igdb`, `autofill_cover_from_steam_header`, each writing only while the cover is still empty. H-Comic does the same with `autofill_h_comic_from_mal` then `autofill_h_comic_from_ehentai`; the E-Hentai call can also write an absent illustrator credit, as the DLsite call can an h-game's studio. Hentai likewise takes `autofill_hentai_from_mal`, then `autofill_hentai_from_anidb`. The anime, anime movie, manga and book MAL autofills run with the session here too, so they can also credit an empty studio or author role. One commit at the end. | `{status, message, skipped_uploads}`: `message` is `"Downloaded X of Y missing cover images."` plus `"N skipped (no external source on the entry)."` and/or `"N skipped (uploaded image, not re-fetchable)."` when either applies |

---

## 8. Clean (delete rows the sheet has forgotten)

`scan_orphans(db)` and `apply_clean(db, items)` in
`app/services/pipelines/clean.py`. Routes: `GET /api/data-control/clean/scan`
and `POST /api/data-control/clean/apply`.

### 8.1 The problem it exists for

**Pull only ever inserts and updates.** `execute_pull_specific` upserts each
sheet row and nothing in `pull.py` deletes, so a local row the sheet no longer
mentions survives every Pull All, forever. That is the normal consequence of
the two-machine workflow: delete an entry on **home**, Backup, then
`git pull` + Pull All on **company**, and the entry is still there and no
future Pull will remove it. Deletions do not propagate. Clean is what makes
them propagate, under review.

### 8.2 Scope — fifteen tabs

`Collection`, `Franchise`, `Series`, `Media`, and the twelve detail tabs
(`Anime`, `Anime Movie`, `Movies`, `TV Shows`, `Cartoons`, `Manga`, `Book`,
`Comic`, `Game`, `H-Comic`, `H-Game`, `Hentai`).

Everything else in `SHEET_TABS` is deliberately out of scope. The vocabulary
and entity tabs (`System Options`, `Person`, `Studio`, `Publisher`,
`Character`) are excluded because deleting one of those rows does not remove a
row the operator reviewed — it silently rewrites every entry citing it through
`ON DELETE CASCADE` on `media_credit` and `media_tag`. An unused option is
clutter; an orphaned entry is divergence, and only the second is a correctness
problem. The authorization tabs are excluded because the sheet is an ordinary
Google Sheet anyone with access can edit, and a delete path into `Users` would
let a sheet edit remove an account. The per-user tabs are excluded because
those rows belong to somebody.

### 8.3 The two refusals

Both abort the **entire run**, not the current tab:

| Condition | Why |
|---|---|
| `SheetsUnavailableError` on any in-scope tab | A partial read is indistinguishable from "everything the unread tabs cover is orphaned". |
| An in-scope tab with fewer than 2 rows | An empty tab means "delete this entire table". `bulk_overwrite_sheet` already refuses to *write* one, so reading one back means the sheet is wrong, not the database. |

Pull's policy for both is to continue and report. That is right for an upsert
and catastrophic for a delete, and it is the single most important difference
between the two pipelines.

### 8.4 What makes a row a candidate

A row is a candidate only when the sheet knows it by **none** of its
identities. Any single hit spares it.

| Group | Identities, all must miss |
|---|---|
| Entries (found on `Media`) | `system_id`; `(media_type, public_id)`; `display_name` |
| Tiers | `system_id`; `public_id`; `<prefix>_name_en`; `<prefix>_name_cn` |

The arms are **not** equally strong and the code says so. `(media_type,
public_id)` is load-bearing: Backup writes `public_id` on every entity tab and
Pull restores it unchanged, which is what keeps the two machines agreeing on
the ids in URLs. `display_name` is weak and *not* independent — it is
denormalized from the detail tables' `*_name_*` columns — so a rename kills
exactly that one arm.

**This rule was originally copied from `pull.py`'s id-less matching and that
would have destroyed data.** An entry renamed on the other machine misses on
`system_id` and on both names, so a names-only rule reads it as orphaned and
cascades away its credits, sources, notes and every user's list rows. In
`pull.py` the same failed match is harmless — the row simply inserts. **Upsert
forgives a bad match; delete does not.** Whenever an identity rule moves from a
read or upsert path to one that deletes, re-derive it from what actually
round-trips between the two databases.

### 8.5 Entries are found on `Media`, deleted on `Media`

Backup writes both the `media` row and its detail row, so an entry deleted
elsewhere vanishes from both; scanning `Media` alone is sufficient and better,
because `Media` carries the portable pair while the twelve detail tabs carry twelve
irregular name prefixes (`tv_name_en`, not `tv_show_name_en`).

Deletion targets `media.system_id` because the FK runs
`detail.system_id → media.system_id ON DELETE CASCADE`. Deleting the detail row
alone would leave an orphaned `media` row — a fresh orphan made by the orphan
cleaner.

A detail row with **no** `media` parent is reported as an **anomaly**, never as
a candidate: the FK should make it impossible, and Clean is not the right tool
for a corruption it did not cause.

### 8.6 Blast radius — deleted vs detached

Each candidate carries counts of its collateral, computed before anything is
deleted, split by what the database actually does:

| Group | Rows | On delete |
|---|---|---|
| `deleted` | `media_credit`, `media_tag`, `media_source`, `media_content_label`, `note`, `meme`, `needs_work`, `user_media_list` | `CASCADE` |
| `detached` | `quote` | `SET NULL` |

**A quote survives its entry.** `quote.media_id` is nullable by design — "a
quote may belong to no entry, either because it was written that way or because
its entry was later deleted". Reporting it as deleted would be false, and the
review screen is the one place where that precision is the entire point.

A tier candidate carries a `children` count instead: `collection_id`,
`franchise_id` and `series_id` are all `SET NULL`, so children survive their
deleted parent orphaned-but-alive.

### 8.7 Apply re-scans

`apply_clean` re-runs the scan and deletes an id only if it is **still** a
candidate; the rest come back in `skipped` with a reason. This is not redundant
with the scan the operator looked at: a stale review page produces a perfectly
successful delete of rows that stopped being orphans in the meantime. The
question is never "did the delete run" but "is what got deleted still the set
that was reviewed". Re-scanning makes the deleted set a subset of the reviewed
set by construction, and makes a Sheets outage a no-op rather than a
catastrophe.

Tiers delete child-first (`Media`, `Series`, `Franchise`, `Collection`).

### 8.8 Logging

One `deleted_record` row per deleted entry via `log_deleted_record`, staged in
the same transaction as the delete so they land or roll back together; then one
`data_control_logs` row — `Clean` / `Clean Orphans` / `Manual` — with
`rows_deleted` and a per-tab `details_json`. `scan` writes nothing; it is
read-only, like `check/duplicates`.

### 8.9 The review screen

`frontend/src/pages/admin/CleanOrphans.jsx`, reachable from Data Control and
from the nav. Nothing is selected on load. Select-all skips rows created since
the last **successful** Backup — those are marked and must be ticked by hand,
because a row made ten minutes ago is indistinguishable from an orphan here.
With no successful Backup ever, every row counts as new and select-all selects
nothing.

There is deliberately **no freshness gate**: in the workflow that creates the
garbage the sheet is *ahead* of the database, so "back up first" would rewrite
the garbage into the sheet and destroy the evidence.

---

## 9. Check duplicates / remarks / music / single-entry groups

| Route | Function | Returns |
|---|---|---|
| `GET /check/duplicates` | `find_all_duplicates(db)` (`app/services/domain/duplicates.py`) | one key per check: `franchise`, `series`, `anime`, `anime_movie`, `cartoon`, `movie`, `tv_show`, `manga`, `book`, `comic`, `game`, `h_comic`, `h_game`, `hentai`, `system_options`, `entities` — each a list of duplicate groups (h-comic's key: same franchise, series, `region` and `series_number` plus a shared name; h-game's: same franchise, series, `game_type` and `series_number` plus a shared name; hentai's: same franchise, series and `series_number` plus a shared name) (lists of dicts). Matching rules are in [business-rules.md](business-rules.md). |
| `GET /check/remarks` | `find_all_remarks(db, viewer.user_id)` (`app/services/domain/remarks.py`) | every entry holding a non-empty catalogue `remark` note, whoever wrote it, one key per media type (`anime`, `anime_movie`, `movie`, `tv_show`, `cartoon`, `manga`, `book`, `comic`, `game`, `h_comic`, `hentai`, `h_game`), newest `updated_at` first, one row per entry, each with `system_id`, `public_id`, its name columns, the caller's status (`attach_list_fields`, so an unlisted entry reads its type's default) and `remarks`, the entry's remark texts in the notes page's order. |
| `GET /check/music` | `find_flagged_music(db, viewer)` (`app/services/domain/music_review.py`) | a list, one row per anime with a song list (`music_status` row) or a song (`op` / `ed` / `insert_songs` / `ost` row) that the **caller's own** note mark has on `Need`, `Pending` or `No Full Version` (`FLAGGED_MUSIC_STATUSES`), by display name: `system_id`, `public_id`, `anime_name_cn`, `anime_name_en`, `display_name`, `lists` (`[{kind, status}]`, flagged lists only, in song-list order) and `songs` (`[{section, title, status, locator}]`, flagged songs only, in song-list order then notes-page order). `Not Done` flags nothing: every list starts there. Per caller: the rows are catalogue, the statuses each account's own, so another account's statuses list nothing, and a caller without the `music_status` feature is listed nothing (`MusicReviewRow`, `app/schemas/review.py`). |

| `GET /check/alone-groups` | `find_alone_groups(db)` (`app/services/domain/alone_groups.py`) | `{franchise: [...], series: [...]}`: every franchise and series with exactly one `media` row pointing at it (`media.franchise_id`, `media.series_id`, all twelve types), less those whose `alone_reviewed_media_id` is that row's id, by display name. Each: `system_id`, `public_id`, `display_name`, `entry: {system_id, media_type, public_id, display_name}` (`AloneGroupsReport`, `app/schemas/review.py`). |
| `POST /check/alone-groups/{kind}/{system_id}/reviewed` | `mark_alone_group_reviewed(db, kind, system_id)` | sets `alone_reviewed_media_id` to the group's current lone entry. 409 when the group does not hold exactly one entry. |

None of them writes a log row; the reviewed action writes the one column.

---

## 10. The audit log (`DataControlLog`)

`log_data_control(db, action_main, action_specific, action_type, status, rows_added=0, rows_updated=0, rows_deleted=0, error_message=None, details_json=None, parent_id=None, rows_failed=0, started_at=None)` inserts one row into `data_control_logs`, commits on its own and returns the row's id (None when it could not be written); a failure to log is itself only logged, never raised. A batch run writes its own row last, once its outcome is known, so its operations log first and are linked afterwards: `log_run(db, child_ids, ...)` writes the run's row and `adopt_logs` points each id in `child_ids` at it. `run_all` (Fill All, Replace All) collects the ids through `run_fill` / `run_replace`'s `log_ids` and `execute_backup`'s; `execute_pull_all` through `execute_pull_specific`'s; `run_calculate_all` through its own steps. `outcome_status(processed, failed)` is the status of an operation that ran to its end: `Success`, `Partial` or `Failed`.

| Column | Values used |
|---|---|
| `action_main` | `Fill`, `Replace`, `Pull`, `Backup`, `Calculate` |
| `action_specific` | `Fill {label}`, `Fill All`, `Replace {label}`, `Replace All`, `Replace for single {label} entry`, `Pull {tab_name}`, `Pull All`, `Backup`, `Calculate All`, `Post-processing`, `Seed Sequel Relations`, `Sync`, `Check Cover Images`, `Sync Cast`, `Sync Display Names`, `Remove Uncast Characters`, `Zero Free Games' List Price` |
| `type` | `Manual` (a button on the admin page) or `Auto` (Backup at the end of Fill/Replace All) |
| `status` | `Success`, `Partial`, `Aborted`, `Failed` |
| `rows_added` / `rows_updated` | Pull counts; Fill/Replace put the processed count in `rows_updated` |
| `rows_failed` | Fill/Replace: entries that failed; Fill All / Replace All: their sum |
| `error_message`, `details_json` | failure text; Pull All's per-tab summary, created entities and skipped tabs; Fill/Replace's `failed` names with their `reasons`, and any `warnings`; each Calculate All step's notes |
| `started_at` | when the operation began; the Details popup shows `timestamp - started_at` as its duration. Every pipeline row records it; the deletes and the smaller Calculate actions do not |
| `timestamp` | `get_taipei_now()`, when the row was written - the operation's end |

Status meanings:

- **Success** — the pipeline finished and no entry failed. A Comic budget stop is still Success.
- **Partial** — a Fill or Replace finished, and some of its entries failed while others did not; `rows_failed` counts them and `details_json` names them. A Fill All / Replace All whose operations lost entries is Partial too, and still ends in its Backup.
- **Aborted** — the SSE client disconnected (`request.is_disconnected()` raised `CancelledError`); the current entry is rolled back and the count so far is recorded. Only Fill / Replace / Fill All / Replace All can be Aborted.
- **Failed** — an exception escaped the pipeline, every entry a Fill or Replace tried failed, or (for `*All`) a sub-pipeline reported an error.

Who logs:

| Action | Logs |
|---|---|
| Fill / bulk Replace of one type from its own button | one row (`log_action=True`) |
| Fill All / Replace All | one row for the run, plus one per type and the Auto `Backup` it ends in, each under the run's row |
| single Replace | never (the route passes `log_action=False`) |
| Pull of one tab | one row |
| Pull All | one `Pull All` row **plus** one row per tab (tabs run with `log_action=True`) |
| Calculate All | one row for the run, plus one per step under it |
| Backup, Sync Cast, Sync Display Names | one row |
| Remove Uncast Characters, Zero Free Games' List Price | one row; `rows_deleted` / `rows_updated` is how many it changed |
| cover maintenance, checks | nothing |

---

## 11. SSE event shapes

Fill, bulk Replace, Fill All and Replace All stream `text/event-stream`; every event is one line `data: {json}\n\n` built by `_sse(**payload)` in `runner.py`. Backup and Pull stream the same framing through `_relay` in `data_control.py`, with `: keepalive` comments between events; their `processing` events carry the tab name as `current_entry`, and their last event is described in sections 1 and 3.

| `status` | Fields | When |
|---|---|---|
| `processing` | `current_entry`, `processed`, `total` | before each entry (`current_entry` = `display_name` or `"Unknown {label}"`), before post-processing (`"Running post-processing..."`, `total`/`total`), before each after-step (its message), and `"Synchronizing to Google Sheets..."` (1/1) in `*All` |
| `success` | `message`, `total`, `processed` | the pipeline finished; Fill's message may carry the budget note |
| `info` | `message`, `total: 0`, `processed: 0` | bulk Replace found nothing to replace |
| `error` | `message` (plus `total: 1`, `processed` for the `*All` summary) | the pipeline crashed, or a sub-pipeline under `*All` did |

`run_all` re-emits every sub-pipeline event unchanged and reads them itself to add up `processed` and collect `error` messages. Nothing is emitted on Abort — the client is gone.

---

## 12. Route table — `/api/data-control`

All routes require `manage.pipelines`, declared on the router; the access mode is not consulted. `{key}` is a pipeline key: the hyphenated media types `anime`, `anime-movie`, `movie`, `tv-show`, `cartoon`, `manga`, `book`, `comic`, `game`, `h-comic`, `h-game`, `hentai`, plus `studio`, `person-mal`, `person-tmdb` and `character` (Fill only). Literal routes are declared before parameterised ones so `/fill/all` and `/pull` are never captured by a sibling.

| Method | Path | Params / body | Response | Does |
|---|---|---|---|---|
| POST | `/fill/all` | — | SSE | Fill All (eleven media types plus studio, person-mal, person-tmdb and character; no comic) then Auto Backup |
| POST | `/replace/all` | — | SSE | Replace All (eleven types; no comic) then Auto Backup |
| POST | `/fill/{key}` | — | SSE | Fill one type (all sixteen keys, studio, person-mal, person-tmdb and character included) |
| POST | `/replace/{key}` | — | SSE | bulk Replace one type; **not registered for `comic`** (`replace_select is None`) or `studio` / `person-mal` / `person-tmdb` / `character` (`fill_only`) — `game` (IGDB, then Steam) and `h-game` (DLsite, IGDB, Steam) are registered |
| POST | `/replace/{key}/{entry_id}` | path `entry_id` = `system_id` | 200 JSON `{"status": "success", "message"}`, or `{"status": "warning", "message", "warnings"}` when a source failed or warned (comic's spent Comic Vine budget among them) and the entry is saved with what the others wrote; 404 when the entry is missing, 500 when the replace raised | single Replace (the twelve media keys; **not registered for `studio`, `person-mal`, `person-tmdb` or `character`**) |
| POST | `/backup` | — | SSE (`processing` per tab, then `success` / `error`; keepalive comments); **409** while another Backup or a Pull runs | Backup every tab; finishes even if the client disconnects |
| POST | `/pull` | — | SSE (`processing` per tab, then Pull All's result `{"status": "success", "details": {tab: processed}, ...}`, or `{"status": "error", "message"}` when any tab was unreadable or failed; keepalive comments); **409** while another Pull or a Backup runs | Pull All; finishes even if the client disconnects |
| POST | `/pull/manga`, `/pull/book`, `/pull/comic`, `/pull/cartoon` | — | SSE (one `processing`, then the tab's result `{"status", "processed", "rows_added", "rows_updated"}`, `skipped` or `error`); **409** as `/pull` | shortcut to the `Manga`, `Book`, `Comic`, `Cartoons` tabs (registered from `MEDIA_TYPE_FOR_TAB` for those four media types only) |
| POST | `/pull/{tab_name}` | path = exact tab name from section 2, URL-encoded (`/pull/Anime`, `/pull/Anime%20Movie`, `/pull/TV%20Shows`) | same as above; 400 `Unknown tab: ...` before the stream for anything else | Pull one tab |
| GET | `/clean/scan` | — | JSON `{tabs, totals, last_backup_at, anomalies}`; **503** when the sheet is unreadable or a tab is empty | find rows the sheet no longer mentions; read-only, logs nothing |
| POST | `/clean/apply` | body `{"items": [{"tab", "system_id"}]}` | JSON `{deleted, per_tab, skipped}`; **503** as above, and nothing is deleted | re-scan, then delete only the named ids that are still orphans |
| POST | `/calculate/all` | — | JSON `{"status", "message"}`; 500 on failure | Calculate All |
| POST | `/calculate/sync-cast` | — | `{"status", "message", "counts"}`, `counts` keyed `character_role`, `character_remark`, `character_photo`, `identity_remark`, `identity_photo`, `cast_role`, `cast_seiyuu` (`character_remark` / `identity_remark` count originals whose empty Remark list took its first row; no `cast_remark`: a cast row's remark is never filled); logged `Calculate` / `Sync Cast` | Calculate All's `run_sync_cast` step on its own |
| POST | `/calculate/sync-display-names` | — | `{"status", "message", "counts"}`, `counts` keyed `character`, `identity`; logged `Calculate` / `Sync Display Names` | Calculate All's `run_sync_character_display_names` step on its own |
| GET | `/calculate/check-cover-image` | query `entry_type` (optional, an Anime `airing_type`) | JSON, see section 7 | cover check |
| DELETE | `/calculate/delete-orphaned-covers` | — | `{"status", "deleted_count"}` | delete orphaned cover files |
| POST | `/calculate/set-cover-image-fields` | — | `{"status", "updated_count"}` | link existing files to rows |
| POST | `/calculate/download-missing-covers` | body `{"system_ids": [..]}` (optional; default all) | `{"status", "message"}` | re-download missing covers |
| GET | `/check/uncast-characters` | — | `{"status", "count", "characters"}` | list characters with no casting; read-only, logs nothing |
| POST | `/calculate/remove-uncast-characters` | body `{"system_ids": [..]}` (required) | `{"status", "message", "removed_count", "skipped_count"}`; logged `Calculate` / `Remove Uncast Characters` | delete the named characters that are still uncast, with their identities and images ([credits-and-tags.md](systems/credits-and-tags.md#mal-a-characters-link-and-a-cast-import)) |
| GET | `/check/free-games-with-list-price` | — | `{"status", "count", "entries"}` | list the games and h-games the caller holds a Free copy of whose list price is not 0 in all three regions; read-only, logs nothing (`find_free_games_with_list_price`, `app/services/domain/game_price_checks.py`) |
| POST | `/calculate/zero-free-games-list-price` | body `{"system_ids": [..]}` (required) | `{"status", "message", "updated_count", "skipped_count"}`; logged `Calculate` / `Zero Free Games' List Price` | set the three `price_original_*` to 0 on the named entries that still qualify (`zero_free_games_list_price`) |
| GET | `/check/bought-copies-without-list-price` | — | `{"status", "count", "copies"}` | list the caller's Bought copies whose game has no list price in any region; read-only, logs nothing (`find_bought_copies_without_list_price`) |
| GET | `/check/duplicates` | — | JSON, see section 9 | duplicate report |
| GET | `/check/remarks` | — | JSON, see section 9 | remark report |
| GET | `/check/music` | — | JSON, see section 9 | anime with music waiting |
| GET | `/check/alone-groups` | — | JSON, see section 9 | single-entry franchises and series |
| POST | `/check/alone-groups/{kind}/{system_id}/reviewed` | path `kind` = `franchise` or `series` | `{system_id, alone_reviewed_media_id}`; 404 unknown group, 409 when it no longer holds exactly one entry, 422 any other kind | mark the group's lone entry reviewed |

Fill / Replace / Pull routes for media types are generated from `PIPELINES` and `MEDIA_TYPE_FOR_TAB` at import time; adding a type to those registries adds its routes. The generic listing in [api.md](api.md) covers the same paths in the context of every router.
