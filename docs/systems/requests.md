# Requests and reports

Last verified: 2026-12-10

## What this is for

A member who finds something missing or wrong tells the people who keep the
catalogue by filing a **request**: a missing entry, wrong data, incomplete
data, a bug in the site, or anything else. Each is one row in `user_request`.
Its author reads it and edits it while it waits; a handler works through the
**inbox**, marking each one done or declined with an optional response, and
deletes what is no longer worth keeping.

## Model

Owner: `app/models/user_request.py` (model `UserRequest`), table
`user_request`; every column is in
[data-model/requests-and-logs.md](../data-model/requests-and-logs.md#user_request). Named `user_request` rather than
`request` because `fastapi.Request` is imported across the routers.

- **`kind`** (`REQUEST_KINDS`) and **`status`** (`REQUEST_STATUSES`,
  `app/utils/constants.py`) are CHECK-constrained, so a new value is a constant
  and a migration together. `/api/constants` serves them as `request_kind` and
  `request_status`.
- **The target** is an FK-less `(target_type, target_id)` pair, both or
  neither. `target_type` is a key of `REQUEST_TARGET_TABLES` in
  `app/utils/media_resolver.py` - the twelve media types, the three grouping
  tiers and the five entities.
- **`target_label`** is the target's name copied when the request is filed, so
  a request whose target was later deleted still says what it was about.
- **Both account references are `ON DELETE SET NULL`.** A deleted account's
  requests stay in the inbox, shown as from a deleted account, and whoever
  handled a request can be deleted without losing it. Nothing removes a
  request automatically.

`users.open_request_limit` (integer, NULL = no limit) is the per-account limit
the rules below read.

## Rules

Owner: `app/services/domain/requests.py`. Rules:
[R18](../business-logic/R18-requests-needs-work-announcements.md#requests-filing-and-editing).

### Filing

- **The open-request limit.** Filing counts the author's `open` requests; at or
  over a non-null `open_request_limit` it answers **409** with the count and
  the limit. Only open requests count, so a request marked done or declined
  frees a slot.
- **The limit is per role, then per account.** `default_request_limit(role)`
  gives the starting value from `DEFAULT_REQUEST_LIMITS` - 15 for `user`, 10
  for `shared`, none for every other role. `/users` applies it when it creates an account and
  whenever it changes an account's role, unless the same save sets the limit;
  an admin adjusts it per account on the Users page.
- **`super` is never limited.** `effective_request_limit` answers none for the
  super role whatever is stored, and `/users` refuses a non-null limit on a
  super account with **422** (`UNLIMITED_ROLES`, `limit_is_fixed`).
- **A target must be visible to the filer.** An unknown `target_type` or half
  a pair is **422**. A `target_id` naming no row, or a target the filer cannot
  see, is **404** "`<type>` not found." - one answer for both, so filing tells
  nothing about a hidden record, and its name is never copied into
  `target_label`. Visibility is asked as the target's own page asks it: an
  entry by `entry_visible`, a collection, franchise or series by its tier's
  check, a person, studio, publisher, character or identity by its view key
  and the shared-record rule (`entity_visible`). The target is checked before
  the open-request limit, so a hidden target is a 404 even at the limit.

### Editing your own

- The author edits **`description` and `remark` only**; any other key is
  **422**.
- **Only while open.** A done or declined request answers **409**.
- **Another account's request is 404**, exactly as a missing one: writes
  follow reads, and nothing says the id exists.
- There is no delete for the author.

### Handling

- A handler sets `status` to `done` or `declined` with a `response`, which is
  optional for both. Closing records `handled_by_id` and `handled_at`.
- **Reopening** sets `status` back to `open`, for a request closed by
  mistake. It clears `handled_by_id` and `handled_at`, and the author can edit
  the request again.
- **Deleting** is the inbox's only, a hard delete, **204**.
- The author always gets the handler's `response` back on their own list.

Every write - file, edit, status, delete - logs one line at INFO with the
request id, its kind and the acting username. For a deletion that line is the
only record left.

## Gates

Two permissions, bound once in `app/services/rbac/resolver.py`, and no route in
this feature asks anything else:

| Permission | Dependency | Means | Held by |
|---|---|---|---|
| `self.requests` | `require_file_requests` | file a request; read and edit your own | `shared`, `user` and `super`, locked on. Locked off for `guest` and `admin` |
| `manage.requests` | `require_handle_requests` | the inbox: read every request, set its status, delete it | `super` and `admin`, locked on. Locked off for the rest |

A shared account's requests are everyone's who uses that login. The admin
account files nothing, since it has every `self.*` key locked off.

A refusal is **401**, as everywhere. The locks are in
[authorization/roles.md](../authorization/roles.md#locked-grants); there are exactly five
roles, so neither is ever a free choice.

## API

`app/routers/requests.py`, prefix `/api/requests`. Every route with its gate,
request and response shapes:
[api/requests.md](../api/requests.md#requests--apirequests).

## Not on the Sheets backup

`user_request` has no tab, so Backup and Pull never touch it. Requests are
messages to the people running the box, kept in its database and its dumps; a
Pull would otherwise overwrite the box's inbox with a development machine's.
A development database therefore has none. `users.open_request_limit` is an
account setting and does travel, on the `Users` tab.
