# Authorization

Last verified: 2026-12-16

Every read route resolves a **viewer** (`app/services/rbac/resolver.py`).
An anonymous caller is the `guest` role, which is a real row with real grants —
not a special case. Resolution never raises: a missing, malformed, expired or
badly-signed cookie, a deleted user, or a missing role all fall back to guest.

Permissions are resolved **per request from the database**, not carried in the
JWT, so revoking one takes effect on the holder's next request rather than
whenever their cookie expires. They are cached per process, and every write
below clears the cache (`rbac.cache.bump()`).

A viewer who may not see something gets **404**, not 403, using each router's
own existing not-found message — a hidden entry is indistinguishable from one
that was never there. Admin gates answer **401**.

## `GET /api/auth/me` (extended)

Never raises. Returns:

```json
{ "is_admin": false, "username": null, "user_id": null, "role": "guest",
  "permissions": ["media_type.anime", "field_group.sources_restricted", ...],
  "visible_gated_types": [],
  "features": [],
  "mode": { "id": "…uuid…", "key": "safe", "expires_at": null } }
```

**`is_admin`** means the viewer holds `manage.catalog` — "may edit the
catalogue" — so it is true for `super` and **false for the admin account**,
which holds no `manage.catalog`. Nothing in the response says "holds
everything": no role does, and `permissions` is the whole of what the role
holds.

**`user_id`** is the account's own id, `null` for a guest. The SPA compares
it with a row's `author_id` where a control belongs to the row's author alone:
switching the kind of a 優點, 缺點 or 優缺點 row the account wrote.

**`mode.expires_at`** is when a switched-to mode ends and the session returns
to the account's default mode (ISO 8601, UTC), or `null` when there is no
such moment: the session is already in the default, or in a mode no wider than
it, which lasts as long as the login. `AuthContext` reloads the page just after
it.

**`visible_gated_types`** is the sorted list of gated media types this session
may see (`gated_types.visible_gated_types`): `["h-comic", "h-game", "hentai"]`
in `unrestricted`, and `[]` in every other mode. Only the seeable types are named,
so a session that cannot see a gated type is not told it exists. The SPA reads
it to decide whether to offer a gated type's navigation at all.

