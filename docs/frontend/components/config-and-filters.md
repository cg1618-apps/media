# Config catalog, theming and filters

Last verified: 2026-12-25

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
The relations canvas passes `colorMode={theme}` to ReactFlow. The typefaces are
in [Tokens](../design-system.md#tokens-indexcss).

## Config catalog (`src/config/`)

| File | Holds |
|---|---|
| `mediaRegistry.js` | `MEDIA_CONFIG`, one entry per type - see [mediaRegistry.js](#mediaregistryjs) |
| `navigation.js` | The nav as data - see [navigation.js](#navigationjs) |
| `statusGroups.js` | Status filter buckets and picker groups - see [statusGroups.js](#statusgroupsjs) |
| `entryFlags.js` | The flags each media type's Add and Modify form offers in the marks section: `ENTRY_FLAGS` (type → form keys, in order; every type has its Plan Next and Redo flag, the gated types no `is_pinged`), `ENTRY_FLAG_LABELS` (`is_pinged` **Pin to dashboard**, the three plan-next columns **Plan Next**, the three redo columns **Redo**) and `entryFlagsFor(type)` |
| `planNextGroups.js` | The Plan page's groups, labels, tabs and scopes - see [planNextGroups.js](#plannextgroupsjs) |
| `fieldOptions.js`, `useConstants.js` | The fallback enum arrays - see [fieldOptions.js](#fieldoptionsjs-and-useconstantsjs) |
| `formFactories.js` | The blank form of each type - see [formFactories.js](#formfactoriesjs) |
| `formFields/fieldMeta.js`, `formFields/index.js` | Field metadata (label, control, option source, coerce) for defaults and autofill |
| `scopeColors.js`, `orderColors.js` | The two places a type or a status is coloured ([colour exceptions](../design-system/colour-exceptions.md)) |
| `mediaTypeColors.js` | Media-type chip classes: one ink chip for every type, because colour never encodes a category |
| `namingConfigs.js` | Name-field order per type on the naming card |
| `nameOrder.js` | The display and sort orders of a name, a copy of `app/utils/name_order.py` |
| `adminTabs.js` | The Add / Modify tab bar |
| `weekdays.js`, `broadcastTimes.js` | Schedule constants |

### mediaRegistry.js

Per type `statusField`, `apiEndpoint`, `navPath` and `statusType`, including
collection, franchise and series. It is the source for `endpoints.resource`.

- `statusType` is the status axis: `watch`, `read` or, for `game` and `h-game`,
  `play` (`statusField: "playing_status"`).
- `h-comic` (`read`), `h-game` (`play`) and `hentai` (`watch`) are registered like
  any other type. Where they are drawn is decided by
  [the gate](../components.md#gated-media-types).
- `MEDIA_TYPE_LABELS` / `mediaTypeLabel(type)` name a bare type key for display
  (the character page's groups, the entity libraries' Entry type chips).

### navigation.js

`NAV_SECTIONS` is every tab and row with the key each asks, listed in
[The navigation model](../pages/navigation.md). Beside it:

- `LIBRARY_MEDIA_TYPE_PERMISSIONS`, the nine ordinary `media_type.*` keys;
- `activeItem`;
- `meets(has, needed)`: one permission, or any of a list;
- `visibleSections(sections, has, canSeeType, hasFeature)`, which filters rows as
  well as sections. With `canSeeType` left out every gated row is dropped, and
  with them the Restricted tab, which holds nothing else.

### statusGroups.js

- **Filter buckets**: `WATCHING_STATUS_GROUP`, `READING_STATUS_GROUP`,
  `PLAYING_STATUS_GROUP` (Paused and Temp Dropped are Stopped on all three).
- **Picker groups**: `STATUS_PICKER_GROUP` and `groupStatusOptions()`, which
  `components/ui/StatusOptions.jsx` renders as `<optgroup>`s.
- `AIRING_STATUS_CLS`.

Filter buckets and picker groups are separate splits of the same vocabulary. One
`STATUS_PICKER_GROUP` map covers all three status axes, because no value means
something different between them: Paused is Paused whether you watch, read or
play.

### planNextGroups.js

A hand-kept copy of `app/utils/plan_next_kinds.py`; keep them in sync. What each
Plan tab groups by is in
[Frontend-only groupings](../../systems/plan-next.md#frontend-only-groupings).

- **`game` and `h-game`** group a queued row by platform (`PLATFORM_GROUPS`), the
  caller's own choice, not by size: there is no count a game groups by. `h-game`
  is absent from `SIZE_GROUPS`, because a franchise or series h-game row is
  offered the size override, which must not list platforms.
- **`anime-movie`** has an empty `SIZE_GROUPS` entry, and **`h-comic`** and
  **`hentai`** none, so each of their tabs renders one ungrouped list.
- **`ALLOWED_SCOPES`**: a game is queued as an entry only but replayed at entry,
  series or franchise; an h-game takes all three for both kinds; h-comic and
  hentai take entry only for both.

### fieldOptions.js and useConstants.js

The fallback enum arrays, overwritten in place by `/api/constants` once on mount,
but only the arrays listed in `CONSTANTS_FALLBACK`. The values themselves are in
[constants](../../options/constants.md). Worth knowing:

| Arrays | Note |
|---|---|
| The eleven game vocabularies | All in the map: `PLAYING_STATUSES`, `GAME_TYPES`, `GAME_IS_MAIN`, `COMPLETION_LEVELS`, `GAME_COMPLETION_FLAGS`, `GAME_ACHIEVEMENT_FLAGS`, `GAME_RELEASE_STATUSES`, `GAME_STOREFRONTS`, `GAME_OWNERSHIP_KINDS`, `GAME_COPY_FORMATS`, `GAME_ACQUISITION_KINDS` |
| `GAME_IS_MAIN` (`game_is_main`) | Game and h-game's own `is_main` vocabulary (Main, Remake, Remaster), beside the shared `IS_MAIN` |
| `GAME_ACHIEVEMENT_FLAGS` (`game_achievement_flag`) | All Achievements' own. `GAME_ACHIEVEMENT_HINT` is frontend-only: the line the Game form shows under the field to tell Fully from Yes |
| `PRICE_CURRENCIES` | Not in the map and not served by `/api/constants`: a hand-kept copy of the backend's list, offered by a copy's price and sell currency selects |
| The seven h-game vocabularies (`H_GAME_*`) | In the map, under the `h_game_*` keys `/api/constants` serves only to a session that can see the type |
| `HENTAI_SOURCE_MATERIALS` (`hentai_source_material`) | Served the same way. A hentai also reads h-comic's originality and usefulness lists and anime's `AIRING_STATUSES` |
| `GENDERS` (`gender`), `PERSON_GENDERS` (`person_gender`) | A character's gender; a person's, 男 and 女 |
| `CONTENT_RATINGS` (`content_rating`) | The content rating of a person, studio, publisher and gallery picture. The labels live client-side in `CONTENT_RATING_LABELS` (`contentRatingLabel`, an unset value reading as Normal) |
| `CHARACTER_ROLES` (`character_role`) | Serves both a casting's role and a character's own role |

Helpers in the same file:

- `contentRatingsVisibleIn(modeKey)`: the ratings an access mode can be served -
  normal alone in safe, in normal and for an unknown mode, then up to the mode's
  own.
- `castRoleRank(role)`: the cast-list sort every AniManga detail page uses (the
  vocabulary's order, no role last).
- `NEW_CAST_CHARACTER_GENDER`: the gender `CastEditor` gives a character it
  creates, per media type (女 for h-comic and hentai, unset otherwise).

### formFactories.js

`freshForm(type)` gives a form's defaults. The ones that are not simply blank:

- `defaultGame` and `defaultHGame` start `is_main` on `"Main"`, where the other
  types start on `本傳`.
- `defaultAnime` starts `is_remake` at `false`, which has no blank.
- `defaultHComic` starts with `region: ""`, so the form shows no region-only field
  until one is chosen.
- `defaultHGame` starts its six multi-choice fields (`dialogue_audio`,
  `sound_effect`, `h_presentation`, `art_style`, `h_art_style`, `platform`) at
  `null`, "not recorded", distinct from `[]`, and its nullable boolean
  `steam_progress_sync` at the `""` tristate.
- `defaultHentai` carries cartoon's `ep_total` / `ep_fin` pair and no typed
  `mal_id`: the single-entry Replace, Fill and Replace derive it from `mal_link`.

## FilterPanel

`components/layout/FilterPanel.jsx` draws a list of FilterDefs (the shape is
documented in `hooks/useLibraryState.js`) as rows of chips, one row per def.
Within a def the chosen values OR; across defs they AND (`applyFilterDefs` in
`lib/libraryFilters.js`).

- **Clear all** empties every group. It shows when the caller passes
  `clearFilters` and a chip is on.
- **Reset**, beside it, puts the caller's opening state back. It shows when the
  caller passes `resetFilters`, which the entity libraries do while their state is
  off its default.

What a def may carry:

| Key | Effect |
|---|---|
| `parent: { label, children }` | A [parent chip](#parent-chips) over some of the values |
| `optionHint(value)` | The chip's hover `title`, plus a circled **?** after the label ("What the {label} options mean") whose tooltip lists every option with its hint. The watch libraries' Watch Status lists the stored statuses each chip includes (`watchStatusFilter` in `lib/libraryFilterDefs.js`) |
| `type: "range"` | A [minimum and a maximum](#range-filters) over one number |
| `row: "<name>"` | Consecutive defs with the same row are drawn side by side on one line, in def order; a def with no row keeps its own line. The TV show library puts Airing Type and Region on one row |
| `advanced: true` | Drawn in the [advanced section](#the-advanced-section) |

### Parent chips

```js
{ key, label, type: "set", options: [...], parent: { label, children: [...] }, match }
```

The parent is drawn after `options`, boxed with its children. The children are
ordinary values of the same Set and are not repeated in `options`, so `match`
never needs to know the parent exists.

- Clicking the parent (`toggleParentValues`): none or some children on → all on;
  all on → all off; values outside `children` are untouched.
- A child chip toggles only itself. The parent shows active only while every child
  is on (`isParentActive`), and one with no children is not drawn.
- It works through the caller's own `toggleFilter`, so any `useFilterState` caller
  gets parent chips with no extra wiring.

The character, person and studio libraries use it for **Restricted** over the
gated media types.

### Range filters

`rangeFilter` in `lib/libraryFilterDefs.js`. FilterPanel draws two number inputs
(`{label} minimum` / `{label} maximum`, then its `unit`).

- Either bound alone narrows, both are inclusive, and an item with no number never
  matches a set range.
- Its state is `{ min, max }`, set whole through `toggleFilter`. It counts as one
  active filter, and the random picker stores it as that object.
- The game library's HLTB Main + Extra and the anime libraries' Runtime are
  ranges.

### The advanced section

After every ordinary def, behind an **Advanced filters** toggle that opens
collapsed each time the panel mounts, so every visit to a library opens on the
ordinary filters.

- While collapsed, the toggle counts the chips switched on inside it, so a
  narrowing the viewer cannot see is never a silent one. Clear all empties those
  too.
- An advanced `set-dynamic` def with no chips is left out, and with none left there
  is no toggle.
- The random picker has no advanced section: it draws every def of its layout in
  order.

Which filters each library puts there:
[media types](../pages/libraries.md#advanced-filters),
[entities](../pages/entity-libraries.md).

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

Every type-or-choose input opens the same list. A new dropdown under an input uses
it too rather than drawing its own. The pieces, all from
`components/forms/SuggestList.jsx`:

| Piece | What it is |
|---|---|
| `SuggestList` | The list itself |
| `SuggestItem` | An option. A rich row (title over subtitle, a cover) passes `truncate={false}`; otherwise it is one truncated line |
| `SuggestNote` | A line that is not an option: "No matches found", "Loading entries to search from…", a "will be created as new" hint |
| `SuggestAction` | The label of a row that acts on the typed text |

Its users: `SuggestInput` (among others, the notes Song Type and song-link label
inputs), `ComboBox`, `MultiSelect`, the notes `NamesInput`
(`pages/notes/sections/`), the Add tabs' auto-fill box (`EntryAutofillSearch`) and
external search (`ExternalSearchBox`), and the title search on Modify and on
Delete.

### Where it opens

- It renders into `document.body`, placed under its anchor (`anchorRef`: the input,
  or the box around it), at least as wide as the anchor and 240 px tall at most. So
  no modal or scroll box clips it. It sits over the modals and the expanded relation
  graph, under the toasts.
- `visibleRows` caps it at that many rows instead, the rest reached by scrolling.
  Every notes form input passes `SUGGEST_ROWS` (4, `pages/notes/sections/ui.jsx`),
  so the list leaves the form's next inputs in reach.
- It follows scroll and resize, and flips above when there is no room below.
- **Room below is the visible area**: where the browser has a `visualViewport` it is
  measured against that, not `window.innerHeight`, because an iOS on-screen keyboard
  covers the bottom of the page without shrinking the window, and the list would
  open behind it.

### Picking

- **A press picks on mousedown** and cancels its default, so the input never blurs
  before the pick lands. That matters to inputs whose blur commits the typed text
  (`NamesInput`, the cast editor's seiyuu line). On a touch screen that mousedown
  fires only once a tap ends and never for a drag, so scrolling the list with a
  finger does not pick from it.
- The list stops mousedown from reaching `document`, so a "click outside closes it"
  listener treats a press on the portaled list as inside.
- **Keyboard**: `SuggestInput`, `ComboBox`, `MultiSelect` and `NamesInput` move a
  highlight with ArrowUp / ArrowDown (`stepActive`) and take it on Enter. With
  nothing highlighted, `SuggestInput` and `NamesInput` keep the typed text,
  `MultiSelect` adds it, and `ComboBox` leaves Enter to the form. The search pickers
  are pointer-only.

### Enter on a phone

Where typing and then Enter is how a value goes in (`MultiSelect`, `NamesInput`, and
`ExternalSearchBox` with `submitOnEnter`), Enter is read through
`hooks/useEnterToAdd.js`, and the same action is also a row to tap, after the
options: `Add "<text>"` (while the typed text is neither an option nor already held)
or `Search <source> for "<text>"`.

- `isEnterKey(e)` takes `key` "Enter" or `keyCode` 13 and refuses one that confirms
  an IME composition (`isComposing`, or `keyCode` 229).
- `useEnterSubmitGuard(inputRef, onEnter)` is needed because an Android keyboard can
  report its action key as keyCode 229, which no keydown check can read, yet the
  browser still submits the surrounding form: the page-wide Add or Modify form,
  which saves the entry. While the input has focus and `onEnter()` returns true, it
  takes that submit as the field's Enter and cancels it. An empty `MultiSelect` or
  `NamesInput` returns false, and the form submits as usual.
- These inputs carry `enterKeyHint` (`enter` on the two tag inputs, `search` on the
  external search), so the phone's action key reads as what it does.
