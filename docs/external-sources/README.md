# External sources

Last verified: 2026-12-12

## Pages

| Page | Holds |
|---|---|
| [Add-tab picker searches](picker-searches.md) | the external search boxes, per source |
| [Which pipeline calls which service](pipelines-and-services.md) | every caller of every source |

## What this is for

The app never asks you to type metadata that a public database already knows, with one exception: HowLongToBeat has no API, so a game's HowLongToBeat link and its three completion times are typed by hand ([2026-12-10-howlongtobeat-is-typed-by-hand.md](../notes/decisions/2026-12-10-howlongtobeat-is-typed-by-hand.md)). Ten outside services feed it: **Tenrai** (a mirror of MyAnimeList) fills anime, anime movies, manga, books, studios, people and characters, builds a cast from an entry's MAL character list, fills the columns an h-comic has, and four fields and two reference links of a hentai; **AniList** fills a second score and two all-time ranks on the same four title types, keyed on the `mal_id` they already carry; **TMDB** plus **OMDb** fill movies, TV shows and cartoons from an IMDb ID, and TMDB alone fills what MAL left blank on a person with an IMDb link; **Comic Vine** fills comics; **Open Library** fills books that have no MAL entry; **IGDB** and **Steam** together fill games — IGDB supplies the catalogue facts, the cover and the Steam appid, Steam fills prices, the Metacritic score and link and this collection's own playtime, and its library capsule - else its header image - is the cover when IGDB has none; **DLsite** fills an h-game's release date, studio and cover ahead of both; and **Google Sheets** is the human-readable backup and restore source. Cover images are not an outside service: they are downloaded to local disk under `static/covers/`. How those calls are strung into the Fill / Replace actions is in [data-actions.md](../data-actions.md), and Backup / Pull in [google-sheets.md](google-sheets.md); the columns themselves are in [data-model.md](../data-model.md); the "does this entry still need filling" tests are [D4](../business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type) and the ids read from links [D1](../business-logic/D1-logic-that-does-work.md#ids-read-from-links).

**In the app**: the same coverage — every field each service writes, and whether it fills or replaces it — is served to admins at `GET /api/constants/external-apis` and rendered on the read-only **External APIs** page (`/external-apis`). That catalog lives in `app/services/integrations/catalog.py`; it is hand-authored against these pages and the autofill code, and `tests/api/test_external_api_catalog.py` guards it from drifting (media keys against `PIPELINES`, column names against the model). These pages keep the mapping rules — how MAL's `aired.string` becomes a date, how a placeholder cover is spotted — that the catalog does not carry.

Ten fields are overwritten: `mal_rating`, `mal_rank`, `imdb_rating`, `imdb_series_rating`, `anilist_rating`, `anilist_rank`, `anilist_popularity_rank`, plus games' `metacritic_score`, `hours_played` and `achievements_earned` (Steam). All ten are overwritten by Replace only (the bulk Replace, **Autofill & update**, the Add save and **Save & Replace**); Fill writes them only when empty. The IMDb two have a further condition outside the bulk Replace: OMDb is asked only while one of them is empty, so the single Replace refreshes them only then ([TMDB and OMDb](tmdb-omdb.md#when-each-source-is-asked)). Everything else is fill-only, written only when the column is `None` (or, for the two progress columns, guarded further — see [Steam](steam.md)), with one conditional: an anime movie's `release_type`, written only over the `Cinema` default and never by the bulk Replace ([Tenrai](tenrai.md#mapping-for-anime_movies--map_tenrai_to_anime_movie_data)). A date short of a day (`2020`, `2020-05`) counts as empty too, but only for a fuller date that agrees with it: the source's date completes it when the year and any stored month match, and nothing ever makes a date less complete ([the date rule](../business-logic/D4-autofill-fill-and-replace.md#fill-per-type)). A fetched `None` never blanks a real AniList score or rank, because AniList can resolve an id to a stub record with nothing in it — see [AniList](anilist.md).

## Pages

| Page | Source | Feeds |
|---|---|---|
| [tenrai.md](tenrai.md) | Tenrai (MyAnimeList) | anime, anime movie, manga, book, h-comic, hentai; studio, person, character; MAL cast import |
| [anilist.md](anilist.md) | AniList | anime, anime movie, manga, book |
| [tmdb-omdb.md](tmdb-omdb.md) | TMDB, OMDb | movie, TV show, cartoon; person |
| [comic-vine.md](comic-vine.md) | Comic Vine | comic |
| [open-library.md](open-library.md) | Open Library | book without a MAL link |
| [igdb.md](igdb.md) | IGDB | game, h-game; studio, publisher |
| [steam.md](steam.md) | Steam | game, h-game |
| [dlsite.md](dlsite.md) | DLsite | h-game |
| [google-sheets.md](google-sheets.md) | Google Sheets | Backup / Pull |
| [cover-images.md](cover-images.md) | local disk | every cover and photo |

## When a source is asked

- **A save never fetches.** Add's create and Modify's "Save" write the form
  and nothing else, for a media entry and for a person, character, studio or
  publisher alike; no source is asked inside the save request. For one of
  those four, the Add page then calls the record's
  `POST /api/<kind>/{id}/autofill` when the saved record has a source link,
  and a person's or character's Modify "Save & Replace" saves, then calls it.
- **Add, and Modify's "Save & Replace"**, ask afterwards, from the page: the
  entry is saved, then its cover, credits, tags and cast, and only then is the
  single-entry Replace (`POST /api/data-control/replace/<type>/<id>`, the same
  route as a detail page's **Autofill & update**) called. The source's
  credits therefore land after the form's, so a blank credit field in the form
  cannot erase what a source wrote. Anime's save keeps its local
  derivations (MAL id from the link, post-processing, previous-episode counts,
  seasonal rows) and fetches nothing.
- **Fill and Replace** ask in bulk from the Control Center — see
  [data-actions.md](../data-actions.md).

## A failed fetch

A source that fails — an exception, a retry budget spent, Comic Vine's hourly
budget, a MAL record, Comic Vine volume or Open Library work that comes back
with nothing, an AniList block that failed, an IGDB game or slug, a Steam app
or a DLsite product the source has no record of or could not be asked about —
is reported, not just logged:

- **Autofill & update, Add, Save & Replace**: the entry stays saved with
  whatever the other sources wrote; the route answers `status: "warning"` with
  the reasons, and the page shows a yellow toast. A studio's, person's or
  character's autofill route answers the entity with the reasons in
  `autofill_warnings` (empty when nothing failed), and the page's toast is
  yellow with them, green without.
- **Fill and Replace**: what the entry's other sources wrote is committed, and
  the entry counts as failed, its reasons in the log row's Details.

The reports go through `app/services/fetch_report.py`: the runner opens a
collector per entry (`collecting`), and a source step that catches its
failure (so the other sources still run) records it there with
`fetch_failed`, or with `fetch_warning` for an answer it cannot use without
failing, such as Comic Vine's spent budget, a spent Steam storefront window on
a single action, a credit name from Comic Vine or Open Library that several
people answer to, or a developer or publisher IGDB names that matches several
companies or whose IGDB id another company holds. A warning alone does not fail an
entry in Fill or Replace. OMDb's spent daily quota is recorded with a third
call, `fetch_quota_spent`: a run counts those entries apart - not failed - and
says how many entries' ratings were not refreshed; a single action shows it as
a warning.

## A pick on the Add page

What a picked search result writes into the Add form, and when a form already
linked to another record refuses it, is the Add page's behaviour:
[P1](../business-logic/P1-add-modify-delete.md#filling-the-form-from-an-existing-media-entry-or-an-external-search-media-entries)
for the rules, [frontend/admin-pages/add.md](../frontend/admin-pages/add.md#add-addjsx) for how
`lib/externalPick.js` does it.

## At a glance

| Service | Base URL | Key / env var (`app/config.py`) | Client file | Mapper file | Feeds |
|---|---|---|---|---|---|
| Tenrai v1 | `https://api.tenrai.org/v1` | none | `app/services/integrations/tenrai.py` | `app/utils/tenrai_utils.py` | `anime`, `anime_movies`, `manga`, `book`, `studio`, `person`, `character`, `h_comic`, `hentai` |
| AniList | `https://graphql.anilist.co` | none | `app/services/integrations/anilist.py` | `app/utils/anilist_utils.py` | `anime`, `anime_movies`, `manga`, `book` |
| TMDB | `https://api.themoviedb.org/3` | `settings.tmdb_api_key` ← `TMDB_API_KEY` | `app/services/integrations/tmdb.py` | `app/utils/tmdb_utils.py` | `movies`, `tv_shows`, `cartoons`, `person` |
| OMDb | `http://www.omdbapi.com` | `settings.omdb_api_key` ← `OMDB_API_KEY` | `app/services/integrations/omdb.py` | `app/utils/omdb_utils.py` | `imdb_rating` on the three above, `imdb_series_rating` on TV shows and cartoons on the TV path; its daily quota is counted in `external_api_usage` (`app/services/integrations/api_usage.py`) |
| Comic Vine | `https://comicvine.gamespot.com/api` | `settings.comicvine_api_key` ← `COMICVINE_API_KEY` | `app/services/integrations/comicvine.py` | `app/utils/comicvine_utils.py` | `comic` |
| Open Library | `https://openlibrary.org` | none | `app/services/integrations/openlibrary.py` | `app/utils/openlibrary_utils.py` | `book` (no MAL link) |
| IGDB | `https://api.igdb.com/v4` (token from `https://id.twitch.tv/oauth2/token`) | `settings.igdb_client_id` ← `IGDB_CLIENT_ID` **and** `settings.igdb_client_secret` ← `IGDB_CLIENT_SECRET` | `app/services/integrations/igdb.py` | `app/utils/igdb_utils.py` | `games`, `h_game`, `studio`, `publisher` |
| Steam | `https://store.steampowered.com/api` (no key) **and** `https://api.steampowered.com` (`settings.steam_api_key` ← `STEAM_API_KEY`, `settings.steam_id` ← `STEAM_ID`) | `settings.steam_api_key` / `settings.steam_id`, both optional | `app/services/integrations/steam.py` | `app/utils/steam_utils.py` | `games`, including a game's cover when IGDB has none; the cover of an `h_game` (image CDN for the capsule, storefront for the header image) |
| DLsite | `https://www.dlsite.com/maniax/api/=/product.json` (undocumented) | none | `app/services/integrations/dlsite.py` | `app/utils/dlsite_utils.py` | `h_game` |
| Google Sheets | via `gspread` | `settings.google_sheet_id` ← `GOOGLE_SHEET_ID`; `settings.google_credentials_json` ← `GOOGLE_CREDENTIALS_JSON` (falls back to a local `credentials.json`; the two branches are environment-split, see [Google Sheets](google-sheets.md)) | `app/services/integrations/sheets.py` | `app/utils/formatter.py` | Backup / Pull |

A missing key is never fatal: each client logs `"<NAME> environment variable is not set."` and returns `None` (or `[]`), so a Fill run simply fills nothing from that source. TMDB and OMDb report that `None` as `unavailable`, so a machine without their keys sees its movie, TV show and cartoon entries counted as failed rather than silently unfilled. A picker search is the exception: it answers 502 naming the missing key — see [Add-tab picker searches](picker-searches.md#add-tab-picker-searches). Tenrai, AniList, Open Library and DLsite need no key, so this failure mode does not apply to them.

## Genres, themes, modes and platforms

Three sources return classification values in their own words, and all
three go through one alias layer ([systems/aliases.md](../systems/aliases.md)):
MAL's `genres`, `explicit_genres` and `themes` on anime, anime movie, manga
and book ([Tenrai](tenrai.md#genres-and-themes--map_tenrai_source_values)),
TMDB's `genres` on movie, TV show and cartoon
([TMDB](tmdb-omdb.md#genres--map_tmdb_source_values)), and IGDB's genres,
themes, game modes and platforms on a game ([IGDB](igdb.md)). Each value is
recorded against the entry (`source_value`) and resolved through
`system_option_alias` for the entry's own type - the source's own aliases
first, then the All aliases, which serve every source; what it resolves to is
tagged - by Fill and Replace alike, only on an entry whose tag fields are
all empty - and a value nothing resolves is pending on the Alias Review page. The gated
types record and tag nothing. No other source is read for these: Comic
Vine's volume has no genre field, Open Library's subjects are free-form
headings rather than genres, Steam's genres are left to IGDB, AniList's are
not read, and DLsite serves only h-game.

## Shared behaviour

The metadata clients (Tenrai, TMDB, OMDb, Comic Vine, Open Library, IGDB) are built the same way. IGDB is the one that departs from the shape in two places, both called out in its own section: it POSTs an APIcalypse body instead of GETting query params, and it carries a refreshed OAuth bearer token instead of a static key.

| Concern | Behaviour |
|---|---|
| HTTP library | `requests`, synchronous, `timeout=15` seconds on every call (also on the cover-image download in `image_manager.py`), except AniList's GraphQL call (`timeout=20`) and the Add-tab picker searches (`SEARCH_TIMEOUT`, 8 s). |
| Rate limiter | One module-level instance per service (`tenrai_rate_limiter`, `tmdb_rate_limiter`, `comicvine_rate_limiter`, `openlibrary_rate_limiter`, `igdb_rate_limiter`). DLsite, which publishes no limit to window against, instead spaces its requests by a fixed `MIN_INTERVAL` - see [DLsite](dlsite.md). Each limiter is a sliding window of request timestamps kept **in memory, per process** — it resets on restart, and two uvicorn workers do not share it. `wait_if_needed()` sleeps before a request when the window is full. **OMDb** has no limiter: its daily quota is counted in the database (`external_api_usage`), one unit claimed per request in a transaction of its own, by the Taipei day; a spent day makes no request and never sleeps - see [OMDb's daily quota](tmdb-omdb.md#omdbs-daily-quota). |
| Retry | `tenacity` decorator: `stop_after_attempt(5)`, `wait_exponential(multiplier=1, min=2, max=10)`, retried only on `requests.exceptions.RequestException` (network / timeout) and the client's own `RateLimitExceeded` (raised on HTTP 429, plus 420 for Comic Vine). `reraise=False`. |
| Not retried | HTTP 404 → warning, returns `None`; Tenrai's record fetchers, Comic Vine's volume fetch, Open Library's work fetch and TMDB's title fetch (a 404, or a Find answer with no movie, show or episode) raise `RecordNotFound` instead, which their autofills report as "no such record"; so does OMDb's `"Response": "False"` answer, except for a season, which reads as an empty listing. HTTP 5xx → warning `"… skipping retries"`, returns `None`. Comic Vine returns `None` on 401 (bad key). OMDb reads its 401 by the error text: `Request limit reached!` marks the day's quota spent, so no further request is made that Taipei day; anything else is a rejected key, reported as a failure. IGDB's 401 additionally **clears the cached token** so the next call refetches one. IGDB answers an unknown game id or slug with `200 []`, which `fetch_igdb_game` and `fetch_igdb_id_by_slug` raise as `RecordNotFound`; Steam's storefront raises `RecordNotFound` on a 404 or a `success: false` record; DLsite raises it on a 404 or `[]`. Their autofills report it as "no such record" ([IGDB](igdb.md), [Steam](steam.md#failures), [DLsite](dlsite.md)). |
| When the 5 attempts run out | Because `reraise=False`, tenacity raises its own `tenacity.RetryError`. Every `autofill_*` function in `app/services/domain/autofill.py` catches it, logs it and reports it with `fetch_failed`, so the other sources still run and the entry is reported as failed — see [A failed fetch](#a-failed-fetch). A source that answers 404 or 5xx without raising still reads as "nothing to fetch", except Tenrai, Comic Vine, Open Library, TMDB, OMDb, IGDB, Steam and DLsite, whose autofills report it - "no such record" for an unknown id, "unavailable" for a source that could not be asked. |

## Known rough edges

- Which sources report a fetch that returns nothing is in [Shared behaviour](#shared-behaviour). IGDB's own 404 reads as "unavailable", since IGDB answers an unknown id with `[]`, not a 404. A TMDB season that is missing or down is not reported: the show's poster and runtime stand in for it. AniList reports a failed block per entry, but not a record it has none of.
- An entry a source never completes is picked by every Fill, at one request each: a 完結 manga or book MAL gives no total for, an anime movie MAL gives no duration, an entry AniList has no record of (or no rank for). Accepted for now ([open-items.md](../open-items.md)).
- OMDb's daily quota count is per database: the box and the development machines may share one OMDb key without seeing each other's requests, so OMDb's own `Request limit reached!` answer is what stops a shared key. The IGDB **token** cache is per-process memory, so N workers mean N Twitch token requests — harmless, since Twitch issues one per client-credentials grant regardless.
- `fetch_openlibrary_work`'s `@retry` wraps all three calls (work, editions, authors), so a flaky author call re-runs the work and editions calls too on each attempt — the same shape as `fetch_tmdb_data`'s retry ([TMDB and OMDb](tmdb-omdb.md#tmdb)).
- The docstring of `_status_code` in `sheets.py` says gspread `5.12.0` is pinned; `requirements.txt` pins `6.2.1`. The function handles both shapes, so behaviour is unaffected.
- DLsite's product JSON is undocumented: a change to its shape shows up as h-games reported `DLsite: fetch failed (unavailable)` ([DLsite](dlsite.md)).
- MAL's `OAD` type maps to `"Other"` even though the app's own vocabulary has an `OAD` value.
