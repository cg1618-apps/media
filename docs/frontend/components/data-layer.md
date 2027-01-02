# Data layer and contexts

Last verified: 2027-01-02

## Data layer

**Requests**

| Piece | What it does |
|---|---|
| `api/client.js` `fetchJson(url, init)` | `fetch` with `credentials: "include"`; parses JSON; **throws** on `!res.ok` with the server `detail`. There is no automatic redirect on 401: a stale session surfaces as a thrown error |
| `api/endpoints.js` | The only place URLs are spelled. `resource(type)` gives `list/detail/create/update/patch/remove/complete` for every `MEDIA_CONFIG` key; named groups cover auth, options, roles, users, contentLabels, seasonal, statistics, announcements, order, mediaRelation, gameChoice, formDefaults, person, studio, credits, system, quotes, memes, dataControl and resources (the Resources tree: plural, because `resource` is the media builder) |

**Reading**

| Piece | What it does |
|---|---|
| `hooks/useApiQuery(key, url, {params})` | `useQuery` wrapper; the key becomes `[...key, params]` when params exist |
| `hooks/useMediaList(type, {params})` | List query keyed `["media-list", type, params]`; `LIST_OPTIONS = { params: { limit: 2000 } }` is the full-table convention |
| `hooks/useMediaItem(type, id)` | Detail query keyed by `mediaItemQueryKey` |
| `hooks/useMediaCacheUpdate(type, id)` | `setMediaItem`, `fetchMediaItem`, `invalidateMedia` for optimistic detail updates |
| `hooks/useGlobalMediaSearch(query)` | Debounced `/api/search/?q=&limit=10`, flattened to entry hits for pickers |
| `hooks/useWideScreen()` | Whether the window is at `lg` or wider, for a card that changes column or splits on a narrow screen; anything a class can do uses `lg:` |
| `hooks/useViewScope()` | What this viewer may read, as flags - see [useViewScope](#useviewscope) |
| `hooks/usePickerData(mode, typesKey)` | One random picker mode's entries (`{type, item}`, on the library pages' cache keys), its FilterDefs (personal ones only with `ownData`; [RandomPicker](../pages/random-picker.md#randompicker--random--randomtype)), its stored default filters (`["random-picker-defaults", mode]`; unreadable defaults count as none) and `defaultWeighted` (true unless saved off). Shared by the picker and Picker Defaults |
| `pages/plan/usePlanData` | The Plan page's lists (franchise, series and the twelve entry types, each gated one only for a session that can see it) plus `["plan-next"]` |

**Writing**

| Piece | What it does |
|---|---|
| `hooks/useStatusToggle(type)` | The caller's own status, progress and plan flags on one entry - see [The viewer's own writes](#the-viewers-own-writes) |
| `api/myList.js`, `api/listWriteQueue.js` | The single list write, and the queue that keeps quick clicks in order - same section |
| `api/mutations/*` | `useMutation` wrappers per feature - see [Mutation hooks](#mutation-hooks) |
| `hooks/useDuplicateWarning()` | `confirmNotDuplicate(type, form, excludeId)` posts the form's names to `POST /api/<type>/name-matches` and answers `true` at once when nothing matches (or the check fails); else it shows `DuplicateWarningModal` (rendered from `duplicateModal`) and answers whether Proceed Anyway was pressed. `excludeId` is the record being modified |
| `hooks/useGroupQuickCreate({ showToast, onCollectionCreated, onFranchiseCreated, onSeriesCreated })` | A save's collection, franchise and series creation - see [useGroupQuickCreate](#usegroupquickcreate) |

**List state**

| Piece | What it does |
|---|---|
| `hooks/useLibraryState` | Search/filter/sort/view state for `LibraryLayout`; nothing is persisted. A chosen sort the config does not offer falls back to its first (`resolveSortKey`) |
| `hooks/useSortState(defaultSort)` | A sort and its direction together: `{ sort, setSort, reversed, setReversed }`. Choosing a different sort starts it in its natural direction again. Every library, the collection hub's member grid and the hubs' Characters tab use it; a hub media tab keeps the same pair in its view |
| `hooks/useFilterState(filterDefs, data, initial?)` | The values of a list of FilterDefs - see [useFilterState](#usefilterstate) |
| `hooks/useIncrementalList(items, batch = 60)` | Draws a long list a batch at a time - see [useIncrementalList](#useincrementallist) |
| `hooks/useFormDefaults` | The `/defaults` config - see [useFormDefaults](#useformdefaults) |

Query defaults (`main.jsx`): `staleTime` 30 s, `retry` 1, no refetch on window
focus. Query keys in use: `["media-list", type(, params)]`, media item keys,
`["plan-next"]`, `["quotes-grouped"]`, `["memes-grouped"]`, `["resources"]`,
`["game-choice-graph", gameId]`, `["announcements"]`,
`["api","search",{q,scope}]`.

Two data idioms coexist: react-query hooks (libraries, detail pages,
statistics, plan, quotes/memes, resources, search) and raw `fetch` in `useEffect`
(hub pages, Collection/Franchise libraries, seasonal pages, most admin
pages). Writes in the raw-fetch pages update local state only, so a status
toggled inside a hub does not update the library cache until it goes stale.

### The viewer's own writes

`useStatusToggle(type)` is the one route for a viewer's status, progress and
plan flags:

- A plan flag (`PLAN_FLAG_KEYS`: `watch_next`, `to_rewatch` and each type's
  spelling) goes to `PUT /api/me/plan-flags/{id}`, every other key to `PUT
  /api/me/list/{id}`. Only an explicit `catalogue` payload (MediaCard's bolt,
  which marks the work released) goes to the entry `PATCH`.
- It answers the cached entry with the saved values folded in (`foldListRow`,
  `lib/listRowFold.js`, which recomputes anime's `cum_ep_fin`). A save that finished the row by count
  answers the media entry re-read from the server instead, so an editor sees the
  work's new status (Finished Airing, 完結), and refetches the type's library
  lists.
- It writes through to the item and to every `["media-list", type]` cache entry.
  It maps over lists, which is why the plan-next query must live under its own
  key. The type's `["media-item", type]` caches are marked stale without
  refetching an open one.

`putMyListRow(mediaId, fields)` (`api/myList.js`) is the plain `PUT
/api/me/list/{id}`, answering the saved row as the entry's own keys. The
dashboard's and Seasonal's steppers use it.

**The viewer's writes for one media entry are sent one at a time, in click
order** (`enqueueListWrite`, `api/listWriteQueue.js`): each waits for the one
before it to settle, a failed one included. Different media entries do not wait
for each other. Every caller that settles an answer (`useStatusToggle`,
`useOwnTrackerSave`, the dashboard's and Seasonal's steppers) must ask
`hasNewerListWrite(mediaId)` first, and apply only the last write's answer or
revert, so quick +/- clicks never fall back to an earlier count.

### Mutation hooks

Each invalidates its own query key when it settles.

- **`useResourceMutations.js`** - `useCreateResource`, `usePatchResource`,
  `useDeleteResource`, `useReorderResources`, for `/api/resources`
  (`RESOURCES_QUERY_KEY`). The reorder applies the move to the cache first
  (`applyReorder`) and restores the previous tree on failure.
- **`useRequestMutations.js`** - requests and reports. `useMyRequests(status?)`
  and `useRequestInbox(status = "open")` read; `useFileRequest`,
  `useEditRequest` (`{id, data}`), `useSetRequestStatus` (`{id, status,
  response?}`) and `useDeleteRequest` write. Each write invalidates the whole
  `["requests"]` prefix, so both pages and every status filter refetch.
- **`useMyRatingMutations.js`** - the caller's own ratings.
  - `useSaveMyRating()` sends `PUT /api/me/ratings/{owner_type}/{owner_id}` with
    a partial `{my_rating?, expectation?}`.
  - `useMyRatingSaver(ownerType, ownerId, setRow)` wraps it for one page: it
    folds the answer into the page's row, `expectation` under the tier's own
    field (`EXPECTATION_FIELD`), and toasts.
  - `useSaveMyBookUnit(bookId)` sends `PUT /api/me/book-units/{unit_id}`
    (`{my_rating?, remark?}`). The book page's Units card calls it with the
    book's `public_id`.
- **`useGameChoiceMutations.js`** - one game's choice graph
  ([routes](../../systems/game-choices.md)). `useChoiceGraph(gameId)` is idle
  without a game id; `useChoiceTree(gameId, nodeId, enabled)` (an item and what
  follows it) sits under the same key, so it is refetched with the graph. The
  writes are `useCreateChoiceGroup`, `usePatchChoiceGroup`,
  `useDeleteChoiceGroup`, `useCreateChoiceNode`, `usePatchChoiceNode`,
  `useDeleteChoiceNode`, `useAddNextChoiceNode`, `useInsertChoiceNode`,
  `useUnlinkChoiceNode`, `useCreateChoiceEdge`, `useDeleteChoiceEdge` and
  `useSetChoiceMark`. No optimistic update: the graph is small and its layout a
  pure function of the rows.

### useViewScope

The member-only reading surfaces as flags, one per `view.*` permission:
`{ studio, publisher, person, character, search, randomPicker }`. `person`
covers seiyuu, who are people, and `character` covers identities.

`ownData` (`self.list`) says whether the viewer keeps a list, so whether there is
one to draw: its status, progress and plan flags, its ratings and expectations,
its remarks on entries and groups, and its book unit ratings and remarks.

All are false outside an `AuthProvider`. A component that draws or fetches
something a guest may not read asks this rather than spelling the key itself
([The guest scope](../pages.md#the-guest-scope)).

### useFilterState

It opens on `initial` (else empty) and gives `toggleFilter`, `clearFilters` (all
empty), `resetFilters` (back to `initial`), `activeFilterCount` and the derived
options of `set-dynamic` defs. `useLibraryState`, the random picker and Picker
Defaults share it. The defs and `initial` are read once, so a caller whose defs
change must remount.

`useEntityFilterState(filterDefs, data)` is the entity libraries' form: `initial`
is the empty state, and `isDefault` lets the page hand `FilterPanel` its
`resetFilters` only once the state has moved off it.

### useIncrementalList

`visible` is the first `batch` items and grows by `batch` as `sentinelRef`, an
empty element rendered after the grid, nears the screen; `hasMore` says whether it
can still grow. The library grids use it.

A list with different items, or another order, starts again from one batch.
Items are compared by `system_id`, so a row a save hands back as a new object
keeps the length drawn and the scroll position. Without an
`IntersectionObserver` every item is visible.

### useFormDefaults

- `useFormDefaults()` is the query for the whole config (`GET
  /api/form-defaults/`), shared by `/defaults`, Add and Modify. `data` is
  undefined until it loads and on a failure, which every reader takes as the
  built-ins (`NO_FORM_DEFAULTS`). It does not retry.
- `loadFormDefaults(queryClient)` reads it through the same cache for a page that
  seeds its forms before first paint, and never throws.
- Applying a config (`resolveDefaults`, `coerceToShape`) skips a stored select
  value its options do not offer, so it cannot sit hidden behind a blank select
  and be posted.
- Repeater defaults (source rows, game copies) arrive with any `system_id`
  stripped, because a default row is a template that must insert, never update.
- The restricted source rows come from the picked prefill instead
  (`prefillPicks`, `startingSources`), and on h-comic from the region the form
  starts on.

### useGroupQuickCreate

`createMissingGroups({ collectionId, franchiseId, seriesId, collection,
franchise, series, update })` runs, for each group named by typing (collection,
then franchise, then series), the name
check, `GroupMatchModal` on a match, and `GroupCreateModal` (rendered from
`groupCreateModal`). Each group is POSTed as it is confirmed, the series under the
franchise just created, and written into the form through `update(key, value)`. It
answers their ids, or `null` when a pop-up was cancelled or a create failed. The
dialogs are described in [Add page: saving](../admin-pages/add-saving.md).

## Contexts

- **`AuthContext`** - who is signed in, from `GET /api/auth/me` on mount.
  - It exposes `username`, `role`, `permissions`, `features` (the account's
    feature switches by name), `loading`, `visibleGatedTypes` (read through
    `lib/gatedTypes.js`, never directly) and `refetchAuth()`.
  - `has(permission)` and `hasFeature(name)` are plain membership tests, for
    every role: nothing short-circuits them.
  - `isAdmin` means `manage.catalog`, "may edit the catalogue", so it is true for
    `super` and false for the admin account.
  - `ProtectedRoute` and the nav gate on `has(...)`, or on `hasFeature(...)` for
    a row or route carrying `feature`, the same question on both for one page.
  - Catalogue edit controls gate on `isAdmin`, except the notes page's, which
    gate [per section](notes.md#who-may-write-the-providers-not-a-prop).
  - A control belonging to the administrator asks its own key: the role chip
    `isAdmin || has("admin.authz")`, Back up `has("manage.pipelines")`, the
    announcement editor on `/system` `has("manage.announcements")`. The guest
    scope's flags are read through `useViewScope()`.
  - `refetchAuth()` is *not* how an identity change is applied. Sign-in, sign-out
    and an access-mode switch each call `hardNavigate()` (`lib/hardNavigate.js`)
    and load the page again, because the cached answers around them belong to the
    outgoing identity ([authentication.md](../../authentication.md)).
- **`ThemeContext`** - `theme` (`"light"|"dark"`, what is on screen),
  `preference` (`"light"|"dark"|"system"`), `setTheme`, `toggle`. The choice is
  stored in `localStorage["cg1618:theme"]`; `"system"` follows
  `prefers-color-scheme` live. Its only DOM effect is `<html data-theme="…">`,
  which `index.html` stamps before the first paint (no flash).
  `useThemeOrLight()` returns `"light"` with no provider mounted (leaf
  components rendered in isolation, e.g. the relations canvas).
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
    and `/series/4` "Series". A path nothing claims reads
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
