# The navigation model

Last verified: 2026-12-16

Behaviour: [access](../../business-logic/access/roles-and-visibility.md#what-the-browser-is-told-and-which-pages-each-role-sees).

Both the desktop tab strip and the mobile drawer render from one data file,
`frontend/src/config/navigation.js` (`NAV_SECTIONS`). Nothing in it knows
about styling.

| Section key | Label | Shape | Contents |
|---|---|---|---|
| `library` | Library | mega-panel (`columns`), `requires` any of the nine ordinary `media_type.*` keys (`LIBRARY_MEDIA_TYPE_PERMISSIONS`), so a role holding none — the admin — has no Library tab. Nav only: the `/library` routes themselves stay open | **Groups**: Collection `/library/collection`, Franchise `/library/franchise` (also matches `/franchise` and `/order`), Series `/library/series` (also matches `/series`) · **ACG**: Anime, Anime Movie, Manga, Book, Game `/library/game` (also matches `/game`) · **Reality**: Movie, TV Show, Cartoon, Comic · **Entities** (each row `requires` its own kind's key, so a row whose kind is off is dropped and a viewer holding none has no Entities column): Studio `/library/studio` (also matches `/studio`; `view.studio`), Publisher `/library/publisher` (also matches `/publisher`; `view.publisher`), Person `/library/person` (also matches `/person`; `view.person`), Character `/library/character` (also matches `/character` and `/identity`; `view.character`) |
| `restricted` | Restricted | flat `items`, every row gated | H-Comic `/library/h-comic` (also matches `/h-comic`; `gatedType: "h-comic"`), H-Game `/library/h-game` (also matches `/h-game`; `gatedType: "h-game"`), Hentai `/library/hentai` (also matches `/hentai`; `gatedType: "hentai"`). Each is drawn only for a session that can see its type; a session that can see no gated type has every row dropped, so the tab itself is not drawn |
| `track` | Track | flat `items` | Plan `/plan` (`requires: "self.list"` — see below), Completions `/completions` (`requires: "self.list"`). The account's own progress; a guest holds no `self.*` key, so the tab is not drawn |
| `explore` | Explore | flat `items` | Statistics `/statistics` (`requires: "view.statistics"`), Seasonal `/seasonal` and Future Releases `/future-releases` (each `requires: LIBRARY_MEDIA_TYPE_PERMISSIONS`, any ordinary media type), and Random Picker `/random` (`requires: "view.random_picker"`; its `/random/<type>` pages light it too) |
| `extras` | Extras | flat | Relations `/relations` and Orders `/orders` — these two carry `requires: "manage.catalog"` on the row, inside a tab everyone may open — then Quotes `/quote` and Memes `/meme` (each `feature: "quotes_memes"`) |
| `entry` | Entry | flat, `requires` any of `manage.catalog` / `manage.images` | Add Entry `/add`, Modify Entry `/modify`, Delete Entry `/delete`, Form Defaults `/defaults`, Picker Defaults `/random-defaults` — each `requires: "manage.catalog"` — and Images `/images` (`requires: "manage.images"`) |
| `note` | Note | flat, `requires` any of `manage.resources` / `manage.options` / `admin.authz` / `manage.catalog` / `manage.pipelines` — whatever its rows ask | Resources `/resources` (`requires: "manage.resources"`), System Options `/options` (`requires: "manage.options"`), Content Labels `/content-labels`, the read-only label reference (`requires: ["admin.authz", "manage.catalog"]`, any of the two, the same either-of its route asks), Business Logic `/business-logic`, the pipelines' steps in order (`requires: "manage.pipelines"`), then External APIs `/external-apis` and Alias Conversion `/aliases` (each `requires: "manage.options"`) |
| `system` | System | flat, `requires: "manage.pipelines"` | Control Center `/system`, Data History `/data-history`, then a rule and **待補充** `/needs-work` and **Inbox** `/request-inbox`, the rule and both rows carrying `requires: "manage.requests"` — the key both routes ask — then a rule and **Alias Review** `/alias-review`, the rule and the row carrying `requires: "manage.options"`, the key its route and `/api/aliases` ask, and `badge: "aliasPending"` |
| `admin` | Admin | flat, `requires: "admin.authz"` | Users, Roles, Access Modes |
| `guide` | Guide | a link of its own (`to: "/guide"`, no `items`), `excludes: ["manage.catalog", "admin.authz"]`, `end: true` | No rows: the tab is the link, set at the right end of the strip. Drawn for guest, shared and user and never for super or the admin, who are the only holders of those two keys (`manage.catalog` is locked on for super alone, `admin.authz` for the admin alone) |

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

The **drawer** (`[data-nav-drawer]`) fills the screen under the bar, scrolls
on its own and locks the page scroll behind it. It closes when the viewport
grows past lg. Each section is one fold: opening the drawer unfolds only the
section the current route sits in, and the rest collapse to one row each.
Library's columns render as labelled two-up grids. Rows are taller than in the
desktop panels so they are easier to tap. Below the sections it repeats the
session controls, indicator first. On a phone that footer is the only place
log out, the mode switcher and the theme toggle appear.

### Nav badges

A row carrying `badge` draws a count beside its label (`NavBadge`, a brand
pill named `<n> pending` for a screen reader), and its section's tab - on the
desktop strip and the drawer's fold - draws the sum of its rows' counts. A
count of 0 draws nothing. The counts come from `hooks/useNavBadges.js`, read
in `Nav`:

- **`aliasPending`** - the number of pending source values,
  `GET /api/aliases/pending/count`, on the Alias Review row under System. It
  is read only for a viewer holding `manage.options`, the key that route
  asks; for anyone else nothing is fetched and the count is 0. It is read
  again on every route change and whenever something announces a change -
  the review page's actions and the alias editor's block and unblock call
  `announceAliasReviewChanged`, which dispatches the window event
  `alias-review-changed`.

Plain `fetch` in an effect rather than a query hook, as the rest of the nav
reads: the nav takes no query client, and a count read once per page is
fresh enough.

The **search button** opens `<NavSearch variant="sheet"/>` as a full-width
overlay under the bar. It is an overlay rather than a nav row so `--nav-h`
stays true and sticky page headers do not move. Opening search closes the
drawer, and opening the drawer closes search. Escape closes it, and so does
any search that navigates.

**`components/layout/NavSearch.jsx`** is the universal search box. It
debounces 250 ms, discards stale responses by request id, and calls
`GET /api/search/?q=…&limit=8[&scope=…]` — the per-bucket `limit` is
`MAX_RESULTS`, the most rows the dropdown shows, so no bucket sends more than
can be used. Scopes: all, collection, franchise,
series, anime, anime-movie, movie, tv-show, cartoon, manga, book, comic, game,
h-comic, h-game, hentai, seasonal, person, studio, publisher. A scope is
offered only when the server would send its bucket (`canSearchScope`, on the
rule in [api/search.md](../../api/search.md#search--apisearch)): a media type needs
`media_type.<type>`, and a gated one also the mode (`canSeeGatedType`);
person, studio and publisher need `view.person`, `view.studio` and
`view.publisher`; all, the three groups and seasonal are always offered.
`mergeBuckets` builds the at most `MAX_RESULTS = 8` rows
in three passes. First, every bucket's exact matches (a name column equal to
the query after `cleanString`), so a whole-title hit is never cut by the cap
and always sits at the top. Then, with scope `all`, `TYPE_QUOTAS` give one
row to each title type in order — collection, franchise, series, anime,
anime-movie, movie, tv-show, cartoon, manga, book, comic, game, h-comic,
h-game, hentai, seasonal — so a broad query shows as many types as fit before
any type shows a second; person, studio and publisher have no floor. Last,
the slots left over are filled round-robin from the buckets that still have
rows, so a query matching only movies gets eight movies. A scoped search has
one bucket, and it may fill all eight. The server leaves out altogether the
bucket of every type the viewer cannot see, and a missing bucket reads as
empty. Person, studio and publisher come last, with no floor, on
purpose: a query is usually about a title, so a name match on a credited
person, studio or publisher is the weaker answer and takes the slots the media
buckets left behind. Each row's type badge is a `Chip` coloured by its type
(`typeHue` in `config/scopeColors.js`) — one of the two places design rule 5
lets colour name a type, see
[design-system.md](../design-system.md#rules). Enter navigates to
`/search?q=…[&scope=…]`; a
result click routes to the entry's page (`/seasonal/<encoded id>` for seasons,
`/person/:id`, `/studio/:id` and `/publisher/:id` for entities). An entity
row's path comes from `useEntityHref` (`lib/entityPath.js`), so without its
kind's `view.*` key the row is the name as plain text — an
`aria-disabled` option that goes nowhere — as every entity link is. Comic display
names are EN-first; a person, studio or publisher row shows the
server-resolved `display_name` and its credit count as the secondary line. The
dropdown has no characters: it does not send `characters=true`, so its
response carries no `character` bucket, and there is no character scope —
characters are found on the `/search` page's Characters tab. The `sheet` variant (the phone overlay) fills its
row, focuses itself, and uses a 16px input so iOS does not zoom the page on
focus. It calls `onDone` after any search that navigates.

Enter and a result click both close the dropdown and cancel the search
behind it: the debounce timer is cleared and the request id moves on, so a
response still in flight is discarded when it lands instead of reopening the
dropdown over the page the reader went to. Emptying the input cancels the same
way. Escape and a click outside dismiss rather than leave: they stop the
pending search the same way, so a late response cannot reopen the dropdown,
but keep the typed query and the results already held, which a refocus shows
again.

**Theme.** `ThemeContext` keeps `light | dark | system` in
`localStorage["cg1618:theme"]` and stamps `<html data-theme>`; `index.html`
stamps the same attribute before first paint. See components.md → Theming.
