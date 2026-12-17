# API: announcements, requests and needs work

Last verified: 2026-12-16

## Announcements — `/api/announcements`

Dashboard "Announcement & Notes" board. Each note is one `system_configs` row keyed
`announcement:<title>`, with the note body as `config_value` — no dedicated table.

| Method   | Path | Auth   | Description                                                                                     |
| -------- | ---- | ------ | ----------------------------------------------------------------------------------------------- |
| `GET`    | `/`  | Public | List all announcements in creation order (`system_configs.id`).                                 |
| `POST`   | `/`  | `manage.announcements` | Add a note. Body: `AnnouncementCreate` (`{title, body}`). 409 if the title exists.               |
| `PUT`    | `/`  | `manage.announcements` | Update / rename. Body: `AnnouncementUpdate` (`{original_title, title, body}`). 404 / 409.        |
| `DELETE` | `/`  | `manage.announcements` | Delete by `?title=` query param. 404 if missing.                                                 |

**Response model:** `AnnouncementResponse` (`{title, body}`)

The writes ask `manage.announcements`, held by the `admin` and `super` roles,
rather than `manage.catalog`.

Titles travel in the body or query string, never the path — free-text titles may contain `/`.
Empty titles/bodies and titles over 120 chars are rejected with 400.

---

## Requests — `/api/requests`

Requests and reports: what a member files about the site or its data, and the
inbox that handles them. Two gates and no others, both **401** when refused:
`self.requests` (`require_file_requests`) files a request and reads and edits
your own; `manage.requests` (`require_handle_requests`) is the inbox. Filing is
a `self.*` permission, so the **administrative** account handles requests and
files none. Rules: [systems/requests.md](../systems/requests.md).

| Method | Path | Auth | Body / notes |
|---|---|---|---|
| GET | `/api/requests/mine` | `self.requests` | The caller's own, newest first. `?status=` `open`, `done` or `declined`; omitted, every status. Another account's requests never appear. |
| POST | `/api/requests` | `self.requests` | `UserRequestCreate`. **201** with the request. |
| PATCH | `/api/requests/{id}` | `self.requests` | `UserRequestUpdate` — `description` and/or `remark` (null clears the remark); any other key is **422**. Only the author's own: another account's request is **404**. **409** once the request is done or declined. |
| GET | `/api/requests` | `manage.requests` | The inbox, every account's requests, newest first. `?status=` `open` (the default), `done`, `declined` or `all`; anything else **422**. |
| GET | `/api/requests/summary` | `manage.requests` | `{open: n}` — the number of open requests. |
| PUT | `/api/requests/{id}/status` | `manage.requests` | `UserRequestStatusUpdate` — `status` (`open`, `done` or `declined`) and an optional `response`. Closing records `handled_by` and `handled_at`; `open` clears both and makes the request editable by its author again. **404** on an unknown id. |
| DELETE | `/api/requests/{id}` | `manage.requests` | **204**. A hard delete; the log line is the only record left. **404** on an unknown id. |

**`POST /api/requests`**

- `UserRequestCreate` — `kind` (one of `request_kind`), `description` (required, non-empty), and optionally `remark`, `page_path`, and `target_type` + `target_id` (both or neither).
- **201** with the request.
- **404** "`<type>` not found." when the target does not exist or is hidden from the caller (checked before the limit; its name is never copied).
- **409** when the caller already holds as many **open** requests as their `open_request_limit`; **422** on an unknown `kind`, an unknown `target_type`, or half a target.

**`UserRequestResponse`** (every route but `/summary` and `DELETE`):
`id`, `kind`, `status`, `description`, `remark`, `page_path`, `target`,
`author_username`, `response`, `handled_by_username`, `handled_at`,
`created_at`, `updated_at`, `can_edit`.

- `target` is null when the request names none, otherwise `{type, type_label,
  id, label, nav_path, missing}`. `type` is a key of `REQUEST_TARGET_TABLES`
  (`app/utils/media_resolver.py`): the twelve media types, `series`,
  `franchise`, `collection`, `studio`, `publisher`, `person`, `character`,
  `identity`. `label` is the target's current name, or the name copied when the
  request was filed once the target is gone (`missing: true`, `nav_path`
  null). `nav_path` is the SPA detail path (`/anime/<uuid>`, `/series/<uuid>`).
- `author_username` and `handled_by_username` are null once that account is
  deleted — the SPA shows "deleted account".
- `response` is the handler's remark, returned to the author on `/mine` too.
- `can_edit` is true when the request is the caller's own and still open.

---

## Needs Work — `/api/needs-work`

待補充 Needs Work: an entry of any of the twelve media types, a collection, a
franchise or a series marked as not complete yet - a sequel not added, names
missing, an official name not released - with an optional note
(`app/routers/needs_work.py`, table [`needs_work`](../data-model/requests-and-logs.md#needs_work)).
One gate on the **router**: `manage.requests` (`require_handle_requests`), the
inbox's key, which only `super` and the `admin` hold; everyone else gets
**401** on every route.

| Method | Path | Auth | Body / notes |
|---|---|---|---|
| GET | `/api/needs-work` | `manage.requests` | Every mark the session may see, as `[NeedsWorkGroup]`. `[]` when nothing is marked. |
| GET | `/api/needs-work/{owner_type}/{owner_id}` | `manage.requests` | `NeedsWorkMark` for one owner: `flagged: false` and nulls when it is not marked. **404** for an unknown `owner_type` or an owner that does not exist. |
| PUT | `/api/needs-work/{owner_type}/{owner_id}` | `manage.requests` | Body `{note?}` (`NeedsWorkWrite`): marks the owner, or changes the note of its mark - one mark per owner, so it is idempotent. The note is trimmed, and a blank one is stored as null. Returns the `NeedsWorkMark`. **404** as GET; **422** for any other key. |
| DELETE | `/api/needs-work/{owner_type}/{owner_id}` | `manage.requests` | **204**. Clears the mark; clearing an owner that is not marked changes nothing. **404** as GET. |

**`GET /api/needs-work`**

- Every mark the session may see as `[NeedsWorkGroup]` - a mark on a media entry or group hidden from the viewer (a type the role lacks, a label the mode lacks) is left out, so the admin account, which has no mode, is listed no media entry - one group per note: the noted groups by note (case-insensitive), then the group whose `note` is null.
- Inside a group, by owner type in `OWNER_TABLES` order, then by name.
- `[]` when nothing is marked.

`owner_type` is an `OWNER_TABLES` key (`app/utils/media_resolver.py`): the
twelve hyphenated media types, `collection`, `franchise` or `series`.
`owner_id` is the owner's `system_id` - a UUID, as on every write. A media id
filed under the wrong type (an anime's id as `manga`) is **404**.

**`NeedsWorkMark`**: `owner_type`, `owner_id`, `flagged`, `note`,
`created_at`, `updated_at`.

**`NeedsWorkGroup`**: `note` (null for the unnoted group) and `items`, each a
**`NeedsWorkItem`**: `owner_type`, `owner_id`, `type_label` ("Anime",
"Franchise", ...), `is_tier`, `display_name`, `nav_path` - the SPA page,
`/<owner_type>/<uuid>`, a series included - `note`, `created_at`,
`updated_at`.

**No object check on one owner.** The three one-owner routes ask that the
owner exists, not that the caller may see it; only the list leaves hidden
owners out. See
[authorization/writes-and-notes.md](../authorization/writes-and-notes.md#accepted-residuals).
