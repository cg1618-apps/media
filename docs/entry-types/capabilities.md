# Capability matrix

Last verified: 2026-12-16

## Status, names, progress, source

### Status

| Types | Status column | Vocabulary | Default |
|---|---|---|---|
| `anime`, `anime-movie`, `movie`, `tv-show`, `cartoon`, `hentai` | `watching_status` | `WatchStatus` | `"Might Watch"` |
| `manga`, `book`, `comic`, `h-comic` | `reading_status` | `ReadStatus` | `"Might Read"` |
| `game`, `h-game` | `playing_status` | `PlayStatus` | `"Might Play"` |

The values are in [options/constants.md](../options/constants.md#apputilsconstantspy).
The frontend `MEDIA_CONFIG` (`frontend/src/config/mediaRegistry.js`) mirrors
the column as `statusField` and `statusType: "watch" | "read" | "play"`.

The work's own status, beside the viewer's:

| Types | Column | Vocabulary |
|---|---|---|
| `anime`, `tv-show`, `cartoon`, `hentai` | `airing_status` | `AiringStatus` |
| `anime-movie`, `movie` | `release_status` | `FILM_RELEASE_STATUSES`; `anime-movie` also has `release_type` (Cinema / ONA / Other) |
| `manga`, `book` | `serialization_status` | `BOOK_SERIALIZATION_STATUSES` |
| `comic` | `serialization_status` | `MANGA_SERIALIZATION_STATUSES` |
| `h-comic` | `serialization_status` | `H_COMIC_SERIALIZATION_STATUSES`; a JP entry also has `animation_status`, hand-set or [derived](per-type.md#h-comic-animation-status-attach_animation_status-appservicesdomainh_comicpy) |
| `game`, `h-game` | `release_status` | `GAME_RELEASE_STATUSES` |

### Names

Which name columns a type has: [entry-types.md](../entry-types.md#names). The
order a name is shown and sorted in: [R05](../business-logic/R05-names-shown.md#which-name-a-media-entry-shows).

The naming card (`NAMING_CONFIGS`, frontend) lists them in its own order: cn,
en, jp, roman, alt - or cn, en, alt on the types with three names. On `h-comic`
it is cn, en, jp, kr, alt, showing only the entry's own region's name.

### Progress

| Type | Progress columns |
|---|---|
| `anime` | `ep_fin` / `ep_total`, plus `ep_previous`, `ep_special`; `time_fin` |
| `tv-show`, `cartoon`, `hentai` | `ep_fin` / `ep_total`, `time_fin` |
| `anime-movie`, `movie` | `time_fin` only (one sitting) |
| `manga` | `ch_fin` / `ch_total`, `vol_fin` / `vol_total`, `vol_fin_page` |
| `book` | `ch_fin` / `ch_total` / `ch_fin_in_arc`, `vol_fin` / `vol_total_original` / `vol_total_tw`, `arc_fin` / `arc_total`, `progress_display`, `units` - see [which counter a book shows](per-type.md#which-counter-a-book-shows) |
| `comic` | `issue_fin` / `issue_total` |
| `game` | no fraction: `hours_played` and the completion axes below |
| `h-game` | the axes below without the dropped ones: no `hours_played`, `all_achievements` or `all_collected`, and `all_cg` added |
| `h-comic` | JP: `page_fin` / `page_total`. KR: `ch_fin` / `ch_total`, plus `ch_behind` (hand-set: chapters behind the official source). The other region's pair is cleared on every write |

**A game's five completion axes** are `completion_level`, `all_endings`,
`all_achievements`, `all_collected` and `achievements_earned` /
`achievements_total`. They are independent: nothing is derived from anything,
`all_achievements` from the counts included. The middle three have an
`Inapplicable` value, so a game with no endings or no achievement list answers
that rather than leaving the axis blank.

Every progress column except `vol_fin_page` is a float on
every type ([R07](../business-logic/R07-counts-and-totals.md#fractional-counts)).
`time_fin` is **Paused at**, free text and not a counter
([data-model/personal-data.md](../data-model/personal-data.md#user_media_list)).

### External ids and links

| Types | Id / link | Source |
|---|---|---|
| `anime`, `anime-movie`, `manga`, `book` | `mal_id` / `mal_link` | Tenrai; `book` also has `openlibrary_id` / `openlibrary_link` (Open Library) |
| `h-comic` | `mal_id` / `mal_link` | Tenrai |
| `hentai` | `mal_id` / `mal_link` | Tenrai: airing status, release date, episode count and cover only. `anidb_id` / `anidb_link` is hand-typed and fetches nothing |
| `movie`, `tv-show`, `cartoon` | `imdb_id` / `imdb_link` | TMDB and OMDb |
| `comic` | `comicvine_id` / `comicvine_link` | Comic Vine |
| `game`, `h-game` | `igdb_id` / `igdb_link`, `steam_appid` / `steam_link` | IGDB and Steam. The appid is normally adopted from IGDB's `external_games`, and is what Steam and the derived SteamDB link both key off |
| `h-game` | `dlsite_link_jp` / `dlsite_link_tw` | DLsite: release date, studio and cover, keyed by the product id in the link. The cover comes from DLsite, then Steam's capsule, then IGDB, then Steam's header image |

### Sources card

The card's heading is **Where to Watch** on the six watching types, **Where to
Read** on the four reading types and **Where to Play** on `game` and `h-game`
(an h-game's DLsite links render there beside Steam).

`main` access rows, by type. Which value is offered on which type is
admin-managed data (its scopes), so this is what the vocabulary starts as:

| Types | Values |
|---|---|
| `anime`, `anime-movie` | 動畫瘋, Netflix, Disney+, Prime Video, Bilibili, Crunchyroll; `anime-movie` also Cinema |
| `movie`, `tv-show`, `cartoon` | Netflix, Disney+, Prime Video, HBO Max, Apple TV+; `movie` also Cinema |
| `manga`, `book` | the `Serialization Platform` values, not `Platform`'s |
| `h-comic`, `hentai` | [their own](../options/system-options.md#values-of-the-gated-types) |
| `comic` | none |
| `game`, `h-game` | none, and the Sources editor hides the group: a game is played on a platform, not watched on one. That is the `game_platform` tag field (an h-game's is its `platform` column), and which copy was owned is `game_copy` |

`main` reference rows. Every type has Wikipedia and Fandom wiki, and:

| Types | Values |
|---|---|
| `anime`, `anime-movie` | Official site, Twitter, AniList, KeyFrame Staff List |
| `manga`, `book` | Twitter, AniList |
| `comic` | Official site |
| `h-comic`, `hentai` | Official site, Twitter |
| `game` | SteamDB, HowLongToBeat, Metacritic, Official site |
| `h-game` | game's, and Twitter |

How a game's and an h-game's three are written:

- **SteamDB** is derived: `derive_steamdb_source` writes it from `steam_appid`
  in `game_post_processing`, so every entry in a run gets it and not only the
  queued ones. Fill-only, so a hand-entered row wins.
- **HowLongToBeat** is typed by hand, as are the three `hltb_*` times.
- **Metacritic** is fetched: the url on Steam's `appdetails` answer, normalised.

Every type also takes `other` and `restricted` free-form rows; `game` and
`h-game` the same two for their **Guides and Notes** (`guide` rows, a section
of their own after Where to Look Up). Columns, and what is refused:
[data-model/credits-tags-sources.md](../data-model/credits-tags-sources.md#media_source).
`restricted` is gated by the `sources_restricted` field group
([authorization.md](../authorization.md)).

### Credits and tags

Which credit roles, publisher label and tag fields a type has:
[options/credits-and-tags.md](../options/credits-and-tags.md#credit-roles-and-tag-fields-apputilscredit_rolespy).
`original_source` and `serialization_platform` hold several values;
`exclusive_source` and `exclusive_platform` hold one.

## Pages

| | Path |
|---|---|
| Library page | `/library/<type key>`; gated for `h-comic`, `h-game` and `hentai` |
| Detail page | `/<type key>/:publicId/:slug?`, gated the same way |
| API base (`MEDIA_CONFIG.apiEndpoint`) | `/api/<type key>`, except `/api/movies` for `movie` and `/api/tv-shows` for `tv-show` |
| Dashboard card on `/` (`Index.jsx`) | `DashboardCard`; `BookDashboardCard`, `ComicDashboardCard` and `GameDashboardCard` for `book`, `comic` and `game`; none for the gated three |
| Choice graph (分歧 Choices card, `ChoiceGraphCard`) | `game` and `h-game` only |

`/library/:type` is one page (`frontend/src/pages/library/Library.jsx`) that picks a config from `LIBRARY_CONFIGS` (`frontend/src/pages/library/configs/index.js`), which has twelve keys; `/library/h-comic`, `/library/h-game` and `/library/hentai` are each declared on their own route, behind their gates, and render the same page.

The dashboard loads the `anime` list for everyone and, for a signed-in member, the `franchise`, `tv-show`, `cartoon`, `manga`, `book`, `comic`, `game`, `anime-movie` and `movie` lists; the two film lists feed the Watching division and the Coming Next block.

## Plan-next, rewatch, size buckets (`app/utils/plan_next_kinds.py`)

Allowed scopes, plan flags and size buckets per type:
[options/kinds.md](../options/kinds.md#plan-next-vocabulary-apputilsplan_next_kindspy).
Bands and what each counts: [Size thresholds](../options.md#fixed-constants)
and [R12](../business-logic/R12-personal-tracking.md#size-groups-how-big-a-franchise-series-or-media-entry-is).
Where a bucket is stored, and why the two scope maps differ:
[systems/plan-next.md](../systems/plan-next.md).

## Order range unit (`frontend/src/components/tracker/OrderGuide.jsx`)

Only `anime`, `tv-show`, `cartoon` (unit `Ep`) and `comic` (unit `#`) offer a
from/to range on an order step (`supportsEpisodeRange`). The other eight are
`WHOLE_ONLY_TYPES`: a step always covers the work whole. The backend agrees:
every type outside `RANGE_UNITS` (`app/services/domain/order.py`) is
whole-only. An unknown or null `media_type` keeps the range inputs. See
[systems/orders.md](../systems/orders.md#range-fields-and-units).

## Fill / Replace pipelines (`app/services/pipelines/specs.py`)

Per type - id extractor, Fill eligibility, sources, pacing, after-steps, what bulk Replace selects, and Fill All / Replace All membership: [data-actions/fill.md](../data-actions/fill.md#4-fill-fetch-what-is-missing) and [D4](../business-logic/D4-autofill-fill-and-replace.md); the external services: [external-sources/README.md](../external-sources/README.md).

## Duplicate rule key (`app/services/domain/duplicates.py`)

The fields each type must agree on are in
[R02](../business-logic/R02-duplicates-and-uniqueness.md#what-counts-as-a-duplicate).
Every finder groups rows that agree exactly on the key **and** share at least
one name from `get_all_names`, transitively; a blank franchise or series
counts as a value. `season_part` is compared lower-cased. A franchise is
compared once per comma-separated `franchise_type` token. A comic also matches
on the same non-null `comicvine_id` without a shared name.

Report keys in `find_all_duplicates` use underscores (`anime_movie`, `tv_show`, `h_comic`, `h_game`); hentai's is `hentai`. Check rules: [D2](../business-logic/D2-will-create-reviewable-results.md#entries-and-series-without-a-franchise).
