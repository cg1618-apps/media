# Collection, franchise and series libraries

Last verified: 2026-12-16

## CollectionLibrary — `/library/collection`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#group-libraries-collection-franchise-series).

File `pages/library/CollectionLibrary.jsx`. Raw `fetch` in one `Promise.all`,
once `/api/auth/me` has answered: `/api/collection/`, `/api/franchise/` and
the entry list of every type the viewer may see (`visibleEntrySources` in
`lib/entrySources.js`, in type order, the gated three only for a session that
can see them), each `?limit=2000`, purely to resolve a cover per collection:
from a member franchise's media entries of every type the viewer may see
(`getCollectionCover`). Search over the five
collection names; sort `title | my_rating (default) | expectation` for a
viewer holding `self.list`, the viewer's own values, through `compareGroups`
as the franchise library sorts (`groupSortOptions` in `lib/groupSort.js`
names the three for every group list). Without it the
viewer has neither, so only `title` is offered and the list sorts by title
whatever was chosen. The toolbar is search and sort only: no filter panel,
no table view, no admin controls.
Renders `CollectionCard` with member count, the expectation chip above the
count (`GroupCard`'s `expectationFirst`, which only the collection card
sets); the card's rating stamp and expectation chip are drawn only with
`self.list`. The chip is in the brand
tone on a Highest expectation and the neutral ink tone on any other
(`expectationTone` in `lib/groupSort.js`), as on every card and table that
shows an expectation.

## FranchiseLibrary — `/library/franchise`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#group-libraries-collection-franchise-series).

File `pages/library/FranchiseLibrary.jsx`. Raw `fetch` of `/api/franchise/`,
`/api/collection/` and **every** entry list the session may see, each
`?limit=2000`, driven by the `ENTRY_SOURCES` table at the top of the file
rather than by positional bindings - the gated `h-comic`, `h-game` and
`hentai` lists each only for a session that can see its type, which is why the load waits
for `/api/auth/me`. The
full set is a requirement, not a preference:
`getFranchiseCover()` falls back to the placeholder silently for any entry
type the caller leaves out, and the table's Entries column counts whatever
`ENTRY_SOURCES` lists, so a gap there undercounts it.

Filter panel "Type": Anime, Manga, Book, Anime Movie, Movie, TV, Cartoon,
Comic, Game, H-Comic, H-Game, Hentai (each gated chip drawn only for a session that can see the type), Other
(each chip is one of the franchise's own `franchise_type` values; Other is a
franchise with none of them). A second group, "Relation" - Has relation / No relation - reads
`has_relations`, which counts only related franchises the viewer may see. A
third, "Progress", is drawn only for a holder of `self.list`, because it
reads the viewer's own statuses off the entry lists the page already loads:
**Any completed** — some belonging entry's status is in `COMPLETED_STATUSES`
(Completed (解說) included); **Any started** — some belonging entry has a
status that is none of the not-started ones (Might …, Plan to …, Watch When
Airs, Watch/Play When Released) and none of the Won't ones, so Paused,
Dropped and Temp Dropped count as started. Chips within a group OR; the
groups AND. "Clear all" (`ClearAllButton`) empties every group. Sort
`title (default) | my_rating | expectation`, shared by both views, through
`compareGroups` in `lib/groupSort.js`: each key falls through to the next on a
tie - expectation, then my rating, then title; my rating, then expectation,
then title. A tier carries no public score, so the media libraries'
public-score tie-break has no counterpart here. The last two are the viewer's
own, offered only to a holder of `self.list`, and without
it the list sorts by title.

Grid renders `FranchiseCard`. Table view renders the file's `TABLE_COLUMNS`
through `LibraryTable` (`components/layout/LibraryTable.jsx`), the table every
library's list view is: Franchise (a `Link` built by `entityPath`, plain
text when the row carries no `public_id`), Collection (`md`), Type (`lg`),
Entries, Expectation (`lg`, a Highest expectation in the brand tone), My.
Expectation and My carry `personal: true` and are dropped for a viewer without `self.list`, as are the card's
rating stamp and expectation chip. The breakpoint in brackets is where that
column collapses, so Franchise, Entries and My are what survives at phone
width; the wrapper is `overflow-auto`, so a wider table scrolls inside itself
rather than widening the page. Clicking a row navigates to the franchise.

## SeriesLibrary — `/library/series`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#group-libraries-collection-franchise-series).

File `pages/library/SeriesLibrary.jsx`, laid out as `FranchiseLibrary` is, one
tier down. Raw `fetch` of `/api/series/`, `/api/franchise/` (for the parent's
name) and every entry list a series can hold that the session may see, each
`?limit=2000`, from its own `ENTRY_SOURCES` table: anime, manga, book, comic,
movie, TV show, cartoon, game, and the gated h-comic, h-game and hentai only
for a session that can see the type. `anime_movies` has no `series_id`, so it
is not fetched. The full set feeds `getSeriesCover()` and the Entries count,
as in `FranchiseLibrary`.

Search runs over all five name fields. A series carries no type, so the
filter panel ("Holds") lists the media types the session can see — Anime,
Manga, Book, Movie, TV, Cartoon, Comic, Game, the gated types, then Other,
which is a series holding none of the visible types — and a series passes
when its entries include any chosen one. A second group, "Relation" - Has
relation / No relation - is the franchise library's, reading the series'
`has_relations`, which counts only related series the viewer may see; the two
groups combine as both. "Clear all" empties every group. Sort is the franchise
library's: `title (default) | my_rating | expectation` through
`compareGroups`, the last two only for a holder of `self.list`.

Grid renders `SeriesCard`. Table view: Series (a `Link` built by
`entityPath`), Franchise (`md`), Types (`lg`, the media types its entries
are), Entries, Expectation (`lg`), My; Expectation and My carry `personal:
true`. Clicking a row navigates to the series.
