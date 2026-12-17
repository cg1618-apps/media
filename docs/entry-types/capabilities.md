# Capability matrix

Last verified: 2026-12-16

## Status, names, progress, source

| | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | `hentai` |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| Status column | `watching_status` | `watching_status` | `watching_status` | `watching_status` | `watching_status` | `reading_status` | `reading_status` | `reading_status` | `playing_status` | `reading_status` | `playing_status` | `watching_status` |
| Status vocabulary | `WatchStatus` | `WatchStatus` | `WatchStatus` | `WatchStatus` | `WatchStatus` | `ReadStatus` | `ReadStatus` | `ReadStatus` | `PlayStatus` | `ReadStatus` | `PlayStatus` | `WatchStatus` |
| Default status | `"Might Watch"` | `"Might Watch"` | `"Might Watch"` | `"Might Watch"` | `"Might Watch"` | `"Might Read"` | `"Might Read"` | `"Might Read"` | `"Might Play"` | `"Might Read"` | `"Might Play"` | `"Might Watch"` |
| Display name (model `display_name`, the display order) | CN → EN → Roman → Alt → JP | CN → EN → Roman → Alt → JP | CN → EN → Alt | CN → EN → Alt | CN → EN → Alt | CN → EN → Roman → Alt → JP | CN → EN → Roman → Alt → JP | **EN → CN → Alt** (the sort order) | CN → EN → Roman → Alt → JP | CN → EN → Alt → JP → KR | CN → EN → Roman → Alt → JP | CN → EN → Roman → Alt → JP |
| Name order in `NAMING_CONFIGS` (frontend) | cn, en, jp, roman, alt | cn, en, jp, roman, alt | cn, en, alt | cn, en, alt | cn, en, alt | cn, en, jp, roman, alt | cn, en, jp, roman, alt | cn, en, alt | cn, en, jp, roman, alt | cn, en, jp, kr, alt - the naming card shows the entry's own region's name only | cn, en, jp, roman, alt | cn, en, jp, roman, alt |
| Progress columns | `ep_fin` / `ep_total` (+ `ep_previous`, `ep_special`), `time_fin` | `time_fin` only (one sitting) | `time_fin` only (one sitting) | `ep_fin` / `ep_total`, `time_fin` | `ep_fin` / `ep_total`, `time_fin` | `ch_fin` / `ch_total`, `vol_fin` / `vol_total`, `vol_fin_page` | `ch_fin` / `ch_total` / `ch_fin_in_arc` (`ch_fin` derived from `book_unit` arc rows, `ch_total` never; cleared outright on `輕小說` and `小說`), `vol_fin` / `vol_total_original` / `vol_total_tw` (never derived), `arc_fin` / `arc_total`, `progress_display`, `units` | `issue_fin` / `issue_total` | No fraction at all: `hours_played` plus **five independent completion axes** - `completion_level`, `all_endings`, `all_achievements`, `all_collected`, `achievements_earned` / `achievements_total`. Nothing is derived from anything, including `all_achievements` from the counts. The middle three carry GAME_COMPLETION_FLAGS, so a game with no endings or no achievement list answers `Inapplicable` rather than leaving the axis blank. | `page_fin` / `page_total` (JP) or `ch_fin` / `ch_total` (KR), plus `ch_behind` (KR, hand-set: chapters behind the official source). The other region's pair is cleared on every write | Game's completion axes without the dropped ones: `completion_level`, `all_endings`, `all_cg`, `achievements_earned` / `achievements_total`. No `hours_played`, no `all_achievements` / `all_collected` | `ep_fin` / `ep_total`, `time_fin`, as cartoon - no `ep_previous` or `ep_special` |
| Other status column | `airing_status` | `release_status` (`FILM_RELEASE_STATUSES`), plus `release_type` (Cinema / ONA / Other) | `release_status` (`FILM_RELEASE_STATUSES`) | `airing_status` | `airing_status` | `serialization_status` | `serialization_status` | `serialization_status` | `release_status` | `serialization_status` (`H_COMIC_SERIALIZATION_STATUSES`), plus `animation_status` (JP, hand-set) | `release_status` | `airing_status` (`AiringStatus`) |
| External id / link | `mal_id` / `mal_link` (Tenrai) | `mal_id` / `mal_link` (Tenrai) | `imdb_id` / `imdb_link` (TMDB + OMDb) | `imdb_id` / `imdb_link` (TMDB + OMDb) | `imdb_id` / `imdb_link` (TMDB + OMDb) | `mal_id` / `mal_link` (Tenrai) | `mal_id` / `mal_link` (Tenrai) | `comicvine_id` / `comicvine_link` (Comic Vine) | `igdb_id` / `igdb_link` (IGDB), plus `steam_appid` / `steam_link` (Steam) — the appid is normally adopted from IGDB's `external_games` and is what Steam and the derived SteamDB link both key off | `mal_id` / `mal_link` (Tenrai) | `igdb_id` / `igdb_link` (IGDB) and `steam_appid` / `steam_link` (Steam), as game, plus `dlsite_link_jp` / `dlsite_link_tw` (DLsite: release date, studio and cover, keyed by the product id in the link); the cover comes DLsite, then Steam's capsule, then IGDB, then Steam's header image | `mal_id` / `mal_link` (Tenrai: airing status, release date and cover only) |
| Sources card heading | Where to Watch | Where to Watch | Where to Watch | Where to Watch | Where to Watch | Where to Read | Where to Read | Where to Read | **Where to Play** | Where to Read | **Where to Play** - the DLsite links render there beside Steam | Where to Watch |
| Access `main` platforms | baha, netflix, disney_plus, prime, bilibili, crunchyroll | (same as anime) + Cinema | netflix, disney_plus, prime, hbomax, apple_tv | netflix, disney_plus, prime, hbomax, apple_tv | netflix, disney_plus, prime, hbomax, apple_tv | none | none | none | **none** - a game is played on a platform, not watched on one: that is the `game_platform` tag field, and which copy was owned is `game_copy`. The Sources editor hides the access group for games | none seeded | none seeded; where it is sold is the `platform` column | none seeded |
| Reference `main` sources | official, twitter, anilist, wiki, fandom, keyframe_staff | (same as anime) | wiki | wiki | wiki | twitter, anilist, wiki, fandom | twitter, anilist, wiki, fandom | official, wiki, fandom | SteamDB (**derived**: `derive_steamdb_source` writes it from `steam_appid` in `game_post_processing`, so every entry in a run gets it and not only the queued ones; fill-only, so a hand-entered row wins), HowLongToBeat (**typed by hand**, as are the three `hltb_*` times), Metacritic (**fetched**: the url on Steam's `appdetails` answer, normalised), Official site, Wikipedia, Fandom wiki | none seeded | SteamDB (**derived**, as for game), HowLongToBeat and Metacritic (as for game) | none seeded |
| Guides and Notes (`guide` rows, a section of their own after Where to Look Up) | — | — | — | — | — | — | — | — | `other` and `restricted`, free text | — | `other` and `restricted`, free text | — |
| Publisher credit label (`credit_label("publisher", type)`) | 台灣代理商 | 台灣代理商 | — | — | — | 台灣出版社 | 台灣出版社 | 出版商 | 發行商 | — | — | — |
| Publisher sheet header (`sheet_column_for`) | `distributor_tw` | `distributor_tw` | — | — | — | `publisher_tw` | `publisher_tw` | `publisher` | `publisher` | — | — | — |
| Genre and label tag fields (Tier 2 `Genre Main` / `Genre Sub` / `Label`, one vocabulary each, shared) | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `genre_main`, `genre_sub`, `label` | `label` only - its genres are `game_genre` / `game_theme` | — | — | — |
| Origin/exclusivity tag field | `exclusive_source` (single) | `exclusive_source` (single) | `original_source` (multi) | `original_source` (multi) | `original_source` (multi) | `serialization_platform` (multi) | `serialization_platform` (multi) | — | — | `original_source` (multi) - the KR official source | — | — |

Every progress column in the matrix above except `vol_fin_page` is a float on
every type ([R07](../business-logic/R07-counts-and-totals.md#fractional-counts)).

`time_fin` - **Paused at** - is the six watching types' playback position,
free text such as `1:10:00` or `14:35`, on the viewer's list row beside
`ep_fin`. It is not a counter: nothing derives from it. When it is cleared:
[R12](../business-logic/R12-personal-tracking.md#completed-date-and-paused-at).

Six of the twelve credit a **publisher** - one `publisher` credit role, one
`publisher` entity table, six reader-facing labels. Movies, TV shows and
cartoons credit none. The label and the sheet header are independent: the
header is whatever that tab has always been called, while the label is what a
reader sees, and `_LABEL_OVERRIDES` in `app/utils/credit_roles.py` owns it.
Which publishers a type's picker offers is `publisher_scope`
(see [data-model/companies.md](../data-model/companies.md#publisher_scope)), so a games publisher is
never suggested as an anime distributor. Anime Movie carries a
`distributor_tw` of its own.

Every type also gets `other` and `restricted` free-form access/reference
buckets on `media_source`, and game and h-game the same two for their
Guides and Notes; a `guide` row on any other type, or in `main`, is refused with a 422. Every viewer gets `other`; `restricted` is gated
by the `sources_restricted` field group. Table and column detail: [data-model/credits-tags-sources.md](../data-model/credits-tags-sources.md#media_source);
authorization: [authorization.md](../authorization.md).

Status values themselves are listed in [options.md](../options.md). The frontend `MEDIA_CONFIG` (`frontend/src/config/mediaRegistry.js`) mirrors the status column as `statusField` and `statusType: "watch" | "read" | "play"`.

## Pages

| | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | `hentai` |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| Library page | `/library/anime` | `/library/anime-movie` | `/library/movie` | `/library/tv-show` | `/library/cartoon` | `/library/manga` | `/library/book` | `/library/comic` | `/library/game` | `/library/h-comic` (gated) | `/library/h-game` (gated) | `/library/hentai` (gated) |
| Detail route | `/anime/:system_id` | `/anime-movie/:system_id` | `/movie/:system_id` | `/tv-show/:system_id` | `/cartoon/:system_id` | `/manga/:system_id` | `/book/:system_id` | `/comic/:system_id` | `/game/:system_id` | `/h-comic/:system_id` (gated) | `/h-game/:system_id` (gated) | `/hentai/:system_id` (gated) |
| API base (`MEDIA_CONFIG.apiEndpoint`) | `/api/anime` | `/api/anime-movie` | `/api/movies` | `/api/tv-shows` | `/api/cartoon` | `/api/manga` | `/api/book` | `/api/comic` | `/api/game` | `/api/h-comic` | `/api/h-game` | `/api/hentai` |
| Dashboard card on `/` (`Index.jsx`) | `DashboardCard` | `DashboardCard` (Watching) | `DashboardCard` (Watching) | `DashboardCard` | `DashboardCard` | `DashboardCard` (reading section) | `BookDashboardCard` | `ComicDashboardCard` | `GameDashboardCard` | none | none | none |
| Choice graph (分歧 Choices card, `ChoiceGraphCard`) | — | — | — | — | — | — | — | — | yes | — | yes | — |

`/library/:type` is one page (`frontend/src/pages/library/Library.jsx`) that picks a config from `LIBRARY_CONFIGS` (`frontend/src/pages/library/configs/index.js`), which has twelve keys; `/library/h-comic`, `/library/h-game` and `/library/hentai` are each declared on their own route, behind their gates, and render the same page. The dashboard loads the `anime` list for everyone and, for a signed-in member, the `franchise`, `tv-show`, `cartoon`, `manga`, `book`, `comic`, `game`, `anime-movie` and `movie` lists; the two film lists feed the Watching division and the Coming Next block.

## Plan-next, rewatch, size buckets (`app/utils/plan_next_kinds.py`)

| | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | `hentai` |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| `ALLOWED_SCOPES["next"]` | `entry`, `series`, `franchise` | `entry` | `entry`, `series`, `franchise` | `entry`, `series`, `franchise` | `entry`, `series`, `franchise` | `entry` | `entry` | `entry`, `series` | `entry` | `entry` | `entry`, `series`, `franchise` | `entry` |
| `ALLOWED_SCOPES["rewatch"]` | `entry`, `franchise` | `entry` | `entry`, `series`, `franchise` | `entry`, `series`, `franchise` | `entry`, `franchise` | `entry` | `entry`, `series`, `franchise` | `entry`, `series` | `entry`, `series`, `franchise` | `entry` | `entry`, `series`, `franchise` | `entry` |
| Virtual plan flags (`PLAN_FLAG_FIELDS`) | `watch_next`, `to_rewatch` | `watch_next`, `to_rewatch` | `watch_next`, `to_rewatch` | `watch_next`, `to_rewatch` | `watch_next`, `to_rewatch` | `read_next`, `to_reread` | `read_next`, `to_reread` | `read_next`, `to_reread` | `play_next`, `to_replay` | `read_next`, `to_reread` | `play_next`, `to_replay` | `watch_next`, `to_rewatch` |
| Size buckets (`SIZE_THRESHOLDS`) | `12ep` (≤12), `24ep` (<30), `30ep_plus` | none | `standalone` (1), `2_3movies` (≤3), `4movies_plus` | `1season`, `2season`, `3season_plus` | `1season`, `2season`, `3season_plus` | none | none | `1_3` (≤3), `4_10` (≤10), `11_plus` | none (deferred: hours, not counts, is the honest measure) | none | none | none |
| Measured against (`SIZE_MEASURE`) | `sum_ep_total` | — | `count` | `count` | `count` | — | — | `sum_issue_total` | — | — | — | — |
| Where the bucket lives | series/franchise maps | — | series/franchise maps | series/franchise maps | series/franchise maps | — | — | **the entry's own `issue_total`** | — | — | — | — |

Why the two scope maps differ (module comment): "anime and cartoon are queued by series too but rewatched one media entry or a whole franchise at a time, and books are reread at every tier though they are only ever queued one book at a time." A type has an entry-level rewatch flag if and only if `"entry"` is in its rewatch scopes (asserted at import).

Buckets are stored on franchise and series as two JSONB maps keyed by media type (`size_group_derived`, written by Calculate; `size_group_manual`, written by the admin); `effective_bucket` in `app/services/domain/size_group.py` reads them. A media entry's bucket is never stored: the Plan page works it out when it draws the row (`entryBucket`, `frontend/src/utils/planNext.js`). Rules: [R12](../business-logic/R12-personal-tracking.md#size-groups-how-big-a-franchise-series-or-media-entry-is); the Plan page: [systems/plan-next.md](../systems/plan-next.md).

## Order range unit (`frontend/src/components/tracker/OrderGuide.jsx`)

| | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | `hentai` |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| From/to range offered (`supportsEpisodeRange`) | yes | no | no | yes | yes | no | no | yes | no - whole-only: a step names the work | no - whole-only, like manga | no - whole-only, as the API treats it | no - whole-only: a step names the entry, never a range of its episodes |
| Unit label (`RANGE_UNITS`, default `"Ep"`) | `Ep` | — | — | `Ep` | `Ep` | `Ch` | `Ch` | `#` | — | — | — | — |

`WHOLE_ONLY_TYPES = {"movie", "anime-movie", "manga", "book", "game", "h-comic", "h-game", "hentai"}`: those steps always cover the work whole. On the backend every type outside `RANGE_UNITS` (`app/services/domain/order.py`: anime, TV show, cartoon, comic) is whole-only too. An unknown or null `media_type` keeps the range inputs. See [systems/orders.md](../systems/orders.md).

## Fill / Replace pipelines (`app/services/pipelines/specs.py`)

Per type - id extractor, Fill eligibility, sources, pacing, after-steps, what bulk Replace selects, and Fill All / Replace All membership: [data-actions/fill.md](../data-actions/fill.md#4-fill-fetch-what-is-missing) and [D4](../business-logic/D4-autofill-fill-and-replace.md); the external services: [external-sources/README.md](../external-sources/README.md).

## Duplicate rule key (`app/services/domain/duplicates.py`)

Rules: [R02](../business-logic/R02-duplicates-and-uniqueness.md#what-counts-as-a-duplicate). Every finder groups rows that agree exactly on the key **and** share at least one name from `get_all_names`, transitively; a blank franchise or series counts as a value.

| Finder | Key | Extra match |
|---|---|---|
| franchise | `franchise_type` (each comma-separated token separately) | — |
| series | `franchise_id` | — |
| collection | none | — |
| character | none | a franchise in common through the media entries each is cast in |
| `anime` | `franchise_id`, `series_id`, `airing_type`, `season_part` (lower-cased), `is_main`, `is_remake`, `ep_special` | — |
| `anime-movie` | `franchise_id`, `release_type` | — |
| `movie` | `franchise_id`, `series_id`, `is_main`, `movie_type` | — |
| `tv-show` | `franchise_id`, `series_id`, `season_part` (lower-cased), `is_main`, `airing_type`, `region` | — |
| `cartoon` | `franchise_id`, `series_id`, `season_part` (lower-cased), `is_main`, `airing_type` | — |
| `manga` | `franchise_id`, `series_id`, `is_main`, `region` | — |
| `book` | `franchise_id`, `series_id`, `is_main`, `region`, `type`, `version` | — |
| `comic` | `franchise_id`, `series_id` | a shared name **or** the same non-null `comicvine_id` |
| `game` | `franchise_id`, `series_id`, `game_type`, `is_main` | — |
| `h-comic` | `franchise_id`, `series_id`, `region`, `series_number` | — |
| `h-game` | `franchise_id`, `series_id`, `game_type`, `is_main`, `series_number` | — |
| `hentai` | `franchise_id`, `series_id`, `series_number` | — |

Report keys in `find_all_duplicates` use underscores (`anime_movie`, `tv_show`, `h_comic`, `h_game`); hentai's is `hentai`. Check rules: [D2](../business-logic/D2-will-create-reviewable-results.md#entries-and-series-without-a-franchise).
