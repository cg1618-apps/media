# In-page table of contents

Last verified: 2026-12-16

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
