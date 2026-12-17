# Google Sheets

Last verified: 2026-12-16

Sheets is the backup target and restore source. The client, `app/services/integrations/sheets.py`, contains no database logic — it only moves matrices in and out of tabs. How data crosses between the two machines on it is [switching-environments.md](../switching-environments.md).

| Item | Value |
|---|---|
| Library | `gspread` (pinned `6.2.1` in `requirements.txt`) with `google-auth`. Scopes: `spreadsheets` and `drive`. |
| Credentials | `settings.google_credentials_json` (a JSON string) → `Credentials.from_service_account_info`; if unset, `Credentials.from_service_account_file("credentials.json")`. **The two branches are split by environment and neither is tested** — see below. |
| Spreadsheet | opened by key: writes from `settings.google_sheet_id`; reads (`get_google_sheet_tab(..., for_read=True)`, which is what `get_all_raw_rows` asks for) from `settings.google_pull_sheet_id` when it is set, else the same `google_sheet_id`. Neither set → `ValueError`. |
| Tabs | `get_google_sheet_tab(tab_name)` creates a missing tab with `rows=1000, cols=50` - except in the pull sheet, which is never written: a tab missing there raises `SheetsUnavailableError`, so Pull reports it rather than reading the table as empty. |
| Read | `get_all_raw_rows(tab_name)` → `worksheet.get_all_values()`. `[]` means an empty tab; an unreadable tab raises `SheetsUnavailableError` so Pull cannot mistake an outage for "no data". |
| Write | `bulk_overwrite_sheet(tab_name, matrix)` - write first, trim after, with two refusals; see [Backup](google-sheets/backup.md#backup), step 4. |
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

## Pages

| Page | Holds |
|---|---|
| [Google Sheets: Backup](google-sheets/backup.md) | what a Backup writes and refuses |
| [Google Sheets: the tab list](google-sheets/tabs.md) | every tab in order, renamed columns, accounts |
| [Google Sheets: personal and note tabs](google-sheets/tabs-personal.md) | list rows, ratings, favourites, notes, needs work, resources |
| [Google Sheets: vocabulary, entry and entity tabs](google-sheets/tabs-catalogue.md) | options, sources, games, people, castings, labels |
| [Google Sheets: Pull](google-sheets/pull.md) | Pull, Pull All, an area |
| [Google Sheets: pulling one tab](google-sheets/pull-one-tab.md) | `execute_pull_specific`, step by step |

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
([An area](google-sheets/pull.md#an-area--execute_pull_area)).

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
row `Partial` ([Pull All](google-sheets/pull.md#pull-all--execute_pull_all)). Calculate derives no
reader's half without an owner and says so the same way
([6](../data-actions/calculate.md#6-calculate-all)).
