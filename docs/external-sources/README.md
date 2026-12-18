# External sources

Last verified: 2026-12-12

## What this is for

The app never asks you to type metadata that a public database already knows, with one exception: HowLongToBeat has no API, so a game's HowLongToBeat link and its three completion times are typed by hand ([2026-12-10-howlongtobeat-is-typed-by-hand.md](../notes/decisions/2026-12-10-howlongtobeat-is-typed-by-hand.md)).

Ten outside services feed it. Google Sheets is the human-readable backup and restore source; the other nine supply metadata, each on its own page below. Cover images are not an outside service: they are downloaded to local disk under `static/covers/`.

Related pages:

- How the calls are strung into Fill and Replace: [data-actions.md](../data-actions.md).
- The "does this entry still need filling" tests: [D4](../business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type).
- The ids read from links: [D1](../business-logic/D1-logic-that-does-work.md#ids-read-from-links).
- The columns: [data-model.md](../data-model.md).

**In the app**: the same coverage — every field each service writes, and whether it fills or replaces it — is served to admins at `GET /api/constants/external-apis` and rendered on the read-only **External APIs** page (`/external-apis`). That catalog lives in `app/services/integrations/catalog.py`. It is hand-authored against these pages and the autofill code, and `tests/api/test_external_api_catalog.py` guards it from drifting (media keys against `PIPELINES`, column names against the model). These pages keep the mapping rules — how MAL's `aired.string` becomes a date, how a placeholder cover is spotted — that the catalog does not carry.

## Pages

| Page | Source | Feeds |
|---|---|---|
| [tenrai.md](tenrai.md) | Tenrai (a mirror of MyAnimeList) | anime, anime movie, manga, book, h-comic, hentai; studio, person, character |
| [tenrai/prefill-and-cast.md](tenrai/prefill-and-cast.md) | Tenrai | the Add form's MAL prefill; MAL cast import |
| [anilist.md](anilist.md) | AniList | a second score and two all-time ranks on anime, anime movie, manga, book |
| [tmdb-omdb.md](tmdb-omdb.md) | TMDB, OMDb | movie, TV show, cartoon; person |
| [comic-vine.md](comic-vine.md) | Comic Vine | comic |
| [open-library.md](open-library.md) | Open Library | book without a MAL link |
| [igdb.md](igdb.md) | IGDB | game, h-game, and their Steam appid; studio, publisher |
| [steam.md](steam.md) | Steam | game, h-game |
| [dlsite.md](dlsite.md) | DLsite | h-game |
| [google-sheets.md](google-sheets.md) | Google Sheets | Backup / Pull |
| [cover-images.md](cover-images.md) | local disk | every cover and photo |
| [picker-searches.md](picker-searches.md) | all but AniList, OMDb, Steam, DLsite | the Add tabs' search boxes |
| [pipelines-and-services.md](pipelines-and-services.md) | all | which pipeline calls which service |

## Overwritten or fill-only

Ten fields are overwritten: `mal_rating`, `mal_rank`, `imdb_rating`, `imdb_series_rating`, `anilist_rating`, `anilist_rank`, `anilist_popularity_rank`, and games' `metacritic_score`, `hours_played` and `achievements_earned` (Steam).

- Only Replace overwrites them (the bulk Replace, **Autofill & update**, the Add save and **Save & Replace**). Fill writes them only when empty.
- The IMDb two have a further condition outside the bulk Replace: OMDb is asked only while one of them is empty, so the single Replace refreshes them only then ([TMDB and OMDb](tmdb-omdb.md#when-each-source-is-asked)).
- A fetched `None` never blanks a real AniList score or rank, because AniList can resolve an id to a stub record with nothing in it — see [AniList](anilist.md).

Everything else is fill-only, written only when the column is `None`. Three rules sit on top of that:

- The two Steam progress columns are guarded further — see [Steam](steam.md#the-two-progress-guards).
- An anime movie's `release_type` is written only over the `Cinema` default, and never by the bulk Replace ([Tenrai](tenrai.md#mapping-for-anime_movies--map_tenrai_to_anime_movie_data)).
- A date short of a day (`2020`, `2020-05`) counts as empty too, but only for a fuller date that agrees with it ([the date rule](../business-logic/D4-autofill-fill-and-replace.md#fill-per-type)).

## When a source is asked

- **A save never fetches.** Add's create and Modify's "Save" write the form
  and nothing else, for a media entry and for a person, character, studio or
  publisher alike; no source is asked inside the save request. For one of
  those four, the Add page then calls the record's
  `POST /api/<kind>/{id}/autofill` when the saved record has a source link,
  and Modify's "Save & Replace" saves, then calls it.
- **Add, and Modify's "Save & Replace"**, ask afterwards, from the page: the
  entry is saved, then its cover, credits, tags and cast, and only then is the
  single-entry Replace (`POST /api/data-control/replace/<type>/<id>`, the same
  route as a detail page's **Autofill & update**) called. The source's
  credits therefore land after the form's, so a blank credit field in the form
  cannot erase what a source wrote. What a save derives without fetching is in
  [Replace](../data-actions/replace.md#what-a-save-derives).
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

The reports go through `app/services/fetch_report.py`. The runner opens a
collector per entry (`collecting`), and a source step that catches its failure
records it there, so the other sources still run:

| Call | For | Effect on a Fill or Replace run |
|---|---|---|
| `fetch_failed` | a source that failed | the entry counts as failed |
| `fetch_warning` | an answer that cannot be used without failing: Comic Vine's spent budget, a spent Steam storefront window, a credit name from Comic Vine or Open Library that several people answer to, a developer or publisher IGDB names that matches several companies or whose IGDB id another company holds | a warning alone does not fail the entry |
| `fetch_quota_spent` | OMDb's spent daily quota | those entries are counted apart, not failed, and the run says how many entries' ratings were not refreshed; a single action shows a warning |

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

MAL, TMDB and IGDB return classification values in their own words, and all
three go through one alias layer: each value is recorded against the entry and
resolved to a vocabulary option, tagged only on an entry whose tag fields are
all empty, and pending on the Alias Review page when nothing resolves it. The
gated types record and tag nothing, and no other source is read for these
values. The rules, and why each other source is left out, are
[systems/aliases.md](../systems/aliases.md#sources-kinds-and-the-values-they-record);
the fields read are on each source's page ([Tenrai](tenrai.md#genres-and-themes--map_tenrai_source_values),
[TMDB](tmdb-omdb.md#genres--map_tmdb_source_values), [IGDB](igdb.md)).

## Shared behaviour

The metadata clients (Tenrai, TMDB, OMDb, Comic Vine, Open Library, IGDB) are built the same way. IGDB departs from the shape in two places, both on [its page](igdb.md): it POSTs an APIcalypse body instead of GETting query params, and it carries a refreshed OAuth bearer token instead of a static key.

**HTTP.** `requests`, synchronous, `timeout=15` seconds on every call, the cover-image download in `image_manager.py` included. Two exceptions: AniList's GraphQL call (`timeout=20`) and the Add-tab picker searches (`SEARCH_TIMEOUT`, 8 s).

**Rate limiter.**

- One module-level instance per service (`tenrai_rate_limiter`, `tmdb_rate_limiter`, `comicvine_rate_limiter`, `openlibrary_rate_limiter`, `igdb_rate_limiter`): a sliding window of request timestamps kept **in memory, per process**. It resets on restart, and two uvicorn workers do not share it.
- `wait_if_needed()` sleeps before a request when the window is full. Comic Vine's and the Steam storefront's refuse instead ([Comic Vine](comic-vine.md), [Steam](steam.md#throttling)).
- DLsite publishes no limit, so its requests are spaced by a fixed `MIN_INTERVAL` ([DLsite](dlsite.md)).
- OMDb has no limiter: its daily quota is counted in the database, and a spent day makes no request and never sleeps ([OMDb's daily quota](tmdb-omdb.md#omdbs-daily-quota)).

**Retry.** A `tenacity` decorator: `stop_after_attempt(5)`, `wait_exponential(multiplier=1, min=2, max=10)`, `reraise=False`. It retries only `requests.exceptions.RequestException` (network / timeout) and the client's own `RateLimitExceeded` (raised on HTTP 429, plus 420 for Comic Vine).

**Not retried.**

- **HTTP 404** → warning, returns `None`. These raise `RecordNotFound` instead, which their autofills report as "no such record": Tenrai's record fetchers, Comic Vine's volume fetch, Open Library's work fetch, TMDB's title fetch (a 404, or a Find answer with no movie, show or episode), OMDb's `"Response": "False"` answer (except for a season, which reads as an empty listing), Steam's storefront (a 404 or a `success: false` record), DLsite (a 404 or `[]`), and IGDB, which answers an unknown game id or slug with `200 []`.
- **HTTP 5xx** → warning `"… skipping retries"`, returns `None`.
- **HTTP 401** → Comic Vine returns `None` (bad key). IGDB also **clears the cached token**, so the next call refetches one. OMDb reads the error text: `Request limit reached!` is the spent quota, anything else a rejected key ([OMDb](tmdb-omdb/omdb.md#the-client)).

**When the 5 attempts run out.** Because `reraise=False`, tenacity raises its own `tenacity.RetryError`. Every `autofill_*` function in `app/services/domain/autofill.py` catches it, logs it and reports it with `fetch_failed` ([A failed fetch](#a-failed-fetch)). A source that answers 404 or 5xx without raising still reads as "nothing to fetch", except Tenrai, Comic Vine, Open Library, TMDB, OMDb, IGDB, Steam and DLsite, whose autofills report it: "no such record" for an unknown id, "unavailable" for a source that could not be asked.

## Known rough edges

- IGDB's own 404 reads as "unavailable", since IGDB answers an unknown id with `[]`, not a 404. A TMDB season that is missing or down is not reported: the show's poster and runtime stand in for it. AniList reports a failed block per entry, but not a record it has none of.
- An entry a source never completes is picked by every Fill, at one request each: a 完結 manga or book MAL gives no total for, an anime movie MAL gives no duration, an entry AniList has no record of (or no rank for). Accepted for now ([open-items.md](../open-items.md)).
- OMDb's daily quota count is per database: the box and the development machines may share one OMDb key without seeing each other's requests, so OMDb's own `Request limit reached!` answer is what stops a shared key. The IGDB **token** cache is per-process memory, so N workers mean N Twitch token requests — harmless, since Twitch issues one per client-credentials grant regardless.
- `fetch_openlibrary_work`'s `@retry` wraps all three calls (work, editions, authors), so a flaky author call re-runs the work and editions calls too on each attempt — the same shape as `fetch_tmdb_data`'s retry ([TMDB and OMDb](tmdb-omdb.md#tmdb)).
- The docstring of `_status_code` in `sheets.py` says gspread `5.12.0` is pinned; `requirements.txt` pins `6.2.1`. The function handles both shapes, so behaviour is unaffected.
- DLsite's product JSON is undocumented: a change to its shape shows up as h-games reported `DLsite: fetch failed (unavailable)` ([DLsite](dlsite.md)).
- MAL's `OAD` type maps to `"Other"` even though the app's own vocabulary has an `OAD` value.
