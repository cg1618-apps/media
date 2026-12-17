# Collection, franchise and series libraries

Last verified: 2026-12-16

## CollectionLibrary — `/library/collection`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#group-libraries-collection-franchise-series).

File `pages/library/CollectionLibrary.jsx`. It loads the collections, the
franchises and the entry list of every type the viewer may see, the entries
purely to resolve a cover per collection from a member franchise's media
entries.

Search over the five collection names; sort `title | my_rating (default) |
expectation`. The last two are the viewer's own, so without `self.list` only
`title` is offered and the list sorts by title. The toolbar is search and sort
only: no filter panel, no table view, no admin controls.

Renders `CollectionCard` with the expectation chip above the member count; the
card's rating stamp and expectation chip are drawn only with `self.list`. The
chip is in the brand tone on a Highest expectation and the neutral ink tone on
any other (`expectationTone` in `lib/groupSort.js`), as on every card and
table that shows an expectation.

## FranchiseLibrary — `/library/franchise`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#group-libraries-collection-franchise-series).

File `pages/library/FranchiseLibrary.jsx`. It loads the franchises, the
collections and **every** entry list the session may see (the `ENTRY_SOURCES`
table, `lib/entrySources.js`), the gated ones only for a session that can see the type. The full set
is a requirement, not a preference: `getFranchiseCover()` falls back to the
placeholder silently for any entry type the caller leaves out, and the table's
Entries column counts whatever `ENTRY_SOURCES` lists, so a gap there
undercounts it.

Filters - chips within a group OR, the groups AND, and "Clear all" empties
every group:

- **Type**: Anime, Manga, Book, Anime Movie, Movie, TV, Cartoon, Comic, Game,
  H-Comic, H-Game, Hentai (each gated chip drawn only for a session that can
  see the type), Other. Each chip is one of the franchise's own
  `franchise_type` values; Other is a franchise with none of them.
- **Relation**: Has relation / No relation, off `has_relations`, which counts
  only related franchises the viewer may see.
- **Progress**, only for a holder of `self.list`, because it reads the
  viewer's own statuses. **Any completed** — some belonging entry's status is
  in `COMPLETED_STATUSES` (Completed (解說) included). **Any started** — some
  belonging entry has a status that is none of the not-started ones (Might …,
  Plan to …, Watch When Airs, Watch/Play When Released) and none of the Won't
  ones, so Paused, Dropped and Temp Dropped count as started.

Sort `title (default) | my_rating | expectation`, shared by both views, the
last two only for a holder of `self.list`. Each key falls through to the next
on a tie (`compareGroups` in `lib/groupSort.js`): expectation, then my rating,
then title; my rating, then expectation, then title. A tier carries no public
score, so the media libraries' public-score tie-break has no counterpart here.

Grid renders `FranchiseCard`. The table's columns are Franchise (a link, plain
text when the row carries no `public_id`), Collection (`md`), Type (`lg`),
Entries, Expectation (`lg`, a Highest expectation in the brand tone), My. The
last two are dropped for a viewer without `self.list`, as are the card's rating
stamp and expectation chip. The breakpoint in brackets is where that column
collapses, so Franchise, Entries and My are what survives at phone width; a
wider table scrolls inside itself rather than widening the page. Clicking a
row opens the franchise.

## SeriesLibrary — `/library/series`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#group-libraries-collection-franchise-series).

File `pages/library/SeriesLibrary.jsx`, the franchise library one tier down:
the same sort, the same Relation filter (counting related series), the same
"Clear all". It loads the series, the franchises (for the parent's name) and
every entry list a series can hold that the session may see. Anime movies have
no `series_id`, so they are not fetched.

Search runs over all five name fields. A series carries no type, so the first
filter group ("Holds") lists the media types the session can see — Anime,
Manga, Book, Movie, TV, Cartoon, Comic, Game, the gated types, then Other,
which is a series holding none of the visible types — and a series passes
when its entries include any chosen one.

Grid renders `SeriesCard`. Table: Series, Franchise (`md`), Types (`lg`, the
media types its entries are), Entries, Expectation (`lg`), My, the last two
only with `self.list`. Clicking a row opens the series.
