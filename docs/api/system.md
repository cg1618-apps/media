# API: system and health

Last verified: 2026-12-16

## Health — `/api/health`

| Method | Path      | Auth   | Description |
| ------ | --------- | ------ | ----------- |
| `GET`  | `/api/health` | Public | `{status: "ok"}` when the database answers and its `alembic_version` matches the single head the running code ships; **503** `{status: "unavailable"}` otherwise. The deploy and the container's healthcheck probe it ([deployment-selfhost.md](../deployment-selfhost.md)). |
| `GET`  | `/api/health/detail` | `manage.pipelines` | `{status, alembic_revision, expected_revision}` - the revision the database holds (`null` when it cannot be read) and the head the code expects (`null` when the chain has more than one). Always 200. |

---

## System — `/api/system`

Every route needs `manage.pipelines`, as on [Data Control](data-control.md#every-route-on-apidata-control-and-apisystem-needs-one-thing).

### Configuration

| Method | Path                     | Description                                                                       |
| ------ | ------------------------ | --------------------------------------------------------------------------------- |
| `GET`  | `/config/current_season` | Get the current season setting from `system_configs`. Returns `{current_season}`. |
| `POST` | `/config/current_season` | Set the current season. Body: `CurrentSeasonUpdate`, `{current_season: "FAL 2026"}` - a season code (`WIN`, `SPR`, `SUM`, `FAL`), one space and a 4-digit year; anything else is a 422 and nothing is stored. Not written to the Data Control Log. |

The other `system_configs` key with an endpoint of its own, `fx_rates`, is
served from `/api/fx-rates` rather than here, because its read has to reach
members who are not admins ([FX Rates](games.md#fx-rates--apifx-rates)).

### Data Control Logs

| Method   | Path             | Description                                                                 |
| -------- | ---------------- | --------------------------------------------------------------------------- |
| `GET`    | `/logs`          | One page of runs, newest first (`limit`, default 50, max 500; `offset`); the `X-Total-Count` header counts every run. A row with a `parent_id` (an operation a batch run ran) is left out; each run carries `child_count`, how many operations it ran. |
| `GET`    | `/logs/{log_id}` | One entry with `children`, the operations it ran, oldest first (`[]` for a single operation). `404` for an unknown id. |
| `DELETE` | `/logs`          | Delete every run except the 10 most recent, and their operations with them; operations do not count toward the ten. Returns `{deleted: int}`, the runs deleted. |
| `DELETE` | `/logs/{log_id}` | Delete a single log entry by integer ID, and its operations with it. |

Fill All, Replace All, Pull All, an area Pull, Calculate All and Calculate & Review each log one
row per operation as it finishes (`Fill Anime`, ..., the closing `Backup`;
`Pull Anime`, ...; `Ids Read from Links`, `Post-processing`, `Seed Sequel Relations`, `Sync`), then their own
row once the outcome is known, and point the operations' `parent_id` at it.
A run that fails or is aborted keeps the operations it finished.

Each row carries `type` (`Manual`, or `Auto` for the nightly Backup, the Backup ending Fill All / Replace All and the Calculate All after a Fill, Replace or Pull), `status` (`Success`, `Partial`, `Failed`, `Aborted`, or `Skipped` for a Pull tab left out for want of `admin.authz`, its reason in `error_message`),
`rows_failed` (entries that failed; their names are under `failed` in
`details_json`, each one's reasons under `reasons`, and any source warnings
under `warnings`) and `started_at` (when it began, `null` on rows that never
recorded it), beside `timestamp`, when it ended.

### Recent adds and edits

| Method | Path       | Description |
| ------ | ---------- | ----------- |
| `GET` | `/history` | The newest adds and edits across every media type, group (collection, franchise, series) and entity (studio, publisher, person, character), newest first (`limit`, default 50, max 500). |

**`GET /history`**

- Each is `{change, type, route, public_id, name_cn, name_en, timestamp}`: `change` `Added` at the record's `created_at`, or `Edited` at its `updated_at` when that is more than a second later; `route` is the detail page's URL segment (`tv-show`, `person`, …).
- Not filtered by the caller's mode, so the admin account sees it too.

### Deleted Records

| Method   | Path                   | Description                                                                           |
| -------- | ---------------------- | ------------------------------------------------------------------------------------- |
| `GET`    | `/deleted`             | Get the 50 most recent `DeletedRecord` entries.                                       |
| `DELETE` | `/deleted`             | Delete all deleted record entries except the 5 most recent. Returns `{deleted: int}`. |
| `DELETE` | `/deleted/{record_id}` | Delete a single deleted record entry by integer ID.                                   |
