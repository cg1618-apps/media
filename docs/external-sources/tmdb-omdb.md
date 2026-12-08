# TMDB and OMDb

Last verified: 2026-12-08

Movies, TV shows and cartoons are keyed by their IMDb id (`imdb_id`, the string `"tt…"`). IMDb itself offers no API, so two sources stand in for it: **TMDB** supplies the dates, runtimes, episode counts, statuses and posters, and **OMDb** supplies the IMDb ratings, which TMDB does not carry. Both are reached by the IMDb id. This page covers each client, what each autofill asks for and when, the routing of a Special, OMDb's daily quota, and how a failure is reported.

The code: the HTTP clients are `app/services/integrations/tmdb.py` and `omdb.py`; the reporting fetch helpers the autofills call are `app/services/integrations/imdb.py`; the quota counter is `app/services/integrations/api_usage.py`; the mappers are `app/utils/tmdb_utils.py`, `omdb_utils.py` and `imdb_utils.py`; the autofills are `autofill_movie_from_imdb`, `autofill_tv_show_from_imdb` and `autofill_cartoon_from_imdb` in `app/services/domain/autofill.py`; the Fill and Replace wiring is the `movie`, `tv-show` and `cartoon` specs in `app/services/pipelines/specs.py`.

## TMDB

TMDB (The Movie Database) is reached through its **Find** endpoint, so the lookup key is the IMDb id, not a TMDB id.

| Item | Value |
|---|---|
| Auth | `api_key` query parameter (`TMDB_API_KEY`). A missing key logs an error and the fetch returns `None`, which the autofills report as `unavailable`. |
| Rate limiter | `TMDbRateLimiter`: 40 requests per 10-second window, in memory, checked before **every** individual call. |
| Retry | `fetch_tmdb_data` and `fetch_tmdb_tv_season_data` each carry tenacity's `@retry`: up to 5 attempts with exponential backoff (2-10 s), retried on a network error or a 429. The retry sits on `fetch_tmdb_data` as a whole, so a retry after a failed details call re-runs the Find call too. Once the attempts are spent tenacity raises `RetryError`. |
| Server error | A 5xx is **not** retried - a struggling server is not helped by five more requests - and returns `None`. |
| IMDb id format | `imdb_id` is stored as the **string** `"tt…"` - `extract_imdb_id` in `app/utils/utils.py` matches `imdb\.com/title/tt(\d+)` and returns `f"tt{digits}"`. There is no integer column and no zero-padding. |
| Dates | `_convert_tmdb_date` → `app.utils.release_date.normalize`, so `"2008-07-18"` is stored as canonical ISO `2008-07-18`. |
| Poster | `TMDB_IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"` + `poster_path`. |

### Find, and what `fetch_tmdb_data` returns

`fetch_tmdb_data(imdb_id)` makes two calls.

1. `GET /find/{imdb_id}?external_source=imdb_id`. Find answers in three lists, and `_find_tmdb_id` takes the first row of the first non-empty one in the order `FIND_KINDS` gives: **`movie_results`** (kind `movie`), then **`tv_results`** (kind `tv`), then **`tv_episode_results`** (kind `episode`). So when a movie and a show or an episode both come back, the movie wins, and a show wins over an episode. One IMDb id names one title, so two lists answering is rare; the order makes the outcome decided rather than accidental.
2. The details the kind needs: `GET /movie/{id}?append_to_response=credits` for a movie (the credits carry the director), `GET /tv/{id}` for a show, and for an episode `GET /tv/{show_id}` - the episode's **show**. Find's episode row already carries the episode's `air_date`, `runtime` and `show_id`; the show is fetched only for its poster, because the episode's own image (`still_path`) is a landscape still and covers are portrait.

The returned dict is the movie's or show's details, or for an episode Find's episode row with the show's details under `_show`. Every kind carries `_media_type` (`"movie"`, `"tv"` or `"episode"`).

The outcomes the callers tell apart:

| Outcome | Raised / returned |
|---|---|
| TMDB has the title | the dict above |
| Find answers 404, or answers with all three lists empty, or the details call answers 404 | `tmdb.RecordNotFound` - not retried, since asking again cannot change the answer |
| A 5xx on any call, or no `TMDB_API_KEY` | `None` |
| A 429 or a network error on every attempt | tenacity's `RetryError` |

