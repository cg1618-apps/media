# External sources

Last verified: 2026-12-09

## What this is for

The app never asks you to type metadata that a public database already knows. Eleven outside services feed it: **Tenrai** (a mirror of MyAnimeList) fills anime, anime movies, manga, books, studios, people and characters, builds a cast from an entry's MAL character list, fills the columns an h-comic has, and four fields and two reference links of a hentai; **AniList** fills a second score and two all-time ranks on the same four title types, keyed on the `mal_id` they already carry; **TMDB** plus **OMDb** fill movies, TV shows and cartoons from an IMDb ID, and TMDB alone fills what MAL left blank on a person with an IMDb link; **Comic Vine** fills comics; **Open Library** fills books that have no MAL entry; **IGDB** and **Steam** together fill games — IGDB supplies the catalogue facts, the cover and the Steam appid, Steam fills prices, the Metacritic score and link and this collection's own playtime, and its library capsule - else its header image - is the cover when IGDB has none, and **HowLongToBeat**'s own search supplies a game's page link and its three completion times; **DLsite** fills an h-game's release date, studio and cover ahead of both; and **Google Sheets** is the human-readable backup and restore source. Cover images are not an outside service: they are downloaded to local disk under `static/covers/`. These pages say, for each service, where the code lives, what it sends, how it protects itself (throttle, retry, timeout), and exactly which database columns it writes. How those calls are strung into the Fill / Replace actions is in [data-actions.md](../data-actions.md), and Backup / Pull in [google-sheets.md](google-sheets.md); the columns themselves are in [data-model.md](../data-model.md); the "does this entry still need filling" tests are [D4](../business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type) and the ids read from links [D1](../business-logic/D1-logic-that-does-work.md#ids-read-from-links).

**In the app**: the same coverage — every field each service writes, and whether it fills or replaces it — is served to admins at `GET /api/constants/external-apis` and rendered on the read-only **External APIs** page (`/external-apis`). That catalog lives in `app/services/integrations/catalog.py`; it is hand-authored against these pages and the autofill code, and `tests/api/test_external_api_catalog.py` guards it from drifting (media keys against `PIPELINES`, column names against the model). These pages keep the mapping rules — how MAL's `aired.string` becomes a date, how a placeholder cover is spotted — that the catalog does not carry.

