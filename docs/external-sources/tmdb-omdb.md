# TMDB and OMDb

Last verified: 2026-12-12

Movies, TV shows and cartoons are keyed by their IMDb id (`imdb_id`, the string `"tt…"`). IMDb itself offers no API, so two sources stand in for it: **TMDB** supplies the dates, runtimes, episode counts, statuses and posters, and **OMDb** supplies the IMDb ratings, which TMDB does not carry. Both are reached by the IMDb id.

The code:

- HTTP clients: `app/services/integrations/tmdb.py` and `omdb.py`; the reporting fetch helpers the autofills call: `imdb.py` beside them; the quota counter: `api_usage.py` beside them.
- Mappers: `app/utils/tmdb_utils.py`, `omdb_utils.py` and `imdb_utils.py`.
- Autofills: `autofill_movie_from_imdb`, `autofill_tv_show_from_imdb` and `autofill_cartoon_from_imdb` in `app/services/domain/autofill.py`.
- Fill and Replace wiring: the `movie`, `tv-show` and `cartoon` specs in `app/services/pipelines/specs.py`.

## Pages

| Page | Holds |
|---|---|
| [OMDb](tmdb-omdb/omdb.md) | the OMDb client, the rating mapping, the daily quota |

## TMDB

TMDB (The Movie Database) is reached through its **Find** endpoint, so the lookup key is the IMDb id, not a TMDB id.

