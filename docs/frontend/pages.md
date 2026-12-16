# Frontend: public pages

Last verified: 2026-12-16

Admin routes live in [admin-pages.md](admin-pages.md); shared components,
hooks and theming in [components.md](components.md). What each screen shows
and does, and who sees it, is in
[../business-logic/](../business-logic/README.md) (P4 and `access.md`); this
page is how it is built.

## Route map

Routing is `react-router-dom` v6 in `frontend/src/App.jsx`. Every route is
nested under `<Layout />` (nav, `<main><Outlet/></main>`, footer, toasts,
scroll buttons). Admin routes sit inside an extra `<ProtectedRoute />` (see
admin-pages.md). Non-API paths on :8000 all return `frontend_dist/index.html`.

**Eager vs lazy.** Pages imported at the top of `App.jsx` ship in the main
bundle; the rest are `lazy(() => import(...))` route chunks fetched on first
navigation, inside one `<Suspense fallback="Loading…">`. The lazy set was
chosen because those pages (admin, the @xyflow relations canvas, statistics)
are a large share of the bundle and never needed on first paint.

| Route | Component (file under `frontend/src/pages/`) | Chunk |
|---|---|---|
| `/` | `Index` — `public/Index.jsx` | eager |
| `/login` | `Login` — `public/Login.jsx` | eager |
| `/reset` | `ResetPassword` — `public/ResetPassword.jsx`, in no menu | lazy |
| `/register` | `Register` — `public/Register.jsx`, in no menu: reached only by an invite link the admin hands out (`/register?code=…`) | lazy |
| `/search` | `Search` — `public/Search.jsx` | eager, **`view.search`** |
| `/library/collection` | `CollectionLibrary` — `library/CollectionLibrary.jsx` | eager |
| `/library/franchise` | `FranchiseLibrary` — `library/FranchiseLibrary.jsx` | eager |
| `/library/series` | `SeriesLibrary` — `library/SeriesLibrary.jsx` | eager |
| `/library/studio` | `StudioLibrary` — `library/StudioLibrary.jsx` (matched before `/library/:type`) | lazy, **`view.studio`** |
| `/library/publisher` | `PublisherLibrary` — `library/PublisherLibrary.jsx` (matched before `/library/:type`) | lazy, **`view.publisher`** |
| `/library/person` | `PersonLibrary` — `library/PersonLibrary.jsx` (matched before `/library/:type`) | lazy, **`view.person`** |
| `/library/seiyuu` | `<Navigate to="/library/person" replace>` — there is no seiyuu library; a seiyuu is a person, found under the Person library's Type filter (聲優), and an old link lands there (matched before `/library/:type`) | **`view.person`** |
| `/library/character` | `CharacterLibrary` — `library/CharacterLibrary.jsx` (matched before `/library/:type`) | lazy, **`view.character`** |
| `/library/h-comic` | `Library type="h-comic"` — same file, declared on its own inside `<ProtectedRoute gatedType="h-comic">` (matched before `/library/:type`) | eager, **gated** |
| `/library/h-game` | `Library type="h-game"` — the same, inside `<ProtectedRoute gatedType="h-game">` | eager, **gated** |
| `/library/hentai` | `Library type="hentai"` — the same, inside `<ProtectedRoute gatedType="hentai">` | eager, **gated** |
| `/library/novel` | `NovelToBookRedirect` (`App.jsx`) — `<Navigate replace>` to `/library/book`, keeping the query and hash; matched before `/library/:type` | eager |
| `/library/:type` | `Library` — `library/Library.jsx` (anime, anime-movie, movie, tv-show, cartoon, manga, book, comic, game; anything else redirects to `/under-development`) | eager |
| `/anime/:publicId/:slug?` … `/game/:publicId/:slug?` | `detail/Anime.jsx`, `AnimeMovie.jsx`, `Movie.jsx` (`/movie`), `TV.jsx` (`/tv-show`), `Cartoon.jsx`, `Manga.jsx`, `Book.jsx`, `Comic.jsx`, `Game.jsx` | eager |
| `/novel/:publicId/:slug?` | `NovelToBookRedirect` — `<Navigate replace>` to `/book/:publicId/:slug?`, swapping only the type segment so the id, slug, query and hash survive and the old URL leaves no history entry | eager |
| `/h-comic/:publicId/:slug?` | `detail/HComic.jsx`, inside `<ProtectedRoute gatedType="h-comic">` | eager, **gated** |
| `/h-game/:publicId/:slug?` | `detail/HGame.jsx`, inside `<ProtectedRoute gatedType="h-game">` | eager, **gated** |
| `/hentai/:publicId/:slug?` | `detail/Hentai.jsx`, inside `<ProtectedRoute gatedType="hentai">` | eager, **gated** |
| `/choices/game/:publicId` | `ChoicesPage type="game"` — `detail/ChoicesPage.jsx`, a game's choice graph on a page of its own | lazy |
| `/choices/h-game/:publicId` | `ChoicesPage type="h-game"`, inside `<ProtectedRoute gatedType="h-game">` | lazy, **gated** |
| `/collection/:publicId/:slug?` | `detail/Collection.jsx` → `CollectionPage.jsx` | eager |
| `/franchise/:publicId/:slug?` | `detail/Franchise.jsx` → `FranchisePage.jsx` | eager |
| `/series/:publicId/:slug?` | `detail/Series.jsx` → `SeriesPage.jsx` | eager |
| `/studio/:publicId/:slug?` | `detail/Studio.jsx` | lazy, **`view.studio`** |
| `/publisher/:publicId/:slug?` | `detail/Publisher.jsx` | lazy, **`view.publisher`** |
| `/person/:publicId/:slug?` | `detail/Person.jsx` | lazy, **`view.person`** |
| `/character/:publicId/:slug?` | `detail/Character.jsx` | lazy, **`view.character`** |
| `/identity/:publicId/:slug?` | `detail/Identity.jsx` | lazy, **`view.character`** — an identity is a page of a character |
| `/order/:publicId/:slug?` | `detail/Order.jsx` → `OrderPage.jsx` | lazy |
| `/watch-order/:publicId/:slug?`, `/watch-orders` | `WatchOrderToOrderRedirect` (`App.jsx`) — `<Navigate replace>` to `/order/…` and `/orders`, swapping only the path's first segment, as `NovelToBookRedirect` does | eager |
| `/seasonal` | `public/SeasonalOverall.jsx` — the viewer's own season with a list, the catalogue's without | lazy, **any ordinary `media_type.*`** (`anyPermission={LIBRARY_MEDIA_TYPE_PERMISSIONS}`, the list the Library tab asks) |
| `/seasonal/:seasonal_id` | `public/SeasonalDetail.jsx` — likewise | lazy, **any ordinary `media_type.*`** (`anyPermission={LIBRARY_MEDIA_TYPE_PERMISSIONS}`, the list the Library tab asks) |
| `/future-releases` | `public/FutureReleases.jsx` — reads the open `/api/seasonal/current-season` | lazy, **any ordinary `media_type.*`** (`anyPermission={LIBRARY_MEDIA_TYPE_PERMISSIONS}`, the list the Library tab asks) |
| `/statistics` | `public/Statistics.jsx` — the viewer's own numbers and the catalogue sections with a list, the catalogue sections alone without | lazy, **`view.statistics`** |
| `/completions` | `public/Completions.jsx` | lazy, **`self.list`** |
| `/random` | `public/RandomPicker.jsx` — the general mode | lazy, **`view.random_picker`** |
| `/random/h-comic`, `/random/h-game`, `/random/hentai` | `RandomPicker type="…"` — the same file, each inside its type's `<ProtectedRoute gatedType>` and, within it, `<ProtectedRoute permission="view.random_picker">` (matched before `/random/:type`) | lazy, **gated**, **`view.random_picker`** |
| `/random/:type` | `RandomPicker` — one type's mode, or `/random/franchise`, the franchise mode; an unknown type redirects to `/random`, and so does every `/random/<mode>` for a shared account | lazy, **`view.random_picker`** |
| `/plan` | `public/Plan.jsx` | lazy, **`self.list`** |
| `/quote` | `public/Quotes.jsx` | lazy, **feature `quotes_memes`** (`<ProtectedRoute feature>`) |
| `/meme` | `public/Memes.jsx` | lazy, **feature `quotes_memes`** |
| `/resources` | `public/Resources.jsx` | lazy, **`manage.resources`** — the admin's and super's alone |
| `/settings` | `public/Settings.jsx` — the account's username and role, a line saying the list, ratings and personal notes are visible to that account only, and the Password card for an account holding `self.password` | lazy, **`self.list`** |
| `/requests` | `public/MyRequests.jsx` | lazy, **`self.requests`** |
| `/under-development` | `public/UnderDevelopment.jsx` | eager |
| `/guide` | `public/UnderDevelopment.jsx` — the Guide is not written yet | eager, open to everyone; only the nav link is limited to guest, shared and user |

**Gated routes.** The two h-comic routes sit inside
`<ProtectedRoute gatedType="h-comic">`, the two h-game routes inside
`<ProtectedRoute gatedType="h-game">`, and the two hentai routes inside
`<ProtectedRoute gatedType="hentai">`; each asks `canSeeGatedType`
(`lib/gatedTypes.js`) for its own type - the question its nav row asks too. A signed-in session
that cannot see the type is sent to `/`, as for a path that does not exist; a
signed-out visitor is sent to log in, since an account may bring a mode that
carries the label. Every other `ProtectedRoute` refuses the same way: signed
in → `/`, signed out → `/login`.

## The guest scope

