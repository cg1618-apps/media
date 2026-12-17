# Frontend: public pages

Last verified: 2026-12-16

Admin routes live in [admin-pages.md](admin-pages.md); shared components,
hooks and theming in [components.md](components.md). What each screen shows
and does, and who sees it, is in
[../business-logic/](../business-logic/README.md) (P4 and `access.md`); this
page is how it is built.

## Pages

| Page | Holds |
|---|---|
| [The navigation model](pages/navigation.md) | the header, menus and badges |
| [Dashboard](pages/dashboard.md) | Index, `/` |
| [Search page](pages/search.md) | `/search` |
| [Media libraries](pages/libraries.md) | the library toolbar and `/library/:type` |
| [Collection, franchise and series libraries](pages/group-libraries.md) | `/library/collection`, `/franchise`, `/series` |
| [Entity libraries](pages/entity-libraries.md) | studio, publisher, person and character libraries |
| [Entity detail pages](pages/entity-detail.md) | person, character, identity, publisher, studio |
| [Detail pages: layout](pages/entry-detail.md) | what all twelve media types' pages share |
| [Detail pages: per type](pages/entry-detail-types.md) | what each media type's page does differently, its notes and choices |
| [Hubs and orders](pages/hubs-and-orders.md) | franchise, series and collection pages; the order page |
| [Plan and Future Releases](pages/plan.md) | `/plan`, `/future-releases` |
| [Seasonal pages](pages/seasonal.md) | `/seasonal` |
| [Statistics and Completions](pages/statistics.md) | `/statistics`, `/completions` |
| [Random Picker](pages/random-picker.md) | `/random` |
| [Other pages](pages/other-pages.md) | quotes, memes, resources, my requests, login, reset, settings, pages in two versions |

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

Behaviour: [access](../business-logic/access/roles-and-visibility.md#who-sees-what-per-record-type).

Beyond the media and the groups, everything a member reads is behind a
`view.*` permission; which role holds which is in
[access](../business-logic/access/roles-and-visibility.md#roles-and-what-each-may-do). What each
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

## Shared page plumbing

| Piece | File | Notes |
|---|---|---|
| `Layout` | `components/layout/Layout.jsx` | `<Nav/>`, `<Outlet/>`, footer, `<Toast/>`, `ScrollButtons` (to-top after 300 px, to-bottom when >300 px from the end) |
| `ProtectedRoute` | `components/layout/ProtectedRoute.jsx` | spinner while `auth.loading`; `has(permission)`, or with `anyPermission={[...]}` any one of a list, or `hasFeature(feature)` when a `feature` prop is passed, or `requireAuth` (anyone signed in), or `gatedType` (`canSeeGatedType`) → `<Outlet/>`, else `<Navigate to="/" replace/>` for a signed-in session and `<Navigate to="/login" replace/>` for a signed-out one (no `?next=`: a login always lands on `/`). **With none of those props the route is open**: a page that needs a capability names its permission. A redirect, not a security boundary — the API enforces. |
| `MediaLoadingState` | `components/layout/MediaLoadingState.jsx` | spinner + `loadingText`, or red error card |
| Tab title | `contexts/PageTitleContext.jsx`, `lib/pageTitle.js` | the page's name alone: the nav row's label (`<label> Library` on a library row), a record page's displayed name via `usePageTitle`, an open Modify editor `✎ <name>` (the record's saved name), and while a record loads or fails the nav row it lights up ("Anime"). See [frontend/components/data-layer.md](components/data-layer.md#contexts) |
| Toasts | `hooks/useToast.jsx`, `components/layout/Toast.jsx` | `showToast(type, message)`, auto-dismiss 3.5 s, bottom-left stack |
| Data hooks | `hooks/useMediaList` (`["media-list", type, params]`), `useMediaItem` (`["media-item", type, id]`), `useApiQuery`, `useStatusToggle`, `useMediaCacheUpdate` | `LIST_OPTIONS = { params: { limit: 2000 } }` — every library-sized list uses it |

Pages that read with `fetch()` directly instead of React Query: the three
group libraries, the four entity libraries, the three hubs, the five entity
pages, both seasonal pages, OrderPage, `RelationsSection` and `NotesProvider`.
Of those, only the hubs, the entity pages, OrderPage, RelationsSection and
NotesProvider carry a `cancelled` flag so a fast id change cannot paint stale
data.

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
