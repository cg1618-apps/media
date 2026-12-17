# Backup

Last verified: 2026-12-16

Steps: [D6](../../business-logic/D6-google-sheet.md#backup-database--google-sheet).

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
([Pull](pull.md#pull-restore-from-google-sheets)). The tab is not in `SHEET_TABS`:
Pull never restores it and Backup never deletes it.

**The manual route streams, and the Backup outlives it.** Production sits behind a Cloudflare Tunnel, which answers 524 to a request that sends nothing for about 100 seconds, and a full Backup (68 tabs at a few seconds each, longer through a Sheets 429 pause) takes longer than that. So `POST /backup` claims the lock, starts the Backup on a thread with its own session, and relays its progress as SSE: one `processing` event per tab (`current_entry` = tab name, `processed` / `total`), then `success`, `warning` or `error`, with a `: keepalive` comment every 15 seconds (`STREAM_KEEPALIVE_SECONDS`) while a tab is slow. The relay is `_relay` in `data_control.py`, which Pull uses too. The thread never waits on its listener: a reloaded page or a dropped connection stops the events, not the Backup, which finishes and writes its log row anyway — a sheet with some tabs new and some old is a worse restore point than either. The thread carries the request's context, so its log lines keep the starting request's `request_id`.

Steps, for each tab in `SHEET_TABS` order ([the tab list](tabs.md#the-tab-list)):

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
([R3](../../business-logic/R03-data-completeness.md#does-not-exist-mark)).

**The Not needed note-section marks travel the same way, on the Game and
H-Game tabs.** `games` and `h_game` each have a `note_section_marks` column: a
game's marks are one cell holding `{"lore": "not_needed"}`, and a game with
none has a blank cell. Pull reads it back through
`_note_section_marks_from_sheet` (`app/utils/formatter.py`) in those two tabs'
parsers, keeping the `"not_needed"` pairs; a blank or malformed cell restores
as no marks. Pull writes them verbatim, whether or not the marked section holds
rows - that is the Control Center's check to find
([systems/notes/groups.md](../../systems/notes/groups.md#not-needed-sections)).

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
