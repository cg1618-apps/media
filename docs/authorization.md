# Authorization (RBAC)

Last verified: 2026-12-13

## Pages

| Page | Holds |
|---|---|
| [Roles](authorization/roles.md) | what each role may do, and the locked grants |
| [Access modes](authorization/access-modes.md) | what each mode lets a session see, editing, assigning and switching them |
| [Permission catalog](authorization/permissions.md) | every permission, shared accounts, feature switches, the role seed |
| [Field gating and personal fields](authorization/field-gating.md) | field groups, ratings, favourites |
| [Viewer resolution and admin routes](authorization/viewer.md) | `get_viewer`, its caches, what gates the admin routes |
| [Visibility enforcement](authorization/enforcement.md) | how hidden records are refused, and every covered surface |
| [Shared records and gated types](authorization/shared-and-gated.md) | records several media entries share; the gated types |
| [Write binding and note scope](authorization/writes-and-notes.md) | what a write may name, note scopes, accepted residuals |
| [Guests and the admin account](authorization/guests.md) | what a guest sees; why admin holds no user data |
| [Authorization tests](authorization/tests.md) | which test proves what |

## What this is for

A **role** is a named bundle of **permissions**. Every request resolves to a
viewer with exactly one role, and the read routes narrow what they return to
what that role may see. Permissions are declared in code; only their
**grants** live in the database.

**There are TWO axes, and they answer different questions.**

- The **role** answers *what kinds of operation may this account perform* —
  read, edit the catalogue, run a pipeline, change authorization. It holds
  `admin.*`, `manage.*`, `media_type.*` and `self.*`.
- The **access mode** answers *which objects can those operations reach in
  this session*. It shows content labels and field groups, and nothing
  else. The four modes, and what each shows, are fixed in code.

