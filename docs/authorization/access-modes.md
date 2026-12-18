# Access modes

Last verified: 2026-12-13

## Access modes — which OBJECTS those operations reach

The four modes are `MODE_ORDER` in `app/services/rbac/seed_modes.py`,
narrowest first. Each content label (`CONTENT_LABELS` in
`app/services/rbac/labels.py`) and each field group
(`FIELD_GROUP_LOWEST_MODE`) names the **lowest mode that shows it**, and a mode
shows everything whose lowest mode is at or below it. Nothing about it is
stored: `cache.mode_sets()` derives both sets from the mode's key. A mode shows
content labels and field groups and nothing else.

A label the mode does not show means the session never learns an entry carrying
it exists — absent from lists, search, relations, orders, quotes and memes, 404
on its detail page. Without `field_group.sources_restricted` it gets a source
list with the `restricted` bucket missing. Which fields a group covers is
[Field groups](field-gating.md#field-groups).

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
  description and `sort_order`, which orders the API's list and nothing else —
  and because a session's mode claim names a row by id.
  `ensure_access_mode_seed` creates a missing row and never overwrites a name
  or description; nothing else creates or deletes one.
- **The six labels are code.** The rows hold an id and a key
  ([data-model/content-labels.md](../data-model/content-labels.md)), and every
  reader (the picker, the chips, `/api/content-labels`) takes a label's name,
  description and order from the code by key. A row the code does not name is
  the migration's to handle (`l1a2belcode3`), which deletes it when nothing
  cites it and otherwise stops, naming it. An `access_mode` row whose key is
  not one of the four is deleted outright: `ck_users_mode_keys` means no
  account can be using one.
- **A label that brings `nsfw` is stored together with `nsfw`** — not
  implied. Which labels do, what a save refuses and what Pull and Calculate
  add back are
  [R9](../business-logic/R09-labels-and-gated-types.md#labels-that-bring-nsfw-with-them).
  `app/services/domain/label_rules.py` is the one place the rule is applied;
  every write path goes through it, the gated auto-label and the invariant pass
  (`enforce_gated_label_invariants`) included. It never hides anything new:
  `nsfw` is shown from `normal`, and every label that brings it is hidden at or
  below it. The reference says so per label (`also_carries`).
- **A label and its Label tag are kept in step on an entry, both ways**
  (`app/services/domain/label_tags.py`; the pairs and what wins are
  [R9](../business-logic/R09-labels-and-gated-types.md#labels-and-their-matching-tags-kept-in-step)).
  The entry label PUT rewrites the entry's label tags, and a `PUT
  /api/credits/...` naming `tags.label` rewrites its labels, so **a tag edit
  changes who can see the entry** - both are `manage.catalog` writes, gated on
  the entry. A refused save is a 422 that writes nothing. After a Pull of a
  Label-field entry tab or `Media Content Label`, and in the invariant pass,
  `reconcile_label_tags` lets **the label win**, since the label decides
  visibility and a sheet's tag column is a copy.
- **An account has a ceiling.** It may use every mode ranked at or below
  `users.mode_ceiling`, and what it reaches in the active one is that mode's
  sets minus the account's `user_access_mode_denial` rows. A denial hangs off
  the account, so it applies in **every** mode the account uses, and it may
  only name something the ceiling shows; there is no grant counterpart, so
  the effective set is always a subset of the column above. Both columns NULL
  is **no mode**: the account resolves the empty set.

**Effective access is the two read together.** `super` in `safe` can write the
catalogue but cannot see a labelled entry to write it, which is the whole
reason the axes are separate.

**Withheld fields are absent, not blanked**, in the API and the UI both: no `—`
placeholder, because a placeholder announces what it conceals.

## Editing modes: `/api/access-modes`

The routes, all under `admin.authz`, are
[api/authorization.md](../api/authorization.md#apiaccess-modes--admin-adminauthz).
Only a mode's `label`, `description` and `sort_order` are adjustable; no route
creates, deletes or regrants a mode.

- **What a mode shows is the code's.** `label_keys` and `field_group_keys` are
  the same derivation `cache.mode_sets` resolves with, so the page cannot show
  an admin a set that differs from what a session in the mode gets.
- **Nothing here touches the anonymous policy**: which mode a logged-out
  visitor gets is `safe`, by key, and no endpoint can move it.

## Assigning modes: `PUT /api/users/{id}/access-modes`

Replaces an account's whole object axis - ceiling, login default and denials -
in one payload; the body and every refusal are
[api/authorization.md](../api/authorization.md#put-apiusersidaccess-modes--admin-adminauthz).
Everything is checked before anything is written. The one writer of the two
columns is `modes.set_mode_ceiling(db, user, ceiling_key, default_key)`. It
accepts `unrestricted`, deletes the account's denials that the new ceiling does
not show, flushes and bumps, and never commits.

**The denial rule is enforced twice, and neither half would be enough alone.**
The server refuses a denial naming something the ceiling does not show (422),
because it would be a no-op that reads like a setting. The panel renders **the
ceiling's own list with tick-to-show boxes, unticked to deny**, which makes the
control structurally incapable of asking for one. A UI that cannot express the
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

**The `admin` account has no mode**: ceiling and default NULL, so it resolves
the empty object set, and even a route that forgot a permission check shows it
no catalogue row. The lifespan's INSERT takes the columns' `normal` default — a
Python-side default fires even on an explicit None — so
`seed.ensure_admin_accounts_modeless` parks it afterwards with an UPDATE, and
re-asserts NULL on every admin-role account on every start, whatever a Pull
or a hand edit left. `PUT /api/users/{id}/access-modes` on it answers **409**
`The admin account has no mode.`

## Switching mid-session: `POST /api/auth/access-mode`

Narrowing is instant; widening asks for the password again, so nobody widens
a session they merely find logged in. The test is a set comparison - "is the
target's effective set a subset of mine" - and it runs against **effective**
sets, after denials. It agrees with the rank everywhere except from the empty
set, where the subset test is the right answer: moving from nothing to `safe`
is upward by rank, yet adds nothing.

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
endpoint enforces it with the **same function**, so the two cannot disagree.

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
in the site chrome. Four rules it does not get to decide:

- **It reads no permission**, and it is the one control in the SPA for which
  that is right. A signed-in account with a ceiling above `safe` can always
  narrow, so gating it would hide it from the `user` role - the account that
  most needs to narrow itself.
- **It renders only above ONE available mode.** An account whose ceiling is
  `safe` never sees the control.
- **`requires_password` comes from the server**, per mode, on
  `/api/auth/me`. Never recompute the subset test in the browser: two
  implementations of one rule drift, and the browser's is the one nobody
  tested.
- **On success it loads the page again from scratch** - a real browser
  navigation, not a client-side route change. Every answer already on screen
  was computed under the old ceiling: narrowing leaves rows visible that the
  new mode hides, widening leaves them missing. Refetching `/api/auth/me` alone
  fixes neither. There is no success toast: the load discards it.
