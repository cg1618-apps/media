# What each role and mode holds

Last verified: 2026-12-13

Rules: [access](../business-logic/access/roles-and-visibility.md#roles-and-permissions).

The role matrix below is the seed — what `ensure_rbac_seed` creates on a
fresh database ([Role seed](permissions.md#role-seed)). Its free cells are
editable afterwards (`/roles`), so an established installation can differ from
it; read the rows, do not assume them.

The mode matrix is not a seed. It is code, and every database shows the same:
[Access modes](access-modes.md#access-modes--which-objects-those-operations-reach).

## Roles — what an account may DO

Columns are the five roles, and there are exactly five: `ROLE_NAMES` in
`permissions.py`. No route creates or deletes a role; an admin edits a role's
label, description, sort order and free grants, and nothing else. No role is
root: every role, `admin` included, holds exactly its grant rows.

| Permission | `guest` | `shared` | `user` | `super` | `admin` |
|---|---|---|---|---|---|
| `media_type.anime`, `anime-movie`, `movie`, `tv-show`, `cartoon`, `manga`, `book`, `comic`, `game` (the nine ordinary types) | yes (as seeded) | yes (as seeded) | yes (as seeded) | **locked on** | **locked off** |
| `media_type.h-comic`, `h-game`, `hentai` (the three gated types) | **locked off** | **locked off** | **locked on** | **locked on** | **locked off** |
| `view.studio`, `view.publisher`, `view.person`, `view.character` | — (free choice) | — (free choice) | — (free choice) | **locked on** | **locked off** |
| `view.search` | — (free choice) | — (free choice) | yes | **locked on** | **locked off** |
| `view.random_picker` | **locked off** | **locked on** | **locked on** | **locked on** | **locked off** |
| `view.statistics` | **locked off** | **locked on** | **locked on** | **locked on** | **locked off** |
| `self.list` | **locked off** | **locked off** | yes | **locked on** | **locked off** |
| `self.personal_notes` | **locked off** | **locked off** | yes | **locked on** | **locked off** |
| `self.requests` | **locked off** | **locked on** | **locked on** | **locked on** | **locked off** |
| `self.password` | **locked off** | **locked off** | **locked on** | **locked on** | **locked off** |
| `manage.catalog` | **locked off** | **locked off** | **locked off** | **locked on** | **locked off** |
| `manage.pipelines` | **locked off** | **locked off** | **locked off** | **locked on** | **locked on** |
| `manage.requests` | **locked off** | **locked off** | **locked off** | **locked on** | **locked on** |
| `manage.announcements`, `manage.options`, `manage.images`, `manage.resources` (the admin's pages) | **locked off** | **locked off** | **locked off** | **locked on** | **locked on** |
| `admin.authz` | **locked off** | **locked off** | **locked off** | **locked off** | **locked on** |

- **"As seeded" is what a fresh database gets.** The seed derives the
  ordinary `media_type.*` grants from `MEDIA_TYPE_KEYS` minus the gated
  types, but it tops up only a role holding nothing, so on an established
  database an ordinary media type added later reaches `super` (locked on) and
  not `guest`, `shared` or `user` until an admin grants it. It never reaches
  `admin`, whose row is fixed.
- **The gated types are locked, not chosen**: on for `user` and `super`, off
  for `guest` and `shared`, reconciled on every boot. Holding one shows
  nothing outside `unrestricted` — the type's label is what hides it from a
  narrow session (see [Gated types](shared-and-gated.md#gated-types)) — so the lock decides only
  who *could* see the type in a mode that carries its label: a member could,
  an anonymous visitor or a shared login never.
- **The four entity keys start off for every role but `super`.** A fresh
  database seeds `guest`, `shared` and `user` without them, so entity names
  render as plain text for everyone but `super` until an admin ticks a kind
  on, per role, on `/roles`.
- **`admin` holds exactly seven permissions, and nothing on its row is a
  choice** (`ADMIN_FIXED_PERMISSIONS` in `permissions.py`). So the admin
  account reads and writes no catalogue, keeps nothing personal, and files no
  requests — it handles them, through `manage.requests`. A permission or a
  media type added later reaches it only by a change to that set. See
  [The admin account holds no user data](guests.md#the-admin-account-holds-no-user-data).
- **The four admin-page keys** — `manage.announcements`, `manage.options`,
  `manage.images`, `manage.resources` — gate the admin's own pages apart
  from `manage.catalog`, so that reaching them writes no catalogue row.
- **`shared`, `user` and `super` are derived, not restated**:
  `default_shared_permissions()` and `default_user_permissions()` build on
  `default_guest_permissions()`, and `default_super_permissions()` on the
  user set, so a media type added later reaches all four at once.
- **`view.*` is what separates a member's reading from a guest's** - see
  [What a guest sees](guests.md#what-a-guest-sees). The free ones are a choice
  on `guest` rather than locked off: opening search or the entity pages to the
  public is an administrator's call, not a safety rule.
- **No role holds a content label or a field group.** Neither family is in
  `catalog()`, so neither can be granted here — they are the other axis.

### Locked grants

A cell the matrix marks **locked** is not an administrator's to decide; every
other cell is a free choice. `permissions.locked_permissions(role_name)`
returns `(locked_on, locked_off)` for one role: what it must hold and what it
may never hold. `admin` and `super` have no free cell at all.

**One table, three readers:**

- `RoleResponse` serves `locked_on` / `locked_off`, so the editor draws those
  boxes disabled.
- `PUT /api/roles/{id}/permissions` answers **409** to a payload that holds a
  locked-off grant or drops a locked-on one.
- `ensure_rbac_seed` reconciles every stored grant set on start, adding a
  missing locked-on grant and dropping a locked-off one. A deliberate removal
  of a *free* grant survives a restart; a locked one does not, because it was
  never anyone's to remove.

Why each lock is where it is:

- **`admin.authz` is grantable to nothing.** Only the `admin` role holds
  it, and that role's row is fixed: handing out the permission to
  change who may do what, through the very page that governs it, is how an
  installation loses control of itself.
- **`guest` can only view.** Every anonymous request resolves to it, so a
  `self.*` grant would hand one shared list to the whole internet, and any
  `manage.*` grant would hand an anonymous visitor the collection.
- **`super` means everything except changing authorization.** That gap is why
  authorization, catalogue and pipelines are separate permissions.
- **A member always files requests and never handles them**: the inbox reads
  every account's requests, so it is not a member's.
- **`user` always holds `self.password`.** A member who could not change their
  own password would have to ask the admin every time.
- **`user` never writes the catalogue.** Writing the catalogue is what makes
  an account `super`.
- **`user` never runs a pipeline**, because one Pull All rewrites every row the
  sheet carries.
- **`shared` files requests and reads, and nothing else.** Several people sign
  in to one shared account, so whatever it held, all of them would. It keeps
  no list and no personal notes — they would be everyone's — and it cannot
  change its own password, because one person changing it would lock out
  everyone else using the login; the admin sets it on `/users`. Quotes and
  memes are not a permission at all but a per-account switch, which a shared
  account can never hold
  ([Per-account feature switches](permissions.md#per-account-feature-switches)).
- **A name outside the five gets everything locked off.** No such role can
  exist (no route creates one); should one appear anyway, a lock table must not hand a
  stranger the free choices.

## What each role can DO

What one permission opens is the [permission catalog](permissions.md). What
does not follow from a single cell of the matrix:

| Action | Who, and why |
|---|---|
| browse the library lists, detail pages, and the collection, franchise, series and order pages | whoever holds the media type; never `admin` |
| read Future Releases | any ordinary `media_type.*`: everyone but `admin` |
| read Completions | `self.list`, so `user` and `super`: it is built from an account's own list |
| read quotes and memes | an account with the `quotes_memes` switch, so only a `user` or `super` |
| switch their own access mode | `shared`, `user`, `super`. A guest has no account and `admin` has no mode. Widening a shared account needs the shared password |
| read their own account settings — username and role | any account, through the API. The SPA's `/settings` route asks `self.list`, so it is not drawn for `shared` or `admin` |
| restore accounts, content labels and label assignments on a Pull | `admin` only. A `super` may Pull, and those six tabs are skipped |
| label an entry, a collection, a franchise or a series | `super` only (`manage.catalog`) |
| read the label reference, `/content-labels` | `super` and `admin` (`manage.catalog` **or** `admin.authz`) |
| review the pending source values on Alias Review | `super` and `admin` (`manage.options`); an option itself is written on the forms under `manage.catalog`, so by `super` only |
| create accounts, set a role, assign modes, disable or enable an account, issue a reset link, rename an access mode or edit its description | `admin` only (`admin.authz`) |

- **Nobody creates, renames or deletes a content label, or creates, deletes
  or regrants an access mode.** Both are code; see
  [Access modes](access-modes.md#access-modes--which-objects-those-operations-reach).
- **A capability refusal is 401, never 403**, so the SPA sees one error shape.
  An *object* refusal is 404 — a hidden entry answers exactly as an absent one.
