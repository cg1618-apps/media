# Config catalog, theming and filters

Last verified: 2026-12-16

## Theming: light and dark mode

Colours are **semantic tokens** defined in `src/index.css` as Tailwind v4
`@theme` entries that reference runtime variables. Components use the token
utilities; the palette flips by `data-theme`.

The values each token takes in light and dark are in
[design-system.md](../design-system.md); this table maps each token to its role.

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
