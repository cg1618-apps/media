# Frontend Components, Data Layer and Theming

Last verified: 2026-12-16

Page-by-page construction is in [pages.md](pages.md)
and [admin-pages.md](admin-pages.md); what each screen does is in
[../business-logic/](../business-logic/README.md).

## Directory layout

```
src/
  main.jsx            React root; the single QueryClient
  App.jsx             providers (Theme → Auth → Toast → Router) and routes
  index.css           Tailwind v4 import, theme tokens, light/dark palettes
  api/                client.js (fetchJson), endpoints.js (every URL)
  hooks/              react-query and UI hooks
  contexts/           AuthContext, ThemeContext, PageTitleContext, CompletenessContext,
                      RestrictedPrefillContext
  config/             registries and vocab tables (see "Config catalog")
  lib/                pure helpers (naming, dates, layout, payloads…)
  utils/              media.js barrel, planNext.js, statsUtils.js
  components/         cards, charts, dashboard, forms, game-choices, hub, info, layout, modals,
                      needs-work, picker, plan, relations, requests, resources, review,
                      seasonal, tracker, ui
  pages/              public, detail, library (+configs), admin, add-tabs, modify-tabs,
                      defaults-tabs, notes (+sections), plan, statistics
  theme-tokens.test.js  guard against hard-coded greys
```

## Data layer

