# Access modes

Last verified: 2026-12-13

## Access modes — which OBJECTS those operations reach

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

## What each mode lets a session SEE

Same reading for the object axis: the matrix above is what a mode shows,
this is what showing it means.

| Item | Without it, a session… | `safe` | `normal` | `borderline` | `unrestricted` |
|---|---|---|---|---|---|
| a content label | never learns an entry carrying that label exists — absent from lists, search, relations, orders, quotes and memes, 404 on its detail page | none | `nsfw`, `ecchi` | adds `erotica` | every label row |
| `field_group.sources_restricted` | gets a source list with the `restricted` bucket missing | **—** | yes | yes | yes |

Which fields each group covers is [Field groups](field-gating.md#field-groups); it is not
restated here, or the two copies drift.

- **Withheld fields are absent, not blanked**, in the API and the UI both: no
  `—` placeholder, because a placeholder announces what it conceals.

## Editing modes: `/api/access-modes`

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

## Assigning modes: `PUT /api/users/{id}/access-modes`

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

## Switching mid-session: `POST /api/auth/access-mode`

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
reload in a loop. An override with no `timed` claim is read as timed.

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