Effective access = (the role's permissions) applied to (the active mode's
object set, minus the account's denials). An account has one role and a
**mode ceiling and default** (`users.mode_ceiling`, `users.mode_default`): the
four modes are ordered `safe < normal < borderline < unrestricted`
(`seed_modes.MODE_ORDER`), the account may switch to any mode at or below its
ceiling, and a login lands in its default. The two axes are disjoint **by
construction**: what a mode shows is derived in code from its place in the
mode order and stored nowhere, so there is nowhere `manage.catalog` could be
put on a mode, and no
helper exists that would let code ask the role axis an object question. That
is what lets the owner's own account sit in a narrow mode and actually be
narrowed. **No role is exempt from either axis**: `Viewer.has()` is a set
membership test for every role, the admin's included, and the object axis
narrows every viewer.

Entries and the three grouping tiers — collections, franchises and series —
are hidden with **content labels** (`nsfw`, `ecchi`,
`erotica` and the three gated types' labels) that never name a role: a *mode*
shows a label or does not, and a session whose mode does not show it never
learns the thing exists. The labels are code too
(`app/services/rbac/labels.py`); the admin attaches them, and nobody creates,
renames or deletes one in the app. A label on a group cascades **down** the
tree by a read-time join: on a **collection** it hides the collection, its
franchises, their series and every entry under them; on a **franchise**, the
franchise, its series and its entries; on a **series**, the series and its
entries. Nothing cascades up or sideways. The role seed is deliberately
permissive — the guest role holds every ordinary media type — so an admin
narrows the role axis by *removing* grants. The mode axis is fixed, and an account is
narrowed below its mode with per-account denials.

Related: [authentication.md](authentication.md) (login, cookie),
[data-model.md](data-model.md) (tables), [api.md](api.md) (routes),
[Why it is built this way](#why-it-is-built-this-way), and
[notes/decisions/](notes/decisions/README.md) for the rest.

## Tables

| Table | Purpose | Notable columns / constraints |
|---|---|---|
| `role` | one named bundle of permissions | `name` unique — exactly the five in `ROLE_NAMES`, each read by name, none renamed, created or deleted through the API — `label`, `description`, `sort_order`. No flag makes a role hold anything beyond its `role_permission` rows |
| `role_permission` | one grant | `role_id` FK → role (`CASCADE`), `permission` string; unique `(role_id, permission)` |
| `content_label` | the row for one code-defined label (`app/services/rbac/labels.py`), kept as the foreign-key target of the four tables below | `system_id` and `key` (unique) only — name, description and order are read from the code by key; `gated_labels.ensure_labels` inserts a missing row on every start |
| `media_content_label` | one label on one entry | `media_id` FK → `media.system_id` (`CASCADE`), `label_id` FK → content_label (`CASCADE`), `position`; unique `(media_id, label_id)`. A label on a deleted entry is cleaned up by the database |
| `franchise_content_label` | one label on one franchise | `franchise_id` FK → `franchise.system_id` (`CASCADE`), `label_id` FK → content_label (`CASCADE`), `position`; unique `(franchise_id, label_id)`. A second table rather than a nullable owner pair on the one above: a pair could name both owners or neither, and nothing in the database would say which was meant |
| `collection_content_label` | one label on one collection | the same shape: `collection_id` FK → `collection.system_id` (`CASCADE`), `label_id` FK → content_label (`CASCADE`), `position`; unique `(collection_id, label_id)` |
| `series_content_label` | one label on one series | the same shape: `series_id` FK → `series.system_id` (`CASCADE`), `label_id` FK → content_label (`CASCADE`), `position`; unique `(series_id, label_id)` |
| `access_mode` | one named ceiling on what a session may reach | `key` unique, `label`, `description`, `sort_order` (orders the API's list only — what a mode shows and the order enforcement uses follow `seed_modes.MODE_ORDER` in code), `is_system`. There is **no** column for the anonymous policy: a logged-out visitor resolves `safe` by key |
| `users.mode_ceiling`, `users.mode_default` | the widest mode the account may use, and where a login lands | mode **keys**, nullable, default `normal` / `normal`. `ck_users_mode_keys` (each NULL or one of the four), `ck_users_mode_pair` (both NULL or both set), `ck_users_mode_default_within_ceiling` (the default ranks at or below the ceiling, by `array_position` over the order). Keys rather than `access_mode` ids: the order is defined on keys, and a key survives a Pull where a per-database uuid does not |
| `user_access_mode_denial` | one item this account does NOT get, in any mode it uses | `user_id` → users (`CASCADE`), and exactly one of `label_id` / `field_group_key`, enforced by `ck_denial_names_one_thing`; unique `(user_id, label_id)` and `(user_id, field_group_key)`. **Subtraction only** — there is no grant counterpart and there must not be one: the ceiling is an upper bound, so an account's reach is always a subset of its active mode's |
| `users.role_id` | the user's role | FK → role (`RESTRICT`), NOT NULL. `users.role` is not a column: it is a read-only `column_property` over `role.name` (bottom of `app/models/__init__.py`), because `auth.py` returns the name on login and mints it as a JWT claim |

Models: `app/models/system.py` (`Role`, `RolePermission`, `User`),
`app/models/content_label.py` (`ContentLabel`, `MediaContentLabel`,
`CollectionContentLabel`, `FranchiseContentLabel`, `SeriesContentLabel`),
`app/models/access_mode.py` (`AccessMode`, `UserAccessModeDenial`).

**No table records what a mode shows.** It is derived from the mode's key and
the code, so there is no column in which `manage.catalog` or `admin.authz`
could be stored against a mode, and "a mode scopes objects, it never grants
powers" is a property of the schema rather than a rule a reviewer has to
remember.

Labels are deliberately **not** rows in `media_tag`: that table is keyed to
`system_option` and written by the Fill/backfill pipelines, so a pipeline run
could silently change who sees an entry.

All five tables travel between machines on the `Content Label`, `Media
Content Label`, `Franchise Content Label`, `Collection Content Label` and
`Series Content Label` sheet tabs. They are the only tables whose absence
from the sheet fails **open** — a Pull All would restore every entry and
group unlabelled, i.e. visible — so treat a Backup as part of labelling work,
not an afterthought. The `Content Label` tab travels because its uuids are
what the four assignment tabs cite; a row whose key the code does
not name is skipped and reported, and a known label's name and description are
the code's whatever the sheet says. `role` and
`role_permission` have no tab: `ensure_rbac_seed` recreates the five roles
anywhere, but a grant removed by hand is per-machine. See
[google-sheets.md](external-sources/google-sheets.md#sheet-tab-registry-tabspy).

## Admin UI

| Page | File | What it does |
|---|---|---|
| Roles | `frontend/src/pages/admin/Roles.jsx` | the five roles, no create or delete; checkbox grid per family from `/api/roles/catalog`, locked cells drawn disabled, so the `admin` row — locked in every cell — draws wholly disabled with no Save button; each role's list entry counts its grants; a box shows the permission's label only, not the catalog's description, and the selected role's heading shows its stored `description`, if any |
| Users | `frontend/src/pages/admin/Users.jsx` | create users, reset passwords, delete (not an admin or shared row); the Access column is a read-only summary (`<ceiling> / <default>`, `(narrowed)` with denials, `No mode (admin)`, and each feature switch that is on); every edit is in the row's **Edit** dialog: the role (User or Super; an admin or shared account's role is text), the password, the request limit, the four feature switches (Quotes & memes, Favourites, Music status, Mod status) on a `user` or `super` account, and the ceiling, the default (offered only up to the ceiling) and the denials (the ceiling's own items) on every account but the admin, shared ones included |
| Content Labels | `frontend/src/pages/admin/ContentLabels.jsx` | the read-only label reference: name, key, description, a chip per mode that shows the label, "also carries NSFW", and entry, collection, franchise and series counts. Reached by `admin` and `super` (`<ProtectedRoute anyPermission>`), from the Note section of the nav |
| Access Modes | `frontend/src/pages/admin/AccessModes.jsx` | one card per mode, narrowest first: editable name and description, `user_count`, and the derived labels and field groups read-only |
| Label picker | `frontend/src/components/forms/ContentLabelPicker.jsx` | rendered **once** on Add and once on Modify (not in the per-type tabs); on Add the parent holds the selection and `PUT`s after create, mirroring the credits control |
| Field groups | — | **No page exists.** Their contents are `FIELD_GROUPS` in code, and the lowest mode that shows each is `FIELD_GROUP_LOWEST_MODE`; `/access-modes` shows which modes show them, read-only. See [Changing which columns a group hides](authorization/field-gating.md#changing-which-columns-a-group-hides--code-only). |

What an admin can change from the browser, and what needs a commit:

| | Browser | Code |
|---|---|---|
| who holds a permission | `/roles` | |
| a mode's name and description | `/access-modes` | |
| which content labels exist, and the lowest mode that shows each | | `labels.py` |
| which modes exist, and their order | | `seed_modes.py` |
| which entries carry a label | Add / Modify | |
| which columns a field group hides | | `field_groups.py` |
| which field groups exist | | `field_groups.py` |
| which media types and permission families exist | | `permissions.py`, the registry |

Some blocks the SPA hides itself, asking `useAuth().has(...)` for a key
`/api/auth/me` already carries. The component is named in JSX, not declared anywhere server-side.
Where the server already blanks the value there is nothing to ask —
`ScoreBlock.jsx` drops its "Last updated" figure on a null timestamp, so the
component stays presentational. Either way this is cosmetic; every gate that
matters is enforced server-side.

## Why it is built this way

- **RBAC over tiers.** A fixed ladder (guest < member < admin) cannot express
  "sees anime but not the studio pages" without a new tier per combination;
  named permissions, granted per role, can.
- **401, not 403.** The SPA handles one error shape; and a 403 would confirm
  the resource exists. Hidden data is 404.
- **Content labels, not `media_tag`.** Tags are descriptive vocabulary that
  pipelines write; access control must not be something a Fill run can change.
- **Permissions in code, grants in DB.** Code branches on the exact string, so
  the string cannot be renamed out from under it (same rule as Tier 1 options).
- **Per-request resolution, not JWT claims.** Revocation is immediate; the
  cache pays for it.

## Rules not to break

### Five ways of asking, and a sixth would be a smell

Every new surface should say which of these it uses rather than invent
another:

| Gate | Question | Answer when it fails |
|---|---|---|
| `require_admin_authz` / `require_manage_catalog` / `require_manage_pipelines`, the four admin-page gates (`require_manage_announcements`, `_options`, `_images`, `_resources`), and the seven `require_view_*` (`_studio`, `_publisher`, `_person`, `_character`, `_search`, `_random_picker`, `_statistics`) | do you hold this one capability? | 401 |
| `require_permission(name)` | do you hold this one grant? | 401 |
| `get_current_user_id` | is there an **account** at all? | 401 |
| `require_feature(name)` (`features.py`) | does your **account** have this feature switched on? | 401 |
| `viewer_user_id(viewer)` / `acting_user_id(db, viewer)` | who are you, if anyone? | `None`, never an error |

The third is the one people forget exists. It asks for a person rather than a
permission, and `/api/plan-next` and `/api/seasonal` take it *alongside* their
`self.list` gate, because they need the id to scope a row and not merely proof
of a session.

### The rules

- **Permissions live in code, grants in the database.** A permission naming no
  code is an inert grant and is rejected: check `catalog(db)` before minting a
  name, and look for an existing one that already means it.
- **Fail closed.** `resolve_viewer` never raises; anything unresolvable is the
  guest role holding nothing.
- **`cache.bump()` on every grant write**, and on every write to an account,
  a mode or a label row. Permissions resolve per request so revocation is
  immediate; the caches are process-local, and the cover route's viewer cache
  also expires on its own after 5 seconds.
- **The SPA mirrors no vocabulary.** `/api/roles/catalog` is served, which is
  why the role editor renders the whole `self.*` family with no frontend
  change. Keep that property.
- **One error shape.** **401 means you may not do this kind of thing** — a
  capability failure, which is what `require_permission` answers and the one
  shape the SPA handles. **404 means this object is not yours to see** —
  the object axis, answered in the same words a genuinely absent row gets.
  **The one 403 in the app is `POST /api/auth/login`'s**, for a pending or
  disabled account that gave the right password (`app/routers/auth.py`); no
  gate answers 403, and adding one "for clarity" is the
  failure this rule exists to prevent: a 403 confirms the row exists exactly
  as surely as a 200 does. `app/routers/note.py` carries the comment saying so
  at the site that most invites one.
- **Test with two accounts.** Any per-user surface needs a two-account test:
  with one account, a write landing on another account's list and a filter
  that cross-joins `user_media_list` across every account both pass.
- **"Nobody is asking" is not "asked, and has nothing."** `attach_list_fields`
  returns early for a `user_id` of `None` rather than filling in the type's
  default status, because a default status is a claim about a person.
- **A class-level read path cannot know the viewer.** A `column_property` is a
  scalar subquery: it cannot take a viewer, so anything per-user needs a read
  path that does — `attach_list_fields` is the worked example. A unique
  constraint over per-user rows has to change in the same commit as the read
  path, because relaxing it alone turns a loud database refusal into a silent
  loss.
- **Per-user data has to cross machines.** A new per-user table needs a
  `username` column on its sheet tab, and Pull's header filter drops any
  parsed key the sheet's header row did not carry.
