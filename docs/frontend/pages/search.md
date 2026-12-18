# Search — `/search`

Last verified: 2026-12-16

Behaviour: [P4](../../business-logic/P4-reading-pages.md#search-page-what-it-finds-in-what-order).

File `pages/public/Search.jsx`. It reads `?q`, `?scope` (default `all`) and
`?tab`, and asks `/api/search/` with `characters=true`, which is what adds the
`character` bucket for a viewer holding `view.character`; this page is the only
caller that sends it.

The server leaves out the bucket of every type the viewer cannot see
([api/search.md](../../api/search.md#search--apisearch)), and an absent bucket
draws no section, no count and no tab. The scope chip above the results names a
scope only when the viewer can search it (`canSearchScope`), so a hand-typed
`?scope=` for a type the viewer cannot see names nothing. An empty query shows
a "No search term yet" card.

**Layout**: a sticky header (the "Search results" eyebrow over “q”), the scope
pill, a count line ("n collections · n anime · …", non-empty buckets only), and
under it a tab bar like the hub pages', with a count on each tab. Every section
is one row of the module's `SECTIONS` list, which the count line, the tabs, the
sections and the contents are all built from.

- **Media** — in order, only when the scope allows and the bucket is
  non-empty: **Collections**, **Seasonal** (pill buttons), **Franchises**
  (labelled "{franchise_type} Franchise"), **Series**, **Anime** (sub-grouped
  TV / ONA, Movies, Other by `airing_type`), **Anime Movies**, **Movies**,
  **TV Shows**, **Cartoons**, **Manga**, **Book**, **Comic**, **Game**,
  **H-Comic**, **H-Game**, **Hentai**. A media entry is its library's
  `MediaCard` on its library's grid, gated types included.
- **People & companies** — **People**, **Studios** and **Publishers**, as the
  libraries' cards.
- **Characters** — the character library's cards, so each matched character is
  followed by a dashed card for each of its other identities, linking to
  `/identity/:id`. The search matches characters' names; the count line, the
  tab and the section count characters, not cards. Characters are searched at
  scope `all` only, so any narrower scope leaves that tab out.

**Tabs.** A tab with no results is not drawn, as on the hub pages, and nothing
is drawn when every tab is empty. The active tab is `?tab=` (`media`, `people`,
`characters`) when that tab has results, and otherwise the first tab that does,
so a scope naming one staff type opens on People & companies. Choosing a tab
writes `?tab=` and keeps `q` and `scope`.

**Contents.** The active tab's sections are listed on the right at `xl`, as on
the detail pages, and below `xl` as chips inside the sticky header.

**Links.** An entity card without its kind's `view.*` key renders as plain text
(`useEntityHref`); the tier cards, which no key gates, always open their page.
