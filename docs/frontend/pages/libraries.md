# Media libraries

Last verified: 2026-12-16

## The library toolbar — every library

Behaviour: [P4](../../business-logic/P4-reading-pages.md#library-pages-search-sort-filters).

Every library draws the same toolbar row, `components/layout/LibraryToolbar.jsx`:
the twelve media libraries (through `LibraryLayout`), the three group
libraries and the four entity libraries. Left to right:

- **Search** — a search field (`type="search"`, its own Clear search cross)
  that takes all the width the other controls leave (`flex-1`).
- **Sort** — `SortControl` (`components/layout/SortControl.jsx`): a mono
  "Sort" caption outside the select, the select's options in plain words
  ("Title", "My Rating", "Credits" - never "Sort: Title"), and a direction
  button.
- **Filters** — the `FilterToggleButton` with the active-chip count, on a
  library that has filters. The collection library has none, so it has no
  button.
- **Grid / table** — the view toggle (`ViewToggle`), on a library with both
  views: every one but the collection library.
- A media library adds its result count at the end; the group and entity
  libraries keep their title and count above the row.

**The direction button reverses the chosen sort.** Each sort keeps its
natural direction - a title A to Z, a rating best first, a library's release
date newest first, a count most first - and the button runs it backwards,
tie-breaks included (`directed` in `lib/sortDirection.js`). Its icon and title
say which way the list runs now: Ascending or Descending, off the option's
`descending` flag (a media sortDef says the opposite, `ascending: true`, on
its title sort). The direction is held beside the sort (`hooks/useSortState.js`
on the libraries, the tab's view on a hub), and choosing a different sort
starts it in its own natural direction again. Nothing about it is persisted,
any more than the sort is.

## Library — `/library/:type`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#library-pages-search-sort-filters), [P4](../../business-logic/P4-reading-pages.md#library-pages-status-button-and-plan-flag-column).

Files `pages/library/Library.jsx`, `pages/library/configs/index.js` +
`configs/{anime,animeMovie,movie,tvShow,cartoon,manga,book,comic,game,hComic,hGame,hentai}.jsx`,
`components/layout/LibraryLayout.jsx`, `components/layout/libraryColumns.jsx`,
`hooks/useLibraryState.js`.

One page, one config per type. The type is the route's `:type`, or the
`type` prop of the three routes that name it - `/library/h-comic`,
`/library/h-game` and `/library/hentai`, declared separately so their gates
run first. The h-comic
config filters by region,
reading status, serialization status, originality, animation status and
usefulness, and its Progress column reads in the region's unit (pages on JP,
chapters on KR). The h-game config is Game's without playtime or Metacritic:
it filters by type, play status, play style, language, platform (an entry
matches when its list holds a chosen value), ownership, release status and
usefulness, and its columns add style, language and achievements. The
hentai config filters by watch status, airing status, source material,
originality and usefulness, sorts by title, release date and my rating, and
its columns are franchise, title, source, airing status, cartoon's EP column
(`ep_fin / ep_total`), usefulness, my rating, the watch button and the
watch-next / to-rewatch flags; its library card counts episodes as a
cartoon's does (`MediaCard`'s `ProgressDisplay`). All three also sort by usefulness
(`usefulnessSort`), in the vocabulary's order - 非常實用, 實用, 特定情況實用,
不實用 - with an unset value last; no other library offers it. `Library.jsx` looks up `LIBRARY_CONFIGS[type]`,
runs `useMediaList(type, LIST_OPTIONS)`, `useMediaList("franchise")` and
(when `config.usesSeries`) `useMediaList("series")`, and hands everything to
`LibraryLayout`. `useLibraryState` holds search text, sort, grid/table view,
the filter panel toggle and the filter values — **none of it is persisted**;
navigating away resets the page. Filtering is entirely client-side over the
≤2000 rows: search (`config.buildSearchString`, normalised by `cleanString`)
→ active `filterDefs` (`match(item, value, franchiseDict, seriesDict)`) →
`sortDefs[currentSort].compare`. The filter half is shared with the random
picker: `hooks/useFilterState.js` holds the chip and toggle values,
`lib/libraryFilters.js` applies them (`applyFilterDefs`), and
`components/layout/FilterPanel.jsx` draws them. A set-type def may carry
`optionLabel(value)` when its chip text should differ from the stored value,
and a `set` def may carry a **parent chip**, `parent: { label, children }` —
see `components.md`, "FilterPanel". The entity libraries — studio,
publisher, person and character — use the same machinery.