**`features`** names the per-account feature switches this account holds, in
a fixed order (`quotes_memes`, `favourites`, `music_status`, `mod_status`),
from `features.held_features` — the same function the routes they gate ask,
so the SPA's `hasFeature(name)` cannot disagree with them. A guest gets `[]`.
A switch counts only on a `user` or `super` account, whatever the column
holds, so the admin account gets `[]`
([authorization/permissions.md](../authorization/permissions.md#per-account-feature-switches)).

This is where the SPA learns what to draw. Hiding in the UI is cosmetic — the
server has already withheld what the viewer may not see.

**`permissions` merges two axes, and only here.** The `admin.*`, `manage.*`,
`media_type.*` and `self.*` entries are the ROLE's capability set. The
`field_group.*` entries come from the active ACCESS MODE minus its denials —
they are not role permissions. The merged shape is deliberate: the SPA has
hundreds of `has("field_group.<key>")` calls, and one flat list is what lets
them all keep working across the two axes. The server never merges the two
anywhere else.

**Content labels are NOT published.** They scope whole entries server-side,
the browser never needs them, and listing them would tell a narrowed session
exactly what it is being kept from.

`mode` is the active access mode. `modes` lists every mode this account may
switch to - each one ranked at or below its ceiling, narrowest first - each
with `{id, key, label, is_active, requires_password}`. A shared account is
offered its modes the same way.

`requires_password` is the subset test computed **server-side**: narrowing is
free, adding even one content label or field group asks for the password
again. It is computed here rather than in the browser because two
implementations of one rule drift, and the one in the SPA would be the one
nobody tested - the switch endpoint enforces the rule with the *same*
function that fills this field. A guest, and an account with no mode — the
admin account always — get `[]`, and `mode`'s `id` and `key` are null for the
latter.

Both sides are **effective** sets, after per-account denials: an account at
ceiling `borderline` denied `nsfw` reaches no more in `borderline` than in
`normal`, so switching between them is free even though the mode is
nominally wider.

## `POST /api/auth/access-mode`

Change the active access mode without logging out.

```json
{ "mode_id": "...uuid...", "password": "...only when widening..." }
```

| Answer | When |
|---|---|
| **200** + the `access_mode` cookie set or cleared | narrowing, or widening with the right password |
| **401** `{detail, requires_password: true}` | widening with no password, so the SPA prompts rather than guessing |
| **401** | widening with the wrong password |
| **404** | a mode above this account's ceiling, *and* a mode that does not exist - identical answers, because which modes exist is not the caller's business. Deliberately **not** flagged `requires_password`: it is not a password problem, and saying so would invite a prompt that cannot help |
| **401** | a guest: no account, nothing to switch between |

**A switched-to mode is temporary.** Switching to any mode other than the
account's default sets the `access_mode` cookie: a browser-session cookie (no
`max_age`, so closing the browser drops it) holding a signed token. A mode
**wider** than the default - one showing anything the default hides, the same
test that asks for the password - expires `ACCESS_MODE_OVERRIDE_MINUTES` (60)
after the switch; any other lasts as long as the login. Neither outlives the
login. Switching to the default clears it. Either way out, the session is back
in the default mode.

**The login cookie is not reissued.** A switch cannot extend the session:
minting a fresh month-long login on each switch would make toggling between two
modes an unlimited session-extension oracle, and the lifetime is flat with no
refresh flow - revocation can end a session early, never extend one.

## `/api/access-modes` — admin (`admin.authz`)

The object axis. A role answers *what may this account do*; an access mode
answers *which objects can it reach in this session*. The four modes, their
order and what each shows are fixed in code (`app/services/rbac/seed_modes.py`,
`app/services/rbac/labels.py`), so this router reads them and edits only a
mode's name, description and display order. There is no route that creates,
deletes or regrants a mode.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/access-modes/` | Every mode as `AccessModeResponse`, ordered by `sort_order`. |
| GET | `/api/access-modes/{id}` | One mode, the same shape. 404 if it does not exist. |
| PATCH | `/api/access-modes/{id}` | `label`, `description`, `sort_order`. Not `key` — the key is what the derivation, the ceiling and the anonymous policy read — and nothing about the anonymous policy: a logged-out visitor always resolves the `safe` mode, by key, and no endpoint can move it. `is_system` is never settable. |

**`GET /api/access-modes/`**

- Every mode as `AccessModeResponse` (`system_id`, `key`, `label`, `description`, `sort_order`, `is_system`, `label_keys`, `field_group_keys`, `user_count`, `rank`), ordered by `sort_order`.
- `label_keys` and `field_group_keys` are **derived** from the mode's key — the same derivation a session in the mode resolves with — and read-only: `unrestricted` lists every label row, the others the labels whose lowest mode is at or below them.
- `rank` is the mode's place in `MODE_ORDER`, `safe` 0 to `unrestricted` 3; null for a mode outside it, which no ceiling reaches.
- `user_count` is the number of accounts whose ceiling reaches the mode.

## `PUT /api/users/{id}/access-modes` — admin (`admin.authz`)

Replaces an account's whole object axis - ceiling, login default and denials -
in one payload. `ceiling` and `default` are mode keys.

```json
{ "ceiling": "borderline", "default": "normal",
  "denied_label_keys": [], "denied_field_group_keys": [] }
```

A shared account's ceiling and default are set here like any account's.
**409** on the admin account (`The admin account has no mode.`): its ceiling and
default are NULL, also re-asserted on every boot, because it reads no
catalogue. **422** for
an unknown key, for exactly one of `ceiling` / `default` null, and
for a default ranked above the ceiling. **A denial naming something the
ceiling does not show is 422**, naming the strays, and asked of the ceiling's
derived sets: the ceiling is an upper bound, so such a denial subtracts nothing
in any mode the account can use and storing it would be a no-op that reads
like a setting. A denial applies in every mode the account uses. **Both null
is allowed**: an account with no mode resolves the empty object set, which is
fail-closed and a legitimate way to park somebody. Nothing is written unless
the whole payload is accepted.

`ManagedUserResponse` carries `mode_ceiling`, `mode_default`,
`denied_label_keys` and `denied_field_group_keys`, so the admin page reads one
source and this endpoint returns the same shape.

**A new account starts at ceiling `normal`, default `normal`**
(`POST /api/users/`, from the columns' default).

## `/api/roles` — admin

| Method | Path | Notes |
|---|---|---|
| GET | `/api/roles/` | Roles with their grants and user counts. |
| GET | `/api/roles/catalog` | Every grantable permission, grouped by family. |
| GET | `/api/roles/{id}` | |
| PATCH | `/api/roles/{id}` | Label, description, sort order. `name` is not editable — code reads every role by name. |
| PUT | `/api/roles/{id}/permissions` | **Replaces the whole set**, the same contract as `PUT /api/credits/...`. 422 on an unknown permission; 409 on a payload that disagrees with the role's locks (below). |

**`GET /api/roles/catalog`**

- Every grantable permission, grouped by family — **five of them** (`admin`, `manage`, `media_type`, `self`, `view`) with human labels.
- The role editor is built from this, so its checkboxes cannot drift from what the write path accepts.
- `field_group` and `label` are deliberately absent: they are the access-mode axis, and a role cannot express "minus this label" because permission resolution is a union.

**There are exactly five roles** — `admin`, `super`, `user`, `guest`,
`shared` — and no route creates or deletes one: `POST /api/roles/` and
`DELETE /api/roles/{id}` do not exist. `RoleResponse` carries `name`,
`label`, `description`, `sort_order`, `system_id`, `permissions`,
`user_count`, `locked_on` and `locked_off`.

**409**: a `PUT /permissions` payload that holds a locked-off grant or drops
a locked-on one — anything beyond a read on `guest`, for one, since anonymous
requests resolve to it. The `admin` role's row is locked in every cell — its
seven grants on, everything else off — so any change to it is 409, and only
its own set saves. The table is
[authorization/roles.md](../authorization/roles.md#locked-grants).

## `/api/content-labels`

**Labels are defined in code** (`app/services/rbac/labels.py`), with the
lowest mode that shows each, so there is no route that creates, renames or
deletes one. What this router serves is the read-only label reference and the
assignment of labels to entries and to the three grouping tiers —
collections, franchises and series. No other record carries labels: a
person, studio or publisher has a [content rating](person.md#content-rating) instead. The reference is readable with
`admin.authz` **or** `manage.catalog` — the admin reads it to see what a mode
restriction does, `super` because `super` is the one attaching labels, and the
Add/Modify picker draws from it. Assignment is `manage.catalog`: putting a
label on something is a catalogue edit, submitted by the Add and Modify forms
along with the rest of the record.

| Method | Path | Gate | Body / notes |
|---|---|---|---|
| GET | `/api/content-labels/` | either | The label reference: every label row as `ContentLabelResponse`, in the code's order (`CONTENT_LABELS`). 401 for a session holding neither gate. |
| GET | `/api/content-labels/entry/{media_type}/{entry_id}` | `manage.catalog` | The label keys this entry carries. |
| PUT | `/api/content-labels/entry/{media_type}/{entry_id}` | `manage.catalog` | `{"label_keys": [...]}` — replaces the set. |
| GET | `/api/content-labels/collection/{collection_id}` | `manage.catalog` | The label keys this collection carries — its own, sorted. 404 "Collection not found." on a missing or hidden collection. |
| PUT | `/api/content-labels/collection/{collection_id}` | `manage.catalog` | Same body and same answers as the entry PUT, less the media type and the gated-type rule. A collection's labels hide the collection, **every franchise in it, their series and every entry under them**. |
| GET | `/api/content-labels/franchise/{franchise_id}` | `manage.catalog` | The label keys this franchise carries. |
| PUT | `/api/content-labels/franchise/{franchise_id}` | `manage.catalog` | Same body and same answers, one tier up. A franchise's labels hide the franchise, **its series and every entry in it** — not its collection. 422 on a franchise whose type includes a gated type (`H-Comic`, `Hentai`, `H-Game`) when the new set lacks that type's label. |
| GET | `/api/content-labels/series/{series_id}` | `manage.catalog` | The label keys this series carries. 404 "Series not found." on a missing or hidden series. |
| PUT | `/api/content-labels/series/{series_id}` | `manage.catalog` | Same body and same answers as the collection PUT. A series' labels hide the series **and every entry in it** — not its franchise or its sibling series. |

**`GET /api/content-labels/`**

- The label reference: every label row as `ContentLabelResponse`, in the code's order (`CONTENT_LABELS`) — `system_id`, `key`, `label`, `description`, `sort_order`, the last three read from the code by key (the row holds only `system_id` and `key`); `lowest_mode`, the lowest mode that shows it; `modes`, the keys of every mode that shows it, narrowest first; `also_carries`, `["nsfw"]` for a label that brings `nsfw` (`brings_nsfw` in `app/services/rbac/labels.py`: today every label but `nsfw`) and `[]` otherwise; `entry_count`, `collection_count`, `franchise_count` and `series_count`, how many entries, collections, franchises and series carry it directly (a group's label is not counted again on what it cascades to).
- `modes` and `also_carries` are generated from the code, not stored.
- A row the code does not name comes last, its `label` its key, `description` null, `lowest_mode: null` and `modes: ["unrestricted"]`.
- 401 for a session holding neither gate.

**`PUT /api/content-labels/entry/{media_type}/{entry_id}`**

- 400 on an unknown media type, 404 on a missing **or hidden** entry, 422 on an unknown label.
- 422 on a gated entry whose new set lacks its required label - `h-comic` on an h-comic, `h-game` on an h-game.
- 422, naming the label and the type, on a set naming a gated label the type may not carry: an entry carries only its own type's gated label, and an ungated entry none.
- The label checks run before anything is deleted.

Every assignment surface binds to the read: a thing the caller's active mode
cannot see answers 404, so a narrowed editor cannot clear the label that is
hiding it.

**A label that brings `nsfw` is stored with `nsfw`.** Each label says in the
code whether it brings it (`brings_nsfw`); every label but `nsfw`
does. A PUT of an entry's or a group's labels adds `nsfw` beside such a
label, and answers **422** when it would drop `nsfw` while one stays;
dropping every label at once is allowed. `also_carries` on the reference states the same rule per
label.

## What gating touches

Read routes that consult the viewer: the twelve media list/detail routes
(`_factory.py`), `/api/search`, `media_resolver.resolve_entries`,
quote (list/grouped/by-id), meme (list/grouped/by-id), `media_relation`
(`/for-entry`, the scope listing, and `/graph`), `order` (`/lists/{id}`,
`/candidates`), `plan_next`, `credits`, `notes`, and the `credit_count` on
person and studio. Field groups the mode lacks are stripped from a copy of the
row before serialisation. Group and entity ratings, tier expectations and
book unit ratings and remarks are the viewer's own, attached per request
(`docs/authorization.md`).

The gaps accepted rather than closed, and why covers are not among them, are
[authorization/writes-and-notes.md](../authorization/writes-and-notes.md#accepted-residuals).
