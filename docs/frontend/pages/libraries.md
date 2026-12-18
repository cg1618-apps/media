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

**The direction button reverses the chosen sort**, tie-breaks included
(`lib/sortDirection.js`). Each sort starts in its natural direction - a title
A to Z, a rating best first, a library's release date newest first, a count
most first - and choosing a different sort starts that one in its own. The
button's icon and title say which way the list runs now: Ascending or
Descending. Neither the sort nor its direction is persisted.

## Library — `/library/:type`

Behaviour: [P4](../../business-logic/P4-reading-pages.md#library-pages-search-sort-filters), [P4](../../business-logic/P4-reading-pages.md#library-pages-status-button-and-plan-flag-column).

Files `pages/library/Library.jsx`, `pages/library/configs/index.js` +
`configs/{anime,animeMovie,movie,tvShow,cartoon,manga,book,comic,game,hComic,hGame,hentai}.jsx`,
`components/layout/LibraryLayout.jsx`, `components/layout/libraryColumns.jsx`,
`hooks/useLibraryState.js`.

One page, one config per type. The type is the route's `:type`, or the
`type` prop of the three routes that name it - `/library/h-comic`,
`/library/h-game` and `/library/hentai`, declared separately so their gates
run first.

Search, sort and filtering are entirely client-side over the ≤2000 loaded
rows (`LIST_OPTIONS`): the search string (`config.buildSearchString`,
normalised by `cleanString`), then the active `filterDefs`, then the sort.
**Nothing is persisted** - search text, sort, grid/table view, the panel's
open state and the filter values all reset on navigating away.

The filter machinery (`hooks/useFilterState.js`, `lib/libraryFilters.js`,
`components/layout/FilterPanel.jsx`) is shared with the random picker and the
four entity libraries. Parent chips, hints, rows on one line and the advanced
section are described in
[FilterPanel](../components/config-and-filters.md#filterpanel). Filter types:

- `set` - static `options`
- `set-dynamic` - options derived from the data
- `set-grouped` - group labels mapped through a status-group map
- `range` - a minimum and a maximum over one number
- `boolean` - a checkbox; no library config has one

A set-type def may carry `optionLabel(value)` when its chip text should
differ from the stored value.

**Sorted by an AniList figure, every card shows the AniList score** instead of
the MAL one - on the anime, anime movie, manga and book libraries, through the
sortDef's `cardScoreField`. Both AniList sorts point at `anilist_rating`: a
card has one score slot, and a popularity rank is not the number worth reading
in it.

A table row opens the entry's page. The status button and the plan-flag
checkboxes toast what they did ("Status → X", "Added to Watch/Read Next",
"Marked for rewatch/reread"); a status is written to `/api/me/list`, a plan
flag to `/api/me/plan-flags`.

**The status button off Completed resets progress.** The card's and the
table's status button (`+`, `…`, `~`, `✓`, `✕`) writes the new status and -
when it moves a row from `Completed` or `Completed (解說)` to anything else -
sets every finished count of the type to `0` (`statusToggleFields` in
`lib/status.js`): `ep_fin`; manga `vol_fin`, `vol_fin_page`, `ch_fin`; book
`vol_fin`, `arc_fin`, `ch_fin`, `ch_fin_in_arc`; comic `issue_fin`; h-comic
`page_fin`, `ch_fin`. Films and games have no count. A status picked from a
select, the tracker or the Modify form leaves the counts as they are.

**A viewer without a list is shown the catalogue parts only.** Every filter
def, sort def and table column whose value is the viewer's own carries
`personal: true` and is dropped without `self.list`
(`useViewScope().ownData`). So guest and shared see no status filter, no My
Rating or Usefulness sort, and no status, my, progress, usefulness or
plan-flag column at all - not empty ones. How they are dropped, and what a
dropped default sort falls back to, is in
[The `personal` flag](../components/config-and-filters.md#the-personal-flag).

The flag decides by the value, not the name: personal means a field in the
server's `LIST_FIELDS` (`app/services/domain/user_list.py`) or a per-user
table - status and its status-group filter, my rating, usefulness, every
`fin / total` progress column, the plan flags, and `ownership`, which is
derived from the viewer's own `game_copy` rows. Airing, serialization and
release status, the external ratings, game `hours_played` and h-game
achievements are catalogue columns on the entry's row and are shown to every
viewer. Below, the personal defs are marked *(p)*.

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
| game | yes | gameType · releaseStatus · playingStatus *(p)* · gameMode · combatMode · gamePlatform - see [below](#game-filters) | title (EN-first, `getSortName`), release_date, my_rating *(p)*, metacritic_score ("Metacritic"), metacritic_user_score ("Metacritic User"), hours_played ("Playtime"), price_original_us ("US Price") - each number highest first, a missing one last | franchise, title_cn, title_en, game_type, hours_played (`32.5 h`), my *(p)*, play (`playButtonColumn`) *(p)*, to_replay *(p)* |

The three gated types:

- **h-comic** filters by region, reading status *(p)*, serialization status,
  originality, animation status and usefulness *(p)*. Its Progress column
  reads in the region's unit: pages on JP, chapters on KR.
- **h-game** is Game's config without playtime or Metacritic. It filters by
  type, play status *(p)*, play style, language, platform (an entry matches
  when its list holds a chosen value), ownership *(p)*, release status and
  usefulness *(p)*; its columns add style, language and achievements.
- **hentai** filters by watch status *(p)*, airing status, source material,
  originality and usefulness *(p)*, and sorts by title, release date and my
  rating *(p)*. Its columns are franchise, title, source, airing status,
  cartoon's EP column (`ep_fin / ep_total`), usefulness, my rating, the watch
  button and the watch-next / to-rewatch flags. Its library card counts
  episodes as a cartoon's does.
- All three also sort by **usefulness** (`usefulnessSort`), in the
  vocabulary's order - 非常實用, 實用, 特定情況實用, 不實用 - with an unset
  value last; no other library offers it.

### Game filters

- **gameType** (`GAME_TYPES` order: Base Game, DLC, Expansion, Bundle) and
  **releaseStatus** (`GAME_RELEASE_STATUSES` order: Unreleased, Early Access,
  Released, Ongoing, Discontinued, Cancelled), on one line
- **playingStatus** *(p)*: set-grouped (Might Play / Planned / Playing /
  Stopped / Completed / Dropped via `PLAYING_STATUS_GROUP`), a hint per chip
  and the circled **?**
- **gameMode** and **combatMode** (`game_mode`, `combat_mode`), on one line
- **gamePlatform** (`game_platform`): the main platforms first in their fixed
  order PC, PlayStation, Xbox, Nintendo, Mobile, Browser, then the specific
  ones by how many games carry each

### Advanced filters

Every library's filters end in a collapsed **Advanced filters** section of tag
filters, built by `tagFilter` in `lib/libraryFilterDefs.js`. Chips are the
values the library holds, most-carried first (a value counts once per entry, a
tie in name order); an entry matches when it carries any chosen value.
Exclusive Source comes first where a type has it, after anime's Remake and
game's Main / Remake:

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
directly above the first genre filter: a chip per rating (S A+ A B C D E F)
then **Unrated** for a row with none. It and a game's Ownership are the two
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

### Status filters

**Airing Status is one def on all four airing libraries** — anime, TV show,
cartoon and hentai — `airingStatusFilter()` in `lib/libraryFilterDefs.js`,
its chips in the order a title moves through them: Not Yet Aired, Airing,
Finished Airing, Canceled.

**Watch Status is one def on all six watch libraries** — anime, anime
movie, movie, TV show, cartoon and hentai (`watchStatusFilter(type)`).
**Read Status on manga and book** (`readStatusFilter()`) is the same kind of
def. Each chip is a group of stored statuses, its hover title lists the ones
it includes in that type's vocabulary, and the circled **?** after the label
shows them all on hover or focus:

| Watch chip | Includes | Read chip | Includes |
|---|---|---|---|
| Might Watch | Might Watch, and a row with no status | Might Read | Might Read, and a row with no status |
| Planned | Plan to Watch, Watch When Airs (airing types) or Watch When Released (movie, anime movie) | Planned | Plan to Read |
| Watching | Active Watching, Passive Watching | Reading | Active Reading, Passive Reading |
| Stopped | Paused, Temp Dropped | Stopped | Paused, Temp Dropped |
| Completed | Completed, Completed (解說) | Completed | Completed, Completed (解說) |
| Dropped | Dropped, Won't Watch | Dropped | Dropped, Won't Read |

Comic, h-comic and h-game group their status filters through the same maps, so
Paused and Temp Dropped are Stopped there too.

**A vocabulary column's chips follow the vocabulary** on manga and book -
Serialization Status, Region and Type, through `vocabularyFilter(key, label,
field, vocabulary)`: only the values the library holds, in the vocabulary's
own order, with any value outside it (a legacy one) after them in name order.

### Sorts
**My Rating breaks a tie on the type's public score, then on the title**
(`myRatingSort({ publicScore, title })` in `libraryColumns.jsx`): MAL for
anime, anime movie, manga and book; IMDb (`imdb_rating`) for movie, TV show
and cartoon (on the last two that is the season's episode average); Metacritic for game - each higher first, unscored last - and the
library's own title order after it. Comic, H-Comic, H-Game and Hentai carry
no public score and go from my rating straight to the title. An entry carries
no expectation, so that tie-break is the
[group libraries'](group-libraries.md) alone.

**TV shows and cartoons carry two IMDb sorts**, listed right after My
Rating: **IMDb Rating** (`imdb_series_rating`, the whole show's) and then
**IMDb AVG Rating** (`imdb_rating`, the season's - the average of its
episodes' ratings). A movie's one IMDb sort is **IMDb Rating**. The library
card's score reads the same way: the show's rating with the season's average
in brackets, "9.5 (avg 9.4)", or the entry's own score alone when there is no
show rating (a cartoon movie).

All default to the `title` sort. **Every library's title sort reads the
English name first** — `getSortName` for the media types and the three groups,
`entitySortName` (`name_en`, then `display_name`) for studios, publishers,
people and characters — and compares through `compareTitles`
(`lib/naming.js`), fixed to `en`, so a Latin title sorts before a CJK one
whatever the browser's language (a `zh-TW` browser's own collation puts Han
first).

### Search

Search covers every name field of the entry plus franchise/series names,
release date/season (anime also matches `SPR2024` / `Spring2024`), genres,
studio, label, for comic the writer and volume label, and for game the game
type and release status.

`Library.test.jsx`, `configs/titleSort.test.js` and `configs/personal.test.js`
hold every config to these rules.