A sort may also name the figure a **grid card** shows in its score slot,
through `cardScoreField` on the sortDef: `LibraryLayout` reads it off the
active sort and passes it to `MediaCard` as `scoreField`, so an anime, anime
movie, manga or book library sorted by either AniList figure shows the
AniList score on every card instead of the MAL one. Both AniList sorts point
at `anilist_rating` — a card has one score slot, and a popularity rank is
not the number worth reading in it. A sort that names nothing leaves the card
on its default, which is what the eight types with no AniList figure do.

Filter types: `set` (static `options`), `set-dynamic` (options derived from
the data), `set-grouped` (group labels mapped through `WATCHING_STATUS_GROUP`
/ `READING_STATUS_GROUP`), `boolean` (checkbox; no library config has one,
the machinery stays for the FilterDef shape). A set-type def may carry
`optionHint(value)`, the chip's hover title, and any def `advanced: true`,
which puts it in the collapsed advanced section. Top bar: the shared
`LibraryToolbar` every library draws (see "The library toolbar" below), here
with the Filters button, the grid/table toggle and the result count. Table
rows link to `${config.navPath}/${id}`; table cells receive
`{ franchiseDict, seriesDict, canTrack, handleStatusToggle }`, and
`handleStatusToggle` goes through `useStatusToggle(type)` with toasts
("Added to Watch/Read Next", "Marked for rewatch/reread", "Status → X"); the
hook writes a status to `/api/me/list` and a plan flag to
`/api/me/plan-flags`.

**The status button off Completed resets progress.** The card's and the
table's status button (`+`, `…`, `~`, `✓`, `✕`) writes what
`statusToggleFields` (`lib/status.js`) returns: the new status, and - when it
moves a row from `Completed` or `Completed (解說)` to anything else - every
finished count of the type set to `0` (`FINISHED_COUNT_FIELDS`: `ep_fin`;
manga `vol_fin`, `vol_fin_page`, `ch_fin`; book `vol_fin`, `arc_fin`,
`ch_fin`, `ch_fin_in_arc`; comic `issue_fin`; h-comic `page_fin`, `ch_fin`).
Films and games have no count. A status picked from a select, the tracker or
the Modify form leaves the counts as they are.

**The viewer's own** in tables (`canTrack = has("self.list")`): the
watch/read/play status button advances the status on click
(`watchButtonColumn` / `readButtonColumn` / `playButtonColumn`), and the
plan-flag checkboxes (`planFlagColumn`) work.

**A viewer without a list is shown the catalogue parts only.** Every filter
def, sort def and table column whose value is the viewer's own carries
`personal: true`, and `LibraryLayout` drops all of them when
`useViewScope().ownData` (`self.list`) is false, before `useLibraryState`,
the filter panel, the sort select or the table read the config
(`libraryConfigFor` in `lib/libraryScope.js`). So guest and shared see no
status filter, no My Rating or Usefulness sort, and no status, my, progress,
usefulness or plan-flag column at all - not empty ones - while super and user
see every def, the personal ones holding their own values. A default sort
that names a dropped sort falls back to the first remaining one, and the body
is keyed on the scope, so a sort or filter chosen before the viewer's
permissions changed is not carried across. Grid cards are `MediaCard`, which
draws no status button or chip without `ownData` on its own.

The flag decides by the value, not the name: personal means a field in the
server's `LIST_FIELDS` (`app/services/domain/user_list.py`) or a per-user
table - status and its status-group filter, my rating, usefulness, every
`fin / total` progress column, the plan flags, and `ownership`, which is
derived from the viewer's own `game_copy` rows. Airing, serialization and
release status, the external ratings, game `hours_played` and h-game
achievements are catalogue columns on the entry's row and are shown to every
viewer. In the table below the personal defs are marked *(p)*.

