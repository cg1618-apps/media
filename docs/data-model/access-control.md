# Access control

Last verified: 2026-12-16

## `role`

A named bundle of permissions. Permissions themselves are Python constants
(`app/services/rbac/permissions.py`); only the grants are data. Model: `Role`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `name` | String | no | | UNIQUE, indexed. Exactly five rows — `admin`, `super`, `user`, `guest`, `shared` (`permissions.ROLE_NAMES`) — each read by name; no route creates, renames or deletes one. |
| `label` | String | no | | |
| `description` | Text | yes | | One line shown under the role's heading on `/roles`; NULL shows nothing. `shared` and `admin` carry one, `guest`, `user` and `super` none. Written when `ensure_rbac_seed` creates a missing role and otherwise only by `PATCH /api/roles/{id}`. |
| `sort_order` | Integer | no | `0` (server default) | |
| `created_at` / `updated_at` | DateTime | yes | now | |

## `role_permission`

One permission granted to one role. `permission` is a plain string validated
against the computed catalog on write (`permissions.catalog(db)`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `role_id` | UUID | no | | FK `role` ON DELETE CASCADE, indexed |
| `permission` | String | no | | `<family>.<key>` for a family in `PERMISSION_FAMILIES` — `admin.authz`, `manage.<key>`, `media_type.<key>`, `self.<key>`, `view.<key>`. Content labels and field groups are not permissions |
| `created_at` | DateTime | yes | now | |

Constraint: `uq_role_permission` UNIQUE (`role_id`, `permission`).

## `users`

Login accounts. Model: `User`. **There is no `role` column**: the role is
`role_id`, with `User.role` mapped on as a read-only `column_property`
over `role.name` so login can return it and mint it as a JWT claim.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | UUID | no | uuid4 | PK (named `id`, not `system_id`) |
| `username` | String | no | | UNIQUE, indexed. Also unique **ignoring case**: `uq_users_username_lower` is a unique index over `lower(username)`, so `Kai` and `kai` cannot both exist, and it is the index login's lowercased lookup uses. A new name passes `validate_new_username` (lowercase `[a-z0-9_-]{3,32}`, no `admin` or `guest` inside it); stored names are not re-checked |
| `hashed_password` | String | no | | bcrypt. Never travels on Sheets |
| `role_id` | UUID | **no** | | FK `role.system_id` ON DELETE **RESTRICT**, indexed |
| `is_installation_owner` | Boolean | **no** | `false` (server default) | Whose rows a Sheets restore and the Calculate pipeline file under when nobody is logged in - `installation_owner_id()`. At most one account holds it. [Notes](#the-installation-owner) |
| `status` | String | **no** | `active` (server default) | `pending` / `active` / `disabled`, CHECK `ck_users_status`. Only `active` can sign in or hold a session. [Notes](#status-and-session_version) |
| `session_version` | Integer | **no** | `0` (server default) | The revocation counter; incrementing it ends every session the account holds. [Notes](#status-and-session_version) |
| `open_request_limit` | Integer | yes | | How many **open** requests the account may hold at once; NULL is no limit. CHECK `ck_users_open_request_limit_non_negative` (≥ 0). [Notes](#open_request_limit) |
| `mode_ceiling` | String | yes | `normal` (server default) | The widest access mode the account may use: a mode **key**. [The mode pair](#the-mode-pair) |
| `mode_default` | String | yes | `normal` (server default) | The mode a login lands in; at or below the ceiling. |
| `feature_quotes_memes` | Boolean | **no** | `false` (server default) | The **quotes and memes** switch: the quote and meme reads, and the Quotes and Memes sections of a detail page, ask it |
| `feature_favourites` | Boolean | **no** | `false` (server default) | The favourites switch: whether the account keeps favourite quotes and memes ([`user_favorite`](personal-data.md#user_favorite)). |
| `feature_music_status` | Boolean | **no** | `false` (server default) | The music status switch: whether the account sees and sets the music statuses on note rows. |
| `feature_mod_status` | Boolean | **no** | `false` (server default) | The mod status switch: whether the account sees and sets a mod's status on note rows. |

### The installation owner

`is_installation_owner` is **not a permission** and not on any request path.
Partial unique index `ix_one_installation_owner` over a constant, so at most one
account in the table holds it and any number hold false.

It is data rather than a name in code so that moving the collection to another
account is a row edit, and so the answer travels between the two machines on the
Sheets `Users` tab (`parse_user_from_sheet` names it explicitly, because that
parser is a projection and not a column sweep).

**Never true on an admin-role account**: `/api/users` cannot produce one, Pull
restores an admin row without it, boot clears it, and `installation_owner_id()`
passes such a holder over - see
[authorization/guests.md](../authorization/guests.md#the-admin-account-holds-no-user-data).

### `status` and `session_version`

- Login answers 403 for `pending` and `disabled` after a correct password, and
  `resolve_viewer` reads their tokens as the guest. `pending` is a registration
  awaiting approval; `disabled` is set and cleared on `/users`. Travels on the
  Sheets `Users` tab for `active` and `disabled`.
- A login token carries `session_version` as `sv`, and a token whose `sv`
  differs resolves as the guest. It is incremented, always through
  `revoke_sessions()`, when a reset is spent, the account is disabled, or the
  admin sets the password. **Never travels** on Sheets: it is this machine's
  count.

### `open_request_limit`

Set to the role's default when the account is created or changes role (15 for
`user`, 10 for `shared`, NULL otherwise) and adjustable on the Users page; never
enforced, and never settable, for `super`. Travels on the Sheets `Users` tab; a
sheet with no header for it leaves the local value alone.

### The mode pair

- `mode_ceiling` is ranked by `seed_modes.MODE_ORDER` (`safe < normal <
  borderline < unrestricted`) and written by
  `services/rbac/modes.py::set_mode_ceiling`. A key rather than an `access_mode`
  id: the order is defined on keys, and a key survives a Pull where a
  per-database uuid does not.
- NULL together with `mode_default` is no mode - the account resolves the empty
  object set. An `admin`-role account is always NULL / NULL, re-asserted on
  every boot (`seed.ensure_admin_accounts_modeless`).
- Three CHECK constraints hold the pair, so a hand edit or a Pull cannot break
  it: `ck_users_mode_keys` (each NULL or one of the four keys),
  `ck_users_mode_pair` (both NULL or both set) and
  `ck_users_mode_default_within_ceiling` (the default's `array_position` in the
  order is at most the ceiling's).
- Both travel on the Sheets `Users` tab: a sheet with neither header leaves the
  local pair alone on an update and gives an inserted account `normal` /
  `normal`, and a pair the constraints would refuse is skipped and reported
  rather than rolling back the tab.

### The feature switches

The four `feature_*` columns are the **per-account feature switches**
(`USER_FEATURE_NAMES` in `app/models/system.py`, read through
`services/rbac/features.py`). Only a `user` or `super` account may hold one, and
no role holds a feature without it: `PATCH /api/users/{id}` refuses switching
one on anywhere else with 409, and `held_features` asks the role as well as the
column, so a value a Pull stores on a shared account opens nothing. They are
columns rather than a table so they travel on the Sheets `Users` tab: a blank
cell is false, a sheet with no header for one leaves the local value alone on an
update, and an inserted account gets false.

### What a user row does not have

No timestamps. Relationship `role_ref` (joined load). Virtual `role`. There
is no visibility flag: everything per user is private to its account.

What each of the five roles holds:
[authorization/roles.md](../authorization/roles.md#what-each-role-and-mode-holds).

## `account_code`

The one-time codes behind password reset links and invite links. Model: `AccountCode` (`app/models/account_code.py`); minted and
spent only through `app/services/domain/account_codes.py`. See
[reset links](../authentication/accounts.md#reset-links) and
[invite links](../authentication/accounts.md#invite-links-and-registration).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `purpose` | String | no | | `invite` / `reset`, CHECK `ck_account_code_purpose` |
| `code_hash` | String | no | | UNIQUE. **SHA-256** hex of the code, which is 32 random bytes (`secrets.token_urlsafe(32)`) and is never stored. A fast hash, because the code is high-entropy; it is the column a code is looked up by |
| `user_id` | UUID | yes | | FK `users.id` ON DELETE **CASCADE** (`fk_account_code_user`), indexed. The account a reset link resets - CHECK `ck_account_code_reset_has_user` requires it on a `reset` row |
| `created_by_id` | UUID | yes | | FK `users.id` ON DELETE **SET NULL** (`fk_account_code_created_by`). Who issued it; null from the CLI |
| `created_user_id` | UUID | yes | | FK `users.id` ON DELETE **SET NULL** (`fk_account_code_created_user`). The account a spent invite created. Its own column because it needs the opposite rule to `user_id`: declining a registration deletes the account, and the invite must survive it still spent |
| `created_at` | DateTime (tz) | no | | |
| `expires_at` | DateTime (tz) | no | | `created_at` + 24 hours |
| `spent_at` | DateTime (tz) | yes | | Null until spent |

Issuing a reset link deletes the account's **unspent** reset rows in the same
transaction, so a newer link stops an older one working. Spent and expired
rows are kept. No Sheets tab: a code means nothing on the other machine.

## The access-mode tables

The **object axis**. A role
answers *what may this account do*; an access mode answers *which objects can
those operations reach in this session*. Full reasoning:
[authorization.md](../authorization.md).

Models: `app/models/access_mode.py`.

### `access_mode`

One named ceiling on what a session may reach.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `key` | String | no | | UNIQUE, indexed |
| `label` | String | no | | |
| `description` | Text | yes | | |
| `sort_order` | Integer | no | `0` | **UI only** — orders the API's list and nothing else. What a mode shows, and the order a ceiling ranks modes by, follow its key's place in `seed_modes.MODE_ORDER`, defined on the four keys in code |
| `is_system` | Boolean | no | `false` | Marks the four modes the seeder maintains |
| `created_at` / `updated_at` | DateTime | yes | now | |

**What a logged-out visitor resolves to is not stored**: it is the `safe` mode,
looked up by key (`services/rbac/modes.py::resolve_mode`), and a missing `safe`
row gives them the empty set rather than everything. A column here could be
moved to a wider mode by a restore or a hand-edit, which would publish every
labelled entry to the internet while looking like an ordinary edit.

Four modes exist (`safe`, `normal`, `borderline`, `unrestricted`), all
`is_system`; `ensure_access_mode_seed` creates a missing one and nothing else
creates or deletes one. The rows exist because the API names a mode by its id
(`/api/access-modes`, `POST /api/auth/access-mode`); an account holds its
ceiling and default by key.

**What a mode shows is not stored.** `cache.mode_sets` derives its content
labels and field groups from the mode's key: `MODE_ORDER` in
`app/services/rbac/seed_modes.py` orders the four, each label and field group
names the lowest mode that shows it, and a mode shows everything at or below
it. `unrestricted` shows every `content_label` row. So there is no table in
which `manage.catalog` could be stored against a mode, and "a mode scopes
objects, it never grants powers" is a property of the schema rather than a
rule a reviewer has to remember. See
[authorization/access-modes.md](../authorization/access-modes.md#access-modes--which-objects-those-operations-reach).

### `user_access_mode_denial`

One item this account does NOT get, in any mode it uses.

| Column | Type | Null | Description |
|---|---|:-:|---|
| `system_id` | UUID | no | PK |
| `user_id` | UUID | no | FK `users.id` CASCADE |
| `label_id` | UUID | yes | FK `content_label.system_id` CASCADE |
| `field_group_key` | String | yes | |
| `created_at` | DateTime | yes | Taipei time, Python default |

`ck_denial_names_one_thing` — exactly one of `label_id` / `field_group_key` is
set, mirroring the constraint on `note`'s owner columns. Plus
UNIQUE `(user_id, label_id)` and `(user_id, field_group_key)`.

**Subtraction only.** There is no grant counterpart and there must not be one:
the ceiling is an upper bound, so an account's reach is always a subset of its
active mode's, which is what makes the ceiling on the user list a trustworthy
upper bound. A denial hangs off the account, so it applies in every mode the
account switches to, and only something the ceiling shows can be denied:
`set_mode_ceiling` deletes the denials a lowered ceiling no longer shows.
