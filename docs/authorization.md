# Authorization (RBAC)

Last verified: 2026-12-09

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

## What each role and mode holds

Rules: [access](business-logic/access.md#roles-and-permissions).

The role matrix below is the seed — what `ensure_rbac_seed` creates on a
fresh database. It is editable afterwards (`/roles`), and the seeder **tops up
only a role holding nothing at all**, so a grant an admin removed is never
handed back on restart. An established installation can therefore differ from
it; read the rows, do not assume them.

The mode matrix is not a seed. It is code, and every database shows the same.

### Roles — what an account may DO

Columns are the five roles, and there are exactly five: `ROLE_NAMES` in
`permissions.py`. No route creates or deletes a role; an admin edits a role's
label, description, sort order and free grants, and nothing else. Every
role, `admin` included, holds exactly its grant rows: no role is root, and
nothing short-circuits `Viewer.has()`.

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
  narrow session (see [Gated types](#gated-types)) — so the lock decides only
  who *could* see the type in a mode that carries its label: a member could,
  an anonymous visitor or a shared login never.
- **The four entity keys start off for every role but `super`.** A fresh
  database seeds `guest`, `shared` and `user` without them, so entity names
  render as plain text for everyone but `super` until an admin ticks a kind
  on, per role, on `/roles`.
- **Locked means that cell is not an admin choice** — see
  [Locked grants](#locked-grants) below. Saving a locked-off grant answers
  **409**, and so does a save that drops a locked-on one.
- **`admin` holds exactly seven permissions, and nothing on its row is a
  choice** (`ADMIN_FIXED_PERMISSIONS` in `permissions.py`): `admin.authz`,
  `manage.pipelines`, `manage.requests` and the four admin-page keys. Every
  other cell — `manage.catalog`, every `media_type.*`, every `view.*`, every
  `self.*` — is locked off. So the admin account reads and writes no
  catalogue, keeps no list, plan queue, season ratings, game copies or
  personal notes, and files no requests — it handles them, through
  `manage.requests`. A permission or a media type added later reaches it
  only by a change to that set. See
  [The admin account holds no user data](#the-admin-account-holds-no-user-data).
- **The four admin-page keys** — `manage.announcements`, `manage.options`,
  `manage.images`, `manage.resources` — gate the admin's own pages apart
  from `manage.catalog`, so that reaching them writes no catalogue row.
  `super` holds all four by lock; `user`, `guest` and `shared` never do.
- **`shared`, `user` and `super` are derived, not restated**:
  `default_shared_permissions()` and `default_user_permissions()` build on
  `default_guest_permissions()`, and `default_super_permissions()` on the
  user set, so a media type added later reaches all four at once.
- **`view.*` is what separates a member's reading from a guest's.** `guest`
  holds none of the seven as seeded, so a logged-out visitor reads the libraries and the
  pages they lead to and nothing around them - see
  [What a guest sees](#what-a-guest-sees). The family is a free choice on
  `guest` rather than locked off: opening search or the entity pages to the
  public is an administrator's call, not a safety rule.
- **No role holds a content label or a field group.** Neither family is in
  `catalog()`, so neither can be granted here — they are the other axis.

#### Locked grants

Some cells of the role grid are not an administrator's to decide.
`permissions.locked_permissions(role_name)` returns
`(locked_on, locked_off)` for one role: what it must hold and what it may
never hold. A permission in neither set is a free choice.

| Role | Locked ON | Locked OFF | Left to decide |
|---|---|---|---|
| `admin` | `admin.authz`, `manage.pipelines`, `manage.requests`, `manage.announcements`, `manage.options`, `manage.images`, `manage.resources` (`ADMIN_FIXED_PERMISSIONS`) | everything else | nothing |
| `super` | everything except `admin.authz` | `admin.authz` | nothing |
| `guest` | — | `admin.*`, `manage.*`, `self.*`, the three gated `media_type.*`, `view.random_picker`, `view.statistics` | the nine ordinary `media_type.*`, the other `view.*` |
| `shared` | `self.requests`, `view.random_picker`, `view.statistics` | `admin.*`, `manage.*`, `self.list`, `self.personal_notes`, `self.password`, the three gated `media_type.*` | the nine ordinary `media_type.*`, `view.studio`, `view.publisher`, `view.person`, `view.character`, `view.search` |
| `user` | `self.requests`, `self.password`, `view.random_picker`, `view.statistics`, the three gated `media_type.*` | `admin.authz`, `manage.catalog`, `manage.pipelines`, `manage.requests`, `manage.announcements`, `manage.options`, `manage.images`, `manage.resources` | `self.list`, `self.personal_notes`, the nine ordinary `media_type.*`, `view.*` |
| any other name | — | everything | nothing |

- **`admin.authz` is grantable to nothing.** Only the `admin` role holds
  it, locked on, and that role's row is fixed: handing out the permission to
  change who may do what, through the very page that governs it, is how an
  installation loses control of itself.
- **The `admin` row has no free cell.** Its two sets cover the whole
  vocabulary, so the editor draws every box on it disabled, a `PUT` that
  changes anything on it answers **409**, and the boot reconciliation tops
  it up to its seven grants and drops any other. It stores them as grant
  rows, like every role.
- **`user` never holds the admin's pages.** `manage.announcements`,
  `manage.options`, `manage.images` and `manage.resources` are locked off,
  so a member does not read `/resources`.
- **`guest` can only view.** Every anonymous request resolves to it, so a
  `self.*` grant would hand one shared list to the whole internet, and any
  `manage.*` grant would hand an anonymous visitor the collection.
- **`super` means everything except changing authorization**, so there is
  nothing on that role to tick or untick at all.
- **A member always files requests and never handles them.** Filing is fixed
  for `user`; the inbox reads every account's requests, so it is not a
  member's.
- **`user` always holds `self.password`.** A member who could not change their
  own password would have to ask the admin every time.
- **`user` never writes the catalogue.** Writing the catalogue is what makes
  an account `super`, so `manage.catalog` is locked off for `user`, and the
  boot reconciliation drops it from a stored `user` grant set.
- **`shared` files requests and reads, and nothing else.** Several people sign
  in to one shared account, so it keeps no list and no personal notes — they
  would be everyone's — and it cannot change its own password, because one
  person changing it would lock out everyone else using the login; the admin
  sets it on `/users`. It holds the Random Picker (`view.random_picker`,
  locked on) and Statistics in its catalogue version (`view.statistics`,
  locked on), and reads Future Releases, which asks only a catalogue read;
  Completions is built from an account's own list, which it has none of.
  Quotes and memes are not a permission at all but a
  per-account switch, which a shared account can never hold ([Per-account
  feature switches](#per-account-feature-switches)).
- **The gated types follow the kind of viewer, not the admin's taste.** A
  member holds all three and a guest or shared role none, on every boot; the
  nine ordinary types stay a free choice for all three roles.
- **A name outside the five gets everything locked off.** No such role can
  exist (migration `f1i2veroles45` removed every other name and no route
  creates one); should one appear anyway, a lock table must not hand a
  stranger the free choices.
- **One table, three readers.** `RoleResponse` serves `locked_on` /
  `locked_off`, so the editor draws those boxes disabled; `PUT
  /api/roles/{id}/permissions` refuses a payload that disagrees; and `ensure_rbac_seed` reconciles every stored grant set on
  start, adding a missing locked-on grant and dropping a locked-off one. The
  seed rule that tops up only a role holding nothing at all still governs
  everything else, so a deliberate removal of a *free* grant survives a
  restart. A locked one does not, because it was never anyone's to remove.

### Access modes — which OBJECTS those operations reach

The four modes are `MODE_ORDER` in `app/services/rbac/seed_modes.py`,
narrowest first. Each content label (`CONTENT_LABELS` in
`app/services/rbac/labels.py`) and each field group
(`FIELD_GROUP_LOWEST_MODE`) names the **lowest mode that shows it**, and a mode
shows everything whose lowest mode is at or below it. Nothing about it is
stored: `cache.mode_sets()` derives both sets from the mode's key. A mode shows
content labels and field groups and nothing else, so there is nowhere
`manage.catalog` could be put on one.

| Item | `safe` | `normal` | `borderline` | `unrestricted` |
|---|---|---|---|---|
| rank in `MODE_ORDER` | 0 | 1 | 2 | 3 |
| `sort_order` (UI only) | 30 | 20 | 10 | 0 |
| what a logged-out visitor gets | **always** | — | — | — |
| `nsfw`, `ecchi` | — | yes | yes | yes |
| `erotica` | — | — | yes | yes |
| `hentai`, `h-game`, `h-comic` | — | — | — | yes |
| a `content_label` row the code does not name | — | — | — | yes |
| `field_group.sources_restricted` | — | yes | yes | yes |

- **Each mode contains the one below it, by construction.** A ceiling only
  means something if moving up the order never loses anything, and deriving
  every set from one order is what guarantees it. That is why no route edits
  what a mode shows: a mode's name, description and `sort_order` are
  adjustable on `/access-modes`; its key, its place in the order and its sets
  are not.
- **`unrestricted` shows every label ROW**, not only the six the code names.
  The two are the same once the migration and `ensure_labels` have run; the
  difference is that a row nobody expected stays reachable in the widest mode
  and hidden in every other — fail-closed everywhere but the mode that means
  "everything". A key that is not one of the four modes shows nothing.
- **The four mode rows exist to carry what is adjustable** — the name,
  description and `sort_order` — and because a session's mode claim names a
  row by id. An account names modes by **key** (`mode_ceiling`,
  `mode_default`), and `ck_users_mode_keys` keeps those columns to the four.
  `ensure_access_mode_seed` creates a missing row and never overwrites a name
  or description; nothing else creates or deletes one. They are created with
  `sort_order` 0 (`unrestricted`) to 30 (`safe`), which orders the API's list
  and nothing else.
- **The six labels are code.** `content_label` rows still exist, as the
  foreign-key target of `media_content_label`, the three group join tables
  (`collection_content_label`, `franchise_content_label`,
  `series_content_label`) and the label denials, and hold only an id and a
  key: every reader (the picker, the chips, `/api/content-labels`) takes a
  label's name, description and order from the code by key.
  `gated_labels.ensure_labels` inserts a missing label on every start, in
  Sync and after a Pull, and never rewrites or deletes a row. A row the code does not name is the migration's to handle
  (`l1a2belcode3`), which deletes it when nothing cites it and otherwise
  stops, naming it. An `access_mode` row whose key is not one of the four is
  deleted outright: `ck_users_mode_keys` means no account can be using one.
- **A label that brings `nsfw` is stored together with `nsfw`** — not
  implied. Each label says in the code whether it brings it (`brings_nsfw` in
  `app/services/rbac/labels.py`; today `ecchi`, `erotica`, `hentai`, `h-game`
  and `h-comic` all do), and `app/services/domain/label_rules.py` is the one
  place the rule is applied; every write path goes through it. The label PUT
  adds `nsfw` beside a first such label and answers **422** to a set that
  drops `nsfw` while one stays (dropping every label at once is fine); the
  gated auto-label attaches `nsfw` beside the type's label when that label
  brings it; and the invariant pass after a
  Pull and in Calculate (`enforce_gated_label_invariants`) adds it wherever a
  row arrived without it.
  It never hides anything new: `nsfw` is shown from `normal`, and every label
  that brings it is hidden at or below it. The reference says so per label
  (`also_carries`).
- **A label and its Label tag are kept in step on an entry, both
  ways** (`app/services/domain/label_tags.py`). `nsfw`, `ecchi` and
  `erotica` each have a tag (`tag` in `labels.py`): NSFW, 輕微色情, 擦邊肉番.
  On the nine types with the Label field, the entry label PUT rewrites the
  entry's label tags to match, and a `PUT /api/credits/...` naming
  `tags.label` rewrites its labels to match, so **a tag edit changes who can
  see the entry** - both are `manage.catalog` writes, gated on the entry.
  The `nsfw` rule runs through it: 輕微色情 alone attaches `ecchi` and `nsfw`
  and stores the NSFW tag, and dropping NSFW while 輕微色情 or 擦邊肉番 stays
  is a 422 that writes nothing. Only the entry's own labels have tags; the
  groups and the gated types have no Label field. After a Pull of a
  Label-field entry tab or `Media Content Label`, and in the invariant pass,
  `reconcile_label_tags` brings the tags back in step **with the label
  winning**, since the label decides visibility and a sheet's tag column is
  a copy.
- **An account has a ceiling.** It may use every mode ranked at or below
  `users.mode_ceiling`, and what it reaches in the active one is that mode's
  sets minus the account's `user_access_mode_denial` rows. A denial hangs off
  the account, so it applies in **every** mode the account uses, and it may
  only name something the ceiling shows; there is no grant counterpart, so
  the effective set is always a subset of the column above. Both columns NULL
  is **no mode**: the account resolves the empty set.

**Effective access is the two read together.** `super` in `safe` can write the
catalogue but cannot see a labelled entry to write it, which is the whole
reason the axes are separate. The admin account has **no mode** — ceiling and
default both NULL, re-asserted on every boot by
`seed.ensure_admin_accounts_modeless` — so it resolves the empty object set,
and even a route that forgot a permission check shows it no catalogue row.

### What each role can DO

The matrix above is the grants; this is what holding one means.

| A viewer may… | `guest` | `shared` | `user` | `super` | `admin` |
|---|---|---|---|---|---|
| browse entries of a type — the library lists and detail pages, collection, franchise, series and order pages | yes | yes | yes | yes | **never** |
| open the pages of one entity kind, and follow the links to them: studios (`view.studio`), publishers (`view.publisher`), people, seiyuu among them (`view.person`), characters and their identities (`view.character`) | — (seeded off) | — (seeded off) | — (seeded off) | yes | **never** |
| search (`view.search`) | — | — | yes | yes | **never** |
| open the Random Picker and read its saved defaults (`view.random_picker`) | **never** | **always** | **always** | **always** | **never** |
| open Statistics and read its catalogue counts (`view.statistics`) | **never** | **always** | **always** | **always** | **never** |
| read Future Releases (any ordinary `media_type.*`) | yes | yes | yes | yes | **never** |
| read Completions (`self.list`) | — | **never** | yes | yes | **never** |
| read and edit the site-wide Resources page (`manage.resources`) | **409 if granted** | **409 if granted** | **409 if granted** | **always** | **always** |
| read quotes and memes, and the Quotes and Memes sections of a detail page (the account's `quotes_memes` switch) | — | **never** | per account | per account | **never** |
| switch their own access mode | — (no account) | yes — widening needs the shared password | yes | yes | **never** — it has no mode |
| keep a list row — status, rating, progress | — | **never** | yes | yes | **never** |
| keep a plan queue | — | **never** | yes | yes | **never** |
| write their own highlights and other personal notes, their own highlight group order on an h-comic or h-game, and their own values on catalogue note rows - collected, beaten, completion, my value, the NG reset (`self.personal_notes`) | — | **never** | yes | yes | **never** |
| rate a season | — | **never** | yes | yes | **never** |
| keep their own game copies, in a game's or h-game's Copies section (`self.list`) | — | **never** | yes | yes | **never** |
| rate a collection, franchise, series, character, person, studio or publisher, set a tier's expectation, rate and remark on a book unit (`self.list`) | — | **never** | yes | yes | **never** |
| read their own account settings — username and role | — (no account) | through the API; the SPA's `/settings` route asks `self.list`, so it is not drawn | yes | yes | yes, through the API; the SPA's `/settings` route asks `self.list`, so it is not drawn for `admin` |
| change their own password (`self.password`) — the admin sets its own, and a shared account's, on `/users` | — | **never** | **always** | **always** | **never** |
| write a personal note — a review or a 個人筆記 Personal Notes row | — | **never** | yes | yes | **never** |
| file a request or report, and read and edit their own (`self.requests`) | — | **always** | **always** | **always** | **never** |
| handle requests — the inbox: mark done or declined, reopen, delete (`manage.requests`) | **409 if granted** | **409 if granted** | **409 if granted** | **always** | **always** |
| mark an entry or a group 待補充 Needs Work, and read the Needs Work page, marks the session may see (`manage.requests`) | **409 if granted** | **409 if granted** | **409 if granted** | **always** | **always** |
| write the catalogue — entries, groups, people, credits, relations, orders, a game's choice graph, quotes, memes, catalogue notes - the 備註 remark among them - form and picker defaults (`manage.catalog`) | **409 if granted** | **409 if granted** | **409 if granted** | **always** | **never** |
| write, edit and remove announcements (`manage.announcements`) | **409 if granted** | **409 if granted** | **409 if granted** | **always** | **always** |
| read the Note pages' inventories — System Options, Alias Conversion, External APIs — and review the pending source values on Alias Review (`manage.options`); an option itself is written on the forms under `manage.catalog` | **409 if granted** | **409 if granted** | **409 if granted** | **always** | **always** |
| manage the image library, `/images` (`manage.images`) | **409 if granted** | **409 if granted** | **409 if granted** | **always** | **always** |
| run a pipeline — Backup, Pull, Fill, Replace, Calculate | **409 if granted** | **409 if granted** | **409 if granted** | **always** | **always** |
| restore accounts, content labels and label assignments on a Pull | — | — | — | **no** — those six tabs are skipped | yes |
| change what a role holds | **409 if granted** | **409 if granted** | — | — | **always** |
| create accounts, set a role, assign modes, disable or enable an account, issue a reset link | **409 if granted** | **409 if granted** | — | — | **always** |
| label an entry, a collection, a franchise or a series | **409 if granted** | **409 if granted** | **409 if granted** | **always** | **never** |
| read the label reference, `/content-labels` (`manage.catalog` **or** `admin.authz`) | **409 if granted** | **409 if granted** | **409 if granted** | **always** | **always** |
| rename an access mode or edit its description | **409 if granted** | **409 if granted** | — | — | **always** |

- **Nobody creates, renames or deletes a content label, or creates, deletes
  or regrants an access mode.** Both are code; see
  [Access modes](#access-modes--which-objects-those-operations-reach).
- **`super` is the row to read down.** Everything catalogue-shaped is yes and
  everything authorization-shaped is `—`; that gap is why authorization,
  catalogue and pipelines are three named permissions. None of it is editable —
  [Locked grants](#locked-grants).
- **`admin` is its mirror.** Everything authorization-shaped, the pipelines,
  the inbox and its own pages are **always**; every catalogue read and write
  and everything personal is **never**. Nothing in its column is editable
  either.
- **A capability refusal is 401, never 403**, so the SPA sees one error shape.
  An *object* refusal is 404 — a hidden entry answers exactly as an absent one.
- **`guest` cannot hold any of these**: granting one answers **409**, because
  every anonymous request resolves to that role. Nor can it hold `self.*` — it
  has no account to own rows in.
- **`shared` cannot hold any of these either**, for the same reason as
  `guest`: several people use one shared login, so whatever it held, all of
  them would.
- **`user` holds none of this block.** Writing the catalogue is what makes an
  account `super`; handling requests reads every account's requests; and
  running a pipeline is refused because one Pull All rewrites every row the
  sheet carries, accounts and role assignments included.

### What each mode lets a session SEE

Same reading for the object axis: the matrix above is what a mode shows,
this is what showing it means.

| Item | Without it, a session… | `safe` | `normal` | `borderline` | `unrestricted` |
|---|---|---|---|---|---|
| a content label | never learns an entry carrying that label exists — absent from lists, search, relations, orders, quotes and memes, 404 on its detail page | none | `nsfw`, `ecchi` | adds `erotica` | every label row |
| `field_group.sources_restricted` | gets a source list with the `restricted` bucket missing | **—** | yes | yes | yes |

Which fields each group covers is [Field groups](#field-groups); it is not
restated here, or the two copies drift.

- **Every database shows the same.** The labels and their lowest modes are
  code, so what a mode shows does not depend on the machine it is asked on.
- **Withheld fields are absent, not blanked**, in the API and the UI both: no
  `—` placeholder, because a placeholder announces what it conceals.
- **An account's ceiling is an upper bound, and its denials sit under it.**
  What a session reaches is the active mode's column above minus that
  account's denials, in every mode it uses; there is no grant counterpart.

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

## Permission catalog (code)

`app/services/rbac/permissions.py`. A permission is `<family>.<key>`.

There is no bare `admin` permission. Administration is split into named
permissions, so an account can administer *who* may do what without also being
handed the catalogue, or vice versa:

| Name | Meaning | Source of keys |
|---|---|---|
| `admin.authz` | may **change who may do what** — roles, accounts, each account's mode ceiling, default and denials, and the access modes' names and descriptions | `ADMIN_PERMISSION_KEYS` in `app/services/rbac/permissions.py` |
| `manage.catalog` | may **write the catalogue** — entries, groups, people, credits, relations, orders, a game's choice graph, quotes, memes, catalogue notes, form and picker defaults, and **which labels an entry or a group carries** | `MANAGE_PERMISSION_KEYS` in the same module |
| `manage.pipelines` | may **run a pipeline** — Backup, Pull, Fill, Replace, Calculate | `MANAGE_PERMISSION_KEYS` in the same module |
| `manage.requests` | may **handle requests** — the request inbox: read every account's requests, set their status, delete them — and **the 待補充 Needs Work marks**: mark an entry or a group as not complete yet, change or clear the mark, and read the Needs Work page (every route on `/api/needs-work`) | `MANAGE_PERMISSION_KEYS` in the same module |
| `manage.announcements` | may **write, edit and remove the announcements** (`/api/announcements` writes; the list is public) | `MANAGE_PERMISSION_KEYS` in the same module |
| `manage.options` | may read **the Note pages** — System Options, Alias Conversion, External APIs: `GET /api/options/entity-records` and `GET /api/constants/external-apis` - and use **the Alias Review page**: every route on `/api/aliases` - the pending source values, their count, the blocked values, and the map, new option, block and unblock actions. Those actions write aliases, option scopes, new options in an alias category and the tags they resolve to, so the admin, who holds no `manage.catalog`, can settle what a source's genres become ([systems/aliases.md](systems/aliases.md)). Every `/api/options` write stays `manage.catalog`'s, the key of the Add and Modify forms where an option is written | `MANAGE_PERMISSION_KEYS` in the same module |
| `manage.images` | may use **the image library** — every route on `/api/images` — and **edit a person's gallery of works**: upload, caption, reorder and remove on `/api/person/{id}/work-images` (reading it is `view.person`'s) | `MANAGE_PERMISSION_KEYS` in the same module |
| `manage.resources` | may **read and edit the site-wide Resources page** — every route on `/api/resources`, reads included | `MANAGE_PERMISSION_KEYS` in the same module |

The last four are `ADMIN_PAGE_PERMISSIONS`: the admin's own pages beyond
accounts and pipelines, each on its own key rather than `manage.catalog` so
that reaching them writes no catalogue row. The admin and `super` hold all
four; no other role can.
| `media_type.<key>` | may see any entry of that type; keys are hyphenated (`media_type.tv-show`) | `MEDIA_TYPE_KEYS` in `app/utils/media_resolver.py` |
| `self.<key>` | may **write** your own rows of that kind — `self.list`, `self.personal_notes`, `self.requests` — or change your own password, `self.password` (`PUT /api/account/password`) | `SELF_PERMISSION_KEYS` in `app/services/rbac/permissions.py` |
| `view.<key>` | may **read** one part of the site beyond the libraries and their detail pages — see the table below | `VIEW_PERMISSION_KEYS` in `app/services/rbac/permissions.py` |

Content labels and field groups are not in this catalog: they are the object
axis, decided by the session's access mode, and no role holds one.
`/api/auth/me` still lists the session's field groups in `permissions` as
`field_group.<key>` strings beside the role's permissions, so the SPA asks one
`has()` for either; labels are not published at all.

The `view` family, as the role editor labels it (`VIEW_PERMISSION_LABELS`):

| Permission | Label | Gates |
|---|---|---|
| `view.studio` | View Studios | every read on `/api/studio`. In the SPA: the studio library and pages, and studio names on other pages rendered as links rather than plain text |
| `view.publisher` | View Publishers | every read on `/api/publisher`. In the SPA: the publisher library and pages, and publisher names rendered as links |
| `view.person` | View People | every read on `/api/person`, `?role=` included. In the SPA: the person library (seiyuu are found there under its Type filter), person pages, and staff, author and voice-cast names rendered as links |
| `view.character` | View Characters | every read on `/api/character` and `/api/character-identity`. In the SPA: the character library, character and identity pages, character and identity names rendered as links, and the Characters tab on franchise and series pages |
| `view.search` | Search | `GET /api/search/`. In the SPA: the nav search and `/search` |
| `view.random_picker` | Random Picker | `GET /api/random-picker-defaults/{mode}`. In the SPA: every `/random` route and the Random Picker nav row. Locked per role: on for `super`, `user` and `shared`, off for `guest` and `admin` - no other key draws that line but `view.statistics` |
| `view.statistics` | Statistics | `GET /api/statistics/catalogue`. In the SPA: the `/statistics` route and the Statistics nav row. Locked per role as `view.random_picker` is: on for `super`, `user` and `shared`, off for `guest` and `admin` |

Each read route depends on `require_view_studio`, `require_view_publisher`,
`require_view_person`, `require_view_character`, `require_view_search`,
`require_view_random_picker` or `require_view_statistics` (`resolver.py`) **per route, not on the router**, so a write on the same router answers to
`manage.catalog` alone and a role holding that is not also required to hold
the read.
The seven keys are independent:
a role may hold any subset the locks allow. The four entity keys are `ENTITY_VIEW_KEYS`, one
per kind, so an admin can open the people pages and keep the character pages
closed, say.

`manage.pipelines` is separate from `manage.catalog` because the two carry
very different blast radii: an account can fix a typo on an entry without being
able to rewrite every row the sheet carries with a Pull All. `/api/auth/me`'s
`is_admin` flag, which 394 call sites across the SPA read as "may this person
edit the catalogue", means `manage.catalog` — so it is true for `super` and
**false for the admin account**, which holds no `manage.catalog`. A control
that belongs to the administrator asks the admin's own key through `has()`
instead: the genuinely authorization-shaped screens (`Roles.jsx`, the users
page, `ContentLabels.jsx`) ask for `admin.authz`, and the admin's pages ask
their `manage.*` key. See [Roles](#roles) for the
`super` role this makes possible — every catalogue capability, none of the
authorization one.

The two **Autofill & update** buttons sit on different keys. On a media
detail page it is the single-entry Replace, `POST
/api/data-control/replace/{type}/{id}`, under the data-control router's
`manage.pipelines`; the button is drawn by `isAdmin`. On a studio, person or
character page it is `POST /api/{kind}/{system_id}/autofill`, gated exactly
as that entity's `PUT` — `manage.catalog` and the shared-record visibility
check — because it runs the fill a save already runs.

`self` is the odd family out and deliberately so: every other family answers
"may you *see* this", and this one answers "may you *write* your own". It is
also the only family whose keys are constants rather than derived, because each
one names a router dependency — a `self.<key>` with no route behind it would be
an inert grant.

`static_catalog()` is the half knowable without a database; `catalog(db)` adds
the label half. Writes to `PUT /api/roles/{id}/permissions` validate every
name against `catalog(db)` and reject unknown ones with **422**, so a grant
naming nothing is never stored. `split_perm()` partitions on the first dot so
hyphenated keys survive.

### Roles

Exactly five roles exist, `ROLE_NAMES` in `app/services/rbac/permissions.py`.
`app/services/rbac/seed.py::ensure_rbac_seed` creates them, and the app reads
all five by name - the lock table keys on every one, and the request limit on
`user`, `shared` and `super` (`app/services/domain/requests.py`). No route
creates, renames or deletes a role:

| Name | `sort_order` | Holds |
|---|---|---|
| `guest` | 0 | `default_guest_permissions()` — the nine ordinary media types, and nothing else. Field groups are the mode axis, not this one |
| `shared` | 25 | `default_shared_permissions()` — guest's set plus `self.requests`, `view.random_picker` and `view.statistics` |
| `user` | 50 | `default_user_permissions()` — guest's set plus the three gated types, `view.search`, `view.random_picker`, `view.statistics`, and `self.list`, `self.personal_notes`, `self.requests` and `self.password`. Not the four entity keys, which start off |
| `super` | 75 | `default_user_permissions()` plus the four entity keys, `manage.catalog`, `manage.pipelines` and `manage.requests`, and the four admin-page keys by lock on the first boot — every catalogue capability, deliberately **not** `admin.authz` |
| `admin` | 100 | `ADMIN_FIXED_PERMISSIONS`, by lock: `admin.authz`, `manage.pipelines`, `manage.requests`, `manage.announcements`, `manage.options`, `manage.images`, `manage.resources`, and nothing else |

`super` is the helper account the named permissions make possible: it can
write the catalogue and run pipelines without being able to touch roles,
accounts or content labels. Its grants are real rows, inspectable on
`/roles` — as every role's are, `admin`'s included.

`shared` is the role of the two shared accounts, `shared-normal` and
`shared-borderline` — see [Shared accounts](#shared-accounts). It holds no
gated type: they are locked off for it, as for guest, and its fixed mode
(`normal` or `borderline`) would hide their entries through their label
anyway.

`default_user_permissions()` is *derived* from `default_guest_permissions()`
rather than restated, so a media type added later reaches both roles at once.
The `user` role is four ideas and not a subsystem: guest reads, the `view.*`
reads a guest lacks, write-own-list, write-own-personal-notes. Catalogue writes stay behind
`require_manage_catalog`, so granting this role adds **no catalogue-write
surface**.

The same `if not held:` top-up rule applies to every role: the seed
grants the defaults only to a role holding nothing at all, so a permission an
admin deliberately removed is never handed back on the next restart.

Migration `m2a1users` seeds the role for a database that already has its
schema. It copies **this installation's** guest grants rather than recomputing
the defaults, so an admin who narrowed guest gets a `user` role narrowed the
same way. Migration `v1i2ewperms34` adds the `view.*` grants of its day to an
existing `user` role, since the seed's top-up never reaches a role that
already holds something; `super` gets them from the lock reconciliation on the
next start.
Migration `h1i2ghlights3` deletes every `view.personal` grant: the key is
gone from the vocabulary, so the seed and the lock reconciliation never mint
it again.
Migration `s1w2itches345` gives `view.studio`, `view.publisher`,
`view.person` and `view.character` to every role that held the single
entity key they replace, so an established database shows the same pages it
did; it also reconciles the gated types to their locks and grants any of the
nine ordinary types missing from `guest`, `user`, `shared` or `super` once
([notes/decisions/2026-11-03-per-role-and-per-account-switches.md](notes/decisions/2026-11-03-per-role-and-per-account-switches.md)). Migration `a1d2minroot45` writes
the admin role's seven grants as rows and deletes any other it holds, drops
`role.is_root`, and sets every `admin`-role account's ceiling and default to
NULL. It moves no data: a personal row owned by an `admin`-role account is
logged and left.

`self.personal_notes` is what `app/routers/note.py` requires of every
personal-scope note write - the six highlight sections among them - what
`app/routers/me_highlights.py` requires of
`PUT /api/me/highlight-group-order/{media_id}`, and what
`app/routers/game_choice.py` requires of a done mark or personal note on a
block or edge of a game's choice graph
([systems/game-choices.md](systems/game-choices.md)), and what
`PUT /api/notes/{note_id}/mark` and `POST /api/notes/ng-reset` require of a
viewer's own values on catalogue note rows. See [Note scope](#note-scope)
below.

### Shared accounts

Two accounts several people sign in to: `shared-normal` and
`shared-borderline` (`SHARED_ACCOUNTS` in `seed.py`). Each is created at its
own mode — ceiling and default both `normal`, or both `borderline` — and from
then on its ceiling and default are the admin's to set on `/users`, like any
account's.

`ensure_shared_accounts(db)` runs in the lifespan on every boot, after the
role, mode and label seeds it depends on:

- **A missing account is created** with role `shared`, an **unusable
  password** (`UNUSABLE_PASSWORD_HASH`, which nothing verifies against),
  `open_request_limit` 10 (`DEFAULT_REQUEST_LIMITS`) and status `active`. No
  password is in `.env` or the code: the admin sets each one on `/users` when
  handing the account out, and until then nobody can sign in to it.
- **The role is re-asserted on every boot**, whatever a Pull or a hand edit
  left: it is `shared`.
- **What is the admin's is left alone**: the password, the status, the
  request limit and the mode. An account left with no mode at all, which
  would see nothing, is put back at its seeded mode.

They travel on the Users tab like any account, with their ceiling and
default. A Pull onto a database with no `shared` role skips the row, as for
any unknown role, and reports it.

`/users` refuses what would undo them: their role cannot be changed and they
cannot be deleted (disabling is allowed) — see
[Guards on users](#guards-on-users-approutersuserspy). Their mode is not
fixed: the account switches within its ceiling like any other
([Switching mid-session](#switching-mid-session-post-apiauthaccess-mode)). A reset link is
never issued for one ([authentication.md](authentication.md#reset-links)).

### Per-account feature switches

A **feature** is a setting on one ACCOUNT, not a permission on its role: two
`user` accounts can differ in whether they read quotes and memes.
`app/services/rbac/features.py` is what they mean; each is a boolean column on
`users` (`feature_<name>`, see [data-model.md](data-model.md#users)), false
by default.

| Feature | Column | Gates |
|---|---|---|
| `quotes_memes` | `feature_quotes_memes` | every read on `/api/quote` and `/api/meme` (`require_feature_quotes_memes`). In the SPA: `/quote`, `/meme`, their nav rows, and the Quotes and Memes sections of a detail page |
| `favourites` | `feature_favourites` | the account's own favourite quotes and memes: without it `is_favorite` reads false on every quote and meme, the `is_favorite` filter finds nothing, and `PUT /api/me/favorites/{kind}/{id}` is **401**. In the SPA: the star on a quote or meme row and the Favorites filter |
| `music_status` | `feature_music_status` | the music statuses on note rows - each song's and each song list's status, and the Control Center's Music To Track - absent without it (see "Granted features" under the notes rules) |
| `mod_status` | `feature_mod_status` | a mod's status on note rows, absent without it, the same way |

- **Only a `user` or `super` account holds one** (`FEATURE_ROLE_NAMES`).
  `PATCH /api/users/{id}` answers **409** to switching one on for any other
  account, and every role change that route makes stays inside those two
  roles, so a stored switch never outlives the role that could hold it.
- **The gate asks the role as well as the column.** `held_features(user)`
  counts a column only on a `user` or `super` account, so a switch that a
  Pull restores onto a shared account from a hand-edited Users tab opens
  nothing.
- **No role holds a feature without its account's switch.** The admin
  account can never be switched on, so it reads no quotes or memes.
- **One answer, two readers.** `/api/auth/me` publishes `held_features` as
  `features`, and `require_feature(name)` asks the same function, so the
  SPA's `hasFeature(name)` (`AuthContext.jsx`) cannot disagree with the
  route. A refusal is the same **401** a permission refusal is.
- **Both SPA surfaces ask it.** `<ProtectedRoute feature="quotes_memes">`
  around `/quote` and `/meme` in `App.jsx`, and the `feature` field on those
  rows in `navigation.js`; `NotesContext.jsx` drops the two external sections
  without it, so neither renders nor fetches.
- **They travel on the Users tab** with the rest of the account's settings
  ([google-sheets.md](external-sources/google-sheets.md)). A sheet without a feature's header
  leaves the local value alone.

### Field groups

| Key | Label | What it gates | How |
|---|---|---|---|
| `sources_restricted` | Restricted Sources | `media_source` rows with `bucket='restricted'`, on every media type | the `source_buckets` flavour, `source_buckets=("restricted",)`; filtered inside `attach_sources` before the response is built (not `field_gate.gate()` — see below) |

One group, and it is genuinely object-scoped. The `columns` and `link_fields`
flavours remain as mechanism, used by no group. What is deliberately not a
field group:

- **The `other` source bucket is ungated.** Every viewer, `safe` and a
  logged-out visitor included, gets the other sources.
- **Personal notes are not a field group.** Everything per user is private to
  its account, so there is no read of another account's personal notes for a
  mode to carry. See [Note scope](#note-scope).
- **`credits` is ungated.** Studio, director and the rest are what an entry
  *is*, and nothing withholds them from anyone — not a role permission either.
- **`created_at` / `updated_at` are ungated.** When the catalogue *row* was
  last edited is a fact about the database rather than about the work, and no
  page displays it. Nor does any page print an entry's `system_id`; see
  [The entry id](#the-entry-id).

**`sources_restricted` is withheld in `safe`.**
`FIELD_GROUP_LOWEST_MODE` in `app/services/rbac/seed_modes.py` names `normal`
as its lowest mode, so `safe`, the mode a logged-out visitor resolves, does not
show it, and every wider mode does. The same map is the only place a field
group's modes are decided: `field_groups_shown_in` reads nothing else, so a
group with no entry there is shown by no mode, `unrestricted` included.

**Gating a `media_source` bucket is not the "real columns" copy-and-strip
path described below** — it happens earlier, inside
`services.domain.sources.attach_sources`, because the filter is *partial*: a
viewer gets the `main` and `other` buckets whether or not it holds
`sources_restricted`, so the whole `sources` attribute cannot simply be
blanked. `attach_sources` queries
`media_source` with the withheld buckets excluded and sets `entry.sources` to
the result; `field_gate.gate()` never sees it.

`tests/unit/test_field_groups.py` asserts every declared column and link
field still exists (drift test).

**There is no `ui_block` field.** Nothing in `app/` maps a group to an SPA
component: the server withholds the rows, and the SPA draws what it is given,
with the component named in JSX. A string documenting a mapping the code does
not make is worse than no string, because the next reader changes it and
expects an effect.

#### The entry id

**`system_id` is not gated at all**, and never was. That id is the route
parameter of the page the viewer is already on (`/anime/<system_id>`), as well
as the query cache key, the notes owner and every link out, so withholding it
would break navigation while concealing nothing. This is not a hole — an id is
not a credential here; a hidden entry is protected by `entry_visible`
answering 404, and a viewer can only learn an id for an entry they were
already allowed to see. Removing it from the UI entirely would mean routing on
slugs instead of UUIDs.

No page prints it: a detail page's cover carries no spine strip, so neither
the type label nor the id is drawn beside it.

Withheld fields are **absent, not blanked**, in the UI as well as the API: the
"Last updated" figure is dropped rather than showing `—`, for the same reason
`note.py` drops a withheld section instead of serving an empty card.

#### Changing which columns a group hides — code only

> **There is no admin page for this.** `/roles` decides *who holds* a field
> group; *what a field group contains* is `FIELD_GROUPS` in
> `app/services/rbac/field_groups.py` and changing it is a commit and a deploy.
> This is the same rule as the rest of the catalog — permissions live in code,
> grants live in the database — so a string the code branches on cannot be
> edited out from under it by an admin editing a row. `PUT
> /api/roles/{id}/permissions` validates against `catalog(db)` and answers
> **422** for anything unknown, so a group cannot be invented from the UI
> either.

Edit the `columns` mapping on a group. `ALL` (`"*"`) means every media type;
otherwise key by the **hyphenated** media type. Both forms merge.

```python
"some_group": FieldGroup(
    ...
    columns={ALL: ("some_column",)},   # every type
),
# or, for columns that only exist on some types:
    columns={"anime": ("mal_rank",), "tv-show": ("imdb_rating",)},
```

A new `FieldGroup` entry appears on `/roles` by itself: the editor grid is
built from `GET /api/roles/catalog`, never mirrored in the SPA. No migration —
the vocabulary is code, only the grants are rows. Restart to pick it up.

**Three rules before adding a column.**

1. **It must be `Optional` in that media type's Response schema.** The gated
   response is a copy with the column set to `None`, and FastAPI re-validates
   it against the route's `response_model`. A required field means the route
   answers **500** instead of a blanked entry. `AnimeResponse` was the one
   schema with required timestamps and had to be widened before they could be
   gated at all.
2. **Never gate a column the SPA routes on.** `system_id` is the route
   parameter, the query cache key and the notes owner id; withholding it breaks
   navigation and conceals nothing, since it is the page's own URL.
3. **Check the frontend for a placeholder.** The API blanking a value is the
   gate, but a component that renders `—` in its place still announces that
   something is being withheld. Drop the element instead.

`tests/unit/test_field_groups.py` is a drift test: it fails if a group names a
column or link field that does not exist, so a typo surfaces in CI rather than
as a silent no-op.

**Both edits take effect on deploy, in every database alike.** Adding a column
to an existing group hides it at once in every mode below the group's lowest
mode. Creating a new group needs its entry in `FIELD_GROUP_LOWEST_MODE`;
without one the group is hidden in every mode, which is the safe direction
but a group nobody can see.

## Role guards

What each role is *seeded* with is in [Roles](#roles) above; this is what the
API refuses to let an admin do to one.

| Role | Rules |
|---|---|
| `guest` | Has no user rows; every anonymous or unresolvable request becomes this role. Can hold the nine ordinary `media_type.*` and `view.*` but `view.random_picker` and `view.statistics`, and nothing else — the whole of `admin.*`, `manage.*` and `self.*`, the three gated types, `view.random_picker` and `view.statistics` are locked off → **409** ([Locked grants](#locked-grants)), because that would hand any anonymous caller the ability to administer, write the catalogue, run a pipeline, or keep a list every visitor shares. Cannot be deleted or renamed. |
| `shared` | Held by the two shared accounts only. Files requests and reads; `admin.*`, `manage.*`, `self.list`, `self.personal_notes`, `self.password` and the three gated types are locked off → **409**, `self.requests`, `view.random_picker` and `view.statistics` locked on. Its free cells are the nine ordinary `media_type.*` and the other five `view.*`. Cannot be deleted or renamed. |
| `user` | Cannot be deleted or renamed. Its free grants *can* be edited, and `view.*` plus `self.list` / `self.personal_notes` are the free cells separating it from `guest`. The three gated types are locked on, and `manage.catalog` and the four admin-page keys locked off → **409**. |
| `super` | Its grants are ordinary rows, but every one except `admin.authz` is locked on, so there is nothing on it to edit. Cannot be deleted or renamed. |
| `admin` | Holds exactly `ADMIN_FIXED_PERMISSIONS` as ordinary rows, and every cell of its row is locked — the seven on, the rest off — so a `PUT /permissions` that changes anything on it → **409**. A permission or a media type added later does not reach it. It keeps no list, plan queue, season ratings, game copies or personal notes, and reads no catalogue. Cannot be deleted or renamed. |

Seed: `app/services/rbac/seed.py::ensure_rbac_seed` is idempotent and runs
from both the `r1b2a3c4c5o6_add_rbac_core` migration and the app lifespan
(`app/main.py`), because the API tests build the schema with `create_all` and
never run Alembic. It creates any of the five roles that is missing and
tops up only a role that has *no* grants, so a grant an admin removed is not
handed back on restart.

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
see [What a guest sees](#what-a-guest-sees).

- Reads the `access_token` cookie, decodes the JWT (which carries `sub`,
  `sv` and a decorative `role` and `mode`), loads the user, and **drops it -
  resolving as the guest - unless the account is `active` and the token's
  `sv` equals `users.session_version`** (`session_is_current`; see
  [authentication.md](authentication.md#sessions-and-their-revocation)). Then
  it takes `user.role_ref` or the guest role, and resolves the access mode.
- **Which mode**: the `access_mode` cookie's mode if that cookie holds a live
  override minted for this account, otherwise the mode keyed by the account's
  `mode_default`, read from the database. The login token's `mode` claim is not read. An
  override that is expired, badly signed, minted for another account, or names
  a mode above the account's ceiling counts as no override
  (`resolver.mode_override`), and `/api/auth/me` clears its cookie. See [Switching mid-session](#switching-mid-session-post-apiauthaccess-mode).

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
  ([Per-account feature switches](#per-account-feature-switches));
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
`gated_labels.ensure_label` when it inserts or rewrites a label row; and Pull, after every tab it commits,
because a restore writes `users` and `content_label` straight to the tables
where no router runs. Assigning labels to an entry or a group does not
bump and needs not to: no cache holds which labels an object carries.
**Single-instance caveat:** the cache is process-local, so it is only
correct while the app runs as one process - which it does today, local
development being the only runtime. Self-hosting keeps that shape (one
container behind the tunnel), but any future second worker would serve stale
grants until its own restart and would need a short TTL instead.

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

## Visibility enforcement (`enforcement.py`)

Two gates, always applied together, reading **different axes**: the viewer's
ROLE holds `media_type.<key>` or the whole type disappears; the viewer's
active MODE shows every label the entry carries **and every label on every
group above it**, or the entry disappears. Both run in SQL — filtering in
Python after `limit/offset` would shrink pages and shift the next page's start.

**The group half is a read-time cascade, not a stored copy.** No label row is
written onto anything below a labelled group, so moving an entry, a series or
a franchise changes what hides it at once, and clearing a group's labels
reveals everything it covered. Each tier's condition is built from the one
above it, so the question is spelled once:

| Condition | True when |
|---|---|
| `_collection_hidden(collection_id, hidden)` | the collection carries a hidden label |
| `_franchise_hidden(franchise_id, hidden)` | the franchise carries one, **or** `_collection_hidden` of its `collection_id` |
| `_series_hidden(series_id, hidden)` | the series carries one, **or** `_franchise_hidden` of its `franchise_id`. A series with no franchise answers on its own labels |
| `_hidden_by_label(entry_id, hidden)` | the entry carries one, **or** `_franchise_hidden` of `media.franchise_id`, **or** `_series_hidden` of `media.series_id` |

An entry is asked through its series *in full* — the series' franchise chain
included — as well as through its own franchise. The two normally name the
same franchise; where `media.franchise_id` and `series.franchise_id` disagree,
hiding on either is the direction that cannot leak. Every gate below calls
these conditions — a second spelling is how one of them would end up asking
only part of the question.

| Helper | Use | Behaviour |
|---|---|---|
| `hidden_label_ids(db, viewer)` | building block | ids of labels the viewer's ACTIVE MODE does not carry; `[]` is the common case and every caller short-circuits on it. **No role is exempt** — labels are an object question, and holding a capability does not answer one |
| `apply_entry_visibility(query, model, media_type, db, viewer)` | list routes | `filter(false)` if the type is not held; otherwise `NOT EXISTS` on `_hidden_by_label`: the entry's own labels and every group above it, reached through `media.franchise_id` and `media.series_id` |
| `apply_collection_visibility(query, db, viewer)` / `collection_visible(db, viewer, collection_id)` | collection list and search bucket; collection detail and its writes; the collection assignment routes | `NOT EXISTS` on `_collection_hidden`. A collection has no tier above it, so its own labels are the whole of it; bool callers **404 with their normal not-found message** |
| `apply_franchise_visibility(query, db, viewer)` | franchise list, franchise search bucket | `NOT EXISTS` on `_franchise_hidden` — its own labels and its collection's. No media-type half: a franchise has no type of its own and may hold entries of several |
| `franchise_visible(db, viewer, franchise_id)` | franchise detail and its writes | bool; callers **404 with their normal not-found message** |
| `apply_series_visibility(query, db, viewer)` / `series_visible(db, viewer, series_id)` | series list, search bucket, detail and writes; series-scope plan targets | `NOT EXISTS` on `_series_hidden` — its own labels, its franchise's and that franchise's collection's, reached read-time via `series.franchise_id` |
| `tier_visible(db, viewer, tier_id)` / `require_visible_owner(db, viewer, owner_id, detail)` | note and meme owners | `tier_visible` resolves a collection, franchise or series **from the id**, never from a caller-supplied tier type, and answers True for anything else. `require_visible_owner` is `require_visible_media` plus that tier half, raising the caller's own 404 |
| `apply_owner_visibility(query, db, viewer, *, collection_id_column, franchise_id_column, series_id_column)` / `visible_scope(db, viewer, *, franchise_id, collection_id, series_id)` | orders; the order candidates and the relations scope reads | `apply_owner_visibility` narrows rows owned through three nullable owner columns to those whose owner is visible, each tier with its cascade. `visible_scope` resolves exactly one franchise, collection or series scope to `(franchise_ids, series_ids)`, 404 for a hidden scope, dropping a collection's hidden members; a series resolves to itself and never widens to its franchise |
| `apply_media_visibility(query, db, viewer)` | anything spanning every type at once | The same two gates over the `media` supertable rather than one detail table: the media-type check becomes an `IN` over the types the viewer holds, and the label anti-join is `_hidden_by_label` over `media.system_id`, so the groups above each entry count. `group_counts.py` uses it to count across all twelve types in one query. The query must already select from or join `Media` |
| `entry_visible(db, viewer, media_type, entry_id)` | detail and per-entry sub-routes | bool; callers **404 with their normal not-found message** |
| `filter_visible_pairs(db, viewer, pairs)` | cross-type batches | one query for many `(media_type, id)` pairs. A pair naming a grouping tier passes the media-type half (a tier holds no such permission) and meets the label half as a tier, through that tier's condition above: a `collection`, `franchise` or `series` pair is hidden by its own labels and by every group above it |
| `label_hidden_entry_ids(db, viewer, ids)` | shared-record sub-routes | the ids hidden by a **label** alone, without the media-type half. A person's or character's `/entries` drops these rows whole, group and all, because a label-hidden appearance is a hidden connection; a row withheld only by a type gap is not (see [Shared records](#shared-records)) |
| `drop_hidden_rows(db, viewer, rows, type_attr, id_attr)` | quotes, memes, plan-next | rows are **dropped**, not degraded to `missing=True` (the text itself is the leak; `missing` means "dangling reference, fix it"); rows with no reference are kept |

`viewer=None` returns input untouched everywhere, and that half of the guard
**must stay**: internal callers pass `None` to mean "not a request", and
`_factory._finish(db, entry, viewer=None)` relies on it. No role is exempt:
object scoping lives on the mode axis, which no capability reaches, and
every viewer — the admin included — is narrowed by it. The media-type half
goes through `has()`, because `media_type.*` is a role permission; the admin
holds none, so every type disappears for it.

**404, not 403.** A hidden entry answers exactly as an absent one, so a viewer
cannot enumerate what exists. Admin routes use **401**, never 403, so the SPA
sees one error shape.

### Shared records

People (in every role), characters, studios, publishers and vocabulary values
(`system_option`) are **shared records**: entries point at them, and none of
them carries content labels. They are hidden by what they are connected to,
in
`app/services/rbac/shared_visibility.py`:

> **A shared record is hidden when it has at least one connection and every
> connection it has is hidden.** A record with no connections at all stays
> visible.

A person, a studio and a publisher also carry a **content rating** of their
own (`content_rating`: `normal`, `borderline` or `unrestricted`,
`app/utils/content_rating.py`), and the full rule for them is:

> **A person, studio or publisher is hidden when its content rating is above
> the viewer's active access mode, or when the connection rule hides it.**

The rating does **not** cascade: the entries a record is credited on stay
visible, and simply do not name it. One value,
`shared_visibility.own_hiding(db, viewer)` (`OwnHiding` in
`app/services/rbac/own_hiding.py`), carries the rating to the readers and
writers that name people, studios and publishers on another record's page;
`_hidden_condition` applies it with the connection rule to lists, search,
pickers and covers.

| Rating | Shown as | Lowest mode that shows it |
|---|---|---|
| `normal` (default) | Normal | `safe` — every mode |
| `borderline` | Borderline (15+) | `borderline` |
| `unrestricted` | Unrestricted (18+) | `unrestricted` |

The rating only ever hides: a `normal` record whose every connection is hidden
stays hidden. No role is exempt — an owner in `normal` mode does not see a
`borderline` studio, as no role is exempt from a content label. A viewer with
no resolved mode (`GUEST_FALLBACK`, an unknown key) is treated as `safe`;
`viewer=None` hides nothing. `shared_visibility.hidden_ratings(viewer)` is the
arithmetic, read off `viewer.mode_key` alone, so the cover route's cached
viewer answers it as a fresh one does. A character and a vocabulary value
carry no rating.

Because a person credited on a visible entry is no longer visible by
construction, **every reader that names a person, studio or publisher on
another record's page leaves out the rated-hidden ones** (and a person
hidden by a label), while the page
itself stays visible: an entry's credit names and `credit_refs` /
`studio_refs` / `publisher_refs` (`credits.attach_link_fields`),
`GET /api/credits/{type}/{id}`, `GET /api/casting/{type}/{id}`'s voices, a
character's and an identity's `/entries` seiyuu, the cast editor's originals
and MAL cast import, and `GET /api/credits/usage`. Lists, search, pickers,
affiliations, clubs, related companies, role counts and covers read through
`apply_shared_visibility` / `shared_record_visible` and need nothing extra.
**The writers that replace those lists wholesale keep the hidden rows**, as
the scope writers below do: `PUT /api/credits/{type}/{id}` keeps a credit
naming a rated-hidden entity at its stored position, and
`PUT /api/casting/{type}/{id}` keeps a rated-hidden voice on the casting for
the same character and identity (a casting the editor removes takes its
voices with it).

A person's **gallery pictures** carry the same rating, default `normal`. One
rated above the viewer's mode is left out of `GET .../work-images`, is a 404
to that picture's PATCH and DELETE, and keeps its slot through a reorder by
an editor who was not shown it. The rationale is
[the decision](notes/decisions/2026-11-26-content-rating-gates-shared-records.md).

| Record | Connections (`CONNECTIONS`) |
|---|---|
| person | `media_credit` rows, `character_casting_voice` rows (a seiyuu is credited through the castings they voice), `person_role` scopes |
| character | `character_casting` rows. Its identities (`character_identity`) are not records of their own: an identity is visible exactly when its character is, so the public `GET /api/character-identity/{ref}` and its `/entries` answer 404 exactly when the character's own routes do. Its `/entries` filters the identity's cast rows by the same rule as the character's |
| studio | `media_credit` rows |
| publisher | `media_credit` rows, `publisher_scope` scopes |
| vocabulary value | `media_tag` rows, `media_source` rows (a main or reference source naming the value), `system_option_scope` scopes |

A connection is one of three kinds:

- **An appearance** — a row placing the record on an entry. Hidden when the
  entry is **label-hidden**, by its own label or a group's above it. A media-type
  permission gap does **not** hide an appearance: a viewer lacking
  `media_type.game` still sees a person credited only on games, exactly as
  before the rule existed.
- **A scope naming a gated type.** A media type named in
  `REQUIRED_LABEL_FOR_TYPE` (`app/services/rbac/gated_types.py`) is a *gated
  type*: every entry of it carries that label. A viewer can see a gated type
  when its required label is not in the viewer's hidden set
  (`can_see_gated_type`). A scope row naming a gated type is a connection,
  hidden when the viewer cannot see that type. **For a person or a publisher,
  a scope naming an ordinary type is not a connection at all** — every credit
  writes a matching role row, so counting ordinary scopes would keep visible
  every person whose only credits are hidden. **For a vocabulary value it is
  one, and always visible** (`Scope(..., ordinary=True)`): an option scoped
  to anime was offered on anime by an admin, so 動畫瘋, Crunchyroll or
  Official site — scoped to anime and to hentai or h-comic — stay in the
  anime Main and Reference Sources pickers of a session that cannot see the
  gated type, used or not. An option scoped to gated types alone is still
  hidden by its scope. The gated types are `h-comic`, `h-game` and `hentai`, so
  a person role, a publisher scope or an option scope naming one is a hidden
  connection for a session that cannot see that type: a club created before
  its first credit (its `club` role is scoped to h-comic alone) and an unused
  H Genre value are hidden by their scope. A studio, director or author
  credited on a hentai is the ordinary case: hidden when every credit is on a
  hidden entry, visible through any other credit the viewer can see - a
  mainstream anime for a studio or director, the adapted h-comic for an
  author, with the hentai credit omitted.
- **A category serving gated types only.** A vocabulary value's own
  `category` is a connection when every tag field drawing on that category
  serves gated types alone (`gated_tag_categories`,
  `DeclaredScope("category")` in `shared_visibility.py`). The code declares
  it, so no row is needed: every value of `H Genre Plot`, `H Genre
  Appearance` and `H Genre Relation` - shared by h-comic, h-game and hentai -
  is hidden from a session that can see none of them, even with no scope row
  and no use. A session that sees one of them keeps the categories. The same
  holds of `H Game Genre` and `H Game Theme`, h-game's genre and theme, which
  serve h-game alone: every value is hidden from a session that cannot see
  h-game. A category shared with an ungated type (Platform, through h-comic's
  `original_source`) is not a connection, and its values follow the two rules
  above: a value used only by a gated entry is hidden through that
  appearance, an unused one stays visible. `Game Genre` and `Game Theme`
  serve game alone, so no gated entry is ever tagged with one of their
  values.

**Club membership is not a connection.** `person_membership` never makes a
hidden club or artist visible. A visible club's `/members` omits the members
the viewer cannot see, a visible artist's `/clubs` omits the hidden clubs, and
either route 404s when the person asked about is hidden. The two replace
writers keep the rows naming a person the writer cannot see, as the scope
writers below do.

**A peer relation is not a connection either.** `company_relation` never
makes a hidden studio or publisher visible, `franchise_relation` never
makes a hidden franchise visible, and `series_relation` never makes a hidden
series visible; each end reads through its own kind's rule (the
shared-record rule for a studio or a publisher, the label rule for a
franchise or a series). Nor is a person's affiliation (`person_affiliation`): each page
omits the studios or people its viewer may not see, and the person writer
keeps the rows naming a studio it cannot see. A visible record's
`/related` omits the related records the viewer cannot see, and 404s when the
record asked about is hidden; the list's `has_relations` counts only visible
related records, so a library's Relation filter cannot reveal one; and the
editor's candidates are the kind's list, filtered the same way. The replace
writer keeps the rows naming a record the writer cannot see, and refuses one
it names (422). One class, `PeerRelations` in
`app/services/domain/peer_relation.py`, holds these rules for both.

So crediting somebody on a visible entry reveals them and removing that credit
hides them again; nothing is stored. The rule is one SQL condition
(`_hidden_condition`: `content_rating IN hidden ratings` for a rated model,
OR `EXISTS connection AND NOT EXISTS visible connection`, built on
`hidden_label_ids` and `_hidden_by_label`), applied three ways:

| Helper | Use |
|---|---|
| `apply_shared_visibility(query, model, db, viewer)` | list, search and option routes — a filter, so pages do not shrink after `LIMIT` and a list costs no per-row query |
| `shared_record_visible(db, viewer, model, id)` / `require_visible_shared(...)` | detail routes, `/entries`, writes, `/api/covers` and image attach — callers 404 with their own not-found message |
| `hidden_scopes(db, viewer)` / `without_hidden_scopes(...)` | the gated types a viewer cannot see, left out of a visible record's `roles` / `scopes` and of `role-scopes`; a `?scope=` naming one answers `[]` |
| `hidden_ratings(viewer)` | the content ratings above the viewer's mode, for the readers that name people, studios and publishers on another record's page, the writers that keep those rows, and the gallery |

The connection tables are **aliased** inside the condition. The person list
already joins `person_role` to filter by role, and an unaliased `EXISTS` over
the same table would correlate to the caller's row instead of scanning its
own.

**A visible record omits its hidden connections.** Counts and entry lists go
through `filter_visible_pairs`, as before; a person's and a character's
`/entries` additionally drop label-hidden rows *whole*, so no empty group is
left naming the hidden work's media type. A scope the viewer cannot see is
left out of the record's `roles` / `scopes`, and the full-replace writers
(`PUT /api/person`, `PUT /api/publisher`, `PUT /api/options`) **keep** those
rows, because a form that never showed them cannot mean to delete them.

Hidden means what it means for an entry: absent from list, search, filter and
combobox endpoints; **404** on the detail route, its sub-routes and its
writes; its photo or logo not served by `/api/covers`. The `viewer=None`
convention holds here too.

### Gated types

A **gated type** is a media type every entry of which carries one content
label. `REQUIRED_LABEL_FOR_TYPE` (`app/services/rbac/gated_types.py`) names
them, derived from the labels in `app/services/rbac/labels.py` that set
`gated_type`; today it is `{"h-comic": "h-comic", "h-game": "h-game", "hentai": "hentai"}`. A session can see a gated type
when its mode shows the required label, which means `unrestricted`: each of
the three labels has `unrestricted` as its lowest mode (see
[Access modes](#access-modes--which-objects-those-operations-reach)).
The role axis agrees: the type's `media_type.*` permission is locked on for
`user` and `super` and locked off for `guest` and `shared`
([Locked grants](#locked-grants)), so a guest or shared session never sees a
gated type whatever its mode, and a member sees one only in a mode showing
its label.

Nothing about a gated type's label is left to an admin, because a missing
label means a public entry. The mechanics are shared by every gated type
(`app/services/domain/gated_labels.py`):

- **Defined in `labels.py`**, and its row created by its type's migration
  (`h1c2o3m4i5c6` for h-comic, `h2g3a4m5e6t7` for h-game, `h2e3n4t5a6i7` for
  hentai) and by `ensure_labels` on every start, which finds the row by key
  and so adopts one made by hand rather than duplicating it. No route deletes
  a label.
- **A gated label belongs to its gated type only.** A media entry carries its
  own type's gated label and no other — a hentai carries `hentai`, never
  `h-game` — and an entry of one of the nine ungated types carries none. A
  collection, franchise or series may carry any number. The entry label PUT
  refuses any other with **422** naming the label and the type, before
  anything is deleted (`refuse_misplaced_gated_labels`); one already stored
  (older data, a Pull) is removed by `remove_misplaced_gated_labels`, the
  first step of the invariant pass below after `ensure_labels`, and the
  `nsfw` that came with it stays. The `hentai` label's migration had already
  removed it from every entry that is not a hentai.
- **Stamped on every entry of the type on every write path**: the registry's
  `progress_hook` on create, update and the tracker PATCH; and
  `enforce_gated_label_invariants` after Pull restores the type's own tab
  (H-Comic, H-Game, Hentai), Franchise or any label tab, and in the Labels
  part, last in every type's Sync (`enforce_gated_label_invariants(db,
  [type])`).
- **Stamped on every franchise whose type list names the type's franchise
  type** (`H-Comic` -> `h-comic`, `H-Game` -> `h-game`, `Hentai` -> `hentai`;
  a franchise holding `H-Comic` and `Hentai` carries both): when the resolver
  auto-creates one, when a franchise is created, updated or patched with that
  type, and by the same invariant pass.
- **Never removable**: a label replace on a gated entry, or on a franchise
  whose types require it, whose new set lacks the required label is refused
  with 422 before anything is deleted (`refuse_label_removal_on_entry` /
  `refuse_label_removal_on_franchise`).
- **Kept in its own franchises, both ways.** A mainstream entry under a gated
  family's franchise would be hidden by that franchise's label, and a gated
  entry under a mainstream franchise would put a gated work in a public group.
  `FRANCHISE_FAMILY_FOR_TYPE` sorts franchise types into families - `H-Comic`,
  `Hentai` and `H-Game` are the one `restricted` family - and every write path
  keeps an entry in its own ([entry-types.md](entry-types.md#franchise-families-franchise_family_for_type-apputilsconstantspy)).
  A franchise's labels follow its type list, not the entries it holds: an
  h-game in a franchise typed `H-Comic` alone leaves that franchise carrying
  `h-comic` only, and the h-game is hidden by its own `h-game` label.

The label handling lives in `app/services/domain/gated_labels.py` and is driven by
`REQUIRED_LABEL_FOR_TYPE` and `FRANCHISE_TYPE_FOR` alone: a further gated
type adds a label with `gated_type` set in `labels.py` and its
`FRANCHISE_TYPE_FOR` entry, and every bullet above applies to it.

With the label on every entry, the ordinary gates hide the type everywhere
`enforcement.py` reaches, and the shared-record rule above hides everything
connected only to it. `/api/auth/me`'s `visible_gated_types` tells the SPA
whether to offer the type at all: `AuthContext` exposes it, and one helper,
`canSeeGatedType` (`frontend/src/lib/gatedTypes.js`), is what both SPA
permission surfaces ask - `<ProtectedRoute gatedType="h-comic">`,
`gatedType="h-game"` and `gatedType="hentai"` around each type's library and
detail routes, and the nav row's `gatedType` in `navigation.js` - along with
every picker, tab, list and favourite grid that names the type
([frontend/components.md](frontend/components.md#gated-media-types)). A
`super` account in a narrower mode is not shown the type either: the gate is
the mode's label, not a capability.

#### What a narrow session is not told

A session that cannot see a gated type is not told the type exists. Each
surface below narrows by what the code already declares (`gated_types.py`), so
a second gated type needs no edit to them:

| Surface | Left out |
|---|---|
| `GET /api/constants` | a vocabulary serving only hidden gated types (`TYPE_ONLY_VOCABULARIES`: `h_comic_region` and `h_comic_animation_status` with h-comic, the `h_game_*` keys with h-game, `hentai_source_material` with hentai, `h_comic_originality` only when h-comic and hentai are both hidden, `h_comic_usefulness` only when h-comic, h-game and hentai all are), its key from `media_type`, a franchise type stamped only for it from `franchise_type` (`H-Comic`, `H-Game`, `Hentai`), a person role scoped only to hidden types from `person_role` (`club`), a category serving only hidden types from `option_categories` / `tag_categories` (the H Genre categories, when every type they serve is hidden; `H Game Genre` and `H Game Theme` with h-game) |
| `GET /api/person/role-scopes`, `/role-counts` | the gated type from every role's scopes, and a role scoped only to it (`club`) entirely |
| `GET /api/notes/sections?owner_type=h-comic` (or `h-game`, `hentai`) | the whole answer: 400, as for an unknown owner type. No other owner type lists `h_comic_highlights` / `h_game_highlights` |
| `GET /api/auth/me` | the type from `visible_gated_types` |
| `GET /api/constants/external-apis` | the type's row in `media`, the type from every service's `feeds`, and a service feeding only hidden types (DLsite with h-game) entirely |
| `GET /api/search` | the type's bucket key from `results` - absent, not empty |

The mirror is `unrestricted`, which is told everything. The SPA adds nothing
to this list - it draws what the server tells it - but it does leave the
type's nav row, routes, tabs and pickers out rather than render them empty.

### Covered surfaces

| Surface | Where wired |
|---|---|
| media lists, detail (every type, incl. gating) | `app/routers/_factory.py` (`apply_entry_visibility`, `entry_visible`, `gate`) |
| credits for an entry | `routers/credits.py` → 404; hidden entries' credits not counted on person/studio |
| people, characters, character identities, studios, publishers (list, detail, `/entries`, `role-counts`, `role-scopes`, writes) | `routers/person.py`, `character.py`, `character_identity.py`, `studio.py`, `publisher.py` — every read behind its kind's key (`view.person`, the seiyuu list included; `view.character` for characters and identities; `view.studio`; `view.publisher`), then [Shared records](#shared-records); `my_rating` is the viewer's own - see [Ratings and expectations](#ratings-and-expectations-user_rating) |
| option lists (`/api/options/`, `/api/options/{category}`) and option writes | `routers/options.py` (`_visible_options`) — [Shared records](#shared-records) |
| collections (list, detail, writes) | `routers/collection.py` (`apply_collection_visibility`, `collection_visible`) — hidden by its own labels; 404 "Collection not found." on detail, `PUT` and `PATCH`, "Collection not found" on `DELETE` |
| series (list, detail, writes) | `routers/series.py` (`apply_series_visibility`, `series_visible`) — hidden by its own labels or a hidden franchise above it; rating and expectation are the viewer's own, as on franchises and collections - see [Ratings and expectations](#ratings-and-expectations-user_rating) |
| notes for an owner | `routers/note.py` → 404 for a hidden entry, collection, franchise or series owner (`tier_visible`, `require_visible_owner`), and for an entity owner (studio, publisher, person, character, identity) that is missing, is claimed as the wrong entity type, lacks the viewer's view permission (`view.studio`, `view.publisher`, `view.person`, `view.character` - an identity answers to `view.character`) or fails `shared_record_visible` (`_entity_visible`; for an identity, its character's, through `identity_visible`), on reads and writes alike; personal sections - the six highlight sections among them - return only the viewer's own rows (none for a logged-out viewer) |
| quotes (list, grouped, by id) | `routers/quote.py` — every read behind the `quotes_memes` feature (`require_feature_quotes_memes`); the lists filter in SQL before paging (`apply_media_ref_visibility`), the by-id read asks `entry_visible` |
| memes (list, grouped, by id) | `routers/meme.py` — every read behind the `quotes_memes` feature; a meme on a hidden entry, collection, franchise or series is dropped, and a linked quote whose media entry is hidden is left out of a visible meme (speaker, translation, `quote_id`); writes use `require_visible_owner` |
| plan-next rows | `routers/plan_next.py` |
| the Resources page | `routers/resources.py` — every read and write is behind `manage.resources`; past that there is nothing to filter: a node names no entry, franchise or label, so every viewer holding the key reads the whole tree |
| random picker defaults (`/api/random-picker-defaults/{mode}`) | `routers/random_picker_defaults.py` — the read is behind `view.random_picker`, writes `require_manage_catalog` |
| relations `for-entry`, `scope`, `graph` | `routers/media_relation.py` — hidden anchor → 404; a hidden scope (collection, franchise or series) → 404; an edge naming a hidden entry is dropped whole; graph is viewer-filtered |
| a game's choice graph and its marks | `routers/game_choice.py` (`require_visible_media`) — a hidden game → 404 "Game not found." on the read and on every write; graph writes are `require_manage_catalog`, marks need `self.personal_notes` and the read returns only the viewer's own |
| attaching, detaching or clearing an image on a media entry, an entity, a quote or a meme | `routers/images.py` → 404 ("Entry not found." on attach and clear, "Attachment not found." on detach). An entity owner is asked through `shared_record_visible`, a quote through its entry and a meme through its entry or group. On detach an owner that no longer exists is not hidden, so its attachment can still be taken off |
| the image library list and delete | `routers/images.py` → an attachment or cast photo whose owner is hidden is left out of the image, the `owner_type` filter, the cast photo count and the delete refusal's count; an image every use of which is hidden is left out of the list and `total`, and 404s on delete |
| serving a cover image (`/api/covers/{owner_type}/{id}.jpg`) | `routers/covers.py` → 404, with its viewer from `cover_viewer.get_cover_viewer` ([cached for 5 s](#the-cover-routes-viewer-cache-cover_viewerpy)). The media type is resolved from the `media` row, never read out of the path: both halves of the pair are caller-supplied there, so trusting the folder would gate an entry under another type's permission. An id naming no `media` row is an entity owner (staff, character, publisher, studio), a shared record asked through `shared_record_visible` (a `character-identity` owner is asked through its character, `identity_visible`); its folder is read from the path, which is safe because the folder names the file |
| orders, their items, addable candidates, follows | `routers/order.py` (`apply_owner_visibility`, `tier_visible`, `resolve_items`, `list_candidate_entries`, `build_release_items`, `apply_media_visibility`) — an order whose owning group is hidden is absent from `/lists` and `/follows` and 404 on its detail, follow and unfollow; candidates for a hidden owner are 404; a built-in order's steps, its `/lists` count and a follower's progress through it leave out every media entry hidden from the viewer, as a hand-built order's steps do |
| search | `routers/search.py` — behind `view.search`; entries, collections, franchises, series and the person/studio/publisher buckets, each bucket carrying the viewer's own ratings as its own list route does ([Ratings and expectations](#ratings-and-expectations-user_rating)). A bucket the viewer may not see has **no key** in `results` (`_viewer_may_search`, `services/domain/search.py`): a media type needs `media_type.<type>` (and a gated one also the mode), `person`, `studio`, `publisher` and `character` need `view.person`, `view.studio`, `view.publisher` and `view.character`; `collection`, `franchise`, `series` and `seasonal` are always present. An empty bucket would still say the type exists, so the key goes. In the SPA the nav search offers a scope only on the same rule, and an entity row or card links through its kind's key |
| own game copies (`/api/me/copies/{media_id}`) | `routers/me_copies.py`, behind `self.list` on the router **and** `entry_visible` on the game or h-game: 404 "Entry not found" for a hidden one, any other type, or none. Reads and writes only the caller's rows (`write_game_copies`), and the entry responses' `copies` are the viewer's own (`attach_own_copies`) |
| own-list reads and writes (`/api/me/list/{media_id}`) | `routers/me_list.py`, behind `self.list` **and** `entry_visible` in `_media_or_404`. Both are needed: the capability gate alone lets an account holding `self.list` rate an entry it cannot see, or a media type it does not hold, by knowing the uuid. Writes follow reads: 404 with the not-found message, never 403 |
| own values on catalogue note rows (`PUT /api/notes/{note_id}/mark`, `POST /api/notes/ng-reset`) | `routers/note.py`, behind `self.personal_notes` **and** the router's `_require_visible_owner` on the note's owner - a media entry, a group, or an entity (person, studio, publisher, character, identity) alike: 404 "Note not found." / "Owner not found." for a hidden one, before any 422 about the values. The NG reset also 404s an entity id named as another entity type. Reads overlay only the viewer's own marks (`note_marks.notes_out`) |
| own highlight group order (`/api/me/highlight-group-order/{media_id}`) | `routers/me_highlights.py`, behind `self.personal_notes` on the router **and** `entry_visible` on the h-comic or h-game: 404 "Entry not found." for a hidden one, any other type, or none. The order is read back on the h-comic and h-game responses as the viewer's own (`highlight_group_order.attach_group_orders`) |
| own ratings (`/api/me/ratings/{owner_type}/{owner_id}`, `/api/me/book-units/{unit_id}`) | `routers/me_ratings.py`, behind `self.list` on the router **and** the owner's own read check (`franchise_visible`, `series_visible`, the kind's view key (`view.studio`, `view.publisher`, `view.person`, `view.character`) plus `shared_record_visible` for an entity, `entry_visible` on the unit's book). Writes follow reads: 404 with the owner's not-found message |
| own favourites (`PUT /api/me/favorites/{kind}/{id}`) | `routers/me_favorites.py`, behind the `favourites` **and** `quotes_memes` features on the router **and** the item's own read check (`entry_visible` on a quote's entry, `drop_hidden_rows` on a meme's owner): 404 "Quote not found." / "Meme not found." for a hidden or missing one. Read back as each quote's and meme's `is_favorite` (`user_favorite.attach_favorites`) |
| account settings (`/api/account/settings`) | `routers/account.py` - a read of the caller's own username and role; no path takes a user id, and there is no write |
| requests and reports (`/api/requests`) | `routers/requests.py` — filing and the caller's own behind `self.requests`, the inbox behind `manage.requests`. Filing checks the target is visible to the filer (404 as missing, `requests._target_visible`); the inbox serves every target unfiltered - see [Accepted residuals](#accepted-residuals) |
| 待補充 Needs Work marks (`/api/needs-work`) | `routers/needs_work.py` — every route behind `manage.requests` on the router. The page (`GET /api/needs-work`) leaves out every mark on an owner the session may not see (`needs_work.grouped`, `filter_visible_pairs`); the one-owner routes ask only that the owner exists - see [Accepted residuals](#accepted-residuals) |
| `data_control` / `system` GETs | behind `require_manage_pipelines` |
| Pull's six authorization tabs (`Users`, `Content Label`, `Media Content Label`, `Franchise Content Label`, `Collection Content Label`, `Series Content Label`) | `routers/data_control.py` passes `may_restore_authz=viewer.has(PERM_ADMIN_AUTHZ)` into `pull.py`. Without it each returns `status: "skipped"` and is named in `unresolved_refs`, so the rest of the restore still lands and the gap is visible. Stops a `manage.pipelines` holder promoting themselves by typing `admin` into the sheet's Users tab. **Backup is not gated** - it writes local -> sheet and cannot change this database |

### Write binding

**A write answers exactly what a read would.** Nine routers — the per-type
entry routes, `casting`, `credits`, `quote`, `meme`, `note`, `media_relation`,
`order`, `images` — resolve a client-supplied entry id through
`entry_visible` before writing, and a hidden or nonexistent entry gets the
same answer a `GET` of it would: the per-type routes and `casting`/`credits`
their existing 404, `media_relation`/`order` their existing
`400 "Referenced entry does not exist."`, `note` its existing
`404 "Owner not found."`, `images` its existing `404 "Entry not found."`.
`entry_visible` (`enforcement.py`) is the single place this is decided;
nothing else re-implements the check. No route gained a new status code or a
new message — a 403 would itself confirm the entry exists, which is the
property being protected.

`images.py`'s `POST /api/images/{image_id}/attach` is gated by
`require_manage_catalog` first — that answers *may this account write the
catalogue at all* — and only then, when `owner_type` names a media type,
calls `entry_visible` to answer *may it reach this particular entry*. A
holder of `manage.catalog` who lacks an entry's restriction label would
otherwise be able to attach a cover to (and so overwrite the cover of) an
entry it cannot even read; the same trap `casting.py`'s `_resolve_entry`
documents. An entity owner (`staff`, `character`, `publisher`, `studio`) is a
shared record and is asked through `shared_record_visible`, with the same 404;
a `character-identity` owner is visible exactly when its character is
(`identity_visible`).
`quote`/`meme` carry no content label, so attach skips the check for them —
there is nothing for it to test.

`_factory.py::_get_or_404`'s `viewer` parameter **has no default, and must not
be given one**. `entry_visible` returns `True` for a `None` viewer, so a
default silently closes the check on every call site that omits it — 36
routes, including the four per-type write routes across all twelve media types.
Required means a write route that forgets it is a `TypeError` rather than a
silent grant.

That is ten routers, not *every* route in the app.
`POST /api/data-control/replace/{key}/{entry_id}` is deliberately outside it —
see the residuals below — so do not read the list of ten as proof of
completeness.

Three routers — `quote`, `note`, `meme` — take a `(type, id)` pair from the
client but write against the id alone. **The type in the payload is not
evidence of anything**: gating on it checks the wrong `media_type.<key>`
permission while the label half, keyed on `media_id`, still bites, which is a
silent bypass of the type axis alone. All three share
`enforcement.require_visible_media(db, viewer, entry_id, detail)`, which
resolves the type from the media row and raises the caller's own 404. The
helper exists because the shortest form has to be the safe one.

`content_labels.py`'s eight assignment routes (a GET and a PUT per entry,
collection, franchise and series) bind the same way, through `_resolve_entry`
/ `_resolve_group`: assignment is `manage.catalog`, which
says nothing about which objects a session reaches, so a narrowed editor who
knew the id could otherwise clear the very label hiding the thing from them.
Both answer 404 in the words the router already uses for missing. A replace
that would drop a gated type's label from one of its entries or from a
franchise of its franchise type (`h-comic` / `H-Comic`, `h-game` / `H-Game`, `hentai` / `Hentai`)
is a **422**, checked before anything is deleted - see
[Gated types](#gated-types).

A media entry's, collection's, franchise's or series' Add and Modify carry
the label set too, as `content_labels`, and write it by the same rules
(`app/services/domain/content_label_writes.py`, shared with these routes),
last in the save's one commit: a label can hide the record from the editor's
own mode, so nothing in the save may come after it, and a refusal leaves the
whole save unwritten. The SPA writes labels only that way.

**Accepted residuals, deliberately not closed here:**

- `franchise.py` stores `cover_entry_id` unvalidated. The consequence of a
  mismatched or hidden id is a cover image, not a data leak.
- `POST /api/data-control/replace/{key}/{entry_id}` (`data_control.py`, ten
  media types) takes a client-supplied entry id, is gated by
  `require_manage_pipelines` alone and never asks `entry_visible`:
  `services/pipelines/runner.py` answers 404 "<label> entry not found" for a
  missing entry and 200 "Successfully updated <display_name>." for a hidden
  one — a write, an existence oracle and a title leak. It is left alone on
  purpose: gating it while `Replace All` in the same router stays ungated
  would enforce the object axis incoherently inside one subsystem, and what
  the object axis means for a pipeline is the parked policy question (a
  `manage.pipelines` holder already rewrites every catalogue row through
  Pull All; without `admin.authz` it skips the account and label tabs).
- `note.py`'s owner guard waves through an `owner_id` naming neither a
  `media` row nor a hidden collection, franchise or series, because a visible
  group is a legitimate owner. A *nonexistent* id therefore reaches the
  insert and fails on a foreign key, surfacing as a 500, while a hidden id
  answers 404 — so on that one path hidden and missing are still
  distinguishable, by the status code rather than by the body.

### Accepted residuals

- An account's own seasonal counters (`/api/seasonal/`, `/{seasonal_id}`)
  include hidden entries. Those routes are behind `self.list`, so this leaks a
  count to accounts that keep a library, never to the public. The catalogue
  counts (`/api/seasonal/catalogue`, and `/api/statistics/catalogue` behind
  `view.statistics`) are narrowed to what the viewer may see.
- Order *list* summaries expose `media_types` and `item_count` including
  hidden items.
- `/static/library/...` files are served without checks. The mount is
  unauthenticated, so anyone holding the URL gets the bytes — but a
  `/static/library/<checksum>.jpg` path is **not constructible**: the key is a
  content hash, so nothing a viewer already knows about an entry yields one.
  An uploaded image is therefore not "secure", only unguessable. Quote images
  under `/static/quotes/` are the same bargain with legacy filenames. A cover
  copied into the library from an entry (`POST /api/images/from-entry`) joins
  this bargain too: the copy is a library image, so it no longer carries the
  source entry's content-label gate (see
  [the decision](notes/decisions/2026-11-20-entry-covers-are-copied-into-the-library.md)).
  A person's gallery picture is a library image as well: its content rating
  keeps it out of every listing, but its bytes are behind the same mount.
- The image library manager (`GET /api/images`, `manage.images`) lists every
  image and every attachment, a gallery picture of any rating included, as
  it lists covers of entries the editor's mode hides.

  **Covers are not in that bargain, because their keys are
  constructible.** `<owner_type>/<system_id>.jpg` is derivable by anyone who
  learns an entry id from any source, and the cover is exactly the thing a
  content label hides — so `static/covers/` is not mounted at all. Only
  `static/library/` and `static/quotes/` are (`app/main.py`), and covers are
  served by `routers/covers.py`, which asks the same gates the API does before
  opening the file.
- Franchise/series hubs may render empty rather than 404 when all children are hidden.
- **The inbox names every request's target whatever the handler's mode.**
  Filing refuses a target the filer cannot see, but the inbox serves every
  request's target name and link to its handler unfiltered, so a `super`
  sitting in a narrow mode sees the name of a hidden entry somebody reported
  from a wider one. The handler already holds the inbox, and the link still
  404s for a session that may not see it.
- **A Needs Work mark is set or cleared on an owner that exists, visible or
  not**, and the one-owner read answers it. The page itself lists only the
  marks the session may see (`filter_visible_pairs`), so the admin account,
  which resolves no mode, is listed no mark on a media entry.
- A `content_label` row the code does not name reaches **`unrestricted` and
  no other mode**, so it hides its entries from every narrower session. Only a
  hand edit could leave one: the migration refuses to keep a cited one and
  Pull skips one. Fail-closed everywhere it can be: "hidden from
  everyone, the owner included" is not a safe default, because a hidden entry
  404s and therefore looks deleted rather than restricted.

### The two-spellings trap

`MEDIA_REGISTRY` (router configs, `_factory.py`) uses underscore keys
(`anime_movie`, `tv_show`); `MEDIA_TABLES`/`OWNER_TABLES`
(`app/utils/media_resolver.py`) and every stored `media_type` column use
hyphens (`anime-movie`, `tv-show`). Permissions are keyed on the hyphenated
form. Always pass `spec.owner_type` (hyphenated) into the rbac helpers — a
registry key would never match a grant and would hide the whole type.

## Field gating (`field_gate.py`)

`gate(viewer, media_type, payload, schema)` applies withheld field groups to
one entry or a list. **`_withheld(viewer)` reads `viewer.field_groups` — the
active MODE's set — not `viewer.has(field_group.<key>)`, and no role is
exempt from it.** A `None` viewer
still withholds nothing, because internal callers pass `None` to mean "not a
request".

- **Link fields** (credits) are plain attributes attached at read time by
  `attach_link_fields`, so they are blanked in place — nothing to flush.
- **Real columns** (no group gates one today; `created_at`/`updated_at` are
  served to everyone) are
  stripped from a **copy**: `schema.model_validate(entry).model_copy(update=
  {col: None})`. Never `setattr` on a live ORM row — autoflush would persist
  the blank and gating would become silent data loss.
- **`media_source` buckets** are the third flavour, and the only one a group
  uses, gated earlier and
  differently: `attach_sources` (called before `gate()` runs) excludes the
  withheld buckets at the query level, so `entry.sources` never carries the
  rows in the first place. `gate()` and `gated_columns()` know nothing about
  `source_buckets` — see [Field groups](#field-groups) above.
- Returns the ORM instances untouched when nothing is withheld (the common case).
- **No field group names a note section.** Personal sections - the
  highlight sections among them - are filtered by author in
  `app/routers/note.py` - see [Note scope](#note-scope).
- **`remark` is not gated here at all.** It is a catalogue-scope note
  section, read through the notes API by everyone who can see the owner. See
  [R17](business-logic/R17-notes-quotes-memes.md#notes-which-sections-and-what-a-write-must-pass).

## Ratings and expectations (`user_rating`)

The rating of a collection, franchise, series, character, character identity,
person, studio or publisher, the expectation of the three tiers, and a book unit's rating and
remark are **each account's own**, not catalogue columns. They live on
`user_rating` and `user_book_unit_rating` (see
[data-model.md](data-model.md)), and no permission reveals one account's to
another.

- **Read as the viewer's own.** The responses keep the field names
  (`my_rating`, `collection_expectation`, `franchise_expectation`,
  `series_expectation`, a unit's `my_rating` and `remark`), filled per
  request by `app.services.domain.user_rating.attach_ratings` (and
  `user_list.attach_unit_ratings` for units) from the caller's own rows. A
  logged-out visitor, and any account with no row, reads **null** - the key
  is always present, so every viewer gets one shape.
- **Written under `self.list`**, through
  `PUT /api/me/ratings/{owner_type}/{owner_id}` and
  `PUT /api/me/book-units/{unit_id}` (`routers/me_ratings.py`), or under
  `rating` in a collection's, franchise's, series', studio's, publisher's,
  person's or character's own Add or Modify request - written as the
  caller's own `user_rating` row, inside the record's commit, and refused
  with a 401 (the whole save with it) for a caller without `self.list`. The
  catalogue columns of the tiers and entities carry no rating, so a
  `manage.catalog` write cannot make one account's opinion everybody's. A book's `units` payload (`POST` / `PUT` / `PATCH
  /api/book`, `manage.catalog`) carries no personal values either:
  `BookUnitWrite` has no `my_rating` or `remark`, an item naming one has it
  ignored, and `write_book_units` writes only the unit's own columns - so a
  units save neither files the writer's opinion nor clears anybody's.
- **The admin keeps none.** It holds no `self.*` key, so `admin` gets 401 on both `/api/me` writes and the SPA draws no
  group, entity or book unit rating, expectation or remark editor for it.
- **Writes follow reads.** An owner the caller's GET would answer 404 for is
  a 404 on the write too, in the same words, so a hidden row cannot be
  confirmed by rating it.
- **Attached where the rows leave:** the list and detail reads of
  `routers/collection.py`, `franchise.py` and `series.py`; the response
  builders of the four entity routers; the media factory's book reads (unit
  ratings); every search bucket; and Plan Next's
  expectation (`own_expectations`). No list route filters or sorts on these
  fields; the SPA's sorts, filters and statistics run on the response, so
  they work on the viewer's own values.

## Favourite quotes and memes (`user_favorite`)

Whether a quote or a meme is a favourite is **each account's own**, on
`user_favorite` (see [data-model.md](data-model.md)), and a **granted
feature**: only an account holding `favourites` keeps any.

- **Read as the viewer's own.** Every quote and meme response keeps
  `is_favorite`, filled per request by
  `app.services.domain.user_favorite.attach_favorites` from the caller's own
  rows. A logged-out visitor, the admin, and any account without the
  `favourites` switch read **false** on every row, whatever is stored - even
  rows of its own from while the switch was on.
- **The filter is the viewer's.** `is_favorite=true` on the quote and meme
  list and grouped reads finds the caller's own favourites; `false` finds the
  rest. Without the feature the caller has none, so `true` finds nothing.
- **Written under the feature**, through `PUT /api/me/favorites/{kind}/{id}`
  (`routers/me_favorites.py`), behind `favourites` and `quotes_memes` - the
  second is the switch every quote and meme read is behind, so a caller who
  cannot read quotes gets the same **401** the read gives. The catalogue
  create and update schemas do not carry `is_favorite`, and a `PATCH` naming
  it has the key ignored, so a `manage.catalog` write cannot make one
  account's favourite everybody's.
- **Writes follow reads.** A quote or meme the caller's GET would answer 404
  for is a 404 on the write too, in the same words.

## What a guest sees

**Which PAGES:** the libraries of every media type the guest role holds, the
collection and franchise libraries, and the detail pages they lead to - entry
pages, collection, franchise, series and order pages - plus the
dashboard's announcements and broadcast schedule. Everything else is behind a
`view.*` key the guest role does not hold as seeded, and its API answers
**401**: studios (`view.studio`), publishers (`view.publisher`), people and
seiyuu (`view.person`), characters and identities (`view.character`), search
(`view.search`), the random picker's defaults (`view.random_picker`, which the guest
role can never hold), the Statistics page and its catalogue counts
(`view.statistics`, which it can never hold either) and the Resources page (`manage.resources`, which no guest can hold).
Quotes and memes are a per-account switch, and a guest has no account. On a
detail page the name of every entity kind the guest role does not hold -
studio, publisher, staff, character, identity, seiyuu - renders as plain
text. The casting rows an
entry page draws (`/api/casting/{type}/{id}`) and the credits embedded in an
entry response stay open, because the page needs the names.

**Which OPINIONS:** none. A visitor has no account, so every rating and
expectation of a collection, franchise, series, person, studio, publisher or
character, and every book unit's rating and remark, reads **null** (see
[Ratings and expectations](#ratings-and-expectations-user_rating)); every
highlight, being a personal note, is somebody's own and not the visitor's; and
every highlight group order reads null.

**Which OBJECTS:** a logged-out visitor resolves to the `safe` mode, always.
It is looked up **by key**, and there is no column anywhere that says
otherwise — which mode an anonymous visitor gets is the definition of that
mode, not an administrator's choice, so no page offers to change it and no
row stores it. Had it stayed data, a Pull All, a migration or a hand-edit
could point it at `unrestricted`, publishing every labelled entry to the
internet while looking like a successful restore, with nothing on any screen
reporting it. The `key` column is safe to depend on because it is deliberately
not patchable: renaming one would detach the seeder from the row it maintains.
If the `safe` row is missing, a guest gets the **empty set** rather than
everything.

A logged-out visitor also gets **no mode switcher at all** — not a disabled
one. `held_modes()` returns `[]` without an account and the switcher renders
`null` below two modes, so the control is absent from the chrome and the
existence of other modes is never advertised.

What `safe` shows is fixed in code: no content label, and no field group, so
a logged-out visitor never gets the restricted source list. A field group
reaches `safe` only if `FIELD_GROUP_LOWEST_MODE` names `safe` as its lowest
mode.

**Which LIST:** a logged-out visitor has **no list**, and is shown none. `acting_user_id`
returns None for an unresolved viewer, `attach_list_fields` sets nothing, and
the twelve `*Response` schemas declare their status field `Optional[str] = None`
so it serialises as null. The library table renders `-`, and the detail page's
"My tracker" card does not render at all - the card is one person's by name,
and there is no "my" without a viewer.

**There is deliberately no fallback to another account.** A status is a claim
about a person; with nobody asking there is nobody to make it about, so the
fields come back empty rather than naming whoever happens to sort first.

**A filter over a personal column matches nothing for a guest.** That is not
cosmetic: `join_list` is a no-op when there is no user, so a reference to
`user_media_list` in a `WHERE` clause became an implicit **cross join** and
`?watching_status=Completed` would have matched rows from *every* account.
`app/routers/_factory.py` short-circuits such a filter to `false()`.

Two rules that are **not** this one:

- **`installation_owner_id(db)`** (`app/services/domain/user_list.py`) — whose
  rows a restore or a pipeline writes. The sheet holds one person's collection
  and carries no owner column, and `user_media_list.user_id` is NOT NULL, so
  Pull and Calculate have to name somebody. A data-ownership question, never a
  visibility one; nothing on a request path may call it. The answer is
  `users.is_installation_owner` — see [The admin account holds no user
  data](#the-admin-account-holds-no-user-data) below — and the flag holder is
  the answer whatever its status: a disabled owner's data is still theirs.
  An admin-role flag holder is passed over for the fallback below; no admin
  account is the owner, and the paths that write the flag keep it off one
  (see [The admin account holds no user data](#the-admin-account-holds-no-user-data)).
  Where nobody holds the flag, the answer is the first `active` account by
  username whose role is not `admin`, `guest` or `shared`
  (`NEVER_OWNER_ROLE_NAMES`): the admin keeps no personal data; the seed
  creates the two shared accounts on every boot, so on a fresh machine a
  shared login would otherwise receive the owner's whole collection; and a
  pending registrant or a disabled account is not one to file under.
  **Otherwise the answer is None, never the admin.** Every caller skips on
  None: Pull counts the rows it could not file and names them in its report
  (`no installation owner: N row(s) skipped` — see
  [google-sheets.md](external-sources/google-sheets.md#the-installation-owner)), and Calculate derives no reader's half.
- **`viewer_user_id`** — the non-raising companion for the two public paths
  that must show nothing per-user. It has no fallback either.

## The admin account holds no user data

An administrative account administers the site. It does not keep a library on
it — no list rows, no plan queue, no season ratings, no ratings or
expectations of groups and entities, no game copies, no personal notes, no
marks on a game's choice graph — and it reads no catalogue, so it has no use
for one.

**The rule is the admin role's locked row.** `self.list`,
`self.personal_notes`, `self.requests` and `self.password` are locked off for
it (`locked_permissions("admin")`), as is everything outside its seven
grants. `self.*` is not privilege — it is OWNERSHIP, the right to keep rows of
your own and to keep your own credential. "May administer the site" and "has a
personal library" are different claims, and conflating them is what fills an
admin account with somebody's collection.

It lives in the permission model rather than in refusals scattered through the
write routes: a rule spelled out in twenty routers is a rule that will be
missing from the twenty-first.

| Surface | What it does with the rule |
|---|---|
| `Viewer.has()` (`services/rbac/resolver.py`) | a set membership test, for every role; the admin's set holds no `self.*` |
| `AuthContext.has()` (`frontend/src/contexts/AuthContext.jsx`) | the same test over `/me`'s `permissions`, so the nav never advertises Plan or Completions to an account the API answers 401, nor Seasonal, Future Releases or Statistics to one that reads no catalogue |
| `/api/me/*`, `/api/plan-next/*`, `/api/seasonal/*` | all three prefixes are gated on `self.list` at the router, so a route added later is covered by default. An admin gets 401. The exception is `/api/seasonal/current-season` and `/api/seasonal/catalogue`, which are about the catalogue and sit on a separate, ungated router |
| `/api/order/follows*`, `/api/order/lists/{id}/follow` | gated on `self.list` **per route** (`require_self_list` in `routers/order.py`), because the rest of that router is public reads and catalogue writes. An admin gets 401. The SPA asks `has("self.list")` before drawing the follow toggle, the entry panel or the dashboard section, and before fetching for them |
| Nested game `copies` | skipped, not refused, for a viewer without `self.list` (`services/domain/game_copies.py`). A copy is personal ownership written through a **catalogue** route, so failing the whole Game edit would refuse a legitimate catalogue change. The SPA hides the editor, so this is the second stop. A member's own route for its copies, `/api/me/copies/{media_id}`, is under `/api/me` and so refuses outright (401) |
| `navigation.js`, `App.jsx` | both ask `self.list`, so the personal pages disappear from an admin's nav with no change of their own — the payoff of putting the rule in the permission set |

**Authorship is not ownership.** Quotes, memes and catalogue-scope notes are
`manage.catalog` writes, and `author_id` records who wrote them
(`models/note.py`). The admin holds no `manage.catalog`, so it writes none of
them; `super` does. "Holds no user data" is a statement about ownership —
lists, queues, ratings, copies, personal notes — not about authorship.

**The admin also edits nobody else's personal data.** A personal-scope note
is edited and deleted by its author alone (`note.py` `_authorize_edit`), with
no role exempt, so the admin's `PATCH` or `DELETE` on a member's personal note
answers the same **404** a missing note does.

Whose rows a pipeline files under is the matching data question, answered by
`users.is_installation_owner` and never by a role. See
`installation_owner_id()` in [What a guest sees](#what-a-guest-sees) above and
the column in [data-model.md](data-model.md).

**No admin-role account is the installation owner.** Every path that writes
the flag or a role keeps the two apart:

| Path | What it does |
|---|---|
| `/api/users` | Writes no flag at all, and never gives an account the `admin` role: create, approve and `PATCH` take `user` or `super` only (**422**), and the admin account's own role is fixed (**409**). |
| Pull's `Users` tab | Restores an admin-role row **without** the flag and adds a line to `unresolved_refs` (`Users: '<name>' is an admin account and cannot be the installation owner; restored without the flag`). The local holder keeps its flag. |
| Boot | `ensure_no_admin_installation_owner` (`app/services/rbac/seed.py`) clears the flag from any admin-role account, with a warning, beside `ensure_admin_accounts_modeless`. |
| `installation_owner_id()` | Passes over an admin-role flag holder, so a hand-edited database still files rows under an eligible account. |

The frozen owner rule inside the revisions that moved personal data onto the
owner (`u1r2atings3` and the four after it) reads the flag whatever the role;
with the guards above, no database reaches them in that state.

## Note scope

Every entry in `NOTE_SECTIONS` (`app/utils/note_sections.py`) declares a
`scope`, with no default: **`catalog`** (55 sections) holds one shared set of
rows, **`personal`** (20) holds one set per user, and the two `SHAPE_EXTERNAL`
sections - `quotes` and `memes` - declare `None`, because they store no `note`
row and are universal by design. The distinction lives in the registry rather
than in the schema, so reclassifying a section stays a registry edit plus a
data reassignment, never an `ALTER TABLE`. `/api/notes/sections` serves it.

| Scope | Write | Read |
|---|---|---|
| `catalog` | `manage.catalog` | everyone, unfiltered |
| `personal` | any signed-in account holding `self.personal_notes`, own rows only | `WHERE author_id = viewer`, and nothing else: there is no way to read another account's personal notes, the admin included, and a logged-out viewer gets none. An `author` query parameter is ignored |

**Mixed sections.** Thirteen catalogue sections (`NoteSection.mixed`) also
hold personal rows, `note.personal`, beside the catalogue's. Which kind a
write makes is fixed by `manage.catalog`, never by the payload, and nobody
writes both in one section - except in 優點, 缺點 and 優缺點
(`kind_choice`), where a `manage.catalog` holder writes both and picks each
row's kind, personal by default; there a non-editor asking for a public row
is **401**, and switching a row's kind (`PATCH /api/notes/{id}/kind`) is the
editor's, on rows it wrote (**422** otherwise). See
[systems/notes.md](systems/notes.md#picking-the-kind):

| Account | Writes in a mixed section | Reads |
|---|---|---|
| `user`, or any account without `manage.catalog` holding `self.personal_notes` | personal rows only | the catalogue rows and its own personal rows |
| `super`, or anyone holding `manage.catalog` | catalogue rows only | the catalogue rows, and any personal rows of its own from before it held `manage.catalog` |
| `admin` | nothing (**401**) - it holds neither `manage.catalog` nor `self.personal_notes` | the catalogue rows of an owner it may see, which with no `media_type.*` grant is none |
| a logged-out visitor | nothing (**401**) | the catalogue rows |

A personal row is edited, deleted, reordered, marked and nested under by its
author alone, and is **404** to anyone else - a member, a catalogue editor,
the `admin` account: `_authorize_edit` exempts no role. A
catalogue row is edited under `manage.catalog` (**401** otherwise). A reorder
renumbers one kind: the catalogue rows for a `manage.catalog` holder, the
caller's own personal rows for anyone else. No write changes a row's kind,
except the kind switch in a `kind_choice` section.

**Two answers, and there is no 403 in this router.** `401` means *you may not
do this kind of thing* — a capability failure, matching what
`require_permission` returns and the one error shape the SPA knows. `404`
means *this object is not yours to see*, in the same words a genuinely absent
row gets, because a 403 confirms a row exists exactly as surely as a 200 does.

| Situation | Answer |
|---|---|
| no `self.personal_notes` (a guest included) | **401** |
| no `manage.catalog`, creating a catalogue note | **401** |
| no `manage.catalog`, editing a catalogue note | **401** — the caller may not edit catalogue notes at all, which is not a fact about this note |
| somebody else's personal note, edited or deleted — whatever the caller's role, the admin's included | **404**, worded identically to a missing one |
| somebody else's personal row in a mixed section - edit, delete, mark, or as a parent (**422 "Parent note not found."**) | **404**, the `admin` account included |
| a catalogue row nesting under a personal row | **422** |

A `DELETE` asks what a write does: the edit rule above, then the section's
write capability (`self.personal_notes` for a personal section,
`manage.catalog` for a catalogue one). A row in a section the registry no
longer knows stays deletable by a `manage.catalog` holder. The admin holds
neither key, so it creates, edits and deletes no note row of either scope.

`tests/api/test_note_status_codes.py` asserts the absence of 403 directly, so
a "clearer" 403 fails the suite rather than quietly reintroducing an oracle.

**Personal values on catalogue rows.** Some catalogue sections' rows carry
values that are each viewer's own - collected and the amount collected,
beaten, completion, my value, and the music and mod statuses
([systems/notes.md](systems/notes.md#personal-values-on-catalogue-rows-note-marks)).
They live in `note_mark`, one row per account per note, and are never on the
shared row: a catalogue write (`manage.catalog`) drops them, and only the
viewer's own are ever read back onto a row - another account's never, the
admin's view included, and a logged-out visitor reads each value's default.
They are written by `PUT /api/notes/{note_id}/mark` and cleared by
`POST /api/notes/ng-reset`, both behind `self.personal_notes` and the note
owner's own read check - on entry, group and entity pages alike, and before
any check of the values:

| Situation | Answer |
|---|---|
| no `self.personal_notes` - a guest, or the `admin` account, which holds no `self.*` key | **401** |
| a value granted by a feature the caller does not hold | **401**, naming the feature |
| a note that does not exist, or whose owner the caller may not see | **404 "Note not found."** (the NG reset: **404 "Owner not found."**) |
| a key that is not personal on the row's section, or a value outside its vocabulary | **422** |

**Granted features.** The music statuses (`music_status`) and the mod status
(`mod_status`) are behind a per-account feature: an account without it does
not see them at all - not on the rows, not in `/api/notes/sections`, not in
the Control Center's Music To Track pop-up, which lists only the caller's own
statuses.
Every check goes through `has_feature(db, viewer, name)` in
`app/services/rbac/features.py`, over `FEATURE_NAMES` (`quotes_memes`,
`favourites`, `music_status`, `mod_status`); an unknown name raises
`ValueError`. It answers from the account's switch, as
[Per-account feature switches](#per-account-feature-switches) describes: only
a `user` or `super` account with the switch on holds one, and the admin
holds neither status.

**Quotes and memes are untouched by scope.** They carry an `author_id` for
provenance and every viewer holding the `quotes_memes` feature reads the same
rows.

**The six highlight sections are personal** - `highlights`,
`highlight_episodes`, `highlight_passages`, `highlight_moments`,
`h_comic_highlights`, `h_game_highlights` - and so is 下周目目標
(`ng_goals`). Nothing withholds a section from the listing:
`/api/notes/sections` names every section of the owner type with its `scope`,
and the page decides from the scope who may write it. An h-comic's and
h-game's highlight group order is per account too, in
`user_highlight_group_order`, written under `self.personal_notes`.

**A remark is the catalogue's.** `remark` is a shared list - any number of
rows per owner - written under `manage.catalog` and read by everyone who can
see the owner, a logged-out visitor included. A member's own notes on an
entry, a group or an entity go in 個人筆記 `personal_notes`, which is
personal; there is no per-account remark route. An entity - studio,
publisher, person, character, identity - owns these two sections and 資源
Resources (`resources`), and no other, and is seen as its own page is: its view permission (an identity's is
`view.character`) and `shared_record_visible`; anything else is **404 "Owner
not found."**

## Admin routes

| Method & path | Notes |
|---|---|
| `GET /api/roles/`, `GET /api/roles/{id}` | with `permissions` and `user_count` |
| `GET /api/roles/catalog` | the vocabulary grouped by family — the editor grid is built from it, never mirrored in the SPA. **Five families only**: `admin`, `manage`, `media_type`, `self`, `view`. Content labels and field groups are not offered, because a role cannot express "minus this label" — permission resolution is a union |
| `PATCH /api/roles/{id}` | label/description/sort_order only; no role can be renamed |
| `PUT /api/roles/{id}/permissions` | replaces the set; 422 unknown, 409 if the payload holds a locked-off grant or drops a locked-on one — so any change at all to the `admin` role, whose row is wholly locked |
| `GET/POST/PATCH/DELETE /api/users/…` | `role_id` must exist (422), and on create or a role change must be `user` or `super` (422); a new username or password that fails the checks in `security.py` 422; a username taken ignoring case 409; `PATCH` takes `status` `active` / `disabled` and the four `feature_*` switches, 409 for switching one on for an account that is not `user` or `super` |
| `POST /api/users/{id}/reset-link` | a one-time reset link, returned once; 409 for an account that is not active or is shared. See [authentication.md](authentication.md#reset-links) |
| `GET /api/content-labels/` | the label reference, read with `admin.authz` **or** `manage.catalog` — see [api.md](api.md#apicontent-labels). No route creates, renames or deletes a label |
| `GET/PUT /api/content-labels/entry/{media_type}/{entry_id}` | list / replace an entry's label keys; `nsfw` is added beside a label that brings it. 400 unknown type, 404 entry, 422 unknown label, 422 a set dropping `nsfw` while a label that brings it stays, 422 a set naming a gated label the type may not carry (`h-game` on a hentai, any gated label on an ungated type), 422 a set without the required label on a gated entry (`h-comic` on an h-comic, `h-game` on an h-game, `hentai` on a hentai) |
| `GET/PUT /api/content-labels/collection/{collection_id}` | the same for a collection, `nsfw` rule included; 404 a missing or hidden collection. No gated-type rule: a collection has no type |
| `GET/PUT /api/content-labels/franchise/{franchise_id}` | the same for a franchise, `nsfw` rule included; 422 a set without the required label on a franchise whose type includes `H-Comic` / `H-Game` / `Hentai` |
| `GET/PUT /api/content-labels/series/{series_id}` | the same for a series, `nsfw` rule included; 404 a missing or hidden series. No gated-type rule |

`ContentLabelResponse` carries no `permission` field: a label is not a
permission. It decides which objects a mode shows, on the object axis; no role
holds one. The reference shows the label's `key`.

The role and user routes are behind `require_admin_authz`, and every write
calls `cache.bump()`; the label routes are gated as their rows say.

### Editing modes: `/api/access-modes`

| Method & path | Notes |
|---|---|
| `GET /api/access-modes/`, `GET /{id}` | each mode with its derived `label_keys` and `field_group_keys`, its `rank` in `MODE_ORDER` (null for a key outside it), and `user_count` — the accounts whose ceiling reaches the mode |
| `PATCH /{id}` | `label`, `description`, `sort_order` |

All under `admin.authz`; `PATCH` calls `cache.bump()`. There is no route that
creates, deletes or regrants a mode.

- **What a mode shows is the code's.** `label_keys` and `field_group_keys` are
  the same derivation `cache.mode_sets` resolves with, so the page cannot show
  an admin a set that differs from what a session in the mode gets.
- **Nothing here touches the anonymous policy.** `PATCH` changes a mode's
  label, description and sort order and that is all — not its `key`; which
  mode a logged-out visitor gets is `safe`, by key, and no endpoint can move
  it.
- **`is_system` is never settable through the API.** It marks the four modes
  the seeder maintains.

### Assigning modes: `PUT /api/users/{id}/access-modes`

Replaces an account's whole object axis - ceiling, login default and denials -
in one payload (`{ceiling, default, denied_label_keys,
denied_field_group_keys}`, mode keys), matching `PUT /roles/{id}/permissions`.
Everything is checked before anything is written. The one writer of the two
columns is `modes.set_mode_ceiling(db, user, ceiling_key, default_key)`, which
the route calls; it raises `ValueError` - the route's 422 - on an unknown key,
on one of the pair being null, and on a default above the ceiling. It accepts
`unrestricted`. It also deletes the account's denials that the new ceiling
does not show, flushes and bumps, and never commits.

**The denial rule is enforced twice, and neither half would be enough alone.** The
server refuses a denial naming something the ceiling does not show (422,
naming the strays): the ceiling is an upper bound, so such a denial subtracts
nothing in any mode the account can use, and storing it would be a no-op that
reads like a setting. "Shows" is `cache.mode_sets` of the ceiling's mode —
the derived sets (`labels_shown_in`, `field_groups_shown_in`), with
`unrestricted` showing every label row and every field group. The panel
renders **the ceiling's own list with tick-to-deny**, which makes the control
structurally incapable of asking for one. A UI that cannot express the
invalid thing paired with a server that would accept it is one refactor away
from a silent no-op; a server rule with no matching affordance is an error
people hit and work around.

Both null is allowed - an account with no mode resolves the empty object set,
fail-closed, and a legitimate way to park somebody; its denials go with it.
The users table calls that state out in red, because it is correct and looks
exactly like a broken site — except on the admin account's row, which reads
`No mode (admin)`, because there it is the only state there is.

**A new account starts at ceiling `normal`, default `normal`** - the columns'
default, so an account created on `/users` and one restored by a Pull from a
sheet that predates the columns both get it. `normal` holds no labelled entry
and every field of a visible one: narrow enough that an invitee is widened
deliberately, wide enough that the invitation does not look broken.

**The `admin` account has no mode**: ceiling and default NULL, on every
boot. The admin reads no catalogue, so the empty object set is its whole
object axis, and a route that forgot a permission check still shows it
nothing. The lifespan's INSERT takes the columns' `normal` default — a
Python-side default fires even on an explicit None — so
`seed.ensure_admin_accounts_modeless` parks it afterwards with an UPDATE, and
re-asserts NULL on every admin-role account on every start, whatever a Pull
or a hand edit left, the way `ensure_shared_accounts` re-asserts the shared
modes. `PUT /api/users/{id}/access-modes` on it answers **409** `The admin
account has no mode.`

### Switching mid-session: `POST /api/auth/access-mode`

Narrowing is instant; widening asks for the password again, so nobody widens
a session they merely find logged in. The test is a set comparison - "is the
target's effective set a subset of mine" - and it runs against **effective**
sets, after denials. With denials uniform across an account's modes it agrees
with the rank everywhere except from the empty set, where the subset test is
the right answer (moving from nothing to `safe` is upward by rank, yet adds
nothing: `safe` shows no label and no field group), so the subset test stays
the test.

**Which modes are available** is a rank comparison: a mode at or below the
account's ceiling. `/api/auth/me` lists exactly those, narrowest first.

**A shared account switches like any other.** A switched mode lives in the
`access_mode` cookie of one browser, so one person narrowing changes nothing
for anyone else on the same login. What follows is that anyone using the
shared login can widen it to its ceiling with the shared password, for up to
an hour at a time (`access_mode_override_minutes`). So a shared account's
ceiling is what everyone holding that password may see; its default is only
where a login starts.

`/api/auth/me` advertises the cost per mode as `requires_password`, and the
endpoint enforces it with the **same function**, because the endpoint that
enforces a rule must not be able to disagree with the payload that advertises
it. The SPA never models the rule.

**A SWITCHED-TO MODE IS TEMPORARY; THE DEFAULT IS NOT.** The login cookie
says who is asking and lasts a month; it does not say which mode. Switching to
anything but the account's default sets a second cookie, `access_mode`
(`resolver.MODE_OVERRIDE_COOKIE`):

| Property | Value | Why |
|---|---|---|
| lifetime in the browser | session cookie: no `max_age`, no `expires` | closing the browser drops it |
| token `exp` | a mode **wider** than the default: `ACCESS_MODE_OVERRIDE_MINUTES` (60) after the switch, capped at the login's `exp`; any other mode: the login's `exp` | a browser that restores its session, or is never closed, still leaves a wider mode within the hour |
| token claims | `sub`, `mode`, and `timed: false` on a mode that is not wider | an override minted for another account is ignored; `timed` tells `/me` whether there is an end to publish |
| cleared by | switching to the default, login, logout | a new login always starts in the default |

So a laptop switched to `unrestricted` and left alone is back in its default
mode within the hour. **Wider** is the password prompt's subset test
(`switch_requires_password`) taken against the account's DEFAULT, not against
the mode being left: a target is wider when it shows any label or field group
the default does not, so a mode that adds one thing and drops another is
wider too. It is decided once, at the switch. Every other mode - `safe` under a
`borderline` default, say - holds until the browser closes or the login ends,
so a session narrowed on purpose is not widened back behind its owner's back.

`/api/auth/me` publishes a wider mode's end as `mode.expires_at`, and
`AuthContext` reloads the page just after, so nothing fetched in the old mode
stays on screen. A mode that is not wider publishes `null`: its only end is the
login's, up to a month away, which is past the ~24.8 days a browser
`setTimeout` can wait - a longer delay fires at once, and the page would
reload in a loop. An override minted before the `timed` claim existed carries
none and is read as timed, which every one of them was.

**The login cookie is not reissued by a switch.** Minting a fresh month-long
login on each switch would make toggling between two modes an unlimited
session-extension oracle, and the lifetime here is flat with no refresh flow;
revocation ends a session early and never extends one. `create_access_token` takes an explicit `expires_at` so the
override can be capped at the login's.

A mode above the account's ceiling answers **404**, identically to one that
does not exist, and deliberately **not** flagged `requires_password`: it is not a
password problem, and saying so would invite a prompt that cannot help.

**The control** is `frontend/src/components/layout/ModeSwitcher.jsx`, mounted
in the site chrome. Four rules it does not get to decide, kept here because
each is easy to get wrong from the browser and none is visible from the
component alone:

- **It reads no permission**, and it is the one control in the SPA for which
  that is right. A signed-in account with a ceiling above `safe` can always
  narrow, so gating it would hide it from the `user` role - the account that
  most needs to narrow itself.
- **It renders only above ONE available mode.** A control with one option is
  noise. An account whose ceiling is `safe` holds that one mode and never
  sees the control.
- **`requires_password` comes from the server**, per mode, on
  `/api/auth/me`. Never recompute the subset test in the browser: two
  implementations of one rule drift, and the browser's is the one nobody
  tested.
- **On success it loads the page again from scratch** - a real browser
  navigation, not a client-side route change. A mode is a ceiling on what the
  session may SEE, so every answer already on screen was computed under the
  old ceiling: narrowing leaves rows visible that the new mode hides, widening
  leaves them missing. Refetching `/api/auth/me` alone fixes neither, because
  the stale rows live in the React Query cache and in component state, not in
  the auth snapshot. There is no success toast, for the same reason: the load
  discards it.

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

## Admin UI

| Page | File | What it does |
|---|---|---|
| Roles | `frontend/src/pages/admin/Roles.jsx` | the five roles, no create or delete; checkbox grid per family from `/api/roles/catalog`, locked cells drawn disabled, so the `admin` row — locked in every cell — draws wholly disabled with no Save button; each role's list entry counts its grants; a box shows the permission's label only, not the catalog's description, and the selected role's heading shows its stored `description`, if any |
| Users | `frontend/src/pages/admin/Users.jsx` | create users, reset passwords, delete (not an admin or shared row); the Access column is a read-only summary (`<ceiling> / <default>`, `(narrowed)` with denials, `No mode (admin)`, and each feature switch that is on); every edit is in the row's **Edit** dialog: the role (User or Super; an admin or shared account's role is text), the password, the request limit, the four feature switches (Quotes & memes, Favourites, Music status, Mod status) on a `user` or `super` account, and the ceiling, the default (offered only up to the ceiling) and the denials (the ceiling's own items) on every account but the admin, shared ones included |
| Content Labels | `frontend/src/pages/admin/ContentLabels.jsx` | the read-only label reference: name, key, description, a chip per mode that shows the label, "also carries NSFW", and entry, collection, franchise and series counts. Reached by `admin` and `super` (`<ProtectedRoute anyPermission>`), from the Note section of the nav |
| Access Modes | `frontend/src/pages/admin/AccessModes.jsx` | one card per mode, narrowest first: editable name and description, `user_count`, and the derived labels and field groups read-only |
| Label picker | `frontend/src/components/forms/ContentLabelPicker.jsx` | rendered **once** on Add and once on Modify (not in the per-type tabs); on Add the parent holds the selection and `PUT`s after create, mirroring the credits control |
| Field groups | — | **No page exists.** Their contents are `FIELD_GROUPS` in code, and the lowest mode that shows each is `FIELD_GROUP_LOWEST_MODE`; `/access-modes` shows which modes show them, read-only. See [Changing which columns a group hides](#changing-which-columns-a-group-hides--code-only). |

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
| which media types / field-group families exist | | `permissions.py`, the registry |

Some blocks the SPA hides itself, asking `useAuth().has(...)` for a key
`/api/auth/me` already carries. The component is named in JSX, not declared anywhere server-side — there is no `ui_block` field and
never was a mapping behind it.
Where the server already blanks the value there is nothing to ask —
`ScoreBlock.jsx` drops its "Last updated" figure on a null timestamp, so the
component stays presentational. Either way this is cosmetic; every gate that
matters is enforced server-side.

## Tests

| File | Covers |
|---|---|
| `tests/unit/test_rbac_permissions.py` | catalog, naming, `split_perm` |
| `tests/unit/test_rbac_viewer.py` | `Viewer.has` as plain membership, the admin holding no permission nobody granted, guest |
| `tests/unit/test_field_groups.py` | every declared column/link field exists |
| `tests/api/test_rbac_core.py` | seed idempotence, `/me` never raises, deleted-user / de-admined tokens rejected |
| `tests/api/test_rbac_admin_api.py` | roles/users/labels routes, 409/422 guards |
| `tests/api/test_group_content_labels.py` | labels on collections and series and the cascade: an unlabelled tree hides nothing; a collection's label hides the whole tree, a franchise's its series and entries but not its collection, a series' itself and its entries only (not its franchise or a sibling); moving a franchise out of a labelled collection reveals it; a labelled collection and series absent from lists and search; `tier_visible` and `filter_visible_pairs` on collection and series ids; per tier, assignment adding `nsfw`, refusing to drop it, 422 on an unknown key, 404 to a narrow editor and refused to a plain user; group responses carrying their own labels; the reference counting each tier; `add_missing_nsfw` on a group. Every refusal pairs with `owner_client`, and `nsfw_label` makes refusal possible |
| `tests/api/test_person_carries_no_labels.py` | a person carries no labels: no `person_content_label` table or model, no `/api/content-labels/person/{id}` route, no `content_labels` on a person response (the rating still there), no `person_count` on the label reference read with an entry label attached, no `Person Content Label` sheet tab |
| `tests/api/test_order_hidden_owner.py` | an order owned by a hidden collection, franchise or series (and a series under a hidden franchise) is absent from `/lists`, filtered and not, 404 on its detail, its follow and its candidates, and left out of `/follows`; a hidden relations scope is 404 on `/graph` at every tier and on the scope listing. Every refusal pairs with `user_client` (`unrestricted`), and the `nsfw` label on the owner makes refusal possible |
| `tests/api/test_mode_ceiling.py` | `set_mode_ceiling`'s refusals and acceptances, denial pruning on a lowered ceiling, a switch above the ceiling 404 with the mirror at and below it, a live override above a just-lowered ceiling resolving nothing, `/me` listing exactly the modes up to the ceiling, a denial applying in every mode that shows it, a denial the ceiling does not show 422 with the mirror, a new account at `normal` / `normal`, and the three `ck_users_mode_*` constraints |
| `tests/api/test_labels_in_code.py` | the six labels and their lowest modes, each mode showing everything the mode below shows, a session in each mode seeing exactly its labels (refusals paired with the mode above), restricted sources withheld in `safe`, the removed create/delete/regrant routes absent, a mode's name still adjustable, the reference read by admin and super and refused to a member, `ensure_labels` restoring a missing label and a rewritten name |
| `tests/api/test_user_mode_constraint.py` | `ck_users_mode_keys`: no account can be given a mode that does not exist |
| `tests/api/test_role_locks.py` | the locked-grant table and both halves that read it: what the role list serves, what the write path refuses, and what the seed reconciles; the admin row wholly fixed, served wholly locked, and any change to it refused |
| `tests/api/test_fixed_roles.py` | no route creates or deletes a role; the seed creates exactly the five; an unknown name is locked out of everything; `shared`'s and `user`'s locks refused on save with the free-cell mirror; boot drops a stored `manage.catalog` from `user`; a gated type refused on `guest` and `shared` and required on `user`, each ordinary type free for all three, and boot reconciling the gated types both ways |
| `tests/api/test_shared_accounts.py` | the seed creates both shared accounts at their own mode with limit 10 and an unusable password (login refused until the admin sets one, with the mirror); a hand-edited role restored on the next seed run, the admin's mode, password, status and limit untouched, and an account with no mode given its seeded one back; a shared account files a request and cannot read quotes or memes or change its own password; it narrows without the password, widens only with it (401 `requires_password` first), a wider mode is on the timed cookie and a narrower one is not, it cannot reach past its ceiling (404), and `/me` offers it every mode up to its ceiling |
| `tests/api/test_users_router.py` | `/users`' role guards: create or change to a role other than `user` / `super` 422, the admin's and a shared account's role 409, a shared account's delete and access-modes 409 — each with its accepted mirror |
| `tests/api/test_admin_not_root.py` | the admin is not root, each refusal against a row that is there with the mirror beside it: refused (401) a catalogue read and write that `owner_client` makes; reaches each of its pages' APIs and writes announcements; reads the real System Options entity counts against seeded people, a studio, publishers and a character, which a member is refused; is refused every option write (401) that super makes; cannot edit or delete a member's personal note (404) while its author can; writes no catalogue note while super does; the seeded admin has no mode, cannot be deleted (409) and takes no mode (409), each with a member's mirror |
| `tests/api/test_admin_page_permissions.py` | the four admin-page keys: a catalogue editor (`manage.catalog` plus the member set) is refused every announcement write, the Note pages' reads, the image library and the Resources page's reads and writes, against rows that are there; `super`, and an account holding only the page's key over guest reads, reach each; a member is refused `/resources` while super reads it; form and picker defaults and every `/api/options` write stay on `manage.catalog`, and `manage.options` alone opens none of them |
| `tests/api/test_pull_users_first.py` | Pull All restores the Users tab before every tab that files rows under the installation owner, asserted on the order Pull actually iterates |
| `tests/api/test_admin_compat.py` | characterization test: every route enumerated from the app itself must stay gated by one of the three capabilities, so a route that loses its guard in a refactor fails here |
| `tests/api/test_capability_dependencies.py` | `require_admin_authz` / `require_manage_catalog` / `require_manage_pipelines` each answer 401, never 403; the admin passes `admin.authz` and `manage.pipelines` and is refused `manage.catalog` |
| `tests/api/test_catalog_router_gates.py` | a `super` account may edit the catalogue, an ordinary `user` may not - one representative route per router family, pinning that the *right* capability was chosen |
| `tests/api/test_no_bare_admin_permission.py` | the bare `admin` permission is absent from `static_catalog()`, and no module imports a single all-powerful admin dependency |
| `tests/api/test_media_type_gating.py` | whole type disappears, 404 on detail |
| `tests/api/test_field_gating.py` | link and source stripping; the narrowest viewer there is still gets credits, both timestamps and `system_id`; and a probe group stands the columns flavour up so the copy-not-setattr rule stays tested with no real column group left |
| `tests/api/test_cover_viewer_cache.py` | a warm cover request runs no viewer query (anonymous, narrowed and the owner, by statement count); a session warming the cache lends nothing to another; labelling an entry reaches the next cover request because no cache holds what an entry carries, and a new denial and a deleted account each reach it through `bump()`; an unbumped change expires on the TTL (clock moved by hand); an entry never outlives its token; an answer resolved across a bump is not kept, mirrored by the same call without one being a hit. `hidden_anime` keeps every refusal from being vacuous |
| `tests/api/test_cover_images_are_gated.py` | a hidden entry's cover 404s and the same file 200s for a session that sees the entry, the lying-folder case, and that `/static/covers/` no longer answers. The written file and `nsfw_label` are load-bearing: a missing file 404s too, and an empty label set makes every refusal vacuous |
| `tests/api/test_owner_not_admin.py` | no admin-role account is the installation owner: `installation_owner_id()` passes an admin flag holder over (mirror: a member holder wins), boot clears the flag from an admin account (mirror: a member owner keeps it), Pull restores an admin row without the flag and leaves the local holder its flag (mirror: a super row takes it), and `/api/users` neither makes a flagged account admin (422; mirror: `super` succeeds) nor sets the flag |
| `tests/api/test_shared_record_visibility.py` | the shared-record rule: a person, seiyuu, character, studio, publisher or vocabulary value connected only to label-hidden entries is hidden, one visible connection keeps it visible with the hidden one omitted, no connections stays visible, a type gap hides nothing; series under a hidden franchise; entity photos; notes on a hidden series; and scope connections through a gated type registered for the test (`manga` pointed at `nsfw`), independent of h-comic. Every refusal pairs with `owner_client` seeing the same record |
| `tests/api/test_h_comic_entries.py` | h-comic: the label stamped on every router write path and refused removal (422) and deletion (no route), guest / `normal` / `borderline` 404 and absent from list and search while `unrestricted` sees it, only `unrestricted` shows the label, `visible_gated_types`, no `h-comic` search bucket for a narrow session, `PUT /api/me/list` running the list hook, H-Comic franchises labelled and segregated from mainstream ones |
| `tests/api/test_hentai_entries.py` | hentai: the same set as h-comic's - label stamped, refused removal and deletion, narrow modes 404 while `unrestricted` sees it, only `unrestricted` shows the label - plus its franchise family |
| `tests/api/test_hentai_shared_records.py` | a studio, director or author credited only on hentai is hidden (the author from guest and from an h-comic-only session alike), one also on an anime is not, and an author also on the h-comic the hentai adapts is seen through the h-comic alone by an h-comic-only session and through both by `unrestricted`; an H Genre value used only by hentai is hidden; `/api/constants` for a session seeing neither gated type and for one seeing h-comic only (`unrestricted` with `hentai` denied, both labels present) |
| `tests/api/test_franchise_family.py` | franchise families: a `franchise_id` of another family refused on create, `PUT` and `PATCH`, in both directions, a franchise type spanning two families refused, a franchise holding mainstream entries not retyped into the gated family - each with its accepted mirror |
| `tests/api/test_franchise_families.py` | the restricted family: `"Anime, Hentai"` and `"Anime, H-Game"` refused on every write path and `"H-Comic, Hentai"` and `"H-Comic, Hentai, H-Game"` accepted, a franchise holding a hentai not retyped mainstream, both gated labels on an `H-Comic, Hentai` franchise and neither removable, all three on an `H-Comic, Hentai, H-Game` one, an h-comic and its hentai resolving to one franchise, a mainstream entry matching no restricted franchise |
| `tests/unit/test_search_gated_buckets.py` | every gated type's `SearchBuckets` field defaults to absent, so a new gated type cannot put its key back |
| `tests/api/test_h_game_entries.py` | h-game: CRUD and the vocabularies (422 on a change to an off-list value, on create, update and the tracker PATCH), the DLC chain, purchase records on h-game and still on game, the `h-game` label stamped on every write path and refused removal (422) and deletion (no route), guest / `normal` / `borderline` 404 while `unrestricted` sees it, the restricted family: an h-game refused from a `Game` or `Anime` franchise both ways, by name and by id, and `"Anime, H-Game"` refused, each mirrored by an h-game accepted into an `H-Game`, `H-Comic` or `Hentai` franchise, by name and by id, and by `"H-Comic, Hentai, H-Game"` accepted with all three labels |
| `tests/api/test_h_game_shared_records.py` | a studio, an H Game Genre or H Game Theme value and an H Genre value connected only to h-game are hidden, and an unused H Game value is hidden too; an unused game genre stays visible; the notes registry, `/api/constants` and the external-API catalogue leave h-game out for a narrow session, with the `unrestricted` mirror |
| `tests/api/test_h_comic_shared_records.py` | people in every h-comic role, a club with no credit, characters and vocabulary values connected only to h-comic are hidden; club membership filters hidden members and reveals nobody |
| `tests/api/test_visibility.py` | label hiding on lists/detail — asserts on `response.text` so an id cannot leak through any field |
| `tests/api/test_visibility_aggregates.py` | quotes, memes, credits, notes, plan, relations, orders, person counts |
| `tests/api/test_visibility_graph.py` | `/graph` filtering |
| `tests/api/test_resources.py` | the Resources page: a guest and a `user` are refused the read (401) against a populated tree, which `super` reads; both are refused every write (401), and the same writes succeed for a `manage.resources` holder |
| `tests/api/test_user_rating.py`, `test_user_rating_sheets.py` | two accounts rating one row each read their own, a guest reads null, every write without `self.list` (the admin's included) is 401 against an existing row and changes nothing, the vocabularies on all eight owners, writes following reads, merges moving rows; the two Sheets tabs round-tripping and an old sheet's columns landing on the owner |
| `tests/api/test_guest_has_no_list.py` | a guest reads no status, rating or progress; the personal-column filter matches nothing rather than cross-joining; `installation_owner_id` answers the flag holder over every fallback, and a member over the admin |
| `tests/api/test_viewer_user_id.py` | `Viewer.user_id`, and that `acting_user_id` does **not** fall back |
| `tests/api/test_view_permissions.py` | the `view` family: the seven keys in the catalog with labels, `view.personal` in neither the catalog nor any seeded role, offered by the role editor, the seed defaults, `super` holding all seven by lock with the entity keys free below it; every gated read refused to a guest and read by a holder against populated rows, a seeded member reading no entity page, and each key opening exactly its own reads; entity writes still need `manage.catalog` and do not need the read; group, entity and book-unit ratings, expectations and remarks the viewer's own - null for a guest and for another viewer, the member's own through list, detail and search, and a catalogue manager's own rather than the member's |
| `tests/api/test_view_random_picker.py` | `view.random_picker`: in the catalog with a label; locked on for `super`, `user` and `shared` and off for `guest` and `admin` (the admin's by its fixed set, asserted rather than coded); the seed defaults following the locks; saving `guest` with it or `shared` without it 409; the picker-defaults read 401 for a guest against saved defaults and read by `shared` and `user`; `view.extras` gone from the catalog |
| `tests/api/test_view_statistics.py` | `view.statistics`: in the catalog with a label; locked on for `super`, `user` and `shared` and off for `guest` and `admin`; the seed defaults following the locks; saving `guest` with it or `shared` without it 409; `/api/statistics/catalogue` 401 for a guest (which reads the same anime through `/api/anime/`, so the refusal is the gate) and for the admin, and read by `shared`, `user` and `super` |
| `tests/api/test_account_features.py` | the feature switches: quotes and memes refused to a member without the switch and read with it, against a populated quote and meme; refused to a guest; the admin reading neither; a member's role grants opening neither resources nor quotes; `/me`'s `features` for a member, a guest and the admin (none); switching one on for a shared or the admin account 409 with the user and super mirrors; switching off always allowed; a stored switch on a shared account opening nothing |
| `tests/api/test_note_scope_reads.py`, `test_note_scope_writes.py` | personal note sections filter by author; catalogue sections do not; who may write which |
| `tests/api/test_private_user_data.py` | there is no profile or community route and no settings write; an `author` parameter is ignored and a viewer reads only their own personal notes, against a second account's note on the same entry; `sources_restricted` is the only field group, and a viewer holding none still gets the `other` sources while losing the `restricted` ones; an older Users tab carrying `list_is_public` Pulls cleanly |
| `frontend/src/components/info/ScoreBlock.test.jsx` | the "Last updated" figure is dropped, not blanked to `—` |
| `frontend/src/components/tracker/trackerGuard.test.jsx` | the "My tracker" card is withheld from a logged-out visitor |

## Why it is built this way

- **RBAC over tiers.** A fixed ladder (guest < member < admin) cannot express
  "sees anime but not personal reviews" without a new tier per combination;
  named permissions, granted per role, can.
- **401, not 403.** The SPA already redirects on one error shape; and a 403
  would confirm the resource exists. Hidden data is 404.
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

### Two families

- **`field_group.<key>`** answers *may you see this* over the columns, link
  fields and source buckets of a media type. `field_gate` applies it to a
  response.
- **`self.<key>`** answers *may you write your own*, and each key names a
  router dependency.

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
  shape the SPA redirects on. **404 means this object is not yours to see** —
  the object axis, answered in the same words a genuinely absent row gets.
  **The one 403 in the app is `POST /api/auth/login`'s**, for a pending or
  disabled account that gave the right password (`app/routers/auth.py`); no
  gate answers 403, and adding one "for clarity" is the
  failure this rule exists to prevent: a 403 confirms the row exists exactly
  as surely as a 200 does. `app/routers/note.py` carries the comment saying so
  at the site that most invites one.
- **Test with two accounts.** Two defects once survived the entire suite
  because only one user ever existed: `POST /{type}/{id}/complete` wrote to
  another account's list rather than the caller's, and a guest filtering on a
  personal column cross-joined `user_media_list` and matched every account's
  rows. Any per-user surface needs a two-account test.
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
- **Migrations must not import ORM models**, which is enforced rather than
  advised: `tests/unit/test_migration_imports.py` fails any revision under
  `alembic/versions/` that imports from `app`. A revision has to be
  self-contained, because a query through a live model selects every column
  that model declares *today* and breaks the moment a later migration adds one.

## What is not built

- **Seasonal counts include hidden entries.** In [Accepted
  residuals](#accepted-residuals) with its blast radius.
