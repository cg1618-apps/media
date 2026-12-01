# Google Sheets

Last verified: 2026-11-26

Sheets is the backup target and restore source. `sheets.py` contains no database logic — it only moves matrices in and out of tabs.

| Item | Value |
|---|---|
| Library | `gspread` (pinned `6.2.1` in `requirements.txt`) with `google-auth`. Scopes: `spreadsheets` and `drive`. |
| Credentials | `settings.google_credentials_json` (a JSON string) → `Credentials.from_service_account_info`; if unset, `Credentials.from_service_account_file("credentials.json")`. **The two branches are split by environment and neither is tested** — see below. |
| Spreadsheet | opened by key: writes from `settings.google_sheet_id`; reads (`get_google_sheet_tab(..., for_read=True)`, which is what `get_all_raw_rows` asks for) from `settings.google_pull_sheet_id` when it is set, else the same `google_sheet_id`. Neither set → `ValueError`. |
| Tabs | `get_google_sheet_tab(tab_name)` creates a missing tab with `rows=1000, cols=50` - except in the pull sheet, which is never written: a tab missing there raises `SheetsUnavailableError`, so Pull reports it rather than reading the table as empty. |
| Read | `get_all_raw_rows(tab_name)` → `worksheet.get_all_values()`. `[]` means an empty tab; an unreadable tab raises `SheetsUnavailableError` so Pull cannot mistake an outage for "no data". |
| Write | `bulk_overwrite_sheet(tab_name, matrix)` refuses an empty matrix, writes the new data at `A1` **first**, then `batch_clear`s the leftover rows/columns beyond it — a failed write leaves the previous backup intact. |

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

What goes in which tab, the tab order, and the credit/tag columns are described in [data-actions.md](../data-actions.md).
