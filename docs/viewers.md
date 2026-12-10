# What each viewer sees

Last verified: 2026-12-10

Signing in, registering, recovering an account, switching access mode and
sending requests are in [account.md](account.md). The rules behind what is
shown here — who may open what, what the server refuses, what stays hidden —
are in [access](business-logic/access.md); what each reading page shows in
detail is [P4](business-logic/P4-reading-pages.md). How it is built is
[authorization.md](authorization.md).

## The five viewers

- **Guest** — anyone not signed in.
- **Shared** — `shared-normal` or `shared-borderline`, one login several
  people use: a guest that sees more, with no data of its own.
- **User** — an account of your own, with your own list, ratings and notes.
- **Super** — the catalogue account, in practice the owner's (`cg1618`): a
  user that also edits the collection and runs the site's data work.
- **Admin** — runs the site: accounts, roles, modes, pipelines. It reads no
  collection and keeps no data of its own. Why:
  [no role is root](notes/decisions/2026-11-03-no-role-is-root.md).

How much of the collection each signed-in viewer sees also depends on the
access mode it is in; a guest is always in the narrowest, Safe. See
[account.md](account.md#switching-access-mode).

## At a glance

"Role setting" means the admin turns it on or off for everyone in that role,
on the Roles page; the value after it is where a new installation starts.
"Account switch" means the admin turns it on per account; it starts off.

| | admin | super | user | guest | shared |
| --- | --- | --- | --- | --- | --- |
| Libraries, media entry and group pages, orders | — | ✓ | ✓ | ✓ | ✓ |
| The nine ordinary media types | — | ✓ | role setting, on | role setting, on | role setting, on |
| H-Comic, H-Game, Hentai | — | in Unrestricted | in Unrestricted | never | never |
| Studio, publisher, person, character pages | — | ✓ | role setting, off | role setting, off | role setting, off |
| Search | — | ✓ | role setting, on | role setting, off | role setting, off |
| Seasonal, Future Releases | — | own | own | catalogue only | catalogue only |
| Statistics, Random Picker | — | own | own | — | catalogue only |
| Plan, Completions, Settings | — | ✓ | ✓ | — | — |
| Quotes, Memes | — | account switch | account switch | — | — |
| Favourites, music and mod statuses | — | account switch | account switch | — | — |
| Your own list, ratings, notes | — | ✓ | ✓ | — | — |
| Access mode | none | switchable | switchable | Safe only | switchable |
| Sending requests and reports | — | ✓ | ✓ | — | ✓ |
| Request inbox, 待補充 | ✓ | ✓ | — | — | — |
| Editing the collection | — | ✓ | — | — | — |
| Resources, Note pages, Images, Control Center | ✓ | ✓ | — | — | — |
| Content label reference | ✓ | ✓ | — | — | — |
| Users, Roles, Access Modes | ✓ | — | — | — | — |

"own" is the page drawn from your own list; "catalogue only" is the same page
without anyone's personal data.

## The header

Left to right:

- **CG1618**, back to the dashboard.
- **The search box**, for a viewer who has Search. Typing shows suggestions;
  Enter opens the full results page.
- **The tabs** (below). Clicking one opens a panel of its pages.
- **The account strip**: a role chip for super and the admin; your username,
  or "Guest"; **Back up** for super and the admin, which backs the database
  up to the Google Sheet with a progress count; **Requests** for shared,
  user and super; the Settings icon for user and super; **Log out**, or
  **Log in** for a guest; the access mode switcher, when more than one mode
  is open to you; and the light / dark toggle, for everyone.

On a phone, the tabs fold into a drawer behind the menu button, with the
account strip at its foot, and search opens from its own button.

| Tab | Holds | admin | super | user | guest | shared |
| --- | --- | --- | --- | --- | --- | --- |
| Library | Collection, Franchise, Series; the nine types; Studio, Publisher, Person, Character where open | — | ✓ | ✓ | ✓ | ✓ |
| Restricted | H-Comic, H-Game, Hentai | — | in Unrestricted | in Unrestricted | — | — |
| Track | Plan, Completions | — | ✓ | ✓ | — | — |
| Explore | Statistics, Seasonal, Future Releases, Random Picker | — | ✓ | ✓ | Seasonal, Future Releases | ✓ |
| Extras | Relations, Orders, Quotes, Memes | — | Relations, Orders; Quotes and Memes by switch | Quotes and Memes by switch | — | — |
| Entry | Add, Modify, Delete Entry, Form Defaults, Picker Defaults, Images | Images | ✓ | — | — | — |
| Note | Resources, System Options, Content Labels, Business Logic, External APIs, Alias Conversion | ✓ | ✓ | — | — | — |
| System | Control Center, Data History, 待補充, Inbox, Alias Review | ✓ | ✓ | — | — | — |
| Admin | Users, Roles, Access Modes | ✓ | — | — | — | — |
| Guide | a tab that is itself the link | — | — | ✓ | ✓ | ✓ |

- A tab with nothing in it for you is not drawn.
- Alias Review carries a count of the source values still waiting for an
  alias, and so does the System tab.
- The Guide page is not written yet; it shows an Under Development card.
- Following a link to a page you cannot open takes you to the dashboard, or
  to the sign-in page if you are not signed in.

## Guest

- **Reads** the libraries, media entry and group pages, orders, and the
  dashboard's announcements, broadcast schedule and library links; Seasonal
  and Future Releases without anyone's personal data; Search and the
  studio, publisher, person and character pages only where the admin has
  opened them to guests (they start closed).
- **The nine ordinary media types**, in Safe. Never H-Comic, H-Game or
  Hentai.
- **Not:** Statistics, Random Picker, Plan, Completions, Quotes, Memes,
  Resources, personal data, requests.
- **No register link** on the sign-in page: an invite arrives as a link.

## Shared

- **Reads** everything a guest reads, in the modes its account allows, plus
  **Statistics** and the **Random Picker** without personal data, and
  **Recently added** on the dashboard.
- **Studio, publisher, person and character pages** start closed, as for a
  guest; the admin opens them for shared accounts separately from guests.
- **Keeps no data of its own**: no list, ratings, progress, personal notes
  or personal rows, and never Quotes or Memes.
- **Sends requests and reports**, and everyone using the login sees them on
  My requests.
- **No Settings**: only the admin changes its password.

## User

- **Reads the collection** — libraries, media entries, groups, Search, the
  Random Picker, Seasonal, Future Releases, Statistics, Completions — in the
  modes its account allows (Normal for a new account). Studio, publisher,
  person and character pages only where the admin has opened them to users
  (they start closed).
- **Keeps its own data** — list, plan, seasonal ratings, ratings,
  expectations, highlights, personal notes, progress — and adds its own
  rows in the sections of a page that mix catalogue and personal rows.
- **Quotes, Memes, favourites, music and mod statuses** only when the admin
  switches them on for the account.
- **Sends requests and reports**; changes its own password in Settings.
- **Never edits the collection**, and has no Resources, Note, System or
  Admin pages.

## Super

- **Everything a user has**, with Search and every studio, publisher, person
  and character page always open.
- **Edits the collection**: media entries, groups, people, credits,
  relations, orders, catalogue notes, images, options, announcements, and
  the labels on media entries and groups. In the sections that mix
  catalogue and personal rows, it writes the catalogue rows.
- **Runs the site's data work**: the Control Center, Data History, the Note
  pages, Images, Resources, the content label reference, 待補充, and the
  request inbox.
- **Not:** Users, Roles, Access Modes, or anyone else's personal data.

## Admin

- **Administers and does nothing else.** No libraries, no media entry,
  group, entity or search pages, no Quotes or Memes, no access mode and no
  personal data.
- **Its dashboard** is an overview: open requests, waiting registrations,
  the latest pipeline runs, and the announcements board.
- **What it reaches:** Users (with pending registrations on the Control
  Center), Roles, Access Modes; the content label reference; announcements;
  the Note pages; the Control Center and Data History; Images; Resources;
  待補充 and the request inbox.
- **No Requests, no Settings**: it sends no requests and sets its own
  password on Users.

## Customised pages

Beyond being shown or hidden, many pages differ by viewer.

### Libraries

- **super, user:** every filter, sort and column, the personal ones holding
  your own status, progress, rating, usefulness and ownership. The status
  button and the plan-flag checkboxes write your own list.
- **guest, shared:** the catalogue parts only. No personal filter, sort or
  column at all, not empty ones. Cards show the external score and no
  status.
- The H-Comic, H-Game and Hentai libraries follow the same split, for super
  and user in Unrestricted.

### Media entry pages

| Viewer | Media entry page |
| --- | --- |
| **super** | catalogue information, your own tracker card, personal notes and personal fields (collected, beaten, …), catalogue rows in mixed sections, edit controls, Report a problem |
| **user** | the same without edit controls, and your own rows in mixed sections |
| **guest** | catalogue only — no tracker, personal notes, personal fields or personal rows, no Report a problem |
| **shared** | the guest's page, plus Report a problem |

Studio, publisher, person and character names on any page are plain text
for a viewer who cannot open that kind of page. The music and mod statuses
and favourites appear only for an account that has them switched on.

### Collection, franchise and series pages, and order pages

| Viewer | Collection / franchise / series page | Order page |
| --- | --- | --- |
| **super** | catalogue information; your own rating and expectation of the group; the media entries' list status as your own; personal and catalogue notes; edit controls; Report a problem | the order, the follow toggle, a link to the Orders editor |
| **user** | the same without edit controls | the order, the follow toggle |
| **guest** | catalogue only — no rating, expectation or list status | the order only |
| **shared** | the guest's page, plus Report a problem | the order only |

The Characters tab on franchise and series pages appears only for a viewer
who can open character pages. A group your mode hides, and its orders and
relations graph, read as missing.

### Studio, publisher, person and character pages

For viewers who can open them: the same page for everyone, with **My
rating** (and sorting credits by it) for super and user, edit controls for
super, and Report a problem for super, user and shared.

### Search

You see only the kinds of result you could open: no section, count or tab
for a media type you do not have, for H-Comic, H-Game or Hentai outside
Unrestricted, or for studios, publishers, people or characters you cannot
open. Detail: [P4](business-logic/P4-reading-pages.md#search-page-what-it-finds-in-what-order).

### Dashboard

Different for the admin, super, user, guest and shared:
[P4](business-logic/P4-reading-pages.md#dashboard-home-page-what-each-viewer-sees).
Super's summary line counts waiting registrations too, though only the
admin approves them: for super it is a prompt to switch to the admin login.

### Seasonal and Statistics

| Viewer | Seasonal | Statistics |
| --- | --- | --- |
| **super, user** | the season's anime grouped by your own status, your own season rating, and episode steppers | your own ratings, favourites and counts, and below them the catalogue sections shared sees |
| **shared** | the season's anime in one grid, best external score first, and the All Seasons table with each season's count | the catalogue sections alone: franchises and media entries per type, anime per season, and the MAL, AniList, IMDb and Metacritic score distributions, over what your mode shows |
| **guest** | as shared | none |

### Random Picker and Future Releases

| Viewer | Random Picker | Future Releases |
| --- | --- | --- |
| **super, user** | every mode and filter, the personal ones included — status, my rating, ownership, usefulness, expectation, Do Next and Redo — the weighted draw and its Weights tab | upcoming releases ordered by your own status and franchise expectation, with On your list and Planned markers |
| **shared** | the same modes, catalogue filters only; every media entry equally likely, with no Weights tab | upcoming releases, catalogue only, in release-date order |
| **guest** | none | as shared |

### Plan and Completions

Super and user only: your own plan and your own finished media entries.
Tabs for H-Comic, H-Game and Hentai appear only in Unrestricted.

### Quotes and Memes

Super and user, when the account switch is on. Super can add and edit;
a user reads them.

### My requests, the inbox, and pending registrations

| Page | Who | What it is |
| --- | --- | --- |
| **My requests** — Requests in the header | shared, user, super | your own requests and their status; sending a new one; editing an open one ([account.md](account.md#requests-and-reports)) |
| **Inbox** — under System | admin, super | every request, opening on the open ones, with a filter for done, declined and all; marking one done or declined with a response; reopening; deleting one, after a confirmation |
| **Pending registrations** — on the Control Center | admin | the accounts waiting for approval ([account.md](account.md#for-the-admin)) |

### Settings

User and super: your username and role, and changing your password
([account.md](account.md#settings)). Shared, guest and the admin have no
Settings page.

### Public profiles

There are none, and no community card on media entry pages: everything
personal is private to its account, so there is nothing to show.
