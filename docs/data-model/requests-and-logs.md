# Data model: requests, needs work and logs

Last verified: 2026-12-16

## Requests and reports

### `user_request`

One request or report a member files - a missing entry, wrong or incomplete
data, a bug, anything else - and where the inbox has got with it. Model:
`UserRequest` (`app/models/user_request.py`). Named `user_request` because
`fastapi.Request` is imported across the routers. Rules:
[R18](../business-logic/R18-requests-needs-work-announcements.md#requests-filing-and-editing);
how they are built: [systems/requests.md](../systems/requests.md).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, indexed |
| `author_id` | UUID | yes | | FK `users.id` ON DELETE **SET NULL** (`fk_user_request_author`). Null once the account is deleted: its requests stay in the inbox as from a deleted account |
| `kind` | String | no | | `new_entry`, `data_error`, `incomplete_data`, `bug` or `other` (`REQUEST_KINDS`); `ck_user_request_kind` |
| `target_type` | String | yes | | A `REQUEST_TARGET_TABLES` key: a media type, a grouping tier, or `studio` / `publisher` / `person` / `character` / `identity` |
| `target_id` | UUID | yes | | The target's `system_id`. No FK - see [Cross-table references without foreign keys](../data-model.md#cross-table-references-without-foreign-keys) |
| `target_label` | String | yes | | The target's name when the request was filed, so a request whose target was deleted still says what it was about |
| `page_path` | String | yes | | The SPA path it was filed from; a bug report's page address |
| `description` | Text | no | | The filer's |
| `remark` | Text | yes | | The filer's optional remark |
| `status` | String | no | `open` (server default) | `open`, `done` or `declined` (`REQUEST_STATUSES`); `ck_user_request_status` |
| `response` | Text | yes | | The handler's remark on closing it |
| `handled_by_id` | UUID | yes | | FK `users.id` ON DELETE SET NULL (`fk_user_request_handled_by`). Who closed it; null while open |
| `handled_at` | DateTime | yes | | When it was closed; null while open |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: `ck_user_request_target_pair` - `target_type` and `target_id` are
both set or both null. Indexes: `ix_user_request_author_status` on
`(author_id, status)` (the limit count and My requests) and
`ix_user_request_status_created` on `(status, created_at)` (the inbox).

**Not on the Sheets backup.** No tab carries it, so neither Backup nor Pull
touches it: the requests live on the box, inside its own database dumps, and a
development database has none.

---

## Needs Work

### `needs_work`

One 待補充 Needs Work mark: an entry or a group whose data is not complete
yet - a sequel not added, names missing, an official name not released. The
row is the flag: clearing the mark deletes it. Model: `NeedsWork`
(`app/models/needs_work.py`); the rules are in
`app/services/domain/needs_work.py` and the routes in
[api/requests.md](../api/requests.md#needs-work--apineeds-work).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, indexed |
| `media_id` | UUID | yes | | FK `media.system_id` ON DELETE CASCADE, **UNIQUE** (`uq_needs_work_media`) - set when the owner is an entry of any of the twelve media types |
| `collection_id` / `franchise_id` / `series_id` | UUID | yes | | FK to the matching tier table, ON DELETE CASCADE, each **UNIQUE** (`uq_needs_work_collection`, `uq_needs_work_franchise`, `uq_needs_work_series`) - set when the owner is a grouping tier |
| `note` | Text | yes | | Optional free text, stored trimmed; blank is NULL. The Needs Work page groups the marks by it |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: `ck_needs_work_one_owner` (`num_nonnulls(media_id,
collection_id, franchise_id, series_id) = 1`), the owner shape of
[`note`](notes-quotes-resources.md#note) and [`meme`](notes-quotes-resources.md#meme). Each owner column is UNIQUE on its own,
so an owner holds one mark: the NULLs in the other three columns are
distinct and never collide. The UNIQUE constraints are also the owner
lookups' indexes. Every owner column cascades, so deleting the entry or the
group takes its mark with it. `owner_type` and `owner_id` are derived
read-only properties, as on `note`.

On the Sheets backup as the `Needs Work` tab, every column as it stands
([external-sources/google-sheets/tabs.md](../external-sources/google-sheets/tabs.md#the-tab-list)).

---

## Logs

### `data_control_logs`

Audit log of pipeline runs (Fill, Replace, Pull, Backup, Calculate, deletes).
Model: `DataControlLog`. A batch run (Fill All, Replace All, Pull All,
Calculate All) is one row for the run and one per operation it ran, each
operation's `parent_id` naming the run.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `parent_id` | Integer | yes | | FK → `data_control_logs.id`, `ON DELETE CASCADE`, indexed. The batch run this operation ran under; NULL for a run of its own |
| `action_main` | String | no | | e.g. the pipeline family |
| `action_specific` | String | no | | |
| `type` | String | no | | The trigger: `Manual` or `Auto` |
| `status` | String | no | | Outcome: `Success`, `Partial`, `Failed` or `Aborted` |
| `rows_added` / `rows_updated` / `rows_deleted` | Integer | yes | `0` | |
| `rows_failed` | Integer | yes | `0` (server default) | Entries the operation could not process, named in `details_json` under `failed` |
| `error_message` | Text | yes | | |
| `details_json` | Text | yes | | |
| `started_at` | DateTime | yes | | When the operation began; NULL on rows that never recorded it |
| `timestamp` | DateTime | yes | now | When the row was written, the operation's end |

### `deleted_record`

Tombstone written by `app/utils/data_control_utils.py`'s
`log_deleted_record` when a group (collection, franchise, series), a media
entry or an entity (person, character, character identity, studio,
publisher) is deleted - by its Delete, a merge's loser, Remove Uncast or
Clean Orphans. Nothing else writes one. The Data History page lists them.
Model: `DeletedRecord`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `type` | String | no | | What was deleted: `Collection`, `Franchise`, `Series`, a media type's label (`Anime`, `TV Show`, …), `Person`, `Character`, `Character Identity`, `Studio` or `Publisher`. No other kind is ever stored |
| `franchise_type` | String | yes | | |
| `franchise_cn` | String | yes | | Parent franchise name at deletion time |
| `series_cn` | String | yes | | |
| `category` | String | yes | | A character identity's character name; NULL otherwise |
| `name_cn` / `name_en` | String | yes | | |
| `timestamp` | DateTime | yes | now | |

---
