# Other pages

Last verified: 2026-12-16

## Pages in two versions: with a list and without

`/seasonal`, `/seasonal/:seasonal_id` and `/future-releases` read the
catalogue, so they sit inside
`<ProtectedRoute anyPermission={LIBRARY_MEDIA_TYPE_PERMISSIONS}>` in
`App.jsx` and their nav rows ask the same list: every viewer that reads an
ordinary media type opens them, a guest and a shared account included, and
the admin, holding none, does not. `/statistics` has two versions too, but
asks its own key, `view.statistics` - super, user and shared - so a guest
has none. Each page asks `useViewScope().ownData`
(`self.list`) once, at the top, and draws one of two components: the
viewer's own version with a list, and the catalogue's without one. The
catalogue version never asks for a per-user read (`/api/seasonal/`,
`/api/plan-next/`, the full lists Statistics counts), so it draws no error
for a viewer those would refuse. `/plan` and `/completions` stay inside
`<ProtectedRoute permission="self.list">`: they are nothing but the
account's own rows.

## Quotes — `/quote` · Memes — `/meme`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#quotes-and-memes-pages).

Files `pages/public/Quotes.jsx`, `Memes.jsx`, shell
`components/layout/GroupedEntryPage.jsx`. Quotes:
`useApiQuery(["quotes-grouped"], "/api/quote/grouped", { params })` with
`media_type`, `is_general`, `is_favorite` (the viewer's own; the toggle
shows only with the `favourites` feature), `needs_review` (admin-only
toggle), `search_query`. Memes: `useApiQuery(["memes-grouped"], "/api/meme/grouped", { params })`
with `owner_type`, `is_favorite` (as on Quotes), `search_query`. The Quotes media-type
filter offers H-Comic, H-Game and Hentai only to a session that can see each type. Both group rows under an
owner card (cover or tier icon; "Unlinked / deleted owner" when missing).
Row actions: copy text/image for everyone; the viewer's own favourite star
(`FavoriteStar`, only with the `favourites` feature, `PUT
/api/me/favorites/{kind}/{id}`); **admin-only** edit (`QuoteForm` /
`MemeForm`, PATCH `/api/quote/{id}` / `/api/meme/{id}`) and delete, followed
by `invalidateQueries` on the grouped key.

## Resources — `/resources`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#resources-page).

Files `pages/public/Resources.jsx`, `components/resources/ResourceTree.jsx`,
`components/resources/ResourceText.jsx`, helpers `lib/resourceTree.js`,
writes `api/mutations/useResourceMutations.js`. One site-wide page of notes,
the admin's and super's alone: the route, the nav row and every
`/api/resources` call ask `manage.resources`, and its holder also gets every
edit control. `useApiQuery(["resources"], "/api/resources")` returns the
top-level nodes with `children` nested to any depth, every level already in
`sort_index` order with groups and items interleaved; the page draws them in
that order and sorts nothing.

- **Reading.** A group is a collapsible heading (chevron, title, child count;
  open by default, collapse state not kept). Top-level groups are bordered
  slips with an `h2`; each level down is indented behind a rule and one
  heading level deeper, capped at `h6`. An item shows its optional title and
  its `content` through `ResourceText`: plain text, newlines and spacing kept
  as typed, every `http://` / `https://` URL a link (trailing sentence
  punctuation, and a `)` that closes no `(` inside the URL, stay outside it).
  Nothing is interpreted as Markdown or HTML, a `javascript:` URL stays text,
  and every link opens in a new tab with `rel="noopener noreferrer"`. Why
  plain text:
  [decisions](../../notes/decisions/2026-11-30-resources-body-is-plain-text.md).
- **Editing** (`has("manage.resources")`, which every reader of the page
  holds; the server refuses writes from anyone else). **Add group** at the top; **Add item** / **Add subgroup** at
  the foot of every group; every row has a grip on its left, and its hover
  toolbar has a **Move to…** list, **Edit** and **Delete**. Edit is inline: a group's
  title, or an item's title and a plain-text box that opens five rows high,
  grows with the text up to `max-h-96` and then scrolls (`AutoGrowTextarea`
  with `resizable`); its handle can still be dragged, and once it has been the
  box keeps the dragged height. Delete asks in `ConfirmModal`, and for a group says what goes with
  it ("3 items and 1 subgroup"). POST `/api/resources`, PATCH
  `/api/resources/{id}`, DELETE `/api/resources/{id}`.
- **Moving.** Every move is one PATCH `/api/resources/reorder` with
  `{parent_id, ordered_ids}` - the complete new child list of the parent the
  node lands in (the old parent's remaining children keep their order, so it
  needs no request). A node is dragged by its grip (dnd-kit pointer drag, so
  the page keeps scrolling under the mouse wheel mid-drag): dropping on a row
  takes that row's slot in its parent, dropping on a group's body appends to
  that group, the innermost box under the pointer is the target, and while
  dragging a "Drop here to move it to the top level" strip appears at the
  foot of the page. ArrowUp / ArrowDown on a grip moves the node one place
  among its siblings. Every move control is disabled while a write is in
  flight. **Move to…** lists the top level and every group the node
  may enter. A group is never offered itself or any group inside it - the
  drop is refused (`canDropInto`) and the option is left out. A reorder is
  applied to the cache first and rolled back if the request fails; every
  write then invalidates `["resources"]`.

