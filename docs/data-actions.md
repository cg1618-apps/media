# Data actions (admin Data Control)

Last verified: 2026-12-12

## Pages

| Page | Holds |
|---|---|
| [Fill](data-actions/fill.md) | what Fill does per type |
| [Fill: per source and entity](data-actions/fill-sources.md) | games, gated types, Comic Vine, entities, Fill All |
| [Replace](data-actions/replace.md) | bulk and single |
| [Calculate All and the checks](data-actions/calculate.md) | the steps, when it runs, Calculate & Review, the read-only checks |
| [Clean](data-actions/clean.md) | deleting rows the sheet has forgotten |

## What this is for

What each action does, as rules and steps, is [D2](business-logic/D2-will-create-reviewable-results.md) to [D7](business-logic/D7-running-and-logging.md); this page is the code behind it: functions, locks, log rows, SSE events and routes. Tables are [data-model.md](data-model.md); the external services are [external-sources/README.md](external-sources/README.md).

Code map:

| File | Owns |
|---|---|
| `app/routers/data_control.py` | every `/api/data-control/...` route |
| `app/services/pipelines/runner.py` | the one Fill / Replace loop (`run_fill`, `run_replace`, `run_replace_single`, `run_all`) and the SSE messages |
| `app/services/pipelines/specs.py` | `PIPELINES` — what varies per media type (`PipelineSpec`) |
| `app/services/pipelines/fill.py`, `replace.py` | named entry points (`execute_fill_anime`, `execute_replace_single_movie`, ...) bound to a spec |
| `app/services/pipelines/tabs.py` | `SHEET_TABS` — the one registry of sheet tabs, in restore order |
| `app/services/pipelines/worker.py` | the advisory locks Backup, Pull and the pipeline lock hold (`claim`, `claim_pipeline`, `refuse_while_sheet_busy`, every lock key) and the worker thread they run on (`start_worker`) |
| `app/services/pipelines/auto_calculate.py` | `run_auto_calculate` — Calculate All started by a Fill, Replace or Pull, logged `Auto` |
| `app/services/pipelines/backup.py` | `execute_backup`, `start_backup` |
| `app/services/pipelines/marker.py` | the Backup Info marker: its format and Pull's check of it |
| `app/services/pipelines/areas.py` | the areas an area Pull restores, and how each filters its child tabs |
| `app/services/pipelines/clean.py` | `scan_orphans`, `count_orphans`, `apply_clean` — the diff against the sheet, its list-only count, and the reviewed delete |
| `app/services/pipelines/pull.py` | `execute_pull_specific`, `execute_pull_all`, `execute_pull_area`, `start_pull` |
| `app/services/calculation.py` | `run_calculate_all` and the cover-image bulk actions |
| `app/utils/data_control_utils.py` | `log_data_control` (the audit row) and `log_deleted_record` |

All routes need **one** gate, declared on the router: `Depends(require_manage_pipelines)` — may this account run pipelines. The session's access mode is not consulted, so `admin` and `super` run pipelines from whatever mode they are in. Router level rather than per handler, because most of these routes are registered in a loop over `PIPELINES` and a per-handler gate would miss them silently.

---

## Which runs refuse which

