# Frontend Components, Data Layer and Theming

Last verified: 2026-12-16

Page-by-page construction is in [pages.md](pages.md)
and [admin-pages.md](admin-pages.md); what each screen does is in
[../business-logic/](../business-logic/README.md).

## Pages

| Page | Holds |
|---|---|
| [Data layer and contexts](components/data-layer.md) | queries, mutations, the React contexts |
| [Config catalog, theming and filters](components/config-and-filters.md) | `src/config/`, light and dark mode, FilterPanel, dropdown lists |
| [Components: layout, cards and trackers](components/layout-and-cards.md) | `layout`, `hub`, `cards`, `dashboard`, `seasonal`, `tracker` |
| [Components: info slips](components/info.md) | `components/info` |
| [Components: forms](components/forms.md) | `components/forms` |
| [Components: shared controls and small folders](components/shared.md) | `ui`, `modals`, `requests`, `needs-work`, `plan`, `resources`, `picker`, `relations`, `game-choices`, `charts` |
| [Components: notes](components/notes.md) | the notes page and its section components |
| [Entity components: forms](components/entity-forms.md) | what the Add and Modify forms use for people, companies, characters and tags |
| [Entity components: display](components/entity-display.md) | cards, info slips and library helpers for entities |
| [Entity components: cast](components/cast.md) | the cast editor, cast display, casting helpers |
| [`lib/` utilities](components/lib.md) | `src/lib/` |
| [In-page table of contents](components/table-of-contents.md) | the contents rail on long pages |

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

## The access-mode admin pages (`pages/admin/`)

`AccessModes.jsx` and the access-mode part of `Users.jsx`'s edit dialog edit
the **object axis** - which entries and fields a session can reach (what each
page shows: [frontend/admin-pages/accounts.md](admin-pages/accounts.md#roles-users-access-modes-content-labels)).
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
  [data-model.md](../data-model.md)). The route param is `publicId`; each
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

Behaviour: [access](../business-logic/access/roles-and-visibility.md#content-labels-and-gated-types-who-sees-what), [R9](../business-logic/R09-labels-and-gated-types.md).

A **gated type** is a media type whose every entry carries a required content
label - today `h-comic`, `h-game` and `hentai`
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#gated-types)). A session whose access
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
5. `pages/add-tabs/<Type>AddTab.jsx`, `pages/modify-tabs/<Type>ModifyTab.jsx`, entries in `config/adminTabs.js`, `formFactories.js`, `formFields/fieldMeta.js`, `lib/payloads.js`, and the submit/save handlers in `Add.jsx` / `Modify.jsx`. Export `<Type>FormBody` and `<Type>LineageFields` from the Add tab and render both from the Modify tab, as every media type does, in the canonical section order — see "Entry form layout" in [Admin Pages](admin-pages/add.md#entry-form-layout) — and add the type to `pages/add-tabs/FormLayout.test.jsx`.
6. `hooks/useEntryLists.js` `MEDIA_LIST_TYPES` (Add, Modify and Delete read it), `pages/plan/usePlanData.js`, `pages/statistics/useStatisticsData.js` (+ `StatsCompletions.jsx` and `completionGroups.js`, `utils/statsUtils.js`), `Index.jsx` divisions, `Completions.jsx`, `Search.jsx`, `NavSearch.jsx` scopes and quotas, `GroupedEntryPage.jsx` `MEDIA_TYPE_FILTERS`, `navigation.js`, `lib/status.js`, `lib/randomPicker.js` `PICKER_TYPES`, `libraryColumns.jsx`, `planNextGroups.js`, `mediaTypeColors.js`, and `scopeColors.js` plus the three `--c-scope-*` palettes in `index.css`.
7. Backend first: registry spec, pipeline spec, sheet tab — see [entry-types.md](../entry-types.md).
8. A **gated** type (one naming a required label) also needs its key in `GATED_TYPES` (and a franchise type stamped only for it in `GATED_FRANCHISE_TYPES`) in `lib/gatedTypes.js`, its nav row given `gatedType`, its library, detail and `/random/<type>` routes wrapped in `<ProtectedRoute gatedType>`, and every list above that names it rendered through the helper - see [Gated media types](#gated-media-types). `h-comic` is the worked example, and `h-game` the second: a gated type that is another type's copy (Game's) reuses that type's components - `ExternalSearchBox` takes a `searchUrl`, `GameCompletionBlock` takes `axes`, `SourcesCard` takes the extra storefront links - rather than forking them. `hentai` is the third. All three share the restricted franchise family: a gated type whose franchise may hold another family member's entries lists its franchise type in `FRANCHISE_FAMILY_FOR_TYPE`, uses `FamilyLineageFields` for its pickers, and has the hubs ask `inFranchiseFamily` rather than test the franchise type.