| Type | Series? | Filters (key: type) | Sorts | Table columns |
|---|---|---|---|---|
| anime | yes | airingType: set (TV/Movie/ONA/OVA/OAD/Special) · airingStatus: set (Not Yet Aired/Airing/Finished Airing/Canceled) · watchingStatus *(p)* | title (franchise→series→entry), release_date (jp→tw), my_rating *(p)*, mal_rating, anilist_rating, anilist_popularity_rank, runtime_min ("Runtime", longest first, last) | franchise, title, type, season, status, ep (`cum_ep_fin/cum_ep_total`) *(p)*, my *(p)*, mal, studio, baha, watch *(p)*, watch_next *(p)*, to_rewatch *(p)* |
| anime-movie | no | releaseStatus: set (`FILM_RELEASE_STATUSES`) · releaseType: set (`ANIME_MOVIE_RELEASE_TYPES`: Cinema/ONA/Other; the column is never empty, so no Not set chip) · watchingStatus *(p)* | title (en→roman→alt→cn→jp), release_date (jp→tw), my_rating *(p)*, mal_rating, anilist_rating, anilist_popularity_rank, length_min ("Runtime", longest first, last) | franchise, title, status, my *(p)*, mal, studio, director, baha, watch *(p)*, watch_next *(p)*, to_rewatch *(p)* |
| movie | no | airingStatus "Release Status" · movieType (Reality/Animation) · watchingStatus *(p)* | title, release_date (year of `release_date_usa` only), my_rating *(p)*, imdb_rating | franchise, title, status, my *(p)*, imdb, director, release, watch *(p)*, watch_next *(p)*, to_rewatch *(p)* |
| tv-show | no | airingStatus: set (Not Yet Aired/Airing/Finished Airing/Canceled) · watchingStatus *(p)* · airingType: set (TV/Special) and region: set-dynamic on one line, Airing Type at the left | title, release_date, my_rating *(p)*, imdb_rating, imdb_series_rating | franchise, title, season, status, ep *(p)*, my *(p)*, imdb, imdb_show, watch *(p)*, watch_next *(p)*, to_rewatch *(p)* |
| cartoon | yes | airingStatus: set (as anime) · airingType: set (TV/Movie/Special) · watchingStatus *(p)* · officialSource: set-dynamic | title, release_date, my_rating *(p)*, imdb_rating, imdb_series_rating | franchise, title_cn, title_en, type, season, airing, ep *(p)*, source, my *(p)*, imdb, imdb_show, watch *(p)*, watch_next *(p)*, to_rewatch *(p)* |
| manga | yes | serializationStatus (BOOK_SERIALIZATION_STATUSES order) · readingStatus: set-grouped *(p)* · region (MANGA_REGIONS order: 日漫 韓漫 國漫 台漫 其他) | title, release_date, end_date, my_rating *(p)*, mal_rating, anilist_rating, anilist_popularity_rank | franchise, title_cn, title_en, status, ch *(p)*, vol *(p)*, my *(p)*, mal, read *(p)*, read_next *(p)*, to_reread *(p)* |
| book | yes | serializationStatus (BOOK_SERIALIZATION_STATUSES order) · readingStatus *(p)* · type (BOOK_TYPES order: 小說 輕小說 網路小說 短篇集 指南/設定集 其他) · region (BOOK_REGIONS order: 歐美 日本 中國 韓國 台灣) | title, release_date (jp→tw), end_date, my_rating *(p)*, mal_rating, anilist_rating, anilist_popularity_rank | franchise, title_cn, title_en, status, progress (`getBookProgress`) *(p)*, my *(p)*, mal, read *(p)*, read_next *(p)*, to_reread *(p)* |
| comic | yes | comicType: set-dynamic · readingStatus *(p)* (Era and Event are advanced filters, below) | title (EN-first), release_date, my_rating *(p)* | franchise, title_en, title_cn, volume_label, comic_type, era, progress (`issue_fin / issue_total ISS`) *(p)*, my *(p)*, read *(p)*, to_reread *(p)* |
| game | yes | gameType (`GAME_TYPES` order: Base Game, DLC, Expansion, Bundle) and releaseStatus (`GAME_RELEASE_STATUSES` order: Unreleased, Early Access, Released, Ongoing, Discontinued, Cancelled) on one line · playingStatus: set-grouped (Might Play / Planned / Playing / Stopped / Completed / Dropped via `PLAYING_STATUS_GROUP`, a hint per chip and the circled ?) *(p)* · gameMode and combatMode (`game_mode`, `combat_mode`) on one line · gamePlatform (`game_platform`; the main platforms first in their fixed order PC, PlayStation, Xbox, Nintendo, Mobile, Browser, then the specific ones by how many games carry each - `mainPlatformsFirst`) | title (EN-first, `getSortName`), release_date, my_rating *(p)*, metacritic_score ("Metacritic"), metacritic_user_score ("Metacritic User"), hours_played ("Playtime"), price_original_us ("US Price") - each number highest first, a missing one last | franchise, title_cn, title_en, game_type, hours_played (`32.5 h`), my *(p)*, play (`playButtonColumn`) *(p)*, to_replay *(p)* |