Behaviour: [access](../business-logic/access.md#who-sees-what-per-record-type).

Beyond the media and the groups, everything a member reads is behind a
`view.*` permission; which role holds which is in
[access](../business-logic/access.md#roles-and-what-each-may-do). What each
key gates in the SPA:

| Key | Route gate (`<ProtectedRoute permission>`) | Inside the open pages |
|---|---|---|
| `view.studio` | the studio library and studio pages | studio and developer names render as plain text (`useEntityHref`, components.md) |
| `view.publisher` | the publisher library and publisher pages | publisher names render as plain text |
| `view.person` | the person library and person pages (and the `/library/seiyuu` redirect) | staff, author, club-member and seiyuu names render as plain text |
| `view.character` | the character library, character and identity pages | character and identity names render as plain text; the franchise and series hubs have no Characters tab |
| `view.search` | `/search` | `NavSearch` is not drawn — not the inline slot, the phone button or its sheet |
| `view.random_picker` | every `/random` route | the picker asks `/api/plan-next/` for plan marks only with `self.list` (`useViewScope().ownData`), so a shared account's picker draws no plan weight and never gets a 401 |

A personal note section is not behind a `view.*` key either: the registry
lists it for every viewer and the rows are only the viewer's own, so a guest
sees it empty and without write controls.

The viewer's **own** ratings and expectations are not behind a `view.*` key:
they are drawn for a holder of `self.list` (`useViewScope().ownData`), since
anyone else has none and the server sends null — the cards' rating stamps and
expectation chips, the franchise table's Expectation and My columns, the
rating and expectation sorts and filters, the hubs' hero stamp, chip and
rating editors, the entity pages' **My rating** select, the random picker's
franchise filters and a book unit's rating and remark controls.

Each route block asks one key, and `navigation.js` asks the same key for the
rows that link there — the SPA's two permission surfaces have to agree, and
`App.routes.test.jsx` and `navigation.test.js` pin the two halves. The server
answers 401 on the gated endpoints and strips the personal fields, so the UI's
half is to draw nothing rather than an empty slot, and not to ask for what it
would be refused: `useViewScope()` (`hooks/useViewScope.js`) is where a
component reads the flags. A guest is sent to a plain
`/login` from any member route.

**Quotes and memes are not a `view.*` key** but the account's
`quotes_memes` feature switch, which only a `user` or `super` account can
have on; no role holds it without the switch. `/quote` and `/meme` sit
inside `<ProtectedRoute feature="quotes_memes">`, their nav rows carry
`feature: "quotes_memes"`, and without it `NotesContext.jsx` drops the
Quotes and Memes note sections, so neither renders nor fetches. Each surface
asks `hasFeature("quotes_memes")` (`AuthContext`), which reads `/me`'s
`features`.

`App.jsx` also calls `useConstants()` once: it fetches `/api/constants` and
overwrites the bundled `config/fieldOptions.js` arrays in place so every
`<select>` in the Add/Modify tabs switches from the fallback to API values.

## The navigation model

Behaviour: [access](../business-logic/access.md#what-the-browser-is-told-and-which-pages-each-role-sees).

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
([design system](design-system.md), rule 2). It is a capability and stays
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

#### Nav badges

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
rule in [api.md](../api.md#search--apisearch)): a media type needs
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
[design-system.md](design-system.md#rules). Enter navigates to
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

## Shared page plumbing

| Piece | File | Notes |
|---|---|---|
| `Layout` | `components/layout/Layout.jsx` | `<Nav/>`, `<Outlet/>`, footer, `<Toast/>`, `ScrollButtons` (to-top after 300 px, to-bottom when >300 px from the end) |
| `ProtectedRoute` | `components/layout/ProtectedRoute.jsx` | spinner while `auth.loading`; `has(permission)`, or with `anyPermission={[...]}` any one of a list, or `hasFeature(feature)` when a `feature` prop is passed, or `requireAuth` (anyone signed in), or `gatedType` (`canSeeGatedType`) → `<Outlet/>`, else `<Navigate to="/" replace/>` for a signed-in session and `<Navigate to="/login" replace/>` for a signed-out one (no `?next=`: a login always lands on `/`). **With none of those props the route is open**: a page that needs a capability names its permission. A redirect, not a security boundary — the API enforces. |
| `MediaLoadingState` | `components/layout/MediaLoadingState.jsx` | spinner + `loadingText`, or red error card |
| Tab title | `contexts/PageTitleContext.jsx`, `lib/pageTitle.js` | the page's name alone: the nav row's label (`<label> Library` on a library row), a record page's displayed name via `usePageTitle`, an open Modify editor `✎ <name>` (the record's saved name), and while a record loads or fails the nav row it lights up ("Anime"). See [components.md](components.md#contexts) |
| Toasts | `hooks/useToast.jsx`, `components/layout/Toast.jsx` | `showToast(type, message)`, auto-dismiss 3.5 s, bottom-left stack |
| Data hooks | `hooks/useMediaList` (`["media-list", type, params]`), `useMediaItem` (`["media-item", type, id]`), `useApiQuery`, `useStatusToggle`, `useMediaCacheUpdate` | `LIST_OPTIONS = { params: { limit: 2000 } }` — every library-sized list uses it |

Pages that read with `fetch()` directly instead of React Query: the three
group libraries, the four entity libraries, the three hubs, the five entity
pages, both seasonal pages, OrderPage, `RelationsSection` and `NotesProvider`.
Of those, only the hubs, the entity pages, OrderPage, RelationsSection and
NotesProvider carry a `cancelled` flag so a fast id change cannot paint stale
data.

## Pages

### Index (dashboard) — `/`

Behaviour: [P4](../business-logic/P4-reading-pages.md#dashboard-home-page-what-each-viewer-sees), [P4](../business-logic/P4-reading-pages.md#dashboard-type-filter-view-progress-stepper).

File `pages/public/Index.jsx`.

**Who sees what.** The page differs per viewer
([../viewers.md](../viewers.md#dashboard)), and every choice is a permission,
never a role name, made in `components/dashboard/dashboardSections.js`.
Nothing is chosen until `/api/auth/me` has answered — the page shows its
loading state until then, because before it every viewer looks like a guest.

| Part | Asks | Who that is, as seeded |
|---|---|---|
| The admin's own page (`AdminDashboard`), **instead of** everything below | `has("admin.authz")` and none of `LIBRARY_MEDIA_TYPE_PERMISSIONS`, the Library tab's own question | admin |
| Tracker: My Schedule, Coming Next, Followed orders, the type filter bar, Pinged, Watching, Reading, Playing | `has("self.list")` | super, user |
| Summary (`DashboardSummary`) above Announcements | `has("self.list") && has("manage.requests")` | super |
| Libraries (`#libraries`, `LibraryLinks`) | `!has("self.list")`, and at least one library row visible | guest, shared |
| Recently added (`#recent`, `RecentlyAdded`) | `!has("self.list") && has("view.random_picker")` | shared |

Announcements and the Broadcast schedule are drawn for every viewer of the
catalogue dashboard - Announcements only while one is posted: with none, the
division and its TOC row are left out entirely. The tracker is built from the viewer's own statuses and
progress, and its controls write the viewer's own rows, so it is a member's
list, not catalogue, and `self.list` decides it rather than a `view.*` key.
The TOC and the scroll-spy cover only the parts drawn.

**The summary** reads `GET /api/dashboard/summary` and is fetched only for a
viewer it is drawn for. It says, in a few words each, how many registrations
wait and how many requests and reports are open, and **draws nothing when
both are zero**. Open requests link to `/request-inbox`. Registrations link
to `/system` (its Pending registrations panel) for a viewer holding
`admin.authz`; for anyone else — super — they read "waiting for the admin to
approve", unlinked, since `/system` would not show that viewer the panel.

**The library links** are the nav's own Library and Restricted rows:
`useLibraryLinks()` calls `visibleSections(NAV_SECTIONS, has, canSeeGatedType,
hasFeature)` exactly as `Nav.jsx` does and keeps those two sections, so the
dashboard and the header never disagree about which libraries a viewer may
open. They are drawn in one slip, not in the nav's columns, as labelled rows
(`LIBRARY_ROWS`, laid out by `libraryLinkRows`), each label an eyebrow:

1. **Groups** — Collection, Franchise, Series, then the entity libraries
   the viewer may open (Studio, Publisher, Person, Character).
2. A hairline rule: what follows is the media tier.
3. **Watch** — Anime, Anime Movie, Movie, TV Show, Cartoon, Hentai.
4. **Read** — Manga, Book, Comic, H-Comic.
5. **Play** — Game, H-Game.

A gated type is drawn only for a session that may see it, last in its
counterpart's row. A row with no link is not drawn, and the rule only
separates a Groups row from media rows that follow it. A library the nav
offers that `LIBRARY_ROWS` does not place fails `Index.perViewer.test.jsx`.

**Recently added** reads `GET /api/dashboard/recent?per_type=12` — the
newest entries of each type the viewer may see, already narrowed and cut per
type by the server — and draws **one section per type**, in the registry's
type order (`MEDIA_TYPES`), titled with the type. A type with nothing
visible has no section. Each card is a cover (`thumbUrl`, `focusStyle`) and
its name, linking through `entityPath`.

**Anime shows two rows, every other type one.** A row is as many cards as
the grid has columns at that width — 2, then 3 from `sm`, 4 from `lg`, 6
from `xl` (`GRID_COLUMNS`) — so a section is always whole rows: anime 4 / 6
/ 8 / 12 cards, every other type 2 / 3 / 4 / 6. The page asks for enough for
the widest grid (12, anime's two rows of six), keeps six of every other type,
and `cardVisibility(index, rows)` hides the cards past the last full row at
each narrower width. Counting a fixed number of cards would leave a ragged
last row at every width but one.

**The admin's page** fetches no catalogue at all — the admin's catalogue
reads answer 401. It has an **Overview** — the summary, drawn even when
nothing waits (`manage.requests`), and the five latest pipeline runs from
`GET /api/system/logs` with status and time, linking to the full log on
`/system` (`manage.pipelines`) — and **Announcements & notes**: the
`AnnouncementBoard`, with `AnnouncementEditor` (add, edit, delete) below it
for `manage.announcements`. With none posted the board draws nothing, and the
division is left out unless the viewer holds `manage.announcements`, whose
editor then stands alone under the heading. Each part asks its own key, so a role edited on
`/roles` keeps only the parts it may read.

**Data** (the catalogue dashboard; the admin's page reads only what is listed
above): `useMediaList("anime")` and
`useApiQuery(["announcements"], "/api/announcements/")` for everyone — the
Broadcast schedule reads the anime list alone. For a member it also loads
`franchise`, `tv-show`, `cartoon`, `manga`, `book`, `comic` and `game` (all
`LIST_OPTIONS`), which only the tracker divisions read, plus `anime-movie`,
`movie` and `/api/seasonal/current-season` for Coming Next. The combined
loading/error gate covers the anime list and, for a member, the seven tracker
lists; announcements, the three Coming Next queries, the summary and
recently added stay out of it so a failure there never blanks the dashboard.
The summary and recently added each show their own error in place.

**Type filter and view**: one `TypeFilterBar` sits above the Pinged
division and is the sticky header for Pinged, Watching, Reading and Playing
together — it pins below the nav from where Pinged starts to where Playing
ends, and Announcements and Schedule above it keep their own sticky division
headers. The tracker division titles (Pinged, Watching, Reading, Playing) do
**not** pin;
their sub-section headers (Active watching, Passive reading, …) pin below the
bar, which reports its measured height so they stack under it.

The bar's type filter is single-select over `MEDIA_TYPES` (All / Anime / Anime
Movie / Movie / TV Show / Cartoon / Manga / Book / Comic / Game); clicking the active type again
returns to All. Picking a type does two things: each section shows only that
type's entries, and every division that cannot hold the type is **not
rendered at all** (`DIVISION_TYPES`: Pinged holds every type, Watching holds `WATCHING_TYPES`, Anime ·
Anime Movie · Movie · TV Show · Cartoon,
Reading holds Manga · Book · Comic, Playing holds Game). So picking Game
leaves Pinged and Playing. The TOC drops the links of hidden divisions with them.

Every click on the type filter scrolls to Pinged, whichever button it is - All
and the type already picked included - and whether or not anything is pinned.
The block the filter bar heads is at least a screen tall, so a filter that
leaves little below Pinged still has room to scroll there. The Cards / List
toggle does not scroll.

**Card or list**: the same bar carries a **View** toggle (Cards / List) at its
right end. It is one setting for the whole dashboard and it persists per browser in
`localStorage` through `lib/dashboardView.js`, never server-side. In list view
a section renders one `DashboardTable` holding every type it contains, instead
of a grid of tiles grouped by type: Type is a column, so the per-type
sub-headings would say the same thing twice. The columns are Title, Type,
Status, Rating and Progress; each row's Progress carries its own unit (`ep`,
`ch`, `vol`, `iss`, `h`) because the types do not measure the same thing. List
view has **no stepper** — tracking stays in card view and on the entry page.
The table scrolls sideways inside its own wrapper below ~640px so the page
itself never does.

**Layout** (an `xl:`-only sticky TOC on the right, as on the detail pages, the shared `TableOfContents`
with `useScrollSpy` - see
[components.md](components.md#in-page-table-of-contents) - tracks the active
section with a threshold at the bottom of whatever sticky header covers it —
the division header for Announcements and Schedule, the filter bar for the
tracker divisions. Below `xl` the same divisions are a `ContentsBar` of chips
above the first division, main rows only and not pinned, since the division
headers and the filter bar already pin under the nav):

| Anchor | Division | What it shows |
|---|---|---|
| `#announcements` | Announcement & Notes | Headed with the number posted. `AnnouncementBoard` cards (`components/info/AnnouncementBoard.jsx`); a clipped body expands into `AnnouncementModal`. Read-only on the catalogue dashboard; written on `/system` and on the admin's own page. |
| `#schedule` | Weekly Schedule | The division header is the title alone. Every block in it counts its entries in its own title — **My Schedule (n)** — and draws nothing else at the right but the collapse toggle. Two `WeeklySchedule` blocks: **My Schedule** (`my_watch_day`, anime with `airing_status === "Airing"`; members only) and **Broadcast Schedule** (`broadcast_day` + `broadcast_time`, collapsible, collapsed by default). Only anime feed the schedule today. Sunday-first (`config/weekdays.js`), today highlighted and scrolled into the first visible column whenever a grid is drawn (on load, and on expanding a collapsed one), entries sort by `HH:MM` then name. Under them, **Coming next (n)** (`schedule-coming`, `components/tracker/ComingNext.jsx`), collapsed by default and drawn only for a viewer holding `self.list` — see below. Directly under it, **Followed orders (n)** (`schedule-follows`, `components/tracker/FollowedOrders.jsx`), gated and collapsed the same way: one row per followed order with its group, `done / total`, every step in progress and the step up next - the first pending, unskipped step at or above the follow's importance; when it is not released yet it carries a **Not released** chip, followed by the next released step or "No released entry ahead." — see [../systems/orders.md](../systems/orders.md#what-is-next). |
| `#libraries` | Libraries | viewers without a list (guest, shared): one link per Library and Restricted nav row the viewer is shown, in rows — Groups, a rule, then Watch, Read and Play (see "The library links" above). Not drawn when there are none. |
| `#recent` | Recently added | `view.random_picker` without a list (shared): one section per visible type, newest first — anime two rows, every other type one. |
| `#pinged` | Pinged (Watching · Reading · Playing) | members only. Every entry the viewer has pinned (`is_pinged`), whatever its status, grouped into three **soft sections** — Watching, Reading, Playing — each an eyebrow on a dotted rule (`Watching · 3`), the way a type eyebrow groups a sub-section's cards. A soft section reads its division's own sorted, filtered list, so its pins keep that division's order and follow the type filter; one with no pins is not drawn, and with none at all the division says so. The soft sections are not anchors: the contents lists Pinged alone. The cards are each type's own dashboard card (a local `TrackerCard` picks it), steppers included, and list view draws one `DashboardTable` per soft section. A pinned entry is still drawn in its own division as well. |
| `#watching` | Watching (Anime · Anime Movie · Movie · TV Show · Cartoon) | members only, like Reading and Playing and the filter bar above them. Sections `watching-active` Active Watching, `watching-passive` Passive Watching, `watching-paused` Paused, by `watching_status`. Each groups Anime → Anime Movie → Movie → TV Show → Cartoon, sorted by rating weight (S…F, unrated last), rendering `DashboardCard`. A film's card has no stepper - there is no episode to count - and shows **Paused at** (`time_fin`, a dash when unset) and its **Runtime** (`length_min`, in hours and minutes - `2hr 50min` - through `formatLength`) instead; in list view its progress cell reads `at <time_fin>`, or the runtime. The two film lists are the ones Coming Next already fetches for a member, outside the combined loading state, so the films join the division when they arrive. Shown when no type is picked or the picked type is one of its five. |
| `#reading` | Reading (Manga · Book · Comics) | `reading-active`, `reading-passive`, `reading-paused` by `reading_status`. Manga → `DashboardCard`, Book → `BookDashboardCard`, Comic → `ComicDashboardCard`. Shown when no type is picked or the picked type is one of its three. |
| `#playing` | Playing (Game) | `playing-active`, `playing-passive`, `playing-anytime`, `playing-paused` by `playing_status`, rendered by a local `PlayingSection` — simpler than `ReadingSection` because the division holds exactly one media type, so there is no per-type grouping and no progress callback. Cards are `GameDashboardCard`, whose playtime figure is read-only for everyone. Shown when no type is picked or the picked type is Game. |

**The dashboard cards' chips.** No card names its type beside or over the
cover; the type is the first chip on the row under the title. `DashboardCard`
leads with an anime's airing type (`TV` when unset; TV shows, cartoons, manga
and films have none), then the status. `GameDashboardCard` leads with
`game_type` (Base Game, DLC, …), then the ownership only when it is not
**Owned** - Owned is the usual case - then the completion level.
`BookDashboardCard` leads with the book's `type` (輕小說, 小說, …), then its
serialization status; the region is not shown. `ComicDashboardCard` shows
`comic_type` alone. The line under a game card's title names its franchise alone: the
hours estimate is already the playtime row's denominator.

**Coming Next** shows what the viewer is waiting on or has planned, in two
separate blocks that never share an entry:

1. **This season · not yet out** — the current season's entries that have not
   aired or released yet. The current season is the admin-set
   `system_configs.current_season`, or the calendar's while none is set.
2. **Next season** — every entry of the season after it.

Each block has the same two sub-sections, each grouped by media type (Anime,
Anime Movie, Movie, TV Show, Cartoon, Game; a type with nothing is omitted) and
sorted by release date:

- **Watch when airs / released** — `Watch When Airs`, `Watch When Released`
  (the film types' spelling of it), and `Play When Released` for games.
- **Planned to** — `Plan to Watch`, and `Plan to Play` for games.

"Not out yet" (`isUnreleased`) reads each type's own status: an airing
type's `airing_status` of `Not Yet Aired`, a movie's or an anime movie's
`release_status` of `Not Released`, or a game's `release_status` of
`Unreleased`; any other set status means it is out. An entry with
no status falls back to its primary release date lying after today, a date
missing its day or month counting from the first of that period; an undated
one counts as out. Future Releases and the Plan page's **Plan to do** read
"not out yet" through the same `isUnreleased`.

An entry's season is its `release_season` plus the season year of its
`release_date_jp` for anime (`animeSeasonYear`: the next year for a `WIN` dated
December), and for every other type the calendar quarter of its primary
release date (`primaryReleaseValue` in `lib/releaseDate.js`, mirroring
`RELEASE_PRIORITY`: anime and anime movies prefer the Japanese date, movies
the Taiwan one). A date with only a year has no season, so that entry is left out.
Reading types have no "when released" status and are not included; gated
types are not shown on the dashboard. The selection lives in
`lib/comingNext.js`. Guests never see the section: statuses are the viewer's
own, so a guest's would always be empty.

**The steppers are the viewer's own** (cards read `canTrack`, which is
`has("self.list")`, not `isAdmin`): −/input/+ progress steppers. A typed
count saves on blur or Enter and Escape reverts it, a fraction included;
− and + save at once, going to the next whole number in that direction and
stopping at the total (`ProgressInput` and `lib/progressStep.js`, see
[components.md](components.md)). A viewer without a list sees a read-only
counter.

**Optimistic handlers.** Each handler patches every `["media-list", type]`
cache with `queryClient.setQueriesData`, writes the caller's own row through
`putMyListRow` (`api/myList.js`, `PUT /api/me/list/{id}`), folds the saved row
back in with `foldListRow` (`lib/listRowFold.js`, which recomputes anime's
`cum_ep_fin = ep_previous + ep_fin`) - its status may have moved, since
reaching the total finishes it - and on failure restores the previous value
and toasts "Network error. Progress reverted.". Every save marks the type's
`["media-item", type]` caches stale without refetching an open one
(`refreshAfterListSave`), so a detail page opened next reads the new count;
a save that finished the row also refetches the type's library lists, which
carry the work's own status (Finished Airing, 完結) when an editor's finish
set it. The seasonal pages' steppers settle the same way
(`settleListSave`), re-reading the media entry itself on a finish because
they hold their rows in local state. Quick steps on one media entry are sent
one at a time, in click order (`api/listWriteQueue.js`), and only the last
one's answer is applied: an earlier answer or failure is skipped while a later
write is still to come, so the card never falls back to an earlier count. All
four handlers share `saveProgress`:

| Handler | Body to `PUT /api/me/list/{id}` |
|---|---|
| `handleEpChange` (anime, TV show, cartoon) | `{ ep_fin }` |
| `handleChChange` (manga) | `{ ch_fin }` |
| `handleBookProgressChange` | any of `{ vol_fin | ch_fin | arc_fin }` (the card picks by `progress_display`: `vol_tw`, `vol_original`, `arc_ch`, `ch`) |
| `handleComicProgressChange` | `{ issue_fin }` |

A typed count below 0 or above the total the card displays is refused before
anything is sent, with an error toast in the server's words: "Episodes
watched (13) is above the episode total (12).", "Volumes read (15) is above
the TW volume total (12).", "Issues read cannot be below 0."
(`countRefusal`, `lib/progressLimit.js`).

### Search — `/search`

Behaviour: [P4](../business-logic/P4-reading-pages.md#search-page-what-it-finds-in-what-order).

File `pages/public/Search.jsx`. Reads `?q`, `?scope` (default `all`) and
`?tab`.
`useApiQuery(["api","search"], "/api/search/", { params: { q, scope, characters: true }, enabled: hasQuery })`
→ effective key `["api","search",{q,scope,characters}]`. The response is
`results.{collection, seasonal, franchise, series, anime, "anime-movie", movie, "tv-show", cartoon, manga, book, comic, game, "h-comic", "h-game", hentai, person, studio, publisher, character}`.
Only `collection`, `franchise`, `series` and
`seasonal` are always present: the server leaves out the bucket of every type
the viewer cannot see (a media type the role does not hold, a gated type the
mode hides, an entity kind without its `view.*` key — see
[api.md](../api.md#search--apisearch)), and the page reads every bucket as
`results[type] ?? []`, so an absent bucket draws no section, no count and no
tab. The scope chip above the results names a scope only when
`canSearchScope` (NavSearch's rule) lets the viewer search it, so a
hand-typed `?scope=` for a type the viewer cannot see names nothing.
`characters: true` is what adds the `character` bucket, for a viewer
holding `view.character`; this page is the only caller that sends it.
Results are copied into local state, one object keyed by bucket, so a card's
`onUpdated` can replace a row without a refetch. Every section the page can
draw is one row of the module's `SECTIONS` list (bucket, tab, heading, the
count line's word, how its rows are drawn); the count line, the tab counts,
the sections and the contents are all built from it.

Layout: a sticky header (the "Search results" eyebrow over “q”) + scope pill + a count line
("n collections · n anime · …", non-empty buckets only), and under it a tab
bar — `HubTabs` (`components/hub/HubChrome.jsx`), the hub pages' underline
tabs, with one group labelled "Results" and a count on each tab:

- **Media** — in order, only when the scope allows and the bucket is
  non-empty: **Collections** (`TierCard` → `/collection/{id}`), **Seasonal**
  (pill buttons → `/seasonal/{id}`), **Franchises** (`TierCard`
  labelled "{franchise_type} Franchise"), **Series**, **Anime** (sub-grouped
  TV / ONA, Movies, Other by `airing_type`), **Anime Movies**, **Movies**,
  **TV Shows**, **Cartoons**, **Manga**, **Book**, **Comic**, **Game**,
  **H-Comic**, **H-Game**, **Hentai** — each a grid of `MediaCard` drawn as
  its library draws it (`LibraryLayout`'s grid and the card's own defaults,
  gated types included), so a search card and a library card are the same
  card.
- **People & companies** — **People**, **Studios** and **Publishers**,
  `PersonCard` / `StudioCard` / `PublisherCard` grids
  (`components/cards/StaffCard.jsx`) on the libraries' `gap-4` grid,
  linking to `/person/:id`, `/studio/:id` and `/publisher/:id`.
- **Characters** — the character library's cards: `characterCards`
  (`lib/characterCards.js`) over the bucket, drawn by `CharacterCard`, so
  each matched character is followed by a dashed card for each of its other
  identities, linking to `/identity/:id`. The search matches characters'
  names; the count line, the tab and the section count characters, not
  cards.

**Contents.** The active tab's sections are listed on the right, as on the
detail pages: the shared `TableOfContents` in an `xl:`-only `w-40` column
(the container widens to `88rem` there), and below `xl` a `ContentsBar` of
chips inside the sticky header, unpinned itself because the header holds
it. Each section is a `TocSection` with id `search-<bucket>`, labelled with
its heading, and `useScrollSpy` marks the current one. Its anchor offset is
the nav's height plus the sticky header's, which covers the top of every
section.

Every link on the page comes from `useEntityHref` (`lib/entityPath.js`): an
entity card without its kind's `view.*` key renders as plain text, and the
tier cards, which no key gates, always open their page.

A tab with no results is not drawn, as on the hub pages, and nothing is
drawn when every tab is empty. The active tab is `?tab=` (`media`, `people`,
`characters`) when that tab has results, and otherwise the first tab that
does — Media unless it is empty — so a scope naming one staff type opens on
People & companies. Choosing a tab writes `?tab=` and keeps `q` and `scope`.
Characters are searched at scope `all` only, so any narrower scope leaves
that tab out. `SCOPE_LABELS` and `SEARCH_TABS` are module-level exports so a
test can assert the page and the API agree on the keys without rendering the
page. An empty query shows a "No search term yet" card. Admin-only behaviour comes
from `MediaCard` itself.

### The library toolbar — every library

Behaviour: [P4](../business-logic/P4-reading-pages.md#library-pages-search-sort-filters).

Every library draws the same toolbar row, `components/layout/LibraryToolbar.jsx`:
the twelve media libraries (through `LibraryLayout`), the three group
libraries and the four entity libraries. Left to right:

- **Search** — a search field (`type="search"`, its own Clear search cross)
  that takes all the width the other controls leave (`flex-1`).
- **Sort** — `SortControl` (`components/layout/SortControl.jsx`): a mono
  "Sort" caption outside the select, the select's options in plain words
  ("Title", "My Rating", "Credits" - never "Sort: Title"), and a direction
  button.
- **Filters** — the `FilterToggleButton` with the active-chip count, on a
  library that has filters. The collection library has none, so it has no
  button.
- **Grid / table** — the view toggle (`ViewToggle`), on a library with both
  views: every one but the collection library.
- A media library adds its result count at the end; the group and entity
  libraries keep their title and count above the row.

**The direction button reverses the chosen sort.** Each sort keeps its
natural direction - a title A to Z, a rating best first, a library's release
date newest first, a count most first - and the button runs it backwards,
tie-breaks included (`directed` in `lib/sortDirection.js`). Its icon and title
say which way the list runs now: Ascending or Descending, off the option's
`descending` flag (a media sortDef says the opposite, `ascending: true`, on
its title sort). The direction is held beside the sort (`hooks/useSortState.js`
on the libraries, the tab's view on a hub), and choosing a different sort
starts it in its own natural direction again. Nothing about it is persisted,
any more than the sort is.

### Library — `/library/:type`

Behaviour: [P4](../business-logic/P4-reading-pages.md#library-pages-search-sort-filters), [P4](../business-logic/P4-reading-pages.md#library-pages-status-button-and-plan-flag-column).

Files `pages/library/Library.jsx`, `pages/library/configs/index.js` +
`configs/{anime,animeMovie,movie,tvShow,cartoon,manga,book,comic,game,hComic,hGame,hentai}.jsx`,
`components/layout/LibraryLayout.jsx`, `components/layout/libraryColumns.jsx`,
`hooks/useLibraryState.js`.

One page, one config per type. The type is the route's `:type`, or the
`type` prop of the three routes that name it - `/library/h-comic`,
`/library/h-game` and `/library/hentai`, declared separately so their gates
run first. The h-comic
config filters by region,
reading status, serialization status, originality, animation status and
usefulness, and its Progress column reads in the region's unit (pages on JP,
chapters on KR). The h-game config is Game's without playtime or Metacritic:
it filters by type, play status, play style, language, platform (an entry
matches when its list holds a chosen value), ownership, release status and
usefulness, and its columns add style, language and achievements. The
hentai config filters by watch status, airing status, source material,
originality and usefulness, sorts by title, release date and my rating, and
its columns are franchise, title, source, airing status, cartoon's EP column
(`ep_fin / ep_total`), usefulness, my rating, the watch button and the
watch-next / to-rewatch flags; its library card counts episodes as a
cartoon's does (`MediaCard`'s `ProgressDisplay`). All three also sort by usefulness
(`usefulnessSort`), in the vocabulary's order - 非常實用, 實用, 特定情況實用,
不實用 - with an unset value last; no other library offers it. `Library.jsx` looks up `LIBRARY_CONFIGS[type]`,
runs `useMediaList(type, LIST_OPTIONS)`, `useMediaList("franchise")` and
(when `config.usesSeries`) `useMediaList("series")`, and hands everything to
`LibraryLayout`. `useLibraryState` holds search text, sort, grid/table view,
the filter panel toggle and the filter values — **none of it is persisted**;
navigating away resets the page. Filtering is entirely client-side over the
≤2000 rows: search (`config.buildSearchString`, normalised by `cleanString`)
→ active `filterDefs` (`match(item, value, franchiseDict, seriesDict)`) →
`sortDefs[currentSort].compare`. The filter half is shared with the random
picker: `hooks/useFilterState.js` holds the chip and toggle values,
`lib/libraryFilters.js` applies them (`applyFilterDefs`), and
`components/layout/FilterPanel.jsx` draws them. A set-type def may carry
`optionLabel(value)` when its chip text should differ from the stored value,
and a `set` def may carry a **parent chip**, `parent: { label, children }` —
see `components.md`, "FilterPanel". The entity libraries — studio,
publisher, person and character — use the same machinery.

A sort may also name the figure a **grid card** shows in its score slot,
through `cardScoreField` on the sortDef: `LibraryLayout` reads it off the
active sort and passes it to `MediaCard` as `scoreField`, so an anime, anime
movie, manga or book library sorted by either AniList figure shows the
AniList score on every card instead of the MAL one. Both AniList sorts point
at `anilist_rating` — a card has one score slot, and a popularity rank is
not the number worth reading in it. A sort that names nothing leaves the card
on its default, which is what the eight types with no AniList figure do.

Filter types: `set` (static `options`), `set-dynamic` (options derived from
the data), `set-grouped` (group labels mapped through `WATCHING_STATUS_GROUP`
/ `READING_STATUS_GROUP`), `boolean` (checkbox; no library config has one,
the machinery stays for the FilterDef shape). A set-type def may carry
`optionHint(value)`, the chip's hover title, and any def `advanced: true`,
which puts it in the collapsed advanced section. Top bar: the shared
`LibraryToolbar` every library draws (see "The library toolbar" below), here
with the Filters button, the grid/table toggle and the result count. Table
rows link to `${config.navPath}/${id}`; table cells receive
`{ franchiseDict, seriesDict, canTrack, handleStatusToggle }`, and
`handleStatusToggle` goes through `useStatusToggle(type)` with toasts
("Added to Watch/Read Next", "Marked for rewatch/reread", "Status → X"); the
hook writes a status to `/api/me/list` and a plan flag to
`/api/me/plan-flags`.

**The status button off Completed resets progress.** The card's and the
table's status button (`+`, `…`, `~`, `✓`, `✕`) writes what
`statusToggleFields` (`lib/status.js`) returns: the new status, and - when it
moves a row from `Completed` or `Completed (解說)` to anything else - every
finished count of the type set to `0` (`FINISHED_COUNT_FIELDS`: `ep_fin`;
manga `vol_fin`, `vol_fin_page`, `ch_fin`; book `vol_fin`, `arc_fin`,
`ch_fin`, `ch_fin_in_arc`; comic `issue_fin`; h-comic `page_fin`, `ch_fin`).
Films and games have no count. A status picked from a select, the tracker or
the Modify form leaves the counts as they are.

**The viewer's own** in tables (`canTrack = has("self.list")`): the
watch/read/play status button advances the status on click
(`watchButtonColumn` / `readButtonColumn` / `playButtonColumn`), and the
plan-flag checkboxes (`planFlagColumn`) work.

**A viewer without a list is shown the catalogue parts only.** Every filter
def, sort def and table column whose value is the viewer's own carries
`personal: true`, and `LibraryLayout` drops all of them when
`useViewScope().ownData` (`self.list`) is false, before `useLibraryState`,
the filter panel, the sort select or the table read the config
(`libraryConfigFor` in `lib/libraryScope.js`). So guest and shared see no
status filter, no My Rating or Usefulness sort, and no status, my, progress,
usefulness or plan-flag column at all - not empty ones - while super and user
see every def, the personal ones holding their own values. A default sort
that names a dropped sort falls back to the first remaining one, and the body
is keyed on the scope, so a sort or filter chosen before the viewer's
permissions changed is not carried across. Grid cards are `MediaCard`, which
draws no status button or chip without `ownData` on its own.

The flag decides by the value, not the name: personal means a field in the
server's `LIST_FIELDS` (`app/services/domain/user_list.py`) or a per-user
table - status and its status-group filter, my rating, usefulness, every
`fin / total` progress column, the plan flags, and `ownership`, which is
derived from the viewer's own `game_copy` rows. Airing, serialization and
release status, the external ratings, game `hours_played` and h-game
achievements are catalogue columns on the entry's row and are shown to every
viewer. In the table below the personal defs are marked *(p)*.

| Type | Series? | Filters (key: type) | Sorts | Table columns |
|---|---|---|---|---|
| anime | yes | airingType: set (TV/Movie/ONA/OVA/OAD/Special) · airingStatus: set (Not Yet Aired/Airing/Finished Airing/Canceled) · watchingStatus *(p)* | title (franchise→series→entry), release_date (jp→tw), my_rating *(p)*, mal_rating, anilist_rating, anilist_popularity_rank, runtime_min ("Runtime", longest first, last) | franchise, title, type, season, status, ep (`cum_ep_fin/cum_ep_total`) *(p)*, my *(p)*, mal, studio, baha, watch *(p)*, watch_next *(p)*, to_rewatch *(p)* |
| anime-movie | no | releaseStatus: set (`FILM_RELEASE_STATUSES`) · releaseType: set (`ANIME_MOVIE_RELEASE_TYPES`: Cinema/ONA/Other; the column is never empty, so no Not set chip) · watchingStatus *(p)* | title (en→roman→alt→cn→jp), release_date (jp→tw), my_rating *(p)*, mal_rating, anilist_rating, anilist_popularity_rank, length_min ("Runtime", longest first, last) | franchise, title, status, my *(p)*, mal, studio, director, baha, watch *(p)*, watch_next *(p)*, to_rewatch *(p)* |
| movie | no | airingStatus "Release Status" · movieType (Reality/Animation) · watchingStatus *(p)* | title, release_date (year of `release_date_usa` only), my_rating *(p)*, imdb_rating | franchise, title, status, my *(p)*, imdb, director, release, watch *(p)*, watch_next *(p)*, to_rewatch *(p)* |
| tv-show | no | airingStatus: set (Not Yet Aired/Airing/Finished Airing/Canceled) · watchingStatus *(p)* · airingType: set (TV/Special) and region: set-dynamic on one line, Airing Type at the left | title, release_date, my_rating *(p)*, imdb_rating, imdb_series_rating | franchise, title, season, status, ep *(p)*, my *(p)*, imdb, imdb_show, watch *(p)*, watch_next *(p)*, to_rewatch *(p)* |
| cartoon | yes | airingStatus: set (as anime) · airingType: set (TV/Movie/Special) · watchingStatus *(p)* · officialSource: set-dynamic | title, release_date, my_rating *(p)*, imdb_rating, imdb_series_rating | franchise, title_cn, title_en, type, season, airing, ep *(p)*, source, my *(p)*, imdb, imdb_show, watch *(p)*, watch_next *(p)*, to_rewatch *(p)* |
| manga | yes | serializationStatus (BOOK_SERIALIZATION_STATUSES order) · readingStatus: set-grouped *(p)* · region (MANGA_REGIONS order: 日漫 韓漫 國漫 台漫 其他) | title, release_date, end_date, my_rating *(p)*, mal_rating, anilist_rating, anilist_popularity_rank | franchise, title_cn, title_en, status, ch *(p)*, vol *(p)*, my *(p)*, mal, read *(p)*, read_next *(p)*, to_reread *(p)* |
| book | yes | serializationStatus (BOOK_SERIALIZATION_STATUSES order) · readingStatus *(p)* · type (BOOK_TYPES order: 小說 輕小說 網路小說 短篇集 指南/設定集 其他) · region (BOOK_REGIONS order: 歐美 日本 中國 韓國 台灣) | title, release_date (jp→tw), end_date, my_rating *(p)*, mal_rating, anilist_rating, anilist_popularity_rank | franchise, title_cn, title_en, status, progress (`getBookProgress`) *(p)*, my *(p)*, mal, read *(p)*, read_next *(p)*, to_reread *(p)* |
| comic | yes | comicType: set-dynamic · readingStatus *(p)* (Era and Event are advanced filters, below) | title (EN-first), release_date, my_rating *(p)* | franchise, title_en, title_cn, volume_label, comic_type, era, progress (`issue_fin / issue_total ISS`) *(p)*, my *(p)*, read *(p)*, to_reread *(p)* |
| game | yes | gameType (`GAME_TYPES` order: Base Game, DLC, Expansion, Bundle) and releaseStatus (`GAME_RELEASE_STATUSES` order: Unreleased, Early Access, Released, Ongoing, Discontinued, Cancelled) on one line · playingStatus: set-grouped (Might Play / Planned / Playing / Stopped / Completed / Dropped via `PLAYING_STATUS_GROUP`, a hint per chip and the circled ?) *(p)* · gameMode and combatMode (`game_mode`, `combat_mode`) on one line · gamePlatform (`game_platform`; the main platforms first in their fixed order PC, PlayStation, Xbox, Nintendo, Mobile, Browser, then the specific ones by how many games carry each - `mainPlatformsFirst`) | title (EN-first, `getSortName`), release_date, my_rating *(p)*, metacritic_score ("Metacritic"), metacritic_user_score ("Metacritic User"), hours_played ("Playtime"), price_original_us ("US Price") - each number highest first, a missing one last | franchise, title_cn, title_en, game_type, hours_played (`32.5 h`), my *(p)*, play (`playButtonColumn`) *(p)*, to_replay *(p)* |

Every library's filters end in an **advanced section** — tag filters, drawn
by `FilterPanel` behind a collapsed **Advanced filters** toggle (see
`components.md`, "FilterPanel"). They are catalogue filters, built by
`tagFilter` in `lib/libraryFilterDefs.js`: `set-dynamic` over a `", "`-joined
tag link field, chips the values the library holds - most-carried first
(`valuesByAppearance`: a value counts once per entry that carries it, a tie
in name order), so the commonest genre or label of that type leads - an
entry matching when it carries any chosen value. Exclusive Source comes first where a type has
it, after anime's Remake and game's Main / Remake:

| Type | Advanced filters (response attribute) |
|---|---|
| anime, anime-movie | Remake (anime only: Not remake, Remake over `is_remake`) · Exclusive Source (`exclusive_source`) · Runtime (a range in minutes: `runtime_min` per episode on an anime, `length_min` on an anime movie) · My Rating *(p)* · Genre Main (`genre_main`) · Genre Sub (`genre_sub`) · Label (`label`) |
| movie | Exclusive Source (`original_source`, the field a movie labels Exclusive Source) · My Rating *(p)* · Genre Main · Genre Sub · Label |
| tv-show | Original Source (`source_official`, its sheet header) · My Rating *(p)* · Genre Main · Genre Sub · Label |
| manga, book | Publisher TW (`publisher_tw`) · My Rating *(p)* · Genre Main · Genre Sub · Label |
| cartoon | My Rating *(p)* · Genre Main · Genre Sub · Label |
| comic | My Rating *(p)* · Genre Main · Genre Sub · Label · Era (`era`) · Event (`events`, multi-value) - the one library whose genres are not last |
| game | Main / Remake (`is_main`, `GAME_IS_MAIN` order) · Ownership *(p)* (flagged `inPicker`, so the random picker still offers it) · HLTB Main + Extra (a range in hours, `hltb_main_extra`) · My Rating *(p)* · Genre (`game_genre`) · Theme (`game_theme`) · Label (`label`) |
| h-game | My Rating *(p)* · Genre (`h_game_genre`) · Theme (`h_game_theme`) - h-game's own gated vocabularies, under the same filter keys as game's (`hGameGenreFilters`) · Genre Plot (`h_genre_plot`) · Genre Appearance (`h_genre_appearance`) · Genre Relation (`h_genre_relation`) |
| h-comic, hentai | My Rating *(p)* · Genre Plot · Genre Appearance · Genre Relation |

**My Rating** *(p)* sits in every one of the twelve advanced sections,
directly above the first genre filter (Genre Main, a game's Genre, a gated
type's Genre Plot): `myRatingFilter({ advanced: true })` in
`lib/libraryFilterDefs.js`, a chip per rating (S A+ A B C D E F) then
**Unrated** for a row with none. It and a game's Ownership are the two
personal advanced filters; the random picker keeps its own rating filter and
does not take this one.

TV Show's and Cartoon's `original_source` is an Original Source, not an
exclusive one, so neither has an Exclusive Source filter: TV Show filters it
in its advanced section as **Original Source**, ahead of the genres, and
Cartoon keeps it in its ordinary section as officialSource. Whatever else a
library's advanced section holds, its genre-related filters - Genre Main,
Genre Sub and Label; Genre, Theme and Label on a game; the gated genres -
always come last, except on comic, whose Era and Event filters follow them
(`configs/filters.test.js` holds every library to it).

**Airing Status is one def on all four airing libraries** — anime, TV show,
cartoon and hentai — `airingStatusFilter()` in `lib/libraryFilterDefs.js`.
Its chips are `AIRING_STATUSES` in the order a title moves through them:
Not Yet Aired, Airing, Finished Airing, Canceled.

**Watch Status is one def on all six watch libraries** — anime, anime
movie, movie, TV show, cartoon and hentai — `watchStatusFilter(type)` in
`lib/libraryFilterDefs.js`. Its chips run Might Watch, Planned, Watching,
Stopped, Completed, Dropped, each a group of stored statuses through
`WATCHING_STATUS_GROUP`, and each chip's hover title (`optionHint`) lists the
statuses it includes in that type's vocabulary (`watchingStatusesFor`). The
circled **?** after the **Watch Status** label shows the whole table below
on hover or focus:

| Chip | Includes |
|---|---|
| Might Watch | Might Watch, and a row with no status |
| Planned | Plan to Watch, Watch When Airs (airing types) or Watch When Released (movie, anime movie) |
| Watching | Active Watching, Passive Watching |
| Stopped | Paused, Temp Dropped |
| Completed | Completed, Completed (解說) |
| Dropped | Dropped, Won't Watch |

**Read Status on manga and book is the same kind of def**, `readStatusFilter()`:
chips Might Read, Planned, Reading, Stopped, Completed, Dropped through
`READING_STATUS_GROUP`, each with its included statuses as a hint and the
circled **?** after the label listing them all - Might Read is Might Read and
a row with no status; Planned, Plan to Read; Reading, Active Reading, Passive
Reading; Stopped, Paused and Temp Dropped; Completed, Completed and
Completed (解說); Dropped, Dropped and Won't Read. Comic, h-comic and h-game
group their status filters through the same maps, so Paused and Temp
Dropped are Stopped there too.

**A vocabulary column's chips follow the vocabulary** on manga and book -
Serialization Status, Region and Type, through `vocabularyFilter(key, label,
field, vocabulary)`: only the values the library holds, in the vocabulary's
own order, with any value outside it (a legacy one) after them in name order.

**My Rating breaks a tie on the type's public score, then on the title**
(`myRatingSort({ publicScore, title })` in `libraryColumns.jsx`): MAL for
anime, anime movie, manga and book; IMDb (`imdb_rating`) for movie, TV show
and cartoon (on the last two that is the season's episode average); Metacritic for game - each higher first, unscored last - and the
library's own title order after it. Comic, H-Comic, H-Game and Hentai carry
no public score and go from my rating straight to the title. An entry carries
no expectation, so that tie-break is the group libraries' alone (below).

**TV shows and cartoons carry two IMDb sorts**, listed right after My
Rating: **IMDb Rating** (`imdb_series_rating`, the whole show's) and then
**IMDb AVG Rating** (`imdb_rating`, the season's - the average of its
episodes' ratings). A movie's one IMDb sort is **IMDb Rating**. The library
card's score reads the same way: the show's rating with the season's average
in brackets, "9.5 (avg 9.4)", or the entry's own score alone when there is no
show rating (a cartoon movie).

All default to the `title` sort. **Every library's title sort reads the English name first** — `getSortName` for the media types and the three groups, `entitySortName` (`name_en`, then `display_name`) for studios, publishers, people and characters — and compares through `compareTitles` (`lib/naming.js`), an `Intl.Collator` fixed to `en`, so a Latin title sorts before a CJK one whatever the browser's language (a `zh-TW` browser's own collation puts Han first). `configs/titleSort.test.js` runs every config's title sort under a `zh-TW` default. `Library.test.jsx` pins the twelve config
keys, requires more than three table columns and a `my_rating` sort per
config, and checks the unknown-type redirect; it also renders one library
for a guest and for a `self.list` holder on the same data and checks the
personal filter, sort and columns are drawn for the second only.
`configs/personal.test.js` requires every config's status-group filter,
my-rating sort, status, my and plan-flag columns to carry `personal: true`,
and every config to keep a catalogue sort and columns. Search strings cover every name
field of the entry plus franchise/series names, release date/season (anime
also matches `SPR2024` / `Spring2024`), genres, studio, label, for comic the
writer and volume label, and for game the game type and release status.

The game row's `ownership` filter reads a plain string: it is derived
server-side from the viewer's own `game_copy` rows and stored nowhere, which is
why it is `personal`. `playButtonColumn` is the third
`statusToggleColumn` beside `watchButtonColumn` / `readButtonColumn`, driven by
`getPlayingButtonConfig`; every one of them also echoes its `statusField`
and `fallback` back on the column object so a test can read which field it
toggles.

### CollectionLibrary — `/library/collection`

Behaviour: [P4](../business-logic/P4-reading-pages.md#group-libraries-collection-franchise-series).

File `pages/library/CollectionLibrary.jsx`. Raw `fetch` in one `Promise.all`,
once `/api/auth/me` has answered: `/api/collection/`, `/api/franchise/` and
the entry list of every type the viewer may see (`visibleEntrySources` in
`lib/entrySources.js`, in type order, the gated three only for a session that
can see them), each `?limit=2000`, purely to resolve a cover per collection:
from a member franchise's media entries of every type the viewer may see
(`getCollectionCover`). Search over the five
collection names; sort `title | my_rating (default) | expectation` for a
viewer holding `self.list`, the viewer's own values, through `compareGroups`
as the franchise library sorts (`groupSortOptions` in `lib/groupSort.js`
names the three for every group list). Without it the
viewer has neither, so only `title` is offered and the list sorts by title
whatever was chosen. The toolbar is search and sort only: no filter panel,
no table view, no admin controls.
Renders `CollectionCard` with member count, the expectation chip above the
count (`GroupCard`'s `expectationFirst`, which only the collection card
sets); the card's rating stamp and expectation chip are drawn only with
`self.list`. The chip is in the brand
tone on a Highest expectation and the neutral ink tone on any other
(`expectationTone` in `lib/groupSort.js`), as on every card and table that
shows an expectation.

### FranchiseLibrary — `/library/franchise`

Behaviour: [P4](../business-logic/P4-reading-pages.md#group-libraries-collection-franchise-series).

File `pages/library/FranchiseLibrary.jsx`. Raw `fetch` of `/api/franchise/`,
`/api/collection/` and **every** entry list the session may see, each
`?limit=2000`, driven by the `ENTRY_SOURCES` table at the top of the file
rather than by positional bindings - the gated `h-comic`, `h-game` and
`hentai` lists each only for a session that can see its type, which is why the load waits
for `/api/auth/me`. The
full set is a requirement, not a preference:
`getFranchiseCover()` falls back to the placeholder silently for any entry
type the caller leaves out, and the table's Entries column counts whatever
`ENTRY_SOURCES` lists, so a gap there undercounts it.

Filter panel "Type": Anime, Manga, Book, Anime Movie, Movie, TV, Cartoon,
Comic, Game, H-Comic, H-Game, Hentai (each gated chip drawn only for a session that can see the type), Other
(each chip is one of the franchise's own `franchise_type` values; Other is a
franchise with none of them). A second group, "Relation" - Has relation / No relation - reads
`has_relations`, which counts only related franchises the viewer may see. A
third, "Progress", is drawn only for a holder of `self.list`, because it
reads the viewer's own statuses off the entry lists the page already loads:
**Any completed** — some belonging entry's status is in `COMPLETED_STATUSES`
(Completed (解說) included); **Any started** — some belonging entry has a
status that is none of the not-started ones (Might …, Plan to …, Watch When
Airs, Watch/Play When Released) and none of the Won't ones, so Paused,
Dropped and Temp Dropped count as started. Chips within a group OR; the
groups AND. "Clear all" (`ClearAllButton`) empties every group. Sort
`title (default) | my_rating | expectation`, shared by both views, through
`compareGroups` in `lib/groupSort.js`: each key falls through to the next on a
tie - expectation, then my rating, then title; my rating, then expectation,
then title. A tier carries no public score, so the media libraries'
public-score tie-break has no counterpart here. The last two are the viewer's
own, offered only to a holder of `self.list`, and without
it the list sorts by title.

Grid renders `FranchiseCard`. Table view renders the file's `TABLE_COLUMNS`
through `LibraryTable` (`components/layout/LibraryTable.jsx`), the table every
library's list view is: Franchise (a `Link` built by `entityPath`, plain
text when the row carries no `public_id`), Collection (`md`), Type (`lg`),
Entries, Expectation (`lg`, a Highest expectation in the brand tone), My.
Expectation and My carry `personal: true` and are dropped for a viewer without `self.list`, as are the card's
rating stamp and expectation chip. The breakpoint in brackets is where that
column collapses, so Franchise, Entries and My are what survives at phone
width; the wrapper is `overflow-auto`, so a wider table scrolls inside itself
rather than widening the page. Clicking a row navigates to the franchise.

### SeriesLibrary — `/library/series`

Behaviour: [P4](../business-logic/P4-reading-pages.md#group-libraries-collection-franchise-series).

File `pages/library/SeriesLibrary.jsx`, laid out as `FranchiseLibrary` is, one
tier down. Raw `fetch` of `/api/series/`, `/api/franchise/` (for the parent's
name) and every entry list a series can hold that the session may see, each
`?limit=2000`, from its own `ENTRY_SOURCES` table: anime, manga, book, comic,
movie, TV show, cartoon, game, and the gated h-comic, h-game and hentai only
for a session that can see the type. `anime_movies` has no `series_id`, so it
is not fetched. The full set feeds `getSeriesCover()` and the Entries count,
as in `FranchiseLibrary`.

Search runs over all five name fields. A series carries no type, so the
filter panel ("Holds") lists the media types the session can see — Anime,
Manga, Book, Movie, TV, Cartoon, Comic, Game, the gated types, then Other,
which is a series holding none of the visible types — and a series passes
when its entries include any chosen one. A second group, "Relation" - Has
relation / No relation - is the franchise library's, reading the series'
`has_relations`, which counts only related series the viewer may see; the two
groups combine as both. "Clear all" empties every group. Sort is the franchise
library's: `title (default) | my_rating | expectation` through
`compareGroups`, the last two only for a holder of `self.list`.

Grid renders `SeriesCard`. Table view: Series (a `Link` built by
`entityPath`), Franchise (`md`), Types (`lg`, the media types its entries
are), Entries, Expectation (`lg`), My; Expectation and My carry `personal:
true`. Clicking a row navigates to the series.

### StudioLibrary — `/library/studio`

Behaviour: [P4](../business-logic/P4-reading-pages.md#entity-libraries-studio-publisher-person-character).

File `pages/library/StudioLibrary.jsx`. A studio is a public **entity**, not a
media type, so this sits outside `LIBRARY_CONFIGS` as its own component,
alongside `CollectionLibrary`, `FranchiseLibrary` and `SeriesLibrary`; its route is declared
before `/library/:type` so the generic library page never claims it.

Raw `fetch` of `/api/studio/` alone — the response already carries
`display_name`, `credit_count`, `logo_file`, `display_logo_file`, `countries`, `my_rating` and
`media_types`, so no per-studio request and no entry lists are needed, and
every filter runs client-side. Search runs over **all four** name fields
(`STUDIO_NAME_FIELDS`), not just the displayed one, so typing "Kyoto
Animation" finds a studio displayed as "KyoAni". Sort
`name (default) | credit_count | my_rating`, the last — the viewer's own
rating — offered only to a holder of `self.list` (without it the list sorts by
name). The four entity libraries are one component, `components/layout/EntityLibrary.jsx`:
each page fetches its list and passes its title, filter defs, search
match, sorts (`entitySorts` in `lib/entitySorts.js`: Name, the count, My
rating, a tie falling through to the name), card and list columns, and the
component draws the title and count, the toolbar, the filter panel, the empty
state and the grid or the table.

**List view.** The grid / table toggle switches to a `LibraryTable` of
`studioColumns()` (`components/layout/entityColumns.jsx`): **Studio** (a
small logo thumbnail and the display name), **Country** (`md`, the countries
joined), **Entry types** (`lg`, a chip per `media_types` entry), **Credits**,
**My** (personal, dropped without `self.list`). A row opens the studio's page.

The **Filters** button (`FilterToggleButton`, with the active-chip count)
toggles a `FilterPanel` over `studioFilterDefs(auth)` from
`lib/entityFilters.js`, open when the page loads. Every entity library's
filters open with **Entry type**, and every one draws **My Rating** in its
advanced section (behind **Advanced filters**): last there on the studio,
publisher and person libraries, right after Identities on the character
one. The studio library's ordinary filters are Entry type and Country; its
advanced ones are Content rating, Relation and My Rating:

- **Entry type** — anime, anime movie, game, **No entries**, then a
  **Restricted** parent chip over hentai and h-game, matched against
  `media_types` (the types of the visible entries the studio is credited
  on). No entries matches a studio credited on nothing the viewer can see.
- **Country** — a chip for each country more than five of the loaded studios
  name (a studio naming several counts for each), the most-named first and
  ties by name; then **Others**, for a studio naming any country without a
  chip of its own, and **Not set**, for one naming none, each only when a
  studio needs it. A studio matches every chip one of its countries falls
  under, so one from Japan and Poland is found under Japan and under Others.
- **Content rating** (advanced) — the content ratings the active access
  mode can be served (`contentRatingsVisibleIn(auth.mode.key)` in
  `config/fieldOptions.js`): Normal and Borderline (15+) in the borderline
  mode, those and Unrestricted (18+) in unrestricted. The server withholds
  every record rated above the active mode, so a wider chip could match
  nothing; in safe and normal only Normal is left, and the group is not
  drawn. A row with no `content_rating` counts as Normal. The person and
  publisher libraries have the same filter.
- **Relation** (advanced) — Has relation / No relation, off
  `has_relations`, which counts only related companies the viewer may see.
  The publisher library has the same filter.
- **My Rating** (advanced) — `MY_RATINGS` plus Unrated (null), the viewer's
  own rating (`myRatingFilter({ advanced: true })` in
  `lib/libraryFilterDefs.js`, the media libraries' def); only for a holder
  of `self.list` (`studioFilterDefs(auth, { ownData })`).

Every entity library opens with nothing ticked. An empty Entry type group is
not "no filter": its `idle` rule keeps every row except one whose entries are
all of restricted types, so it reads exactly as every plain entry type and No
entries ticked would. A studio credited only on a gated type is hidden until
Restricted (or one of its children) is ticked, while a studio nobody has
credited yet is still listed. **Clear all** and **Reset** (drawn once the
state is off the default) both return to that empty state. The empty state's **show
everything** link clears the search and every filter.

Each `StudioCard` (`components/cards/StaffCard.jsx`, shared with `/search`)
shows the logo — `display_logo_file`, the studio's own or else the newest
visible credited entry's cover, falling back to `logo_file` — with the `my_rating` stamp in its corner (none when unrated),
the display name and the credit count, and links to `/studio/:publicId`.

### PublisherLibrary — `/library/publisher`

Behaviour: [P4](../business-logic/P4-reading-pages.md#entity-libraries-studio-publisher-person-character).

File `pages/library/PublisherLibrary.jsx`. Same shape and the same reasoning as
`StudioLibrary`: a publisher is a public **entity**, not a media type, so it
sits outside `LIBRARY_CONFIGS` with its route declared before `/library/:type`.

One raw `fetch`, but through `endpoints.publisher.list()` rather than the
literal URL `StudioLibrary` still hardcodes — the deliberate divergence, so the
route lives in one place. The response already carries `display_name`,
`credit_count`, `logo_file`, `country`, `my_rating`, `media_types` and
`scopes`, so there is no per-publisher request. Search reuses
`STUDIO_NAME_FIELDS` (`lib/naming.js`, shared by studio, person and
publisher) and runs over **all four** name fields, so a publisher displayed
as 木棉花 is still found by typing "Muse Communication". Sort
`name (default) | credit_count | my_rating`, the last as on the studio
library.

**List view**, `publisherColumns()`: **Publisher** (thumbnail and name),
**Kind** (`md`, a chip per kind it falls under, `publisherKindLabels`),
**Country** (`md`), **Entry types** (`lg`), **Credits**, **My** (personal).

The filter panel is the studio library's, over `publisherFilterDefs(auth)`,
open on the same default, with the same Clear all and Reset, in the order
Entry type, Kind, Country, then in the advanced section Content rating,
Relation, My Rating. **Kind** — 遊戲發行商 (game), 台灣出版社 (manga, book),
台灣代理商 (anime, anime movie) and 其他 (every other type; comic, today).
It reads the same `media_types` **or** `scopes` as Entry type, a publisher
covering several kinds matches each of them, and it starts empty. The kinds
follow the backend's publisher credit labels and live in `PUBLISHER_KINDS`
(`lib/entityFilters.js`). **Entry type**
offers the six publisher types — anime, anime movie, manga, book, comic,
game — and No entries, with no Restricted parent (no publisher type is
gated), and matches `media_types` **or** `scopes`: a publisher offered on
manga but not yet credited on one is still found under Manga. No entries
still means no visible credits, whatever the scopes. **Content rating**,
**Relation** and **My Rating** are the studio library's. **Country** is simpler than the studio one, because a
publisher names one country: every country on record, the one the most
publishers name first (`valuesByCount`, ties by name), plus Not set last
when a publisher has none.

Each `PublisherCard` (`components/cards/StaffCard.jsx`, beside `StudioCard`)
shows the logo — `display_logo_file`, as on `StudioCard` — with the `my_rating` stamp in its corner (none when unrated),
the display name and the credit count, and links to `/publisher/:publicId`.

### PersonLibrary — `/library/person`

Behaviour: [P4](../business-logic/P4-reading-pages.md#entity-libraries-studio-publisher-person-character).

File `pages/library/PersonLibrary.jsx`. Same shape and the same reasoning as
`StudioLibrary` — a person is a public **entity**, not a media type, so it sits
outside `LIBRARY_CONFIGS` with its route declared before `/library/:type`.

Raw `fetch` of `/api/person/` alone: the response carries `display_name`,
`credit_count`, `display_photo_file`, `media_types`, `my_rating`, `gender`,
`content_rating` and the `roles` each person holds, which is what lets every filter run
client-side — one request serves every filter, where a per-filter request
would refetch on each click. Search runs over all four name columns
(`PERSON_NAME_FIELDS`), not just the displayed one. Sort
`name (default) | credit_count | my_rating`, the last as on the studio
library.

**List view**, `personColumns()`: **Person** (thumbnail and name), **Type**
(a chip per person type held, in Chinese - `personTypeLabel`, below),
**Gender** (`md`), **Entry types** (`lg`), **Credits**, **My** (personal).

The **Filters** button opens a `FilterPanel` over `personFilterDefs(auth)`
from `lib/entityFilters.js`, open when the page loads and on the studio
library's default (no entry type ticked, which leaves out only the people
credited on restricted types alone), with the same **Clear all** and **Reset**; OR within a group,
AND across groups:

- **Entry type** — every non-gated media type, **No entries**, then a
  **Restricted** parent chip over h-comic, hentai and h-game, matched against
  `media_types` (the types of the entries the viewer can see the person
  credited or cast on). A gated child the session cannot see is left out,
  and the parent with it once none is left.
- **Type** — the `PERSON_SUB_TABS` roles, matched against `roles`, each
  named in Chinese by `personTypeLabel` (`components/forms/PersonSubTabBar.jsx`,
  `PERSON_TYPE_LABELS_ZH`): 導演 director, 製片 producer, 作曲 composer, 作家
  author, 畫家 illustrator, 聲優 seiyuu, and Club and Cosplayer, which have no
  Chinese name;
  the Club chip only for a session that can see h-comic. The admin sub-tabs
  keep their English labels.
- **Gender** — `PERSON_GENDERS` (男, 女) plus Not set (null).
- **Content rating** (advanced) — the studio library's: the ratings the
  active access mode can be served, not drawn in safe and normal.
- **My Rating** (advanced) — `MY_RATINGS` plus Unrated (null); only for a
  holder of `self.list`, as on the studio library.

Each `PersonCard` (`components/cards/StaffCard.jsx`, shared with `/search`)
shows `display_photo_file` — the photo, or the server-resolved fallback
cover — with the `my_rating` stamp in its corner (none when unrated), the
display name and credit count, and links to `/person/:publicId`.

A seiyuu is a person like any other: there is no separate seiyuu library,
the Type group's **聲優** chip lists them, and `/library/seiyuu` redirects
here. A person holding the `seiyuu` role but never yet cast is listed by
default, under No entries: `person_role` exists precisely so a seiyuu can
show up before their first casting, and hiding them here would defeat that.

### CharacterLibrary — `/library/character`

Behaviour: [P4](../business-logic/P4-reading-pages.md#entity-libraries-studio-publisher-person-character).

File `pages/library/CharacterLibrary.jsx`. Same shape as `PersonLibrary` and
`StudioLibrary` — a character is a public **entity**, not a media type, so it
sits outside `LIBRARY_CONFIGS` with its route declared before `/library/:type`.

Raw `fetch` of `/api/character/` alone (server-side `?name=` search is what
the cast editor's combobox uses instead; this page searches client-side over
all four name columns). Sort `name (default) | casting_count` ("Appearances")
`| my_rating`, the last as on the studio library.

**List view**, `characterColumns()`, one row per card: **Character**
(thumbnail and name), **Card** (`md`, Character, or a dashed Identity chip
over its character's name), **Role** (`md`), **Gender** (`lg`), **Entry
types** (`lg`), **Appearances** (`casting_count`), **My** (personal; "-" on
an identity card, which carries no rating of its own). A row opens the
character's page, or the identity's.

**Cards.** The list is flattened by `characterCards` (`lib/characterCards.js`)
into one card per character and one per identity in the response's nested
`identities`, each identity emitted right after its character (the library's
sort then decides the order shown); the count line counts cards. An identity card
is drawn as one: a **dashed** border and a dashed divider between cover and
footer, where a character's card is solid. Neither card has a type spine.
Its cover is the identity's own
`display_photo_file`, with nothing laid over it (no rating stamp); its footer
is the identity's display name, then its character's face (an 18px circle,
`character_photo_file` / `character_photo_focus`) beside the character's name,
then a dashed **Identity** chip — no casting count. It links to the identity's
own page, `/identity/<public_id>/<slug>`: the card's `public_id` is the
identity's, with the character's beside it as `character_public_id`. It sorts by its **own**
name, and filters by the identity's resolved gender (`display_gender`) but the
**character's** tags, rating, role and entry types - it is the same character.
Search matches every card of a character on the names of the character and of
all its identities, so "Conan" finds the Shinichi card too.

The **Filters** button opens a `FilterPanel` over
`characterFilterDefs(auth)` (`lib/entityFilters.js`): **Entry type** — anime,
anime movie, manga, book, game, No entries, then a **Restricted** parent chip
over h-comic and hentai (not h-game: nobody is cast on an h-game) — then
**Role** — Main, Core, Important Supporting, Supporting, Other, plus Not set
for null, matched against the character's own `role` field and never against
the roles its castings carry — then **Gender**; and in the advanced section
**Card** (Characters, Identities: tick one to show only that kind; empty
shows both), **Identities** (Has identities, No identities: an identity card
always counts as having them), **My Rating** (only for a holder of
`self.list`), **Appearance** and **Trait** —
the last two `set-dynamic` groups over the values the loaded characters
hold, the one the most characters carry first (`valuesByCount`, ties by
name), plus Not set last when a character's list is empty; a character
matches when it holds any ticked value, with the same OR/AND rule. The panel is open when
the page loads, on the shared default, with the same Clear all and Reset.

Each character `CharacterCard` shows `display_photo_file` — the photo, or the
server-resolved fallback — with the `my_rating` stamp in its corner (none
when unrated), the display name and casting count, and links to
`/character/:publicId`.

### Entity detail pages: what the five share

Behaviour: [P4](../business-logic/P4-reading-pages.md#character-person-studio-publisher-pages).

The person, character, identity, publisher and studio pages are hand-built
beside the media detail pages, and share these parts:

- **The heading** (`components/info/EntityHeading.jsx`): one mono line with
  the kind (**Person**, **Studio**, …) and, beside it, the count — "N
  credited entries" on a person, studio and publisher, "N appearances" on a
  character and an identity — then the display name in the display face.
  No link buttons sit beside the name.
- **The links card** (`components/info/EntityLinksCard.jsx`), in the left
  column directly under My rating (under the photo where there is no rating
  select): a **Links** slip built like the Sources card's link rows — the
  site's icon (`lib/sourceIcons.js`) and name, an external-link mark at the
  right, opening in a new tab. A site with no bundled icon (Instagram, pixiv,
  Website) keeps the empty icon slot so the names line up. Each entity type's
  list is `ENTITY_LINKS`, in one order everywhere: the reference sites first,
  **IMDb above MyAnimeList**, then **AniList**, then the entity's own pages
  (**Twitter**, **Instagram**, **pixiv**, **Website**). A field left blank
  gets no row, and with none set the card is left out. Every link is shown to
  every viewer of the page.

  | Page | Links |
  | --- | --- |
  | Person | IMDb, MyAnimeList, AniList, Twitter, Instagram, pixiv |
  | Studio | MyAnimeList, AniList, Website |
  | Publisher | Website |
  | Character, Identity | MyAnimeList, AniList (an identity's are its character's) |

- **Notes** (`NotesTemplate`, owner type the entity's): the 備註 Remark list
  and 個人筆記 Personal Notes in the Notes card, then 資源 Resources as a card
  of its own - the three sections an entity owns - read and written as on any
  notes page ([systems/notes.md](../systems/notes.md)); a guest sees no
  personal section.
- **The admin controls** (`components/info/EntityProfileControls.jsx`): the
  dashed admin strip with **Edit** to `/modify?id=<system_id>&type=<kind>`,
  and **Autofill & update** where the entity has something to fetch from. The
  rating select is the viewer's own and drawn for a holder of `self.list`, not
  by `isAdmin`: it sends `PUT /api/me/ratings/<kind>/{system_id}`
  `{my_rating}` on change (Unrated sends null) and folds the answer into the
  page's state (`useMyRatingSaver`).
- **The credit sort** (person, studio, publisher): one **Sort** control
  (`components/layout/SortControl.jsx`, through `hooks/useCreditSort.js` and
  `lib/creditSorts.js`) above the credit groups orders every group alike.
  **Release date** is the default, newest first; the direction button turns
  it old to new. **My rating** (best first, for a holder of `self.list`) and
  **Public rating** (highest first: MAL's score, or Metacritic's on a game
  and an h-game) follow. An entry with no value for the chosen sort goes last
  in either direction, and a tie falls back to the release date, newest
  first.

### Person — `/person/:publicId`

File `pages/detail/Person.jsx`. The public profile for one person, built the
same way as the studio page below: two raw fetches — `GET /api/person/{id}`
by the URL's public id, then `.../entries` by the `system_id` it returns —
where the profile call failing is the page's 404 while the entries call
failing is not.

Layout: breadcrumb → (admin) the admin strip with **Edit** and — for a person
with a MAL link or an IMDb link, whatever their role — **Autofill & update**,
`POST /api/person/{system_id}/autofill` (`AdminToolbar`'s `onAutofilled`): it
reads **Autofilling…** while it runs, fills only the blank columns from MAL
and then from TMDB and takes the page's state from the response, toasting
**Autofill completed** in green - or, when a source failed, "Autofill ran,
but: <reasons>" in yellow from the response's `autofill_warnings`
(`runEntityAutofill`, `lib/enrich.js`); a 422 or any other failure toasts the
server's `detail` in red →
left column with the photo (`display_photo_file`: the photo, else the
server-resolved fallback cover, else `FALLBACK_SVG`) and rating stamp, (holder
of `self.list`) a **My rating** select, and the **Links** card → right column
with the heading, a "Profile" `InfoCard`, the **Notes** block, **Club
membership**, **Works**, then the credit sort and one section per group.

The **Profile** card leads with the person's names, two to a row: Chinese
beside English, then Japanese beside Alternative. Only a name that is set is
drawn (`namingRows`, the same list the Naming card draws elsewhere), so a
pair with one name set is a one-field row and a pair with neither is no row.
Then one row of gender, the types they are offered under, by their Chinese
labels (`personTypeLabel`: 導演, 作曲, …, as the person library's Type filter
names them), and the **Content rating** (`contentRatingLabel`: Normal,
Borderline (15+), Unrestricted (18+); drawn always, Normal when the record
carries none). Last comes **Affiliation**, the studios they belong to as
links, drawn only when the person has one - an unaffiliated person shows no
Affiliation row, not a "—". A person carries no content labels, so the card
has no Label field.

A person may hold several roles, so `/entries` groups by **(media type,
role)**. Each section is titled by its person type in Chinese
(`personTypeLabel`) — 導演, 作家, 聲優 — and a manga the person both wrote and
drew is listed once, in the combined group the endpoint builds, titled by
both types joined: **作家&畫家**. A group the viewer may see no entries of
still renders, with "Nothing you can see here" inside it. Each entry card is
a local `CreditCard`: the cover, the title and, beneath it, the entry's media
type (Anime, Anime Movie, …) — the section is titled by role alone, so the
card says which kind of work it is.

A **seiyuu** group is drawn differently, because what a seiyuu is credited
with is a part, not a work: one `VoicedPartCard` per casting voiced
(`components/info/VoicedPartCard.jsx`), led by the character's picture and
name, with the entry as a small cover-and-title line at its foot. One entry
voiced as two identities is two cards.

**Works** (`components/info/WorkGallery.jsx`, under club membership) is an
author's or illustrator's gallery of works: a slip with a grid of square
thumbnails, each captioned when it has one and linking to the full picture in
a new tab (`GET /api/person/{id}/work-images`, in display order). It is drawn
only when the gallery has something in it, and only for a person whose
visible roles hold `author` or `illustrator`. It is not edited here: an admin
adds, captions, reorders and removes pictures in the person form, under the
photo (**Edit**).

**Club membership** (`components/info/ClubMembership.jsx`, under the Notes) is
drawn only for a session that can see h-comic. A club - a person holding the
`club` role - shows its **Members** in the club's order
(`GET /api/person/{id}/members`); an artist shows the **Clubs** they belong
to (`.../clubs`, ordered by name). For an admin each list has an Edit button:
remove, add from a search, and on the member list drag a member by its grip
(or ArrowUp / ArrowDown on it) to reorder; the order is a draft until Save
PUTs the whole list. The clubs editor is offered on anyone holding an
`h-comic`-scoped role, so it does not appear on every director's page.

### Character — `/character/:publicId`

File `pages/detail/Character.jsx`. The public profile for one character,
hand-built beside `Person.jsx` and `Studio.jsx` rather than reusing a media
detail shape — the header is a profile and the body is the entries this
character is cast in. Two raw fetches, the profile then `.../entries` by the
`system_id` it returns; the character call failing is the page's 404, the
entries call failing is not.

Layout: breadcrumb → (admin) the admin strip with **Edit** and, for a
character with a MAL link, **Autofill & update**
(`POST /api/character/{system_id}/autofill`, as on the person page) → left
column with the photo, (holder of `self.list`) the **My rating** select
(`PUT /api/me/ratings/character/{system_id}`), the **Links** card (MAL,
AniList) and the **Naming** card → right column with the heading and its
appearance count, a "Profile" `InfoCard`, a **First Appearances** card, the
**Notes** block, **Identities**, then the appearances. The photo is
`display_photo_file`: the photo, else a casting photo (the chosen entry's,
then the newest visible), else an entry cover (the same order), else
`FALLBACK_SVG`.

The Profile card shows the character's own **Role** beside Gender — its own
field, not derived from any casting's role — then **Appearance** and
**Trait**, each list as a row of `Chip`s in its stored order (`tagChips`)
("—" when empty, like every unset row). The **First Appearances** `InfoCard`
lists the character's First Mention, First Appearance and First Encounter —
only the ones that are set (`firstsRows`); with none set the card is left
out.

The one structural difference from the person page: `GET
/api/character/{id}/entries` groups **by media type only**, because a
character holds no role the way a person does — see
`app/routers/character.py`'s `get_character_entries`. Each entry in a group
also carries every seiyuu who voiced the character there (`seiyuu`, a list of
`{display_name, system_id, public_id, remark}`), rendered beneath the entry
card as one small link per seiyuu with its remark in brackets - "Name (child)"
(`components/info/CastingCard.jsx`, shared with the identity page) — since
knowing who played the part is the point of looking a character up, unlike a
person's own credits. A group the viewer may see no entries of still renders,
with "Nothing you can see here" inside it, same rule the person and studio
pages follow.

**Identities.** A character with other identities draws an **Identities**
section after the notes: one card per identity
(`components/info/IdentityCard.jsx`) with its
photo (`display_photo_file`), display name, its other non-empty names (the four name columns but the displayed one) and resolved gender, each
card a link to the identity's own page (below); an identity with no
`public_id` in the response renders as plain markup. The appearances list shows one card **per
cast row**, keyed by `casting_id`: an entry the character is cast in under two
identities appears twice, a row with an identity reading "as <identity name>"
under the title, each with that row's own seiyuu. A row with a credited name -
what that entry calls the character - reads "as <credited name>" instead, the
identity's name following it after a "·" when the row names one.

### Identity — `/identity/:publicId`

File `pages/detail/Identity.jsx`, route `/identity/:publicId/:slug?`. The
public page for one of a character's other identities (Edogawa Conan of Kudo
Shinichi), hand-built beside `Character.jsx` and shaped like it: an identity
is its character under another name, so the page shows what the character
page does. The names, photo, gender, firsts, notes and the viewer's rating
are the identity's own; the role, the appearance and trait tags and the links
are the character's. `GET /api/character-identity/{id}` by the URL's public id comes
first, and its failing is the page's 404 ("Identity not found."). Then two
reads run side by side: `.../entries` by the `system_id` it returns, and
`GET /api/character/{character_public_id}`. Neither failing is a 404 — the
page renders from what the identity carries, with no appearances or no
character facts. `useCanonicalPath("identity", …)` puts the slug in the
address bar.

Layout: a breadcrumb **Characters** (`/library/character`) / the character's
name, linking to its page / the identity's name → (admin) the admin strip with
**Edit** to `/modify?id=<system_id>&type=identity` → left column with the
photo (`display_photo_file`, the identity's own photo else the character's
displayed one, as the server resolves it; else `FALLBACK_SVG`), the
identity's own `my_rating` stamp on it, the **My rating** select under it for
a holder of `self.list` (`RatingSelect`, saved through
`PUT /api/me/ratings/identity/{id}`, as on the character page), the character's **Links**
card (MAL, AniList) and a **Naming** card (`NamingCard type="identity"`, each
of the four names that is set) → right column with the heading and its
appearance count, a "Profile" `InfoCard` — **Role**, then **Gender**
(`display_gender`, the character's when the identity sets none), then
**Appearance** and **Trait** (`tagChips`) from the character — with a faint
line under it, "Role, tags and links are <character>'s." Under it a
**First Appearances** `InfoCard` lists the identity's own firsts, only those
set, and is left out when none is; the character's firsts never show here.
Then the identity's own **Notes** (`NotesTemplate ownerType="identity"`, its
Remark list, Personal Notes and Resources - never the character's), then a
**Character** section: the character's own card, labelled **Character** and
linking to its page, then its other identities, labelled **Identity**, this
one left out — all `IdentityCard`s. Then one section per media type the
entries endpoint returned. Nothing is edited in place but the notes and the
viewer's rating: an identity has no `PATCH` route.

The appearance sections are the character page's: `/entries` answers the same shape,
narrowed to the cast rows that name this identity, a group the viewer may see
no entries of renders "Nothing you can see here", and no group at all reads
**No appearances**. The cards are the shared `CastingCard` with
`hideIdentity`, which drops the "as <identity>" line — every row here is this
identity. A row with a credited name still reads "as <credited name>". The nav lights **Character** on this page (`matches` includes
`/identity`).

### Publisher — `/publisher/:publicId`

File `pages/detail/Publisher.jsx`. The public profile for one publisher or
distributor, built as `Studio.jsx` is and behaving identically: two raw
fetches (`GET /api/publisher/{id}`, then `.../entries` by the `system_id` it
returns), the profile call failing being the page's 404 while the entries
call failing is not, a breadcrumb back to `/library/publisher`, the admin
strip with Edit to `/modify?id=<system_id>&type=publisher` and, for a
publisher with an IGDB link, **Autofill & update**
(`POST /api/publisher/{system_id}/autofill`, blank columns only from IGDB's
company record, then the response is the page's state), the left column —
logo and rating stamp, the viewer's own My rating select (`self.list`,
`PUT /api/me/ratings/publisher/{system_id}`), the **Links** card, the
**Related companies** slip (`RelatedRecords type="publisher"`) and the
Naming card — and on the right the heading, the "Profile" card, the **Notes**
block and the credits, drawn as on the studio page.

Two differences from the studio page. The **Profile** card is one row, in
the order **Country**, **Types** (the media types the publisher is offered
on, `scopes`, by their media-type labels), **Active** (`founded –
defunct`, as on the studio page) and **Content rating**, labelled as on the
person page. And the Links card carries **IGDB** and the **Website**:
`PublisherResponse` has no `mal_id` / `mal_link` / `anilist_link`, because
MAL has no record of a games publisher or a TW distributor.

### Studio — `/studio/:publicId`

File `pages/detail/Studio.jsx`. The public profile for one studio, built by
hand beside the media detail pages rather than from their shape: a studio has
no franchise and no tracker, and of the notes only the three an entity owns.

Two raw fetches: `GET /api/studio/{id}` by the URL's public id, then
`GET /api/studio/{id}/entries` by the `system_id` it returns. The studio call
failing is the page's 404 (rendered through `MediaLoadingState`, as the media
pages render theirs); the entries call failing is not, since a profile
without its credits is still worth showing. Autofill and the rating select
take their response as the page's state, so plain `fetch` serves where the
media detail pages need TanStack hooks.

Layout:

1. **Breadcrumb** `/library/studio` → display name.
2. **Admin strip** (admin only) — **Edit** to
   `/modify?id=<system_id>&type=studio`, and **Autofill & update** for a
   studio with a MAL or IGDB link (`POST /api/studio/{system_id}/autofill`,
   as on the person page: MAL, then IGDB, blank columns only, then the
   response is the page's state).
3. **Left column** — logo with the rating stamp (`display_logo_file` /
   `display_logo_focus`, the logo or the server-resolved fallback cover, else
   `logo_file`), (holder of `self.list`) the **My rating** select, the
   **Links** card (MyAnimeList, AniList, IGDB, Website), the **Related companies**
   slip (`RelatedRecords type="studio"`: studios and publishers, each marked
   with its kind) — the place a media entry keeps Related Entries, under its
   Sources — then the **Naming** card (`NamingCard`, each of the four names
   that is set — English, Chinese, Japanese, Alternative — the displayed one
   included).
4. **Right column** — the heading and its credited-entry count, a "Profile"
   `InfoCard` (countries, comma-joined in order; **Active**: `founded –
   defunct`, or `Since founded` while the studio is still working, and no
   invented span when both are empty; **Content rating**, labelled as on the
   person page), the **Notes** block, the **People**
   slip (`AffiliatedPeople`, the people affiliated with the studio; none drawn
   when there are none), then the credits.

**The credits** (`components/info/CompanyCredits.jsx`, shared with the
publisher page): the credit sort, then one section per media type the
entries endpoint returned. Each entry is drawn as its type's library card
without the tracker — `MediaCard` with `variant="credit"`: no progress, no
status button, no platform icons, titled by the payload's `display_name` and
linking to the entry's page. What each type's card shows:

| Type | Cover corner | Meta line |
| --- | --- | --- |
| Anime | airing type | release season (`Spring 2024`, else the date) · MAL score |
| Hentai | — | release date |
| Anime Movie | release type (Cinema, ONA, Other) | release date · MAL score |
| Manga, Book | — | release date · MAL score |
| H-Comic | — | release date |
| Comic | — | release year |
| Game | — | release year · Metacritic score |
| H-Game | — | release year |

The gated types read as their counterparts — Hentai as Anime, H-Comic as
Manga, H-Game as Game — with only what they carry: a hentai has no season
and no airing type, and none of the three has a public rating.

Every card carries the viewer's own rating stamp. A type a studio or
publisher is not credited on today falls back to the library card's meta line,
still without the tracker. Empty `groups` renders "No credited entries" as an
ordinary empty state, not an error: that is exactly what a viewer whose
permissions hide every one of this studio's credits sees.

### Hubs — `/franchise/:id`, `/series/:id`, `/collection/:id`

Behaviour: [P4](../business-logic/P4-reading-pages.md#franchise-series-and-collection-pages).

Files `pages/detail/FranchisePage.jsx`, `SeriesPage.jsx`, `CollectionPage.jsx`
(thin wrappers `Franchise.jsx`, `Series.jsx`, `Collection.jsx`). Chrome comes
from `components/hub/` (`HubShell`, `Crumbs` — whose `action` slot holds the
hub's **Report a problem**, beside the **待補充** badge —, `AdminStrip` — the admin-only
dashed strip, `AdminActions` with no caption, with the **Edit** link
`/modify?id=…` at its left end —, `HeroCover` with
the rating stamp and optional progress rule, cropping the borrowed cover at
its entry's focal point, `Field`, `HubTabs`, `Section` (a slip titled with the
list and its count - no grey description line under the title),
`HubLoading/HubError/HubEmpty/FilterEmpty`).

All three fetch with raw `fetch` in one effect keyed on `system_id` with a
`cancelled` flag; Franchise and Series also `setActiveTab(null)` on id change
so the first available tab is re-picked (Collection keeps "Franchises").

| | FranchisePage | SeriesPage | CollectionPage |
|---|---|---|---|
| Loads | `/api/franchise/{id}`; series, anime, anime-movie, movie, tv-show, cartoon, manga, book, comic, **game** lists `?franchise_id=`, **h-comic**, **hentai** and **h-game** only when `franchise_type` names a type of the restricted family (`H-Comic`, `Hentai` or `H-Game`, `inFranchiseFamily`); `/api/plan-next/?scope=franchise`; parent collection lazily | `/api/series/{id}`; anime, movie, tv-show, cartoon, manga, book, comic `?series_id=`, **game** included (no anime-movie — they have no series), **h-comic** in its own effect, only for a session that can see the type, **h-game** and **hentai** likewise, and only once the parent franchise has loaded and its `franchise_type` names a type of the restricted family; `/api/plan-next/?scope=series&kind=rewatch`; parent franchise | `/api/collection/{id}`; `/api/franchise/?collection_id=`; eight entry lists, covers only — game is not among them |
| Hero badges | `TierBadge` with `franchise_type`, names, my_rating, "{x} Expectation" (these two, here and on the other two hubs, the viewer's own and drawn only for a holder of `self.list`), eyebrow "Franchise · {types} · {n} entries" (no completion percentage), a lineage row with the parent collection link only when there is one and "Series {n}" only when n > 0 (the row is gone when neither), "Plan Next: {type} ({bucket})", "To Redo · {type}" (the rewatch mark is called **To Redo** on the franchise hub only), the cover's completed/total footer | same shape with `series_expectation`, "To Rewatch/Reread/Replay" chips, parent franchise link | eyebrow "Collection", names, my_rating — no franchise count and no expectation chip; the expectation is edited in Personal Status |
| Content labels | the franchise's OWN labels as `ContentLabelChips`, with a note that they hide its series and entries; no row when it carries none | the series' own, noting they hide its entries | the collection's own, noting they hide every franchise, series and entry in it |
| Personal Status controls | Overall Rating and Expectation selects for a holder of `self.list` (`PUT /api/me/ratings/franchise/{id}`); for every holder of `self.list`, **Plan Next** `SizeGroupControls` - a per-type tick that adds or removes the viewer's own mark (`/api/plan-next`), and beside it the effective size group, as text for a member and as the derived/manual size-group select (→ PATCH `size_group_manual`) for an editor - one row per type the franchise's `franchise_type` offers, that it holds entries for, and that `scopesFor("next", type)` allows at franchise scope - the whole field is absent when none qualifies - and the **To Redo** `PlanKindToggles`, likewise the viewer's own | Overall Rating and Expectation (`self.list`, `PUT /api/me/ratings/series/{id}`); the To Rewatch / Reread / Replay `PlanKindToggles scope="series"` for every holder of `self.list`, each the viewer's own mark (no size groups at series level) | Overall Rating and Expectation (`self.list`, `PUT /api/me/ratings/collection/{id}`) |
| Related | **Related franchises** (`RelatedRecords type="franchise"`) under the hero: each related franchise as a link with this franchise's remark; an admin edits the list in place, and every franchise on it offers an **Also related to** tick for each other franchise on it - one tick per pair, shown ticked or unticked on both of its rows alike; all ticked on one added in this edit, and on one already there ticked where the two are related now - so a pair is related or unrelated in the same save (the studio and publisher pages' **Related companies** box does the same). Drawn for a reader only when something is related | **Related series** (`RelatedRecords type="series"`) under the hero, the franchise's box one tier down: related series only, each with this series' remark | none |
| Tabs | "Media" (counted): Anime, Anime Movies, Manga, Book, Comic, Movies, TV Shows, Cartoons, **Game** (sorted by `release_date` ascending) - the last ungated tab - then **H-Comic**, **H-Game** and **Hentai** (each by `series_number`, then release date; the H-Comic, H-Game and Hentai tabs each allowed by any type of the restricted family) — shown when `franchise_type` allows *and* the list is non-empty; "Extras": Characters (only with `view.character`), Order, Relations, Notes. Every media tab's My rating sort is offered only with `self.list` | Media tabs by non-empty list only; same extras, and the Relations tab gives an admin "Edit relations" → `/relations?owner=series:{id}` | "Members" → Franchises (`FranchiseCard`s), sorted `title` (default) \| `my_rating` \| `expectation` through `compareGroups`, the last two only with `self.list`, by the shared `SortControl` with its direction button; extras Order, Relations, Notes |

Plan toggles call `POST /api/plan-next/` `{ media_type, scope, kind, target_id }`
(409 tolerated) and `DELETE /api/plan-next/target?scope=&media_type=&kind=&target_id=`
(404 tolerated). Each "Media" tab shows the number of entries its list holds,
and the hero's entry total and completion bar are taken over every listed
tab: an entry counts as completed when its own type's status field
(`MEDIA_CONFIG[type].statusField` — `watching_status`, `reading_status` or
`playing_status`) holds one of `COMPLETED_STATUSES`. Both pages build the tab
row, the counts and the totals from one list of
`{ label, type, entries, offered }` rows (`lib/mediaTabs.js`,
`buildMediaTabs`), so a tab is never shown without being counted.

**Media tabs.** Both hubs draw every media tab with one
`components/hub/BelongingTab.jsx`, fed by the per-type table in
`lib/hubTabs.js` (sorts, default sort, filters, the franchise-only
group-by-series default; `applyView`, `defaultView`, `isFiltered`) and
`hooks/useHubTabViews.js`, which keeps each tab's view at page level so a
tab's filters survive switching away and back. Cards are
`MediaCard`, the same card the libraries draw. The strip opens with the
shared `SortControl` - the "Sort" caption, the select (Title, Release date,
My rating, MAL rating, …, `hubSortOptions`) and the direction button, the
direction kept in the tab's view beside the sort (`reversed`). Every sort
falls back to the type's title order, the dates and the title run low to
high and every score high to low until reversed, and My rating is offered
only with `self.list`. Each strip ends with "Clear all", which resets that
tab's filters (not its sort or grouping).

Every tab but Game and H-Game has a **Completed** All / Yes / No control
(`components/hub/TriStateFilter.jsx`, default All; Yes is a status in
`COMPLETED_STATUSES`) in place of status pills. Per type:

| Tab | Sorts (default first) | Filters besides Completed | Card (here and in the library) |
|---|---|---|---|
| Anime | release date, title, my rating, MAL | airing type (TV, Movie, ONA, OVA, Special) | no type-specific layout |
| Hentai | release date, title, my rating | none (no `airing_type` column) | no type-specific layout |
| Anime Movie | release date, title, my rating, MAL | none | JP date first, MAL score to its right, runtime (`length_min`) below; no cover stamp |
| Movie | release date, title, my rating, IMDb | none | TW date first, IMDb score to its right, runtime below; no cover stamp |
| Manga | release date, title, my rating, MAL, end date | serialization, region | no region tag on the cover |
| H-Comic | release date, title, my rating | none | no region tag on the cover |
| Book | title, my rating, MAL, release date, end date | **小說** All / Yes / No (Yes = `type` 輕小說, 小說 or 網路小說; No = anything else, untyped included) | type (`type`) top-left on the cover, opposite the rating stamp; no serialization status and no region tag; the version chip, the year range and the MAL score below the title |
| Comic | franchise hub: release date, title, my rating; series hub: title, my rating, release date, end date | franchise hub: comic type, era; series hub: serialization | comic type top-left on the cover, the rating stamp, the EN name, the release year alone at the meta line's left, then the tracker - nothing else (no CN name, volume label, era, events or platform icons) |
| TV Show | release date, title, my rating, IMDb | none | region top-left, IMDb right of the release date as the show's rating with the season's episode average in brackets ("9.5 (avg 9.4)"; the entry's own score alone when there is no show rating), no airing status |
| Cartoon | release date, title, my rating, IMDb | airing type | IMDb right of the release date, as on a TV show |
| Game | release date, title, my rating, Metacritic, Metacritic user, hours played | completion level — Main Story, Main + Extras, Completionist, Post-game, Not completed (`completion_level` empty) — **instead of** Completed; game type chips from the types the list holds, in vocabulary order | game type top-left on the cover, release date above the play-hours row, Metacritic and Metacritic user stacked on the right |
| H-Game | release date, title, my rating | as Game | game type top-left, release date in place of the play-style line; no Metacritic (no such columns) |

Extras render `HubCharacters` (below), `OrderSection` (see below),
`RelationGraph readOnly scopeType=… scopeId=…`, and `{Tier}Notes`, where the
group's 備註 remarks are written and read like every other list section.

**Characters tab.** `components/hub/HubCharacters.jsx` lists the characters
cast on the tier's entries - characters, not the cast: each character once,
however many entries it is cast on, with its own picture and overall `role`,
plus one dashed card for each of its identities cast on those entries. It asks
`GET /api/character/?franchise_id=` (or `?series_id=`), which counts only
castings on entries the viewer may see, and draws `CharacterCard`s grouped by
`characterCardsByRole` (`lib/characterCards.js`): Main, Core, Important Supporting, Supporting,
Other, then No role, each group by name with an identity right after its
character. A strip above the groups filters and sorts: kind chips
**Character** (on by default) and **Identity**, gender chips **男**, **女**
and **其他** (anything but 男 and 女, unset included; an identity is judged by
its displayed gender). Chips are multi-select with no "All" chip — within a
row, all on and all off both mean no restriction. The strip opens with the
shared `SortControl`: **Name** (default), and for a holder of `self.list`
**My rating** (S first, unrated last; an identity carries its character's
rating), applied inside each role group, with the direction button
reversing it there. Group counts follow the filters, an emptied group is hidden, and
"Clear all" turns every chip off. Offered to every viewer holding `view.character`, like the other
extras; an empty tier says so. Without the key the tab is not in the row and
`HubCharacters` never mounts, so `/api/character/` — which would answer 401 —
is not asked.

**Hero cover resolution.** Both hubs build their combined entry list from every
list the page loaded and hand it to `getFranchiseCover` / `getSeriesCover`.
A group whose `cover_entry_id` points at a type left out of the list falls
back to the placeholder in silence.

### Detail pages — `/{type}/:publicId`

Behaviour: [P4](../business-logic/P4-reading-pages.md#media-entry-page).

Files `pages/detail/Anime.jsx`, `AnimeMovie.jsx`, `Movie.jsx`, `TV.jsx`,
`Cartoon.jsx`, `Manga.jsx`, `Book.jsx`, `Comic.jsx`, `Game.jsx`, `HComic.jsx`,
`HGame.jsx`, `Hentai.jsx`.

**Tab title and contents.** The tab reads the entry's displayed title - the
`<h1>`'s - through `usePageTitle`, and the type's name ("Anime") while it
loads or when it fails. The page sits in `DetailContents`, which draws a
sticky **Contents** column on the right on `xl:` screens and, below `xl`, a
**Sections** bar of chips at the top of the page, pinned under the nav. Its
rows are the main-column sections this viewer was actually shown,
in page order - Orders, My tracker (or the type's own tracker block),
Naming, Information, Genres, Production, Cast and each type's further
sections - then the note cards: Notes, each group card (攻略 Guides, never
its Beginner and Controls) and each standalone section. The header and the
left column are not listed. See
[components.md](components.md#in-page-table-of-contents).

**Common skeleton.** Data: `useMediaItem(type, id)` mirrored into local
state, `useMediaList("franchise", LIST_OPTIONS)`, `useMediaList("series")`
(not AnimeMovie), and `useMediaCacheUpdate(type, id)` for
`setMediaItem / fetchMediaItem / invalidateMedia`. Two kinds of write, by
whose value it is:

- **The viewer's own** - status, my rating, progress counters, Paused at
  (`time_fin`), usefulness, Book's `progress_display`, the pin (`is_pinged`)
  and the plan flags
  (`watch_next` / `to_rewatch` and each type's spelling) - go through
  `saveOwn(fields, msg)` from `hooks/useOwnTrackerSave.js`, which calls
  `useStatusToggle(type)`: plan flags to `PUT /api/me/plan-flags/{id}`, every
  other key to `PUT /api/me/list/{id}`. It is a no-op without `self.list`
  (`useViewScope().ownData`), merges optimistically, then replaces the held
  entry with the answer - the entry with the saved row folded in - and calls
  `setMediaItem`. `/api/me/list` keeps the tracker's rule that reaching the
  total finishes the row, so the toast is `progressToast`'s: "Marked as
  Completed!" when the answered status became Completed. On failure, toast
  "Update failed" and refetch. Quick steps are sent one at a time, in click
  order, and only the last one's answer (or failure) is applied, so the count
  never falls back while a later step is in flight.
- **The work's** - an editor's (`isAdmin`) - go through the catalogue PATCH
  `endpoints.resource(type).patch(id)`: the release step (below), Game's and
  H-Game's completion axes and Book's units editor (those three pages keep a
  local `performPatch` for them), with the same optimistic merge, replace and
  failure handling.

Top to bottom:

1. **Breadcrumb** `/library/{type}` → title, with **Report a problem** at
   the row's right-hand end for a `self.requests` holder (see MyRequests),
   and before it the **待補充** badge for a `manage.requests` holder - red
   with its note while the entry is marked Needs Work, dashed **+ 待補充**
   while it is not - which opens the mark-and-note control
   ([admin-pages.md](admin-pages.md#needs-work-needsworkjsx)).
2. **Admin actions** (`isAdmin`), the dashed strip
   `components/layout/AdminActions.jsx` draws, with no caption. It has two
   groups: at the left end the editing actions, **Edit** then **Autofill &
   update**, both the plain default `Button` - Autofill is not a primary
   action; at the right end the status steps, the release button then
   **Mark completed**, which is always last. On a narrow screen the right
   group wraps to a line of its own and stays right-aligned. Every page
   passes its own buttons and handlers; the strip owns only the layout.
   **Edit** → `/modify?id={id}`; **Autofill & update** runs the type's
   single-entry fill; **Mark completed** → `POST {apiEndpoint}/{id}/complete`
   then refetch. It is `components/tracker/MarkCompletedButton.jsx`, and it
   is absent while the viewer's status on the entry - the type's
   `MEDIA_CONFIG[type].statusField` - is already a completed one
   (`isCompleted` in `lib/mediaTabs.js`: Completed or Completed (解說)).
   The game page also leaves it out for a game with no finish line
   (`hasNoEnd` in `pages/detail/Game.jsx`): playing status Play Anytime,
   or release status Ongoing.
   The **release button** (`components/tracker/MarkReleaseButton.jsx`, rules
   in `lib/releaseAction.js`) moves the entry one step along its release
   axis, and is absent when there is no next step. It is the one control
   that edits the work and the viewer's row together, so `saveRelease` (from
   `useOwnTrackerSave`) splits it: the release fields go to the catalogue
   PATCH and `RELEASE_PERSONAL_FIELDS` - the Watch When Airs → Active
   Watching move on **Mark airing**, and anime's **My watch day** in the
   dialog - to `PUT /api/me/list/{id}`, in one `useStatusToggle` mutation.
   The page passes `canTrack={ownData}`; without `self.list` the step moves
   no status and the dialog does not ask for My watch day:

   Which step each type shows, the details dialog and which status each
   step moves: [P4](../business-logic/P4-reading-pages.md#entry-detail-page-release-status-button).
   The steps per type are `lib/releaseAction.js`. The release step (not the
   finishing one) first opens `ReleaseDetailsModal` for the details still
   missing - the type's release-date columns (`RELEASE_PRIORITY` in
   `releaseDate.js`), plus on a non-movie Anime `broadcast_day`,
   `broadcast_time` and `my_watch_day` - and with nothing missing writes at
   once.

   **A film's release.** Movie and Anime Movie show **Release Status**
   (`Not Released` / `Released` / `Canceled`) where the airing types show
   Airing Status, in the Information card, and their
   status picker offers **Watch When Released** where the airing types offer
   Watch When Airs. Anime Movie also shows **Release Type** (Cinema / ONA / Other), directly below Watch Status.
   An ONA has one release date: its Information card shows one **Release
   Date** row (`release_date_jp`, falling back to `release_date_tw`) in
   place of the JP and TW rows, and the release dialog asks for that one
   date. Movie's `original_source` tags are labelled **Exclusive Source**.
   **Autofill & update** → `POST /api/data-control/replace/{type}/{id}`
   (`runAutofill`, `lib/enrich.js`), reading **Autofilling…** while it runs.
   A green toast on success; when a source failed or warned, the entry is
   still saved with what the others wrote and the server's "<name> saved,
   but: <reasons>" shows as a yellow toast; a 404 or 500 is an error toast.
   On Game and H-Game it runs every source (H-Game with DLsite first): IGDB,
   fill-only (release date, credits, tags, cover, the Steam pair when the
   entry has none; the id looked up by the link's slug when only a public
   link is stored), then Steam (SteamDB link, store figures, progress - skipped
   with a yellow "storefront limit reached" warning when the storefront window
   has no room). On Comic it
   is one Comic Vine fetch, fill-only; when the hourly budget is spent it
   sends nothing and answers the yellow warning. No entry save fetches anything:
   the same route is what Add runs after a create and Modify's Save & Replace
   after a save.
3. **Left column**: poster card (my_rating badge, cover, hover progress
   overlay — percent or "{n} ep"), `SourcesCard` (Baha/Netflix/other,
   MAL/AniList/official/Twitter/IMDb links, official source, serialization
   platform), `RelationsSection` (GET
   `/api/media-relation/for-entry?media_type=&entry_id=`, hidden when empty,
   "Related Entries" sorted by relation family; omitted on Comic), and an
   admin-only **System Info** card with the system id.
4. **Right column**: nothing above the title - no eyebrow line; type,
   status and dates are on the Information card and the breadcrumb names
   the type - then the h1 title (cn → en → roman), h2 subtitle, `ContentLabelChips` — the entry's OWN content labels,
   rendered only when it has some, and never its franchise's, which are shown
   on the franchise where they can be changed — franchise/series bar linking
   to the hubs,
   `ScoreBlock` (MAL score, MAL rank, AniList score, AniList rank, AniList
   popularity — every figure labelled with the source it came from, since
   AniList's score is an integer on its own 0–100 scale and MAL's is 0–10)
   on Anime,
   AnimeMovie, Manga, Book (Movie has an inline IMDb block; TV/Cartoon/Comic
   none), then — directly under the header, on all twelve entry types —
   `FollowedOrderPanel` (the viewer's followed orders that step
   through this entry: order, group, step N / total and the follow's
   importance, then the direct next step and, under "Coming up", the next
   Recommended and/or Essential steps, each with a skip toggle; a next step
   not released yet carries a **Not released** chip, followed by the next
   released step or "No released entry ahead." - see
   [../systems/orders.md](../systems/orders.md#what-is-next);
   nothing when none does, or for a viewer without `self.list`; its eyebrow
   reads "Following order" on every type), the tracker,
   `NamingCard`, `InfoCard "Information"`, on Manga, Book, Movie, TV and
   Cartoon a **Genres** card (`GenresCard`: Genre (Main), Genre (Sub) and
   Label in a card of their own, directly after Information and not
   repeated inside it, left out when none of the three is set), `InfoCard
   "Production"` — whose Studio row on Anime and AnimeMovie is built by
   `studioValue()` (`components/info/StudioLinks.jsx`): one link to
   `/studio/{system_id}` per entry in `studio_refs` (plain text, not a link,
   for a viewer without `view.studio` — every entity name on an open page
   follows that rule for its own kind's key, through `useEntityHref`), falling back to the plain
   comma-joined `studio` string when there are none, which is what a viewer
   without the Credits permission and an entry whose studio never resolved to
   a row both get — and beside it, on **all six** types that credit a publisher
   (Anime, AnimeMovie, Manga, Book, Comic, Game), `publisherValue()`: the same
   rule over `publisher_refs` with the route swapped to `/publisher`, under a
   heading `publisherLabel(entry, fallback)` reads off `publisher_refs[0].label`
   — the backend's `credit_label("publisher", media_type)`, so no page
   hard-codes 台灣代理商 or 發行商 and the fallback literal only shows on an
   entry with no publisher credited yet — a **Cast** slip (Anime, AnimeMovie, Manga, Book; GET
   `/api/casting/{media_type}/{entry_id}` via `useCasting`), drawn by the
   shared `components/info/CastSection.jsx` and rendered only when the entry
   has a cast. Rows are sorted by role in `CHARACTER_ROLES` order — Main,
   Core, Important Supporting, Supporting, Other, then no role (`castRoleRank`) — then by
   `position` (`sortCast`, `lib/castOrder.js`), and each shows a small
   cover-or-portrait thumbnail, a role chip, a link to the character (the
   name as plain text for a viewer without `view.character`, as is the
   identity name, and the seiyuu names below without `view.person`), and — on the voiced types (anime, anime movie, hentai, game)
   — "voiced by" and every seiyuu of the casting as a link to their person
   page, separated by "·", each followed by its voice remark in brackets
   ("voiced by A · B (child)"). The slip starts collapsed to the Main
   characters; **Show core cast (+N)** widens it to Main and Core and
   **Show main cast only** narrows it back; **Show full cast (N)** opens a
   dialog listing every row, every role. With no Main character the collapsed
   view starts at Core, and a cast with no Main or Core character is shown
   whole with no tier controls. A row cast as one of the character's other
   identities is drawn as one — a dashed frame on its thumbnail and a dashed
   **Identity** chip after the role chip — and reads "<identity> identity of
   <character>", the identity linking to its page and the character to its
   own. A row with a credited name — what this entry calls the character —
   shows it as the linked name, with the identity's (else the character's)
   own name in small faint text beneath it. It is **hidden by
   default** when its character also has a main row in the cast: **Show
   identities (N)** brings those back and **Hide identities** folds them
   again, one toggle shared by the slip and the full-cast dialog, not
   persisted. An identity row whose character has no main row is how that
   character appears at all, so it is always shown and never counted in N.
   The tiers and their counts are worked out over the rows the toggle leaves
   visible. Then `{Type}Notes` →
   `pages/notes/NotesTemplate.jsx` — except Game, which composes
   `NotesProvider` / `NotesGroup` / `NotesBlocks` itself (see **Notes** below).

**Tracker**: every tracker slip is the viewer's own list row, so it is drawn
for a holder of `self.list` (`useViewScope().ownData`, passed as `canTrack`)
and not at all for anyone else - an editor without `self.list` included -
and every control in it is enabled and saves through `saveOwn`, never the
catalogue PATCH. `MyTrackerCard` (`components/tracker/MyTrackerCard.jsx`:
progress stepper with cumulative counts, status select, rating select,
an optional **Paused at** text input (`time_fin`, `PausedAtInput`), an
optional **Pinged** checkbox (`is_pinged`, drawn when the page passes
`onPingedChange` - all seven of its ordinary-type pages do), optional
Watch/Read Next and To Rewatch/Reread checkboxes) on Anime, TV and Cartoon
(`watch_next` + `to_rewatch`), AnimeMovie and Movie (no stepper,
`watch_next` + `to_rewatch`, Paused at placeholder `1:10:00`) - those five
pass `onTimeFinChange` - Comic (`issue_fin`, `reading_status`, `to_reread`),
Game and H-Game (`playing_status`, `play_next`, `to_replay`). Game and H-Game pass **no**
`onEpChange`, which is what drops the stepper: a game has no unit to count
off, and playtime lives in its own Progress slip instead. Both pass
`watchNextGroup`: while the entry is queued to play next, a **Platform
group** select after the Play Next toggle (`PlanPlatformGroupField`) files
the viewer's own plan row under PC, Console, Handheld Console or Switch, the
same picker the Plan page's card carries. The viewer's copies are not on the
card: they are edited in the page's Copies slip (`GameCopiesSection`, below).
Game also renders `components/tracker/GameCompletionBlock` directly below the
tracker: `completion_level` plus the three completion axes as four selects -
`all_endings` and `all_collected` over `GAME_COMPLETION_FLAGS`,
`all_achievements` over its own `GAME_ACHIEVEMENT_FLAGS` (Fully before Yes) -
each patching the one field it changed and sending `null` rather than `""`
for the unset option. The axes are columns on the game, so they are an
editor's: a select for `isAdmin`, written through the catalogue PATCH, and a
read-only `Chip` for any other signed-in viewer; nothing at all for a
logged-out visitor.
Manga uses a local `MangaTrackerBlock` (`ch_fin`, `vol_fin`, `vol_fin_page`,
`is_pinged`, `read_next`, `to_reread`); Book uses `components/tracker/BookTrackerBlock`
(`ch_fin/vol_fin/arc_fin` by `progress_display`, and the Pinged checkbox); H-Comic and Hentai use the
local blocks described below. All take `canTrack` and draw nothing without
it. **Mark completed** stays in the admin actions: `POST /{id}/complete`
asks `manage.catalog` and also writes the work's airing status. A list
holder who is not an editor finishes an entry by choosing Completed in the
status select, which goes through `/api/me/list`.

**Per-type differences**

| Page | Information card | Production card | Extras |
|---|---|---|---|
| Anime | in rows: 本傳/外傳, Airing Type, Season Part, and Remake (`Yes`) for a remake alone (not a remake says nothing); Airing Status, Total Episodes (with cumulative), Runtime (min); Release Season, Release Date JP/TW. Season Part carries a special's episode after it - `Season 2 第13集` from `season_part` and `ep_special`, `第13集` alone when there is no season part - and there is no Special Episodes row | Studio, 台灣代理商 (linked `publisher_refs`), Director, Producer, Music | **Genres** card (`GenresCard`) below Information; remark lives only in Notes; the Sources card leads with the exclusive source's row, "Netflix (Exclusive)" |
| AnimeMovie | in rows: Release Status, Release Type, Runtime; Release Date (an ONA) or Release Date JP/TW | Studio, 台灣代理商 (linked), Director | **Genres** card (`GenresCard`) below Information; no series query; the Sources card leads with the exclusive source's row, "Netflix (Exclusive)" |
| Movie | 本傳/外傳 and Movie Type; Director and Runtime; Release Status, Release Date TW and USA - three rows | — | **Genres** card (`GenresCard`); inline IMDb score block |
| TV | in rows: Region, 本傳 / 外傳 and Season (Season only when set); Airing Type, Airing Status, Release Date; Total Ep, Runtime (min) | — | **Genres** card (`GenresCard`); IMDb block with this season's rating, and the whole show's beside it when there is one |
| Cartoon | in rows: 本傳 / 外傳, Airing Type and Season (Season only when set); Airing Status, Release Date; Total Ep, Runtime Per Ep (min) | — | **Genres** card (`GenresCard`); IMDb block as TV's |
| Manga | in rows: Region, 本傳/外傳; Serialization Status, Release Date and End Date (End Date only when set); Next Volume (JP) and (TW), each only when set and the row only when either is; Volume Total, Chapter Total | 作者 or 原作/作畫, 台灣出版社 (linked), Anime Studio (card shown only when any value) | **Genres** card (`GenresCard`), below Production |
| Book | in rows: Region, Type, 本傳 / 外傳, Version (only when set); Serialization Status, Release Date JP (only when set), Release Date TW, End Date; Total Volumes (JP/KR), Vol Total (TW), Arc Total, Chapter Total, each only when set and the row only when any is | in rows: Author, Illustrator (only when set); 台灣出版社 (linked), Anime Studio - the card drawn when any of them is set | **Genres** card (`GenresCard`), below Production; **Units** card (`BookUnitsEditor` over the `units` relationship — volume/arc/story/chapter rows with a key, CN/EN name and, on an arc, a chapter count; a `manage.catalog` holder gets the editor with drag-to-reorder/add/remove and a Save → PATCH carrying each unit's own fields only (`bookUnitPayload`), everyone else a plain list keyed by each row's server-computed `display_key`. For a holder of `self.list` each row of that list carries the viewer's own rating select (`MY_RATINGS`, saved on change) and remark field (saved on blur), both through `useSaveMyBookUnit` → `PUT /api/me/book-units/{unit_id}`; an account holding both keys gets the editor and, under it, that list headed **My ratings**. The admin holds no `self.list` and gets no such control. Hidden entirely for a viewer when the book has no units) |
| Comic | in rows: 出版商 (linked), Type, Continuity, Era; Serialization Status, Release Year, Volume Label, Issue Total | — (no Production card) | cards in the order Information, **Events** (red pills), **Genres** (`GenresCard`); no `RelationsSection`, no `ScoreBlock` |
| Game | Type, Main / Remake (`is_main`), Base Game (a link to `/game/{base_game_id}`, only when set), Platform, Mode, Combat Mode (Exclusive Source is on the Sources card, in a section above Where to Play) — only what the game *is*; the rest sits in cards of its own, below | **Production & Release**: Developer (`studioValue`), 發行商 (`publisherValue`, labelled by `publisherLabel` rather than a bare literal), Director, Composer, Release Status, Release Date, Current Patch — always shown, with a dash for an empty field | **Genres** card (Genre, Theme and Label, a row each — the same `Label` vocabulary anime shows); **Reception** card (Metacritic / Metacritic User, each carrying its own denominator — `96 / 100`, `8.6 / 10` — via the exported `outOf` helper, a missing score showing the card's dash rather than a zero; the public verdict, not mine, which is the stamp on the cover); **Time to Beat** card (`TimeToBeatCard`, after Reception: Main, Main + Extra and Completionist from `hltb_main`, `hltb_main_extra` and `hltb_completionist`, HowLongToBeat's time-to-beat in hours, formatted by `hours` in `lib/gameHours.js` - only the recorded figures get a field, and with none recorded the card is left out); **Library** card (Ownership, server-derived; Copies, a count; Steam Progress Sync (only when set) — whether Steam may write this entry's progress, a fact about the source rather than an answer about a playthrough, so it sits with the copies while playing status and the four completion axes stay editable in the tracker and Completion blocks); **Progress** slip (`GameProgress`: playtime against `progressEstimate` - `hltb_main_extra`, or `hltb_main` when only that is recorded - achievements gated on `achievements_total` — nothing renders when neither figure exists, since "0 h / ? h" reads as "played none of it" rather than "never measured"); the **分歧 Choices** card (`ChoiceGraphCard`: a still preview of the game's choice graph and **View all**, see below); **Prices** card (MSRP in USD / JPY / TWD); **Copies** slip (`GameCopiesSection`: one row per `game_copy` — storefront and ownership as chips, then format, acquisition, price with the copy's own currency via `copyPrice`, acquired date, the sale as `sold EUR 7.50` (`copySale`), the copy's hours played as `12.5 h`, and remark — sorted by `position`. A viewer who can track (`ownData`, the condition the My tracker card uses) gets an **Edit** button in the slip's header, the same placement as the Related boxes' Edit: it swaps the rows for `MyCopiesEditor` (`components/tracker/MyCopiesEditor.jsx`) - the Add / Modify form's `GameCopiesEditor` over a draft of the viewer's copies - with **Save** and **Cancel**. Save sends the whole list to `PUT /api/me/copies/{media_id}` (`useSaveMyGameCopies`), toasts "Copies saved" and returns to the rows; a refusal - a value off its list, a malformed acquired date - is shown under the editor with the draft kept; Cancel drops the draft. A save invalidates the type's `media-item` and `media-list` queries, so the rows and the Library card's Ownership and Copies follow. With no copies the slip is drawn only for a viewer who can track, reading "No copies." beside Edit so a first copy can be added; for anyone else it is left out. An editor also edits the copies in the Add/Modify tab); a cover-side `ProgressRule` on `hours_played` over the same `progressEstimate`; `SourcesCard` with `igdbLink` (under "Where to Look Up") and `steamLink` (under "Where to Play", since a Steam store page is a storefront rather than a reference database), and the game's `guide` rows under "Guides and Notes", after Where to Look Up; the **Cast** slip (`CastSection`, the AniManga pages' own, from `useCasting("game", id)`), drawn just above the 圖鑑&名詞 Compendium card through `NotesBlocks`' `beforeGroup` - beside the 角色 notes it is read with, but a sibling of the card rather than a section in it, since the cast is not a note; hidden when there is no cast; no `RelationsSection`, no `ScoreBlock` |

**H-Comic** (`pages/detail/HComic.jsx`) is a gated type's page: App.jsx
routes to it only for a session that can see h-comic
([components.md](components.md#gated-media-types)), and the API answers 404 to
any other, so the page itself re-checks nothing. It follows Manga's layout,
with the region deciding what shows (`lib/hComicRegion.js`):

| | JP | KR |
|---|---|---|
| Tracker counter | pages, `page_fin / page_total` | chapters, `ch_fin / ch_total`, beside **Behind official: N** from `ch_behind` (hand-set, never derived) |
| Information card | Region, Serialization Status, Originality, Animation Status, Series Number, Page Total, Release/End Date | Region, Serialization Status, Chapter Total, Chapters Behind Official, Official Source, Release/End Date |
| Credits card | 繪師 (`illustrator`), Club | 繪師, Club, Author |
| Naming card | the JP name | the KR name |
| Notes | remark, personal notes, reviews and the shared sections | the same, plus **亮點 Highlights** |

Both regions carry the tracker's reading status, rating, **usefulness**
(personal, like the rating) and Read Next / To Reread - a local
`HComicTrackerBlock`, drawn for `self.list` and saved through `saveOwn`;
**Behind official** is the work's and is also in the Information card; a **Genres** card (Genre
Plot / Appearance / Relation); `SourcesCard` with the KR official source as its
tag, and the MAL link under "Where to Look Up"; `RelationsSection`; a **Cast** slip, the shared
`CastSection` (characters only - an h-comic casting never carries a seiyuu);
the series number beside the
series link on JP. **Autofill & update** in the admin actions runs
`POST /replace/h-comic/{id}` - Tenrai's
manga record, fill-only.

A JP entry's **Animation Status** is hand-set or derived, as
`animation_status_source` says (`lib/hComicAnimation.js`). While a hentai
adapts the entry the server serves a derived status, and the Information card
shows it with **Derived from** and a link to each adapting hentai
(`adaptingHentai`). The names come from `RelationsSection`'s own rows, handed
up through its `onRows` prop, so naming them costs no request; until the rows
arrive the note reads "a linked hentai adaptation".

`HComicNotes.jsx` hands the notes page the entry row (so the KR-only
Highlights section is dropped on a JP entry), the cast's names (suggested in
the Highlights `names` inputs) and `highlight_group_order` - the viewer's own
order, or null - with a callback that saves a new one through
`useHighlightGroupOrderSaver` (`api/mutations/useMyHighlightGroupOrder.js`):
`PUT /api/me/highlight-group-order/{system_id}` with `{group_order}`, the new
order shown at once and every cached h-comic detail refreshed after. The
callback is passed only to a holder of `self.personal_notes`, so nobody else
is offered the reorder. Highlights read as one group per female character, a
row naming two under both; dragging a group by the grip on its header - or
ArrowUp / ArrowDown on that grip - saves the whole new order, and the rows
inside a group are not movable. The reorder is **provisional UI**: the
ordinary group grips, pending the owner's design for a per-user order
([systems/notes.md](../systems/notes.md#h-comic-highlights-h_comic_highlights)).

**H-Game** (`pages/detail/HGame.jsx`) is the second gated type's page, routed
the same way. It is Game's page for what `h_game` holds: one `NotesProvider`
around the page, `MyTrackerCard` (playing status, rating, Play Next with the
platform group picker while queued, To Replay), a
Progress and Todo slip, the 分歧 Choices card (`ChoiceGraphCard`), the Prices card, the Copies slip with its
Edit (`GameCopiesSection`, imported from `Game.jsx`, passed `ownerType="h-game"`) and an Autofill button (DLsite,
then Game's IGDB and Steam Replace, through
`replaceSingle("h-game")`). What differs:

| | |
|---|---|
| Completion block | `GameCompletionBlock` with `H_GAME_COMPLETION_AXES`: Completion Level, All Endings, **All CG** - the work's, an editor's through the catalogue PATCH - and **usefulness**, the viewer's own (marked `personal` in the axes), drawn for `self.list` and written through `saveOwn` (`onOwnChange`) - no All Achievements or All Collected |
| Progress | `HGameProgress`: the main-story estimate and achievements - there is no playtime, so the cover's progress rule is achievements earned against the total |
| Information card | Type, Main / Remake (`is_main`), Base Game (an h-game), Series Number, Play Style, Platform, Language. A multi-choice list reads "None" when it is `[]` and a dash when it is `null` (`choiceText`) |
| Genres card | Genre, Theme, Genre Plot, Genre Appearance and Genre Relation, a row each; no Label |
| Presentation card | Art Style, H 演出 Art Style, H 演出形式, Dialogue Audio, Sound Effect — how it looks and sounds |
| Production & Release card | Developer (`studioValue`), Release Status / Date, Current Patch — always shown |
| Time to Beat card | `TimeToBeatCard`, as on Game - Main, Main + Extra, Completionist, only the recorded ones, and left out when none is |
| Library card | Ownership, Copies, Steam Progress Sync, as on Game |
| Sources | `SourcesCard` with `igdbLink`, `steamLink` and the two DLsite links under "Where to Play", and the h-game's `guide` rows under "Guides and Notes", after Where to Look Up |
| Notes | every game section, plus **亮點 Highlights** |

No Metacritic, no Cast and no `RelationsSection`. The provider is handed the
entry row, the viewer's own `highlight_group_order` and, for a holder of
`self.personal_notes`, the callback that PUTs a new one, exactly as on
H-Comic; an h-game has no cast, so the Highlights `names` inputs
take free text with no suggestions
([systems/notes.md](../systems/notes.md#h-game-highlights-h_game_highlights)).

**Hentai** (`pages/detail/Hentai.jsx`) is the third gated type's page, routed
the same way. It is tracked like Cartoon: a local `HentaiTrackerBlock`
(watching status, rating, **usefulness**, Paused at, Watch next, To rewatch) whose slip
carries `MyTrackerCard`'s `EpisodeStepper` in its actions slot - `ep_fin` of
`ep_total`, `PUT /api/me/list/{id} { ep_fin }`, and `progressToast`'s "Marked
as Completed!" when a step reaches the total and the server finishes the row;
the whole slip is drawn only for `self.list` - then
`NamingCard`, and three cards - **Information** (Source
Material, Originality, Airing Status, Release Date, Episodes), **Credits** (Studio via `studioValue` and Director on one row, Author below, each person linked through `creditValue`) and
**Genres** (Genre Plot / Appearance / Relation), with a **Cast** slip between
Credits and Genres - the shared `CastSection`, characters with "voiced by"
every seiyuu, from `useCasting("hentai", …)`, drawn only when the entry has a
cast. The series number sits beside the series link. The left
column carries `SourcesCard` with `malLink` and `anidbLink` and `RelationsSection`. **Autofill & update**
in the admin actions is the single-entry Tenrai fetch (`replaceSingle("hentai")`: airing
status, release date, episode count, cover and the Official site / Twitter
reference rows, each only where blank). The AniDB link is the hand-typed one;
nothing fetches from AniDB.
`HentaiNotes.jsx` is the plain wrapper - the type has no notes section of its own.

`MarkAiringModal` is not used by any detail page; only `MediaCard` opens it.

**Notes.** Each `pages/detail/*Notes.jsx` is a one-liner around
`NotesTemplate` with `ownerType` = `anime | anime-movie | cartoon | collection
| comic | franchise | game | h-comic | h-game | hentai | manga | movie |
book | series | tv-show`
(`HComicNotes` also passes `owner`, `nameSuggestions`, `groupOrder` and
`onGroupOrderChange`; `HGameNotes` the same less `nameSuggestions`). `NotesProvider`
(`pages/notes/NotesContext.jsx`) fetches `/api/notes/sections?owner_type=` and
`/api/notes?owner_type=&owner_id=` (cancellable) and owns the mutations;
`NotesBlocks` renders a "Notes" card for ungrouped sections plus one card per
registry group, and hands `quotes`/`memes` sections to `QuoteSection` /
`MemeSection` — for an account holding the `quotes_memes` feature
(`hasFeature`). Without it both sections
are dropped from the registry the page draws, before either component can
fetch `/api/quote` or `/api/meme`. A personal section (`scope: personal` -
Personal Notes, the 神回 highlights, the to-do lists, Questions and the
rest) is dropped the same way for a **guest**, once auth has loaded and
there is no `username`: a guest has no rows in it and can write none, so it
is never drawn, not even empty. For a signed-in viewer the registry lists
it, and `/api/notes` returns only the viewer's own rows in it. Write controls are gated **per section**, from its
`scope`: a catalogue section - 備註 Remark among them - and Quotes and Memes
for a holder of `manage.catalog`, a personal one - 個人筆記 Personal Notes, the
reviews and advantages,
the highlight sections, the 待辦 todos, 存檔 Saves and 下周目目標 NG+ Goals
among them - for a holder of `self.personal_notes`; the admin holds neither
key and is drawn no control (components.md, `pages/notes`).
The personal values on catalogue rows - an item's collected and collected
amount, an enemy's beaten, an ending's completion, a stat's Mine, a mod's
status, each song's and each song list's status - are the viewer's own and
gated apart from their section: a holder of `self.personal_notes` (and of
the feature, for the music and mod statuses) edits its own inline on every
row, through `PUT /api/notes/{id}/mark`, whether or not it may write the
section, and the row's form never shows them; anyone else reads them. The
item and enemy cards carry an **NG reset** button for the same holder, which
asks in place and then clears its collected values and beaten across the
whole owner (`POST /api/notes/ng-reset`), toasting how many were cleared.
Both controls are **provisional UI**, plain controls pending the owner's
design.
A **mixed** section - 武器&裝備, 道具, 收集物, 敵人, 角色, 地理, 配裝&流派,
隊伍組成, 攻略資源 and Resources - holds catalogue rows and the viewer's own
personal rows together, the catalogue rows first within each group. A holder
of `manage.catalog` adds catalogue rows and edits, deletes and reorders those
only; anyone else holding `self.personal_notes` adds personal rows and edits,
deletes and reorders its own only, and sees the catalogue rows read-only. In
地理 Geography a catalogue writer is offered no personal row to nest under. A
personal row carries a **Mine** chip, **provisional UI** pending the owner's
design (components.md, `pages/notes`).
`SHAPES` maps all nine stored shapes to components,
`structured` → `StructuredSection` among them, so a new registry section needs
no frontend change as long as it reuses an existing shape — every one of the
game-only sections did. Group cards render in registry first-appearance order,
so a group's position is decided by where its first section sits in
`NOTE_SECTIONS`.

**The series' and franchise's notes show on an entry's detail page.** Every
entry detail page passes the `series` and `franchise` rows it already resolves
for its header to the notes (through the `*Notes.jsx` wrapper, or straight to
`NotesProvider` on Game.jsx and HGame.jsx; Anime Movie passes no series, since
it has none). Each section the entry has then also lists, after its own rows,
the rows the series and then the franchise hold in that section, each under a
mono "From series" / "From franchise" heading linking to the group's page,
read-only. 梗/迷因 Memes does the same with the series' and franchise's memes,
read from `/api/meme` since memes are not notes. The Modify tabs and the Add page's notes panel pass neither, so
they show the entry's own rows alone. The rules are in
[systems/notes.md](../systems/notes.md#series-and-franchise-notes-on-an-entry).

**Game.jsx and HGame.jsx use no `*Notes.jsx` wrapper** (`GameNotes` and
`HGameNotes` are the Modify tabs'): each composes the three pieces itself, so
that 待辦 Todo renders inside its Progress slip (`NotesGroup groupKey="todo"`)
while everything else renders at the bottom (`NotesBlocks hideGroups={["todo"]}`),
from one provider and one fetch. `hideGroups` is the only
place the frontend names a registry key; see systems/notes.md.

**A section marked Not needed is not drawn.** Each page passes the entry's
`note_section_marks` keys to the provider as `hiddenSections`, which drops
them before layout: a card left with no section is not drawn, nor its entry in
the contents, and 待辦 leaves the Progress slip when every bucket is marked.
The marks are set on the Modify tab (`GameNotes`, `HGameNotes`): each section
card carries a **Not needed** toggle in its header and one button above the
cards marks every empty section, both kept by the form's Save - see
[systems/notes.md](../systems/notes.md#not-needed-sections).

**The 分歧 Choices card** (`components/game-choices/ChoiceGraphCard.jsx`)
sits right after the Progress and Todo slip on both pages, inside the same
provider, because it reads the viewer's 存檔 Saves from it. It is a still
preview of the game's main story - fixed height, fitted to view, no pan,
zoom or clicks - headed by the endings count over the whole graph, groups
included ("x / y endings" done for a viewer who can mark, "y endings" for
anyone else), a **View all** button and an **Open page** link. View all
opens `ChoiceGraphModal`; Open page goes to the same graph on a page of its
own (`ChoicesPage`, below). Either is where the graph is browsed, marked and
edited: a
tab for the main story and one per group, the canvas in the middle, a left
drawer for the selected item or connection, and a right rail listing the
tab's starts and endings, each with **Show in graph**. An empty graph reads
"No story parts yet." and, for a manage.catalog holder, offers **Add the
first block**, which opens the modal on the new-item form.
The rules are in [systems/game-choices.md](../systems/game-choices.md).

### ChoicesPage — `/choices/game/:publicId` · `/choices/h-game/:publicId`

File `pages/detail/ChoicesPage.jsx`, reached from the 分歧 Choices card's
**Open page**. The game or h-game the URL names (`useMediaItem`; an error
reads "Error Loading Choices"), its choice graph drawn by
`ChoiceGraphWorkspace` - the popup's header, tabs, drawer, canvas and rail,
with the same controls for the same viewers - filling the window under the
nav. The header's right end links **Back to the page**, the detail page.
It has its own `NotesProvider`, so the save badges are there as on the
detail page. The h-game path sits inside h-game's gated route, as
`/h-game/:publicId` does. The path carries no slug, so the detail page's
`/{type}/:publicId/:slug?` never reads "choices" as one; `choicesPath` in
`lib/entityPath.js` builds it.

### OrderPage — `/order/:publicId`

Behaviour: [P4](../business-logic/P4-reading-pages.md#orders-reading-and-following).

File `pages/detail/OrderPage.jsx`. GET `/api/order/lists/{id}`
(404 → "Order not found."), then the owner - whichever of collection,
franchise or series the order names (`ownerKeyOf`), read from
`/api/{collection|franchise|series}/{id}` - and its sibling lists
`/api/order/lists?{tier}_id=` (self excluded); cancellable. Shows the
breadcrumb "Collection / Franchise / Series" label and owner link, `MediaTypeFilter`, list name, badges
(`list_type`, most-recommended, Default, "{n} steps"), an **admin-only**
dashed strip (`AdminActions`, no caption) with **Edit this order** at its
left end, linking to `/orders`, `OrderGuide` (filter all / essentials / no-optional,
section blocks, list remark) and "Other orders for {owner}". The header's
`FollowOrderButton` carries the follow's importance picker. For a viewer who
follows the order, every step of the guide has a **Skip** / **Skipped**
toggle beside it (`OrderGuide`'s `skips`, read from `GET /api/order/follows`),
a skipped step's row is dimmed, and the guide's filter strip adds **Hide
skipped (n)**, which hides those steps while every other step keeps its number
from the whole order. **Clear all** ends the strip while any filter is on —
the type pick, the importance filter or Hide skipped — and resets all three.
`MediaTypeFilter` is the scope above the title drawn as type pills, in the
dashboard type filter's pill style. On a cross-type order it reads
"Cross-type" then **All** plus one toggle pill per type in the order. Picking a
type narrows the guide to that type's steps, and picking it again or **All**
restores every step. A step keeps the number it has in the whole order, and a
part keeps its box for whatever steps of the type it holds. On a single-type
order it reads "Single-type" and one static pill in the selected style, with
nothing to press. The pick lasts for the page view only and resets when
another order opens. The guide is
drawn `colourCoded`: each step's own list status sits at the far right of the
row for a viewer holding `self.list` (none for a guest, none for a step not
on the list), tinted by status, and the importance chips are tinted too —
the scoped exception to colour rule 5 in
[design-system.md](design-system.md#rules).

The hub tab uses `components/tracker/OrderSection.jsx`: lists for the
scope, chips for 2–6 lists (select above 6) drawn on two rows, **Custom**
above **Built-in**, each under its own label and dropped when it would be
empty, inline guide capped at 10 steps
with a "see full" link, its status and importance chips in ink. It has no
button that adds a built-in order: those come from the Built-in orders part of
the Sync and every save.
Editing happens only on the admin `/orders` page.

### Pages in two versions: with a list and without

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

### SeasonalOverall — `/seasonal` · SeasonalDetail — `/seasonal/:seasonal_id`

Behaviour: [P4](../business-logic/P4-reading-pages.md#seasonal-pages).

Files `pages/public/SeasonalOverall.jsx`, `SeasonalDetail.jsx`. Raw fetch.
Overall loads `/api/seasonal/current-season`, `/api/seasonal/`,
`/api/franchise/`, then `/api/anime/?airing_season=` for the current and next
season. Tabs **Current Season** (sections Completed / Watching / Planned /
Might Watch / Dropped with a `RatingDistributionBlock`), **Next Season**
(Watch When Airs / Plan to Watch / Might Watch / Other) and **All Seasons**
(year × WIN/SPR/SUM/FAL table linking `/seasonal/{id}`). The page header is
the **Seasonal** title alone, with no eyebrow above it and no current-season
line below it - the Current Season tab names the season. Detail loads
`/api/seasonal/{id}`, `/api/anime/?airing_season={id}`, `/api/franchise/`,
with prev/next season arrows, a `RatingDistributionBlock`, and sections
Completed / Watching / Watch When Airs / Plan to Watch / Might Watch /
Dropped. The hero's **Planned** figure is `entry_planned`, which counts both
planned statuses together. Both render `DashboardCard`s with
`showMalScore`, so the chip row also carries **MAL
{mal_rating}** (titled "MAL score", absent when the anime has none) - and the same
optimistic `PUT /api/me/list/{id} { ep_fin }` (`putMyListRow`). **The
viewer's own** (`useViewScope().ownData`): a "Seasonal Rating" select →
`PATCH /api/seasonal/{id} { my_rating }`, the account's own season row, and
the steppers. **Without a list** each page is its `…Catalogue` component:
Overall reads `/api/seasonal/current-season` and `/api/seasonal/catalogue`
(every season the viewer's visible anime aired in, with its count), then the
current and next seasons' anime; the season tabs show the season's anime in
one grid with no status split (`components/seasonal/CatalogueSeasonGrid.jsx`:
`MediaCard`s, best MAL score first), a Total figure and no season rating or
rating distribution, and **All Seasons** is the year × season table built
from the catalogue's seasons, each cell with its count. Detail reads only
`/api/anime/?airing_season={id}` and draws the same grid under the
prev/next arrows. Neither reads `/api/seasonal/` or `/api/franchise/`.
**An editor's** (`isAdmin`): the hint to set the current season
under Admin → System Config when none is set, and, on Detail,
`components/tracker/SeasonBulkActions.jsx`, two
buttons that act on the whole season, each behind a `ConfirmModal` and each
reloading the page when done: **Autofill & update** runs the anime detail
page's own Autofill & update (`POST /api/data-control/replace/anime/{id}`)
for every anime in the season with a `mal_link`, one request at a time, the
button counting `Autofilling 3/12…`; **Mark finished airing (n)** sends
`PATCH /api/anime/{id} { airing_status: "Finished Airing" }` for each anime
still `Airing` or `Not Yet Aired`, and is not shown when there is none. A
toast reports how many succeeded, names each anime whose sources warned with
its reasons and each failure with the server's `detail`: red when any
failed, yellow when some only warned, green otherwise.

### Statistics — `/statistics` · Completions — `/completions`

Behaviour: [P4](../business-logic/P4-reading-pages.md#statistics-and-completions-pages).

Files `pages/public/Statistics.jsx`, `pages/statistics/useStatisticsData.js`,
`StatsFavoriteGrids.jsx`, `StatsFranchiseSummary.jsx`, `StatsCompletions.jsx`,
`StatsCatalogue.jsx`, `StatsGameSpend.jsx`, `sections.js`,
`pages/public/Completions.jsx`,
`components/charts/BarChart.jsx`.

**The catalogue sections** (`StatsCatalogue.jsx`, over the pure functions
in `catalogueStats.js`) come from one `GET /api/statistics/catalogue`, over
what the viewer's role and mode show. A shared account sees them as the
whole page; a viewer with a list sees them at the end, after Game Spend,
with contents rows of their own (`StatsCatalogueSections`). Three blocks:

- **Entries by type** - Type, Franchises and Entries, in the registry's
  order. Franchises is the distinct franchises holding at least one visible
  entry of the type.
- **Anime by season** - Season and Count, newest first, the twelve newest
  (`SEASONS_SHOWN`) and a **Show all** button opening `SeasonCountsModal`,
  which lays every season out as season/count pairs in CSS columns - two on
  a phone, up to six on a wide screen, reading down each. Escape, the close
  button or a press on the backdrop closes it.
- **Rating distribution** (eyebrow Catalogue, contents label "Catalogue
  ratings", so it is not confused with the personal Rating distribution) -
  four `RatingDistributionCard`s, two to a row: MAL rating and IMDb rating
  (`imdb_rating` on movie, TV show and cartoon) in ten one-point buckets,
  AniList score and Metacritic score (the critic `metacritic_score` on game)
  in ten ten-point buckets, highest first, read from the payload's
  `scores.mal`, `scores.anilist`, `scores.imdb` and `scores.metacritic`; a
  score the payload does not carry draws an empty chart. Each pools every
  media type carrying the score and has its own type selector, defaulting to
  All types; every bucket is drawn, at zero if empty, so the chart keeps its
  shape whatever is selected.

The two tables are each as wide as their content, side by side when the
screen has room and stacked when it does not.

**Without a list** the personal sections, and the table of contents that
indexes them, are absent rather than empty, and `useStatisticsData` never runs.
Everything else in this section is the version with a list.

`useStatisticsData` runs `useMediaList` for franchise, series and every
entry type the session may see (`h-comic`, `h-game` and `hentai` each only
when visible, and handed on as `null` otherwise) plus `useApiQuery(["api","seasonal"], "/api/seasonal/")` and
`useApiQuery(["api","seasonal","current-season"], "/api/seasonal/current-season")`.

The table of contents is the shared `TableOfContents` on the right, `xl:`
only, and below `xl` the same rows as a `ContentsBar` pinned under the nav -
the Plan page's frame (see [components.md](components.md)). Its rows are
`statsTocItems` in `pages/statistics/sections.js`: one per block, and one
level-2 row per favourite grid under its section (a gated grid's row only
for a session that can see its type), highlighted by `useScrollSpy`. A
section's id is both the contents' anchor and the block's `id`, because
`sections.js` is the only place either is written down.

The page has no header of its own: it opens on **Favourite Media**. Every
block is headed by `StatsSectionHeader.jsx` — an optional eyebrow and an
`<h2>` at one size. Favourite Media, Rating distribution and Anime seasonal
overview carry no eyebrow; Total spend carries Games, and the catalogue
blocks Catalogue. The page without a list keeps its own header - Archive,
Statistics, and how many entries the catalogue holds.

Statistics renders the favourite 3×3 grids under **Favourite Media** (nine,
and eleven for a session that can see h-game), then the twelve
"Rating distribution" bar-chart cards in one wrapping grid: my rating per
AniManga franchise (an `Anime` or `Manga` franchise, counted once however many
of the two it carries); MAL rating and **AniList score** over all anime; seasonal
per season; my rating over all manga / novels (the **Novel** card:
`novelsOnly` in `utils/statsUtils.js` keeps the books whose `type` is
`輕小說`, `小說`, `網路小說` or `短篇集`, so a guide or an 其他 book is not
counted) / anime movies / movies / **comics**; and my rating per TV show / cartoon / **game** franchise - plus a
thirteenth, my rating over all **h-comics**, and a fourteenth, my rating per
**H-Game** franchise (as Game's card counts game franchises), and a fifteenth,
my rating over all **hentai**, each only for a session that can see its type
(`useStatisticsData` hands `allHComic` / `allHGame` / `allHentai: null` to
anyone else). Game Spend reads the `game` list only, so an h-game's copies
never reach it. Comics, h-comics and hentai are counted per entry rather than per franchise, because a comic
franchise is usually one long-running title. `computeScoreRows` puts a numeric column into
a bucket ladder, and `ANILIST_BUCKETS` is `MAL_BUCKETS` scaled by ten and
rounded — AniList's `averageScore` is an integer 0–100 against MAL's 0–10, so
the two cards sit side by side on the same cut points.

**The favourite grids** are declared in `config/favoriteGrids.js`, read by
both this page and `/modify` → Fav3x3. A grid holds one of three tiers — seven
hold franchises (AniManga, Book, Movie, TV, Cartoon, Game, H-Game), one holds
series (Comic), three hold entries (Movie, Game, H-Game) — and every tier stores a slot the
same way, a `type_slots` map of `{gridKey: 1..9}` on the row itself. A
franchise grid holds the franchises whose type list names its key, or one of
its `franchiseTypes` when it names them: the **AniManga franchises**
grid holds `Anime` and `Manga` franchises together, under the stored key
`ACG`, and the **Book franchises** grid holds `Book` franchises
under the stored key `Novel` - a stored key keeps its spelling when the type
it was named after does not. The
`favorite*` helpers in `utils/statsUtils.js` (`favoriteName`, `favoriteCover`,
`favoritePath`, `favoritePool`, `slotIn`) answer everything that differs
between tiers (`favoriteCover`, like `getCoverForSlot` and
`getSeriesCoverForSlot`, returns `{ url, focus }`, so a group's slot crops its
borrowed cover at the focal point of the entry it came from), so both consumers are tier-blind and a new grid is a config
entry. A grid's title names what it holds without the word "Favourite" -
"AniManga franchises", "Movies", "Comic series" - since its section is
already called Favourite Media. The blocks sit two to a row (one on a
phone), each as wide as its column. A favourites section is drawn by
`StatsFavoriteSection` from a `sections.js` entry carrying its own list of
grids.

**Favourite Entity** is the second such section, under Favourite Media: ten
grids of studios and people (`FAVORITE_ENTITY_GRIDS`) - Anime studios, Game
studios, Non-anime directors, Anime directors, Music / Composers, Manga
authors, Book authors, Illustrators, Female seiyuu and Male seiyuu. Their
tiers are `studio` and `person`, and each stores its slot in the row's own
`type_slots` as the media tiers do. A studio grid holds the studios credited
on its `mediaTypes` (anime and anime movie; game); a person grid holds the
people with a matching role row (`roles`: director scoped to anime or anime
movie, or to movie, TV show, cartoon or game; composer and illustrator in any
scope; author scoped to manga, or to book; seiyuu), and a seiyuu grid
narrows on `gender` (女 / 男). A grid draws the studio's logo or the person's
photo, the server's `display_*` fallback first. The section, its contents
rows and the `/api/studio/` and `/api/person/` fetches behind it exist only
for a viewer holding both `view.studio` and `view.person`; the two lists do
not hold the page's spinner, so the grids fill in when they land.

**The game spend block** (`StatsGameSpend.jsx` over the pure functions in
`gameSpend.js`) totals the `game_copy` rows the game list already carries.
Subtotals are kept in cents and per currency; converted USD and TWD figures
appear only when FX rates have been entered on the admin page, because a
total built from a rate nobody entered looks exactly like a real one. Three
columns: **Owned** is every copy with a `price_paid`, **Bought** narrows to
`acquisition === "Bought"`, and **Should spend** prices those same bought
copies at the game's own list price — `price_original_us` / `_jp` / `_tw`,
picked by the copy's own currency, and failing that the first of US, JP, TW
that is filled in. A fallback price stays in its own currency and is never
converted into the copy's, so it shows under that currency and meets the rest
in the converted totals. Bought and Should spend cover the same copies, so the
two subtract to what waiting for a sale was worth; only a bought copy whose
game has no list price in any region is counted under the column rather than
priced at zero. The Control Center's Game Price Checks list the
installation owner's such copies under Bought Copies Without a List Price,
so they can be found and filled in.

Only the converted TWD figure is highlighted (semibold, `text-text`): in
each column of the totals, in every By Year and By Storefront row, and in
the Value card as TWD per hour. The per-currency actuals and the USD
conversion are drawn muted beside it.

The **Value** card is cost per hour, and a title counts only when it has
logged hours, a convertible price and a list price of its own. The last of
those is what keeps a bundle share or a free weekend off the top of "best
value": what was paid for those is not what an hour of that game costs. Each
of the three exclusions is counted and named separately under the card, since
they mean different things.

Completions renders `StatsCompletions`; what each tab lists, how it groups
and what a row shows is `completionGroups.js`, a set of pure functions. An
entry counts as completed when its type's own status field holds one of
`COMPLETED_STATUSES` (`isCompleted`) and it carries a `completed_at`; every
list is newest first and pages ten at a time with Previous / Next.

- **All**, the first tab and the one open on arrival, mixes every type the
  session can see into one list with no groups. Each row shows its media
  type at the left where a type's tab shows the row number. A gated type
  joins it only for a session that can see that type, the same rule as its
  own tab (`visibleByType`).
- **One tab per type**, in titled sub-groups each paged on its own: anime by
  airing type (TV, Movie, ONA, Others); anime movie by studio bucket; movie
  and TV show with the type's Individual franchise first (the franchise whose
  English name is `Individual Movie` / `Individual TV Show`, labelled with its
  display name), then Disney, Marvel and 其他; cartoon by network; manga by
  region; **Book** - every book, not only the novels - by type in
  `BOOK_TYPES` order, the book library's Type filter, untyped ones last as
  Unrecorded; comic by publisher, derived from the data, largest first;
  game by `completion_level` on the closed ladder with the unrecorded ones
  last; h-comic by region; h-game by `completion_level` as game; hentai by
  `source_material` (Original, Manga, Novel, the unrecorded ones last). Each
  gated type's tab and list are drawn only for a session that can see it.
  The completion **level** is a separate axis from the status, so a Main
  Story finish still counts as finished.

A row reads number or type, cover, name over its franchise, then its
details, the rating and the completion date. The details
(`completionDetails`) are the same in a type's tab and in All: the airing
type for anime, TV show and cartoon; the region for manga; the book type for
a book; the play hours for a game; the region and the usefulness for an
h-comic; the usefulness for an h-game and a hentai, neither of which has an
airing type or play hours to mirror. Every detail, the rating and the date
sit in fixed-width cells - the date in `12ch` of tabular figures, right-
aligned, and an empty cell still drawn - so the rating column lines up down
every list whatever a row holds. The details and the date are hidden below
the `sm` breakpoint. No admin controls on either page.

### FutureReleases — `/future-releases`

Behaviour: [P4](../business-logic/P4-reading-pages.md#future-releases-page-and-its-release-button-bolt).

File `pages/public/FutureReleases.jsx`. `useMediaList("anime")`,
`useMediaList("franchise")` (with a list only: it feeds the expectation sort),
`useApiQuery(["api","seasonal","current-season"], "/api/seasonal/current-season")`,
and lazily per tab `anime-movie`, `movie` (`{ limit: 2000, release_status: "Not Released" }`),
`tv-show`, `cartoon`, `game`, `book`, `manga`. Tabs Anime / Anime Movies /
Movies / TV Shows / Cartoons / Games / Books / Manga. Each type's list is the
ordinary list endpoint, so a viewer without its `media_type.*` key reads an
empty list and the tab says there is nothing upcoming, as every tab does.
The Anime, Anime Movies, TV Shows, Cartoons and Games tabs keep what is not
out yet the way orders read it (`isUnreleased` in `lib/comingNext.js`): the
type's status when one is set (`Not Yet Aired`; `Not Released`; a game's
`Unreleased`, so `Early Access` is already out and `Cancelled` never comes),
and with no status set, a main release date after today. TV Shows also keeps
an `Airing` show. The Movies tab reads it the same way - `Not Released`, or
no status and the main date (`release_date_tw`, else `release_date_usa`)
after today - groups by that date's year and orders every group by it in
both views, an undated `Not Released` movie under TBD, last. Anime keeps what is not out from the
current season onward, grouped "Spring 2025" / year / TBD with type chips;
anime movies group by release year. Games are grouped by the year of
`release_date` with TBD last, and sorted inside a year
by that date, so a full date precedes a bare year. Every card, on every tab,
is `FutureReleaseCard` - the card the Plan page's future-releases section
draws too (see [components.md](components.md)): the type at the cover's top
left, the viewer's own franchise expectation at its top right (each tab hands
it the franchise list), and each type's dates under the title. The status
select is drawn for a holder of `self.list` and the release bolt for an editor
(`isAdmin`); `onUpdated` patches the `["media-list", type]` caches. The bolt
runs the detail page's release flow: the release details the entry is still
missing (`releaseDetailFields`) are asked first in `ReleaseDetailsModal`, all
optional, Cancel writing nothing; then the work is marked `Airing` (Anime, TV
Show, Cartoon; an anime or cartoon whose airing type is `Movie` →
`Finished Airing`) or `Released` (Anime Movie, Movie, Game), with the details
filled in. The editor's own status moves with it: Watch When Airs / Watch
When Released → Active Watching, Play When Released → Active Playing, Plan
to Watch on an airing type → a prompt (Active, Passive, No change); any other
status stays.
**With a list**, anime and anime-movie groups are ordered by the viewer's
status (Watch When Airs or Watch When Released, Plan to Watch, Might Watch) and then franchise
expectation, and under each card a **Planned** chip (any plan flag) is drawn
from the fields the list response carries; being on the list at all is not
marked, since the card's status select already says it. **Without one**, every group is in release-date order
(`primaryReleaseValue` + `releaseScore`, undated last) and no chip is
drawn.

**Books and manga** have no release status, so they are upcoming by date
alone, against today in the viewer's own calendar
(`isUpcomingReleaseDate` in `lib/releaseDate.js`): a partial date stays
upcoming through the last day of the period it names - `2026-11` until
November is over, `2026` until the year is - and a date that is today still
counts. A date that has passed drops off; the detail page still shows it.

- **Books** lists a book whose own `release_date_jp` or `release_date_tw` is
  upcoming, and a book with a unit whose `release_date_jp` or
  `release_date_tw` is. The units come in the book list's own payload. The
  card carries the book's type and date; under it is each upcoming unit by
  its name (`name_cn` / `name_en`, else its `display_key`), its cover
  thumbnail and its dates (`components/info/BookUnitParts.jsx`). A unit
  already out is not listed, though its book is.
- **Manga** lists a manga whose `next_vol_release_date_jp` or
  `next_vol_release_date_tw` is upcoming; its card carries "Next vol." with
  both dates.

Both group by the year of the row's earliest upcoming date - the book's own
or a unit's, whichever comes first - and order a year by that date, then by
name; every row is dated, so there is no TBD group. A book or a manga has
no waiting status and no release status, so its card keeps the
reading-status button and draws no bolt.

### RandomPicker — `/random` · `/random/:type`

Behaviour: [P4](../business-logic/P4-reading-pages.md#random-picker-and-picker-defaults).

Files `pages/public/RandomPicker.jsx`, `lib/randomPicker.js`,
`lib/pickerWeights.js`, `hooks/usePickerData.js`,
`components/picker/ModeStrip.jsx`, `components/picker/PickerWeights.jsx`. Behind
`view.random_picker`; it draws from the same lists the library pages read, so
it can only offer what the viewer may already see.

**Two versions.** With a list (`self.list`), everything below. A **shared
account** — `view.random_picker` without `self.list` — gets the **same
modes and filters with every personal def dropped**: the catalogue half
only (`filterDefsForMode(mode, { personal })`, `personal` being
`useViewScope`'s `ownData`). The draw is uniform, the Weights tab and the
**Weighted** checkbox are not drawn (a `?tab=weights` link opens the
picker), a saved default naming a personal filter is ignored, and
`/api/plan-next/` is never asked. The page waits for the session before it
decides (it renders nothing while `/api/auth/me` loads). Without
`view.random_picker` the page is unreachable (`<ProtectedRoute>`).

The page is headed by its title alone. A strip of mode links runs across
the top: **Franchise**, then one per media type the session may see
(`visibleMediaTypes`), in `PICKER_TYPES` order — Anime, Anime Movie, Movie,
TV Show, Cartoon, Manga, Book, Comic, Game, then Hentai, H-Comic and H-Game.
There is no mode over every type: `/random` is the Franchise mode, and an
unknown `/random/<type>` goes back to it. Each mode has its own filters,
rendered by the library's `FilterPanel` with **no advanced section** — every
def is drawn in layout order, consecutive defs sharing a `row` side by side.
Each mode opens on its **default filters**, saved on the admin Picker
Defaults page ([admin-pages.md](admin-pages.md#random-defaults-pickerdefaultsjsx))
and read from `/api/random-picker-defaults/<mode>` by every viewer the page
opens for; a mode with none saved, or whose defaults cannot be read, opens
with every filter empty. Switching mode starts over from that mode's
defaults, with no pick.

- **One type** (`/random/<type>`) fetches only that type. Its filters are
  `PICKER_LAYOUTS[type]` in `lib/randomPicker.js`, each key naming the
  type's library def, a picker override, or one of the picker's own defs; a
  layout naming a key nothing defines throws. The order is the same on every
  type, each type keeping what it has: exclusive source, type, region,
  airing type, airing status (or release or serialization status), release
  decade, the external scores (IMDb, then MAL, then AniList), my rating, the
  viewer's other list values (a gated type's Usefulness), status, **Do
  Next** and **Redo** side by side, then the genres — Genre Main, Genre Sub
  and Label on the eight mainstream types; Genre, Theme and Label on game;
  the three adult genre groups on hentai and h-comic, after Genre and Theme
  on h-game. Type-specific descriptors sit beside the nearest of those: a
  film's release type with the type, a game's Mode, Combat Mode and Platform
  before its genres. On a TV show, Region sits to the right of Airing Type
  and offers the edit form's vocabulary (`TV_REGIONS`). On a game, Exclusive
  Source reads `exclusive_platform`, Release Status offers the whole
  `GAME_RELEASE_STATUSES` vocabulary, and Ownership sits beside Play Status.
  A stored default naming a filter the layout does not have is dropped on
  read by `resolveDefaultFilters`.
- **Franchise** (`/random/franchise`, and `/random`) draws a franchise, not
  an entry. It fetches every franchise and every visible type's list; the
  lists give each franchise its cover (the franchise library's
  `getFranchiseCover`). It filters on franchise type (each type of a
  multi-type franchise counts, its chips in the strip's order —
  `FRANCHISE_TYPE_ORDER`), my rating and expectation, the last two the
  viewer's own and flagged `personal`. It always draws evenly - the weights
  are an entry's own status, rating, plan marks and release, which a
  franchise does not have - so it shows no **Weighted** checkbox. The pick is
  a `FranchiseCard`.

**External scores** are catalogue filters: IMDb Score on movie, TV show and
cartoon (`imdb_rating`, a season's own on a TV show or cartoon), MAL Score
and AniList Score on anime, anime movie, manga and book (`mal_rating`, and
`anilist_rating` read out of 10), and Metacritic and Metacritic User on game
(`metacritic_score`, and `metacritic_user_score` read out of 100). Each
offers five minimums and the band below them — `9+` … `5+` and `<5`, or
`90+` … `50+` and `<50` on the two Metacritic filters — and **No score** for
a null or `N/A` score. Minimums OR like every chip, so two on together keep
the lower one.

**Do Next** (`Do next` / `Not do next`) and **Redo** (`To redo` / `Not to
redo`) read the viewer's plan marks — the `next` and `rewatch` kinds — on the
entry itself or through its series or franchise (`hasPlanMark`). The page
reads them once into each entry (`withPlanMarks`) from the same
`/api/plan-next/` rows the weights use, so both are personal.

Within one filter the chosen chips OR; across filters they AND, exactly as
on the library page. **Pick** draws from the pool, weighted or evenly as the
**Weighted** checkbox beside the pool count says (see below), and the pick
shows the chance it had ("1 in 37 (2.7%) chance"); **Pick again** never
repeats the entry on screen while the pool holds another, and its chance is
out of the pool without it. The filter panel's header holds **Clear all**,
which turns every filter off and drops the pick, and **Reset to Default**
(shown only when the mode saved filters, or saved weighting off), which puts
the saved filters and weighting back and drops the pick. The pick is a
`MediaCard` whose `onUpdated` patches the `["media-list", type]` cache, and
the page reads the pick back from that cache by key, so a status change made
on the card shows at once. The lists share the library pages' cache keys
(`mediaListQueryKey(type, LIST_OPTIONS.params)`), so visiting either one
warms the other. Nothing is persisted.

**The weighted draw** (`lib/pickerWeights.js`, on unless the mode saved it
off) has two stages. First a status group is chosen among the groups the
filtered pool holds, in fixed proportions (In Progress, Planned, Might,
Completed, Stopped, Dropped, heaviest first; Stopped 0.3, Dropped 0.1), so a
group's share of the draw does not grow with its size. The weighting groups
statuses as the Status filter does - Paused and Temp Dropped are Stopped -
except that Watch When Airs, Watch When Released and Play When Released
count as Might. Then one entry of that group is chosen by the product
of its entry factors: my rating and a summary completion (Completed only),
the larger of its plan marks (next over rewatch, whether marked on the entry,
its series or its franchise), release decade (2000s and later over earlier or
undated), and, on manga, book and h-comic, serialization
status. Because every entry factor applies inside the group already chosen,
none can move an entry into another group's share. A status, rating or
serialization value the tables do not name weighs 1. Status group, rating
and plan marks are the viewer's own, flagged `personal` in `WEIGHT_INPUTS`:
with `personal: false` in its context `entryFactors` sets them to 1 and
`drawChances` keeps the pool in one group. The page asks `/api/plan-next/`
for the series and franchise marks (under the Plan page's `["plan-next"]`
key) only with a list. The numbers are the tables in `lib/pickerWeights.js`, and
the **Weights** tab (`?tab=weights`, `PickerWeights.jsx`) renders those same
tables, so it lists exactly what the draw uses.

### Plan — `/plan`

Behaviour: [P4](../business-logic/P4-reading-pages.md#plan-page-plan).

Files `pages/public/Plan.jsx`, `pages/plan/usePlanData.js`, `PlanWatchNext.jsx`,
`PlanToRewatch.jsx`, `PlanToWatchFuture.jsx`, `PlanNextCard.jsx`.
`usePlanData` runs a `useMediaList` for franchise, series and each of the twelve
entry types (`h-comic`, `h-game` and `hentai` each enabled only for a session that can see it)
and `usePlanNextRows` (`hooks/usePlanNextRows.js`, the query `["plan-next"]`
on `GET /api/plan-next/`) — deliberately not a media-list key. Rows are
decorated with a `bucket` (`utils/planNext.js`: `entryBucket` for an entry
row, `groupRowBucket` for a series or franchise row - a comic series row by
the series' size group) and a cover for franchise/series scopes, the
franchise's borrowed from its media entries of every type the viewer may see.

The page is the three sections with a **table of contents** on the right on
xl+ screens (`TableOfContents`) and, below xl, the same main rows as a line of
chips pinned under the nav (`ContentsBar`), as on a detail page; an anchor's
offset is the nav plus the pinned bar. The rows are **Do next**, **To redo**
and **Future releases**, then one level-2 row per year group the
future-releases section draws (`planTocItems`); Do next and To redo list
nothing under them, since their groups change with the tab.

Every card's name takes up to two lines (`line-clamp-2`) and reserves both,
so a row of cards lines up. A series or franchise row carries a **Series** or
**Franchise** badge at the cover's top left (`SCOPE_LABELS`); an entry row
carries none.

- **Do next** (`PLAN_TABS`, `kind === "next"`, grouped by `planNextGroups`,
  with manga's empties under "其他"). The **Anime** tab's headings are
  **12 EP**, **24 EP** and **30+ EP** - a TV anime or an ONA of 6+ episodes
  banded by its own episode total, never its series' - then **Movie** (a media
  entry whose `airing_type` is Movie) and **Other** (an OVA, OAD, Special, an
  ONA under 6 episodes, no airing type, an unknown total, and a series or
  franchise row with no size group). The **Game** and
  **H-Game** tabs group by the plan row's own `platform_group` - PC, Console,
  Handheld Console, Switch (`PLATFORM_GROUPS`), then the rows with none under
  "Ungrouped" - and each such card carries a picker beneath it, outside the
  card's link (`components/plan/PlatformGroupSelect.jsx`), that PATCHes
  `/api/plan-next/{id}` (`usePlanPlatformGroup`) and refetches `["plan-next"]`;
  the game's or h-game's detail page offers the same picker. **H-Comic** and
  **Hentai** are ungrouped; each gated tab is drawn only for a session that
  can see the type, and hentai is queued at entry scope only.
- **To redo** (`REWATCH_TABS`, scopes Franchise → Series → Entries via
  `scopesFor`; h-comic and hentai at entry scope only, h-game at all three as
  game).
- **Plan to do for future releases** (filters **Do when released** - Watch
  When Airs and Watch When Released, by status alone - and **Plan to do** -
  Plan to Watch on a title not out yet, read as orders read it
  (`isUnreleased`: the status, else a main release date after today), an
  anime of a season before the current one left out -, grouped by year, TBD last, each group anchored for the
  contents). The grouping is `usePlanFuture`, called by the page so the
  contents and the section read the same groups; the current season comes
  from the open `/api/seasonal/current-season`. Every card is
  `FutureReleaseCard`, the one Future Releases draws. An update bumps
  `reloadKey`, which invalidates `["media-list"]` and `["plan-next"]`.

Toggling plan flags happens on hubs, detail pages and Modify, not here; a
game's platform group is the one thing set here as well as on its detail
page. See systems/plan-next.md.

### Quotes — `/quote` · Memes — `/meme`

Behaviour: [P4](../business-logic/P4-reading-pages.md#quotes-and-memes-pages).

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

### Resources — `/resources`

Behaviour: [P4](../business-logic/P4-reading-pages.md#resources-page).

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
  [decisions](../notes/decisions/2026-11-30-resources-body-is-plain-text.md).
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

### MyRequests — `/requests`

Behaviour: [P4](../business-logic/P4-reading-pages.md#reporting-a-problem-and-handling-requests).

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
see [components.md](components.md#shared-components-by-folder)). It sits at the right-hand end
of the breadcrumb row on every media detail page, the three hubs (through
`Crumbs`' `action` slot) and the five entity pages, and is drawn only for a
`self.requests` holder. Its placement is provisional, pending the owner's
design.

### Login — `/login`

Behaviour: [access](../business-logic/access.md#signing-in).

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

### ResetPassword — `/reset`

Behaviour: [access](../business-logic/access.md#password-reset-links-and-your-own-password).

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

### Settings — `/settings`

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

### UnderDevelopment — `/under-development`

File `pages/public/UnderDevelopment.jsx`. Static card. Targets: unknown
`/library/:type` values, and `/guide`, which renders it in place of the
Guide. No nav item currently carries `dev: true`.

## Known rough edges

- Cover resolution: FranchisePage, SeriesPage, `FranchiseLibrary`,
  `CollectionLibrary` and the Plan page (`groupEntriesByFranchise` in
  `usePlanData.js`) pass every entry list the viewer may see, so
  `getFranchiseCover()` gets the full set it requires. The gap is
  `CollectionPage`, which fetches eight entry lists and so can never draw a
  collection cover from a game or a gated type.
- `SeasonalDetail` refetches on id change without a cancellation flag;
  `SeasonalOverall`, `CollectionLibrary`, `FranchiseLibrary` fetch once.
- The Anime and Anime Movie detail pages' **Edit** omits `&type=`; every
  other detail page adds it.
- `StatsCompletions` lives under `pages/statistics/` but is rendered only by
  `/completions`.
- Comic sits in the nav's Reality column with the same icon as Book.
