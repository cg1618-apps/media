# Design system — "the archive"

Last verified: 2027-01-02

The UI is styled as a physical media archive: paper, ink, index slips,
spine labels and a rating stamp. The code lives in
`frontend/src/index.css` (tokens) and
`frontend/src/components/ui/primitives.jsx` (components).

## Pages

| Page | Holds |
|---|---|
| [Colour exceptions](design-system/colour-exceptions.md) | Where colour may name a type or a status, every type hue, contrast floors |
| [Drawing images](design-system/images.md) | Lazy loading, thumbnails, focal points and frames: rules 8 and 9 in full |

## Tokens (`index.css`)

| Token | Light | Dark | Use |
|---|---|---|---|
| `canvas` | `#ece9e2` bone | `#17150f` | page background |
| `surface` | `#f8f6f1` | `#211e18` | slips, tables, panels |
| `surface-2` / `surface-3` | darker paper | lighter charcoal | inset, hover, stripes |
| `raised` | `#ffffff` white | `#322d25` | a secondary button lifted off a surface - Modify's **Save** beside the brand **Save & Replace** |
| `text` / `text-muted` / `text-faint` | ink shades | paper shades | body / secondary / captions |
| `border` / `border-strong` | | | hairline / emphasised rule |
| `brand` / `brand-hover` | `#7a4c9e` wisteria | `#c2a0e6` | the one accent |
| `on-brand` | white | charcoal | text on a brand fill |
| `brand-soft` | 8 % tint | 14 % tint | selected rows, active tab |
| `ink` / `ink-text` | dark in both themes | | the nav's ink row and its phone search sheet, the quotes and memes pages' tier labels |
| `danger` / `success` / `warning` / `info` | fixed hues | | state only, never decoration |

Geometry: Tailwind's `--radius-*` scale is capped at 6 px and `shadow-sm` /
`shadow-md` are zeroed, so every `rounded-xl shadow-sm` card in the code
renders flat. Elevation (`shadow-lg`+) is reserved for menus, popovers and
modals.

Sticky offsets: the nav height lives once as `--nav-h` in `index.css`
(3.5rem; 6rem + 1px on lg+ where the tab strip shows). Page headers that
pin below the nav use `top-[var(--nav-h)]`, never a hard-coded `top-16`
(`src/nav-offset.test.js` guards this).

Type: `font-display` Archivo Narrow (titles, large figures), `font-sans`
Noto Sans TC (body, CJK), `font-mono` IBM Plex Mono (labels, ids, dates,
counts). `h1` is display by default.

## Rules

1. **One accent.** `brand` is the only saturated colour on a page: active
   nav tab, primary button, rating stamp, focused ring, links on hover.
   Never use Tailwind palette colours (`blue-500`, `emerald-100`, …) for
   categories, statuses or decoration. `danger` marks destructive or
   critical state; `success`/`warning`/`info` may tint a toast, a
   pipeline status or the order page's state chips (rule 5), tinted
   with opacity (`bg-success/15`).