Every library's filters end in an **advanced section** — tag filters, drawn
by `FilterPanel` behind a collapsed **Advanced filters** toggle (see
`components.md`, "FilterPanel"). They are catalogue filters, built by
`tagFilter` in `lib/libraryFilterDefs.js`: `set-dynamic` over a `", "`-joined
tag link field, chips the values the library holds - most-carried first
(`valuesByAppearance`: a value counts once per entry that carries it, a tie
in name order), so the commonest genre or label of that type leads - an
entry matching when it carries any chosen value. Exclusive Source comes first where a type has
it, after anime's Remake and game's Main / Remake:

| Type | Advanced filters (response attribute) |
|---|---|
| anime, anime-movie | Remake (anime only: Not remake, Remake over `is_remake`) · Exclusive Source (`exclusive_source`) · Runtime (a range in minutes: `runtime_min` per episode on an anime, `length_min` on an anime movie) · My Rating *(p)* · Genre Main (`genre_main`) · Genre Sub (`genre_sub`) · Label (`label`) |
| movie | Exclusive Source (`original_source`, the field a movie labels Exclusive Source) · My Rating *(p)* · Genre Main · Genre Sub · Label |
| tv-show | Original Source (`source_official`, its sheet header) · My Rating *(p)* · Genre Main · Genre Sub · Label |
| manga, book | Publisher TW (`publisher_tw`) · My Rating *(p)* · Genre Main · Genre Sub · Label |
| cartoon | My Rating *(p)* · Genre Main · Genre Sub · Label |
| comic | My Rating *(p)* · Genre Main · Genre Sub · Label · Era (`era`) · Event (`events`, multi-value) - the one library whose genres are not last |
| game | Main / Remake (`is_main`, `GAME_IS_MAIN` order) · Ownership *(p)* (flagged `inPicker`, so the random picker still offers it) · HLTB Main + Extra (a range in hours, `hltb_main_extra`) · My Rating *(p)* · Genre (`game_genre`) · Theme (`game_theme`) · Label (`label`) |
| h-game | My Rating *(p)* · Genre (`h_game_genre`) · Theme (`h_game_theme`) - h-game's own gated vocabularies, under the same filter keys as game's (`hGameGenreFilters`) · Genre Plot (`h_genre_plot`) · Genre Appearance (`h_genre_appearance`) · Genre Relation (`h_genre_relation`) |
| h-comic, hentai | My Rating *(p)* · Genre Plot · Genre Appearance · Genre Relation |