Rules: [D7](business-logic/D7-running-and-logging.md#which-runs-are-refused-while-another-runs).

Every refusal is a **409** before the run starts: nothing is written and no log row is added. The page shows it as a yellow toast.

| Started | Refused while running | Lock |
|---|---|---|
| Backup (manual Push All Data, and the nightly job) | Backup, Pull, Fill, Replace or Calculate | `BACKUP_LOCK_KEY`; see [google-sheets.md](external-sources/google-sheets.md) |
| Pull (all, or an area) | Pull, Backup, Fill, Replace or Calculate | `PULL_LOCK_KEY` |
| Fill or bulk Replace of one type, Fill All, Replace All, Calculate All, Calculate & Review | Fill, Replace or Calculate, Pull, Backup | `PIPELINE_LOCK_KEY` (`claim_pipeline`) |
| Clean Orphans' delete (`/clean/apply`) | Pull, Backup | none held: `refuse_while_sheet_busy` only looks |

- Each lock is a PostgreSQL session-level advisory lock on a connection of its own, so it holds across every tab, account and process - the nightly Backup job included - and PostgreSQL drops it with the connection if the process dies.
- A run takes its own lock first and then looks at the ones it may not overlap, so of two started at the same moment each may see the other and both are refused; neither proceeds unchecked.
- A run started by another is part of it and is not refused by that run's lock. The Backup ending Fill All / Replace All takes the Backup lock, but not the pipeline lock's refusal (`execute_backup(..., part_of_run=True)`); the Calculate All after a Fill, Replace or Pull takes no lock at all (section 6).
- Refused by a Fill, Replace or Calculate, a Backup says "A fill, replace or calculation is running. Back up once it has finished." and a Pull "… Pull once it has finished." The nightly job's refusal fails that night's run with the same message, and nothing is written.
- `pipeline_run()` in `data_control.py` holds the pipeline lock for a request that runs to its end inside it (Calculate All, Calculate & Review); a streamed Fill or Replace holds it in a `StreamLock` (`runner.py`) released when the stream ends - or handed to the Calculate All it starts.
- A single-entry Replace (Autofill, Save & Replace, the Add save) takes no lock.

---

## 1–3. Backup and Pull

Backup, the sheet tab registry and Pull - what each writes and reads, the
Backup Info marker, the restore order, the area Pull and every report and
log row - are [external-sources/google-sheets.md](external-sources/google-sheets.md).

---

## 7. Cover-image maintenance

All in `calculation.py`; storage helpers come from `app/services/integrations/image_manager.py` (`cover_image_exists`, `list_all_cover_images`, `delete_cover_image`). "Storage" means the local filesystem: every image is a file at `static/covers/{owner_type}/{system_id}.jpg`, and every column holds that whole `{owner_type}/{system_id}.jpg` key. The helpers take the owner type alongside the id. Each of the four routes writes one `DataControlLog` row, `Calculate` / `Manual`: `Check Cover Images` (Details: `total_checked`, `missing_count`, `should_use_count`, `orphaned_count`), `Set Cover Image Fields` (`rows_updated`), `Delete Orphaned Covers` (`rows_deleted`) and `Download Missing Covers` (`rows_updated` the covers downloaded, `rows_failed` the media entries that failed, status from `outcome_status`; Details: `total`, `skipped_uploads`, `skipped_no_source`, `failed` names). An exception rolls the session back, writes the row `Failed` with `error_message`, and is raised on.

| Function | Route | What it does | Response keys |
|---|---|---|---|
| `bulk_check_cover_image(db, entry_type, viewer)` | `GET /calculate/check-cover-image` | Lists entries whose `cover_image_file` is set but whose file is missing in storage, each badged with `entry_type`: an anime's `airing_type`, any other media entry's type. With `entry_type` only Anime rows with that `airing_type` are checked; without it all twelve types are. A gated type `viewer` cannot see is left out of the missing list, of `should_use` and of `total_checked`; an orphaned file has no record and is always listed. Also embeds `bulk_check_unused_cover_images`: keys in storage referenced by nothing, split into `should_use` (the key names an existing row) and `orphaned` (no row owns it). A key counts as referenced when any image column names it (`image_usage.FILE_COLUMNS`: `media`, the four entity tables, character identity, book unit, quote, meme and cast photos) or an attached `image` row does, in either spelling (`<owner_type>/<stem>.jpg` or `covers/<owner_type>/<stem>.jpg`). A table left out of it would have all of its images reported as orphaned, and the delete action below would delete them. | `total_checked`, `missing_count`, `missing[]` (`system_id`, `name`, `entry_type`), `entry_type`, `should_use[]`, `should_use_count`, `orphaned[]`, `orphaned_count` |
| `bulk_set_cover_image_fields(db)` | `POST /calculate/set-cover-image-fields` | For every row in `COVER_OWNER_TABLES` - every media entry (all twelve types, through `media`), person, character, character identity, publisher and studio - whose image column (`cover_image_file`, `photo_file` or `logo_file`) is null or empty and whose file exists in storage, sets that column to `"{owner_type}/{system_id}.jpg"`. One commit at the end. | `updated_count` |
| `bulk_delete_orphaned_cover_images(db)` | `DELETE /calculate/delete-orphaned-covers` | Deletes every `orphaned` key from the check above that `image_usage.file_in_use` still says nothing names, splitting the key back into owner type and file name. **Blind spot:** `list_all_cover_images` only walks the owner folders, so an image left at the `static/covers/` root belongs to no owner and this action cannot see it. `scripts/migrate_cover_layout.py --prune-orphans --apply` sweeps both kinds. | `deleted_count` |
| `bulk_download_missing_covers(db, system_ids)` | `POST /calculate/download-missing-covers` | For entries with `cover_image_file` set but the file missing (optionally limited to `system_ids`), clears the field and **re-runs the type's Fill for that one media entry** (`fill_one` in `app/services/pipelines/runner.py`, the per-entry fetch Fill uses), so the cover comes from the type's Fill sources and any other blank field is filled too; a field marked Does not exist is never written, and a Book follows its Fill's routing (Tenrai with a MAL link, Open Library without). A used-up rate limit (the spec's `budget`) stops that type rather than waiting: its remaining media entries are listed in `skipped_rate_limit` and the log row is Partial. Skipped and counted before any fetch: a media entry with no id its Fill reads, per D2's table (`has_cover_source`, `app/services/domain/covers.py` - an anime also when its airing type is set and outside TV, Movie, ONA, OVA, Special), and any media entry whose cover attachment points at an **uploaded** `image` row (`uploaded_by` set) - re-fetching over an upload would destroy the only reference to a file no API can supply, so it is counted separately. Each media entry is committed as it is done; one whose Fill raises is rolled back on its own, and one whose Fill reports a source failure without landing a cover is not counted as downloaded - either is recorded in `failed` and the run goes on ([external-sources/cover-images.md](external-sources/cover-images.md#download-missing-covers)). | `status`, `message`, `downloaded`, `total`, `skipped_uploads`, `skipped_no_source`, `skipped_rate_limit[]` (names), `failed[]` (`system_id`, `name`, `entry_type`). `message` is `"Downloaded X of Y missing cover images."` plus `"N skipped (uploaded image, not re-fetchable)."`, `"N skipped (no source)."`, `"N skipped - the source's rate limit is used up (A, B). Run again later to finish."` and `"Failed: A, B."` when each applies |

