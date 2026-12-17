# Guests and the admin account

Last verified: 2026-12-13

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
[Ratings and expectations](field-gating.md#ratings-and-expectations-user_rating)); every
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
`user_media_list` in a `WHERE` clause would be an implicit **cross join** and
`?watching_status=Completed` would match rows from *every* account.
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
  [google-sheets.md](../external-sources/google-sheets.md#the-installation-owner)), and Calculate derives no reader's half.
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
the column in [data-model.md](../data-model.md).

**No admin-role account is the installation owner.** Every path that writes
the flag or a role keeps the two apart:

| Path | What it does |
|---|---|
| `/api/users` | Writes no flag at all, and never gives an account the `admin` role: create, approve and `PATCH` take `user` or `super` only (**422**), and the admin account's own role is fixed (**409**). |
| Pull's `Users` tab | Restores an admin-role row **without** the flag and adds a line to `unresolved_refs` (`Users: '<name>' is an admin account and cannot be the installation owner; restored without the flag`). The local holder keeps its flag. |
| Boot | `ensure_no_admin_installation_owner` (`app/services/rbac/seed.py`) clears the flag from any admin-role account, with a warning, beside `ensure_admin_accounts_modeless`. |
| `installation_owner_id()` | Passes over an admin-role flag holder, so a hand-edited database still files rows under an eligible account. |