| Item | Value |
|---|---|
| Auth | `api_key` query parameter (`TMDB_API_KEY`). A missing key logs an error and the fetch returns `None`, which the autofills report as `unavailable`. |
| Rate limiter | `TMDbRateLimiter`: 40 requests per 10-second window, in memory, checked before **every** individual call. |
| Retry | `fetch_tmdb_data` and `fetch_tmdb_tv_season_data` each carry the shared `@retry` ([Shared behaviour](README.md#shared-behaviour)). It sits on `fetch_tmdb_data` as a whole, so a retry after a failed details call re-runs the Find call too. |
| Server error | A 5xx is **not** retried - a struggling server is not helped by five more requests - and returns `None`. |
| IMDb id format | `imdb_id` is stored as the **string** `"tt…"` - `extract_imdb_id` in `app/utils/utils.py` matches `imdb\.com/title/tt(\d+)` and returns `f"tt{digits}"`. There is no integer column and no zero-padding. |
| Dates | `_convert_tmdb_date` → `app.utils.release_date.normalize`, so `"2008-07-18"` is stored as canonical ISO `2008-07-18`. |
| Poster | `TMDB_IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"` + `poster_path`. |

### Find, and what `fetch_tmdb_data` returns

`fetch_tmdb_data(imdb_id)` makes two calls.

1. `GET /find/{imdb_id}?external_source=imdb_id`. Find answers in three lists, and `_find_tmdb_id` takes the first row of the first non-empty one, in the order `FIND_KINDS` gives: **`movie_results`** (kind `movie`), **`tv_results`** (kind `tv`), **`tv_episode_results`** (kind `episode`). One IMDb id names one title, so two lists answering is rare; the order makes the outcome decided rather than accidental.
2. The details the kind needs:
   - a movie: `GET /movie/{id}?append_to_response=credits` (the credits carry the director);
   - a show: `GET /tv/{id}`;
   - an episode: `GET /tv/{show_id}`, the episode's **show**. Find's episode row already carries the episode's `air_date`, `runtime` and `show_id`; the show is fetched only for its poster, because the episode's own image (`still_path`) is a landscape still and covers are portrait.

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

**Statuses**, all judged against today, the server's date:

- A movie's `release_status` is fill-only with `Not Released` counting as unfilled: TMDB's `release_date` on or before today → `"Released"`, else `"Not Released"`.
- On the movie path of a season-shaped entry, `airing_status` is fill-only: a date on or before today → `"Finished Airing"`, else `"Not Yet Aired"`; no date writes nothing (`_status_from_date`).
- On the TV path `_derive_tv_season_airing_status` decides it: a season air date in the future → `"Not Yet Aired"`, any episode with no date or a future date → `"Airing"`, otherwise `"Finished Airing"`.

### Person (TMDB) - `map_tmdb_to_person_data`

A person is reached through the same **Find** endpoint, by the IMDb **name** id: `extract_imdb_id_person` matches `imdb\.com/name/nm(\d+)` in `imdb_link` and stores the string `"nm…"` in `imdb_id`. `fetch_tmdb_person_data(imdb_id)` makes two throttled calls - `GET /find/{nm id}?external_source=imdb_id` → the first of `person_results`, then `GET /person/{id}` - under one `@retry`, as `fetch_tmdb_data` does for a title. No person result, a 404 or a 5xx is `None`.

| TMDB field | Column | Rule |
|---|---|---|
| `name` | `name_en` | Fill-only. Names are not unique, so it is written even when the four names then equal another person's. |
| `gender` | `gender` | Fill-only, and only `2` → `男` and `1` → `女` (`TMDB_PERSON_GENDERS`). `0` (not specified), `3` (non-binary) or a missing value write nothing: the person vocabulary is `男` / `女` / NULL, and neither of those has a value in it. |
| `profile_path` | `photo_file` | `TMDB_IMAGE_BASE_URL` + `profile_path`, downloaded by `download_cover_image(url, "staff", str(system_id))` when `cover_needs_download` says so - never over a photo MAL or an upload already supplied. |

Deliberately dropped: `biography`, `birthday`, `place_of_birth` and the rest - the person table has no columns for them.

`autofill_person_from_tmdb(person, db)` is fill-only for every column and **runs after the MAL fill** wherever both run - in Fill All (`person-mal` precedes `person-tmdb` in `PIPELINES`) and on the person's `POST /api/person/{id}/autofill` - so TMDB only ever fills what MAL left blank. A failure is logged and reported in that route's `autofill_warnings`.

Fill selects a person while `name_en`, `photo_file` or `gender` is blank (`has_missing_values_person_tmdb`). A person TMDB reports no gender for therefore stays eligible, at two requests per Fill run.

## OMDb

OMDb is called for the one thing TMDB does not expose: IMDb ratings. A movie, a Movie cartoon and a Special on the movie or episode path get the title's own rating in `imdb_rating`. An entry on the TV path is one season, so it gets two: the season's own in `imdb_rating`, and the whole show's in `imdb_series_rating`. The client, the season mean and the quota are [their own page](tmdb-omdb/omdb.md).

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

Requests per entry, when both sources are asked:

| Path | Requests |
|---|---|
| Movie path: a Movie, a Movie cartoon, a routed Special | 3: Find, movie details, OMDb title |
| Episode path | 3: Find, the show, OMDb title |
| TV path | 5: Find, show, TMDB season, OMDb title, OMDb season |

### Writes

- **TMDB's columns are fill-only everywhere**, Replace included, so a date or runtime typed by hand survives every run. The one exception is a date short of a day, which an agreeing fuller date completes ([the date rule](../business-logic/D4-autofill-fill-and-replace.md#fill-per-type)); such a date also counts as empty when deciding whether TMDB is asked.
- **The IMDb ratings are fill-only in Fill and overwritten by Replace**, bulk and single: the three specs' `fill` passes `force_replace_ratings=False`. In both, a `None` never writes, so an unrated title or season (OMDb's `N/A`) never blanks a rating already stored (`_write_rating`).
- **The cover** is downloaded only while `cover_needs_download` says so, never over an upload.
- **`ratings_refreshed_at`** (`movies`, `tv_shows`, `cartoons`) is set to `get_taipei_now()` whenever OMDb answered for the entry, in Fill and Replace alike.
  - `N/A` counts as an answer, because the rating was asked for and IMDb has none yet.
  - On the TV path it is set only when the title **and** the season both answered. A season OMDb does not have counts as an answer (an empty listing, `{}`); a season skipped for the quota or lost to an error does not.
  - It is not set when OMDb was not asked.
  - The column is not shown in the UI; it orders the [bulk Replace](#bulk-replace-order) and travels in Backup / Pull.

## Routing a Special

Fill, Replace and the Autofill button run on a cartoon of every airing type, and the airing type decides the path when it can: a cartoon's `TV` takes the TV path and `Movie` the movie path; a TV show on `TV`, or with no airing type, takes the TV path.

A **Special** (a cartoon's or a TV show's), and a cartoon of any other airing type or none, is routed by what TMDB's Find returns for its IMDb id. What TMDB writes on each path is under [Mapping](#mapping); OMDb writes:

| Find returns | Path | OMDb writes |
|---|---|---|
| `movie_results` (wins when several come back) | Movie | `imdb_rating` (the title's) |
| `tv_results` | TV | `imdb_rating` (the season's), `imdb_series_rating` (the show's) |
| `tv_episode_results` | Episode | `imdb_rating` - OMDb for the episode's own IMDb id, which is the entry's `imdb_id` |

The path found is **not stored**: each fetch routes again, so an entry whose IMDb id is corrected takes the new title's path. When TMDB was not asked for a routed entry - its TMDB columns are full and only a rating is empty - or did not answer, OMDb's own `Type` decides the ratings instead: `series` takes the season's and the show's, anything else the title's.

**Fill eligibility of a Special** reads only the columns all three paths fill - `release_date`, `imdb_rating`, `cover_image_file` (`SPECIAL_FIELDS_TO_FILL`). `runtime_min` is left out on purpose: TMDB often has no runtime for an episode, and a column that can never be filled would keep the entry eligible on every Fill.

**Nothing found.** When Find returns nothing in any of the three lists, the entry's TMDB fetch is reported as `TMDB: fetch failed (no such record)` and nothing TMDB-filled is written; OMDb is still asked if a rating is empty.

## OMDb's daily quota

OMDb's key allows 1000 requests a day. They are counted in the database by the Taipei day, and OMDb's own `Request limit reached!` answer also marks the day spent. Once it is spent no request is made and nothing sleeps: a Fill or bulk Replace of Movie, TV Show or Cartoon stops and names the entries left, and a single action saves what TMDB returned and warns. The count, its rules and the messages: [OMDb](tmdb-omdb/omdb.md#the-daily-quota).

## Bulk Replace order

The bulk Replace of Movie, TV Show and Cartoon (a cartoon of any airing type) selects every entry with an `imdb_id` or an `imdb_link` (`_imdb_linked` in `specs.py`) and orders them by `ratings_refreshed_at` ascending with **never-refreshed (NULL) first**, then by `system_id`. A spent quota can end a run part way, and without an order the next run would refresh the same head of the table again; with it, each run starts where the ratings are oldest.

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

The Control Center's **Download missing covers** re-runs a movie's, TV show's or cartoon's Fill, so OMDb is asked as Fill asks it, and a spent OMDb day stops the download for those three types as it stops Fill ([Cover images](cover-images.md#download-missing-covers)).

## Genres — `map_tmdb_source_values`

TMDB's genres go through the alias layer; the rules are
[systems/aliases.md](../systems/aliases.md). `_record_tmdb_values` reads
`genres[].name` from whatever record TMDB answered - the movie, the show, or
for an episode its show (`_show.genres`), since an episode carries none - and
records each as a `source_value` of source `tmdb`, kind `genre`. TMDB has no
themes, and OMDb contributes nothing here.

**TMDB is asked for a media entry without genres**, even when its columns are
full: one whose Genre Main, Genre Sub and Label are all empty and that has no
`tmdb` source value counts as having an empty field (`needs_source_values`, in
`_movie_needs_tmdb` and `_autofill_season_entry`), and Fill selects it
([when Fill asks for genres](../systems/aliases.md#tagging-fill-and-replace)).