## MyRequests — `/requests`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#reporting-a-problem-and-handling-requests).

File `pages/public/MyRequests.jsx`; data `useMyRequests()` from
`api/mutations/useRequestMutations.js` (`GET /api/requests/mine`, key
`["requests", "mine", "all"]`). The account's own requests and reports,
newest first, behind `<ProtectedRoute permission="self.requests">` — user and
super; never the admin account, whose role holds no `self.*` key.

- **Table**: kind, what it is about (`RequestTarget`: a link through the
  target's `nav_path`, plain text when there is none, "(deleted)" after the
  name of a target that is gone, the page address for a request without a
  target), description, remark, status, the handler's response and the filing
  date.
- **The response column** is one constant at the top of the file,
  `SHOW_RESPONSE_TO_FILER` (true). The API returns `response` either way.
- **Edit** on a row whose `can_edit` is true (the caller's own and still
  open) opens `RequestModal` on that request: description and remark only.
  Nothing on this page deletes.
- **New request** opens `RequestModal`'s general form, which opens on the
  new-entry kind and offers a page-address field for a bug report. A refusal
  — 409 at the open-request limit, in the server's own sentence — shows inside
  the modal, which keeps the draft.
- Loading and error through `MediaLoadingState`; an empty list says how to
  file one.

A request about one entry, group or entity is filed from that page's
**Report a problem** instead (`components/requests/ReportProblemButton.jsx`,
see [components.md](../components.md)). It sits at the right-hand end
of the breadcrumb row on every media detail page, the three hubs (through
`Crumbs`' `action` slot) and the five entity pages, and is drawn only for a
`self.requests` holder. Its placement is provisional, pending the owner's
design.

## Login — `/login`

Behaviour: [access](../../business-logic/access.md#signing-in).

File `pages/public/Login.jsx`. Heading "Sign in". POSTs
`/api/auth/login` as `application/x-www-form-urlencoded` (`username`,
`password`), then **always loads the dashboard, `/`**, whatever page the
visitor came from: the account signing in may not be able to open that page.
The page reads no `?next=`. A full page load, not a route change -
everything cached up to that moment was cached as a guest. A refusal shows the
server's `detail` as it comes, inline and as a toast: the generic 401, the
403 a pending or a disabled account gets after the right password, and the
429 that says how many minutes to wait.

`?username=` pre-fills the username field - `/reset` lands here that way.
The saved-users row (up to three usernames this browser signed in with, from
`lib/savedUsers.js`) still replaces it on a click.

**Forgot your password or username?** under the form toggles a short note
(`aria-expanded`): ask the admin for a reset link, which works once for 24
hours and shows your username. It is a note only - no form, and no link to
`/reset`, which is useless without a code from the admin.

## ResetPassword — `/reset`

Behaviour: [access](../../business-logic/access.md#password-reset-links-and-your-own-password).

File `pages/public/ResetPassword.jsx`, in no menu: the only way here is a
reset link from the admin, `/reset?code=…`. On load it asks
`GET /api/auth/reset?code=` whose account the code is for, which does not
spend it. Without a code, or for any code the server refuses, the page shows
one message - the server's `detail` (`This link is not valid. Ask the admin
for a new one.`, or the 429) - and no form. Otherwise it reads "Setting a new
password for *username*", with the new password twice. The two must match,
and `lib/newPassword.js` repeats the server's only two checks (not empty, at
most 72 UTF-8 bytes) so the form can say so before a round trip; anything the
server still refuses (404, 422) is shown inline and the page stays. A save
POSTs `{code, password}` and then **loads** `/login?username=<username>` - a
full page load, as signing out is, because the server has just ended every
session of the account and cleared this browser's login cookies.

## Settings — `/settings`

File `pages/public/Settings.jsx`, behind `<ProtectedRoute
permission="self.list">`.

- **Account** - the username and role, read from `GET /api/account/settings`,
  and a line saying the list, ratings and personal notes are visible to this
  account only. This card writes nothing; there is no visibility switch.
- **Password** - only when `has("self.password")`, so a shared account and the
  admin (whose role holds no `self.*` key, and which never reaches this page)
  never see it. Current password, new password, new password again; the same
  `lib/newPassword.js` checks as `/reset`, then `PUT /api/account/password`.
  A refusal (`Your current password is not right.`, a 422) shows inline; a
  success clears the fields and says you stay signed in, here and on your
  other devices - a change ends no session, a reset does.

## UnderDevelopment — `/under-development`

File `pages/public/UnderDevelopment.jsx`. Static card. Targets: unknown
`/library/:type` values, and `/guide`, which renders it in place of the
Guide. No nav item currently carries `dev: true`.