### Season call

`fetch_tmdb_tv_season_data(tmdb_id, season_number)` → `GET /tv/{id}/season/{n}`, with its own `@retry`. It is made on the TV path only, after `fetch_tmdb_data`, with `season_number` from `_parse_season_number(season_part)` - the `N` of `Season\s+(\d+)`, and `1` for anything else. A season TMDB does not have (404) and a 5xx both return `None`; the show's own poster and runtime then stand in for the season's.

### Mapping

**Movie** - `map_tmdb_to_movie_data` (movie response with credits), used by the Movie autofill:

| TMDB field | Mapped key | Written to |
|---|---|---|
| `runtime` | `length_min` | `movies.length_min` (fill-only) |
| `release_date` | `release_date_usa` | `movies.release_date_usa` (fill-only) |
| `credits.crew[job == "Director"].name` (first) | `director` | a `media_credit` row with role `director`, via `replace_credits`, **only if the movie has no director credit yet** (`credit_names(...)` empty). `movies` has no `director` column. |
| `poster_path` | `cover_image_url` | cover download |

**Movie path of a season-shaped entry** - `map_tmdb_movie_to_entry_data`, for a Movie cartoon and for a Special that Find calls a movie (cartoon or TV show):

| TMDB field | Mapped key | Written to |
|---|---|---|
| `release_date` | `release_date` | `release_date` (fill-only) |
| `runtime` | `runtime_min` | `runtime_min` (fill-only; a `0` or missing runtime writes nothing) |
| `poster_path` | `cover_image_url` | cover download |

**TV path** - `map_tmdb_to_tv_show_data` / `map_tmdb_to_cartoon_data` on the season response, merged by `map_imdb_to_tv_show_data` with the show:

| TMDB field | Mapped key | Written to |
|---|---|---|
| `air_date` | `release_date` | `release_date` (fill-only) |
| `len(episodes)` | `ep_total` | `ep_total` (fill-only, and only when non-zero) |
| most common `episodes[].runtime` | `runtime_min` | `runtime_min` (fill-only); falls back to the show's `episode_run_time[0]` when the season's episodes carry none |
| `poster_path` | `cover_image_url` | cover download; falls back to the **show-level** `poster_path` when the season has none |
| `air_date`, `episodes` | `_season_air_date`, `_episodes` | private; read by `_derive_tv_season_airing_status` |

**Episode path** - `map_tmdb_episode_to_entry_data`, for a Special that Find calls an episode:

| TMDB field | Mapped key | Written to |
|---|---|---|
| `air_date` (the episode's) | `release_date` | `release_date` (fill-only) |
| `runtime` (the episode's) | `runtime_min` | `runtime_min` (fill-only) when TMDB gives one; TMDB often leaves an episode's runtime empty, and then nothing is written |
| `_show.poster_path` | `cover_image_url` | cover download - the show's poster, never the episode's still |

The episode path writes no status and no episode count: an episode has neither.

**Statuses.** A movie's `release_status` is derived, fill-only with `Not Released` counting as unfilled: TMDB's `release_date` on or before today (the server's date) → `"Released"`, else `"Not Released"`. On the movie path of a season-shaped entry, `airing_status` is derived the same way and fill-only: on or before today → `"Finished Airing"`, else `"Not Yet Aired"`; no date writes nothing (`_status_from_date`). On the TV path `_derive_tv_season_airing_status` decides it: a season air date in the future → `"Not Yet Aired"`, any episode with no date or a future date → `"Airing"`, otherwise `"Finished Airing"`. Worked example: [notes/autofill-tv-show-example.md](../notes/autofill-tv-show-example.md).

### Person (TMDB) - `map_tmdb_to_person_data`

A person is reached through the same **Find** endpoint, by the IMDb **name** id: `extract_imdb_id_person` matches `imdb\.com/name/nm(\d+)` in `imdb_link` and stores the string `"nm…"` in `imdb_id`. `fetch_tmdb_person_data(imdb_id)` makes two throttled calls - `GET /find/{nm id}?external_source=imdb_id` → the first of `person_results`, then `GET /person/{id}` - under one `@retry`, as `fetch_tmdb_data` does for a title. No person result, a 404 or a 5xx is `None`.

| TMDB field | Column | Rule |
|---|---|---|
| `name` | `name_en` | Fill-only, as MAL's names are (`_fill_person_names`). Names are not unique, so it is written even when the four names then equal another person's. |
| `gender` | `gender` | Fill-only, and only `2` → `男` and `1` → `女` (`TMDB_PERSON_GENDERS`). `0` (not specified), `3` (non-binary) or a missing value write nothing: the person vocabulary is `男` / `女` / NULL, and neither of those has a value in it. |
| `profile_path` | `photo_file` | `TMDB_IMAGE_BASE_URL` + `profile_path`, downloaded by `download_cover_image(url, "staff", str(system_id))` when `cover_needs_download` says so - never over a photo MAL or an upload already supplied. |

Deliberately dropped: `biography`, `birthday`, `place_of_birth` and the rest - the person table has no columns for them.

`autofill_person_from_tmdb(person, db)` is fill-only for every column and **runs after the MAL fill** wherever both run: in Fill All (`person-mal` precedes `person-tmdb` in `PIPELINES`) and on **Autofill & update** (`POST /api/person/{id}/autofill`, which the Add page after its save and Modify's Save & Replace also call) - so TMDB only ever fills what MAL left blank. No save fetches. A failure is logged and reported in the autofill answer's `autofill_warnings`. Fill selects a person while a column TMDB writes is blank (`has_missing_values_person_tmdb`: `name_en`, `photo_file`, `gender`). A person TMDB reports no gender for therefore stays eligible, at two requests per Fill run.

## OMDb

OMDb is called for the one thing TMDB does not expose: IMDb ratings. A movie, a Movie cartoon and a Special on the movie or episode path get the title's own rating in `imdb_rating`. An entry on the TV path is one season, so it gets two: the season's own in `imdb_rating`, and the whole show's in `imdb_series_rating`.

| Item | Value |
|---|---|
| Endpoint | `GET http://www.omdbapi.com/?i={imdb_id}&apikey={key}` (`fetch_omdb_data`); for a season, `GET …?i={imdb_id}&Season={n}&apikey={key}` (`fetch_omdb_season_data`), which lists the season's episodes, each with its own `imdbRating`. Both go through one `_fetch`, so they share the quota, the retries and the failure handling. |
| Auth | `apikey` query parameter (`OMDB_API_KEY`). A missing key logs an error and returns `None`, which is reported as `unavailable`; no quota unit is claimed for it. |
| Quota | `OMDB_DAILY_LIMIT = 1000` requests a Taipei day, counted in the database - see [OMDb's daily quota](#omdbs-daily-quota) below. There is no in-memory limiter and nothing ever sleeps for the quota. |
| Retry | tenacity's `@retry` on `_fetch`: up to 5 attempts with exponential backoff, retried on a network error or a 429. Each attempt claims its own quota unit, because each is a request OMDb counts. |
| Server error | A 5xx returns `None` without retrying. |
| Not found | A body with `"Response": "False"` (e.g. `Incorrect IMDb ID.`, `Series or season not found!`) raises `omdb.RecordNotFound`, not retried. |
| 401 | Read by its `Error` text: `Request limit reached!` is the spent quota (`QuotaSpent`, see below); anything else - `Invalid API key!`, `No API key provided.` - raises `omdb.KeyRejected`, a real error. |
| Mapping | `map_omdb_to_movie_data`: `imdbRating` → `imdb_rating` as a number; `"N/A"` or anything else that is not a number → `None`. `map_omdb_to_tv_data`: `imdbRating` → `imdb_series_rating`, and `season_rating(season listing)` → `imdb_rating` - the mean of the season's rated episodes to one decimal, with a one-season show's rating standing in when no episode is rated; the full rule is `business-rules.md` §10c. |
| Season number | `_parse_season_number(season_part)`: the `N` of `Season N`, and 1 for anything else - the same number the TMDB season call uses. |

## When each source is asked

Each IMDb-keyed autofill asks TMDB and OMDb **separately**, and each only when it has something to fill. The decision is in the autofill, not the client: `autofill_movie_from_imdb` for a movie, `_autofill_season_entry` for a TV show and a cartoon.

**TMDB is asked** when a TMDB-filled column is empty, or the cover file is missing (`cover_needs_download`: no cover, or the entry's own downloaded file is gone from this machine):

| Entry | TMDB-filled columns checked |
|---|---|
| Movie (`_movie_needs_tmdb`) | `length_min`, `release_date_usa` (empty or short of a day), the director credit, and `release_status` when it is empty or `Not Released` - TMDB's date is what moves a movie on from Not Released, so that status counts as unfilled |
| TV path (TV show on TV or with no airing type, cartoon on TV) | `release_date`, `ep_total`, `runtime_min`, `airing_status` |
| Movie path (cartoon on Movie) | `release_date`, `runtime_min`, `airing_status` |
| Routed (a Special, see below) | `release_date`, `runtime_min` - the columns every path fills, since the path is not known before TMDB answers |

**OMDb is asked** when an IMDb rating is empty: `imdb_rating` for a movie, a Movie cartoon and a routed entry; `imdb_rating` or `imdb_series_rating` on the TV path (and for a routed entry once TMDB has said it is a show).

**Who asks regardless.** The bulk Replace passes `always_fetch=True` (`apply_single_replace_*` with `bulk=True`): it asks TMDB for every selected entry, and OMDb for every selected entry within the daily quota, because refreshing a drifted rating is what it is for. Fill, the Autofill button, the Add page's save and Save & Replace all ask only when needed. So a complete entry costs a Fill nothing, and the Autofill button on an entry whose fields and ratings are all filled makes no request at all; to refresh a rating that is already filled, run the bulk Replace.

Requests per entry, when both sources are asked: a movie makes 3 (Find, movie details, OMDb title); an entry on the TV path makes 5 (Find, show, TMDB season, OMDb title, OMDb season); a routed Special makes 3 on the movie or episode path (the episode's second TMDB call is its show) and 5 on the TV path.

### Writes

- **TMDB's columns are fill-only everywhere**, Replace included: a value is written only where the column is empty, so a date or runtime typed by hand survives every run. The one exception is a date short of a day (`2001`, `2001-07`): TMDB's date completes it when the two agree on the year and any stored month, and never otherwise ([the date rule](../business-rules.md#5-missing-value-checks-that-drive-fill-checkingpy-utilspy)). Such a date also counts as empty when deciding whether TMDB is asked.
- **The IMDb ratings are fill-only in Fill and overwritten by Replace.** The `fill` of the three specs passes `force_replace_ratings=False`, so a rating lands only where the column is empty; the bulk Replace and the single Replace leave it `True`, so OMDb's value replaces what was stored. In both, a `None` never writes: OMDb's `N/A` maps to `None`, so an unrated title or season never blanks a rating already stored (`_write_rating`).
- **The cover** is downloaded only while `cover_needs_download` says so, never over an upload.
- **`ratings_refreshed_at`** (`movies`, `tv_shows`, `cartoons`) is set to `get_taipei_now()` whenever OMDb answered for the entry - in Fill and in Replace alike, and with `N/A` too, because the rating was asked for and IMDb has none yet. On the TV path it is set only when the title **and** the season both answered; a season OMDb does not have counts as an answer (it comes back as an empty listing, `{}`), a season skipped for the quota or lost to an error does not. It is not set when OMDb was not asked. The column is not shown in the UI; it orders the bulk Replace and travels in Backup / Pull.

## Routing a Special

**Cartoon on every airing type.** Fill, Replace and the Autofill button run on a cartoon of every airing type. The airing type decides the path when it can: `TV` takes the TV path, `Movie` the movie path. A **Special** - and any other airing type, or none - is routed by what TMDB's Find returns for its IMDb id: `movie_results` → the movie path, `tv_results` → the TV path, `tv_episode_results` → the episode path, the movie winning when several come back. A **TV show's** own `Special` airing type (`TV_SHOW_AIRING_TYPES`) is routed the same way; a TV show on `TV`, or with no airing type, takes the TV path.

| Path | TMDB writes (fill-only) | OMDb writes |
|---|---|---|
| Movie | `release_date`, `runtime_min`, `airing_status` (from the date), cover = the movie's poster | `imdb_rating` (the title's) |
| TV | `release_date`, `ep_total`, `runtime_min`, `airing_status` (from the season), cover = the season's poster, else the show's | `imdb_rating` (the season's), `imdb_series_rating` (the show's) |
| Episode | `release_date` (the episode's air date), `runtime_min` (the episode's, when TMDB gives one), cover = the **show's** poster | `imdb_rating` - OMDb for the episode's own IMDb id, which is the entry's `imdb_id` |

The path found is **not stored**: each fetch routes again, so an entry whose IMDb id is corrected takes the new title's path. When TMDB was not asked for a routed entry - its TMDB columns are full and only a rating is empty - or did not answer, OMDb's own `Type` decides the ratings instead: `series` takes the season's and the show's, anything else the title's.

**Fill eligibility of a Special** reads only the columns all three paths fill - `release_date`, `imdb_rating`, `cover_image_file` (`SPECIAL_FIELDS_TO_FILL`). `runtime_min` is left out on purpose: TMDB often has no runtime for an episode, and a column that can never be filled would keep the entry eligible on every Fill.

**Nothing found.** When Find returns nothing in any of the three lists, the entry's TMDB fetch is reported as `TMDB: fetch failed (no such record)` and nothing TMDB-filled is written; OMDb is still asked if a rating is empty.

## OMDb's daily quota

OMDb's key allows `OMDB_DAILY_LIMIT` (1000) requests a day. The count is kept in the database, in `external_api_usage` - one row per `(source, day)` with a `count` and a `spent` flag ([data-model.md](../data-model.md)). OMDb is the only source counted.

- **The day is the Taipei day**: `taipei_day()` is the date of `get_taipei_now()`, the app's clock. A new Taipei day starts a new row and a fresh count.
- **Claiming.** Before every OMDb request `_fetch` calls `claim_request("OMDb", OMDB_DAILY_LIMIT)`: one `INSERT … ON CONFLICT (source, day) DO UPDATE SET count = count + 1 WHERE NOT spent AND count < limit RETURNING count`. A row back means the unit is claimed and the request is made; no row back means the day is spent, nothing is counted, and `_fetch` raises `QuotaSpent` without making a request. The decision is one statement, so concurrent claims cannot overshoot the limit.
- **Its own transaction.** `claim_request` and `mark_spent` open a session of their own (`api_usage._session`) and commit at once. The runner rolls an entry back when its fill crashes, and a request that was made is spent at OMDb whatever happens to the entry; counting it in the entry's transaction would un-count it.
- **OMDb's own answer.** OMDb answers `401` with `{"Response": "False", "Error": "Request limit reached!"}` when the key's day is spent. That is read as the spent quota, not a bad key: `mark_spent("OMDb")` sets `spent` on today's row (creating it if needed) and `QuotaSpent` is raised, so no further request is made until the Taipei day turns. Any other 401 is a rejected key and stays an error (`KeyRejected`, reported as `OMDb: fetch failed (API key rejected)`).
- **Per database, and why the 401 is the real stop.** Each database counts only its own requests. The box and the two development machines may use one OMDb key, and none of them sees the others' requests, so the local count is a lower bound on what the key has spent; OMDb also counts its day by its own clock, not Taipei's. The `Request limit reached!` answer is what actually stops requests on a shared key, and the counter is what keeps one database from running its own requests past the limit.
- **Not travelling.** `external_api_usage` is per-machine state. It is not a sheet tab (`SHEET_TABS` in `app/services/pipelines/tabs.py` lists its tabs explicitly), so Backup never writes it and Pull never restores it.

**When the day is spent**, no OMDb request is made and nothing sleeps:

- **In a Fill or a bulk Replace run** of Movie, TV Show or Cartoon the run **stops**: the spec's `budget` (`_omdb_open` in `specs.py`, `api_usage.is_spent`) is False before the next entry, and the entries left are named as skipped - in the closing message and under `skipped_rate_limit` in the log row's details, which is `Partial` ([data-actions.md](../data-actions.md)). The entry during which the day ran out keeps TMDB's writes; its ratings skip is recorded with `fetch_quota_spent("OMDb", "daily quota spent; ratings not refreshed")`, counted apart rather than failed, the final message adds `N entries' ratings were not refreshed - the OMDb daily quota is spent; their names are in the log.`, and the log row carries the name under `ratings_not_refreshed`. Because the bulk Replace takes the stalest ratings first, the next day's run starts where this one stopped.
- **On a single action** - the Autofill button, the Add page's save, Save & Replace (`POST /api/data-control/replace/{type}/{id}`) - the entry is saved with what TMDB returned, OMDb is skipped, and the answer is `200` with status `warning` and the reason `OMDb: daily quota spent; ratings not refreshed`.

## Bulk Replace order

The bulk Replace of Movie, TV Show and Cartoon selects every entry with an `imdb_id` or an `imdb_link` (`_imdb_linked` in `specs.py`) and orders them by `ratings_refreshed_at` ascending with **never-refreshed (NULL) first**, then by `system_id`. A spent quota can end a run's rating refreshes part way, and without an order the next run would refresh the same head of the table again; with it, each run starts where the ratings are oldest. A Cartoon's bulk Replace takes every airing type.

## Failures

Every failure is caught inside the autofill and reported for the runner (`app/services/fetch_report.py`), so one source down never costs the entry what the other returned: a TMDB success with an OMDb failure keeps TMDB's writes, and the reverse. The fetch helpers in `app/services/integrations/imdb.py` do the reporting:

| Helper | Outcome | Reported as |
|---|---|---|
| `fetch_tmdb_title` | `RecordNotFound` | `TMDB: fetch failed (no such record)` |
| | `None` (5xx, no key) or `RetryError` | `TMDB: fetch failed (unavailable)` |
| `fetch_tmdb_season` | `RetryError` | `TMDB: fetch failed (unavailable)`; a 404 or 5xx season is `None` without a report, the show's poster and runtime standing in |
| `fetch_omdb_title` | `RecordNotFound` | `OMDb: fetch failed (no such record)` |
| | `None` (5xx, no key) or `RetryError` | `OMDb: fetch failed (unavailable)` |
| | `KeyRejected` | `OMDb: fetch failed (API key rejected)` |
| | `QuotaSpent` | not a failure: `fetch_quota_spent`, recorded once per entry |
| `fetch_omdb_season` | as the title, except `RecordNotFound`, which is the empty listing `{}` - OMDb answered that it has no such season | |

Any other exception inside an autofill is caught by its own handler and reported as `IMDb: fetch failed (<error>)`. A run counts an entry with a reported failure as failed but keeps and commits its writes; a single action answers `200` with status `warning` naming each reason ([data-actions.md](../data-actions.md)).

## Cover download

The Control Center's **Download missing covers** (`app/services/domain/covers.py`) fetches a movie's, TV show's or cartoon's cover from **TMDB alone**: OMDb carries no image, so it is never asked there and its quota is spent only on ratings. The poster is chosen as the autofill would choose it - a movie's poster, a TV-path season's poster (the show's when the season has none), and a Special routed by Find, an episode taking its show's poster. Every cartoon and TV show with an `imdb_id` has this source, whatever its airing type.

## Genres — `map_tmdb_source_values`

TMDB's genres are the one thing a movie, TV show or cartoon takes from it
through the alias layer ([systems/aliases.md](../systems/aliases.md)).
`_record_tmdb_values` reads `genres[].name` from whatever record TMDB
answered - the movie, the show, or for an episode its show (`_show.genres`),
since an episode carries none - and records each as a `source_value` of
source `tmdb`, kind `genre`, against the entry. TMDB has no themes, and OMDb
contributes nothing here.

Each value is resolved through the aliases for the entry's type and tagged -
into Genre Main, Genre Sub or Label, wherever its alias points - only into a
blank field under Fill (`additive_tags=False`), beside what the field holds
under Replace (the bulk Replace, the Autofill button, the Add page's save,
Save & Replace). A value no alias resolves is pending on the Alias Review
page; none is stored raw.

**TMDB is asked for a media entry without genres.** Outside the bulk
Replace, TMDB is asked only while it has an empty field to fill; a media
entry whose Genre Main, Genre Sub and Label are all empty and that has no
`tmdb` source value counts as having one (`needs_source_values`, in
`_movie_needs_tmdb` and `_autofill_season_entry`). Fill also selects such a
media entry (`fill_eligible`), so the first Fill records the genres of every
movie, TV show and cartoon with an IMDb id and empty genre fields; once its
values are settled and cleared, its filled fields keep it out.
