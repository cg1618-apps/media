# Viewer resolution and admin routes

Last verified: 2026-12-13

## Viewer resolution

`app/services/rbac/resolver.py::resolve_viewer(request, db)` → frozen
`Viewer(username, role_id, role_name, permissions, user_id,
token_payload, mode_id, mode_key, visible_label_ids, field_groups,
mode_expires_at, hidden_labels, hidden_gated)`.

The last four are the **object axis**; `permissions` is the ROLE's capability
set. `visible_label_ids` holds the labels this session may SEE —
`hidden_label_ids()` derives the complement, so do not invert it.

`hidden_labels` and `hidden_gated` are that complement and its gated types,
**precomputed**. `resolve_viewer` leaves both `None`, which means "ask the
database"; only the cover route's viewer
([below](#the-cover-routes-viewer-cache-cover_viewerpy)) fills them in, and
`hidden_label_ids` and `shared_visibility._hiding` read them when present.

`user_id` is the resolved account's id, or `None` for a guest. It is what every
per-user read and write keys on, and it is why a guest sees no list at all —
see [What a guest sees](guests.md#what-a-guest-sees).

- Reads the `access_token` cookie, decodes the JWT (which carries `sub`,
  `sv` and a decorative `role` and `mode`), loads the user, and **drops it -
  resolving as the guest - unless the account is `active` and the token's
  `sv` equals `users.session_version`** (`session_is_current`; see
  [authentication/accounts.md](../authentication/accounts.md#sessions-and-their-revocation)). Then
  it takes `user.role_ref` or the guest role, and resolves the access mode.
- **Which mode**: the `access_mode` cookie's mode if that cookie holds a live
  override minted for this account, otherwise the mode keyed by the account's
  `mode_default`, read from the database. The login token's `mode` claim is not read. An
  override that is expired, badly signed, minted for another account, or names
  a mode above the account's ceiling counts as no override
  (`resolver.mode_override`), and `/api/auth/me` clears its cookie. See [Switching mid-session](access-modes.md#switching-mid-session-post-apiauthaccess-mode).

**Mode resolution, fail-closed** (`app/services/rbac/modes.py::resolve_mode`):

```
mode        ->  ranked at or below this account's ceiling?
                  yes -> effective = mode's sets - the account's denials
                  no  -> effective = EMPTY SET
no token    ->  the `safe` mode by key, or EMPTY SET if it is missing
```

An override **names a choice, not a grant**: whether the account may still use
that mode is re-resolved from the database on every request, exactly as the
role already is, so lowering a ceiling or ticking a denial takes effect on the
viewer's next request even with a live cookie. A ceiling lowered under a
switched-to mode drops the switch: the session falls back to the account's
default, which `set_mode_ceiling` never lets sit above the new ceiling, and
`/api/auth/me` clears the `access_mode` cookie so raising the ceiling again
does not bring the switch back. It carries the mode's **uuid**
rather than its key, so renaming a mode does not invalidate live sessions.

Fallbacks that go to the **empty set**, each for a reason worth keeping:

- `resolve_mode` asked for a mode above the ceiling answers the empty set. The
  resolver never asks it for one - an override above the ceiling is dropped
  first, as above - so this is the floor under that check, not the path a
  session takes. A key outside `MODE_ORDER` has no rank and is never within a
  ceiling, so it resolves the same way.
- A signed-in account with no override and no mode (ceiling and default NULL)
  does **not** inherit the guest default. That mode is the anonymous policy, not this
  account's. The admin account is always this case.
- A missing `safe` mode gives a guest nothing, rather than everything. A
  misconfiguration must hide, not publish.
- **Never raises.** Missing/garbage/expired cookie, deleted user, deleted role,
  any exception → `GUEST_FALLBACK` (no permissions). Fails closed; this is what
  lets `/api/auth/me` and the public routes share it.
- `get_viewer` is the `Depends` form (deduped per request);
  `require_permission(name)` is a dependency factory.
- `app/services/rbac/resolver.py` binds the capability gates at import time,
  one per capability: `require_admin_authz`, `require_manage_catalog`,
  `require_manage_pipelines`, and the admin's pages'
  `require_manage_announcements`, `require_manage_options`,
  `require_manage_images` and `require_manage_resources` — each
  `require_permission(<name>)`, else **401**. The view gates and the two
  request gates, `require_file_requests` (`self.requests`) and
  `require_handle_requests` (`manage.requests`), are bound the same way. There is no single "is an admin" dependency, deliberately: routers
  depend on these by name rather than calling `require_permission` inline, so
  swapping a router's gate is a one-word edit and grepping for a capability
  finds every route holding it. A valid token for a deleted user, or for a
  role that lost the permission, is rejected.
- `app/dependencies.py::get_current_user_id` asks a different question from
  the other three: not "does this viewer hold a permission" but "is there an
  account at all". It returns `viewer.user_id` or **401**. Routes under
  `/api/plan-next` and `/api/seasonal` take it *in addition to* their
  `self.list` gate, because they need the id to scope the row they read or
  write, not because being signed in is sufficient.
  `app/services/rbac/resolver.py::viewer_user_id(viewer)` is the non-raising
  companion for the handful of routes that stay public and must simply show
  nothing per-user - the entry `watch_next` / `read_next` flags and the
  `seasonal` bucket of `/api/search`. It returns the viewer's own id or `None`,
  and there is deliberately **no fallback to another account**.
- The frontend counterpart is `ProtectedRoute`'s `requireAuth` prop
  (`frontend/src/components/layout/ProtectedRoute.jsx`), which gates on
  `username` rather than on `has(permission)`. No route uses it: `/plan`,
  `/completions` and `/settings` ask `permission="self.list"`, and
  `/seasonal`, `/seasonal/:seasonal_id` and `/future-releases` ask any
  ordinary `media_type.*`, since each has a catalogue version for a viewer
  without a list; `/statistics` asks `view.statistics`.
- `/api/auth/me` returns `is_admin` (`manage.catalog`, so false for the
  admin account), `username`, `role`, `permissions` (sorted);
  `AuthContext.jsx` builds a `Set` and exposes `has()`, a plain membership
  test.
  It also returns `visible_gated_types`, the sorted gated media types this
  session may see (`gated_types.visible_gated_types`) - `["h-comic", "h-game",
  "hentai"]` in `unrestricted`, which shows every label, and `[]` in every
  other mode, none of which shows a gated type's label. It names
  only the seeable
  ones, so a session that cannot see a gated type is not told it exists.
  And it returns `features`, the account's feature switches by name
  ([Per-account feature switches](permissions.md#per-account-feature-switches));
  `AuthContext.jsx` exposes `hasFeature()` over it.

### Cache (`cache.py`)

Permissions are resolved from the DB on every request rather than carried in
the JWT so that revoking one takes effect immediately. **Three caches,
and one `bump()` that clears all of them:**

| Cache | Key | Holds |
|---|---|---|
| `_CACHE` | `role_id` | that role's permissions |
| `_MODE_CACHE` | `mode_id` | that mode's labels and field groups — shared by everyone in it, so this is the hot one |
| `_DENIAL_CACHE` | `user_id` | that account's denials, usually empty, applied in every mode it uses |

The role and mode caches are keyed on the thing that is SHARED, never on the
account: adding the user to a key would make them unbounded in accounts and
destroy the sharing that makes them worth having. Denials belong to the
account, so that cache is keyed by user id and bounded by the accounts that
have signed in. `cache.bump()` clears all three — a
`bump()` that cleared only the first would leave an edited mode or a pruned denial live until
restart, and would leak mode state between tests in a way whose failures are
random and order-dependent — and advances `cache.generation()`, which the
cover route's cache below keys its validity on.

**Who calls `bump()`:** every write in `roles.py`, `access_modes.py`, and
`users.py` (create, update, delete, and `PUT /{id}/access-modes`);
`gated_labels.ensure_label` when it inserts a label row; and Pull, after every tab it commits,
because a restore writes `users` and `content_label` straight to the tables
where no router runs. Assigning labels to an entry or a group does not
bump and needs not to: no cache holds which labels an object carries.
**Single-instance caveat:** the cache is process-local, so it is only
correct while the app runs as one process - which it does: the box runs one
container with one uvicorn process. A second worker would serve stale grants
until its own restart and would need a short TTL instead.

### The cover route's viewer cache (`cover_viewer.py`)

A library page fires a hundred or more `GET /api/covers/...` at once. Each one
resolving its own viewer cost two to four queries (account, default grant,
active grant, mode — or for a guest, the guest role and `safe`) and its hiding
state one or two more (`content_label` for `hidden_label_ids`, then the
gated-type key lookup for a shared-record cover), before the one or two queries
about the image itself; each held a worker thread and a pooled connection
while it did, so ordinary API requests queued behind the images. So
`routers/covers.py` depends on `cover_viewer.get_cover_viewer` instead of
`get_viewer`, which keeps the resolved viewer **and** its precomputed
`hidden_labels` / `hidden_gated` for **5 seconds**. Every other route still
resolves on every request — the cache is scoped to the one route where the
repetition is, and no route that writes ever sees a cached viewer. A warm cover
request runs only its own queries: the `media` lookup and, when the session
hides anything, the one probe.

| | |
|---|---|
| **Key** | the raw `access_token` and `access_mode` cookie values — the only things `resolve_viewer` reads off the request. A different login, a mode switch, a logout or a re-login is a different key. |
| **Lifetime** | 5 s, and never past either token's `exp` or the override's `mode_expires_at`, so a login or an override that expires mid-TTL stops applying on time. Monotonic, so a wall clock stepped backwards cannot stretch it. |
| **Database inputs** | `users` (with its mode ceiling and default), `role`, `role_permission`, `access_mode`, `user_access_mode_denial`, `content_label` — not in the key, so covered by invalidation: an entry resolved under an older `cache.generation()` is discarded, and every write path to those tables bumps (above). |
| **Not cached** | which labels an entry or a group above it carries, and every shared-record connection. That is the per-image probe, run on every request, so labelling an entry hides its cover on the next fetch. |
| **Bound** | 512 entries, expired and superseded ones pruned on each store, then oldest first — the key is caller-supplied, so junk cookies cannot grow it. |

The generation is read **before** resolving and checked again before storing,
so a request that read the old rows while a write committed and bumped serves
its answer but does not keep it. `resolve_viewer`'s error-path
`GUEST_FALLBACK` is never stored.

**Staleness window.** A change no bump reaches — a hand-edit in psql, or a
write handled by another uvicorn worker, since each process holds its own
cache and a bump clears only its own — is visible to the cover route within 5
seconds. The three caches above have no TTL, so a second worker would still
need one there; this cache's TTL bounds only this cache.

## Admin routes

| Method & path | Notes |
|---|---|
| `GET /api/roles/`, `GET /api/roles/{id}` | with `permissions` and `user_count` |
| `GET /api/roles/catalog` | the vocabulary grouped by family — the editor grid is built from it, never mirrored in the SPA. **Five families only**: `admin`, `manage`, `media_type`, `self`, `view`. Content labels and field groups are not offered, because a role cannot express "minus this label" — permission resolution is a union |
| `PATCH /api/roles/{id}` | label/description/sort_order only; no role can be renamed |
| `PUT /api/roles/{id}/permissions` | replaces the set; 422 unknown, 409 if the payload holds a locked-off grant or drops a locked-on one — so any change at all to the `admin` role, whose row is wholly locked |
| `GET/POST/PATCH/DELETE /api/users/…` | `role_id` must exist (422), and on create or a role change must be `user` or `super` (422); a new username or password that fails the checks in `security.py` 422; a username taken ignoring case 409; `PATCH` takes `status` `active` / `disabled` and the four `feature_*` switches, 409 for switching one on for an account that is not `user` or `super` |
| `POST /api/users/{id}/reset-link` | a one-time reset link, returned once; 409 for an account that is not active or is shared. See [authentication/accounts.md](../authentication/accounts.md#reset-links) |
| `GET /api/content-labels/` | the label reference, read with `admin.authz` **or** `manage.catalog` — see [api/authorization.md](../api/authorization.md#apicontent-labels). No route creates, renames or deletes a label |
| `GET/PUT /api/content-labels/entry/{media_type}/{entry_id}` | list / replace an entry's label keys; `nsfw` is added beside a label that brings it. 400 unknown type, 404 entry, 422 unknown label, 422 a set dropping `nsfw` while a label that brings it stays, 422 a set naming a gated label the type may not carry (`h-game` on a hentai, any gated label on an ungated type), 422 a set without the required label on a gated entry (`h-comic` on an h-comic, `h-game` on an h-game, `hentai` on a hentai) |
| `GET/PUT /api/content-labels/collection/{collection_id}` | the same for a collection, `nsfw` rule included; 404 a missing or hidden collection. No gated-type rule: a collection has no type |
| `GET/PUT /api/content-labels/franchise/{franchise_id}` | the same for a franchise, `nsfw` rule included; 422 a set without the required label on a franchise whose type includes `H-Comic` / `H-Game` / `Hentai` |
| `GET/PUT /api/content-labels/series/{series_id}` | the same for a series, `nsfw` rule included; 404 a missing or hidden series. No gated-type rule |

`ContentLabelResponse` carries no `permission` field: a label is not a
permission. It decides which objects a mode shows, on the object axis; no role
holds one. The reference shows the label's `key`.

The role and user routes are behind `require_admin_authz`, and every write
calls `cache.bump()`; the label routes are gated as their rows say.

### The pipeline routers gate on the ROLE only

`data_control.py` and `system.py` carry **one** router-level dependency:
`require_manage_pipelines`. The session's access mode is not consulted, so
`admin` and `super` may run any pipeline from whatever mode they are sitting
in — the admin from no mode at all.

`manage.pipelines` is **unscoped on the object axis** — no pipeline filters by
label, field group or media type. `execute_backup` reads
`db.query(tab.model).all()`, `runner.py` reads `db.query(spec.model).all()`,
and `calculation.py` states outright that Calculate "is a pipeline with no
viewer"; `entry_visible` and `hidden_label_ids` are called only from the entry
routers. A pipeline therefore reads the whole database whatever the caller's
mode, and writes the same complete sheet either way.

**One route gives something up, and it is `/clean/scan`.** Its report names
every orphan row, including entries a narrow mode conceals, and `/clean/apply`
deletes by `system_id`; `/replace/{type}/{id}` likewise distinguishes a hidden
entry from a missing one. Both are reachable from a narrowed session. The
caller holds `manage.pipelines` — `admin` or `super`. For `super` a mode is
a view ceiling it chose for itself rather than a boundary against it. The
admin, which reads no catalogue through any other route, sees the entry
names these pipeline reports carry: the pipelines run over every row by
design, and the admin runs them. If
either needs closing, close it at the route (filter the report, add an
`entry_visible` check to replace-one), not by gating the router on a mode the
other four pipelines never read.

This does **not** contradict "a mode never changes which kinds of operation an
account may perform". A pipeline's object set is every entry, declared and not
negotiable; the mode still only decides which objects an operation reaches, and
it is the *operation* that refuses to run against a subset, because a partial
Backup is not a smaller version of the job. `viewer.has(manage.pipelines)`
answers the same in `safe` as in `unrestricted`.

### Guards on users (`app/routers/users.py`)

- **Self-delete:** deleting your own account → **409**.
- **Self-disable:** disabling your own account → **409** `You cannot disable
  yourself.`
- **The admin account is never deleted** → **409** `The admin account cannot
  be deleted.` Together with its fixed role, this is what keeps an
  installation administrable; there is no count of administering accounts.
- **The admin account has no mode**: `PUT /api/users/{id}/access-modes` on it
  → **409** `The admin account has no mode.`
- **A pending registration is not edited here** → **409**; it is approved or
  declined.
- **An account is given `user` or `super`, nothing else** (`ASSIGNABLE_ROLE_NAMES`):
  creating an account in, or moving one to, `admin`, `guest` or `shared` →
  **422**.
- **The admin account's role and a shared account's role are fixed**:
  changing either — the admin's own included — → **409** `The admin account's
  role is fixed.` / `A shared account's role is fixed.`
- **A shared account is never deleted** → **409** `A shared account cannot be
  deleted. Disable it instead.`; disabling it is allowed.
- **Setting a shared account's password is allowed** — the admin is the only
  one who can, since the role cannot hold `self.password`.
- **A feature switch is a `user` or `super` account's**: switching one on
  for any other account — the admin's, a shared one — → **409** `Only a user
  or super account can have a feature switched on.` Switching one off is
  always allowed, and a role change between `user` and `super` keeps them.