---

## 10. The audit log (`DataControlLog`)

What the log shows: [D7](business-logic/D7-running-and-logging.md#data-control-log-run-history-on-the-control-center).

`log_data_control(db, action_main, action_specific, action_type, status, rows_added=0, rows_updated=0, rows_deleted=0, error_message=None, details_json=None, parent_id=None, rows_failed=0, started_at=None)` inserts one row into `data_control_logs`, commits on its own and returns the row's id (None when it could not be written); a failure to log is itself only logged, never raised. A batch run writes its own row last, once its outcome is known, so its operations log first and are linked afterwards: `log_run(db, child_ids, ...)` writes the run's row and `adopt_logs` points each id in `child_ids` at it. `run_all` (Fill All, Replace All) collects the ids through `run_fill` / `run_replace`'s `log_ids` and `execute_backup`'s; Pull All and an area Pull through `execute_pull_specific`'s; `run_calculate_all` through its own steps. `outcome_status(processed, failed)` is the status of an operation that ran to its end: `Success`, `Partial` or `Failed`.

| Column | Values used |
|---|---|
| `action_main` | `Fill`, `Replace`, `Pull`, `Backup`, `Calculate`, `Clean`, `Account` |
| `action_specific` | `Fill {label}`, `Fill All`, `Replace {label}`, `Replace All`, `Replace for single {label} entry`, `Pull {tab_name}`, `Pull All`, `Pull {area label}`, `Backup`, `Calculate All`, `Calculate & Review`, `Ids Read from Links`, `Post-processing`, `Seed Sequel Relations`, `Sync`, `Check Cover Images`, `Remove Uncast Characters`, `Remove Seasonal Rows No Anime Holds`, `Zero Free Games' List Price`, `Set Cover Image Fields`, `Delete Orphaned Covers`, `Download Missing Covers`, `Clean Orphans`, `Create Account`, `Edit Account`, `Delete Account`, `Approve Registration`, `Decline Registration` |
| `type` | `Manual` (a button on the admin page) or `Auto` (Backup at the end of Fill/Replace All, the nightly Backup, and the Calculate All after a Fill, Replace or Pull) |
| `status` | `Success`, `Partial`, `Aborted`, `Failed`, `Skipped` |
| `rows_added` / `rows_updated` | Pull counts; Fill/Replace put the processed count in `rows_updated` |
| `rows_failed` | Fill/Replace: entries that failed; Fill All / Replace All: their sum |
| `error_message`, `details_json` | failure text, or a Partial run's warnings; Backup's skipped and deleted tabs; a Pull's per-tab summary, warnings, unresolved references, ambiguous links, created entities and skipped tabs; Fill/Replace's `failed` names with their `reasons`, and any `warnings`; each Calculate All step's notes |
| `started_at` | when the operation began; the Details popup shows `timestamp - started_at` as its duration. Every pipeline row records it; the deletes and the smaller Calculate actions do not |
| `timestamp` | `get_taipei_now()`, when the row was written - the operation's end |

Status meanings:

- **Success** — the pipeline finished, no entry failed and no entry was skipped for a used-up rate limit.
- **Partial** — a Fill or Replace finished, and some of its entries failed while others did not, or a used-up rate limit (Comic Vine, the Steam storefront, OMDb) stopped it with entries left; `rows_failed` counts the failed ones and `details_json` names them, the skipped ones under `skipped_rate_limit`. A Fill All / Replace All whose operations lost entries is Partial too, and still ends in its Backup. A Backup that skipped a tab, a Pull that completed with warnings, and a Pull tab that skipped a row are Partial ([google-sheets.md](external-sources/google-sheets.md)).
- **Aborted** — the SSE client disconnected (`request.is_disconnected()` raised `CancelledError`); the current entry is rolled back and the count so far is recorded. Only Fill / Replace / Fill All / Replace All can be Aborted.
- **Skipped** — a Pull tab left out because it carries accounts or labels and the caller lacks `admin.authz`; `error_message` says so. It is one of the Pull run's operations.
- **Failed** — an exception escaped the pipeline, every entry a Fill or Replace tried failed, or (for `*All`) a sub-pipeline reported an error.

Who logs:

| Action | Logs |
|---|---|
| Fill / bulk Replace of one type from its own button | one row (`log_action=True`); the Calculate All after it logs a run of its own, `Auto` |
| Fill All / Replace All | one row for the run, plus one per type and the Auto `Backup` it ends in, each under the run's row; the Calculate All before the Backup logs a run of its own, `Auto` |
| single Replace | never (the route passes `log_action=False`) |
| Pull All | one `Pull All` row **plus** one row per tab (tabs run with `log_action=True`; a tab skipped for want of `admin.authz` is `Skipped`); the Calculate All after it logs a run of its own, `Auto` |
| Pull of an area | one `Pull {area label}` row **plus** one row per tab it pulled |
| Calculate All | one row for the run, plus one per step under it |
| Calculate & Review | one row for the run, the counts in its `details_json`, plus one per work step under it |
| Backup | one row |
| Remove Uncast Characters, Remove Seasonal Rows No Anime Holds, Zero Free Games' List Price | one row; `rows_deleted` / `rows_updated` is how many it changed |
| Cover maintenance (section 7) | one row each |
| Clean Orphans' delete | one `Clean` / `Clean Orphans` row (section 8.8); the scan logs nothing |
| An account change on `/users` or Pending Registrations (`app/routers/users.py`) | one `Account` row per change - create, edit (a `PATCH` that changes something, or new access modes), delete, approve, decline - `Manual`, `Success`, written after the change commits; `details_json` holds `account` (its username), `by` (the admin's) and, on an edit, `changed` (which settings, never a value). A refused change logs nothing |
| checks | nothing |

---

## 11. SSE event shapes

Fill, bulk Replace, Fill All and Replace All stream `text/event-stream`; every event is one line `data: {json}\n\n` built by `_sse(**payload)` in `runner.py`. Backup and Pull stream the same framing through `_relay` in `data_control.py`, with `: keepalive` comments between events; their `processing` events carry the tab name as `current_entry`, and their last event is described in [google-sheets.md](external-sources/google-sheets.md).

| `status` | Fields | When |
|---|---|---|
| `processing` | `current_entry`, `processed`, `total` | before each entry (`current_entry` = `display_name` or `"Unknown {label}"`), before post-processing (`"Running post-processing..."`, `total`/`total`), before each after-step (its message), and `"Calculating..."` then `"Synchronizing to Google Sheets..."` (1/1) in `*All` |
| `success` | `message`, `total`, `processed` | the pipeline finished; Fill's message may carry the budget note |
| `info` | `message`, `total: 0`, `processed: 0` | bulk Replace found nothing to replace |
| `calculating` | `message` | a Fill or bulk Replace of one type ended Success or Partial, and its Calculate All started |
| `calculated` | `message` (Calculate All's) | that Calculate All ended |
| `calculate_error` | `message` | that Calculate All failed; its rows say which step |
| `error` | `message` (plus `total: 1`, `processed` for the `*All` summary) | the pipeline crashed, or a sub-pipeline under `*All` did |

`run_all` re-emits every sub-pipeline event unchanged and reads them itself to add up `processed` and collect `error` messages. Nothing is emitted on Abort — the client is gone.

---

## 12. Route table — `/api/data-control`

Every route, with its parameters and responses, is in [api/data-control.md](api/data-control.md#data-control--apidata-control). All require `manage.pipelines`, declared on the router; the access mode is not consulted. `{key}` is a pipeline key: the hyphenated media types `anime`, `anime-movie`, `movie`, `tv-show`, `cartoon`, `manga`, `book`, `comic`, `game`, `h-comic`, `h-game`, `hentai`, plus `studio`, `publisher`, `person-mal`, `person-tmdb` and `character` (Fill only). Literal routes are declared before parameterised ones so `/fill/all` and `/pull` are never captured by a sibling. Fill / Replace routes for media types are generated from `PIPELINES` at import time, and a Pull area from `MEDIA_TYPE_FOR_TAB`; adding a type to those registries adds its routes and its area.