2. **Structure is mono, never capitals.** Labels, section titles,
   breadcrumbs, ids, dates and counts are set in `font-mono`, small
   (`Eyebrow`, `eyebrowCls`; a slip's title is `sectionTitleCls`). Values are
   in the body face. Titles are `font-display`. Text reads in the casing it
   is written in: no `uppercase` class, no `text-transform`, no English word
   typed in capitals for effect. Letter-spacing exists for capitals, so it
   goes with them: mono text keeps the face's own spacing, with no
   `tracking-wide`/`-wider`/`-widest` or `tracking-[0.1em]`-style class.
   Capitals that belong to the text itself stay as written - acronyms and
   codes such as TV, OP, ED, NG, MAL, TMDB, OST, ID, the `WIN`/`SPR` season
   codes and the P/M badges. Two sites are sanctioned exceptions: the
   **CG1618** brand mark in the nav (capitals as written, tracked), and the
   **account's role chip** (`SUPER`, `ADMIN`) on the nav strip and in the
   mobile drawer, which keeps `uppercase` and its tracking.
   `src/no-all-caps.test.js` fails on any other `uppercase` or wide
   tracking.
3. **Flat.** Surfaces are separated by hairlines, not shadows or tinted
   headers. A slip has a mono title on a dotted rule (`Slip`).
4. **No decorative icons.** Font Awesome icons stay only where they carry
   meaning on their own (an icon-only button, an external-link mark, a
   spinner). Section titles, nav links, labels and buttons with text do
   not get an icon.
5. **Colour never encodes a category.** Media type, airing status,
   expectation and the like are text (`Chip`, tone `ink`). The exceptions:
   - the rating stamp (brand);
   - a **Highest** expectation (brand, and only Highest - `expectationTone` in
     `lib/groupSort.js`, on the group cards, the franchise and series tables and
     the future-release cover overlay), so the most anticipated stand out of a
     library;
   - destructive states (`danger`);
   - two type-coloured chips, the scope chips on System Options, Aliases and
     External APIs and the nav search suggestion badge
     ([Type colours](design-system/colour-exceptions.md#type-colours));
   - the order page's status and importance chips, on `/order/:publicId` only
     ([why and which tone](design-system/colour-exceptions.md#the-order-pages-status-and-importance-chips)).

   In each the word stays written in the chip. A further colour-coded category
   needs its own argument, not these cited.
6. **Copy** is sentence case, plain verbs, no exclamation marks:
   "Edit", "Mark completed", "Saved". Empty states say what is
   missing and what to do, not a mood.
7. **Both themes.** Anything on a brand fill uses `text-on-brand`, never
   `text-white`. Nothing sits on a hard-coded grey (`src/theme-tokens.test.js`
   guards this); overlays on cover art may use `bg-black/60`.
8. **Every image is drawn by `LazyImage`**, the only file that draws a raw
   `<img>`, because native `loading="lazy"` lets a fast scroll fire every gated
   cover it passes. Anything at card size or smaller asks for the small version
   through `thumbUrl(url)`. `src/lazy-images.test.js` guards this; the detail is in
   [Drawing images](design-system/images.md#rule-8-every-image-is-drawn-by-lazyimage).
9. **Cropped images keep their focal point.** Every `object-cover` render of an
   owner's image applies its focus with `style={focusStyle(focus)}` from
   `lib/covers.js`, inside an `overflow-hidden` frame of its own. An image with no
   focus says `data-focus="none"`. `src/focus-images.test.js` guards both; the
   detail is in
   [Drawing images](design-system/images.md#rule-9-cropped-images-keep-their-focal-point).
10. **Entry forms follow the detail page.** Every media type's Add and Modify
    form is one shared body, with its sections in the order the detail page
    reads and the same title and icon on every type (`SectionHeader`). Names
    put CN top-left, then EN; the romanised name is labelled **Romaji**; each
    progress count sits beside its total; a lone field keeps the left half of
    its row; the flags are not in the body but in the marks section the
    page draws above it. A new field goes where the
    detail page shows it, in the body, so both pages gain it. The section list
    is in [Admin Pages](admin-pages/add.md#entry-form-layout), and
    `pages/add-tabs/FormLayout.test.jsx` guards it.
11. **One clear button per search field.** Chrome and Safari draw a native
    cross on every `<input type="search">`, desktop included. A search field
    that draws its own "Clear search" button (the entity libraries') adds the
    `search-own-clear` utility from `index.css`, which hides the native one;
    a search field without a button of its own (the image pickers') keeps
    the browser's. `src/search-own-clear.test.js` guards this.

## Primitives (`components/ui/primitives.jsx`)

- `Eyebrow` — mono caption; `as="h3"` when it titles a section. Its class
  string is exported as `eyebrowCls` for a caption that is not an `Eyebrow`
  element, and a slip's title class as `sectionTitleCls`.
- `Slip` — flat bordered section with title row (`title`, `actions`,
  `padded`).
- `RatingStamp` — outlined brand square with the rank letter; `size`
  `sm`/`md`, `tilt` on covers.
- `Chip` — mono tag on a faint fill with a hairline border. `tone` is `ink`
  (default) / `brand` / `danger` / `muted`. `hue` takes a type's colour classes
  from `typeHue` and replaces the tone, for the nav search badge rule 5 sanctions.
  `dashed` is the identity tag: a dashed outline with no fill and muted text,
  replacing the tone. A dashed line means "identity" across the app: the cast
  editor's identity rows, the cast slip's identity thumbnails, the library's
  identity cards.
- `ProgressRule` — 4 px brand rule, `value` 0–1.
- `Button` — `kind` `primary` / `outline` / `danger` / `ghost`, `size`
  `md`/`sm`, and `type`, which defaults to `button` rather than the
  browser's `submit`: Enter in a form's field clicks the form's first submit
  button, so an untyped action Button above a form's Save would run on every
  Enter. A Button that submits its form says `type="submit"`.

Shared detail-page pieces built on these:

- `InfoCard` - a slip of label/value fields. Every row of one card shares a column
  grid as wide as its widest row and fills it from the left, so a field lines up
  under the field above it.
- `ScoreBlock` - display figures on hairlines.
- `RelationsSection`, `MyTrackerCard`, `SourcesCard`.

Two of those flex rather than fork for a type that does not fit the shape:

- **`MyTrackerCard`** renders its progress stepper **only when the caller passes an
  `onEpChange`**. A game has no episode, issue or chapter to count off, so
  `Game.jsx` passes none and the card shows status, rating and the To Replay
  checkbox alone rather than an inert `0 / undefined` counter. The stepper is
  exported as `EpisodeStepper`, which `Hentai.jsx` puts in its own tracker slip.
- **`SourcesCard`** chooses its access heading by media type ("Where to Watch",
  "Where to Read", or **"Where to Play"** for a game), above a single "Where to
  Look Up" reference section that also renders the column-backed links, and, on a
  game or an h-game with `guide` rows, a "Guides and Notes" section after it
  ([SourcesCard](components/info.md#sourcescard)). Each row leads with the site's
  own icon, the one place a site's brand colours appear on the page. It sits on a
  white tile, because many favicons are dark-on-transparent and would vanish in
  dark mode. Other and Restricted rows have no icon, only the empty slot.

## Reordering a list

Every reorderable list in the app reorders the same way: by **drag**, with a
grip (`fa-grip-vertical`, `text-text-faint/60`, `cursor-grab`) at the left of
each row. There are no up/down chevron buttons anywhere. The grip is
`DragHandle` from `components/ui/Sortable.jsx` (see
[Sortable](components/shared.md#sortable)); a surface that is not one flat list - the
Resources tree, the order editor - draws its own grip with the same look,
the same `Reorder <name>` label and the same keys.

- **Only the grip picks a row up**, so the inputs inside the row stay usable,
  and a press has to travel 4 px before it is a drag, so a click does nothing.
  A row with no inputs of its own (the Fav 3x3 ranked list) is dragged by the
  whole row.
- **The keyboard path is the grip.** Focus it and ArrowUp / ArrowDown move the
  row one place; focus follows the row, so a held key keeps moving it.
- **The page scrolls under the wheel mid-drag.** That is why it is dnd-kit's
  pointer drag and not native HTML5 drag, which swallows the mouse wheel on
  Windows - see [decisions](../notes/decisions/2026-10-02-lists-reorder-by-dnd-kit.md), "Every list reorders by
  dnd-kit drag".
- **A move that saves immediately freezes the grips until it settles**, and
  shows the new order at once; a list held in a form draft (cast, units,
  copies, club members) saves with the form instead.

## Page anatomy

Detail page (`pages/detail/*.jsx`):

```
Anime  /  <title>                Report a problem  ← Eyebrow breadcrumb; the report link for self.requests (provisional)
[ Edit  Autofill & update ....... Mark airing  Mark completed ]   ← dashed strip, admin only
┌─────────┐  <Title in display face>                   ← nothing above it
│  cover  │  subtitle (muted)
│   [A]   │
│─────────│  ───────────────────────────────
│ progress│  Franchise <link>   Series <link>
└─────────┘  8.35 │ #274 │ 85 │ #74 │ #364   ← ScoreBlock
 Sources           My tracker (Slip)                          Contents        ← xl+ only, sticky,
 Relations         Naming / Information / Production (InfoCard)  My tracker     right of the page
                   Notes                                          Naming …
```

The contents column (`DetailContents`) goes on the right because the left column is
already the cover, the sources and the relations. It is drawn on `xl:` and up only,
where the page container widens so the cover column is not squeezed; below `xl` a
line of chips at the top of the page (`ContentsBar`) stands in for it. Both mark the
current row in `brand`. How they scroll, pin and choose their rows is in
[In-page table of contents](components/table-of-contents.md).

### Detail page columns

`components/layout/DetailColumns.jsx` lays out every detail page. Below `lg`
(1024px: a phone, or a narrow window on a PC) the two columns become one:

```
<Title, subtitle, lineage, scores>
┌───────┐  the card beside the cover
│ cover │  media: Sources · group: Personal Status
└───────┘  entity: My rating, Naming, Profile
the rest of the left column (Related Entries; an entity's Links)
the right column
```

The cover is two fifths of the width on a phone and 13rem from `sm`. The side
card may run longer than the cover.

No media detail page draws an eyebrow line above the title: the type,
status and dates such a line would repeat are on the Information card, and
the breadcrumb names the type. The title is the first thing in the header.

A detail page's cover carries **no spine strip** - neither the type, which the
breadcrumb already names, nor the
entry's id. That holds
for every detail page: the twelve media types, the collection, franchise and
series hubs (`HeroCover`), and the person, studio, publisher, character and
identity pages.

Cards (`components/cards/*.jsx`): the cover across the card's full width,
with no spine - a grid card does not name its type, which the page or tab
it sits on already says; the rating stamp top-right; title in display
face below; one mono line for date or year and count; no hover zoom, the
border darkens on hover.

Library and list pages: the filter bar is a flat strip on the canvas;
tables use hairline rows with mono headers. Every library draws the one
`LibraryToolbar` row - a search field taking the remaining width, then the
sort, the Filters button and the grid / table toggle where the library has
them - and every table is the one `LibraryTable`.

Sorting: **every sortable list uses the one `SortControl`**
(`components/layout/SortControl.jsx`) - a mono "Sort" caption outside the
select, the options in plain words ("Title", not "Sort: Title"), and a
direction button beside it that reverses the chosen sort and shows, by its
icon and title, whether the list now runs ascending or descending.

Filters: **every filter set has a "Clear all"** that resets the whole set
at once — the one `ClearAllButton` (`components/ui/primitives.jsx`), a mono
caption drawn only while something in the set is on. `FilterPanel` draws it
itself; a hand-built strip (the group libraries, the hub tabs) places it at
the strip's end.

A yes / no question about a list (Completed, 小說) is the tri-state
`TriStateFilter` (`components/hub/TriStateFilter.jsx`): a labelled All / Yes /
No segmented control at pill size, `aria-pressed` on each option, All by
default.

Dropdowns: every list that opens under an input is the one `SuggestList`
(`components/forms/SuggestList.jsx`) — a `surface` panel on a hairline
`border`, `rounded-md`, `shadow-lg` (a popover, so it may be elevated), options
in the body face at `text-sm`, the highlighted one `bg-brand-soft text-brand`.
A dropdown never draws its own panel; see
[frontend/components/config-and-filters.md](components/config-and-filters.md#dropdown-lists) for its behaviour.

## Changing it

- New colour → add a token to `index.css` in both palettes, never a raw hex
  in a component. Three palettes in practice: `:root`, `[data-theme="dark"]`
  and the `prefers-color-scheme` block that covers a no-JS first paint —
  a token missing from the third renders as nothing in that one case.
- New surface pattern → add a primitive here before using it twice.
- Check both themes on :5173 before calling it done.
