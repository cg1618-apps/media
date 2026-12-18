# Permission catalog

Last verified: 2026-12-13

## Permission catalog (code)

`app/services/rbac/permissions.py`. A permission is `<family>.<key>`.

There is no bare `admin` permission. Administration is split into named
permissions, so an account can administer *who* may do what without also being
handed the catalogue, or vice versa:

| Name | Meaning | Source of keys |
|---|---|---|
| `admin.authz` | may **change who may do what** — roles, accounts, each account's mode ceiling, default and denials, and the access modes' names and descriptions | `ADMIN_PERMISSION_KEYS` in `app/services/rbac/permissions.py` |
| `manage.catalog` | may **write the catalogue** — entries, groups, people, credits, relations, orders, a game's choice graph, quotes, memes, catalogue notes, form and picker defaults, and **which labels an entry or a group carries** | `MANAGE_PERMISSION_KEYS` in the same module, as for every `manage.*` |
| `manage.pipelines` | may **run a pipeline** — Backup, Pull, Fill, Replace, Calculate | same |
| `manage.requests` | may **handle requests** — the request inbox: read every account's requests, set their status, delete them — and **the 待補充 Needs Work marks**: mark an entry or a group as not complete yet, change or clear the mark, and read the Needs Work page (every route on `/api/needs-work`) | same |
| `manage.announcements` | may **write, edit and remove the announcements** (`/api/announcements` writes; the list is public) | same |
| `manage.options` | may read **the Note pages** and use **the Alias Review page** — [below](#manageoptions) | same |
| `manage.images` | may use **the image library** — every route on `/api/images` — and **edit a person's gallery of works**: upload, caption, reorder and remove on `/api/person/{id}/work-images` (reading it is `view.person`'s) | same |
| `manage.resources` | may **read and edit the site-wide Resources page** — every route on `/api/resources`, reads included | same |
| `media_type.<key>` | may see any entry of that type; keys are hyphenated (`media_type.tv-show`) | `MEDIA_TYPE_KEYS` in `app/utils/media_resolver.py` |
| `self.<key>` | may **write** your own rows of that kind, or change your own password — [below](#the-self-family) | `SELF_PERMISSION_KEYS` in `app/services/rbac/permissions.py` |
| `view.<key>` | may **read** one part of the site beyond the libraries and their detail pages — see the table below | `VIEW_PERMISSION_KEYS` in `app/services/rbac/permissions.py` |

`manage.announcements`, `manage.options`, `manage.images` and
`manage.resources` are `ADMIN_PAGE_PERMISSIONS`: the admin's own pages beyond
accounts and pipelines.

Which role holds what is [the role matrix](roles.md#roles--what-an-account-may-do).

### `manage.options`

- **The Note pages** — System Options, Alias Conversion, External APIs:
  `GET /api/options/entity-records` and `GET /api/constants/external-apis`.
- **The Alias Review page**: every route on `/api/aliases` - the pending source
  values, their count, the blocked values, and the map, new option, block and
  unblock actions. Those actions write aliases, option scopes, new options in
  an alias category and the tags they resolve to, so the admin, who holds no
  `manage.catalog`, can settle what a source's genres become
  ([systems/aliases.md](../systems/aliases.md)).

Every `/api/options` write stays `manage.catalog`'s, the key of the Add and
Modify forms where an option is written.

### The `view` family

As the role editor labels it (`VIEW_PERMISSION_LABELS`):

| Permission | Label | Gates |
|---|---|---|
| `view.studio` | View Studios | every read on `/api/studio`. In the SPA: the studio library and pages, and studio names on other pages rendered as links rather than plain text |
| `view.publisher` | View Publishers | every read on `/api/publisher`. In the SPA: the publisher library and pages, and publisher names rendered as links |
| `view.person` | View People | every read on `/api/person`, `?role=` included. In the SPA: the person library (seiyuu are found there under its Type filter), person pages, and staff, author and voice-cast names rendered as links |
| `view.character` | View Characters | every read on `/api/character` and `/api/character-identity`. In the SPA: the character library, character and identity pages, character and identity names rendered as links, and the Characters tab on franchise and series pages |
| `view.search` | Search | `GET /api/search/`. In the SPA: the nav search and `/search` |
| `view.random_picker` | Random Picker | `GET /api/random-picker-defaults/{mode}`. In the SPA: every `/random` route and the Random Picker nav row |
| `view.statistics` | Statistics | `GET /api/statistics/catalogue`. In the SPA: the `/statistics` route and the Statistics nav row |

Each read route depends on its `require_view_<key>` (`resolver.py`) **per
route, not on the router**, so a write on the same router answers to
`manage.catalog` alone and a role holding that is not also required to hold
the read. The seven keys are independent: an admin can open the people pages
and keep the character pages closed, say. The four entity keys are
`ENTITY_VIEW_KEYS`, one per kind.

### The `self` family

| Permission | Writes |
|---|---|
| `self.list` | list rows — status, rating, progress — the plan queue, season ratings, followed orders, own game copies, and the ratings, expectations and remarks of [`user_rating`](field-gating.md#ratings-and-expectations-user_rating) |
| `self.personal_notes` | personal notes, highlights and their group order, done marks and notes on a game's choice graph ([systems/game-choices.md](../systems/game-choices.md)), and own values on catalogue note rows, NG reset included — see [Note scope](writes-and-notes.md#note-scope) |
| `self.requests` | a request or report, and reading and editing your own |
| `self.password` | your own password (`PUT /api/account/password`) |

`self` is the odd family out and deliberately so: every other family answers
"may you *see* this", and this one answers "may you *write* your own". It is
also the only family whose keys are constants rather than derived, because each
one names a router dependency — a `self.<key>` with no route behind it would be
an inert grant.

### What is not in the catalog

Content labels and field groups are the object axis, decided by the session's
access mode, and no role holds one. `/api/auth/me` still lists the session's
field groups in `permissions` as `field_group.<key>` strings beside the role's
permissions, so the SPA asks one `has()` for either; labels are not published
at all.

### Why the keys are split

`manage.pipelines` is separate from `manage.catalog` because the two carry
very different blast radii: an account can fix a typo on an entry without being
able to rewrite every row the sheet carries with a Pull All. `/api/auth/me`'s
`is_admin` flag, which the SPA's `isAdmin` checks read as "may this person
edit the catalogue", means `manage.catalog` — so it is true for `super` and
**false for the admin account**, which holds no `manage.catalog`. A control
that belongs to the administrator asks the admin's own key through `has()`
instead: the authorization-shaped screens ask for `admin.authz`, and the
admin's pages ask their `manage.*` key.

The two **Autofill & update** buttons sit on different keys. On a media
detail page it is the single-entry Replace, `POST
/api/data-control/replace/{type}/{id}`, under the data-control router's
`manage.pipelines`; the button is drawn by `isAdmin`. On a studio, person or
character page it is `POST /api/{kind}/{system_id}/autofill`, gated exactly
as that entity's `PUT` — `manage.catalog` and the shared-record visibility
check — because it runs the fill a save already runs.

`catalog(db)` returns `static_catalog()`: the whole vocabulary is knowable
without a database. Writes to `PUT /api/roles/{id}/permissions` validate every
name against `catalog(db)` and reject unknown ones with **422**, so a grant
naming nothing is never stored. `split_perm()` partitions on the first dot so
hyphenated keys survive.

### Roles

Exactly five roles exist, `ROLE_NAMES` in `app/services/rbac/permissions.py`.
`app/services/rbac/seed.py::ensure_rbac_seed` creates them, and the app reads
all five by name - the lock table keys on every one, and the request limit on
`user`, `shared` and `super` (`app/services/domain/requests.py`). No route
creates, renames or deletes a role:

| Name | `sort_order` | Seeded by |
|---|---|---|
| `guest` | 0 | `default_guest_permissions()` |
| `shared` | 25 | `default_shared_permissions()` |
| `user` | 50 | `default_user_permissions()` |
| `super` | 75 | `default_super_permissions()`, and the four admin-page keys by lock on the first boot |
| `admin` | 100 | `ADMIN_FIXED_PERMISSIONS`, by lock |

What each set holds is [the role matrix](roles.md#roles--what-an-account-may-do).

- `super` is the helper account the named permissions make possible: it can
  write the catalogue and run pipelines without being able to touch roles or
  accounts. Its grants are real rows, inspectable on `/roles` — as every
  role's are, `admin`'s included.
- `shared` is the role of the two shared accounts ([below](#shared-accounts)).
  It holds no gated type: their label would hide the entries anyway at its
  seeded modes.
- `user` is four ideas and not a subsystem: guest reads, the `view.*` reads a
  guest lacks, write-own-list, write-own-personal-notes. Granting this role
  adds **no catalogue-write surface**.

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
[Guards on users](viewer.md#guards-on-users-approutersuserspy). Their mode is not
fixed: the account switches within its ceiling like any other
([Switching mid-session](access-modes.md#switching-mid-session-post-apiauthaccess-mode)). A reset link is
never issued for one ([authentication/accounts.md](../authentication/accounts.md#reset-links)).

### Per-account feature switches

A **feature** is a setting on one ACCOUNT, not a permission on its role: two
`user` accounts can differ in whether they read quotes and memes.
`app/services/rbac/features.py` is what they mean; each is a boolean column on
`users` (`feature_<name>`, see [data-model/access-control.md](../data-model/access-control.md#users)), false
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
  ([google-sheets.md](../external-sources/google-sheets.md)). A sheet without a feature's header
  leaves the local value alone.

## Role seed

`app/services/rbac/seed.py::ensure_rbac_seed` is idempotent and runs from the
app lifespan (`app/main.py`) on every start. It creates any of the five roles
that is missing, tops up only a role that has *no* grants, so a grant an admin
removed is not handed back on restart, and reconciles every role's
[locked grants](roles.md#locked-grants).

So a free grant added to the defaults later reaches an established database
only through a migration that writes it
([notes/decisions/2026-11-03-per-role-and-per-account-switches.md](../notes/decisions/2026-11-03-per-role-and-per-account-switches.md)).
