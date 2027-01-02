# In-page table of contents

Last verified: 2027-01-02

## The pieces

| Piece | What it does |
|---|---|
| `TableOfContents` (`components/layout/TableOfContents.jsx`) | Draws every sticky contents column. Takes `items` (`{ id, label, level }`; level 2 is a smaller sub-row), `activeId` and `offsetFor(id)`, and scrolls the clicked anchor to just below whatever covers it (`scrollToAnchor`) |
| `ContentsBar` (`components/layout/ContentsBar.jsx`) | The same rows as chips, below `xl` - see [the contents bar](#the-contents-bar-below-xl) |
| `useScrollSpy(ids, { offsetFor, enabled })` (`hooks/useScrollSpy.js`) | Which row is current: the last anchor whose top has passed `offsetFor(id)` plus 16 px. `offsetFor` defaults to the nav's height (`navOffset`) |
| `DetailContents` (`components/layout/DetailContents.jsx`) | A detail page's contents, read from the page itself; replaces the page's outer container |
| `TocSection id label` | Marks a section as a row (`data-toc`) |
| `useTocAnchors(ref)` (`hooks/useTocAnchors.js`) | Every `data-toc` element under `ref`, in document order, re-read whenever the tree changes, which is how the note cards join once the registry loads |

## Where the rows come from

| Page | Its rows | Offset |
|---|---|---|
| The twelve media-type detail pages | Read from the page by `DetailContents`: each `TocSection` in the main column, and each top-level note card | the nav, plus the bar below `xl` |
| Dashboard | Written down (`TOC_ITEMS` in `pages/public/Index.jsx`, filtered by `visibleTocItems`), since it has sub-rows and knows exactly which divisions it draws | its own, because its anchors sit under sticky division headers and the filter bar |
| Search | The active tab's non-empty sections, from its `SECTIONS` list, each a `TocSection` with id `search-<bucket>` | the nav plus its own sticky header |
| Plan | `planTocItems` in `pages/public/Plan.jsx`: Do next, To redo and Future releases, then a level-2 row per year group of the future releases, from the same `usePlanFuture` the section draws | the nav plus its bar |
| Statistics | `statsTocItems` in `pages/statistics/sections.js`: one row per block, and under Favourite Media a level-2 row per favourite grid, a gated grid's only for a session that can see its type. A viewer without a list has no contents | the nav plus its bar |

On a detail page:

- **The contents list exactly what this viewer was shown.** A `TocSection` whose
  content rendered nothing is left empty, collapses and is not listed: no "My
  tracker" without `self.list`, no "Cast" with nobody cast, no "Watch orders" for an
  entry in no followed order.
- **A `TocSection`'s `label` is its own**, not the card's title: the game and h-game
  pages list their 進度/待辦 Progress and Todo slip as "進度/待辦" and their 分歧
  Choices card as "分歧".
- **Not listed**: the header (title, scores) and the left column (cover, sources,
  relations), which sit beside the top of the page anyway.

**Notes** list at card level only. `NotesBlocks` wraps the Notes card (`#notes`), each
group card (`#notes-<group key>`) and each standalone section
(`#notes-<section key>`) in a `TocSection`.

- The row shows only the Chinese part of the label, "攻略" for "攻略 Guides"
  (`chineseLabel`, `lib/noteLabels.js`); a label with no Chinese, such as "Notes", or
  none after it, is listed whole. The card itself keeps the whole label.
- A group's own sections (Beginner, Controls) sit inside its card and are never rows.
- The hubs render `NotesBlocks` too and carry the same anchors, unread.

## The column

On the right, `xl:` only, sticky under the nav. The page container widens there by
about the column's width, so the cover column keeps close to its usual size.

It is capped to the space under the nav and scrolls inside itself, so a list longer
than the screen (a game's detail page with all its note cards) stays reachable from
anywhere on the page. When the current row changes, the column scrolls itself, never
the page, to keep that row in view.

## The contents bar below `xl`

One line of chips at the top of the page, styled as the dashboard's filter chips,
`brand` on the current one. It scrolls sideways inside itself when the chips do not
fit, and keeps the current chip in view without moving the page.

On a detail page the bar is two lines below `lg`: the page's own sections, then the
note cards from **Notes** on (`startsSecondRow`). Each line scrolls on its own. From
`lg` to `xl` the two run on as one line, and with no note cards there is only one.

Only level 1 rows become chips: the dashboard's level 2 rows repeat "Active" and
"Paused" under every division. While the reader is in a sub-row, its main row is the
current chip.

| Page | Pinned? |
|---|---|
| Detail pages, Plan, Statistics | Pinned under the nav. It then covers the top of the page as the nav does, so the page's offset is the nav's height plus the bar's (`contentsBarHeight()`, 0 on `xl:`) |
| Search | Inside the page's own sticky header, which pins it |
| Dashboard | Not pinned: the division headers and the filter bar already pin under the nav, and a third sticky strip would stack on them |
