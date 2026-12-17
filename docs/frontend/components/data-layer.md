# Data layer and contexts

Last verified: 2026-12-16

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
| `hooks/useViewScope()` | The member-only reading surfaces as flags - `{ studio, publisher, person, character, search, randomPicker }`, one per `view.*` permission (`person` covers seiyuu, who are people, `character` covers identities) - plus `ownData` (`self.list`): whether the viewer keeps a list - its status, progress and plan flags, written through `/api/me` - and its own ratings, expectations, remarks on entries and groups, and book unit ratings and remarks, so whether there is one to draw (`has()` from `AuthContext`; all false outside an `AuthProvider`). A component that draws or fetches something a guest may not read asks this rather than spelling the key itself - see [pages.md, "The guest scope"](../pages.md#the-guest-scope). |
| `hooks/usePickerData(mode, typesKey)` | One random picker mode's entries (`{type, item}` over the types' lists, on the library pages' cache keys), its FilterDefs (every def flagged `personal: true` only with `self.list`, `ownData` - see [pages.md, "RandomPicker"](../pages/random-picker.md#randompicker--random--randomtype)), its stored default filters resolved against them (`["random-picker-defaults", mode]`; unreadable defaults count as none), and `defaultWeighted` (true unless saved off). Shared by the picker and Picker Defaults. |
| `hooks/useFormDefaults` | `useFormDefaults()` is the query for the whole config (`GET /api/form-defaults/`, key `formDefaultsQueryKey()`), shared by `/defaults`, Add and Modify; `data` is undefined until it loads and on a failure, which every reader takes as the built-ins (`NO_FORM_DEFAULTS`). The query does not retry. `loadFormDefaults(queryClient)` reads it through the same cache for a page that seeds its forms before first paint, and never throws. Applies a config to a fresh form (`resolveDefaults`, `coerceToShape`). A stored select value its options do not offer is skipped, so it cannot sit hidden behind a blank select and be posted. Repeater defaults (source rows, game copies) arrive as arrays with any `system_id` stripped — a default row is a template that must insert, never update. The restricted source rows come from the picked prefill instead (`prefillPicks`, `startingSources`), and on h-comic from the region the form starts on. |
| `hooks/useDuplicateWarning()` | The Add and Modify saves' duplicate warning: `confirmNotDuplicate(type, form, excludeId)` posts the form's name columns to `POST /api/<type>/name-matches` and answers `true` at once when nothing matches (or the check fails), else shows `DuplicateWarningModal` (rendered from `duplicateModal`) and answers whether Proceed Anyway was pressed. `excludeId` is the media entry being modified. See [admin-pages.md](../admin-pages.md), "The duplicate warning". |
| `hooks/useGroupQuickCreate({ showToast, onCollectionCreated, onFranchiseCreated, onSeriesCreated })` | The Add and Modify saves' collection, franchise and series creation: `createMissingGroups({ collectionId, franchiseId, seriesId, collection, franchise, series, update })`, for each group named by typing - collection, franchise, series, in that order - posts its names to `POST /api/<tier>/name-matches`, shows `GroupMatchModal` on a match (Use existing, Create new, Cancel) and `GroupCreateModal` to create one (rendered from `groupCreateModal`), POSTs each as it is confirmed - the series under the franchise just created - writes each group used or created into the form through `update(key, value)`, and answers their ids - or `null` when a pop-up was cancelled or a create failed. See [admin-pages.md](../admin-pages.md), "Creating the missing franchise and series". |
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
  See [frontend/admin-pages/modify.md](../admin-pages/modify.md#modify-modifyjsx).
- **`RestrictedPrefillContext`** — the form-defaults config, provided by the
  Add and Modify pages, so the Sources editors deep inside each tab prefill
  the names picked on `/defaults`. `usePrefillPicks(mediaType)` returns the
  type's `restricted_prefill`, or `null` (the built-ins) with no provider.
