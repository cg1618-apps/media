# What each role and mode holds

Last verified: 2026-12-13

Rules: [access](../business-logic/access/roles-and-visibility.md#roles-and-permissions).

The role matrix below is the seed — what `ensure_rbac_seed` creates on a
fresh database. It is editable afterwards (`/roles`), and the seeder **tops up
only a role holding nothing at all**, so a grant an admin removed is never
handed back on restart. An established installation can therefore differ from
it; read the rows, do not assume them.

The mode matrix is not a seed. It is code, and every database shows the same.

## Roles — what an account may DO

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
  narrow session (see [Gated types](shared-and-gated.md#gated-types)) — so the lock decides only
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
  [The admin account holds no user data](guests.md#the-admin-account-holds-no-user-data).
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
  [What a guest sees](guests.md#what-a-guest-sees). The family is a free choice on
  `guest` rather than locked off: opening search or the entity pages to the
  public is an administrator's call, not a safety rule.
- **No role holds a content label or a field group.** Neither family is in
  `catalog()`, so neither can be granted here — they are the other axis.

### Locked grants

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
  feature switches](permissions.md#per-account-feature-switches)).
- **A name outside the five gets everything locked off.** No such role can
  exist (no route creates one); should one appear anyway, a lock table must not hand a
  stranger the free choices.
- **One table, three readers.** `RoleResponse` serves `locked_on` /
  `locked_off`, so the editor draws those boxes disabled; `PUT
  /api/roles/{id}/permissions` refuses a payload that disagrees; and `ensure_rbac_seed` reconciles every stored grant set on
  start, adding a missing locked-on grant and dropping a locked-off one. The
  seed rule that tops up only a role holding nothing at all still governs
  everything else, so a deliberate removal of a *free* grant survives a
  restart. A locked one does not, because it was never anyone's to remove.

## What each role can DO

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
  [Access modes](access-modes.md#access-modes--which-objects-those-operations-reach).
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
