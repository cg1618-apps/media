# Statistics — `/statistics` · Completions — `/completions`

Last verified: 2026-12-16

Behaviour: [P4](../../business-logic/P4-reading-pages.md#statistics-and-completions-pages).

Files `pages/public/Statistics.jsx`, `pages/statistics/useStatisticsData.js`,
`StatsFavoriteGrids.jsx`, `StatsFranchiseSummary.jsx`, `StatsCompletions.jsx`,
`StatsCatalogue.jsx`, `StatsGameSpend.jsx`, `sections.js`,
`pages/public/Completions.jsx`,
`components/charts/BarChart.jsx`.

**The catalogue sections** (`StatsCatalogue.jsx`, over the pure functions
in `catalogueStats.js`) come from one `GET /api/statistics/catalogue`, over
what the viewer's role and mode show. A shared account sees them as the
whole page; a viewer with a list sees them at the end, after Game Spend,
with contents rows of their own (`StatsCatalogueSections`). Three blocks:

- **Entries by type** - Type, Franchises and Entries, in the registry's
  order. Franchises is the distinct franchises holding at least one visible
  entry of the type.
- **Anime by season** - Season and Count, newest first, the twelve newest
  (`SEASONS_SHOWN`) and a **Show all** button opening every season in a modal.
- **Rating distribution** (eyebrow Catalogue, contents label "Catalogue
  ratings", so it is not confused with the personal Rating distribution) -
  four `RatingDistributionCard`s, two to a row: MAL rating and IMDb rating
  (`imdb_rating` on movie, TV show and cartoon) in ten one-point buckets,
  AniList score and Metacritic score (the critic `metacritic_score` on game)
  in ten ten-point buckets, highest first, read from the payload's
  `scores.mal`, `scores.anilist`, `scores.imdb` and `scores.metacritic`; a
  score the payload does not carry draws an empty chart. Each pools every
  media type carrying the score and has its own type selector, defaulting to
  All types; every bucket is drawn, at zero if empty, so the chart keeps its
  shape whatever is selected.

**Without a list** the personal sections, and the table of contents that
indexes them, are absent rather than empty, and their data is never fetched.
The page then has a header of its own - Archive, Statistics, and how many
entries the catalogue holds. Everything else on this page is the version with a
list.

That version has no header: it opens on **Favourite Media**. The contents, on
the right at `xl` and as chips pinned under the nav below it, has one row per
block and a level-2 row per favourite grid (a gated grid's row only for a
session that can see its type). Block ids and contents rows both come from
`pages/statistics/sections.js`, the only place either is written down.

## Rating distribution

Twelve bar-chart cards, and three more each only for a session that can see its
type:

- my rating per AniManga franchise (an `Anime` or `Manga` franchise, counted
  once however many of the two it carries)
- MAL rating and **AniList score** over all anime
- seasonal rating per season
- my rating over all manga, novels, anime movies, movies and **comics**. The
  **Novel** card (`novelsOnly` in `utils/statsUtils.js`) keeps the books whose
  `type` is `輕小說`, `小說`, `網路小說` or `短篇集`, so a guide or an 其他 book is
  not counted
- my rating per TV show, cartoon and **game** franchise
- gated: my rating over all **h-comics**, per **H-Game** franchise, and over
  all **hentai**

Comics, h-comics and hentai are counted per entry rather than per franchise,
because a comic franchise is usually one long-running title. `ANILIST_BUCKETS`
is `MAL_BUCKETS` scaled by ten and rounded — AniList's score is an integer 0–100
against MAL's 0–10 — so the two cards sit side by side on the same cut points.

## Favourite grids

3×3 grids, nine under **Favourite Media** (eleven for a session that can see
h-game), declared in `config/favoriteGrids.js` and read by both this page and
`/modify` → Fav3x3, so a new grid is a config entry. A grid holds one of three
tiers, and every tier stores a slot the same way, a `type_slots` map of
`{gridKey: 1..9}` on the row itself:

- **franchises**: AniManga, Book, Movie, TV, Cartoon, Game, H-Game. A grid
  holds the franchises whose type list names its key, or one of its
  `franchiseTypes` when it names them: the **AniManga franchises** grid holds
  `Anime` and `Manga` franchises together, under the stored key `ACG`, and the
  **Book franchises** grid holds `Book` franchises under the stored key
  `Novel` - a stored key keeps its spelling when the type it was named after
  does not.
- **series**: Comic.
- **entries**: Movie, Game, H-Game.

A group's slot crops its borrowed cover at the focal point of the entry it came
from. A grid's title names what it holds without the word "Favourite" -
"AniManga franchises", "Movies", "Comic series" - since its section is already
called Favourite Media.

**Favourite Entity**, under Favourite Media, is ten grids of studios and people
(`FAVORITE_ENTITY_GRIDS`): Anime studios, Game studios, Non-anime directors,
Anime directors, Music / Composers, Manga authors, Book authors, Illustrators,
Female seiyuu and Male seiyuu. Each stores its slot in the row's own
`type_slots` as the media tiers do.

- A studio grid holds the studios credited on its `mediaTypes` (anime and anime
  movie; game).
- A person grid holds the people with a matching role row (`roles`: director
  scoped to anime or anime movie, or to movie, TV show, cartoon or game;
  composer and illustrator in any scope; author scoped to manga, or to book;
  seiyuu), and a seiyuu grid narrows on `gender` (女 / 男).
- A grid draws the studio's logo or the person's photo, the server's
  `display_*` fallback first.
- The section, its contents rows and the fetches behind it exist only for a
  viewer holding both `view.studio` and `view.person`.

## Game spend

`StatsGameSpend.jsx` over the pure functions in `gameSpend.js` totals the
`game_copy` rows the game list already carries; an h-game's copies never reach
it. Subtotals are kept in cents and per currency. Converted USD and TWD figures
appear only when FX rates have been entered on the admin page, because a total
built from a rate nobody entered looks exactly like a real one. Three columns:

- **Owned** is every copy with a `price_paid`.
- **Bought** narrows to `acquisition === "Bought"`.
- **Should spend** prices those same bought copies at the game's own list price
  — `price_original_us` / `_jp` / `_tw`, picked by the copy's own currency, and
  failing that the first of US, JP, TW that is filled in. A fallback price stays
  in its own currency and is never converted into the copy's, so it shows under
  that currency and meets the rest in the converted totals.

Bought and Should spend cover the same copies, so the two subtract to what
waiting for a sale was worth. Only a bought copy whose game has no list price in
any region is counted under the column rather than priced at zero; the Control
Center's Game Price Checks list the installation owner's such copies under
Bought Copies Without a List Price, so they can be found and filled in.

Only the converted TWD figure is highlighted: in each column of the totals, in
every By Year and By Storefront row, and in the Value card as TWD per hour. The
per-currency actuals and the USD conversion are drawn muted beside it.

The **Value** card is cost per hour, and a title counts only when it has
logged hours, a convertible price and a list price of its own. The last of
those is what keeps a bundle share or a free weekend off the top of "best
value": what was paid for those is not what an hour of that game costs. Each
of the three exclusions is counted and named separately under the card, since
they mean different things.

## Completions

`/completions` renders `StatsCompletions`; what each tab lists, how it groups
and what a row shows is `completionGroups.js`, a set of pure functions. An
entry counts as completed when its type's own status field holds one of
`COMPLETED_STATUSES` (`isCompleted`) and it carries a `completed_at`; every
list is newest first and pages ten at a time with Previous / Next.

- **All**, the first tab and the one open on arrival, mixes every type the
  session can see into one list with no groups. Each row shows its media
  type at the left where a type's tab shows the row number. A gated type
  joins it only for a session that can see that type, the same rule as its
  own tab (`visibleByType`).
- **One tab per type**, in titled sub-groups each paged on its own. Each gated
  type's tab and list are drawn only for a session that can see it.

  | Type | Sub-groups |
  |---|---|
  | Anime | airing type (TV, Movie, ONA, Others) |
  | Anime Movie | studio bucket |
  | Movie, TV Show | the type's Individual franchise first (the franchise whose English name is `Individual Movie` / `Individual TV Show`, labelled with its display name), then Disney, Marvel and 其他 |
  | Cartoon | network |
  | Manga, H-Comic | region |
  | Book - every book, not only the novels | type in `BOOK_TYPES` order, untyped ones last as Unrecorded |
  | Comic | publisher, derived from the data, largest first |
  | Game, H-Game | `completion_level` on the closed ladder, the unrecorded ones last |
  | Hentai | `source_material` (Original, Manga, Novel, the unrecorded ones last) |

  The completion **level** is a separate axis from the status, so a Main Story
  finish still counts as finished.

A row reads number or type, cover, name over its franchise, then its details,
the rating and the completion date. The details (`completionDetails`) are the
same in a type's tab and in All:

- the airing type for anime, TV show and cartoon
- the region for manga, the book type for a book, the play hours for a game
- the region and the usefulness for an h-comic
- the usefulness for an h-game and a hentai, neither of which has an airing
  type or play hours to mirror

The rating column lines up down every list whatever a row holds. The details
and the date are hidden below the `sm` breakpoint. No admin controls on either
page.