| Piece | What it does |
|---|---|
| `api/client.js` `fetchJson(url, init)` | `fetch` with `credentials: "include"`; parses JSON; **throws** on `!res.ok` with the server `detail`. There is no automatic redirect on 401 — a stale session surfaces as a thrown error. |
| `api/endpoints.js` | The only place URLs are spelled. `resource(type)` gives `list/detail/create/update/patch/remove/complete` for every `MEDIA_CONFIG` key; named groups for auth, options, roles, users, contentLabels, seasonal, statistics, announcements, order, mediaRelation, gameChoice, formDefaults, person, studio, credits, system, quotes, memes, resources (the Resources tree - plural, because `resource` is the media builder), dataControl. |
| `api/mutations/useResourceMutations.js` | `useCreateResource`, `usePatchResource`, `useDeleteResource`, `useReorderResources`: `useMutation` wrappers for `/api/resources` that invalidate `RESOURCES_QUERY_KEY` (`["resources"]`) when they settle. The reorder one also applies the move to the cache first (`applyReorder`) and restores the previous tree on failure. |
| `api/mutations/useRequestMutations.js` | Requests and reports. `useMyRequests(status?)` reads `GET /api/requests/mine` under `["requests", "mine", status ?? "all"]`; `useRequestInbox(status = "open")` reads `GET /api/requests?status=` under `["requests", "inbox", status]`. `useFileRequest` (POST), `useEditRequest` (`{id, data}`, PATCH), `useSetRequestStatus` (`{id, status, response?}`, PUT `/status`) and `useDeleteRequest` (`id`) each invalidate the whole `["requests"]` prefix when they settle, so both pages and every status filter refetch. |
| `api/mutations/useMyRatingMutations.js` | The caller's own ratings. `useSaveMyRating()` sends `PUT /api/me/ratings/{owner_type}/{owner_id}` with a partial `{my_rating?, expectation?}` and invalidates `["media-list", ownerType]` and `["api", "search"]`; `useMyRatingSaver(ownerType, ownerId, setRow)` wraps it for one page, folding the answer into the page's row (`applyMyRating`, which writes `expectation` back under the tier's own field, `EXPECTATION_FIELD`) and toasting. `useSaveMyBookUnit(bookId)` sends `PUT /api/me/book-units/{unit_id}` `{my_rating?, remark?}` and invalidates the book's list and detail; the book detail page's Units card calls it, with the book's `public_id`, from each unit's rating select and remark field. |
| `api/mutations/useGameChoiceMutations.js` | One game's choice graph. `useChoiceGraph(gameId)` reads `GET /api/game-choice/graph?game_id=` (idle without a game id) under `choiceGraphQueryKey(gameId)` = `["game-choice-graph", gameId]`; `useChoiceTree(gameId, nodeId, enabled)` reads `GET /nodes/{id}/tree` (`{node_ids}`, an item and what follows it) under that key plus `"tree", nodeId`, so it is refetched with the graph; `useCreateChoiceGroup`, `usePatchChoiceGroup`, `useDeleteChoiceGroup`, `useCreateChoiceNode` (`{type, kind?, title, content?, group_id?}`), `usePatchChoiceNode`, `useDeleteChoiceNode` (`{id, withTree}`, `DELETE /nodes/{id}?with_tree=`), `useAddNextChoiceNode` (`POST /nodes/{id}/next`), `useInsertChoiceNode` (`POST /nodes/{id}/insert`, `{id, position, type, kind?, title, content?}`), `useUnlinkChoiceNode` (`POST /nodes/{id}/unlink`, `{id, with_tree}`), `useCreateChoiceEdge`, `useDeleteChoiceEdge` and `useSetChoiceMark` (`{id, done, note}`, a PUT on the item) each invalidate that key when they settle. No optimistic update: the graph is small and its layout a pure function of the rows. |
| `hooks/useApiQuery(key, url, {params})` | `useQuery` wrapper; key becomes `[...key, params]` when params exist. |
| `hooks/useMediaList(type, {params})` | List query keyed `["media-list", type, params]`; `LIST_OPTIONS = { params: { limit: 2000 } }` is the full-table convention. |
| `hooks/useMediaItem(type, id)` | Detail query keyed by `mediaItemQueryKey`. |
| `hooks/useMediaCacheUpdate(type, id)` | `setMediaItem`, `fetchMediaItem`, `invalidateMedia` for optimistic detail updates. |
| `hooks/useStatusToggle(type)` | The caller's own status, progress and plan flags on one entry. A plan flag (`PLAN_FLAG_KEYS`: `watch_next`, `to_rewatch` and each type's spelling) goes to `PUT /api/me/plan-flags/{id}`, every other key to `PUT /api/me/list/{id}` (`putMyListRow`), and only an explicit `catalogue` payload - MediaCard's bolt, which marks the work released - to the entry `PATCH`. Answers the cached entry with the saved values folded in (`foldListRow`, `lib/listRowFold.js`, which recomputes anime's `cum_ep_fin`); a save that finished the row by count answers the media entry re-read from the server instead, so an editor sees the work's new status (Finished Airing, 完結), and refetches the type's library lists. Every list save marks the type's `["media-item", type]` caches stale without refetching an open one. A save with a later write for the same media entry still queued (`hasNewerListWrite`) writes nothing into the caches and marks nothing stale; the later one does. It writes through to both the item and every `["media-list", type]` cache entry (it maps over lists, which is why the plan-next query must live under its own key). |
| `api/myList.js` → `putMyListRow(mediaId, fields)` | `PUT /api/me/list/{id}`, answering the saved row as the entry's own keys without the `media_id` / `media_type` envelope, sent through `enqueueListWrite`. The dashboard's and Seasonal's steppers use it. |
| `api/listWriteQueue.js` → `enqueueListWrite(mediaId, run)`, `hasNewerListWrite(mediaId)` | The viewer's own writes for one media entry - its `/api/me/list` row and its plan flags - are sent one at a time, in click order: each waits for the one before it to settle, a failed one included. Different media entries do not wait for each other. `hasNewerListWrite` is true while a later write for the media entry is queued or in flight; every caller that settles an answer (`useStatusToggle`, `useOwnTrackerSave`, the dashboard's and Seasonal's steppers) asks it first and applies only the last write's answer - or, when the last write fails, its revert - so quick +/- clicks never fall back to an earlier count. |
| `hooks/useIncrementalList(items, batch = 60)` | Draws a long list a batch at a time: `visible` is the first `batch` items and grows by `batch` whenever `sentinelRef` - an empty element rendered after the grid - comes within 800px of the screen; `hasMore` says whether it can still grow. A list with different items, or the same items in another order, starts again from one batch; items are compared by `system_id` (the item itself when it has none), so a row a save hands back as a new object - a status toggle - keeps the length drawn and the scroll position. Without an `IntersectionObserver` every item is visible. Used by the library grids. |
| `hooks/useLibraryState` | Search/filter/sort/view state for `LibraryLayout`; nothing is persisted. A chosen sort the config does not offer falls back to its first (`resolveSortKey`). The sort's direction (`reversed`) is held beside it through `useSortState`. |
| `hooks/useSortState(defaultSort)` | A list's sort and its direction together: `{ sort, setSort, reversed, setReversed }`. Choosing a different sort starts it in its natural direction again (`reversed` false). Every library and the collection hub's member grid and the hubs' Characters tab hold their sort through it; a hub media tab keeps the same pair in its view. |
| `hooks/useFilterState(filterDefs, data, initial?)` | The chip/toggle values for a list of FilterDefs, opened on `initial` (else empty), plus `toggleFilter`, `clearFilters` (all empty), `resetFilters` (back to `initial`), `activeFilterCount` and the derived options of `set-dynamic` defs. Shared by `useLibraryState`, the random picker and Picker Defaults; the defs and `initial` are read once, so a caller whose defs change remounts. `useEntityFilterState(filterDefs, data)` beside it is the entity libraries' (character, person, studio, publisher) form: `initial` is the empty state, and it adds `isDefault` (`sameFilters` against that default) so the page hands `FilterPanel` its `resetFilters` only once the state has moved off it. |
| `hooks/useViewScope()` | The member-only reading surfaces as flags - `{ studio, publisher, person, character, search, randomPicker }`, one per `view.*` permission (`person` covers seiyuu, who are people, `character` covers identities) - plus `ownData` (`self.list`): whether the viewer keeps a list - its status, progress and plan flags, written through `/api/me` - and its own ratings, expectations, remarks on entries and groups, and book unit ratings and remarks, so whether there is one to draw (`has()` from `AuthContext`; all false outside an `AuthProvider`). A component that draws or fetches something a guest may not read asks this rather than spelling the key itself - see [pages.md, "The guest scope"](pages.md#the-guest-scope). |
| `hooks/usePickerData(mode, typesKey)` | One random picker mode's entries (`{type, item}` over the types' lists, on the library pages' cache keys), its FilterDefs (every def flagged `personal: true` only with `self.list`, `ownData` - see [pages.md, "RandomPicker"](pages.md#randompicker--random--randomtype)), its stored default filters resolved against them (`["random-picker-defaults", mode]`; unreadable defaults count as none), and `defaultWeighted` (true unless saved off). Shared by the picker and Picker Defaults. |
| `hooks/useFormDefaults` | `useFormDefaults()` is the query for the whole config (`GET /api/form-defaults/`, key `formDefaultsQueryKey()`), shared by `/defaults`, Add and Modify; `data` is undefined until it loads and on a failure, which every reader takes as the built-ins (`NO_FORM_DEFAULTS`). The query does not retry. `loadFormDefaults(queryClient)` reads it through the same cache for a page that seeds its forms before first paint, and never throws. Applies a config to a fresh form (`resolveDefaults`, `coerceToShape`). A stored select value its options do not offer is skipped, so it cannot sit hidden behind a blank select and be posted. Repeater defaults (source rows, game copies) arrive as arrays with any `system_id` stripped — a default row is a template that must insert, never update. The restricted source rows come from the picked prefill instead (`prefillPicks`, `startingSources`), and on h-comic from the region the form starts on. |
| `hooks/useDuplicateWarning()` | The Add and Modify saves' duplicate warning: `confirmNotDuplicate(type, form, excludeId)` posts the form's name columns to `POST /api/<type>/name-matches` and answers `true` at once when nothing matches (or the check fails), else shows `DuplicateWarningModal` (rendered from `duplicateModal`) and answers whether Proceed Anyway was pressed. `excludeId` is the media entry being modified. See [admin-pages.md](admin-pages.md), "The duplicate warning". |
| `hooks/useGroupQuickCreate({ showToast, onCollectionCreated, onFranchiseCreated, onSeriesCreated })` | The Add and Modify saves' collection, franchise and series creation: `createMissingGroups({ collectionId, franchiseId, seriesId, collection, franchise, series, update })`, for each group named by typing - collection, franchise, series, in that order - posts its names to `POST /api/<tier>/name-matches`, shows `GroupMatchModal` on a match (Use existing, Create new, Cancel) and `GroupCreateModal` to create one (rendered from `groupCreateModal`), POSTs each as it is confirmed - the series under the franchise just created - writes each group used or created into the form through `update(key, value)`, and answers their ids - or `null` when a pop-up was cancelled or a create failed. See [admin-pages.md](admin-pages.md), "Creating the missing franchise and series". |
| `hooks/useGlobalMediaSearch(query)` | Debounced `/api/search/?q=&limit=10`, flattened to entry hits for pickers. |
| `pages/plan/usePlanData` | The Plan page's lists (franchise, series and the twelve entry types - `h-comic`, `h-game` and `hentai` each fetched only for a session that can see it) plus `["plan-next"]`. |

Query defaults (`main.jsx`): `staleTime` 30 s, `retry` 1, no refetch on window
focus. Query keys in use: `["media-list", type(, params)]`, media item keys,
`["plan-next"]`, `["quotes-grouped"]`, `["memes-grouped"]`, `["resources"]`, `["game-choice-graph", gameId]`, `["announcements"]`,
`["api","search",{q,scope}]`.

Two data idioms coexist: react-query hooks (libraries, detail pages,
statistics, plan, quotes/memes, resources, search) and raw `fetch` in `useEffect`
(hub pages, Collection/Franchise libraries, seasonal pages, most admin
pages). Writes in the raw-fetch pages update local state only, so a status
toggled inside a hub does not update the library cache until it goes stale.

## Contexts

- **`AuthContext`** — `GET /api/auth/me` on mount; exposes `isAdmin`
  (`manage.catalog` — "may edit the catalogue", so true for `super` and
  false for the admin account), `username`, `role`, `permissions`,
  `visibleGatedTypes` (read through `lib/gatedTypes.js`, never directly),
  `features` (the account's feature switches by name), `loading`,
  `has(permission)` (a plain membership test, for every role — nothing
  short-circuits it), `hasFeature(name)` (a plain membership test over
  `features`) and `refetchAuth()`. `ProtectedRoute` and the nav gate on
  `has(<permission>)`, or on `hasFeature(<name>)` for a row or route
  carrying `feature`, the same question on both for one page; catalogue edit
  controls gate on `isAdmin`, except the notes page's, which gate per section
  (`pages/notes` below); a control belonging to the administrator asks
  its own key with `has()` (the role chip asks `isAdmin || has("admin.authz")`,
  Back up asks `has("manage.pipelines")`, the announcement editor on
  `/system` asks `has("manage.announcements")`), and the guest
  scope's flags are read through `useViewScope()`. `refetchAuth()` is
  *not* how an identity change is applied: sign-in, sign-out and an
  access-mode switch each call `hardNavigate()` (`lib/hardNavigate.js`) and
  load the page again, because the cached answers around them belong to the
  outgoing identity. See `docs/authentication.md`.
- **`ThemeContext`** — `theme` (`"light"|"dark"`, what is on screen),
  `preference` (`"light"|"dark"|"system"`), `setTheme`, `toggle`. The choice is
  stored in `localStorage["cg1618:theme"]`; `"system"` follows
  `prefers-color-scheme` live. Its only DOM effect is
  `<html data-theme="…">`. `index.html` stamps the same attribute before the
  first paint (no flash). `useThemeOrLight()` returns `"light"` when no
  provider is mounted (leaf components rendered in isolation, e.g. the
  relations canvas).
- **`PageTitleContext`** — the browser tab's title, and the only code that
  writes `document.title`. `PageTitleProvider` sits in `Layout`, so every
  route is inside it. It shows the route's own title
  (`routeTitle(pathname)`, `lib/pageTitle.js`) unless the page on screen has
  named itself with `usePageTitle(name)`; the name is dropped when that page
  unmounts. The title is the page's name alone, with no site suffix:
  - a page with a nav row: the row's label; a `/library/...` row reads
    `<label> Library` ("Anime Library", "Person Library"), since the nav
    prints those rows under the Library tab;
  - a page with no nav row: `OFF_NAV_TITLES` in `lib/pageTitle.js`
    ("Dashboard", "Log In", "Settings", "Requests", ...);
  - a page showing one record - the twelve media-type detail pages, the
    three hubs, person, studio, publisher, character, identity, a watch
    order, a season - calls `usePageTitle` with the name its `<h1>` shows,
    and `null` while it loads or after it fails;
  - **a Modify editor open on one record** - the main editor (the twelve
    media types, the three tiers, an option value) and the studio,
    publisher, person, character and identity tabs' own editors - calls
    `usePageTitle(editorTitle(name))`: `✎ <name>` (`lib/pageTitle.js`), so
    the name still shows in a tab cut down to a few characters, and the tab
    reads apart from the record's own page. The name is the record's saved
    one - set when it loads and again from a save's response - never the
    form's, so typing does not retitle the tab. With no editor open the
    route's "Modify Entry" stands;
  - **the fallback**, while such a page loads, when it fails (not found
    included), and on a sub-route such as `/random/anime`: the label of the
    nav row the path lights up (`activeItem`), so `/anime/12` reads "Anime"
    and `/series/4` "Franchise". A path nothing claims reads
    `SITE_NAME`, "CG1618 Tracker" - `index.html`'s own `<title>`, so the tab
    is the same before the bundle runs.

  `usePageTitle` does nothing outside a provider, so a page rendered alone in
  a test needs no wrapper; a test of the title mounts `PageTitleProvider`
  inside its router.
- **`CompletenessContext`** — the Does not exist marks of the media entry
  open on Modify, provided around the editor card from
  `hooks/useCompleteness.js`. `useFieldMark(key)` returns
  `{key, label, marked, toggle}`, or `null` - draw nothing - with no
  provider, for a key outside the type's table, for a field whose condition
  the media entry does not meet, and for a field that holds a value and is
  not marked. `Field` (`markKey`), `MarkableBlock` and `SourcesEditor` read
  it, so the Add page and every non-entry form draw exactly as without it.
  See [admin-pages.md](admin-pages.md#modify-modifyjsx).
- **`RestrictedPrefillContext`** — the form-defaults config, provided by the
  Add and Modify pages, so the Sources editors deep inside each tab prefill
  the names picked on `/defaults`. `usePrefillPicks(mediaType)` returns the
  type's `restricted_prefill`, or `null` (the built-ins) with no provider.

## Theming: light and dark mode

Colours are **semantic tokens** defined in `src/index.css` as Tailwind v4
`@theme` entries that reference runtime variables. Components use the token
utilities; the palette flips by `data-theme`.

The values each token takes in light and dark are in
[design-system.md](design-system.md); this table maps each token to its role.

| Token (utility) | Role |
|---|---|
| `canvas` (`bg-canvas`) | page background |
| `surface` | cards, tables, panels |
| `surface-2` | inset, hover, stripes, sticky sub-headers |
| `surface-3` | pressed / active pills |
| `text` | primary text |
| `text-muted` | secondary text |
| `text-faint` | placeholders, icons, "None" |
| `border` / `border-strong` | hairlines / inputs |
| `brand`, `brand-hover`, `brand-soft` | accent |
| `ink`, `ink-text` | the nav bar (dark in both themes) |
| `danger`, `success`, `warning`, `info` | state hues; tint with `/15` etc. |

In place of a grey or white utility, use:

| Instead of | Use |
|---|---|
| `bg-white` | `bg-surface` |
| `bg-gray-50` | `bg-canvas` on sticky headers that mask scroll-under; `bg-surface-2` elsewhere |
| `bg-gray-100` / `bg-gray-200` | `bg-surface-2` / `bg-surface-3` |
| `text-gray-900`, `-800` | `text-text` |
| `text-gray-700`, `-600` | `text-text-muted` |
| `text-gray-500`, `-400` | `text-text-faint` (`-300` → `text-text-faint/60`) |
| `border-gray-50/100/200` | `border-border`; `border-gray-300` → `border-border-strong` |
| `bg-brand/5` | `bg-brand-soft` |
| `bg-green-50 text-green-600 border-green-200` and similar tints | keep the hue; prefer `bg-success/15 text-success` for new code |

`src/theme-tokens.test.js` scans `src/` and fails on any
`(bg|text|border|divide|ring|placeholder)-(gray|slate|zinc|neutral)-N`
outside the allowlist: `Nav.jsx` / `NavSearch.jsx` (they sit on the ink
surface) and `bg-gray-900/800/700` (deliberate dark overlays over cover art).
The relations canvas passes `colorMode={theme}` to ReactFlow. `--font-sans`
is Noto Sans TC / Roboto, `--font-mono` Fira Code.

## Config catalog (`src/config/`)

| File | Holds |
|---|---|
| `mediaRegistry.js` | `MEDIA_CONFIG`: per type `statusField`, `apiEndpoint`, `navPath`, `statusType` (incl. collection/franchise/series). `statusType` is the status axis — `watch`, `read` or, for `game` and `h-game`, `play` (`statusField: "playing_status"`). `h-comic` (`read` axis), `h-game` (`play` axis) and `hentai` (`watch` axis) are registered like any other type; where they are drawn is decided by the gate below. Source for `endpoints.resource`. `MEDIA_TYPE_LABELS` / `mediaTypeLabel(type)` name a bare type key for display (the character page's groups, the entity libraries' Entry type chips). |
| `navigation.js` | `LIBRARY_MEDIA_TYPE_PERMISSIONS` (the nine ordinary `media_type.*` keys) and `NAV_SECTIONS` (Library mega-panel, `requires` any of that list, its columns Groups, ACG, Reality - Movie, TV Show, Cartoon, Comic - and Entities - Studio, Publisher, Person, Character - left to right; Restricted; Track — Plan and Completions, each `self.list`; Explore — Statistics, `view.statistics`, Seasonal and Future Releases, each any of `LIBRARY_MEDIA_TYPE_PERMISSIONS`, and Random Picker, `view.random_picker`; Extras — Relations and Orders, then Quotes and Memes; then Entry — any of `manage.catalog` / `manage.images` —, Note — any of `manage.resources` / `manage.options` / `admin.authz` / `manage.catalog` / `manage.pipelines`; Resources, System Options, Content Labels, Business Logic, External APIs, Alias Conversion —, System — `manage.pipelines`; Control Center and Data History, then a rule and 待補充 Needs Work and Inbox on `manage.requests`, then a rule and Alias Review on `manage.options` —, Admin — `admin.authz`; Users, Roles and Access Modes, none with a `requires` of its own — and Guide, a tab that is itself the link, dropped for a holder of `manage.catalog` or `admin.authz` (`excludes`)), `activeItem`, `meets(has, needed)` (one permission, or any of a list), `visibleSections(sections, has, canSeeType, hasFeature)` (filters rows as well as sections — Extras carries Quotes and Memes on `feature: "quotes_memes"` and two `requires: "manage.catalog"` rows, Entry's rows each ask their own key, Note's Resources row asks `manage.resources`, its three inventories (System Options, External APIs, Alias Conversion) ask `manage.options` and its Content Labels row carries `requires: ["admin.authz", "manage.catalog"]`, and the Restricted section's H-Comic, H-Game and Hentai rows carry `gatedType: "h-comic"` / `"h-game"` / `"hentai"`, each dropped unless `canSeeType` says yes for its own type; left out, every gated row is dropped, and with them the Restricted tab, which holds nothing else). |
| `statusGroups.js` | `WATCHING_STATUS_GROUP`, `READING_STATUS_GROUP`, `PLAYING_STATUS_GROUP` (Paused and Temp Dropped are Stopped on all three), `AIRING_STATUS_CLS`; plus the picker groups (`STATUS_PICKER_GROUP`, `groupStatusOptions()`) that `components/ui/StatusOptions.jsx` renders as `<optgroup>`s. Filter buckets and picker groups are separate splits of the same vocabulary — and one `STATUS_PICKER_GROUP` map covers all three status axes, because no value means something different between them (Paused is Paused whether you watch, read or play). |
| `entryFlags.js` | The flags each media type's Add and Modify form offers in the marks section: `ENTRY_FLAGS` (type → form keys, in order; every type has its Plan Next and Redo flag, the gated types no `is_pinged`), `ENTRY_FLAG_LABELS` (`is_pinged` **Pin to dashboard**, the three plan-next columns **Plan Next**, the three redo columns **Redo**) and `entryFlagsFor(type)`. |
| `planNextGroups.js` | Size buckets and labels — a hand-kept copy of `app/utils/plan_next_kinds.py`; keep them in sync. `game` and `h-game` have **no** `SIZE_GROUPS` entry (as `anime-movie` has an empty one): there is no count a game groups by, so each Plan tab renders one ungrouped list. Their `ALLOWED_SCOPES` are entry/series/franchise for both `next` and `rewatch`. `h-comic` and `hentai` are absent from `SIZE_GROUPS` the same way, and are queued at entry scope only for both kinds. |
| `fieldOptions.js` + `useConstants.js` | Fallback enum arrays, overwritten in place by `/api/constants` once on mount — but only the arrays listed in `CONSTANTS_FALLBACK`. All eleven game vocabularies are in that map: `PLAYING_STATUSES`, `GAME_TYPES`, `GAME_IS_MAIN` (key `game_is_main`, game and h-game's own `is_main` vocabulary - Main, Remake, Remaster - beside the shared `IS_MAIN`), `COMPLETION_LEVELS`, `GAME_COMPLETION_FLAGS` (`game_completion_flag`), `GAME_ACHIEVEMENT_FLAGS` (`game_achievement_flag`, all_achievements' own - Fully, Yes, No, Inapplicable), `GAME_RELEASE_STATUSES`, `GAME_STOREFRONTS`, `GAME_OWNERSHIP_KINDS`, `GAME_COPY_FORMATS` and `GAME_ACQUISITION_KINDS`. `GAME_ACHIEVEMENT_HINT` is frontend-only: the line the Game form shows under All Achievements to tell Fully from Yes. `PRICE_CURRENCIES` is frontend-only: `game_copy.price_currency` and `game_copy.sell_currency` are free strings on the backend, and both selects offer this list. The seven h-game vocabularies (`H_GAME_PLAYSTYLES`, `H_GAME_LANGUAGE_AVAILABILITY`, `H_GAME_AUDIO_AVAILABILITY`, `H_GAME_H_PRESENTATIONS`, `H_GAME_ART_STYLES`, `H_GAME_H_ART_STYLES`, `H_GAME_PLATFORMS`) **are** in the map, under the `h_game_*` keys `/api/constants` serves only to a session that can see the type, and so is hentai's own `HENTAI_SOURCE_MATERIALS`, under `hentai_source_material`; a hentai also reads h-comic's originality and usefulness lists and anime's `AIRING_STATUSES`. `GENDERS` (a character's gender, `/api/constants` key `gender`) and `PERSON_GENDERS` (a person's, 男 and 女, key `person_gender`) are in the map; so is `CONTENT_RATINGS` (normal, borderline, unrestricted; key `content_rating`), the content rating of a person, studio, publisher and gallery picture, whose labels - Normal, Borderline (15+), Unrestricted (18+) - live client-side in `CONTENT_RATING_LABELS` (`contentRatingLabel`, an unset value reading as Normal), and `contentRatingsVisibleIn(modeKey)` gives the ratings an access mode can be served (normal alone in safe and normal and for an unknown mode, then up to the mode's own); `CHARACTER_ROLES` (Main, Core, Important Supporting, Supporting, Other; `/api/constants` key `character_role`) is in the map too, and serves both a casting's role and a character's own role; `castRoleRank(role)` is the cast-list sort every AniManga detail page uses (that order, no role last). `NEW_CAST_CHARACTER_GENDER` is the per-media-type gender `CastEditor` gives a character it marks (女 for h-comic and hentai, unset otherwise). |
| `formFactories.js` | `freshForm(type)` defaults per form. `defaultGame` and `defaultHGame` start `is_main` on `"Main"` (`GAME_IS_MAIN`, where the other types start on `本傳`). `defaultAnime` starts `is_remake` at `false`, which has no blank. `defaultHComic` starts with `region: ""`, so the form shows no region-only field until one is chosen. `defaultHGame` starts its six multi-choice fields (`dialogue_audio`, `sound_effect`, `h_presentation`, `art_style`, `h_art_style`, `platform`) at `null` - "not recorded", distinct from `[]` - and its nullable boolean `steam_progress_sync` at the `""` tristate. `defaultHentai` carries cartoon's `ep_total` / `ep_fin` pair and no typed `mal_id`: the single-entry Replace, Fill and Replace derive it from `mal_link`. |
| `formFields/fieldMeta.js`, `formFields/index.js` | Field metadata (label, control, option source, coerce) for defaults and autofill. |
| `mediaTypeColors.js`, `namingConfigs.js`, `nameOrder.js`, `adminTabs.js`, `weekdays.js`, `broadcastTimes.js` | Media-type chip classes (one ink chip for every type — colour never encodes a category); name-field order per type on the naming card; the display and sort orders of a name (a copy of `app/utils/name_order.py`); the Add/Modify tab bar; schedule constants. |

## FilterPanel

`components/layout/FilterPanel.jsx` draws a list of FilterDefs (the shape is
documented in `hooks/useLibraryState.js`) as rows of chips, one row per def,
with **Clear all** when the caller passes `clearFilters` and a chip is on,
and **Reset** beside it when the caller passes `resetFilters` — the entity
libraries do while their state is off its default. Clear all empties every
group; Reset puts the caller's opening state back. Within a def the
chosen values OR; across defs they AND (`applyFilterDefs` in
`lib/libraryFilters.js`).

A `set` def may carry a **parent chip**:

```js
{ key, label, type: "set", options: [...], parent: { label, children: [...] }, match }
```

The parent is drawn after `options`, boxed with its children, which are
ordinary values of the same Set and are not repeated in `options` — so
`match` never needs to know the parent exists. Clicking the parent applies
`toggleParentValues(active, children)`: none or some children on → all on;
all on → all off; values outside `children` are untouched. A child chip
toggles only itself, and the parent shows active only while every child is on
(`isParentActive`). The panel reaches that state through the caller's own
`toggleFilter`, one call per child that changes, so any `useFilterState`
caller gets parent chips with no extra wiring. A parent with no children is
not drawn. The character, person and studio libraries use it for
**Restricted** over the gated media types.

A set-type def may carry `optionHint(value)`: the chip's hover `title`. A
def that has one also gets a circled **?** (`fa-circle-question`) after its
label, a button named "What the {label} options mean"; hovering or focusing
it opens a tooltip that lists every option with its hint, so the whole
vocabulary reads at once. The watch libraries' Watch Status uses it to list
the stored statuses each chip includes (`watchStatusFilter` in
`lib/libraryFilterDefs.js`).

A def of type `range` (`rangeFilter` in `lib/libraryFilterDefs.js`) is a
minimum and a maximum over one number: FilterPanel draws two number inputs
(`{label} minimum` / `{label} maximum`, then its `unit`), either bound alone
narrows, both are inclusive, and an item with no number never matches a set
range. Its state is `{ min, max }`, set whole through `toggleFilter`; it counts
as one active filter, and the random picker stores it as that object. The
game library's HLTB Main + Extra and the anime libraries' Runtime are ranges.

An ordinary def may carry `row: "<name>"`: consecutive defs with the same
row are drawn side by side on one line, in def order, with a gap between
them (`FilterRows`); a def with no row keeps a line of its own. The TV show
library puts Airing Type and Region on one row, Airing Type at the left.

A def flagged `advanced: true` is drawn in the **advanced section** instead,
after every ordinary def, behind an **Advanced filters** toggle
(`aria-expanded`) that opens collapsed each time the panel mounts — so every
visit to a library opens on the ordinary filters. While collapsed, the
toggle counts the chips switched on inside it, so a narrowing the viewer
cannot see is never a silent one; Clear all empties those too. An advanced
`set-dynamic` def with no chips is left out, and with none left there is no
toggle. Every media-type library puts its tag filters there (pages.md,
"Library"); the random picker has no advanced section, drawing every def
of its layout in order. The entity libraries put
My Rating there, with Content rating and (on the studio and publisher
libraries) Relation before it, and the character library's Card, Identities,
Appearance and Trait groups (pages.md, "Library").

## The `personal` flag

A FilterDef, SortDef or table column in a library config
(`pages/library/configs/*.jsx`) may carry `personal: true`: its value is the
viewer's own - a field in the server's `LIST_FIELDS`, a plan flag, or
something derived from the viewer's own game copies (`ownership`) - rather
than a fact about the work. `lib/libraryScope.js` holds the dropping:

- `withoutPersonal(defs)` — `defs` without the personal ones.
- `catalogueOnly(config)` — a new config with its personal filter, sort and
  column defs dropped; a `defaultSort` that named a dropped sort becomes the
  first remaining one.
- `libraryConfigFor(config, ownData)` — the whole config with a list of the
  viewer's own, else `catalogueOnly(config)`.
- `resolveSortKey(sortDefs, key)` — `key` when offered, else the first sort's
  key; `useLibraryState` passes its chosen sort through it, so the select and
  the order agree.

`LibraryLayout` calls `libraryConfigFor(config, useViewScope().ownData)`
before anything reads the config, and keys its body on the scope so a sort or
filter state is not carried from one scope into the other. A config marks
the defs it writes inline; the shared factories in `libraryColumns.jsx` carry
the flag already. `FranchiseLibrary`'s own table drops its personal columns
with `withoutPersonal`. `configs/personal.test.js` holds every config to
marking its status-group filter, my-rating sort, and status, my and plan-flag
columns.

## Shared components by folder

- **`components/layout`** — `Layout` (canvas shell: Nav, outlet, footer, toast,
  scroll buttons), `Nav` + `NavSearch`, `ProtectedRoute`, `Toast`,
  `MediaLoadingState`, `LibraryLayout` (search / sort / filters / grid-table
  scaffold of the twelve media libraries), `LibraryToolbar` (the one toolbar
  row every library draws: a search field taking the remaining width,
  `SortControl`, the optional Filters button and the optional grid / table
  `ViewToggle`, then an optional `trailing` node), `SortControl` (the one sort
  control: a "Sort" caption outside the select, plain option labels, and a
  direction button - `aria-label="Reverse order"`, `aria-pressed` while
  reversed, its icon and title saying Ascending or Descending off the chosen
  option's `descending` flag; exported for any list that sorts, and used by
  every library toolbar, the hubs' media tabs and Characters tab and the
  collection hub's member grid), `LibraryTable` (the table every library's
  list view is: hairline rows, mono headers, a pinned header row; columns
  `{ key, header, render(row, ctx), thClass, tdClass, stopPropagation }`, a
  row opening `rowPath(row)` or calling `onRowClick(row)`),
  `EntityLibrary` (the whole page of the four entity libraries: title and
  count, toolbar, filter panel, empty state, grid or table - each page passes
  its list, filter defs, search match, sorts, card and columns),
  `entityColumns.jsx` (the entity libraries' list-view columns:
  `studioColumns`, `publisherColumns`, `personColumns`, `characterColumns`,
  built from `entityNameColumn` - a small thumbnail and the display name -
  `entryTypesColumn`, `countColumn` and `libraryColumns`' `myRatingColumn`),
  `FilterPanel` (the chip panel for a list of FilterDefs, used by
  `LibraryLayout`, the random picker, Picker Defaults and the entity
  libraries; see [FilterPanel](#filterpanel)) with its
  `FilterToggleButton` (the "Filters" button and active-chip count), `libraryColumns.jsx` (column and sort factories:
  `franchiseColumn`, `airingStatusColumn`, `myRatingColumn`, `malRatingColumn`,
  `imdbRatingColumn` (any IMDb field - TV shows and cartoons add one for
  `imdb_series_rating`), `watchButtonColumn`, `readButtonColumn`,
  `planFlagColumn`, `myRatingSort` (a factory: each library passes its public
  score sort and its title order, the two tie-breaks), `malRatingSort`,
  `imdbRatingSort`, `imdbAvgRatingSort` (the same sort labelled **IMDb AVG Rating**, for a TV show's or cartoon's season), `imdbSeriesRatingSort` (**IMDb Rating** - the whole show's), `usefulnessSort`; the factories that read the
  viewer's own value - `myRatingColumn`, the three status buttons,
  `planFlagColumn`, `myRatingSort`, `usefulnessSort` - carry `personal: true`
  themselves, see [The `personal` flag](#the-personal-flag)),
  `GroupedEntryPage`, `CollapsibleCardGrid`,
  `AdminTabBar`, `AdminActions` (every detail page's admin strip:
  a `start` group at the left end and an optional `end` group at the right
  end, which wraps to its own line on a narrow screen and stays
  right-aligned; no caption; `className` sets its outer spacing, `mb-8` by
  default - see [pages.md](pages.md#detail-pages--typepublicid)),
  `FittedName`, `TierBadge`, and the in-page contents:
  `TableOfContents`, `ContentsBar` and `DetailContents` (see
  [In-page table of contents](#in-page-table-of-contents)).
- **`components/hub`** — `HubChrome` (`HubShell`, `GRID_CLS`, `Crumbs` (an
  optional `action` sits at the row's right-hand end),
  `AdminStrip` (`AdminActions` with **Edit** at its left end), `HeroCover`, `Field`, `HubTabs`, `Section`, `SELECT_CLS`,
  `pillCls`) and `HubStates`: the franchise/series/collection hub chrome in
  the archive look. `HeroCover` takes `cover`, the `{ url, focus }` a group
  resolver in `lib/covers.js` returns.
- **`components/cards`** — `FutureReleaseCard`, the card for a title not
  released yet, drawn by the Plan page's future-releases section and by
  Future Releases so the two cannot drift. It fills `MediaCard`'s
  `variant="future"` frame through its `coverBadges` and `meta` props: the
  type at the cover's top left (`futureTypeLabel` - the airing type on
  anime, TV show and cartoon, "Movie" on an anime movie, the type's label on
  the rest, so a hentai reads "Hentai"), the viewer's own franchise
  expectation at the top right for a holder of `self.list` only, Highest in
  the brand tone (`expectationTone`), and the linked platform icons at the
  bottom left. Under the title: the studio on an anime; the exact date and
  the runtime on a movie or an anime movie; the date alone on a TV show (no
  region), a cartoon, a comic or a hentai; the game type and date on a game
  or an h-game; the author and illustrator (`author_plot` / `author_draw`,
  named once when they are one person) and "Next vol." with its JP and TW
  dates - or the release date when no volume is announced - on a manga; the
  author and illustrator with the date on an h-comic; the book type and its
  own upcoming date, else its first release, on a book. An undated title
  reads TBD. `MediaCard` (one card for all twelve types,
  `variant="future"` being the frame above; its status button - drawn for a holder of `self.list`
  (`useViewScope().ownData`), movies included, and absent without a list,
  chip and all - comes from `getCardStatusConfig(type, status)`, which dispatches on the watch / read / **play** axis, and its
  progress line for a game is `hours_played` against `progressEstimate`
  (`lib/gameHours.js`: `hltb_main_extra`, or `hltb_main` when only that is
  recorded), rendered only when at least one of the two exists; for an h-comic it is
  `progressFor(entry)` - pages on JP, chapters on KR, nothing without a
  region; for an h-game, which records no playtime, it is achievements
  earned against the total, drawn only when there is a total; a hentai, one entry being one
  episode, has no progress line, and its meta line is the release year and
  airing status. Every card but `variant="future"` has one look, shared by
  the libraries and the franchise and series hubs' entry tabs: the films, the
  TV show and the games read `CardMeta` and every other type `LibraryMeta`,
  and each type's layout is tabled in
  [pages.md](pages.md#hubs--franchiseid-seriesid-collectionid). On `variant="future"` the status
  select comes from `FUTURE_STATUS_OPTIONS`, keyed on the same axis, and the
  bolt from `BOLT_RELEASE`, which names the column that says a title is still
  unreleased — `airing_status` for the airing types, `release_status` for a
  movie, an anime movie or a game. A type on neither (a book, a manga) keeps
  the status button in place of the select and draws no bolt. A film's select offers Watch When Released
  where the airing types offer Watch When Airs, and its bolt writes
  `release_status: "Released"` and moves the viewer's own `Watch When
  Released` to `Active Watching`, any other status left alone. A movie-format
  anime or cartoon (`airing_type` `Movie`) is marked `Finished Airing`. The
  bolt first asks for the release details the entry is still missing
  (`releaseDetailFields`, `ReleaseDetailsModal`), as the detail page's release
  button does, and writes what was filled in with the release - catalogue
  fields through the catalogue PATCH, `my_watch_day` through `/api/me`. Its outside-score slot — the meta-line figure on anime, manga,
  book and anime movie — reads whichever column
  `scoreField` names, defaulting to `mal_rating`, so a library sorted by an
  AniList figure can point every card at `anilist_rating` instead.
  `variant="credit"` is the library card without the tracker - no progress,
  no status button - drawn by `CompanyCredits` for each entry a studio or
  publisher is credited on: it reads the credit payload
  (`app/services/domain/credit_cards.py`), titles itself by `display_name`,
  and per type (`CREDIT_META`, `CREDIT_CORNER`) shows the cover-corner label
  and the meta line [pages.md](pages.md#studio--studiopublicid) tables; a
  type not listed there reads the library card's meta line),
  `PlatformIcons` (an entry's available `main` access platforms — 動畫瘋,
  Netflix, Disney+ and the rest — drawn as their `lib/sourceIcons.js` icons on
  `MediaCard`'s poster and `DashboardCard`'s chip row; a row with a url links
  to it, one without is faded, a value with no icon is skipped, and regional
  variants sharing one icon — `Toptoon TW` and `Toptoon KR` — draw it once),
  `CollectionCard`, `FranchiseCard` and `SeriesCard` (thin wrappers over one
  `GroupCard` body; each takes `cover`, a resolved `{ url, focus }`, and draws
  the viewer's own rating stamp and expectation chip of the tier only for a
  holder of `self.list`; `CollectionCard` adds its member count through
  `GroupCard`'s `badge` and `children`), `CharacterCard` (one card of `lib/characterCards.js` - a
  character, or one of its identities drawn dashed; the character library,
  the hubs' Characters tab and `/search`'s Characters tab draw it), and `StaffCard`
  (`PersonCard` / `StudioCard` / `PublisherCard` over one shared body — the
  person, studio and publisher libraries and `/search`'s People & companies tab all
  draw it; each carries the entity's `my_rating` as a `RatingStamp`, as the
  franchise and collection cards do; `PersonCard` shows `display_photo_file`,
  the server-resolved photo or fallback cover, positioned by
  `display_photo_focus`, the focus of whichever source won; `StudioCard` and
  `PublisherCard` show `display_logo_file` / `display_logo_focus` the same way —
  the logo or the newest visible credited entry's cover — and fall back to
  `logo_file` / `logo_focus` for a payload without them). Every card crops
  its image at the image's focal point (design-system.md, rule 9).
- **`components/dashboard`** — the per-viewer parts of the dashboard (`/`),
  each one small component asking its own endpoint; which viewer gets which
  is in [pages.md](pages.md#index-dashboard--). `dashboardSections.js`
  holds the choice as pure functions over the session (`isAdminDashboard`,
  `dashboardSections`), so it is tested without a
  render. `DivisionHeader` is the sticky header every dashboard division uses: a
  title, with an eyebrow above it and a count at the right only when the
  division passes them. `DashboardSummary` (pending registrations and
  open requests, `GET /api/dashboard/summary`; `alwaysShow` keeps it drawn
  when nothing waits), `LibraryLinks` with `useLibraryLinks()` and the pure
  `libraryLinkGroups(sections)` (the nav's Library and Restricted rows,
  from `visibleSections`) and `libraryLinkRows(groups)` (those links laid
  out as `LIBRARY_ROWS`: Groups, then Watch, Read and Play below a rule), `RecentlyAdded` (`GET /api/dashboard/recent?per_type=12`, one section per type; `rowsFor`, `cardVisibility` and `sectionsOf` turn "anime two rows, every other type one" into whole rows at each grid width),
  `RecentPipelineRuns` (the latest `GET /api/system/logs` rows),
  `AnnouncementEditor` (add, edit and delete through the announcement
  routes, invalidating `["announcements"]`; the one announcement editor,
  also drawn by `/system`'s Announcement & Notes card), and
  `AdminDashboard`, the admin's own page composed from them.
- **`components/seasonal`** — `CatalogueSeasonGrid`, one season's anime for a
  viewer without a list: a grid of `MediaCard`s, best MAL score first
  (`sortByExternalScore`), with no status split. Both seasonal pages draw it
  in their catalogue version.
- **`components/tracker`** — `DashboardCard`, `BookDashboardCard`,
  `BookTrackerBlock` (the detail-page reading-progress widget; both drive
  the book two-stage arc/chapter cursor via `arcStep` in `lib/bookUnits.js`),
  `ComicDashboardCard`, `GameDashboardCard`, `DashboardTable`,
  `MyTrackerCard`, `MyCopiesEditor` (the edit format of a game's or
  h-game's Copies section, `GameCopiesSection`: `GameCopiesEditor` over a
  draft of the viewer's own copies, saved whole by **Save** through
  `useSaveMyGameCopies` (`PUT /api/me/copies/{media_id}`), which toasts and
  calls `onClose`; a refusal is shown under it with the draft kept, and
  **Cancel** calls `onClose`, dropping the draft), `GameCompletionBlock` (the game detail page's four
  completion selects — game-only columns, so deliberately not folded into
  `MyTrackerCard`, which eight detail pages render (anime, anime movie, movie,
  TV show, cartoon, comic, game, H-Game); manga, book, H-Comic and hentai draw
  their own tracker blocks. It takes its rows as `axes`:
  `GAME_COMPLETION_AXES` by default, and the h-game page passes
  `H_GAME_COMPLETION_AXES` - Completion Level, All Endings, All CG and
  usefulness. The completion axes are columns on the entry: a select for
  `isAdmin` that writes through `onChange` (the catalogue PATCH), a read-only
  `Chip` otherwise. An axis marked `{ personal: true }` - usefulness, a list
  field - follows `canTrack` instead: a select written through `onOwnChange`
  (`/api/me`) for a holder of `self.list`, absent for anyone else),
  `MarkReleaseButton` (the admin actions' release step; with `canTrack`
  false it carries none of the viewer's own fields - see
  `RELEASE_PERSONAL_FIELDS` in `lib/releaseAction.js`), `WeeklySchedule`
  (titled `title (n)`; at the right only its collapse toggle, when
  `collapsible`),
  `ComingNext` (the dashboard's next-season block; its selection is the pure
  `selectComingNext` in `lib/comingNext.js`), `FollowedOrders` (the
  dashboard's followed orders, under Coming Next), `FollowedOrderPanel`
  (what is next from the entry in the viewer's followed orders, under every
  entry detail page's header: the direct next, then the lookahead under a
  dashed "Coming up" rule), `FollowOrderButton` (the Follow / Following
  toggle with the follow's importance picker, `FOLLOW_IMPORTANCE_OPTIONS`),
  `FollowedStep` (one step line shared by those two views; given `listId`
  it adds the skip toggle), `SkipToggle` (the follower's Skip / Skipped mark
  on one step, on the panel and on the order page's guide),
  `RelationsSection` (its optional `onRows` prop is handed every row the card
  loads, so the h-comic page names the hentai its derived animation status
  comes from without a second request), `OrderSection` (its order chips on
  two labelled rows, Custom then Built-in, an empty row not drawn),
  `OrderGuide` (its `typeFilter` prop narrows the steps to one media type and
  keeps their whole-order numbers; the same file exports `MediaTypeFilter`,
  the order page's scope drawn as type pills — toggle pills with **All** on a
  cross-type order, one static selected-style pill on a single-type one —
  and the text-only `MediaScopeLine` the hub tab, the editor and the admin `/orders` page keep),
  `OrderEditor` (steps and parts dragged by a grip, plus a typed
  position box; its move arithmetic is the pure `orderLayout.js` beside
  it, which flattens the drawn blocks into a token stream - one token per step
  and per *empty* part - and turns every move into one `PUT /reorder` body:
  `item_ids`, `section_ids` and every part's `section_positions`).
  The four dashboard cards take a `view` prop (`"card"` | `"list"`). In
  `"list"` they reuse every derivation above their return and render one
  `<EntryRow>` from `DashboardTable` instead of a tile, so the dashboard's
  list view adds no second data path — a media type that gets its progress
  wrong gets it wrong in both views, which is the point. `DashboardTable`
  defines the five columns (Title, Type, Status, Rating, Progress) exactly
  once; a type writing its own `<td>`s would drift out of alignment with the
  others the first time a column changed. Because the four types measure
  different things, every row carries its unit in the Progress cell
  (`12/28 ep`, `97/364 ch`, `4/12 vol`, `44/144 iss`, `62/55 h`) — the column
  is five honest measurements rather than one dishonest one. There is no
  stepper in list view: a one-line row has nowhere to put a control without
  becoming a card again, so tracking stays in card view and on the entry
  page. The mode is chosen in the dashboard's one type-filter bar, is one setting
  for the whole dashboard, and persists per browser through
  `lib/dashboardView.js` (`cg1618:dashboard-view`) — never server-side.
  `MyTrackerCard` and the detail pages' own tracker blocks
  (`BookTrackerBlock`, and Manga's, H-Comic's and Hentai's local ones) show
  only the viewer's own values, so they take `canTrack` - `self.list`, which
  the page reads from `useViewScope().ownData` - and render **nothing** without
  it; with it every control is enabled. The page saves each change through
  `hooks/useOwnTrackerSave.js` (`useStatusToggle` underneath: plan flags to
  `/api/me/plan-flags`, the rest to `/api/me/list`), never the catalogue
  PATCH. `MyTrackerCard` renders its −/input/+ stepper **only when the caller
  passes an `onEpChange`**; a game passes none, so its card shows status, rating and
  the To Replay checkbox alone rather than an inert `0 / undefined` counter
  (`statusLabel` and `rewatchLabel` are what relabel it "Playing Status" /
  "To Replay"). The stepper itself is the exported `EpisodeStepper`, so the
  hentai page, whose tracker fields are its own, puts the same control in
  its own slip. The same rule drops the **Paused at** field: the card renders
  it only when the caller passes an `onTimeFinChange`, which the anime, TV,
  cartoon, anime movie and movie pages do (`pausedPlaceholder` sets the
  movies' `1:10:00`). The field is the exported `PausedAtInput` - a free-text
  input styled as the card's selects (`SELECT_CLS`), saved on blur or Enter
  and only when the trimmed text changed, a blank sent as `null`. It is keyed
  on the stored value, so a position the server cleared (an `ep_fin` step up,
  or becoming Completed) disappears as soon as the response lands. The hentai
  tracker renders `PausedAtInput` in its own slip. `EpisodeStepper` and
  `PausedAtInput` take `canTrack` too and render nothing without it.
- **`ProgressInput`** (`components/tracker/ProgressInput.jsx`) is the typed
  half of every progress stepper: `EpisodeStepper`, `DashboardCard`,
  `ComicDashboardCard`, `BookDashboardCard`, `BookTrackerBlock` and the
  manga and h-comic counters (Seasonal draws `DashboardCard`, so its stepper
  is the same one). Typing edits a draft and saves nothing; the draft is
  committed on blur or Enter — what a phone's Done / Go key sends, beside
  `inputMode="numeric"` (`"decimal"` with `decimal`) and
  `enterKeyHint="done"` — and Escape drops it and shows the saved value.
  Every progress counter passes `decimal`, since every progress count is a
  float; only manga's page of a volume (`vol_fin_page`) does not. The saved
  value is shown through `formatProgress`.
  `onCommit` is called at most once per edit, never with the value already
  saved. An emptied box parses to 0. `limit` (`{field, total, totalLabel}`)
  refuses a value below 0 or above `total` before `onCommit`, with an error
  toast in the server's words - "Episodes watched (13) is above the episode
  total (12).", "Episodes watched cannot be below 0." (`countRefusal`,
  `lib/progressLimit.js`); `EpisodeStepper`, `BookTrackerBlock` and the
  manga and h-comic counters pass it. The dashboard cards leave it out: their
  own handlers refuse the same values with the same toast, and
  `BookTrackerBlock` and `BookDashboardCard` refuse a typed arc number more
  than one past the arc rows ("Arcs read (3) is above the number of arc rows
  (2)."). A refused commit just shows the saved value again. The − / + buttons beside it call
  their handler directly and save at once, with the value `stepUp` /
  `stepDown` (`lib/progressStep.js`) give: the next integer in that
  direction, stopping at 0 and at the total. Add and Modify forms do not use
  it: their fields save with the form, and the save is refused by
  `formCountProblem` (`lib/progressLimit.js`) - a negative count, a book unit's
  negative chapter count, or progress above the total the form displays - as
  a warning toast before anything is sent.
  `GameDashboardCard` is a fourth dashboard card rather than a third arm
  inside `DashboardCard`: that file's `isReading` ternaries serve the
  watch/read pair, and a game's bar is read-only playtime against
  `progressEstimate` - Main + Extra, falling back to Main (achievements when the game reports a total and no estimate exists), so
  there is no progress callback to thread through.
- **`components/info`** — `InfoCard` (+`InfoRow`), `NamingCard`, `GenresCard`, `TimeToBeatCard`, `ScoreBlock`,
  `SourcesCard`, `RatingDistributionBlock`, `AnnouncementBoard`,
  `ClubMembership` (see [Entity components](#entity-components-person-studio-and-character)),
  `RelatedRecords` (`type` "studio", "publisher", "franchise" or "series": the
  record's related records through GET/PUT `/api/{type}/{id}/related`, each
  row a link to its own kind's page with this side's remark; for an admin an
  Edit mode of rows with a remark input and a remove button, plus a
  `ComboBox` over every kind the type relates to - studios and publishers
  together for a company, each option marked `· Studio` or `· Publisher`;
  every franchise, `?limit=2000`, past the list route's default page, for a
  franchise - fetched when editing starts. A row is named by its
  `display_name`, or `getDisplayName` for a list that carries none (the
  franchise list); draws nothing for a reader when nothing is related. What
  differs per type is one `KINDS` entry - title, routes, the kinds it relates
  to - and per offered kind one `CANDIDATES` entry. The same box sits on the
  detail pages, saving through its own Save, and under the franchise, series,
  studio and publisher Modify forms, where `onChange` makes it a part of the
  form: it opens in editing with no buttons, writes nothing, and hands every
  change up as the save's `related` list; the page remounts it (`key`) after
  a save),
  `AffiliatedPeople` (a studio's people from `GET /api/studio/{id}/people`,
  each a person link; nothing at all when there are none),
  `RecordSummaryCard` (one record of any type the Delete page handles - entry,
  group or entity - summarised so that two similarly named records can be told
  apart: its picture, every name it holds, label/value facts, filled external
  links, its `system_id`, and for an entity the entries it is credited on or
  cast in, read from its own `/entries` endpoint under
  `["record-summary-entries", type, id]` and listed newest first, the first
  five by name with type and year, then "+N more". `heading` captions it,
  children are drawn under the facts. What each type shows is
  `lib/recordSummary.js`; the card only draws it. `RecordSummaryOption` is the
  same record as a search-dropdown row: a small picture, the name, and one line
  of other names, type and count).
  `NamingCard` lists the type's name fields (`getNamingFields`) that hold a
  value: a null or blank name gets no row rather than a "—", and with none
  set the card is not rendered at all, on every page that uses it. The
  fields it draws from are an h-comic's own region's name only (JP or KR),
  and a character's, person's, studio's or publisher's four unprefixed
  names — the displayed one included — (`NAMING_CONFIGS.character` /
  `.person` / `.studio` / `.publisher`). Its named export `namingRows(type,
  item)` is the same list as `InfoCard` rows, for the person page, which
  leads its Profile card with the names instead of drawing a Naming card.
  `TimeToBeatCard` is the game and h-game pages' **Time to Beat** card: one
  row of the recorded figures from `timeToBeatFields` (`lib/gameHours.js`),
  and nothing at all when none is recorded.
  `SourcesCard` exports its link row, `SourceLink` (icon, name, external-link
  mark), which `EntityLinksCard` draws its rows with.
  `SourcesCard` reads the entry's `sources` array (server-ordered — access
  rows in `sort_order`/insertion order, never re-sorted client-side), splits
  it into `access`/`reference` sections by `row.kind` - and, on a game or an
  h-game, a **Guides and Notes** section of its `guide` rows (both buckets,
  drawn as the other rows are, with no icon: their names are free text) after Where to Look Up, left out when there are
  none and on every other type (`GUIDE_HEADING`) - titles the access
  section by media type through `accessHeading(mediaType)` — "Where to Watch",
  "Where to Read", or **"Where to Play"** for a game or an h-game — and renders the
  column-backed
  `malLink`/`anidbLink`/`imdbLink`/`comicvineLink`/`openLibraryLink`/`igdbLink`
  props beside the reference rows (`anidbLink` is a hentai's AniDB page, drawn after MyAnimeList as
  "AniDB"), `steamLink` (a storefront, not a reference
  database) beside the **access** rows instead — the access section renders
  for a `steamLink` alone, so a game whose only place to play is its Steam
  page still gets one; a game's `gameExclusive` (its `exclusive_platform`)
  leads the card in an **Exclusive Source** section of its own, above Where to
  Play, with a Font Awesome mark - the PlayStation, Xbox and Nintendo Switch
  brand icons, a desktop for PC, a phone for Mobile; an h-game's `dlsiteLinkJp` / `dlsiteLinkTw` render
  beside it the same way, as "DLsite (JP)" / "DLsite (TW)" — and the tag-field props (`originalSource`,
  `exclusiveSource`) as `Tag` chips above them — except
  an `exclusiveSource` that names one of the `main` access rows, which moves that
  row to the head of its section as "Netflix (Exclusive)" (the icon still looked
  up by the bare name) and is not drawn as a chip too; one no row matches keeps
  its chip. A TV show and a cartoon pass `originalSourceAsAccess`, and their
  `originalSource` is then never a chip: each of its values leads the access
  section after any exclusive row, as "Disney+ (Original)" - the matching
  `main` row, marked, when there is one, and otherwise a plain source row of
  its own with the platform's icon, since the original source vocabulary is
  much wider than the main sources. A movie's and an h-comic's
  `originalSource` stay chips. A manga's and a book's `serializationPlatform`
  is read the same way and is never a chip: each value leads Where to Read,
  marked "週刊少年Jump (連載平台)" - the matching `main` row (its main sources
  draw from the Serialization Platform vocabulary, so a platform normally has
  one) or a row of its own; an entry may name several — one
  component composing from both the `media_source` table and the
  columns/tag fields. The split follows one rule (`app/services/domain/sources.py`):
  a link the system acts on (`mal_link`, `imdb_link`, `comicvine_link`,
  `openlibrary_link`) is a column, and a link that is only ever displayed is a
  `media_source` row ([../data-model.md](../data-model.md#media_source)).
  An `available === false` row still renders (muted, no link) — that state
  means "known not to be there", not "hide this row".
  Each row leads with its site's icon, looked up by exact name in
  `lib/sourceIcons.js` — the favicons are files under
  `src/assets/source-icons/`, bundled with the SPA and never fetched from the
  sites. Only `main` rows and the column-backed links are looked up: an
  Other or Restricted row's name is typed text, so it never gets an icon even
  when it matches one. `Official site` is the one exception to the map: every
  work has its own, so its icon is the entry's cover, passed in as `coverUrl`
  by each detail page — the same `/api/covers/` URL the page already shows,
  cropped to the square, so nothing is stored or fetched twice. An entry with
  no cover leaves the slot empty rather than shrinking the "No Image"
  placeholder into it. A name with no entry — `Cinema`, `Other`, or a
  vocabulary value added later — keeps an empty 16 px slot, so the names in a
  section stay aligned. A new `Platform` or `Reference Source`
  value gets an icon by saving its favicon there and adding its name to the
  map. The icon is what names the site, so no source link carries a `Tag`
  box beside it — the `Tag` chips are only the tag-field row above.
  Those chips wear the same icons: each tag field arrives as one string of
  values joined by ", ", so the card splits it back into one `Tag` per value
  (duplicates across the three fields drawn once), and a value the map knows
  — every `Platform` value in use but `Cinema` and `Other` — leads with its
  site's 12 px icon.
- **`components/forms`** — `FormField` (`Field`, the input classes, and
  `SectionHeader`, which carries its title as `data-form-section` so a test
  can read a form's section order; a `Field` given `markKey` draws the
  field's Does not exist button beside its label and, while marked, the
  greyed mark in place of its input and hint - see `CompletenessContext`),
  `FieldMark` (`MarkButton`, `MarkedValue` and `MarkableBlock`, the mark for
  a block that is not one `Field`: Cast, Units), `CompletenessTier` (Modify's
  tier on Save), `ComboBox` (`onSelect(id, label)`;
  `disabled` makes the input inert and opens no list, `ariaLabel` names the input and `clearLabel` (default "Clear") names the clear button(s); `rankMatches` orders what the typed text matches exact, then prefix, then
  contains, each tier in the order `items` came in — off by default, where
  matches keep the order of `items`; ten results at most, not counting an
  item marked `pinned` — an action rather than a match, such as the cast
  editor's "Create new character named X" — which is filtered like the rest
  but always shown, after the matches),
  `MultiSelect` (two caps that read alike: `limit` is how many options the
  dropdown *shows* — `null` for all — and `max` is how many values can be
  *selected*, a pick past it replacing the oldest; single-value tag fields
  such as `exclusive_source` pass `limit={null} max={1}`; `idleOptions` is
  what an empty box offers, `options` by default — a studio field passes
  `getIdleSourceValues`, the studios of the form's own media type — while
  typed text always searches every option, ranked through `lib/suggest.js`'s
  `rankByMatch`: exact, then prefix, then contains, each tier in the order
  `options` came in, so a most-used-first list stays most-used first inside
  each tier. Text no option equals goes in as a custom value - on Enter, or
  from the `Add "<text>"` row the list ends with while such text is typed,
  the tap target on a phone. Leaving the field drops the typed text rather
  than adding it, so a stray tap away mints no vocabulary value),
  `SuggestInput` (a free-text input over a list of strings: opens on focus,
  narrows as you type through `lib/suggest.js` — prefix matches first, then
  contains, the option already typed left out — and keeps whatever is typed;
  ArrowUp/ArrowDown highlight, Enter or a press picks, Enter with nothing
  highlighted keeps the typed text, the first Escape closes the list and the
  next reaches the caller's `onKeyDown`; it is what replaces a `<datalist>`,
  and the app has none), `SuggestList` (see "Dropdown lists" below),
  `ReleaseDateInput`, `ScopePicker`, `OptionSubTabBar`,
  `OptionCategorySelect`,
  `MyRatingFields` (`kind` = the owner type; the viewer's own **My Rating**
  on the Add and Modify group and entity tabs, plus **Expectation** for a
  tier, held under its `EXPECTATION_FIELD`; renders nothing without
  `self.list`, and only edits the form - the record's own save carries the
  changed values under `rating` (`ratingSaveExtra`, `lib/recordRating.js`);
  the Identity tabs alone send them to `/api/me/ratings` with
  `useFormRatingSaver` after the identity's save),
  `ContentLabelPicker` (one owner-agnostic control for both Add and Modify —
  it takes `owner={{kind, mediaType?, id}}`, `kind` being `entry`,
  `collection`, `franchise` or `series`, or on Add, where nothing has an id
  yet, `ownerType` (the tab), and reads and writes that owner's
  label set through the one URL builder, so the two pages cannot drift;
  `GROUP_SCOPE_NOTES` holds each group tier's footnote - an entry's picker
  passes no `scopeNote` and draws none - and `GROUP_HIDES` the
  wording of Modify's confirm; `LABELLABLE_TABS` exported beside it is the one list of tabs
  that carry labels. Its `required` prop
  draws a gated type's required label checked and locked, and
  `entryLabelKeys(mediaType, keys)` / `groupLabelKeys(kind, keys,
  franchiseType)` - the `content_labels` a save's one request carries - add
  it back to the set; for a collection or series `groupLabelKeys` adds only
  `nsfw`, since no group but a franchise has a required label. `onLoaded` reports the set as loaded, before any
  edit; `labelsAdded(loaded, chosen)` and
  `entryHiddenFromSession(type, id)` are what Modify's Save uses to confirm an
  added label and to report one that hid the entry — see `admin-pages.md`),
  `SourcesEditor` (the one shared editor for every Add
  and Modify tab's `sources` field; produces `access` rows for `main`/`other`/
  `restricted` platform pickers and always-`{kind:"reference", bucket:"main"}`
  rows for the Reference Source dropdown - which never takes a `usage` filter,
  since `usage` is Platform-only; on a game or an h-game two groups of
  `kind:"guide"` rows, **Guides and Notes** (`other`) and **Restricted Guides
  and Notes** (`restricted`) - each row a free-text name, suggesting the
  `Guide Source` common option's values, and an optional link - kept apart from the Other and Restricted Sources
  lists; `showAccess={false}` drops the access group
  outright, which is how a game gets a Sources card with references only;
  `restrictedSources` - `{ prefill, suggestions }`, looked up from
  `mediaType` and the picked prefill (`RestrictedPrefillContext`) in
  `lib/restrictedSources.js` unless passed, which h-comic does for its
  region - offers `suggestions` on the restricted rows through `SuggestInput` and a
  **Prefill suggested** button that adds the missing `prefill` names, without
  restricting what may be typed; `showRestricted={false}` drops the
  restricted group, and the restricted guides with it, which `/defaults` does since it picks those names
  separately. The same file exports `RestrictedPrefillEditor`, one prefill
  pick on `/defaults`: a list of names edited as restricted rows, every
  available name offered),
  `DefaultValueControl` (one field's editor on `/defaults`; for the repeater
  fields — `sources` everywhere, `copies` on game — it renders `SourcesEditor`
  and `GameCopiesEditor` themselves, so the default rows are built in the same
  UI that will show them on the Add form), `BookUnitsEditor` (
  — edits the `book_unit` rows the Add/Modify book tabs send as `units`:
  kind, key, CN/EN name and an arc's chapter count on a row's first line, and
  on its second the unit's JP and TW release dates (free text, marked
  `aria-invalid` when not `YYYY` / `YYYY-MM` / `YYYY-MM-DD`, on every kind)
  and its cover - a `compact` `ImagePicker` with `ownerType="book-unit"` and
  the unit's `system_id`, which attaches through the image library at once,
  so a row not saved yet shows "Cover after saving" instead. A new row's key
  is prefilled as its kind's next key, counted within that kind - "Vol 1",
  "Arc 3" (`nextUnitKey` in `lib/bookUnits.js`) - and a key still in that
  shape follows the row when its kind is changed ("Vol 1" becomes "Story 1");
  a typed key never does. No rating or
  remark, which are each reader's own and set on the detail page;
  `bookUnitPayload` (`lib/payloads.js`) sends a row's own fields only, its
  two dates included and its cover never (the library writes it), and
  `bookFieldsPayload` keeps a row that holds nothing but a date;
  kind choices come from `kindsForType(book.type)` in `lib/bookUnits.js`,
  and previews each row's `unitDisplayKey` placeholder before save. The
  two-stage reading cursor stepper (`arcStep`, same module) lives in the
  tracker components below, not here), `QuoteForm`,
  `QuoteEntryPicker`, `MemeForm`, `MemeOwnerPicker`, `FamilyLineageFields`
  (the franchise | series row every media entry form opens with, wrapped by
  each type's `<Type>LineageFields`. Which franchises it offers is given one
  of two ways: `family`, for the gated types - only the franchises of one
  franchise family, through `inFranchiseFamily`; for all three the
  restricted family, so an h-comic and its hentai adaptation can share a
  franchise and one doujin franchise can hold all three types - or
  `accepts(franchise_type)`, a predicate over the comma-joined franchise type
  (null when untyped): a mainstream type accepts its own franchise type or an
  untyped one - anime `Anime`, anime movie `Anime Movie`, book `Book`,
  `Anime` or `Manga`. With neither, every franchise is offered. Series
  renders only when `seriesItems` is given, so anime movie has none; the
  items come from `seriesPickerItems` (`lib/seriesPickerItems.js`), which
  carries each series' parent as `franchiseId`, and the picker offers the
  picked franchise's series, none while a new franchise is typed, or with
  the franchise blank the series under a franchise it offers - picking one
  of those fills the franchise with its parent. The franchise and series already chosen stay offered whatever
  the rule, so Modify still names them; retyping the franchise drops the
  series),
  `EntityNameFields` (`{ form, update, fields }`: the four name inputs of
  every entity form, each labelled and named "Name (<label>)", as Chinese |
  English then Japanese | Alternative - a fixed layout, so `fields`
  (`STUDIO_NAME_FIELDS`) keeps the en, cn, jp, alt display-name fallback
  order),
  `EntryNameFields` (`{ f, u, prefix, label, names, shows, placeholders }`:
  the name inputs of every entry form and of the collection, franchise and
  series forms (prefix `collection`, `franchise`, `series`), laid out CN | EN, Romaji | JP (or KR),
  Alt full width, whatever order `names` lists them in; a lone name keeps the
  left half, none is marked required, and `shows(key)` narrows the list at
  render time - h-comic passes its region's `showsField`), `MalAnilistScores`
  (`{ f, u }`: the **Scores** section, header included, of anime, anime movie,
  manga and book - MAL rating, MAL rank as text, AniList rating, rank and
  popularity rank, as MAL Rating | MAL Rank, then AniList Rating | AniList
  Rank | AniList Popularity Rank), `EntryFlags` (`{ type, f, u }`: the
  type's flag checkboxes from `config/entryFlags.js`, each with one label
  that is also its accessible name; nothing for a type without flags),
  `FormMarksSection` (the card at the top of Add and Modify holding
  `EntryFlags`, the 待補充 control and `ContentLabelPicker`, each passed as
  a child by the page; draws nothing when given no child), `CoverFields` (`{ f, u, ownerType, ownerId }`: the **Cover**
  section, header included, that closes every entry form; without
  `ownerId` a picked image is kept as `pending_image_id`, which the Add
  page's one request carries as `cover_image_id` - or `image_id` for a
  studio, publisher, person or character - for the server to attach in the
  save's commit), `ChoiceChips` (a
  multi-choice field over a fixed vocabulary as toggle chips, for the h-game
  form's six lists: the value is a list or `null`,
  and two state chips, None and Unknown, set `[]` and `null` outright, so
  "none of these" and "not recorded" stay two answers; the list is rebuilt in
  vocabulary order on every toggle), `QuickPicks` (its single-choice
  sibling, drawn with the same chip classes: one chip per option, the value a
  plain string, a click picks and a click on the pressed chip clears to `""`;
  a value the options do not hold presses nothing. Used for the 男 / 女 chips
  beside the Gender select, a character's own Role, a cast row's role from
  `lg` up, and the 待補充 note's common notes),
  `GameCopiesEditor`
  (the `game_copy` rows a game's or an h-game's Add/Modify tab sends as `copies`, and the
  Copies section's `MyCopiesEditor` sends to `/api/me/copies`; controlled
  exactly like `BookUnitsEditor` — the parent owns the array, every add /
  remove / edit / reorder goes out through `onChange` with `position`
  renumbered 1..n, and the array handed in is never mutated), `ImagePicker`
  (an inline "upload or choose from the library" control: upload
  (`POST /api/images`) and attach (`POST /api/images/{id}/attach`) are two
  separate calls made in sequence, since an image can exist in the library
  with no owner. A brand-new quote or meme has no `ownerId` until first
  saved, so attach is silently skipped in that one case — the upload still
  succeeds and hands back a storage key for the form to persist on save; once
  an `ownerId` exists, an attach failure (an unsupported owner type, or the
  content-label 404) is surfaced rather than swallowed. **Choose from
  library** opens a modal with two tabs. **Library** lists `image` rows
  (opened filtered to Unused, newest first; chips for Unused and Not on this
  machine, a Used on select, a debounced filename search, 60 per page).
  **From an entry** searches entries by title through `useGlobalMediaSearch`
  (`GET /api/search/`, debounced, two characters minimum) and shows only the
  hits with a stored cover, each as its cover thumbnail
  (`thumbUrl(getCoverUrl(...))` in the entry's own focus), title and media
  type. Picking one copies that cover into the library
  (`POST /api/images/from-entry`, `useCopyEntryCover`) and hands the returned
  image row to the same handler as a library pick, so attach, the focus reset
  and an Add form's `pending_image_id` behave exactly as for any library
  image, for every owner type including book units, quotes and memes. A
  failed copy is shown in the modal and changes nothing. The copy is the
  owner's own library image: re-downloading, removing or deleting the source
  entry's cover never touches it, and it is served from `/static/library/`
  like every upload, with no content-label gate, so a cover copied from a
  labelled entry is shown wherever its new owner is (see
  [the decision](../notes/decisions/2026-11-20-entry-covers-are-copied-into-the-library.md)).
  **Remove** is the
  inverse, with the same split: given an `ownerId` it clears the owner's image
  on the server at once (`DELETE /api/images/owners/{type}/{id}/{role}` —
  attachment, mirror column and the file downloaded for the owner) and only
  then empties the form, so the next Replace downloads a fresh cover; without
  one it only empties the form. A downloaded cover's URL belongs to the owner,
  not the picture, and the browser holds it for a day, so when a removed cover
  is replaced the picker refetches it with `cache: "reload"` and versions its
  preview URL. `compact` draws the same three actions on one line - a
  thumbnail and three icon buttons with the same accessible names - for a
  picker that sits among other cells. Given `onFocusChange` (and the current
  `focus`), it also offers **Adjust position & zoom** while it holds an image - an
  outline button in the full picker, a crosshairs icon button with that
  accessible name in the compact one - which opens `FocusPicker`; and every
  way of changing the picture (upload, choose, remove) calls
  `onFocusChange(null)`, because a focus belongs to the picture it was set on
  and the server resets it on every attach and clear for the same reason - a
  form that kept the old value would stamp it onto the new picture on save.
  The compact thumbnail is cropped, so it applies the focus inside a
  clipping frame; the full
  picker's preview is uncropped. A compact picker given `fallback`
  (`{file, focus}`) and no `value` draws that picture in the thumbnail at
  half opacity, alt "Fallback image", with no Remove - it is what the record
  falls back to, shown and never passed to `onChange`. Used by every entry Add/Modify tab, the
  person, character, publisher and studio forms (all with a focus),
  `QuoteForm` and `MemeForm` (without one: those images are drawn uncropped)
  and, compact and without an owner, each `CastEditor` row. No image field is
  typed by hand anywhere), `FocusPicker` (the modal behind Adjust position &
  zoom, in `LibraryModal`'s chrome: the whole image, uncropped, with a marker
  on the focal point; a click or a drag on the image moves it, and the arrow
  keys nudge it by 1% - 10% with Shift - while the marker has focus. Under
  it, a **Zoom** slider (1 to 4 in steps of 0.05), **Zoom out** / **Zoom in**
  buttons (steps of 0.25) and **Fit whole image**, which zooms fully out to
  the letterboxed whole picture. Fit is the step below zoom 1: Zoom out at 1
  fits, and Zoom in or moving the slider leaves fit at zoom 1. Beside it,
  live previews of the image in a 2:3 card and a square, drawn through
  `focusStyle` so they show the zoom and the fit as every page will.
  **Reset to centre** (point, zoom and fit), **Cancel** and **Done**; Done
  hands back the stored string, or null for the centre at zoom 1, through
  `formatFocus`; Escape or the backdrop cancels).
- **`components/ui`** — `primitives.jsx` (see
  [design-system.md](design-system.md#primitives-componentsuiprimitivesjsx)),
  `LazyImage.jsx`, the drop-in `<img>` every image is drawn with (see
  [design-system.md](design-system.md) rule 8), and
  `Sortable.jsx`, the one reorder control every list uses: `SortableList`
  (`ids`, `onMove(from, to)`, `disabled`, `layout="grid"` for a tile grid,
  otherwise the drag is locked to the vertical axis), `SortableItem` (one row,
  rendered as `as`, carrying the drag transform), `DragHandle` (the grip a row
  is picked up by, labelled `Reorder <label>`; ArrowUp / ArrowDown on it move
  the row one place and keep focus on it), `useDragSensors` (the shared
  pointer sensor - a press must travel 4 px before it is a drag) and a
  re-exported `arrayMove`. Built on dnd-kit's pointer events, not native HTML5
  drag - see [design-system.md](design-system.md#reordering-a-list).
  `CastEditor`, `BookUnitsEditor`, `GameCopiesEditor`, `ClubMembership`,
  `WorkImagesEditor`, `NameEntriesSection` and `StructuredSection` use it directly; `ResourceTree`,
  `OrderEditor` and the Fav 3x3 ranked list are not one flat list, so they
  build on dnd-kit's `useDraggable` / `useDroppable` with `useDragSensors` and
  the same ArrowUp / ArrowDown keys - the first two with the same grip and
  label, the ranked list by its whole row, which holds no inputs.
  `FavoriteStar` (`kind`, `item`) is the star that makes a quote or a meme
  the viewer's own favourite, on the Quote and Meme pages and in the notes
  page's Quotes and Memes sections. It renders nothing without
  `hasFeature("favourites")`, writes through `PUT
  /api/me/favorites/{kind}/{id}` (`api/mutations/useMyFavorite.js`,
  `useSetMyFavorite`), and refetches every quote and meme list
  (`FAVORITE_READ_KEYS`).
  `AutoGrowTextarea` is the textarea for a note's short free text - every
  notes section's description, remark and list-item field, and the text
  fields of `QuoteForm` and `MemeForm`, and a Resources item's body. It opens
  `rows` high (2 by default), fits its height to the text on every change, and
  stops at `max-h-80` (or the `maxHeight` class given), past which it scrolls.
  Manual resize is off unless `resizable` is set; then the drag handle shows,
  and once it has been dragged the box keeps that height rather than refitting
  on the next keystroke. The height comes from `scrollHeight`
  rather than CSS `field-sizing: content`, which Firefox lacks. A singleton
  text section's large box keeps its fixed 10 rows and drag handle.
- **`components/modals`** — `AnnouncementModal`,
  `MarkAiringModal`, `ReleaseDetailsModal` (the optional release date /
  broadcast slot / watch day prompt the detail pages' release button opens -
  see `pages.md`, Detail pages), `GroupCreateModal` (the confirmation a
  save shows before it creates a collection, franchise or series it names,
  one group per dialog - editable names, a franchise's types; see
  [admin-pages.md](admin-pages.md), "Creating the missing franchise and
  series"), `GroupMatchModal` (`kind`, `text`, `matches`, `onUseExisting`,
  `onCreateNew`, `onCancel`: before that dialog, the existing groups of the
  tier sharing a name with the new one, each with **Use existing** - a
  series with its franchise, a franchise with its type - and **Create new**
  and **Cancel**), `CastCreateModal` (`characters`, `onConfirm`,
  `onCancel`: a save's question about the new characters in its cast -
  **Quick create**, or **Fill in details**: one form per character, gender,
  remark and four names, "n of N", **Back** / **Next** / **Create and
  proceed**, and **Quick create the rest**; see
  [admin-pages.md](admin-pages.md), "New characters in the cast"), `DuplicateWarningModal` (the "Potential Duplicate" question an
  Add or Modify save asks: the matching media entries with franchise and
  season, Proceed Anyway or Cancel, in `ConfirmModal`'s chrome; see
  [admin-pages.md](admin-pages.md), "The duplicate warning"),
  `ConfirmModal` (a yes/no question in the same chrome - `title`, body as
  children, `confirmLabel`, `danger` for a destructive confirm, Escape
  cancels; the Resources page's delete prompt, Disable on `/users`, and the
  request inbox's delete and its Done / Decline response prompt, which puts
  a textarea in the body),
  `OnceLinkModal` (a one-time link the server has just minted, in the same
  chrome - `title`, explanation as children, `link` in a read-only field,
  `expiresAt`, a **Copy link** button through `copyTextToClipboard`
  (`lib/clipboardImage.js`), and the line that it is shown only once; Escape
  or Close dismisses it; `/users`' reset link),
  `RequestModal` (files or edits a request - see [Requests](../systems/requests.md)),
  `LogDetailsModal` (a Data Control Log row's operations, in the same chrome
  - `log`, `onClose`; reads `GET /api/system/logs/{id}` and tables each
  operation's trigger, time, duration and status, with its error and stored
  details beneath it (`lib/logDetails.js`); its `LogStatus` and `LogTrigger` are
  the log table's own cells; see [admin-pages.md](admin-pages.md)).
- **`components/requests`** <a id="requests"></a> — requests and reports
  ([systems/requests.md](../systems/requests.md)).
  - `RequestModal` (in `components/modals`) is the one form for a request,
    in `ConfirmModal`'s chrome. Filing from a page it takes `target`
    (`{type, id, label}`, shown read-only) and `pagePath` (sent, not shown);
    the general form has no target and offers a page-address field when the
    kind is a bug. With `request` it edits: kind and target are read-only, and
    it PATCHes `description` and `remark` only (an emptied remark is sent as
    null). Kinds come from `useConstants().request_kind`, labelled by
    `lib/requests.js`. A refusal (409 at the open-request limit, 422) is shown
    inline in the server's words and keeps the draft.
  - `ReportProblemButton` (`targetType`, `targetId`, `targetLabel`) — the
    small mono "Report a problem" text button. Drawn only when
    `has("self.requests")`; opens `RequestModal` on that target with
    `page_path` = the current pathname and the data-error kind. It sits at the
    right-hand end of the breadcrumb row on the twelve media detail pages and
    the five entity pages, and in `Crumbs`' `action` slot on the three hubs -
    the one header row every viewer sees, since the dashed admin strip is
    `manage.catalog` only. The placement is provisional, pending the owner's
    design; moving it means moving those call sites, not the component.
  - `RequestTarget` — one table cell's "what it is about": a link through the
    target's `nav_path`, plain text when there is none, the stored
    name plus "(deleted)" once the target is gone, the page address when there
    is no target.
- **`components/needs-work/`** — 待補充 Needs Work.
  - `NeedsWorkBadge` (`ownerType`, `ownerId`) — the danger `Chip` reading
    待補充 and the note while the owner is marked, a dashed **+ 待補充**
    `Chip` while it is not; either opens a popover (`role="dialog"`,
    closed by an outside click or Escape) holding `NeedsWorkControl` and a
    link to `/needs-work`. Drawn only when `has("manage.requests")`, once
    the mark is read; for anyone else it sends no request. Placed before
    `ReportProblemButton` on the fifteen owner pages.
  - `NeedsWorkControl` (`ownerType`, `ownerId`) — the checkbox and note
    field for a saved owner, in the badge popover; the checkbox is labelled
    just 待補充. Saves on its own: PUT on tick and on Save note, DELETE on
    untick. Drawn only when `has("manage.requests")`.
  - `NeedsWorkAddField` (`value`, `onChange`) — the controlled field of a
    form, on Add and in the Modify marks section, `value` being `{flagged,
    note}` (`EMPTY_NEEDS_WORK` when unmarked); writes nothing - the save's
    one request carries it as `needs_work`, Modify's only when the form
    changed it. Drawn only when `has("manage.requests")`.
  - `NeedsWorkNoteInput` (`value`, `onChange`, `id`) — the note field the
    other two and the Needs Work page's Edit note share: `QuickPicks` over
    the `Needs Work Note` option values (`useNeedsWorkCommonNotes`), and a
    `SuggestInput` offering the same values and nothing else. `id` is for a
    caller that labels it with its own `<label>`; without one the field is
    named "Needs Work note".
  - `CountryInput` (`components/forms/CountryInput.jsx`; `value`,
    `onChange`) — a studio's Countries field: a `MultiSelect` suggesting
    the `Country` common option values (`useCommonOptionValues` in
    `api/mutations/useCommonOptions.js`), with no chip row. The value is
    comma-separated text, like every tags field's form state
    (`lib/countries.js` turns it into the posted list, `null` when empty). A
    typed country outside the list is kept as typed. A publisher's single
    Country field (`PublisherFields` in `pages/add-tabs/PublisherAddTab.jsx`)
    is a `SuggestInput` over the same values, storing what is typed.
- **`components/plan`** — `PlanKindToggles`, `SizeGroupControls`,
  `PlatformGroupSelect` (the picker that files a queued game or h-game under
  a platform group, PATCHing its plan row through `usePlanPlatformGroup`;
  the Plan page's card and the detail pages draw this one control) and
  `PlanPlatformGroupField` (the game and h-game detail pages' "Platform
  group" field: the viewer's own `next` row found in `usePlanNextRows`,
  drawn only while the entry is queued and the row is loaded). The detail
  page passes it to `MyTrackerCard` as `watchNextGroup`, which the card
  draws after its Play Next toggle.
- **`components/resources`** — `ResourceTree` (the `/resources` tree: nested
  collapsible groups, items, and for a manage.catalog holder every add, edit,
  delete and move control, sharing drag state through a context) and
  `ResourceText` (one item body as plain text with its whitespace kept, every
  http(s) URL in it a link to a new tab, nothing interpreted as markup).
- **`components/picker`** — `ModeStrip` (the random picker's Franchise-plus-types strip: links on `/random`, buttons with an unsaved dot on `/random-defaults`) and `PickerWeights` (the picker's Weights tab, rendered from the tables in `lib/pickerWeights.js`).
- **`components/relations`** — `RelationGraph`, `RelationNode`, `FanEdge`,
  `ConnectPopup`, `EdgeInspector`, `NodePanel`, `RelationForm`,
  `RelationTypeFilter`. `RelationGraph.jsx` also exports `tokenColor(name)`,
  the hex behind a theme token read off `<html>` (React Flow's arrowhead
  markers cannot resolve `var(...)`); the choice graph uses it too.
- **`components/game-choices`** — a game's choice graph
  ([systems/game-choices.md](../systems/game-choices.md)). `ChoiceGraphCard`
  (the 分歧 Choices slip on the game and h-game pages: a still preview of the
  main story fitted to view, the endings count over every group, "View all",
  "Open page", and "Add the first block" for a manage.catalog holder on an
  empty graph), `ChoiceGraphModal` (exports `ChoiceGraphWorkspace`, the whole
  graph filling its container - a Main story tab and one per group, pan,
  zoom, minimap, a left drawer for the selected item or connection with the
  admin's edit actions and the viewer's own mark, and a right rail of
  collapsible Starts and Endings lists with "Show in graph" - and, as its
  default, that workspace in a popup; `pages/detail/ChoicesPage.jsx` draws the
  same workspace as a page),
  `ChoiceGraph` (drawing only: the rows in, positions and sizes from
  `lib/choiceLayout.js`, every gesture out through a callback; `toFlow` maps
  a block to a `block` React Flow node and a choice or a condition to a
  `pill` one, and the layout's arrows to React Flow edges, and
  `connectionIntent` reads a drag from one item's bottom handle onto
  another's top handle as a connection), `ChoiceNode` (one block,
  content-sized, with its whole description and note, a start or ending icon
  and the save badge), `ChoicePill` (one choice or condition, a pill with its
  type's icon), `ChoiceEdge` (a plain arrow; a return is dashed and stepped),
  `ChoiceNodeField` (`ChoiceNodeSelect` and `ChoiceNodeName`, a save's
  `choice_node` field in `StructuredSection`), `useChoiceGraphView` (the
  graph query plus the viewer's saves from the page's `NotesProvider`,
  through `useOptionalNotes`) and the pure helpers in `choiceGraphData.js`
  (`ITEM_TYPES`, `BLOCK_KINDS`, `itemType`, `blockKindLabel`, `isBlock`,
  `itemLabel`, `itemsOfGroup`, `groupGraph`, `edgesFrom`, `edgesInto`,
  `savesByNode`, `saveLabel`, `marksByNode`, `endingCounts`, `blocksOfKind`,
  `itemsByLabel`). `testGraph.jsx` holds the component tests' shared graph
  and stubs.
- **`components/charts`** — `BarChart` (div-based, vertical).
- **`pages/notes`** — `NotesContext.jsx` holds the data (`NotesProvider`,
  `useNotes`): it fetches the registry and the rows, owns the mutations, and
  dispatches a section on its shape. Its value also carries `notes`,
  `ownerType`, `ownerId` and `reloadNotes`, for a card outside the notes
  layout that reads the page's rows - the choice graph badges its blocks with
  the viewer's saves and reloads them after deleting an item.
  `useOptionalNotes()` is `useNotes()` that answers null outside a provider,
  for a component that may sit on a notes page or off it. `NotesTemplate.jsx` holds the layout —
  `NotesBlocks` (every card, minus `hideGroups`; `beforeGroup` maps a group
  key to something that is not a note, drawn as a sibling just before that
  group's card - never inside it, so the card's count and collapse stay the
  registry's - and after the cards while the notes load or when the owner has
  no such group), `NotesGroup`
  (one group's sections with no card, for a screen placing it elsewhere) and
  the default export that wraps a provider around blocks. The split exists for
  the game detail page, which renders 待辦 Todo in its Progress slip and the
  rest at the bottom: two `NotesTemplate`s would be two fetches of the same two
  endpoints on one page.
  **Who may write a section is the provider's, not a prop.** Each section's
  `scope` names the permission its writes need (`writePermissionFor`):
  `manage.catalog` for a catalogue section and for the external Quotes and
  Memes, `self.personal_notes` for a personal one. The provider asks the
  viewer's `has()` and hands each section component `canWrite`, which gates
  its Add, Edit, Delete, reorder grips, inline selects and group-order grips
  (per row in a mixed section, below).
  The admin holds neither key, so no section draws it a control, and a
  `user` writes its own personal sections and reads the catalogue ones. The series' and franchise's
  rows shown on an entry (`GroupNotes`) are drawn with `canWrite` false, and
  their memes by `GroupMemeRows`, which draws no write control and the
  favourite star as a read-only mark.
  `NotesTemplate` and `NotesProvider` take no admin flag, and nor do the
  `*Notes.jsx` wrappers.
  **A game's Not needed marks are props, not registry.** The detail pages
  pass the marked keys as `hiddenSections`, dropped with the `hidden`
  sections before layout. The Modify tabs (`GameNotes`, `HGameNotes`) pass
  `notNeeded`, `onNotNeededChange` and `notNeededBusy` from
  `useNoteSectionMarks.js`, over the form's `not_needed_sections`, which the
  form's Save writes, and the provider hands each card a
  `{ marked, onToggle, busy }` through `SectionCardProvider`'s `notNeeded`,
  which `SectionCard` draws as `NotNeededToggle` in its header;
  `MarkEmptySectionsButton.jsx` sits above the cards. See
  [systems/notes.md](../systems/notes.md#not-needed-sections).
  **A `mixed` section gates each row by its kind** (`rowAccessFor`). The
  sections listing marks thirteen catalogue sections `mixed` - 優點, 缺點,
  優缺點, 武器&裝備, 道具, 收集物, 敵人, 角色 (`characters_guide`), 地理,
  配裝&流派, 隊伍組成, 攻略資源 and Resources - and each row carries
  `personal`. Which kind a viewer
  writes is fixed by `manage.catalog`: its holder writes catalogue rows,
  anyone else holding `self.personal_notes` its own personal rows, never
  both. So the provider hands such a section `canWrite` (Add) for either,
  and three per-row rules the components read where they used `canWrite`
  per row: `canEditRow(note)` (Edit, Delete, a quick edit) - a personal
  row for `self.personal_notes`, a catalogue row for `manage.catalog`;
  `canMoveRow(note)` (the reorder grip) - the rows of the kind the viewer
  writes; and `canAddUnder(note)` (a hierarchical row's Add under) - any
  row for a personal writer, a catalogue row only for a catalogue writer,
  since the server refuses a catalogue row under a personal parent. Outside
  a mixed section all three are `canWrite`. A mixed section's rows are
  handed over catalogue rows first and the viewer's own after, each kind in
  the order it arrived (`catalogueFirst`), so every group drawn from them
  holds its catalogue rows first. A reorder sends only the ids of the rows
  the viewer may move - `PATCH /api/notes/reorder` renumbers that kind
  alone - and `withSectionOrder` puts the named rows back into the places
  they held, so the other kind never moves on screen. A personal row
  carries a **Mine** chip (`MineChip` in `ui.jsx`, the ink `Chip`). The
  look is **provisional UI**, pending the owner's design.

  A section flagged `kind_choice` (優點, 缺點, 優缺點) lets a holder of both
  `manage.catalog` and `self.personal_notes` write and move rows of both
  kinds (`choosesKind`). `TextLinksSection` draws it as a **Public** group
  then a **Personal** group, each under the in-card group heading
  (`groupHeadingCls` from `kindGroups.jsx`), a group with no rows left out,
  and each with its own reorder, which sends `personal: false` or `true` to
  `reorderNotes`. The add and edit forms carry `KindChoice` (`ui.jsx`, a
  Personal / Public pair), Personal on a new row; on edit it is offered on
  the viewer's own rows - every personal row, and a public row whose
  `author_id` is `useAuth().userId` - and a changed kind saves through
  `onSwitchKind`, which writes changed content first and then calls
  `switchNoteKind` (`PATCH /api/notes/{id}/kind`). No Mine chip there: the
  Personal heading says it.
  **Personal values on catalogue rows are marks, gated apart from the
  section.** A field the registry marks `personal` (an item's collected and
  collected amount, an enemy's beaten, an ending's completion, a stat's
  Mine, a mod's status) and a section's `personal_status` (each song's and
  each song list's status) are the viewer's own. The provider hands each
  section `canMark` - `has("self.personal_notes")` and, for every value
  `granted` by a feature, `hasFeature(name)` - and two handlers: `onMark(id,
  values)` (`PUT /api/notes/{id}/mark` through `api.markNote`, then a
  reload) and `onNgReset()` (`POST /api/notes/ng-reset` for the owner through
  `api.ngReset`, then a reload and a success toast with the cleared count).
  A value the viewer lacks the feature for never reaches the page: the
  sections listing leaves it out. `hasFeature` lives on `useAuth()`
  (`contexts/AuthContext.jsx`) and is a membership test on `/me`'s
  `features`.
- **`pages/notes/sections`** — one component per note shape (`TextSection`,
  `TextLinksSection`, `EpisodeTextSection`, `NameLinksSection`,
  `MusicTrackSection`, `QuoteSection`, `MemeSection`,
  `NameEntriesSection`, `StructuredSection`) plus `ui.jsx` chrome. The hidden
  `music_status` shape has no component: `NotesProvider` drops every section
  the registry marks `hidden` before layout, counting or rendering sees it.
  `MusicTrackSection` serves all four song lists (OP, ED, 插入曲, OST): song
  name; Song Type on OP and ED only, a `SuggestInput` over the section's
  `kind_category` values ("Song Type") starting on `default_kind`; the
  the episode; titled links; and a remark. Save stays inert on a row carrying
  nothing but its prefilled type, and on a link title with no URL - the
  server's rules, mirrored. The **per-song status** is not in the form: it is
  the viewer's own, drawn on the row as a compact select over `statuses`
  (blank clears it) for a viewer who may mark (`canMark`), and as a tag for
  anyone else; a change calls `onMark(song id, {status})`. The **list status**
  sits in the card header (`SectionCard`'s `actions`), and a list carrying one
  opens even with no songs (`openWhenEmpty`), as does the 音樂 Music group card
  around it: a compact mono `<select>` over
  `type_statuses` for a viewer who may mark (`canMark`), a
  `brandTagCls` tag for anyone else. Its value
  is the viewer's own status on the `music_status` row whose `kind` is the
  section's key, which the provider hands in as `typeStatusNote`; a change
  marks that row (`onMark(row id, {status})`). Every anime is created with
  its four rows; a list with none reads `type_status_default` as a tag,
  since there is nothing to mark. A viewer without the `music_status`
  feature is sent no `type_status_section`, so no list status at all. The
  provider also fetches the values of every category a
  section names (`kind_category`, `link_text_category`) or one of its
  structured fields names (`option_category`) from
  `GET /api/options/{category}?scope=<owner type>` once per page and passes
  them as `optionValues`; a category that fails to load is an empty list.
  **Titled links** (`LinkPairs.jsx`, pure helpers in `linkPairValues.js` -
  not `linkPairs.js`, which Windows would resolve for `./LinkPairs`) are the
  one link editor and read view of every notes section: `TextLinksSection`,
  `NameLinksSection`, `EpisodeTextSection`, `MusicTrackSection` and every
  `links` field of `StructuredSection`. `LinkPairsEditor` is a repeatable
  row of an optional title above a URL - stacked at every width, the title
  at full width, because a title is usually the longer of the two - the
  title a `SuggestInput` when the caller passes `textOptions` (a song's
  "Song Source") and a plain input when it passes none; `LinkPairPills`
  draws each stored link as a `LinkPill` labelled with its title, falling
  back to the host. A titled link (`LinkPill titled`) reads as body text -
  `text-sm` in the body face - and wraps instead of being cut to a fixed
  width, since a link with a title is usually the whole entry; an untitled
  one stays the small mono host tag. A stored
  URL string reads as a link with no title. Every section holds Save back
  while a title has no URL. `NameEntriesSection` renders the `name_entries` shape — a titled
  list whose items are each `{type: "text" | "link", value, label}` stored in
  the note's own `entries` column, never in `links` — and offers a kind
  dropdown built from `section.kinds` when the registry declares any. **No
  section uses it today**, but the component stays, because rows written in
  that shape are still in the database and a later section may want it.
  `StructuredSection` renders the `structured` shape, and is the one
  component here that does not know its own fields: it builds both the form
  and the read view from `section.fields`, the spec the backend registry
  serves. A field naming a `column` is sent at the top level of the payload
  and one naming none inside `fields`, which `fromNote` and `toPayload` are
  the only places to know. A `singleton` section loses its Add button once
  it holds its row, so that row changes by Edit; no structured section is a
  singleton today, but the rule stays with the component. It owns its own
  drag-to-reorder, because it orders a tree and groups rather than a flat
  list, and an inline
  `quick_edit` input that saves on blur without opening the row. A field
  naming `shown_when` is left out of the form and the read view while its
  steering field (read as its default when blank) holds anything else
  (`shownFor`), and a `view_hidden` field is never drawn on the read view. A
  field naming `view_labels` is read only while it holds one of the values
  named, as that value's label, last on the row's line and pushed to its
  right end (`ml-auto`) - NG Reset's "Won't Reset" on a `no` row. A
  section carrying both `amount_collected` and `amount_total` reads them as
  one unlabelled `collected/total` value (`AmountPair`): for a viewer who may
  mark, − and + around the collected half, which is an input that marks on
  blur, followed by `/total`; for anyone else one tag, a blank half reading
  `–`. − and + step by the media tracker's rule (`lib/progressStep.js`): to
  the next whole number, − stopping at 0 and + at the total when the total
  is a number, a blank read as 0; on a collected amount that is not a number
  both are disabled. In both forms a closed select and the two amounts
  carry their name in a column to the input's left (`labelledInForm`,
  `data-form-label`), since a value such as "yes" does not say what it
  answers; every other input carries its name as its placeholder only. **A
  `personal` field is never part of a catalogue save** (`catalogueFields`):
  a catalogue write never sends one, and the not-empty rule never counts
  one. **Both forms carry them all the same**, for a viewer who may mark, so
  a form holds everything its row shows - an item's collect status and
  collected amount, an enemy's beaten, a stat's Mine, an ending's
  completion, a mod's status - subject to `shown_when` like any field. The
  **create** form's values that differ from their default go through
  `onCreate(payload, marks)`, which posts the row and then puts the mark on
  the row it got back (`draftMarks`); the **edit** form's values that differ
  from what the row read go through `onUpdate(id, payload, marks)`, which
  PATCHes the row and then PUTs the mark, a value emptied in the form sent
  as null to clear it (`editMarks`). With nothing personal changed, neither
  passes `marks` and no mark is written. A viewer who may not mark gets
  neither form's personal fields. A saved row's personal values are also
  drawn on the read view, by
  `PersonalValue`, as a **provisional UI** pending the owner's design: for a
  viewer who may mark (`canMark`), a closed select (a blank option clears
  it) that marks on change, or a short text input (the `quick_edit` one for
  Mine) that marks on blur, each sending only its own key through `onMark`;
  for anyone else, a select's value as a tag and free text as a labelled
  tag. Two statuses are the exception (`STATUS_TOGGLES`): a collect status
  (`collected`) on "not collected" or "collected", and an ending's status
  (結局 Endings' `status`, told from other sections' `status` by offering
  "not yet" and "reached") on either of those, are each a button that flips
  to the other; any other status ("fully collected", "skip", "skipped")
  reads as a tag for everyone, changed in the edit form, which keeps the
  select for all of them. A personal textarea (角色 and 敵人's My Remark) is drawn under the
  row's bodies instead, by `PersonalRemark`: the label over the text with
  its line breaks kept, and nothing when it is blank. It is read only on the
  row and written in the edit form. **A viewer who may mark a row but not
  write it** still gets its Edit (not its Delete): the form holds only the
  personal fields (`personalSection`), and Save sends the values it changed
  through `onMark` alone (`saveMarksOnly`), nothing when none changed. So a
  `user` sets its own values on rows it cannot edit, inline or through
  Edit, and a catalogue writer edits the row and its own values through
  Edit. A
  section holding `collected`, `amount_collected` or `beaten` (武器&裝備,
  道具, 收集物, 敵人 - the keys are named in the component, since the
  registry's `ng_resets` is not served) carries an **NG reset** button in
  its header for a viewer who may mark, also provisional: it asks in place -
  "Clear my collected and beaten for this game?" with Reset and Cancel, no
  browser dialog - and Reset calls `onNgReset`, which resets the whole
  owner, not one card. Personal values and the NG reset work on a mixed
  section's personal rows as on its catalogue rows. In a mixed section a row
  takes a grip only when `canMoveRow` passes it, a move's indexes count
  those rows alone and the rows it steps over keep their places
  (`movedAmong` in `groupedRows.js`), and a group's grip shows only when
  every row of the section is the viewer's to move, since a group move
  renumbers them all; `useRowReorder` in `ui.jsx` applies the same rule to
  a flat shape (Resources). For a
  `hierarchical` section it also draws the tree: an Add button per row opening
  a draft that carries that row's id as `parent_id`, children indented behind
  a rule, and a move - among a row's own siblings only - that flattens the
  whole tree depth-first (the reorder
  endpoint takes ids naming exactly the section, so a sibling-only payload is
  refused). It serves every `structured` section - thirty-two of them, most
  of the game guide cards, the 劇情列表&任務 sections, 存檔 Saves and both 亮點
  Highlights; `docs/systems/notes.md` lists each one's spec. A free-text
  `select` naming an `option_category` renders as a `SuggestInput` over that
  category's values (the provider's `optionValues`) and stays free text. Two registry
  features are rendered here and named nowhere else: a `names` field gets
  `NamesInput` (several free-text names, suggesting `nameSuggestions`, or the
  names of the owner's rows in a `suggest_from` section) - and a
  `choice_node` field gets `ChoiceNodeSelect` in the form and a "{label}: {item
  title}" tag in the row, from `components/game-choices/ChoiceNodeField.jsx`,
  reading the owner's id from a context the component sets from its `ownerId`
  prop - and a
  section with `group_by` reads as one group per name (`groupedRows.js`), the
  groups reorderable by the grip on each header (drag, or ArrowUp / ArrowDown)
  through `onGroupOrderChange` - every group grip disabled until the owner's
  save settles. A row there can sit in two groups, so the rows are not
  reorderable in the grouped view; a **Group by** toggle in the card header
  (remembered per section in the browser, like the one below) switches to the
  flat list, where they are. The
  provider passes both in from the owner page; `NotesContext` also drops a
  section whose `owner_where` the owner row fails (`ownerMatches`). A section
  with `groupable_by` gets a **Group by** toggle named after that field -
  *Group by type*, *Group by tier* - (`SectionCard`'s `actions`) over the same grouped view, one group per `select` value, except on an
  `always_grouped` section (the three grouped by `group`), which draws no
  toggle and is always grouped; its
  groups and rows move by their grips - a row only within its own group
  (`movedRow` in `groupedRows.js`) - and each move goes to `onReorder` as the
  section's whole row order, grouped - nothing else stores the group order.
  A section both `hierarchical` and `groupable_by` (地理 Geography) groups its
  top-level rows, each drawn with its whole subtree (`groupRoots`,
  `movedTreeIds` in `groupedRows.js`), and the form leaves the group field out
  for a child row, since only a top-level row carries one.
  `TextLinksSection` draws a native "Move to…" `<select>` beside a row's Edit
  and Delete when the section serves `move_targets` (the 待辦 buckets); picking
  one PATCHes the row's `section`, and the backend appends it to the end of
  the new section.
  `NotesTemplate`'s `SHAPES` map covers every stored shape but the hidden `music_status`.
  Every list section shows its first three rows and folds the rest behind
  "Show all (N)" - `useEntryCap` and `ShowAllToggle` in `ui.jsx`, one hook
  and one control shared by all of them rather than a copy per shape. The row
  being edited is never folded away, and a new row's form is not in the list
  at all: every Add opens it in `DraftPopup` (`ui.jsx`), a non-modal dialog
  docked at the bottom right that leaves the page behind it usable, so text
  can be copied from the rows into it (see `docs/systems/notes.md`, "The
  draft popup"). `StructuredSection`
  caps top-level rows, or each group of a grouped section - whose groups are
  capped to the first three too, behind "Show all groups (N)" (`ShowAllToggle`
  with `noun="groups"`). Every list section
  is also reorderable by a viewer who may write it (`canWrite`), the same way: a `DragHandle` per row (none
  on the row being edited, none while there is only one row), each move sent
  to `onReorder` as the section's whole order for `PATCH /api/notes/reorder`
  (in a mixed section, the whole order of the viewer's kind of row),
  applied on screen at once through the provider's pure `withSectionOrder`,
  and the section's grips disabled until the save settles. The flat shapes
  share `useRowReorder`, `ReorderList`, `ReorderRow` and `ReorderHandle` in
  `ui.jsx`; a grip is labelled by `noteLabel` (the row's name, locator, text
  or first link). The rules are in `docs/systems/notes.md`.
  A named group header - `GroupBlock` in `StructuredSection` (a
  `groupable_by` section, the grouped tree, a `group_by` section) and a
  Resources group heading in `NameLinksSection` - renames its group through
  `GroupName` (`ui.jsx`): a pencil labelled "Rename group <name>", shown when
  the section was given `onRenameGroup` and the viewer may edit any row of the
  group (`canEditRow`), turns the name into an input labelled "Group name",
  prefilled; Enter or leaving it saves the trimmed value, Escape cancels, and
  a blank or unchanged value sends nothing. The nameless group and Resources'
  "Other" carry none, and the group's drag handle stays beside it. A
  `kind_is_group` section's group heading (Resources, Easter Eggs;
  `KindGroupHeading` in `kindGroups.jsx`) is set like a structured group
  header, `text-sm font-medium text-text`, not as the small faint caption
  (`groupHeadingCls`) the Public / Personal headings use. The
  provider's `onRenameGroup(section, from, to)` sends one
  `POST /api/notes/rename-group` and reloads the rows; on a `group_by`
  section, whose renamed order arrives with the entry (`groupOrder`), it also
  invalidates the entry's `["media-item", ownerType]` query when the page has
  a query client.

## Dropdown lists

Every type-or-choose input opens the same list: `SuggestList`, with
`SuggestItem` for an option and `SuggestNote` for a line that is not one
("No matches found", "Loading entries to search from…", a "will be created
as new" hint), and `SuggestAction` for the label of a row that acts on the
typed text, all from `components/forms/SuggestList.jsx`. Its users are
`SuggestInput` (among others, the notes Song Type and song-link label
inputs), `ComboBox`, `MultiSelect`, the notes `NamesInput`
(`pages/notes/sections/`), the Add tabs' auto-fill box (`EntryAutofillSearch`)
and external search (`ExternalSearchBox`), and the
title search on Modify and on Delete. A new dropdown under an input uses it
too rather than drawing its own.

- **Portaled and fixed.** The list renders into `document.body`, placed
  under its anchor (`anchorRef`: the input, or the box around it), at least
  as wide as the anchor and 240 px tall at most, flipping above when there is
  no room below. It is placed again on every scroll (capture phase, since
  forms scroll inside their own containers) and resize, so no modal or
  scroll box clips it. `z-[95]` puts it over the modals (`z-50`) and the
  expanded relation graph (`z-[90]`), under the toasts (`z-[100]`).
- **Room below is the visible area.** Where the browser has a
  `visualViewport`, "no room below" is measured against its bottom edge,
  not `window.innerHeight`: an iOS on-screen keyboard covers the bottom of
  the page without shrinking the window, so the list would otherwise open
  behind it. The visual viewport's own resize and scroll place the list
  again.
- **A press picks on mousedown** and cancels its default, so the input never
  blurs before the pick lands — which matters to inputs whose blur commits
  the typed text (`NamesInput`, the cast editor's seiyuu line). On a touch
  screen that mousedown fires only once a tap ends and never for a drag, so
  scrolling the list with a finger does not pick from it. The list also
  stops mousedown from reaching `document`, so the "click outside closes it"
  listener every one of these components keeps still treats a press on the
  portaled list as inside.
- **Keyboard.** `SuggestInput`, `ComboBox`, `MultiSelect` and `NamesInput`
  move a highlight with ArrowUp/ArrowDown (`stepActive`), keep it in view,
  and take it on Enter; with nothing highlighted, Enter does what it did
  before — `SuggestInput` and `NamesInput` keep the typed text, `MultiSelect`
  adds it, and `ComboBox` leaves it to the form. The search pickers are
  pointer-only.
- **Typed text and Enter on a phone.** Where typing and then Enter is how a
  value goes in — `MultiSelect`, `NamesInput`, and `ExternalSearchBox` with
  `submitOnEnter` — Enter is read through `hooks/useEnterToAdd.js`, and the
  same action is a row to tap. `isEnterKey(e)` takes `key` "Enter" or
  `keyCode` 13 and refuses one that confirms an IME composition
  (`isComposing`, or `keyCode` 229). An Android keyboard can report its
  action key as keyCode 229, which no keydown check can read, yet the
  browser still submits the surrounding form - the page-wide Add or Modify
  form, which saves the entry. `useEnterSubmitGuard(inputRef, onEnter)`
  listens for that form's submit and, while the input has focus and
  `onEnter()` returns true, takes it as the field's Enter: cancels it and
  stops it before React's `onSubmit`. A desktop Enter is handled on keydown,
  so the guard never sees a submit; an empty `MultiSelect` or `NamesInput`
  returns false and the form submits as before. These inputs carry
  `enterKeyHint` — `enter` on the two tag inputs, `search` on the external
  search — so the phone's action key reads as what it does. The tap row is
  `SuggestAction` inside a `SuggestItem`, after the options: `Add "<text>"`
  (shown while the typed text is neither an option nor already held) and
  `Search <source> for "<text>"`.
- **Look.** `rounded-md border border-border bg-surface p-1 shadow-lg`;
  an option is `rounded-sm px-3 py-1.5 text-sm`, one line and truncated, and
  the highlighted or hovered one is `bg-brand-soft text-brand`. A rich row
  (title over subtitle, a cover) passes `truncate={false}`.

## The access-mode admin pages (`pages/admin/`)

`AccessModes.jsx` and the access-mode part of `Users.jsx`'s edit dialog edit
the **object axis** - which entries and fields a session can reach (what each
page shows: [admin-pages.md](admin-pages.md#roles-users-access-modes-content-labels)).
`AccessModes.jsx` orders its cards by its own `MODE_ORDER`, narrowest first,
mirroring `app/services/rbac/seed_modes.py`, since the API orders by
`sort_order`, which runs the other way. Each page carries one control whose
shape is a guarantee rather than a style choice.

| Control | Shape | Why it cannot be a checkbox / free field |
|---|---|---|
| Guest default (`AccessModes.jsx`) | **no control at all** | A logged-out visitor always resolves the `safe` mode, which is what that mode means rather than something an administrator picks. There is no column to store a choice, so the page offers none; `safe`'s own description carries the fact. |
| Per-account denials (`Users.jsx`) | **the ceiling's own list, tick-to-deny** | Denials only subtract - an account's reach is always a subset of its active mode's - so showing what the ceiling shows and letting you remove from it is structurally incapable of naming something outside it. Changing the ceiling drops the denials the new one does not show. |
| Ceiling and login default (`Users.jsx`) | two selects ordered by each mode's served `rank`; the default offers only modes **at or below the ceiling** | The default cannot be set above the ceiling, which is the same guarantee `ck_users_mode_default_within_ceiling` gives in the database. Lowering the ceiling below the default moves the default down with it. |

An account holding **no** mode is called out in red on the users table. It
reaches nothing, which is fail-closed and correct and looks exactly like a
broken site.

Both pages sit behind `admin.authz` on **both** SPA permission surfaces -
`App.jsx`'s route gate and `navigation.js` - and the Access Modes nav link
inherits the admin section's `requires` rather than declaring its own.
`navigation.test.js` asserts that inheritance, because a second declaration
is a second place to keep in step.

`ContentLabels.jsx` is read by either of `admin.authz` and `manage.catalog`:
its route sits in
`<ProtectedRoute anyPermission={["admin.authz", "manage.catalog"]}>` and its
nav row, under Note, carries the same list as `requires`, the either-of
`GET /api/content-labels/` asks on the server.

## `lib/` utilities

`lib/labelTags.js` - the three content labels that have a Label tag
(`TAG_FOR_LABEL`, mirroring `app/services/domain/label_tags.py`), the nine
types with the field (`LABEL_FIELD_TYPES`, `hasLabelField`), and the pure sync
functions `tagsForLabels`, `labelsForTags`, `applyLabelEdit` and
`applyTagEdit` (which refuses removing NSFW while 輕微色情 or 擦邊肉番 stays).
`withNsfw` and `NSFW` live here and are re-exported from
`ContentLabelPicker`, whose `onEdit` prop receives the admin's ticks while
`onChange` receives loads. Which labels bring nsfw the picker reads from the
label list it loads (`nsfwBringers` over each row's `also_carries`);
`NSFW_BRINGERS` is a copy of the code's `brings_nsfw` kept only for what runs
without that list - the Label-tag sync (`applyLabelEdit`, `applyTagEdit`,
through `hooks/useLabelTagSync.js`) and the picker's savers, whose set the
server puts through the same rule anyway.

| File | Purpose |
|---|---|
| `naming.js` | `getDisplayName` (the first filled name in the display order, CN, EN, Roman, Alt, JP, KR - a Comic's in the sort order; a media entry type with no name reads `""`, a franchise or collection "Unknown Title", a series "Unknown Series", or the `fallback` passed - only an empty form draft gets there), `getSortName` (the first filled name in the sort order, EN, Roman, CN, Alt, JP, KR), both reading the orders in `config/nameOrder.js`, the browser's copy of `app/utils/name_order.py` - every page that shows or sorts by a media entry's or a group's name calls one of the two rather than chaining columns itself, `entitySortName`, `compareTitles` (every library's title comparator, collating as `en`), `cleanString`, `entryHasName` / `entryNameRefusal` (Add's and Modify's at-least-one-name check over the type's `NAMING_CONFIGS` columns, worded as the server's 422), name-field lists |
| `gamePlatforms.js` | `platformFamilies(options)`: `{console: family}` read off the loaded `Game Platform` options' `family`; `withPlatformFamilies(raw, families)`: the tags string with each console's family added and the main platforms put first, in their fixed order, ahead of every specific one - the browser half of `with_platform_families` in `app/utils/game_vocabulary.py`. The Game form's Platform field runs every change through it. `MAIN_PLATFORMS` (the six families, in order, kept equal to `GAME_PLATFORMS` by a unit test) and `mainPlatformsFirst(values)`: the main platforms among `values` in `MAIN_PLATFORMS` order, then every other value in the order it had - what both of the above and the library's Platform filter order with |
| `requests.js` | The words the request pages print: `requestKindLabel` / `requestStatusLabel` (a code with no label prints as itself), `DELETED_ACCOUNT` ("deleted account", for a null username) and `formatRequestDate` |
| `recordSummary.js` | What `RecordSummaryCard` shows per type, read off the list row: `summarySpec(type)` (`kind` entity / entry / group, the picture, the count, the `/entries` endpoint and the link list), `summaryNames`, `summaryFacts(type, record, {franchise, series})` (an entity's gender, roles with their media types, affiliations, countries, active span, scopes or identities; an entry's type columns, primary release date, status columns, franchise and series; a group's type and franchise), `summaryLinks`, `flattenEntryGroups(groups)` (an `/entries` answer as distinct entries, newest first, each carrying every group label it sits under) and `summaryOptionLine` (a picker row's second line). |
| `releaseDate.js` | `releaseYear`, `releaseScore` for truncated-ISO dates; `todayIso` (the viewer's local date), `isUpcomingReleaseDate(value, today)` (true while the last day of the period a value names has not passed - a bare year through 31 December, a year-month through its last day, today included; never for a blank or malformed value) and `earliestUpcomingReleaseDate(values, today)`, which Future Releases' Books and Manga tabs use |
| `gameHours.js` | `hours(value)` (`"32.5 h"`, null for a missing or unreadable figure) and `timeToBeatFields(entry)`: the recorded HowLongToBeat time-to-beat figures (`hltb_main`, `hltb_main_extra`, `hltb_completionist`) as `InfoCard` fields Main, Main + Extra, Completionist, `[]` when none is recorded. Shared by the game and h-game pages |
| `mediaTabs.js` | `buildMediaTabs(rows)`: the franchise and series hubs' "Media" tab row from `{ label, type, entries, offered }` rows → `{ tabs, countOf, total, completed }`. A tab shows when offered and its list is non-empty; its count and the hero's totals are read from the same rows, so no tab is shown without being counted. `isCompleted(type, entry)`: whether the entry's own status field (`MEDIA_CONFIG[type].statusField`) holds one of `COMPLETED_STATUSES` |
| `suggest.js` | What a type-or-choose input offers for the typed text: `rankByMatch(items, typed, keyOf)` (exact, then prefix, then contains, each tier in the given order) and `suggest(options, text)`, `SuggestInput`'s matcher (case-insensitive, the option already typed left out) |
| `peopleOrder.js` | `byRatingThenAppearances(people)`: a person picker's best-first order before typed-text matching — `my_rating` by `getRatingWeight` (unrated last), then `credit_count`, most first; stable. The cast editor's seiyuu box uses it |
| `formatters.js` | `getSourceValues(sources, source)` (filters the `fetchAllSources()` bag by category/scope/**usage** for a `ComboBox` or `MultiSelect`: a scoped descriptor keeps the values scoped to its type or to none — ordered by `suggestionOrder.js` where the field has counts), `getIdleSourceValues(sources, source)` (a studio field's empty-box list: the studios with a count on the form's media type, most first; `undefined` for any other field, or without counts, meaning the whole list) and display formatters |
| `suggestionOrder.js` | How an Add/Modify tags field orders its values: `usageCounts(sources, source)` reads `sources.usage` (`GET /api/credits/usage`) for the descriptor's media type — its own `scope`, else `sources.mediaType` — and kind: studios, publishers, people per role, and the vocabularies in `APPEARANCE_ORDERED_CATEGORIES` (Genre Main, Genre Sub, Label, Game Genre, H Game Genre and the three H genres); `null` for every other vocabulary, which keeps its admin `sort_order`. `byAppearances(items, counts)` sorts most-used first, ties by name case-insensitively. `withMediaType(sources, type)` is the bag Add and Modify hand the open tab. See [Admin Pages](admin-pages.md#suggestion-order) |
| `payloads.js` | form state → request body for every media type, including mapping the `SourcesEditor` array into the `sources` write-payload key. Add's create and Modify's save build each entry body through the same function - `buildAnimePayload`, `buildAnimeMoviePayload`, and `<type>FieldsPayload` for the other ten (`movie`, `tvShow`, `cartoon`, `manga`, `book`, `comic`, `game`, `hComic`, `hGame`, `hentai`). A `<type>FieldsPayload` returns the entry's own fields only: the page resolves (and may create) the franchise and series and spreads `franchise_id` / `series_id` over the result. `movie` through `comic` take the status default as `{ defaultStatus }` - the page's `/defaults`-resolved value, since this module holds no page state - and fall back to the type's built-in one. A blank finished count is sent as `null`, never `0`, by every builder here: `ep_fin` (`buildAnimePayload` and the watching types), manga `vol_fin` / `vol_fin_page` / `ch_fin`, book `vol_fin` / `arc_fin` / `ch_fin`, comic `issue_fin`, and h-comic `page_fin` / `ch_fin` (`hComicFieldsPayload`). Every progress count and total is sent as a float (`parseFloat`), a fraction kept; `vol_fin_page` stays a whole number. `hComicFieldsPayload` and `hGameFieldsPayload` never send `highlight_group_order`: it is each viewer's own, written through `PUT /api/me/highlight-group-order/{media_id}`. `hGameFieldsPayload` sends a multi-choice list through `choiceList(value, vocabulary)` - `null` stays `null`, a list (`[]` included) goes in vocabulary order. `hComicFieldsPayload` leaves `animation_status` out while `animation_status_source` is `"derived"`, since the server refuses (422) any value but the served one. `hentaiFieldsPayload` and `hComicFieldsPayload` send `mal_id` only beside a `mal_link` - the single-entry Replace, Fill and Replace derive the id from the link. Every entry body's `sources` goes through the one `sourcesPayload` |
| `autofill.js` | fill a form from a picked row |
| `covers.js` | `getCoverUrl`, `FALLBACK_SVG` (`/api/covers/<key>` on every host — the route applies the same visibility gates the API does — except a `library/`-prefixed key — an uploaded image — which resolves to `/static/<key>` instead, since a library file's content-hash name says nothing about an entry. The app serves its own images off local disk, so there is no hostname switch and no bucket URL). `withMediaType` for tagging a fetched list so the convention-filename fallback knows which folder to look in — an untagged entry falls back to the placeholder rather than a broken URL plus the grouping-tier resolvers `getFranchiseCover` / `getSeriesCover` / `getCollectionCover`, which return `{ url, focus }` (`NO_COVER` is the centred placeholder): a borrowed cover keeps the focal point of the entry it came from, and a convention-filename cover is centred. The focal-point helpers: `focusStyle(focus)` (the `objectPosition` style a cropped `<img>` takes, undefined when centred), `entryCover(entry)` (an entry's own `{ url, focus }`), and `parseFocus` / `formatFocus` (`"X% Y%"` to `{ x, y }` and back, whole percentages clamped to 0..100, the centre stored as null). `getSeriesCover` takes one flat combined list and its caller must pass **every** entry list the page loaded: a series whose `cover_entry_id` points at a type left out silently falls back to the placeholder. Passing fewer lists than the page loaded is the standing bug here, and it fails silently. Also `isLocalHost` and `getQuoteImageUrl`: quote images live under `static/quotes/`, and a `library/`-prefixed key (an uploaded quote or meme image) resolves the same way `getCoverUrl` resolves one |
| `status.js` | status button configs (`getStatusButtonConfig`, `getReadingButtonConfig`, `getPlayingButtonConfig`) and `getCardStatusConfig(type, status)`, which picks between them from two `Set`s (`READ_TYPES`, `PLAY_TYPES`) rather than a chain of `||` — a new media type is one entry, not another ternary arm |
| `sources.js` | **not** related to `media_source`/`SourcesCard` despite the name — `fetchAllSources()` is the generic `{options, studios, publishers, people, usage}` suggestion bag every Add/Modify dropdown (`ComboBox`, `SourcesEditor` included) draws from. `usage` is `GET /api/credits/usage`, one request beside the lists — the per-type counts `suggestionOrder.js` orders by — and `null` when it cannot be read, which leaves every list in its own order. `people` and `publishers` are **maps**, not flat lists: people fan out by `{role, scope}` and publishers by media type, one `/api/publisher/?scope=` request per scope, because a publisher is offered only where its `publisher_scope` rows say — a games publisher must not be suggested as an anime distributor. Studios stay a single flat list; a studio has no declared scope, so a studio field narrows only its empty box, client-side, on `usage` (`getIdleSourceValues`). |
| `enrich.js` | The single-entry Replace (`POST /api/data-control/replace/<type>/<id>`) and what a page says about it. `runAutofill(type, id)` POSTs it and resolves `{status: "success" \| "warning" \| "error", message}` (plus the server's `warnings` on a warning), never rejecting: a 200 with `status: "warning"` is a warning, any non-2xx an error carrying the server's `detail`. `enrichEntry(type, id)` runs it and re-reads the entry, resolving `{entry, status, message}` with `entry` null when the Replace or the re-read failed. `showEnrichToast(showToast, result, successMessage)` toasts green on success, the server's message in yellow on a warning, and "Saved, but autofill failed: <message> - run Autofill later." in yellow on an error. Used by Add after every create and by Modify's Save & Replace. |
| `entrySave.js` | The one request of an Add or Modify save. `entrySaveBody(mediaType, payload, form, {cast, contentLabels, needsWork})`: a media entry's columns plus `credits` and `tags` (`buildCreditsPayload`), `cast` (`castSavePayload`; left out when `cast` is undefined), `cover_image_id` (the form's `pending_image_id`), `needs_work` and `content_labels` (`entryLabelKeys`), each left out when not given. `groupSaveBody(kind, payload, {rating, needsWork, contentLabels, franchiseType})` and `entitySaveBody(payload, {rating, imageId})` the same for a collection, franchise or series and for a studio, publisher, person or character. `saveToast(type, kind)`: "<Type> added successfully.", "<Type> updated successfully." or "<Type> updated and enriched successfully." `franchiseMissing(form)`: the form names no franchise, picked or typed. |
| `recordRating.js` | `ratingSaveExtra(ownerType, form, loaded, ownData)`: `{rating}` - what the form changed of the editor's own rating against `loaded` (`myRatingChanges`) - for a record's save body, or `{}` when nothing changed or the viewer keeps no list. `invalidateRatingReads(queryClient, ownerType)` refetches the lists and searches that sort or filter on a rating. |
| `relationLayout.js`, `relationHandles.js`, `relationUndo.js` | pure graph layout (union-find clusters on a hand-rolled grid; no dagre), handle geometry, undo stack |
| `choiceLayout.js` | `choiceLayout(nodes, edges, marks)` → `{items, arrows}`: one story of a game's choice graph - the main story or one group - laid out top to bottom, pure and unit-tested. Every item (block, choice or condition) is laid out the same way, and every connection is one arrow. Roots are the `start` blocks (else the items nothing leads to, else the first); a depth-first walk marks back arrows (returns), which are left out of ranking; a story with two or more starts is one branch per start, side by side (`CHOICE_BRANCH_GAP`), an item several starts reach in the first start's branch and items no start reaches in a last one; within a branch an item's rank is its longest path; an arrow skipping ranks gets a lane, a narrow virtual item in each rank it passes (`CHOICE_LANE_WIDTH`), returned as the arrow's `points`; within a rank an item sits under its leftmost parent, in the order of that parent's connections, `sort_index` only breaking ties. Each item's size comes from its whole content, the viewer's note and the done check - `sizeOf(item, note, done)` over `textWidth(text, charWidth)`, a full-width character counting double, every line counted, within `BLOCK` for a block and `PILL` for a choice or a condition - and ranks and columns are spaced so nothing overlaps (`CHOICE_RANK_GAP`, `CHOICE_COLUMN_GAP`) |
| `textFit.js` | width measurement for `FittedName` |
| `clipboardImage.js` | copy an image to the clipboard (quotes/memes); `copyTextToClipboard(text)` for plain text (a quote line, `OnceLinkModal`'s link) |
| `newPassword.js` | `newPasswordProblem(password, again)`: the message for what is wrong with a new password typed twice, or `null` - empty, more than `MAX_PASSWORD_BYTES` (72) UTF-8 bytes, or the two differ. The server's only two checks, repeated so `/reset` and Settings → Password can answer before a round trip; there is no minimum length, and the server stays authoritative |
| `resourceTree.js` | The Resources tree's move arithmetic, pure: `findNode`, `parentIdOf`, `childrenOf`, `countDescendants`, `countByKind`, `flattenGroups`, `canDropInto` (refuses a group into itself or any descendant, and an item as a parent), `moveAmongSiblings` and `moveInto` (each returns the reorder body `{parent_id, ordered_ids}` - the complete new child list - or `null`), and `applyReorder` for the optimistic cache update |
| `groupQuickCreate.js` | The names and types a franchise or series created from an entry's save is given: `entryGroupNames(form, prefix, keys)` (the entry's `<prefix>_name_<key>`, "" for any key not in `keys`; a new franchise and a new series both take all five), `hasAnyName`, `franchiseCreateBody` / `seriesCreateBody` (trimmed names, blank as `null`, types comma-joined), `offeredFranchiseTypes(visible, implied)` (the implied type's family only) and `orderTypes` |
| `gatedTypes.js` | The gated-type question - see [Gated media types](#gated-media-types). `GATED_TYPES`, `canSeeGatedType`, the list filters, and `REQUIRED_LABEL_FOR_TYPE` (mirrors the backend's) with `requiredLabelsForType` / `requiredLabelsForFranchiseType`. `FRANCHISE_FAMILY_FOR_TYPE` mirrors the backend's franchise families - `H-Comic`, `Hentai` and `H-Game` are one family, `RESTRICTED_FAMILY` (`restricted`) - and `inFranchiseFamily(franchiseType, family)` asks whether a comma-joined `franchise_type` names a type of it |
| `hComicAnimation.js` | An h-comic's animation status, hand-set or derived. `isDerivedAnimationStatus(entry)` (`animation_status_source === "derived"`: a hentai adapts it) and `adaptingHentai(rows)` (the stored, reverse-direction `adaptation` rows of a relation card whose far end is a hentai, as their `other` endpoints) |
| `hComicRegion.js` | Which h-comic fields a region uses, the bookUnits pattern for a variant-dependent form. `REGION_ONLY_FIELDS` (JP: `h_comic_name_jp`, originality, animation status, series number, page total and `page_fin`; KR: `h_comic_name_kr`, chapter total, `ch_behind`, `ch_fin`, author, official source, `highlight_group_order` - the catalogue and reader columns mirror the server's `REGION_CLEARS` / `LIST_REGION_CLEARS`), `showsField(region, field)` (a region-only field shows on its region and on none while the region is unset), `clearedForRegion(form)` (blanks the other region's fields before a save; names are kept, and the KR-only author and official source - credits the server does not clear - are cleared here), `progressFor(entry)` (pages on JP, chapters on KR) |
| `restrictedSources.js` | The restricted sources each media type offers, fixed in code, per variant (`all`, or h-comic's `JP` and `KR`), with each variant's built-in prefill - the table is in [Admin Pages](admin-pages.md#add-addjsx). `picks` below is the type's `restricted_prefill` from `/defaults` (null for the built-ins). `prefillVariants(mediaType)` (`[{ key, label, names, builtIn }]`, for `/defaults`), `restrictedSourcesFor(mediaType, region, picks)` (`{ prefill, suggestions }`: the picked names, then those plus every other name; `region` matters only to h-comic, where an unset region gets what both regions prefill), `withRestrictedSources(rows, names)` (adds the missing ones), `defaultRestrictedSources(mediaType)` (the built-in rows every `formFactories.js` factory with a list starts from), `startingSources(mediaType, rows, region, picks)` (a configured `sources` default with its restricted rows replaced by the pick), `followRegion(rows, from, to, picks)` (h-comic's Add form region change: drops the old region's prefilled names only while untouched - no url - and adds the new region's) and `mergeHComicAutofill(form, patch, picks)` |
| `characterForm.js` | A character's two tag lists between the API and the form: `CHARACTER_TAG_FIELDS` (`appearance` → `Character Appearance`, `trait` → `Character Trait`), `characterTagsToForm(character)` (each array comma-joined for `MultiSelect`) and `characterTagsPayload(form)` (each string split into trimmed, non-empty values, `[]` when empty — the server replaces a list wholesale). Shared by the Add page's `POST` and the character Modify tab's load and `PUT`. Also the three firsts a character and an identity both carry: `CHARACTER_FIRST_FIELDS` (`first_mention`, `first_appearance`, `first_encounter`, each with its label and hint), `CHARACTER_FIRST_PLACEHOLDER` (`第1卷 第13章, 1-13, S1 ep 8`), `firstsToForm(record)` (`""` when unset), `firstsPayload(form)` (trimmed, a blank one as `null`) and `firstsRows(record)` (the detail pages' `InfoCard` rows, only the firsts that are set). |
| `genreLabelFields.js` | The Genre Main, Genre Sub and Label fields of the eight types that share them (`GENRE_LABEL_TYPES`: anime, anime-movie, movie, tv-show, cartoon, manga, book, comic): `GENRE_LABEL_FIELDS` (form key, option category, label, placeholder), and `genreLabelSource(mediaType, category)` (the option descriptor, always scoped to the type). `fieldMeta.js` builds the three field entries per type from the same list, except anime's, which it keeps as its own entries |
| `hentaiForm.js` | `HENTAI_SOURCES`: the option sources of the hentai form - the studio (no scope of its own: it is counted and scoped under the form's type), the director and the author (each with its role and the `hentai` scope) and h-comic's three H genre vocabularies asked for under the `hentai` scope. `fieldMeta.js` reads it too, so the defaults page suggests from the lists the form does |
| `progressStep.js` | The one rule every progress stepper follows ([R7](../business-logic/R07-counts-and-totals.md#fractional-counts)). `stepUp(value, total)` is `floor(value) + 1`, stopped at the total and never past it, a fractional one included; `stepDown(value)` is `ceil(value) - 1`, stopped at 0; a value within `STEP_TOLERANCE` (`1e-9`) of an integer counts as that integer. `stepBy(value, steps)` is the unclamped multi-step form `arcStep` and `wholeArcStep` carry with, over `nextIntegerAbove` / `nextIntegerBelow`. `parseProgressTotal` reads a total (`null`, blank, `"?"` and unparseable are no total), `formatProgress` shows a progress number - whole values without `.0`, a sum's float noise rounded away - and `FLOAT_PROGRESS_FIELDS` names the counters whose Add-tab inputs take `step="any"`. |
| `bookUnits.js` | `BOOK_UNIT_KINDS_BY_TYPE` (hand-mirrored from `app/utils/constants.py`, pinned by `config/bookUnitKinds.test.js`), `kindsForType`, `unitDisplayKey`, `arcStep` (frontend mirror of `normalize_arc_progress`), `arcProgressView` / `arcCursorFromView` (the arc being read as screens show it, and a typed arc and chapter back to the stored cursor), `arcCursorForChapters` (a typed chapter total folded into the arcs) |

## In-page table of contents

One component draws every sticky contents column: **`TableOfContents`**
(`components/layout/TableOfContents.jsx`) takes `items` (`{ id, label,
level }`; level 2 is a smaller mono sub-row), `activeId` and `offsetFor(id)`,
and scrolls the clicked anchor to just below whatever covers it
(`scrollToAnchor`). Which row is current comes from **`useScrollSpy(ids, {
offsetFor, enabled })`** (`hooks/useScrollSpy.js`): the last anchor whose top
has passed `offsetFor(id)` plus 16 px. `offsetFor` defaults to the nav's
height (`navOffset`); the dashboard passes its own, because its anchors sit
under sticky division headers and the filter bar.

- **The dashboard** writes its rows down (`TOC_ITEMS` in
  `pages/public/Index.jsx`, filtered by `visibleTocItems`), since it has
  sub-rows and knows exactly which divisions it draws.
- **The twelve media-type detail pages** read theirs from the page instead,
  through **`DetailContents`** (`components/layout/DetailContents.jsx`),
  which replaces the page's outer container. Its rows are every element
  under it carrying `data-toc` - each **`TocSection id label`** the page
  wraps a main-column section in, and each top-level note card - in
  document order, read by **`useTocAnchors(ref)`** (`hooks/useTocAnchors.js`)
  and re-read by a `MutationObserver` whenever the tree changes, which is how
  the note cards join once the registry loads. A `TocSection` whose content
  rendered nothing is left empty, collapses (`empty:hidden`) and is not
  listed, so the contents list exactly what this viewer was shown: no "My
  tracker" without `self.list`, no "Cast" with nobody cast, no "Watch
  orders" for an entry in no followed order. A `TocSection`'s `label` is
  its own, not the card's title: the game and h-game pages list its 進度/待辦 Progress
  and Todo slip as "進度/待辦" and its 分歧 Choices card as "分歧".
- **The search page** writes its rows down too: the active tab's
  non-empty sections, from its `SECTIONS` list, each a `TocSection` with id
  `search-<bucket>`. Its offset is the nav plus its own sticky header, and
  its `ContentsBar` sits inside that header, which pins it.
- **The Plan page** writes its rows down (`planTocItems` in
  `pages/public/Plan.jsx`): Do next, To redo and Future releases, then a
  level-2 row per year group of the future-releases section, from the same
  `usePlanFuture` the section draws. Its `ContentsBar` is pinned under the
  nav, as on a detail page, and the offset is the nav plus that bar.
- **The statistics page** writes its rows down too (`statsTocItems` in
  `pages/statistics/sections.js`): one level-1 row per block, and under the
  Favourite Media row a level-2 row per favourite grid, a gated grid's only
  for a session that can see its type. Its `ContentsBar` is pinned under the
  nav and its offset is the nav plus that bar, as on the Plan page. A
  viewer without a list has no contents.
- **Notes** list at card level only. `NotesBlocks` wraps the Notes card
  (`#notes`), each group card (`#notes-<group key>`) and each standalone
  section (`#notes-<section key>`) in a `TocSection`, labelled with only the
  Chinese part of its label - "攻略" for "攻略 Guides", "資源" for
  "資源 Resources" (`chineseLabel`, `lib/noteLabels.js`); a label with no
  Chinese, such as "Notes", or none after it, is listed whole. The card
  itself keeps the whole label. A group's own sections
  (Beginner, Controls) sit inside its card and are never rows. The hubs
  render `NotesBlocks` too and carry the same anchors, unread.
- **Not listed**: the header (title, eyebrow, scores) and the left column
  (cover, sources, relations), which sit beside the top of the page anyway.
- **Height**: every contents column is capped to the space under the nav
  (`max-h-[calc(100vh-var(--nav-h)-2rem)]`) and scrolls inside itself
  (`overflow-y-auto`, `overscroll-contain`), so a list longer than the screen
  - a game's detail page with all its note cards - stays reachable end to end
  from anywhere on the page. When the current row changes, `keepInView`
  moves the column's own scroll, never the page's, so that row sits at least
  32 px inside the visible part.
- **Placement**: on the right, `xl:` only, `w-40`, sticky under the nav. On
  `xl:` the container widens from `max-w-7xl` to `88rem`, by about the
  column's width, so the cover column keeps close to its usual size. Below
  `xl` the column is not rendered; the contents bar stands in for it.
- **Below `xl`: the contents bar.** **`ContentsBar`**
  (`components/layout/ContentsBar.jsx`) takes the same `items`, `activeId`
  and `offsetFor` as the column and draws them as one line of mono chips at
  the top of the page (`xl:hidden`), the dashboard filter bar's chip style,
  `brand` on the current one. The line scrolls sideways inside itself
  (`overflow-x-auto`) when the chips do not fit, and `keepChipInView` moves
  that scroll - never the page's - to keep the current chip 16 px inside it.
  Only level 1 rows become chips: the dashboard's level 2 rows repeat
  "Active" and "Paused" under every division. While the reader is in a
  sub-row, its main row is the current chip (`activeMainRow`).
  - On a **detail page** `DetailContents` draws it `sticky` under the nav
    (`top-[var(--nav-h)]`, `z-30`). It then covers the top of the page as
    the nav does, so the page's `offsetFor` is the nav's height plus the
    bar's (`contentsBarHeight()`, which is 0 on `xl:`, where the bar is
    `display: none`); the column and the bar share that one offset.
  - On the **dashboard** it is not pinned: the division headers and the
    filter bar already pin under the nav, and a third sticky strip would
    stack on them. It sits above the first division and scrolls away.

## Testing conventions

Vitest + Testing Library under `src/**/*.test.{js,jsx}` (setup in
`src/test-setup.js`). Components that read a context need its provider in
the test (`ThemeProvider` for `Nav`, `ToastProvider` + `AuthProvider` for
`LibraryLayout`). Prefer `fireEvent.click` for ReactFlow nodes (d3-drag reads
`event.view`, which jsdom leaves null on user-event's mousedown). Run with
`npm run test:run`; `npm run lint` must report 0 errors.

## Detail-page URLs

Every detail page is addressed `/<type>/<public_id>/<slug>` - `/anime/47/cowboy-bebop`.

- **`public_id`** is the short per-table integer from the API (see
  [../data-model.md](../data-model.md)). The route param is `publicId`; each
  page passes it straight to its initial fetch, and the endpoint accepts it or
  a UUID. **Everything after that lookup still uses the row's own
  `system_id`**, which the pages take off the fetched entity - writes, nested
  `/entries` calls and `franchise_id` / `series_id` / `collection_id` list
  filters all still speak UUIDs. A bare-UUID URL therefore still loads; the
  address bar simply corrects itself.
- **The slug is decorative** - nothing reads it. It is Latin-first
  (`name_en`, then `_roman`, then `_alt`) and **omitted entirely** for an
  entry with only a CJK name, because a CJK slug percent-encodes to mush the
  moment it is copied out of the address bar. Capped at 60 characters on a
  word boundary.
- **`lib/entityPath.js` is the only place allowed to build one.**
  `entityPath(type, entity)` returns `""` when the entity has no `public_id`,
  so a call site must render plain text rather than an empty `to=""`.
  `useEntityHref()` beside it returns the same function for the current
  viewer, except that an entity type gets `""` when the viewer lacks that
  kind's key. `ENTITY_SCOPE` maps each type to its `useViewScope` flag:
  `studio` → `view.studio`, `publisher` → `view.publisher`, `person` →
  `view.person`, and both `character` and `identity` → `view.character`,
  the same key `App.jsx`'s route for that page asks. A viewer without the
  key reads the name as plain text rather than following a link to a page
  that would bounce them to the login screen, and outside an `AuthProvider`
  no entity link is drawn. Every entity link that can sit on an open page
  builds its path this way: `StudioLinks`, `PersonLinks`, `CastSection`,
  `CharacterCard`, `StaffCard`, `CastingCard`, `ClubMembership`,
  `RelatedRecords`, `IdentityCard` and `VoicedPartCard`. The
  guard test `src/lib/noUuidLinks.test.js` walks `src/` and fails the build on
  any inline `` `/type/${...}` `` construction.
- **`hooks/useCanonicalPath.js`** rewrites the bar to the canonical path once
  the entity loads - adding a missing slug, replacing a stale one after a
  rename. It uses `navigate(..., { replace: true })`, so the back button still
  leaves the page in one press.

## Gated media types

Behaviour: [access](../business-logic/access.md#content-labels-and-gated-types-who-sees-what), [R9](../business-logic/R09-labels-and-gated-types.md).

A **gated type** is a media type whose every entry carries a required content
label - today `h-comic`, `h-game` and `hentai`
([authorization.md](../authorization.md#gated-types)). A session whose access
mode lacks the label is not told the type exists: the server withholds its
entries, vocabularies and constants, and `GET /api/auth/me` names in
`visible_gated_types` only the gated types the session may see.
`AuthContext` exposes that list as `visibleGatedTypes` (empty until
`/api/auth/me` answers, so nothing gated flashes on screen first).

**One helper asks the question: `lib/gatedTypes.js`.** `canSeeGatedType(auth,
type)` is true for an ungated type and, for a gated one, only when the server
named it. `visibleMediaTypes`, `visibleByType` (any list of objects naming a
type) and `visibleFranchiseTypes` (drops `H-Comic`, `H-Game` and `Hentai` with
their types) filter lists through it. Every surface of a gated type goes
through one of them, never a literal `"h-comic"`, `"h-game"` or `"hentai"`
test, and each type is asked about on its own - a session may see one and not
another:

| Surface | How it asks |
|---|---|
| `App.jsx` routes `/library/h-comic`, `/h-comic/:publicId/:slug?`, `/random/h-comic`, `/library/h-game`, `/h-game/:publicId/:slug?`, `/choices/h-game/:publicId`, `/random/h-game`, `/library/hentai`, `/hentai/:publicId/:slug?` and `/random/hentai` | `<ProtectedRoute gatedType="h-comic">` / `gatedType="h-game"` / `gatedType="hentai"`, declared before `/library/:type` and `/random/:type` - a signed-in narrow session is sent home, a signed-out visitor to login |
| Nav rows (Restricted → H-Comic, H-Game, Hentai) | `gatedType` on each item in `config/navigation.js`; `visibleSections(sections, has, canSeeType)` drops it, and drops the Restricted tab once no gated row is left in it. Both permission surfaces ask the same helper, and `navigation.test.js` pins the pair |
| Add / Modify / Delete / Form Defaults tab | `AdminTabBar` filters every tab list through `visibleByType` |
| Nav search scope | `canSearchScope` in `NavSearch.jsx`: `canSeeGatedType` and the role's `media_type.<type>` key, the rule the server picks its search buckets by |
| Plan tabs, Completions tabs, Random Picker mode strip and media-type chips, Quotes filter, image owner-type filter, order type filter, Control Center Fill and Replace buttons, `PersonSubTabBar` Club tab, Franchise Library filter chip | `visibleByType` / `canSeeGatedType` at the list |
| Favourite grids (the h-game franchise and entry grids) | `gatedType` on the grid in `config/favoriteGrids.js`; `visibleFavoriteGrids(auth)` filters them for the statistics page and the admin 3x3 editor, and the statistics contents drop their rows the same way |
| Options scope picker (`ScopePicker`, both Options tabs) | `visibleMediaTypes` over the list it is handed, so the `MEDIA_TYPES` fallback drawn before `/api/constants` answers does not name a hidden gated type either |
| Lists fetched only when visible | `usePlanData`, `Completions`, `RandomPicker`, `useStatisticsData` (the h-comic, h-game and hentai rating cards and the h-game favourite grids), `SeriesPage` (h-games and hentai only under a parent franchise of the restricted family) and `FranchiseLibrary` (which waits for `/api/auth/me`) |
| Club membership on the person page | `ClubMembership` renders, and fetches, nothing for a narrow session |
| Works on the person page | `WorkGallery` asks only when the person's `roles` hold `author` or `illustrator`, and the server leaves a hidden scope out of `roles` and answers `[]` for a gallery whose only such role is hidden |

What a gated type's surface does **not** filter is what the server already
answers empty for a narrow session: the `h-comic`, `h-game` and `hentai` search buckets
(left out altogether, as every bucket the viewer cannot see is, and read as
`results[type] ?? []`), the profile groups,
a franchise hub (only a franchise of the restricted family, `H-Comic`,
`Hentai` or `H-Game`, asks for h-comics, hentai and h-games; each is hidden
with its label). Hiding in the SPA is
cosmetic in every case.

A gated type's **required label** is locked on in `ContentLabelPicker`
(`required` prop, from `requiredLabelsForType` / `requiredLabelsForFranchiseType`)
and added back by `entryLabelKeys` / `groupLabelKeys`, because the
server refuses (422) a set that drops it. A gated label
belongs to its own type only (`labelAllowedOn` in `lib/gatedTypes.js`): a
media entry's picker hides the gated labels its type may not carry - every
one on an ungated type, the other two on a gated one - and
`entryLabelKeys` leaves them out of the set a save sends, since the server
refuses them (422). A collection's, franchise's or series' picker shows all
three.

## Adding a media type on the frontend

1. `config/mediaRegistry.js` — add the key (hyphenated), `apiEndpoint`, `navPath`, `statusField`, and its `MEDIA_TYPE_LABELS` label.
2. `config/namingConfigs.js`, `mediaTypeColors.js`, `statusGroups.js` if it needs its own name order, chip key or status group.
3. `pages/library/configs/<type>.jsx` + register in `configs/index.js` — filters, sorts, columns (reuse `libraryColumns`).
4. `pages/detail/<Type>.jsx` (+ `<Type>Notes.jsx`) and the two routes in `App.jsx` (the detail one is `/<type>/:publicId/:slug?`); note sections in `app/utils/note_sections.py`. Give the model a `public_id` and its sequence, add it to the response schema, read the route's `publicId` for the initial fetch only, call `useCanonicalPath(type, data)`, and link to the new type through `entityPath` — the `noUuidLinks` guard fails the build otherwise.
5. `pages/add-tabs/<Type>AddTab.jsx`, `pages/modify-tabs/<Type>ModifyTab.jsx`, entries in `config/adminTabs.js`, `formFactories.js`, `formFields/fieldMeta.js`, `lib/payloads.js`, and the submit/save handlers in `Add.jsx` / `Modify.jsx`. Export `<Type>FormBody` and `<Type>LineageFields` from the Add tab and render both from the Modify tab, as every media type does, in the canonical section order — see "Entry form layout" in [Admin Pages](admin-pages.md#entry-form-layout) — and add the type to `pages/add-tabs/FormLayout.test.jsx`.
6. `hooks/useEntryLists.js` `MEDIA_LIST_TYPES` (Add, Modify and Delete read it), `pages/plan/usePlanData.js`, `pages/statistics/useStatisticsData.js` (+ `StatsCompletions.jsx` and `completionGroups.js`, `utils/statsUtils.js`), `Index.jsx` divisions, `Completions.jsx`, `Search.jsx`, `NavSearch.jsx` scopes and quotas, `GroupedEntryPage.jsx` `MEDIA_TYPE_FILTERS`, `navigation.js`, `lib/status.js`, `lib/randomPicker.js` `PICKER_TYPES`, `libraryColumns.jsx`, `planNextGroups.js`, `mediaTypeColors.js`, and `scopeColors.js` plus the three `--c-scope-*` palettes in `index.css`.
7. Backend first: registry spec, pipeline spec, sheet tab — see [../entry-types.md](../entry-types.md).
8. A **gated** type (one naming a required label) also needs its key in `GATED_TYPES` (and a franchise type stamped only for it in `GATED_FRANCHISE_TYPES`) in `lib/gatedTypes.js`, its nav row given `gatedType`, its library, detail and `/random/<type>` routes wrapped in `<ProtectedRoute gatedType>`, and every list above that names it rendered through the helper - see [Gated media types](#gated-media-types). `h-comic` is the worked example, and `h-game` the second: a gated type that is another type's copy (Game's) reuses that type's components - `ExternalSearchBox` takes a `searchUrl`, `GameCompletionBlock` takes `axes`, `SourcesCard` takes the extra storefront links - rather than forking them. `hentai` is the third. All three share the restricted franchise family: a gated type whose franchise may hold another family member's entries lists its franchise type in `FRANCHISE_FAMILY_FOR_TYPE`, uses `FamilyLineageFields` for its pickers, and has the hubs ask `inFranchiseFamily` rather than test the franchise type.

## Entity components (person, studio and character)

| Component | What it is |
|---|---|
| `forms/PersonSubTabBar.jsx` | The eight person types (`PERSON_SUB_TABS`; the Club tab carries `gatedType: "h-comic"` and is drawn only for a session that can see the type), shared by the admin Modify / Delete pages and by the `/library/person` type filter, so one vocabulary drives all three. `PERSON_TYPE_LABELS_ZH` and `personTypeLabel(key)` are the one place the types' Chinese names live - 導演 director, 製片 producer, 作曲 composer, 作家 author, 畫家 illustrator, 聲優 seiyuu; Club and Cosplayer have none and read their `label` - read by the person library's Type filter and list column; the admin sub-tabs keep their English `label`. It filters a list; the Add page has no list and so no bar, and it never scopes the editor, because a person is one row that may hold several types. `withAll` puts `ALL_PEOPLE_TAB` first — the admin pages pass it so a person holding no type is reachable; it is not in `PERSON_SUB_TABS`, so the library filter and the form never see it. Renders through `SubTabBar`. |
| `forms/SubTabBar.jsx` | The underlined tab strip that splits an admin entity list by type: `PersonSubTabBar` renders through it, and the character Modify / Delete pickers pass it `characterRoleTabs(CHARACTER_ROLES)`. Filters what is listed, never the editor. |
| `forms/RecordMerge.jsx` | The Delete page's **Merge Into Another …** for a media entry, collection, franchise or series: a picker over `mergeCandidates(type, record, items)` - never the record itself, a franchise only franchises of its family (`franchiseFamilies`), a series only series of its franchise - the target's `RecordSummaryCard` captioned "Survives", and Confirm Merge - naming the one-per-record sets the survivor keeps (`onePerRecord(type)`) - which posts `resource(type).merge(target)` with the record as `source_id`. The page passes its own search box as `renderPicker`. The entity tabs keep their own merge panels. |
| `forms/ScopeChips.jsx` | The media-type chip row over the person, studio, publisher and character pickers on Modify and Delete. OR match, none ticked means any scope, and fewer than two choices draws nothing. What a record's scopes are lives in `lib/entityScopes.js`: a person's (role, scope) rows, a publisher's stored `scopes`, a studio's or character's credited `media_types`; the choices are read off the list in `MEDIA_TYPES` order, so a type the server withheld is never offered. |
| `forms/OptionSubTabBar.jsx` | The Options, Tags and Common Options sub-tabs of the System Option tab (`OPTION_SUB_TABS`). |
| `forms/OptionCategorySelect.jsx` | The Tier 2 category dropdown on all three admin pages — Add's Category field, Modify's and Delete's "select a category" filter. A closed `<select>`, so Add cannot coin a category by typing one; its `<optgroup>`s come from `groupTier2Categories` (`lib/optionsPageGroups.js`), the same arrangement `/options` reads, and a list yielding one section renders flat. |
| `add-tabs/PersonAddTab.jsx` | Exports `PersonFields` (the editor) and `useRoleScopes` (the legal role → media-type map from `GET /api/person/role-scopes`), both reused by `modify-tabs/PersonModifyTab.jsx`. |
| `forms/WorkImagesEditor.jsx` | A person's gallery of works in `PersonFields`, offered on Modify only (it needs a saved person) and only while the form's roles hold `author` or `illustrator` (`holdsGalleryRole`, `lib/workImages.js`). Every action saves at once over `/api/person/{id}/work-images`: **Upload pictures** POSTs every chosen file in one multipart request (field `files`) and appends them; a caption PATCHes `{caption}` on blur when it changed, and the row's **Content rating** select (Normal / Borderline (15+) / Unrestricted (18+), Normal for a picture carrying none) PATCHes `{content_rating}` as soon as it changes - the server then withholds the picture from a viewer whose mode is narrower; a drag or ArrowUp / ArrowDown on a row's grip PUTs the whole `attachment_ids` order, shows it at once, freezes the grips until it settles and puts the old order back if it fails; the × DELETEs the picture. Each row is the library thumbnail (`data-focus="none"`), the caption input, the content rating select and the ×. "Loading works…" while it reads, "No works yet." with what to do when empty, and the server's `detail` - the 422 for a role ticked but not yet saved, say - in `danger` under the list. |
| `forms/CharacterFirstsFields.jsx` | A **First Appearances** section header and three text inputs — **First Mention**, **First Appearance**, **First Encounter** — each with the `CHARACTER_FIRST_PLACEHOLDER` notation and a one-line hint saying what it records. Rendered last by both `CharacterFields` and `IdentityFields`, so a character and an identity edit their firsts the same way. |
| `forms/EntityProfileFields.jsx` | The profile inputs `CharacterFields` and `PersonFields` share: `GenderField` (`kind` picks the vocabulary: `"character"`, the default, is `GENDERS`, `"person"` is `PERSON_GENDERS`; `QuickPicks` chips for 男 and 女, filtered against that vocabulary, beside a closed select of "—" plus its every value, both editing the one value; stores `""` for unset, which the savers send as null; the field takes the left half of its own two-column row, and `beside` fills the right - the character form's My Rating) and, on Modify only (an unsaved row has no entries), `PhotoFallbackField`: "— Auto (latest with cover) —" plus the row's entries from `GET /api/{character\|person}/{id}/entries`, once each (`uniqueGroupEntries`), labelled `name (year) [type]` like the franchise cover picker. Its hint follows `ownerType`: a character's chosen entry lends its casting photo before its cover, a person's only its cover. It writes `photo_fallback_entry_id`, which the Modify tab's `PUT` carries. `ContentRatingField` is the person, studio and publisher field sets' **Content rating** select over `CONTENT_RATINGS`, labelled by `contentRatingLabel`, never blank (an unset form reads as normal); every Add and Modify save sends its `content_rating`. No rating field here: the viewer's own rating is `MyRatingFields`, which the four entity field sets draw. |
| `info/EntityProfileControls.jsx` | The controls every entity detail page shares — character, person, studio and publisher: `AdminToolbar` (the dashed admin strip, drawn by `AdminActions` with no caption, with at its left end **Edit** to `/modify?id=<system_id>&type=<character\|person\|studio\|publisher>`, plus **Autofill & update** when the page passes `onAutofilled`: it POSTs `endpoints.{character\|person\|studio}.autofill(id)`, reads **Autofilling…** while it runs, hands the response to `onAutofilled` and toasts **Autofill completed** or the server's `detail`), and `RatingSelect` (the viewer's own rating — Unrated plus `MY_RATINGS`, saving on change; the pages draw it for a holder of `self.list` and save it through `useMyRatingSaver`). No remark control: an entity's remarks are its Notes card, `NotesTemplate` with the page's own `ownerType` (see [pages.md](pages.md)). |
| `lib/characterCards.js` | The character library's cards. `characterCards(characters)` flattens the `/api/character/` list into one card per character, and one card per identity of its `identities`, each emitted right after its character (the library sorts them afterwards, an identity card by its own name). An identity card carries its own `public_id` (so it links to the identity page), `display_name`, `display_photo_file` / `display_photo_focus` and resolved gender (`display_gender`), the character's `public_id` as `character_public_id`, `character_display_name`, the character's face for its footer as `character_photo_file` / `character_photo_focus` (the character's displayed photo pair, else its own), and the character's `my_rating`, `role`, `media_types`, `restricted`, `appearance`, `trait` and `casting_count`, so it filters as the character does; it has `card_kind: "identity"`, `identity_id` and a unique `card_id`. Every card of a character carries `search_names`, the names of the character and of all its identities, and `has_identities`. Exports the `Characters` / `Identities` / `Has identities` / `No identities` filter option labels. |
| `lib/entityFilters.js` | The entity libraries' FilterDefs. Every set opens with **Entry type** and draws **My Rating** in its advanced section (`myRatingFilter({ advanced: true })` from `lib/libraryFilterDefs.js`, `MY_RATINGS` then Unrated, left out without `ownData`). The person, studio and publisher sets put **Content rating** first in that section (`contentRatingDefs(auth)`: a `set` over `content_rating`, a row with none counting as normal, labelled by `contentRatingLabel`, offering `contentRatingsVisibleIn(auth.mode.key)` from `config/fieldOptions.js` - normal and borderline in the borderline mode, all three in unrestricted - and left out in safe, normal or with no mode, where only normal could occur). `characterFilterDefs(auth)` (Entry type, Role — the character's own `role`, with Not set for null — Gender; then in the advanced section **Card** - Characters / Identities, by the card's `card_kind` - **Identities** - Has identities / No identities, by `has_identities` - **My Rating**, and **Appearance** and **Trait**: `set-dynamic` defs over the values the rows' lists hold, the most-carried first (`valuesByCount`, ties by name), plus Not set last when a row's list is empty, matching a row that holds any ticked value); `personFilterDefs(auth)` (Entry type, **Type** — the `PERSON_SUB_TABS` roles, named by `personTypeLabel` in Chinese — Gender over `PERSON_GENDERS`; advanced: Content rating, My Rating); `studioFilterDefs(auth, { studios })` (Entry type, **Country** — a `set-dynamic` def whose chips are the countries more than five of `studios` name (`studioChipCountries`; a studio naming several counts for each), the most-named first, ties by name, then **Others** for a studio naming any country without a chip and **Not set** for one naming none, each only when a row needs it; a studio matches every chip one of its countries falls under; advanced: Content rating, **Relation** — Has relation / No relation, off the list's `has_relations`, which counts only related studios the viewer may see — My Rating) and `publisherFilterDefs(auth)` (Entry type, **Kind** — the `PUBLISHER_KINDS`, 遊戲發行商 for game, 台灣出版社 for manga and book, 台灣代理商 for anime and anime movie, then 其他 for any type none of them names, matched over `media_types` ∪ `scopes`, so a publisher covering several kinds matches each — **Country**, the countries on record the most-named first (`valuesByCount`) and Not set last; advanced: Content rating, the studio's **Relation** - both read `has_relations`, which counts related studios and publishers alike - and My Rating). `publisherKindLabels(item)` names the kinds a publisher falls under, for its list view. Entry type offers the entity's plain types, then **No entries**, which matches a row whose `media_types` is empty, then a **Restricted** parent over the gated types the entity can have — h-comic and hentai for a character, those and h-game for a person, hentai and h-game for a studio, none for a publisher — keeping only the ones `canSeeGatedType` allows. It matches `media_types`, and for a publisher `media_types` ∪ `scopes`, so one offered on a type but not yet credited on it is still found there. Rating, gender, role and country add Unrated / Not set for null. Every entity library opens with nothing ticked; Entry type's `idle(item)` (honoured by `applyFilterDefs` for a def with nothing chosen) then keeps every row but one whose entries are all of restricted types, so an empty group reads as its plain options and No entries ticked. |
| `lib/entitySorts.js` | `entitySorts({ count, countLabel, ownData })`: an entity library's sorts as `SortControl` options with comparators - Name (A to Z), the count it shows (credits, or a character's appearances; most first) and, with `ownData`, My rating (best first). `EntityLibrary` falls a tie through to the name. |
| `lib/sortDirection.js` | `directed(compare, reversed)`: the comparator, run backwards when reversed, extra arguments passed through; `effectiveDirection(descending, reversed)`: "asc" or "desc", what `SortControl` shows. |
| `lib/groupSort.js` (sort options) | `groupSortOptions(ownData)`: Title, then for a viewer with a list My rating and Expectation (both best first) - the sorts of the three group libraries and the collection hub's members, as `SortControl` options. |
| `info/PersonLinks.jsx` | `creditValue(item, role, legacyValue)` for an InfoCard credit row: links built from `credit_refs` when the entry has them (plain names for a viewer without `view.person`, through `useEntityHref`), the legacy comma-joined string when it does not — which is also what a viewer without the Credits permission sees. `creditLabel(item, role, fallback)` takes the heading from the ref, so 原作 / Author / Writer stays owned by `credit_label()` on the backend. |
| `info/StudioLinks.jsx` | The same pair for `studio_refs`, without a role key, and the same plain-text rule without `view.studio` (studios and developers) or `view.publisher` (publishers). `StudioLinks` takes a `base` prop (default `/studio`), `studioValue(item)` reads `studio_refs`, and `publisherValue(item)` reads `publisher_refs` with `base="/publisher"`. A game's Production & Release card uses both — Developer through `studioValue` (a developer *is* a studio), the publisher row through `publisherValue`, and the same publisher row appears on Anime, AnimeMovie, Manga, Book and Comic. `publisherLabel(item, fallback)` beside them returns `publisher_refs[0].label` — the backend's `credit_label("publisher", media_type)` — so no page hard-codes 台灣代理商 or 發行商; the fallback literal is only reached on an entry with no publisher credited yet. |
| `forms/PublisherScopePills.jsx` | One row of media-type pills (Anime, Anime Movie, Manga, Book, Comic, Game) on the Publisher Add and Modify tabs, writing the `scopes` list the POST/PUT body carries. `PersonRoleMatrix`'s shape with no role axis to cross it against — a publisher holds exactly one role. Clicking a held pill removes it; this is the only path that *narrows* a publisher, since credit writes and `POST /api/publisher` are additive. The toggle rebuilds the list in the component's own order rather than appending, so the value posted does not depend on click order. Mirrors `legal_scopes("publisher")` in `app/utils/credit_roles.py`: a seventh media type added there must be added here. |
| `forms/EntryAutofillSearch.jsx` | The Add tab's "Auto-fill from existing entry" box, at the top of every media Add tab: filters `items` client-side on the names `names(item)` returns (up to ten hits, each titled by `title(item)`, badged by `badge(item)` and subtitled with its franchise from `franchises`), and hands the picked entry to `onPick`, clearing itself. Owns its query, dropdown and click-outside; which fields a pick copies is the caller's (`buildAutofillPatch`), and the copy is fill-only - it never overwrites or clears a field the form already holds (`fillOnlyAutofillPatch`). `loading` disables it while the tab's list is still arriving. |
| `forms/ExternalSearchBox.jsx` | The Add tab's external search, under the auto-fill box on every media tab, MAL then IMDb on person, and alone on character: searches `searchUrl(q, limit)` (an `api/endpoints.js` builder) on MAL, TMDB, Open Library, Comic Vine or IGDB, all of which answer the same `ExternalSearchResult` rows, and hands the picked row to `onPick`, clearing itself. `source` names the source in the placeholder, the aria label (`Search <source>`) and the notes. As-you-type by default (350 ms debounce, two characters minimum, stale answers dropped); `submitOnEnter` searches only on Enter, for Comic Vine's 200-an-hour budget; until then the list holds one `Search <source> for "<text>"` row that searches the same way, for a phone (see "Typed text and Enter on a phone" under [Dropdown lists](#dropdown-lists)). Enter never submits the surrounding form, nor does a phone keyboard's unreadable Enter. A failed search shows the server's `detail` (a 502) or a generic line for a network failure, never "No matches". Rows show the cover (`data-focus="none"`) or a placeholder block, title, `title_alt`, year and `detail`. `hint` puts a line under the box. Which form fields a pick writes is the caller's (`lib/externalPick.js`: `makeExternalPick`, which writes the id, the link and a name only where the form holds none, and writes nothing - a yellow "Already linked to <source> <held> - clear it first to link another." toast - on a form linked to a different record of that source (`pickConflict`); `makeTmdbPick`, which resolves a TMDB ref to the IMDb id before writing - `idField: null` writes the link alone, for the person tab's IMDb box; and `makeMalPick`, which then fills a MAL record's prefill into the fields still blank or at their starting value, and fetches nothing on a form linked to a different MAL record; and `makeIgdbPick`, for game and h-game, which after the id, link and English name fetches the CN and JP names IGDB holds and fills each only where blank, dropping an answer that arrives after another pick). |
| `forms/IdentityRibbon.jsx` | `{ identities, excludeId, title, onOpen }`: a character's identities as a ribbon in `FranchiseRibbon`'s style, minus `excludeId`, in `position` order, under `title`. With `onOpen` each is a chip button (the identity editor's "Other identities of the character"); without it a plain chip (the character editor's "Identities of this character"). The box is a region named by its title, and renders nothing when there is nothing to list. |
| `forms/EntityModifyNotes.jsx` | `{ ownerType, ownerId }`: an entity's **Structured Notes** card on its Modify editor - `NotesTemplate` for that owner, keyed on it, under a "Structured Notes" `SectionHeader`. Rendered outside the editor's form; nothing without an `ownerId`. |
| `forms/FranchiseRibbon.jsx` | The Modify editor's "Other entries in this franchise" ribbon, above the editor card of every media type: the `entries` sharing `franchiseId`, minus `excludeId`, grouped by series from `allSeries` and sorted by display name, each a chip (badged by `badge(entry)`) that calls `onOpen`. Renders nothing without a franchise or siblings. `Modify.jsx` picks the entries, franchise and badge per type. |
| `forms/CastEditor.jsx` | The anime/anime-movie/manga/book/h-comic/hentai/game Add/Modify cast table. Controlled like `BookUnitsEditor` — the parent owns `value` and gets every change through `onChange` — and writes nothing: it only reads, to search the characters, identities and seiyuu its comboboxes offer, to import a cast and to sync from an original. **Nothing in the cast is created before the save.** A character combobox (debounced `GET /api/character/?name=`, existing matches shown with the entries they already appear in, plus a synthetic "Create new character named X" choice, marked `pinned` so ten or more matches never push it out of the list — never find-or-create: reusing a match silently would fuse two unrelated casts) marks the row new when that choice is picked: `character_id` null and a `new_character` carrying the typed name as `name_cn` with `display_name_field: "cn"`, plus `gender: "女"` when `NEW_CAST_CHARACTER_GENDER` names one for the editor's media type — h-comic and hentai — and a `key` the character's identity rows share. A seiyuu combobox per voice line: text typed and never picked is matched, on leaving the box, against the loaded seiyuu list by display name, ignoring case, and otherwise marks the voice's `new_person` (`{name}`), which the save finds by MAL id, then by name, or creates. A character, identity or seiyuu marked new shows a **new** chip ("Created when the media entry is saved"). The save carries the marks (`lib/castSave.js`) and asks how to create the new characters first (`hooks/useCastCreate.jsx`, `CastCreateModal`; see [admin-pages.md](admin-pages.md), "New characters in the cast"); new identities and seiyuu are created without asking, and Cancel or a refused save creates nothing. The seiyuu box does not keep the alphabetical order its list arrives in (`GET /api/person/?role=seiyuu&scope=`, shared with every person picker): `byRatingThenAppearances` (`lib/peopleOrder.js`) puts them by `my_rating`, best first and unrated last, then by `credit_count` (castings), most first, and the box's `rankMatches` then puts what the typed text matches exact, then prefix, then contains, keeping that order inside each tier — so the ten shown are the best matches, not the first ten of the alphabet. Renders **without** the seiyuu column on manga/book/h-comic (`SEIYUU_MEDIA_TYPES` is anime, anime-movie, hentai and game), mirroring `ck_casting_voice_scope` so the UI cannot offer what the database will reject. One row per casting, on two lines so no cell is squeezed out on a narrow form: the first holds the character (or, on an identity row, the identity), role and photo, the second the seiyuu, the credited name and the remark (which wrap beneath the seiyuu when there is no room beside them). The character and seiyuu pickers share one fixed width, 16rem — about a long CJK name — so their columns line up; neither stretches, each shrinks rather than overflow a narrow form, and the credited name and remark share the rest of the second line. Below `sm` (a phone) there is no room for a fixed-width picker beside the role and photo, so each picker takes a full line, the role, photo and **+ Identity** wrap beneath the character, and the voice remark narrows to 6rem. **Two kinds of row.** A **main row** is the character as itself — its main identity, `identity_id` null — and has no Identity box. An **identity row** is the character cast as one of its other identities: a row holding an `identity_id`, or one carrying `identity_row`, the form-only marker **+ Identity** sets. **+ Identity** appears on a main row once it has a character, and inserts an identity row directly after it, with the same character and role and nothing else (photo, credited name, remark and voices are the identity's own), renumbering `position` and focusing the new row's Identity box. An identity row is drawn with a **dashed** border; its character is fixed and read as "identity of <character>" (to cast someone else, remove the row), and its drag grip is labelled with the identity's name. Its identity cell is a `ComboBox` labelled "Identity", placeholder "Identity name...", listing only that character's identities - fetched once per character from `GET /api/character-identity/?character_id=` - and offering "Create new identity named X" (`pinned`, like the character create and the same-name create below), which marks the row's `new_identity` - the typed name as `name_cn` with `display_name_field: "cn"` - for the save to create under the row's character, and fills the box. While the character has no identity of its own display name, the box also offers `Create identity named "<character>" (same as character)` from the moment it opens, typed text or not: it marks `new_identity: {same_as_character: true}`, and the save copies the character's four names and `display_name_field`, never its gender; typed text equal to the character's name gets this item and not the typed create. Identity text typed and never picked is resolved when the box loses focus - an exact, case-insensitive match among that character's identities is taken, anything else is cleared, so the box never shows a name the row does not hold; the row stays an identity row either way, and while it has no identity it shows "Pick or create an identity" under the box. An identity row with no identity **blocks the save**: Add and Modify check `castIdentityProblem` (`lib/castOrder.js`) before the entry is written and show a warning toast instead — saved, it would be a second main row of its character. A row carries `identity_id` and a read-only `identity_name`; the save's `castSavePayload` (`lib/castSave.js`) sends `identity_id` (or `new_identity`) and drops `identity_name` and `identity_row`. Rows are shown in the order given: Modify hands over a loaded cast in the detail page's order (`orderLoadedCast`), and nothing re-sorts while editing. The toolbar - **+ Add cast member**, **Import from MAL**, **Import main cast from MAL**, **Sync all from original**, **Import cast from…** and the status line - sits above the rows, so it stays in reach however long the cast grows. A second **+ Add cast member** sits under the last row once there is one, so several can be added in a row without returning to the toolbar. Either one appends the new row at the end - position is the billing order - scrolls it into view and focuses its Character box; **+ Identity** does the same for the identity row it inserts, focusing its Identity box. The other cells: the character (main rows only), seiyuu (when shown — a list of voice lines, each a seiyuu combobox, a "Voice remark" input such as `child` or `ep 13-`, and a remove button, with **+ Another seiyuu** below; a row with no voices shows one blank line, which adds nothing to the row until it is typed into), an optional role over `CHARACTER_ROLES` — Main, Core, Important Supporting, Supporting, Other — drawn as a select below `lg` and as `QuickPicks` chips ("Role quick picks") from `lg` up, where the row has room; clicking the pressed chip clears it (the casting's role; the save fills the character's own from it when that is blank; "—" is no role: the row holds `""`, and `castSavePayload` — the one cast payload Add and Modify share, which also drops rows naming no character, saved or new — sends it as `null`; it likewise sends only the voices that name a person or a new one, and a blank voice remark as `null`), a photo (a `compact` `ImagePicker` with no owner: upload, choose from the library or remove, and the picked storage key rides in the row's own `photo_file` with the save - empty means the row falls back to its identity's or the character's photo, which the picker shows dimmed from the row's read-only `fallback_photo_file` / `fallback_photo_focus` (from the cast read, an import, or a sync; a row moved to another character or identity drops it until it is saved or synced) and never sends - `castSavePayload` drops the `display_photo_*` and `fallback_photo_*` pairs; its focal point rides beside it in `photo_focus`, set through the picker's Adjust position. The picker reports a new picture and its cleared focus as two changes before the parent re-renders, so each row patch applies to the rows the previous patch produced), a credited name ("Credited name", placeholder "Name in this entry" - what this entry calls the character; `castSavePayload` sends it trimmed, and a blank one as `null`), a remark, and a drag grip (`DragHandle`) writing `position`. Given `franchiseId` (and `entryId` on Modify, which is left out), it offers **Import cast from…**: the other entries of the franchise that have a cast (`GET /api/casting/sources`), and choosing one appends that entry's cast after the rows already there — every field copied, voices included, photo, credited name and remark too, but not the casting id; voices are dropped on a type nobody voices, and a character this cast already has is skipped - "already has" meaning the same `(character, identity)`, so the same character under another identity is imported, and `identity_id` is copied with the row. Given `malLink` (the form's own `mal_link`), it offers **Import from MAL** and **Import main cast from MAL** beside **+ Add cast member** and **Import cast from…**: each `POST`s `{media_type, mal_link, character_ids, main_only}` to `/api/casting/mal` (`endpoints.casting.fromMal`), `character_ids` being every row's character, saved or not, and `main_only` true only from **Import main cast from MAL**, which takes just the characters MAL calls Main. The server writes nothing: it matches MAL's characters and Japanese seiyuu to existing rows — a held character with no MAL id by name too, so one added by hand comes back under its own id rather than as a new character — and answers with cast rows, a character or seiyuu it lacks marked new (`new_character` with MAL's names, id and portrait, keyed `mal:<id>`; a voice's `new_person`), plus `new_characters` and `new_people`, the counts of each; the rows are appended the same way, a character already in the cast skipped, and the save creates what they mark new. The clicked button reads "Importing from MAL…" (or "Importing main cast from MAL…"), and both are disabled while the request runs. Nothing is saved until the form is: a status line counts what came in and what was skipped, a main-cast import says "main characters" ("Imported 2 main characters from MyAnimeList"), and after a MAL import it also says how many new characters and seiyuu "will be created when the media entry is saved", and any warnings; a refused MAL import shows the server's `detail`. **Sync from original** (on every row with an original to read: a character, and on an identity row its identity too) and **Sync all from original** (beside **Import from MAL**, for every such row; rows with no character are skipped) `POST` `{media_type, entry_id, rows: [{character_id, identity_id}]}` to `/api/casting/originals` (`endpoints.casting.originals`) in one request — `entry_id` is null on Add, and on Modify keeps the entry's own rows from voting for the seiyuu. Each answer replaces its row's values in the form (`syncedRow`): the original's role and voices, each only when the original has one (a non-blank role, a non-empty voice list; voices only on a seiyuu type) - never the remark, which travels from cast row to character only, nor the credited name, which belongs to this entry alone; both are left as the row has them - and the row's own `photo_file` and `photo_focus` are always cleared so it falls back to the original's picture, whose `fallback_photo_file` / `fallback_photo_focus` the row takes so the photo cell can show it. A row whose character or identity changed while the request was out is left alone. The button reads "Syncing…" and both are disabled while a sync runs; the status line counts the rows synced, or shows the server's `detail` on a refusal. Like the imports, nothing is saved until the form is. |
| `forms/TagReplace.jsx` | The two pickers beside a form's classification tags, **Replace genres & labels from…** and **Compare with…**, drawn from one prop, `tags` - the form's `useTagSources` (below). Rendered by `GenreLabelFields` (the eight `GENRE_LABEL_TYPES`, with `GENRE_LABEL_KEYS`), by game's form body (Genre and Label), h-game's (Genre and the three H genres) and h-comic's and hentai's (the three H genres) - the last three with `what="genres"`, which reads "Replace genres from…" and "Compare genres with" since they carry no label. Both offer the same media entries, each with its tag count: when the form has a series, split into two `<optgroup>`s, **This series** first and **Rest of the franchise** after, from each row's `series_id`; without one, flat. Choosing in Replace **replaces** every one of the fields with that media entry's value through the form's updater - a field the source has empty is cleared, not kept - and a status line reads "Replaced genres & labels with <media entry>'s. Save to keep them." Choosing in Compare sets the comparison, which `TagCompare` draws; its blank option clears it. Focusing either picker reads the list again. Nothing is saved until the form is. Renders nothing when there is no franchise or no media entry to offer. |
| `forms/TagCompare.jsx` | `{ tags, field, value }`: under one tag field, the media entry picked in **Compare with…** set against `value`, the form's current, unsaved value of `field` - their tags as read-only `Chip`s in up to three runs, each under its mono label: **Shared** (ink), **Only here** (muted; this form's alone) and **Only there** (muted; the compared media entry's alone). A run with no tag is left out, and nothing is drawn while nothing is compared or when neither side holds a tag in the field. Tags are compared as written, after trimming. |
| `hooks/useTagSources.js` | `useTagSources({ mediaType, franchiseId, seriesId, entryId, fields, what, onChange })`, what `TagReplace` and `TagCompare` read. It reads `GET /api/<type>/?franchise_id=` - the ordinary list endpoint, newest first, through the viewer's visibility - and offers the media entries of that one media type, other than `entryId` (Modify only), that carry at least one of `fields`. Tags are scoped per media type, so no other type's media entries are offered. The list is read again when `entryId` changes - Modify switching media entry in place keeps the form mounted - and when either picker is focused; and a replace or a comparison first reads the picked media entry itself (`GET /api/<type>/{id}`), falling back to the listed copy if that read fails, so neither ever uses tags from before the source's last save. The comparison is held for one scope - media type, franchise, series and `entryId` - and is dropped when any of them changes or when the compared media entry leaves the offered list. Also exports `splitTags(value)`: a comma string or an array as its trimmed, non-blank tags. |
| `forms/GenreLabelFields.jsx` | The **Genres & Labels** section of the eight types in `GENRE_LABEL_TYPES`, on both their Add and Modify tabs: a section header and one `MultiSelect` per field in `GENRE_LABEL_FIELDS`. Props: `mediaType`, `values` (the tab's form state), `onChange(key, value)` (its updater), `sources` (the suggestion bag), and `franchiseId`, `seriesId` and `entryId` (Modify only), which it hands to `useTagSources` for the `TagReplace` pickers below the three and the `TagCompare` under each. Each picker offers its category's values scoped to `mediaType` or to no type, through `getSourceValues`. Game draws its own Genre, Theme and Label, and the gated types their own genres, so none of them uses it |
| `hooks/useCasting.js` | TanStack Query hook over `GET /api/casting/{media_type}/{entry_id}`, read by Modify, by the AniManga detail pages' Cast section and by the h-comic page, which also hands the cast's names to the Highlights `names` inputs. A cast is saved inside its media entry's Add or Modify request (`cast`, built by `castSavePayload`, below), not by a request of its own. |
| `lib/castSave.js` | A cast as a save sends it. `castSavePayload(cast)`: the rows naming a character, saved or new, each with `character_id` or `new_character`, `identity_id` or `new_identity`, the voices naming a person or a `new_person`, and the casting fields (payload rules under `CastEditor` above). `newCastCharacters(cast)`: the distinct new characters, in cast order, by `key` - `{key, newCharacter, remark, rows}`, the remark being the first row's. `quickCreateCharacter(...)`: the new character as its row holds it, the cast row's remark carried over when it has none. `withNewCharacters(cast, characters, answers)`: the cast with each new character replaced by its answer in every row sharing its key. |
| `hooks/useCastCreate.jsx` | `confirmNewCast(cast)`: answers the cast unchanged, without asking, when it holds no new character; otherwise shows `CastCreateModal` (rendered from `castCreateModal`) and answers the cast with every new character replaced by its answer, or `null` on Cancel. Add and Modify call it once per save, after their checks. |
| `lib/castOrder.js` | The one order a cast is shown in, and the identity-row rules. `sortCast(cast)`: `CHARACTER_ROLES` order (`castRoleRank`; no role last), then `position` — the cast slip's order. `orderLoadedCast(cast)`: sorted the same way and renumbered so `position` is the order shown; Modify applies it to the loaded cast, on load and again after a save (the save replaces the edited item and the refetched cast reloads), never while editing. `isIdentityRow(row)`: the row has an `identity_id` or carries `identity_row`. `castIdentityProblem(cast)`: the message when a row with a character is an identity row with no identity, else null. |
| `info/VoicedPartCard.jsx` | One part a seiyuu voiced, on the person page's seiyuu groups - the part leads and the entry follows. The picture is the server-resolved `display_photo_file` (casting, else identity, else character) and links, outside the tab order, to the part's page; beneath it the role chip (the casting's `character_role`) and, on an identity, a dashed **Identity** chip and a dashed frame on the picture; then the name, worded as `CastSection`'s rows are - the credited name when the casting has one, linking to the identity's page (else the character's), with the identity's (else the character's) own name beneath it, "identity of <character>" as a sibling link on an identity, the voice remark in brackets, and the casting's own `casting_remark` beneath it, clamped to two lines (`data-cast-remark`). The foot is the entry: a small cover, title and year, linking to it. Keyed by `casting_id`, since one entry can hold several parts. |
| `info/CastingCard.jsx` | One appearance on the character and identity pages: cover and title linking to the entry, an "as <identity>" line when the row names an identity - "as <credited name>" instead when the casting has one, followed by "· <identity>" when it also names an identity - the casting's own `remark` clamped to two lines (`data-cast-remark`), the year (or "Undated"), and every seiyuu of that row beneath as a sibling person link with its remark in brackets. `hideIdentity` drops the identity from that line, for the identity page, where every row is that identity; a credited name is still shown. |
| `info/IdentityCard.jsx` | A card for one identity: photo (`display_photo_file` / `display_photo_focus`), display name, every other non-empty name and `display_gender`, linking to `/identity/<public_id>/<slug>` (plain markup with no `public_id`). `to` overrides the link and `label` puts a small caption above the name. The character page's Identities section uses it plain; the identity page's Character section uses it for the character (`label="Character"`, `to` the character's page) and for the other identities (`label="Identity"`). |
| `info/EntityHeading.jsx` | The head of every entity detail page: one mono line with the kind (`kind`: Person, Studio, …) and beside it `count`, then the name as the page's `h1`. `creditedEntries(n)` ("3 credited entries") and `appearances(n)` ("1 appearance") word the count. |
| `info/EntityLinksCard.jsx` | The **Links** slip in an entity page's left column, under My rating: one `SourceLink` row per set field of `links` (`[{ field, site }]`), the site's icon and name with the external-link mark, in the list's order; nothing at all when no field is set. `ENTITY_LINKS` holds each type's list - person IMDb, MyAnimeList, AniList, Twitter, Instagram, pixiv; studio MyAnimeList, AniList, IGDB, Website; publisher IGDB, Website; character (and an identity, reading its character) MyAnimeList, AniList. |
| `info/CompanyCredits.jsx` | A studio's or publisher's credits: the credit sort, then one section per `/entries` group, each entry a `MediaCard variant="credit"`; "No credited entries" for no groups. Its named export `CreditSortControl({ creditSort })` is the `SortControl` for a `useCreditSort()` state, which the person page draws above its own groups too. |
| `hooks/useCreditSort.js` | The credit lists' one sort and direction (`useSortState`), with `options` (`creditSortOptions(ownData)`) and `sorted(entries, mediaType)`. |
| `lib/creditSorts.js` | `creditSortOptions(ownData)`: Release date (the default, newest first), My rating (best first, only with `ownData`), Public rating (highest first). `publicRating(type, entry)`: Metacritic on a game and an h-game, MAL on every other type. `sortCredits(entries, type, sort, reversed)`: a sorted copy, an entry with no value for the sort last in both directions - so not `directed`, which would bring the blanks to the top - and a tie by release date, newest first. |
| `info/GenresCard.jsx` | `GenresCard({ item })`: the **Genres** `InfoCard` of the anime, anime movie, movie, TV, cartoon, manga, book and comic detail pages - directly below Information, on manga and book below Production, and on comic after its Events card - Genre (Main) and Genre (Sub) side by side, Label below, the same card shape the game page uses for its Genre / Theme / Label. Renders nothing when none of `genre_main`, `genre_sub` or `label` holds a value (`hasGenreTags(item)`); one set and another not gives the unset one the card's "—". Content labels are not these and stay with `ContentLabelChips`. |
| `info/BookUnitParts.jsx` | How a book unit is drawn wherever units are listed - the book detail page's Units slip and Future Releases' Books tab: `unitName(unit)` (`name_cn` / `name_en` joined, else `display_key`), `UnitCoverThumb` (the unit's `cover_image_file` at thumbnail size through `LazyImage`, alt "Cover of <display_key>"; nothing without a cover) and `UnitReleaseDates` ("JP 2027-03 · TW 2027-09-15", leaving out an unset date; nothing with neither). |
| `info/tagChips.jsx` | `tagChips(values)`: an appearance or trait list as a row of `Chip`s, or null for an empty list so the `InfoCard` row shows its "—". Used by the character and identity pages. |
| `info/CastSection.jsx` | The read-only **Cast** slip every AniManga detail page draws — Anime, AnimeMovie, Manga, Book, HComic and Hentai — from the `useCasting` rows; renders nothing for an empty cast. Rows sort by `sortCast` (`lib/castOrder.js`: Main, Core, Important Supporting, Supporting, Other, then no role, then `position`). Each row is a thumbnail (the row's `display_photo_file` / `display_photo_focus`, the resolved pair), a role chip, the character link - for a row that names an identity, a dashed frame on the thumbnail (`data-identity-thumb`) and a dashed **Identity** chip (`Chip dashed`) after the role chip, then the identity's name as the headline linking to the identity's page (`/identity/<identity_public_id>/<slug>`), then "identity of <character>" with the character's name as a sibling link to its page - and, when the casting has a `credited_name` (what this entry calls the character), that name as the link's text, with the identity's (else the character's) own name in small faint text beneath it (`data-real-name`) - and, when the casting has voices, "voiced by" and every seiyuu as a person link, separated by "·", each with its voice remark in brackets - and, when the casting has a `remark`, that remark on a line of its own beneath (`data-cast-remark`). Every character, identity and seiyuu name goes through `EntityName`: a link when `useEntityHref` gives a path, a plain `<span>` when it does not, as for a viewer without `view.character` (characters and identities) or `view.person` (seiyuu). Collapsed it shows every Main character; **Show core cast (+N)** expands to Main and Core and **Show main cast only** collapses back; **Show full cast (N)** opens a dialog (`FullCastModal`, closed by Escape, Close or a press that starts on the backdrop) listing every row. With no Main character the collapsed view starts at Core; a cast with no Main or Core character is shown whole, with no tier controls. Identity rows of a character that also has a main row in the cast are **hidden by default** (`hideableIdentities`); **Show identities (N)** / **Hide identities** (`IdentityToggle`) toggles them, one state shared by the slip and the dialog, not persisted. An identity row whose character has no main row is always shown and not counted in N, and the tiers and their counts are worked out over the rows the toggle leaves visible. |
| `info/WorkGallery.jsx` | An author's or illustrator's gallery of works on the person page, from `GET /api/person/{id}/work-images`: a **Works** slip with the count, then a 2-4 column grid of square library thumbnails (`data-focus="none"`: a gallery picture has no focal point), each with its caption under it. The app has no lightbox, so a tile links to the full picture in a new tab. Asks only for a person whose `roles` hold `author` or `illustrator`; draws nothing while loading or for an empty gallery, and "Works could not be loaded." in the slip if the read fails. Edited in the person form (`WorkImagesEditor`). |
| `info/ClubMembership.jsx` | Club membership on the person page, over `GET`/`PUT /api/person/{id}/clubs` and `/members`. A club (a person holding the `club` role) lists its **Members** in the club's order; an admin edits them with a drag grip per member (a draft until Save), remove and a search to add, and Save PUTs the whole ordered `member_ids`. A person lists the **Clubs** they belong to (ordered by name, so no grips); an admin is offered that editor on anyone holding an `h-comic`-scoped role. Renders and fetches nothing for a session that cannot see h-comic. |

The studio and publisher pages draw their credits as `MediaCard`s
(`variant="credit"`), from the card fields their `/entries` endpoints carry.
The person page keeps a small local card - cover, title and media type - and
the character and identity pages `CastingCard`, because what they list is a
work credited or a part cast, not the work's library card.
