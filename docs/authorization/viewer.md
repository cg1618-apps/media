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

- Reads the `access_token` cookie, loads the user, and **drops it - resolving
  as the guest - unless the session is still current**
  ([Sessions and their revocation](../authentication/accounts.md#sessions-and-their-revocation)).
  Then it takes the account's role, or the guest role, and resolves the access
  mode.
- **Never raises.** Missing/garbage/expired cookie, deleted user, deleted role,
  any exception → `GUEST_FALLBACK` (no permissions). Fails closed; this is what
  lets `/api/auth/me` and the public routes share it.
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
that mode is re-resolved from the database on every request, so lowering a
ceiling or adding a denial takes effect on the viewer's next request even with
a live cookie. A ceiling lowered under a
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

**The dependencies:**

- `get_viewer` is the `Depends` form (deduped per request);
  `require_permission(name)` is a dependency factory.
- The capability, view and request gates are bound at import time in
  `app/services/rbac/resolver.py`, each `require_permission(<name>)`, else
  **401** — see
  [The capability gates](../authentication.md#the-capability-gates-appservicesrbacresolverpy).
  The two request gates are `require_file_requests` (`self.requests`) and
  `require_handle_requests` (`manage.requests`).
- `app/dependencies.py::get_current_user_id` asks a different question: not
  "does this viewer hold a permission" but "is there an account at all". It
  returns `viewer.user_id` or **401**. Routes under `/api/plan-next` and
  `/api/seasonal` take it *in addition to* their `self.list` gate, because they
  need the id to scope the row they read or write.
- `resolver.viewer_user_id(viewer)` is the non-raising companion for the routes
  that stay public and must simply show nothing per-user - the entry
  `watch_next` / `read_next` flags and the `seasonal` bucket of `/api/search`.
  It returns the viewer's own id or `None`, and there is deliberately **no
  fallback to another account**.

**What the SPA is told** is `/api/auth/me`
([api/authorization.md](../api/authorization.md#get-apiauthme-extended)).
`AuthContext.jsx` exposes `has()`, a plain membership test over `permissions`,
and `hasFeature()` over `features`.

`ProtectedRoute`'s `requireAuth` prop gates on `username` rather than on a
permission. No route uses it: `/plan`, `/completions` and `/settings` ask
`permission="self.list"`; `/seasonal`, `/seasonal/:seasonal_id` and
`/future-releases` ask any ordinary `media_type.*`, since each has a catalogue
version for a viewer without a list; `/statistics` asks `view.statistics`.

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
destroy the sharing that makes them worth having. `cache.bump()` clears all
three — one that cleared only the first would leave an edited mode or a pruned
denial live until restart — and advances `cache.generation()`, which the cover
route's cache below keys its validity on.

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

A library page fires a hundred or more `GET /api/covers/...` at once. If each
resolved its own viewer, that would be three to six queries before the ones
about the image itself, each holding a worker thread and a pooled connection,
and ordinary API requests would queue behind the images. So
`routers/covers.py` depends on `cover_viewer.get_cover_viewer` instead of
`get_viewer`, which keeps the resolved viewer **and** its precomputed
`hidden_labels` / `hidden_gated` for **5 seconds**. Every other route still
resolves on every request, so no route that writes ever sees a cached viewer.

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

| Routes | Gate | Reference |
|---|---|---|
| `/api/roles*` | `admin.authz` | [api/authorization.md](../api/authorization.md#apiroles--admin) |
| `/api/users*` | `admin.authz` | [api/accounts.md](../api/accounts.md#apiusers--admin), [access modes](../api/authorization.md#put-apiusersidaccess-modes--admin-adminauthz) |
| `/api/access-modes*` | `admin.authz` | [api/authorization.md](../api/authorization.md#apiaccess-modes--admin-adminauthz) |
| `GET /api/content-labels/` | `admin.authz` **or** `manage.catalog` | [api/authorization.md](../api/authorization.md#apicontent-labels) |
| `GET` / `PUT /api/content-labels/{entry,collection,franchise,series}/...` | `manage.catalog` | the same |

- The role editor's grid is built from `GET /api/roles/catalog`, never mirrored
  in the SPA. It offers five families only: content labels and field groups are
  left out, because a role cannot express "minus this label" — permission
  resolution is a union.
- `ContentLabelResponse` carries no `permission` field: a label is not a
  permission, and no role holds one.
- A collection and a series have no gated-type rule, because neither has a type.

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
account may perform". A pipeline's object set is every entry, and it is the
*operation* that refuses to run against a subset, because a partial Backup is
not a smaller version of the job.

### Guards on users (`app/routers/users.py`)

The status code and message of each refusal is
[api/accounts.md](../api/accounts.md#apiusers--admin). What is refused, and why
where it is not obvious:

- Deleting or disabling your own account.
- Deleting the admin account. Together with its fixed role, this is what keeps
  an installation administrable; there is no count of administering accounts.
- Giving the admin account a mode, and changing its role or a shared account's
  role.
- Deleting a shared account; disabling it is allowed. Setting its password is
  allowed too — the admin is the only one who can, since the role cannot hold
  `self.password`.
- Editing a pending registration: it is approved or declined.
- Giving any account a role but `user` or `super` (`ASSIGNABLE_ROLE_NAMES`).
- Switching a feature on for an account that is not `user` or `super`.
  Switching one off is always allowed, and a role change between `user` and
  `super` keeps them.