**My Rating** *(p)* sits in every one of the twelve advanced sections,
directly above the first genre filter (Genre Main, a game's Genre, a gated
type's Genre Plot): `myRatingFilter({ advanced: true })` in
`lib/libraryFilterDefs.js`, a chip per rating (S A+ A B C D E F) then
**Unrated** for a row with none. It and a game's Ownership are the two
personal advanced filters; the random picker keeps its own rating filter and
does not take this one.

TV Show's and Cartoon's `original_source` is an Original Source, not an
exclusive one, so neither has an Exclusive Source filter: TV Show filters it
in its advanced section as **Original Source**, ahead of the genres, and
Cartoon keeps it in its ordinary section as officialSource. Whatever else a
library's advanced section holds, its genre-related filters - Genre Main,
Genre Sub and Label; Genre, Theme and Label on a game; the gated genres -
always come last, except on comic, whose Era and Event filters follow them
(`configs/filters.test.js` holds every library to it).

**Airing Status is one def on all four airing libraries** — anime, TV show,
cartoon and hentai — `airingStatusFilter()` in `lib/libraryFilterDefs.js`.
Its chips are `AIRING_STATUSES` in the order a title moves through them:
Not Yet Aired, Airing, Finished Airing, Canceled.

**Watch Status is one def on all six watch libraries** — anime, anime
movie, movie, TV show, cartoon and hentai — `watchStatusFilter(type)` in
`lib/libraryFilterDefs.js`. Its chips run Might Watch, Planned, Watching,
Stopped, Completed, Dropped, each a group of stored statuses through
`WATCHING_STATUS_GROUP`, and each chip's hover title (`optionHint`) lists the
statuses it includes in that type's vocabulary (`watchingStatusesFor`). The
circled **?** after the **Watch Status** label shows the whole table below
on hover or focus:

| Chip | Includes |
|---|---|
| Might Watch | Might Watch, and a row with no status |
| Planned | Plan to Watch, Watch When Airs (airing types) or Watch When Released (movie, anime movie) |
| Watching | Active Watching, Passive Watching |
| Stopped | Paused, Temp Dropped |
| Completed | Completed, Completed (解說) |
| Dropped | Dropped, Won't Watch |

**Read Status on manga and book is the same kind of def**, `readStatusFilter()`:
chips Might Read, Planned, Reading, Stopped, Completed, Dropped through
`READING_STATUS_GROUP`, each with its included statuses as a hint and the
circled **?** after the label listing them all - Might Read is Might Read and
a row with no status; Planned, Plan to Read; Reading, Active Reading, Passive
Reading; Stopped, Paused and Temp Dropped; Completed, Completed and
Completed (解說); Dropped, Dropped and Won't Read. Comic, h-comic and h-game
group their status filters through the same maps, so Paused and Temp
Dropped are Stopped there too.

**A vocabulary column's chips follow the vocabulary** on manga and book -
Serialization Status, Region and Type, through `vocabularyFilter(key, label,
field, vocabulary)`: only the values the library holds, in the vocabulary's
own order, with any value outside it (a legacy one) after them in name order.

**My Rating breaks a tie on the type's public score, then on the title**
(`myRatingSort({ publicScore, title })` in `libraryColumns.jsx`): MAL for
anime, anime movie, manga and book; IMDb (`imdb_rating`) for movie, TV show
and cartoon (on the last two that is the season's episode average); Metacritic for game - each higher first, unscored last - and the
library's own title order after it. Comic, H-Comic, H-Game and Hentai carry
no public score and go from my rating straight to the title. An entry carries
no expectation, so that tie-break is the group libraries' alone (below).

**TV shows and cartoons carry two IMDb sorts**, listed right after My
Rating: **IMDb Rating** (`imdb_series_rating`, the whole show's) and then
**IMDb AVG Rating** (`imdb_rating`, the season's - the average of its
episodes' ratings). A movie's one IMDb sort is **IMDb Rating**. The library
card's score reads the same way: the show's rating with the season's average
in brackets, "9.5 (avg 9.4)", or the entry's own score alone when there is no
show rating (a cartoon movie).

All default to the `title` sort. **Every library's title sort reads the English name first** — `getSortName` for the media types and the three groups, `entitySortName` (`name_en`, then `display_name`) for studios, publishers, people and characters — and compares through `compareTitles` (`lib/naming.js`), an `Intl.Collator` fixed to `en`, so a Latin title sorts before a CJK one whatever the browser's language (a `zh-TW` browser's own collation puts Han first). `configs/titleSort.test.js` runs every config's title sort under a `zh-TW` default. `Library.test.jsx` pins the twelve config
keys, requires more than three table columns and a `my_rating` sort per
config, and checks the unknown-type redirect; it also renders one library
for a guest and for a `self.list` holder on the same data and checks the
personal filter, sort and columns are drawn for the second only.
`configs/personal.test.js` requires every config's status-group filter,
my-rating sort, status, my and plan-flag columns to carry `personal: true`,
and every config to keep a catalogue sort and columns. Search strings cover every name
field of the entry plus franchise/series names, release date/season (anime
also matches `SPR2024` / `Spring2024`), genres, studio, label, for comic the
writer and volume label, and for game the game type and release status.

The game row's `ownership` filter reads a plain string: it is derived
server-side from the viewer's own `game_copy` rows and stored nowhere, which is
why it is `personal`. `playButtonColumn` is the third
`statusToggleColumn` beside `watchButtonColumn` / `readButtonColumn`, driven by
`getPlayingButtonConfig`; every one of them also echoes its `statusField`
and `fallback` back on the column object so a test can read which field it
toggles.
