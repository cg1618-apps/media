# Other pages

Last verified: 2026-12-16

## Pages in two versions: with a list and without

`/seasonal`, `/seasonal/:seasonal_id` and `/future-releases` read the
catalogue, so their routes and nav rows ask for any ordinary media type
(`LIBRARY_MEDIA_TYPE_PERMISSIONS`): every viewer that reads one opens them, a
guest and a shared account included, and the admin, holding none, does not.
`/statistics` has two versions too, but asks its own key, `view.statistics` -
super, user and shared - so a guest has none.

Each page asks `useViewScope().ownData` (`self.list`) once and draws the
viewer's own version with a list, and the catalogue's without one. The
catalogue version never asks for a per-user read (`/api/seasonal/`,
`/api/plan-next/`, the full lists Statistics counts), so it draws no error for
a viewer those would refuse. `/plan` and `/completions` stay behind
`self.list`: they are nothing but the account's own rows.

## Quotes — `/quote` · Memes — `/meme`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#quotes-and-memes-pages).

Files `pages/public/Quotes.jsx`, `Memes.jsx`, shell
`components/layout/GroupedEntryPage.jsx`. Both group rows under an owner card
(cover or tier icon; "Unlinked / deleted owner" when missing).

- **Quotes** reads `/api/quote/grouped`, filtered by `media_type`,
  `is_general`, `is_favorite`, `needs_review` (admin-only toggle) and
  `search_query`. The media-type filter offers H-Comic, H-Game and Hentai only
  to a session that can see each type.
- **Memes** reads `/api/meme/grouped`, filtered by `owner_type`, `is_favorite`
  and `search_query`.
- `is_favorite` is the viewer's own, and its toggle shows only with the
  `favourites` feature.

Row actions: copy text/image for everyone; the viewer's own favourite star
(only with the `favourites` feature, `PUT /api/me/favorites/{kind}/{id}`);
**admin-only** edit (PATCH `/api/quote/{id}` / `/api/meme/{id}`) and delete.

## Resources — `/resources`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#resources-page).

Files `pages/public/Resources.jsx`, `components/resources/ResourceTree.jsx`,
`components/resources/ResourceText.jsx`, helpers `lib/resourceTree.js`,
writes `api/mutations/useResourceMutations.js`. One site-wide page of notes,
the admin's and super's alone: the route, the nav row and every
`/api/resources` call ask `manage.resources`, and its holder also gets every
edit control. Groups and items are drawn interleaved in the order the server
sends. The tree's rules are in
[systems/resources.md](../../systems/resources.md#rules).

- **Reading.**
    - A group is a collapsible heading (title, child count; open by default,
      collapse state not kept). Top-level groups are bordered slips with an
      `h2`; each level down is one heading level deeper, capped at `h6`.
    - An item shows its optional title and its `content` as plain text,
      newlines and spacing kept as typed, every `http://` / `https://` URL a
      link (trailing sentence punctuation, and a `)` that closes no `(` inside
      the URL, stay outside it). Nothing is interpreted as Markdown or HTML, a
      `javascript:` URL stays text, and every link opens in a new tab with
      `rel="noopener noreferrer"`. Why plain text:
      [decisions](../../notes/decisions/2026-11-30-resources-body-is-plain-text.md).
- **Editing.**
    - **Add group** at the top; **Add item** / **Add subgroup** at the foot of
      every group; every row has a grip on its left, and **Move to…**, **Edit**
      and **Delete** on hover.
    - Edit is inline: a group's title, or an item's title and a plain-text box
      that grows with the text and can be dragged to a height it then keeps.
    - Delete asks first, and for a group says what goes with it ("3 items and 1
      subgroup").
- **Moving.**
    - A node is dragged by its grip, and the page keeps scrolling under the
      mouse wheel mid-drag. Dropping on a row takes that row's slot in its
      parent; dropping on a group's body appends to that group, the innermost
      one under the pointer. While dragging, a "Drop here to move it to the top
      level" strip appears at the foot of the page.
    - ArrowUp / ArrowDown on a grip moves the node one place among its
      siblings.
    - **Move to…** lists the top level and every group the node may enter. A
      group is never offered itself or any group inside it, and such a drop is
      refused.
    - A move shows at once and is rolled back if the request fails. Every move
      control is disabled while a write is in flight.

## MyRequests — `/requests`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#reporting-a-problem-and-handling-requests).

File `pages/public/MyRequests.jsx`, over `GET /api/requests/mine`
(`api/mutations/useRequestMutations.js`). The
account's own requests and reports, newest first, for a holder of
`self.requests` — user and super; never the admin account, whose role holds no
`self.*` key.

- **Table**: kind, what it is about (a link to the target, plain text when
  there is none, "(deleted)" after the name of a target that is gone, the page
  address for a request without a target), description, remark, status, the
  handler's response and the filing date.
- **The response column** is one constant at the top of the file,
  `SHOW_RESPONSE_TO_FILER` (true). The API returns `response` either way.
- **Edit** on a row whose `can_edit` is true (the caller's own and still open)
  changes the description and remark only. Nothing on this page deletes.
- **New request** opens the general form on the new-entry kind, with a
  page-address field for a bug report. A refusal — 409 at the open-request
  limit, in the server's own sentence — shows inside the modal, which keeps the
  draft.
- An empty list says how to file one.

A request about one entry, group or entity is filed from that page's
**Report a problem** instead (`components/requests/ReportProblemButton.jsx`,
see [shared.md](../components/shared.md)). It sits at the right-hand end of the
breadcrumb row on every media detail page, the three hubs and the five entity
pages, and is drawn only for a `self.requests` holder. Its placement is
provisional, pending the owner's design.

## Login — `/login`

Behaviour: [access](../../business-logic/access.md#signing-in).

File `pages/public/Login.jsx`. Heading "Sign in". It POSTs `/api/auth/login` as
`application/x-www-form-urlencoded` (`username`, `password`), then **always
loads the dashboard, `/`**, whatever page the visitor came from: the account
signing in may not be able to open that page. The page reads no `?next=`. It is
a full page load, not a route change, because everything cached up to that
moment was cached as a guest.

A refusal shows the server's `detail` as it comes, inline and as a toast: the
generic 401, the 403 a pending or a disabled account gets after the right
password, and the 429 that says how many minutes to wait.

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
reset link from the admin, `/reset?code=…`.

- On load it asks `GET /api/auth/reset?code=` whose account the code is for,
  which does not spend it. Without a code, or for any code the server refuses,
  the page shows one message - the server's `detail` (`This link is not valid.
  Ask the admin for a new one.`, or the 429) - and no form.
- Otherwise it reads "Setting a new password for *username*", with the new
  password twice. The two must match, and `lib/newPassword.js` repeats the
  server's only two checks (not empty, at most 72 UTF-8 bytes) so the form can
  say so before a round trip. Anything the server still refuses (404, 422) is
  shown inline and the page stays.
- A save POSTs `{code, password}` and then **loads**
  `/login?username=<username>` - a full page load, as signing out is, because
  the server has just ended every session of the account and cleared this
  browser's login cookies.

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
