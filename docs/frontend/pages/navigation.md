# The navigation model

Last verified: 2026-12-16

Behaviour: [access](../../business-logic/access/roles-and-visibility.md#what-the-browser-is-told-and-which-pages-each-role-sees).

Both the desktop tab strip and the mobile drawer render from one data file,
`frontend/src/config/navigation.js` (`NAV_SECTIONS`). Nothing in it knows
about styling.

| Section key | Label | Shape | Contents |
|---|---|---|---|
| `library` | Library | mega-panel (`columns`), `requires` any of the nine ordinary `media_type.*` keys (`LIBRARY_MEDIA_TYPE_PERMISSIONS`) | Groups, ACG, Reality and Entities columns - see [below](#the-library-panel) |
| `restricted` | Restricted | flat `items`, every row gated | H-Comic `/library/h-comic`, H-Game `/library/h-game`, Hentai `/library/hentai`, each with its `gatedType` and also matching its detail path. Each is drawn only for a session that can see its type; with none visible the tab itself is not drawn |
| `track` | Track | flat `items` | Plan `/plan` (`requires: "self.list"`), Completions `/completions` (`requires: "self.list"`). The account's own progress; a guest holds no `self.*` key, so the tab is not drawn |
| `explore` | Explore | flat `items` | Statistics `/statistics` (`requires: "view.statistics"`), Seasonal `/seasonal` and Future Releases `/future-releases` (each `requires: LIBRARY_MEDIA_TYPE_PERMISSIONS`, any ordinary media type), and Random Picker `/random` (`requires: "view.random_picker"`; its `/random/<type>` pages light it too) |
| `extras` | Extras | flat | Relations `/relations` and Orders `/orders` — these two carry `requires: "manage.catalog"` on the row, inside a tab everyone may open — then Quotes `/quote` and Memes `/meme` (each `feature: "quotes_memes"`) |
| `entry` | Entry | flat, `requires` any of `manage.catalog` / `manage.images` | Add Entry `/add`, Modify Entry `/modify`, Delete Entry `/delete`, Form Defaults `/defaults`, Picker Defaults `/random-defaults` — each `requires: "manage.catalog"` — and Images `/images` (`requires: "manage.images"`) |
| `note` | Note | flat, `requires` any key its rows ask: `manage.resources`, `manage.options`, `admin.authz`, `manage.catalog`, `manage.pipelines` | Resources, System Options, Content Labels, Business Logic, External APIs, Alias Conversion - see [below](#the-note-and-system-rows) |
| `system` | System | flat, `requires: "manage.pipelines"` | Control Center, Data History, 待補充, Inbox, Alias Review - see [below](#the-note-and-system-rows) |
| `admin` | Admin | flat, `requires: "admin.authz"` | Users, Roles, Access Modes |
| `guide` | Guide | a link of its own (`to: "/guide"`, no `items`), `excludes: ["manage.catalog", "admin.authz"]`, `end: true` | No rows: the tab is the link, set at the right end of the strip. Drawn for guest, shared and user and never for super or the admin, the only holders of those two keys (`manage.catalog` is locked on for super alone, `admin.authz` for the admin alone) |

### The Library panel

A role holding none of the nine media types — the admin — has no Library tab.
That is the nav only: the `/library` routes themselves stay open. Every row
also lights on its record's own page, `/library/game` on `/game/123`.

- **Groups**: Collection `/library/collection`, Franchise `/library/franchise`
  (also matches `/order`), Series `/library/series`.
- **ACG**: Anime, Anime Movie, Manga, Book, Game.
- **Reality**: Movie, TV Show, Cartoon, Comic.
- **Entities**: Studio `/library/studio` (`view.studio`), Publisher
  `/library/publisher` (`view.publisher`), Person `/library/person`
  (`view.person`), Character `/library/character` (`view.character`; also
  matches `/identity`). Each row `requires` its own kind's key, so a row whose
  kind is off is dropped and a viewer holding none has no Entities column.

### The Note and System rows

| Row | Path | `requires` |
|---|---|---|
| Resources | `/resources` | `manage.resources` |
| System Options | `/options` | `manage.options` |
| Content Labels, the read-only label reference | `/content-labels` | `admin.authz` or `manage.catalog`, the either-of its route asks |
| Business Logic, the pipelines' steps in order | `/business-logic` | `manage.pipelines` |
| External APIs | `/external-apis` | `manage.options` |
| Alias Conversion | `/aliases` | `manage.options` |
| Control Center | `/system` | the System tab's own |
| Data History | `/data-history` | the System tab's own |
| **待補充**, after a rule | `/needs-work` | `manage.requests` |
| **Inbox** | `/request-inbox` | `manage.requests` |
| **Alias Review**, after a rule; `badge: "aliasPending"` | `/alias-review` | `manage.options`, the key its route and `/api/aliases` ask |

A rule carries the same key as the rows under it.

### Item and section fields

An item has `label`, `icon` (Font Awesome class) and `to`, and may carry:

- `matches` - extra path prefixes that light the tab up: `/anime/123`
  highlights the Anime library item. Matching is by path segment, so
  `/library/anime` does not claim `/library/anime-movie`.
- `requires` - a permission, or a list meaning any of them.
- `feature` - an account feature switch, asked through `hasFeature` in place
  of `requires`.
- `gatedType` - drawn only when the session can see the type.
- `badge` - the name of a count drawn beside the row and summed onto its tab
  (see [Nav badges](#nav-badges)).
- `divider` - a rule between item groups.
- `dev` - routes to `/under-development`.

A section carries `items`, `columns`, or neither and a `to` of its own — a tab
that is itself the link, with no panel (Guide). `requires` works as on a row;
`excludes` is its opposite, for a tab meant for the reading accounts only;
`end: true` pushes the tab to the right end of the strip.

`visibleSections(sections, has, canSeeType, hasFeature)` drops every section
and row the viewer lacks the key for, then any section left holding nothing
but dividers. A caller that leaves `canSeeType` or `hasFeature` out hides every
row that asks it. Every gate is `has()` from `useAuth()`, a plain membership
test, so a tab or row is drawn only for a role that holds its key.

## Nav

`components/layout/Nav.jsx` renders two rows: an "ink" row (logo → `/`,
`<NavSearch/>`, session controls) and a paper tab strip. The search box, the
phone's search button and the sheet it opens are drawn only for a viewer
holding `view.search`, the key the `/search` route asks.

Keyboard and closing: a click outside closes a panel, Escape returns focus to
the trigger, ArrowUp / ArrowDown cycle the links inside it, and any route
change closes the panel, the mobile drawer and the phone search.

**Session controls**, in order:

- **The indicator**, always drawn: the account's `username` when signed in,
  **Guest** when not. It is a value, so it keeps the body face and its own
  casing - the mono treatment belongs to labels.
- **The role chip** (`SUPER`, `ADMIN`), gated on `isAdmin` or `admin.authz`
  because it names a capability. With the CG1618 mark it is the one label
  still set in capitals for style ([design system](../design-system.md), rule
  2).
- **Back up**, gated as the chip and also behind `has("manage.pipelines")`. The
  button counts tabs ("Backing up 12/47…"). The toast is success, an error with
  the server's message, or a **warning** - never a failure - when another
  Backup, a Pull, or a Fill, Replace or Calculate is already running (409), or
  when the stream drops before the Backup ends, since the Backup keeps running
  on the server and its result lands in the Data Control log. The admin page's
  **Push All Data** uses the same helper (`runBackup`, `api/sheets.js`).
- **Requests** → `/requests`, for a holder of `self.requests`, the key the
  route asks. It is an account control rather than a tab, and the admin
  account, which files nothing, is not offered it.
- **Settings** → `/settings` (an icon), for a holder of `self.list`, the key
  its route asks — user and super.
- **Log out**, for any signed-in account, because a strip naming you with no
  way out is a dead end. It POSTs `/api/auth/logout`, then loads the page it is
  on in full, so nothing cached for the outgoing account survives. Guests get
  **Log in** → `/login`.
- The access-mode switcher and the theme toggle.

Each item has `label`, `icon` (Font Awesome class), `to`, optional `matches`
(extra path prefixes that light the tab up — `/anime/123` highlights the Anime
library item; Franchise also owns `/series` and `/order`), `dev` (routes
to `/under-development`), `divider` (a rule between item groups), `badge` (the
name of a count drawn beside the row and summed onto its tab - see
[Nav badges](#nav-badges)) and
`requires` (a per-row permission, or a list meaning any of them — `meets(has,
needed)` answers both) or `feature` (a per-row account feature switch, asked
through `hasFeature` in place of `requires`). Helpers:
`sectionItems`, `activeItem` / `activeSectionKey` (segment-aware prefix match,
so `/library/anime` does not claim `/library/anime-movie`; a section with a
`to` of its own owns that path, with no item under it),
`sectionRequirement` / `itemRequirement` (`adminOnly: true` is read as
`requires: "admin.authz"`; no row carries it) and `visibleSections(sections, has,
canSeeType, hasFeature)` — which drops both the sections and the individual
rows the viewer lacks the permission for, a section holding any key in its
`excludes` list (the opposite of `requires`, for a tab meant for the reading
accounts only), a row carrying `gatedType` unless
`canSeeType` answers yes (Nav passes `canSeeGatedType`), and a row carrying
`feature` unless `hasFeature` answers yes (left out, every such row is
hidden), then drops any section
left holding nothing but dividers. It
hands back the original item objects, since Nav marks the current row by
identity. Every gate is `has()` from `useAuth()`, a plain membership test,
so a tab or row is drawn only for a role that holds its key.

A section carries `items`, `columns`, or neither and a `to` of its own — a
tab that is itself the link, with no panel (Guide). `end: true` pushes a tab
to the right end of the strip.

**`components/layout/Nav.jsx`** renders two rows: an "ink" row (logo → `/`,
`<NavSearch/>`, session controls) and a paper tab strip. `<NavSearch/>`, the
phone's search button and the sheet it opens are drawn only for a viewer
holding `view.search`, the key the `/search` route asks. Mega-panel behaviour:
click-outside closes, Escape returns focus to the trigger, ArrowUp/Down cycle
links inside `[data-nav-panel]`, any route change closes the panel, the
mobile drawer and the phone search. A section with a `to` of its own (Guide)
renders as a plain link in both: a tab with no panel, marked current on its
own path, and a drawer row with nothing to unfold. Session controls: a session indicator, the
access-mode switcher, and a theme toggle (moon/sun, `useTheme().toggle`,
`aria-pressed`). The indicator always renders: the
account's `username` when signed in, **Guest** when not. It is a value, so it
keeps the body face and its own casing - the mono treatment belongs to
labels. The **role chip** beside it prints the account's role (`SUPER`,
`ADMIN`) and is, with the CG1618 mark, the one label still set in capitals for style
([design system](../design-system.md), rule 2). It is a capability and stays
gated on `isAdmin` or `admin.authz`, as is **Back up** (also behind `has("manage.pipelines")`). It
runs `runBackup` from `api/sheets.js`, which reads the endpoint's event
stream: the button counts tabs ("Backing up 12/47…"), and the toast is
success, an error with the server's message, or a **warning** - never a
failure - when another Backup, a Pull, or a Fill, Replace or Calculate is already running (409) or the stream drops
before the Backup ends, since the Backup keeps running on the server and
its result lands in the Data Control log. The admin page's **Push All Data**
uses the same helper. **Log out** (POST `/api/auth/logout`, then a full
load of the page it is on, so nothing cached for the outgoing account
survives) follows the indicator rather than the chip: it renders for any
signed-in account, because a strip naming you with no way out is a dead end.
Guests get **Log in** → `/login`.
**Requests** → `/requests` sits before log out, and in the drawer above
it, for a viewer holding `self.requests` — the key the route asks. It
is an account control rather than a tab, and the admin account, which files
nothing, is not offered it. **Settings** → `/settings` (an icon) sits
between it and log out, for a viewer holding `self.list`, the key its route
asks — user and super.

The nav narrows in three steps:

| Width | Ink row | Tab strip | Search |
| --- | --- | --- | --- |
| lg and up | everything | shown | inline slot |
| md to lg | everything, plus the menu button | drawer | inline slot |
| below md | mark, Log in (guests), search button, menu button; from sm up also the indicator, log out, mode switcher and theme | drawer | search button |

The **drawer** fills the screen under the bar, scrolls on its own and locks the
page scroll behind it. It closes when the viewport grows past lg. Each section
is one fold: opening the drawer unfolds only the section the current route sits
in. Library's columns render as labelled two-up grids, and Guide is a row with
nothing to unfold. Rows are taller than in the desktop panels so they are
easier to tap. Below the sections it repeats the session controls, indicator
first. On a phone that footer is the only place log out, the mode switcher and
the theme toggle appear.

The phone's **search button** opens the search box as a full-width overlay
under the bar. Opening search closes the drawer, and opening the drawer closes
search. Escape closes it, and so does any search that navigates.

### Nav badges

A row carrying `badge` draws a count beside its label (a brand pill named
`<n> pending` for a screen reader), and its section's tab - on the desktop
strip and the drawer's fold - draws the sum of its rows' counts. A count of 0
draws nothing. The counts come from `hooks/useNavBadges.js`.

**`aliasPending`**, on the Alias Review row, is the number of pending source
values (`GET /api/aliases/pending/count`). It is read only for a viewer holding
`manage.options`, the key that route asks; for anyone else nothing is fetched
and the count is 0. It is read again on every route change and after any action
on the review page or a block or unblock in the alias editor.

## NavSearch

`components/layout/NavSearch.jsx` is the universal search box. It asks
`GET /api/search/?q=…&limit=8[&scope=…]` as the viewer types, never more per
bucket than the eight rows the dropdown shows (`MAX_RESULTS`).

**Scopes**: all, collection, franchise, series, anime, anime-movie, movie,
tv-show, cartoon, manga, book, comic, game, h-comic, h-game, hentai, seasonal,
person, studio, publisher. A scope is offered only when the server would send
its bucket (`canSearchScope`, on the rule in
[api/search.md](../../api/search.md#search--apisearch)).

**Which eight rows** (`mergeBuckets`), in three passes:

1. Every bucket's exact matches (a name column equal to the query after
   `cleanString`), so a whole-title hit is never cut by the cap and always sits
   at the top.
2. With scope `all`, one row to each title type in order — collection,
   franchise, series, anime, anime-movie, movie, tv-show, cartoon, manga, book,
   comic, game, h-comic, h-game, hentai, seasonal — so a broad query shows as
   many types as fit before any type shows a second.
3. The slots left over go round-robin to the buckets that still have rows, so a
   query matching only movies gets eight movies. A scoped search has one
   bucket, and it may fill all eight.

Person, studio and publisher come last, with no guaranteed row, on purpose: a
query is usually about a title, so a name match on a credited person, studio or
publisher is the weaker answer. The dropdown has no characters and no character
scope; they are found on the `/search` page's
[Characters tab](search.md).

**A row** carries a type badge coloured by its type (`typeHue` in
`config/scopeColors.js`) — one of the two places design rule 5 lets colour name
a type, see [design-system.md](../design-system.md#rules). Comic names are
EN-first; a person, studio or publisher row shows the server-resolved
`display_name` with its credit count under it.

**Going somewhere.** Enter opens `/search?q=…[&scope=…]`; a result opens the
record's page (`/seasonal/<encoded id>` for a season). Without its kind's
`view.*` key an entity row is the name as plain text, an `aria-disabled` option
that goes nowhere, as every entity link is. Both close the dropdown, and a late
answer never reopens it. Escape and a click outside only dismiss it: the typed
query and the results stay, and a refocus shows them again.

The phone sheet's input is 16px so iOS does not zoom the page on focus.

## Theme

`light | dark | system`, kept in `localStorage["cg1618:theme"]` and applied
before first paint. See
[config-and-filters.md](../components/config-and-filters.md#theming-light-and-dark-mode).