Thirteen fields are overwritten: `mal_rating`, `mal_rank`, `imdb_rating`, `imdb_series_rating`, `anilist_rating`, `anilist_rank`, `anilist_popularity_rank`, plus games' `metacritic_score`, `hours_played` and `achievements_earned` (Steam) and `hltb_main`, `hltb_main_extra` and `hltb_completionist` (HowLongToBeat). All thirteen are overwritten by Replace only (the bulk Replace, **Autofill & update**, the Add save and **Save & Replace**); Fill writes them only when empty. The IMDb two have a further condition outside the bulk Replace: OMDb is asked only while one of them is empty, so the single Replace refreshes them only then ([TMDB and OMDb](tmdb-omdb.md#when-each-source-is-asked)). A HowLongToBeat time of 0 is "no data" and is never written, so Replace never blanks a stored time ([HowLongToBeat](howlongtobeat.md)). Everything else is fill-only, written only when the column is `None` (or, for the two progress columns, guarded further — see [Steam](steam.md)), with one conditional: an anime movie's `release_type`, written only over the `Cinema` default and never by the bulk Replace ([Tenrai](tenrai.md#mapping-for-anime_movies--map_tenrai_to_anime_movie_data)). A date short of a day (`2020`, `2020-05`) counts as empty too, but only for a fuller date that agrees with it: the source's date completes it when the year and any stored month match, and nothing ever makes a date less complete ([the date rule](../business-logic/D4-autofill-fill-and-replace.md#fill-per-type)). A fetched `None` never blanks a real AniList score or rank, because AniList can resolve an id to a stub record with nothing in it — see [AniList](anilist.md).

A note on names: the MAL client is **Tenrai v1**. Any `jikan` still lurking in code or tests is a stale name for the same thing, not a second client.

## Pages

| Page | Source | Feeds |
|---|---|---|
| [tenrai.md](tenrai.md) | Tenrai (MyAnimeList) | anime, anime movie, manga, book, h-comic, hentai; studio, person, character; MAL cast import |
| [anilist.md](anilist.md) | AniList | anime, anime movie, manga, book |
| [tmdb-omdb.md](tmdb-omdb.md) | TMDB, OMDb | movie, TV show, cartoon; person |
| [comic-vine.md](comic-vine.md) | Comic Vine | comic |
| [open-library.md](open-library.md) | Open Library | book without a MAL link |
| [igdb.md](igdb.md) | IGDB | game, h-game |
| [steam.md](steam.md) | Steam | game, h-game |
| [howlongtobeat.md](howlongtobeat.md) | HowLongToBeat | game, h-game |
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
or a DLsite product the source has no record of or could not be asked about,
a HowLongToBeat search that could not be made — is reported, not just logged:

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
people answer to, or a developer or publisher IGDB names that matches no
company or several. A warning alone does not fail an
entry in Fill or Replace. OMDb's spent daily quota is recorded with a third
call, `fetch_quota_spent`: a run counts those entries apart - not failed - and
says how many entries' ratings were not refreshed; a single action shows it as
a warning.

## A pick on the Add page

Every Add tab with an external search box links the form to one record of a
source when the admin picks a result. The rules live in
`frontend/src/lib/externalPick.js` and are the same for every source - MAL,
TMDB (which links by IMDb), Open Library, Comic Vine and IGDB, on entries and
on a person or character.

**A pick fills, it never replaces.** It writes the source's id, its link and
the result's title into the form's name field, each only where that field is
blank (`externalPickPatch`). An id, link or name the admin typed, or an
earlier pick wrote, stays as it is.

**A form already linked to another record refuses the pick.** Before writing
anything, `pickConflict` compares the form's id and link for that source with
the picked record:

- A held id that differs from the picked one is a conflict.
- Otherwise a held link that names a different page is a conflict. Two links
  name the same page when they are equal after dropping the scheme, `www.`,
  any query or fragment and trailing slashes, and lower-casing; one may also
  extend the other by a path segment, so MAL's `.../anime/52991` and
  `.../anime/52991/Sousou_no_Frieren` are one page.

On a conflict nothing is written - not the id, not the link, not even a blank
name - and a yellow toast says `Already linked to <source> <held id or link> -
clear it first to link another.` The admin clears the field and picks again.
A form holding only one half of the pair for the picked record (the id
without the link, or the link without the id) is not a conflict: the pick
fills the blank half.

**Per source, on top of that rule:**

- **MAL** (anime, anime movie, manga, book, `makeMalPick`): after linking it
  fetches the MAL prefill and fills every field the admin has not filled - a
  blank field, or one still holding the form's default. A pick refused for a
  conflict fetches nothing. A prefill answer that arrives after the admin
  picked something else is dropped.
- **TMDB** (movie, TV show, cartoon, the person's IMDb picker,
  `makeTmdbPick`): the picked TMDB result is first resolved to its IMDb id,
  since these rows are keyed by IMDb, and only then is the conflict check
  made, against the IMDb id and link (its toast names "IMDb"). A result TMDB
  has no IMDb id for writes nothing and asks for the IMDb link by hand.
- **IGDB** (game, h-game, `makeIgdbPick`): after linking it asks
  `GET /api/<type>/igdb-names/{id}` for the game's Chinese and Japanese names
  and fills the CN and JP name fields only where blank - see
  [IGDB](igdb.md). The toast says which of the two it filled.
- **Person and character MAL picks** (`makeEntityMalPick`): the form holds
  only the link (the server derives the id). The pick also fills a blank EN
  name from the search result, turned into western order ("Hanazawa, Kana"
  becomes "Kana Hanazawa"). For a person it skips the EN name, with a yellow
  warning, when that would make the person's four names equal another
  person's, which the database refuses.

## At a glance

| Service | Base URL | Key / env var (`app/config.py`) | Client file | Mapper file | Feeds |
|---|---|---|---|---|---|
| Tenrai v1 | `https://api.tenrai.org/v1` | none | `app/services/integrations/tenrai.py` | `app/utils/tenrai_utils.py` | `anime`, `anime_movies`, `manga`, `book`, `studio`, `person`, `character`, `h_comic`, `hentai` |
| AniList | `https://graphql.anilist.co` | none | `app/services/integrations/anilist.py` | `app/utils/anilist_utils.py` | `anime`, `anime_movies`, `manga`, `book` |
| TMDB | `https://api.themoviedb.org/3` | `settings.tmdb_api_key` ← `TMDB_API_KEY` | `app/services/integrations/tmdb.py` | `app/utils/tmdb_utils.py` | `movies`, `tv_shows`, `cartoons`, `person` |
| OMDb | `http://www.omdbapi.com` | `settings.omdb_api_key` ← `OMDB_API_KEY` | `app/services/integrations/omdb.py` | `app/utils/omdb_utils.py` | `imdb_rating` on the three above, `imdb_series_rating` on TV shows and cartoons on the TV path; its daily quota is counted in `external_api_usage` (`app/services/integrations/api_usage.py`) |
| Comic Vine | `https://comicvine.gamespot.com/api` | `settings.comicvine_api_key` ← `COMICVINE_API_KEY` | `app/services/integrations/comicvine.py` | `app/utils/comicvine_utils.py` | `comic` |
| Open Library | `https://openlibrary.org` | none | `app/services/integrations/openlibrary.py` | `app/utils/openlibrary_utils.py` | `book` (no MAL link) |
| IGDB | `https://api.igdb.com/v4` (token from `https://id.twitch.tv/oauth2/token`) | `settings.igdb_client_id` ← `IGDB_CLIENT_ID` **and** `settings.igdb_client_secret` ← `IGDB_CLIENT_SECRET` | `app/services/integrations/igdb.py` | `app/utils/igdb_utils.py` | `games` |
| Steam | `https://store.steampowered.com/api` (no key) **and** `https://api.steampowered.com` (`settings.steam_api_key` ← `STEAM_API_KEY`, `settings.steam_id` ← `STEAM_ID`) | `settings.steam_api_key` / `settings.steam_id`, both optional | `app/services/integrations/steam.py` | `app/utils/steam_utils.py` | `games`, including a game's cover when IGDB has none; the cover of an `h_game` (image CDN for the capsule, storefront for the header image) |
| HowLongToBeat | `https://howlongtobeat.com`, the site's own search endpoint (undocumented) | none; `settings.hltb_enabled` ← `HLTB_ENABLED` turns it off | `app/services/integrations/hltb.py` | `app/utils/hltb_utils.py` | the HowLongToBeat reference row and `hltb_main` / `hltb_main_extra` / `hltb_completionist` on `games` and `h_game`; `hltb_missed_at` records a search that found nothing |
| DLsite | `https://www.dlsite.com/maniax/api/=/product.json` (undocumented) | none | `app/services/integrations/dlsite.py` | `app/utils/dlsite_utils.py` | `h_game` |
| Google Sheets | via `gspread` | `settings.google_sheet_id` ← `GOOGLE_SHEET_ID`; `settings.google_credentials_json` ← `GOOGLE_CREDENTIALS_JSON` (falls back to a local `credentials.json`; the two branches are environment-split, see [Google Sheets](google-sheets.md)) | `app/services/integrations/sheets.py` | `app/utils/formatter.py` | Backup / Pull |

A missing key is never fatal: each client logs `"<NAME> environment variable is not set."` and returns `None` (or `[]`), so a Fill run simply fills nothing from that source. TMDB and OMDb report that `None` as `unavailable`, so a machine without their keys sees its movie, TV show and cartoon entries counted as failed rather than silently unfilled. A picker search is the exception: it answers 502 naming the missing key — see [Add-tab picker searches](#add-tab-picker-searches). Open Library is the exception in a different direction: it has no key at all, so this failure mode does not apply to it — see [Open Library](open-library.md).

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
tagged - only into a blank field in Fill, beside what is there in Replace -
and a value nothing resolves is pending on the Alias Review page. The gated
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
| Not retried | HTTP 404 → warning, returns `None`; Tenrai's record fetchers, Comic Vine's volume fetch, Open Library's work fetch and TMDB's title fetch (a 404, or a Find answer with no movie, show or episode) raise `RecordNotFound` instead, which their autofills report as "no such record"; so does OMDb's `"Response": "False"` answer, except for a season, which reads as an empty listing. HTTP 5xx → warning `"… skipping retries"`, returns `None`. Comic Vine returns `None` on 401 (bad key). OMDb reads its 401 by the error text: `Request limit reached!` marks the day's quota spent, so no further request is made that Taipei day; anything else is a rejected key, reported as a failure. IGDB's 401 additionally **clears the cached token** so the next call refetches one. IGDB answers an unknown game id or slug with `200 []`, which `fetch_igdb_game` and `fetch_igdb_id_by_slug` raise as `RecordNotFound`; Steam's storefront raises `RecordNotFound` on a 404 or a `success: false` record; DLsite raises it on a 404 or `[]`. Their autofills report it as "no such record" ([IGDB](igdb.md), [Steam](steam.md#failures), [DLsite](dlsite.md)). HowLongToBeat's client raises `HLTBUnavailable` with a short reason on any failure ([HowLongToBeat](howlongtobeat.md)). |
| When the 5 attempts run out | Because `reraise=False`, tenacity raises its own `tenacity.RetryError`. Every `autofill_*` function in `app/services/domain/autofill.py` catches it, logs it and reports it with `fetch_failed`, so the other sources still run and the entry is reported as failed — see [A failed fetch](#a-failed-fetch). A source that answers 404 or 5xx without raising still reads as "nothing to fetch", except Tenrai, Comic Vine, Open Library, TMDB, OMDb, IGDB, Steam and DLsite, whose autofills report it - "no such record" for an unknown id, "unavailable" for a source that could not be asked. |

## Add-tab picker searches

Every Add tab can search the database Fill reads its type from, so the admin
picks the right record and the form stores its id and link. The routes and
the shared result shape are in [api.md](../api.md#add-tab-picker-searches);
this section is how the searches call out.

| Tab | Source | Search function | Request | Writes on pick |
| --- | --- | --- | --- | --- |
| anime | Tenrai | `search_mal_anime` | `GET /anime?q=&sfw=true` | `mal_id`, `mal_link`, then the [MAL prefill](tenrai.md#mal-prefill) |
| anime movie | Tenrai | `search_mal_anime_movie` | `GET /anime?q=&type=movie&sfw=true` and `&type=ona`, interleaved, duplicates dropped | `mal_id`, `mal_link`, then the [MAL prefill](tenrai.md#mal-prefill) |
| manga | Tenrai | `search_mal_manga` | `GET /manga?q=&sfw=true`, over-fetched, light novels and novels dropped | `mal_id`, `mal_link`, then the [MAL prefill](tenrai.md#mal-prefill) |
| book | Tenrai | `search_mal_novel` | `GET /manga?q=&type=lightnovel` and `&type=novel`, interleaved, duplicates dropped | `mal_id`, `mal_link`, then the [MAL prefill](tenrai.md#mal-prefill) |
| book | Open Library | `search_openlibrary_works` | `GET /search.json?q=&fields=key,title,subtitle,first_publish_year,author_name,cover_i` | `openlibrary_id`, `openlibrary_link` |
| person | Tenrai | `search_mal_people` | `GET /people?q=` | `mal_link`, MAL's native name into a blank `name_jp`, and its name in western order into a blank `name_en` - skipped with a warning when the person's four names would then be another person's |
| character | Tenrai | `search_mal_characters` | `GET /characters?q=` | `mal_link`, and the two names as for a person |
| person (IMDb picker) | TMDB | `search_tmdb_people(q, limit)` | `GET /search/person` | `imdb_link` (and a blank `name_en`), via `resolve_tmdb_person_imdb_id` |
| movie, TV show, cartoon | TMDB | `search_tmdb(q, limit, kinds)` | `GET /search/movie`, `/search/tv`, or `/search/multi` for cartoon (movie and TV results only) | `imdb_id`, `imdb_link`, via `resolve_tmdb_imdb_id` |
| comic | Comic Vine | `search_comicvine_volumes` | `GET /search/?resources=volume` | `comicvine_id`, `comicvine_link` |
| game, h-game | IGDB | `search_igdb_games` | `POST /v4/games` with `search "…";` | `igdb_id`, `igdb_link`, then a blank CN and JP name from `fetch_igdb_names` ([CN and JP names for a pick](igdb.md#cn-and-jp-names-for-a-pick)) |

**A search is not a Fill, so it does not retry.** Fill runs in the background
and can afford five attempts with exponential backoff; a search box has an
admin watching it, and a request that retries for half a minute and then
fails helps nobody. Every search function, through
`app/services/integrations/external_search.py`:

- makes **one** request with `SEARCH_TIMEOUT` (8 s), still through the
  service's rate limiter (and, for IGDB, its token cache);
- raises `ExternalSearchError` with a human message when the service is
  unreachable, answers with an error status or an unreadable body, or its key
  is not set. The route turns that into a **502** whose `detail` the picker
  shows. It never returns `[]` for a failure, because an empty list reads as
  "no such title";
- is wrapped in `cached_search`: a successful answer is kept for
  `CACHE_TTL_SECONDS` (ten minutes), keyed on the arguments with the query
  stripped and case-folded, up to `CACHE_MAX_ENTRIES` (256). Failures are not
  cached. Like the rate limiters, the cache is per-process memory.

Per source:

- **Tenrai** search is Jikan-compatible. Anime and manga searches send
  `sfw=true`, so Rx titles — the gated hentai and h-comic types, which have no
  MAL picker — never appear. MAL's `type` filter takes one value, so the manga
  picker over-fetches one unfiltered page and drops the two novel types, and
  the book picker (light novel and novel) and the anime movie picker (Movie
  and ONA) each make two requests and interleave them so neither type crowds
  the other out at a small limit. Each `link` is the record's
  `myanimelist.net` page, which the `MAL_*_ID_PATTERN`s parse back into
  `mal_id`.
- **Tenrai** also answers the [MAL prefill](tenrai.md#mal-prefill) for the picked
  record, under the same one-attempt rules.
- **TMDB** search results carry a TMDB id, not the IMDb id these rows are
  keyed by. Fetching `external_ids` for every result would cost ten requests
  per search against a 40-per-10-second budget, so `external_id` is a ref
  (`movie/603`, `tv/1399`) and only the picked result is resolved, by
  `resolve_tmdb_imdb_id` → `GET /{kind}/{id}/external_ids`. The ref is
  validated against `(movie|tv)/(\d+)` before any request, outside the cache.
- **TMDB people** stand in for an IMDb search, which IMDb does not offer. A
  row is `person/<id>` with the person's `name` as its title, a different
  `original_name` as `title_alt`, `known_for_department` as its detail and
  the `profile_path` thumbnail as its cover; only the picked one is resolved,
  by `resolve_tmdb_person_imdb_id` → `GET /person/{id}/external_ids`, to an
  IMDb name id (an `imdb_id` not starting `nm` counts as none). The ref is
  validated against `person/(\d+)` first.
- **Open Library**'s `link` is `https://openlibrary.org/works/OL…W`, which
  `extract_openlibrary_id` parses back into `openlibrary_id`.
- **Comic Vine** allows 200 requests an hour, so the comic picker searches on
  Enter rather than as the admin types, and a search with no hourly capacity
  left raises at once instead of waiting for the window, which could take the
  rest of the hour. `comicvine_id` is derived from `comicvine_link` only inside
  Fill, so the picker writes the id itself.
- **IGDB**'s `link` is the public `www.igdb.com/games/<slug>` page, which
  carries no id, so the picker writes `igdb_id` from `external_id`. The search
  also asks for `platforms.abbreviation` and `platforms.name`, shown as
  `detail`. The picked result's CN and JP names come from a second request,
  `GET /api/<game|h-game>/igdb-names/{igdb_id}` (`fetch_igdb_names`), under
  the same one-attempt rules but uncached: 404 when IGDB has no game with
  the id, 502 when it cannot be asked.

## Which pipeline calls which service

From `PIPELINES` in `app/services/pipelines/specs.py` (the runner loop itself is in [data-actions.md](../data-actions.md)):

| Pipeline key | ID extraction | Fill calls | Pause between entries | Services hit |
|---|---|---|---|---|
| `anime` | `apply_extract_mal_id_anime` | `autofill_anime_from_mal`, `autofill_from_anilist` | `MAL_PAUSE` (1 s) | Tenrai, AniList |
| `anime-movie` | `apply_extract_mal_id_anime` | `autofill_anime_movie_from_mal`, `autofill_from_anilist` | 1 s | Tenrai, AniList |
| `movie` | `apply_extract_imdb_id` | `autofill_movie_from_imdb`, for a movie with an `imdb_id` and an empty fillable column; TMDB is asked only while a TMDB column is empty, OMDb only while `imdb_rating` is, and the rating is fill-only. Bulk Replace selects every movie with an IMDb id or link, stalest `ratings_refreshed_at` first (never refreshed first), and asks both every time, OMDb within its daily quota | none | TMDB, OMDb |
| `tv-show` | `apply_extract_imdb_id` | `autofill_tv_show_from_imdb`, as movie; on TV (or with no airing type) the TV path, a `Special` routed by TMDB's Find to the movie, TV or episode path | none | TMDB (+ season on the TV path), OMDb (+ season on the TV path) |
| `cartoon` | `apply_extract_imdb_id` | `autofill_cartoon_from_imdb`, as movie, on every airing type: `TV` the TV path, `Movie` the movie path, `Special` and anything else routed by TMDB's Find | none | TMDB (+ season on the TV path, + the show for an episode), OMDb (+ season on the TV path) |
| `manga` | `apply_extract_mal_id_manga_book` | `autofill_manga_from_mal`, `autofill_from_anilist` | 1 s | Tenrai, AniList |
| `book` | `apply_extract_book_ids` (`apply_extract_mal_id_manga_book` then `apply_extract_openlibrary_id`) | `autofill_book_from_mal` + `autofill_from_anilist` when `mal_link` is present, else `autofill_book_from_openlibrary` alone (nothing for AniList to key on without a `mal_id`); Replace (bulk and single, `apply_single_replace_book`) routes the same way and also selects books linked only to Open Library | 1 s | Tenrai **or** Open Library, plus AniList on the Tenrai branch |
| `studio` | `apply_extract_mal_id_studio` | `autofill_studio_from_mal`; `fill_only`, so no Replace routes exist | 1 s | Tenrai |
| `person-mal` | `apply_extract_mal_id_person` (every person) | `autofill_person_from_mal`, for any person with a `mal_id` and a blank MAL-fillable column; `fill_only`, so no Replace routes exist | 1 s | Tenrai |
| `person-tmdb` | `apply_extract_imdb_id_person` (every person) | `autofill_person_from_tmdb`, for any person with an `imdb_id` and a blank `name_en`, `photo_file` or `gender`; runs after `person-mal`; `fill_only`, so no Replace routes exist | none | TMDB |
| `character` | `apply_extract_mal_id_character` | `autofill_character_from_mal`, for a character with a `mal_id` and a blank fillable column; identities are not walked; `fill_only`, so no Replace routes exist | 1 s | Tenrai |
| `comic` | `apply_extract_comicvine_id` | `autofill_comic_from_comicvine`; stops when `comicvine_rate_limiter.has_capacity()` is false; not in Fill All; no bulk Replace; the single Replace (Autofill button) runs the same fill; a fetch that returns nothing is reported as a failure | `COMICVINE_PAUSE` (1 s) | Comic Vine |
| `game` | `apply_extract_game_ids` (IGDB then Steam) | `autofill_igdb_id_from_link` (the id of an entry with only a public IGDB link, by its slug), `autofill_game_from_igdb` (no budget), then `autofill_game_from_steam` (`budget=steam_store_rate_limiter.has_capacity`; Fill writes the Metacritic score and progress only where empty), then `autofill_hltb_source` (the link and three times; Fill writes the times only where empty and skips an entry whose search missed, `hltb_missed_at`), then `autofill_cover_from_steam` and `autofill_cover_from_steam_header` while the cover is still empty; in Fill All; Replace (bulk and single) runs all six, IGDB fill-only, overwrites Steam's score and progress and HowLongToBeat's times, and retries a HowLongToBeat miss; a single Replace skips Steam with a warning when the storefront window has no room for the game | `STEAM_PAUSE` (0.5 s), plus HowLongToBeat's own 1 s spacing | IGDB (+ Twitch for the token), Steam, HowLongToBeat |
| `h-comic` | `apply_extract_mal_id_manga_book` | `autofill_h_comic_from_mal` - manga's record, the columns `h_comic` has; all fill-only; no AniList; in Fill All and Replace All, and Replace (`apply_single_replace_h_comic`) runs the same fetch | 1 s | Tenrai |
| `hentai` | `apply_extract_hentai_ids` (MAL, and the AniDB id from `anidb_link`, which nothing fetches) | `autofill_hentai_from_mal`; all fill-only; in Fill All; Replace (`apply_single_replace_hentai`) runs the same fetch | 1 s | Tenrai |
| `h-game` | as game | `_fill_h_game`: `autofill_h_game_from_dlsite`, then the IGDB slug lookup and game's IGDB and Steam autofills on the `h_game` table writing only what it has (IGDB's cover held back; IGDB writes no tag - an h-game's genre and theme are the gated, alias-free `H Game Genre` / `H Game Theme`, hand-entered, and DLsite writes no genre either), then `autofill_hltb_source` as game, then `autofill_cover_from_steam`, `autofill_game_cover_from_igdb` and `autofill_cover_from_steam_header` - the cover comes DLsite, Steam's capsule, IGDB, Steam's header (see [DLsite](dlsite.md)); in Fill All; Replace (`apply_single_replace_h_game`) runs the same order and also selects entries linked only to DLsite. `/api/h-game/search-igdb` is game's picker | `STEAM_PAUSE` (0.5 s) | DLsite, IGDB (+ Twitch), Steam (storefront and image CDN), HowLongToBeat |

Fill passes `force_replace_ratings=False` and AniList `overwrite=False`, so it writes a MAL, AniList or IMDb score or rank only where the entry has none. Bulk Replace (`_linked(...)`, and `_imdb_linked(...)` for the three IMDb-keyed types) re-fetches only entries that already have an external id or link, using the same autofill functions with `force_replace_ratings=True`. A run whose OMDb quota runs out does not fail the entries it could not rate: it says how many entries' ratings were not refreshed and lists them in the log ([TMDB and OMDb](tmdb-omdb.md#omdbs-daily-quota)). On the four AniList types the batched AniList fetch covers exactly the run's entries: the spec's `prime` hook runs once Fill has read ids from links and picked its queue, and once bulk Replace has selected its entries ([AniList](anilist.md)). Backup and Pull use Sheets only; the cover tools on the Calculate page touch local disk and, for missing covers, a Fill of each media entry whose file is gone ([Cover images](cover-images.md)).

## Known rough edges

Things the code does today that a reader might not expect. None is a documentation error — they are worth knowing before changing the code.

- A source that answers 404 or 5xx returns `None` without raising, so it is not reported: that entry reads as "nothing to fill" (see [Shared behaviour](#shared-behaviour)). Tenrai, Comic Vine, Open Library, TMDB, OMDb, IGDB, Steam and DLsite are the exceptions: their autofills report a fetch that returns nothing as a failure, "no such record" when the source has no record of the id and "unavailable" otherwise ([Tenrai](tenrai.md), [Comic Vine](comic-vine.md), [Open Library](open-library.md), [TMDB and OMDb](tmdb-omdb.md#failures), [IGDB](igdb.md), [Steam](steam.md#failures), [DLsite](dlsite.md)); HowLongToBeat reports a search that could not be made with its reason ([HowLongToBeat](howlongtobeat.md)). IGDB's own 404 still reads as "unavailable", since IGDB answers an unknown id with `[]`, not a 404. A TMDB season that is missing or down is not reported: the show's poster and runtime stand in for it. AniList reports a failed block per entry, but not a record it has none of.
- An entry a source never completes is picked by every Fill, at one request each: a 完結 manga or book MAL gives no total for, an anime movie MAL gives no duration, an entry AniList has no record of (or no rank for), a game HowLongToBeat has no time for. Accepted for now ([open-items.md](../open-items.md)).
- All rate limiters are per-process memory. OMDb's daily quota is the one count kept in the database instead, and it is per database: the box and the development machines may share one OMDb key without seeing each other's requests, so OMDb's own `Request limit reached!` answer is what stops a shared key. The IGDB **token** cache is per-process too, so N workers mean N Twitch token requests — harmless, since Twitch issues one per client-credentials grant regardless.
- IGDB company enrichment is not built: Fill links existing `studio` and `publisher` rows **by name only** and creates none, so a company IGDB names that is not on file is skipped, with a warning on the entry naming it, until someone adds it from the Studio or Publisher tab.
- `fetch_tmdb_data`'s retry wraps both TMDB calls, so a flaky details call costs an extra Find call per attempt.
- A Special's path (movie, TV or episode) is not stored, so each fetch asks Find again. TMDB often has no runtime for an episode, so a routed entry is not checked on `runtime_min` for Fill; otherwise every Fill would pick it.
- The single Replace (the Autofill button, the Add save, Save & Replace) asks OMDb only while an IMDb rating is empty, so it never refreshes a rating that is already filled; that is the bulk Replace's job.
- `fetch_openlibrary_work`'s `@retry` wraps all three calls (work, editions, authors), so a flaky author call re-runs the work and editions calls too on each attempt — the same shape as the `fetch_tmdb_data` note above.
- The docstring of `_status_code` in `sheets.py` says gspread `5.12.0` is pinned; `requirements.txt` pins `6.2.1`. The function handles both shapes, so behaviour is unaffected.
- DLsite's product JSON is undocumented: a change to its shape shows up as h-games that stop filling, logged, not as an error anywhere visible.
- HowLongToBeat's search is undocumented in the same way, and more fragile: its path and token handshake are read off the live site. A change shows up as games that stop gaining a HowLongToBeat link and times, each reported as `HowLongToBeat: fetch failed (<reason>)`. Its endpoint and token are per-process memory; a miss is stored on the entry (`hltb_missed_at`).
- Steam's library capsule is looked up at the unhashed CDN path only. Apps whose store assets sit under a hashed path answer 404 there, so their h-game cover falls through to IGDB, and a game IGDB has no cover for takes Steam's landscape header image instead - a cover of a different shape from the rest.
- MAL's `OAD` type maps to `"Other"` even though the app's own vocabulary has an `OAD` value.
- A single-entry Replace never primes AniList's cache; `anilist_record` fetches an id the cache does not hold on its own, which is also what covers an entry whose `mal_id` is first derived after a bulk run's prime.
