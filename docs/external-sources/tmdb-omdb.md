# TMDB and OMDb

Last verified: 2026-11-26

## TMDB

TMDB (The Movie Database) is reached through its **Find** endpoint, so the lookup key is the IMDb ID, not a TMDB ID.

| Item | Value |
|---|---|
| Auth | `api_key` query parameter. |
| Rate limiter | `TMDbRateLimiter`: 40 requests per 10-second window, checked before **every** individual call. |
| Calls per `fetch_tmdb_data(imdb_id)` | 1. `GET /find/{imdb_id}?external_source=imdb_id` → first of `movie_results` else `tv_results`, giving `(tmdb_id, "movie"|"tv")`. 2. `GET /movie/{id}?append_to_response=credits` or `GET /tv/{id}`. The returned dict gets an extra `"_media_type"` key. |
| Season call | `fetch_tmdb_tv_season_data(tmdb_id, season_number)` → `GET /tv/{id}/season/{n}`. Has its own `@retry`. Called by the TV-show and TV-cartoon autofills after `fetch_tmdb_data`, with `season_number` from `_parse_season_number(season_part)` (`Season\s+(\d+)`, default `1`). |
| Retry scope | `@retry` sits on `fetch_tmdb_data` as a whole, so a retry after a failed details call re-runs the Find call too. |
| IMDb ID format | `imdb_id` is stored as the **string** `"tt…"` — `extract_imdb_id` in `app/utils/utils.py` matches `imdb\.com/title/tt(\d+)` and returns `f"tt{digits}"`. There is no integer column and no zero-padding. |
| Dates | `_convert_tmdb_date` → `app.utils.release_date.normalize`, so `"2008-07-18"` is stored as canonical ISO `2008-07-18` (the old `"JUL 2008"` form is gone). |
| Poster | `TMDB_IMAGE_BASE_URL = "https://image.tmdb.org/t/p/w500"` + `poster_path`. |

### Mapping — `map_tmdb_to_movie_data` (movie response with credits)

| TMDB field | Mapped key | Written to |
|---|---|---|
| `runtime` | `length_min` | `movies.length_min` (fill-only) |
| `release_date` | `release_date_usa` | `movies.release_date_usa` (fill-only); cartoon-as-movie writes it to `cartoons.release_date` |
| `credits.crew[job == "Director"].name` (first) | `director` | a `media_credit` row with role `director`, via `replace_credits`, **only if the movie has no director credit yet** (`credit_names(...)` empty). `movies` has no `director` column. |
| `poster_path` | `cover_image_url` | cover download |

### Mapping for `person` (TMDB) — `map_tmdb_to_person_data`

A person is reached through the same **Find** endpoint, by the IMDb **name** id: `extract_imdb_id_person` matches `imdb\.com/name/nm(\d+)` in `imdb_link` and stores the string `"nm…"` in `imdb_id`. `fetch_tmdb_person_data(imdb_id)` makes two throttled calls — `GET /find/{nm id}?external_source=imdb_id` → the first of `person_results`, then `GET /person/{id}` — under one `@retry`, as `fetch_tmdb_data` does for a title. No person result, a 404 or a 5xx is `None`.

| TMDB field | Column | Rule |
|---|---|---|
| `name` | `name_en` | Fill-only, and under the same **together-or-not-at-all** check as MAL's names: if the four names with this one filled would equal another person's (`uq_person_name`), it is skipped with a warning and the rest still lands. |
| `gender` | `gender` | Fill-only, and only `2` → `男` and `1` → `女` (`TMDB_PERSON_GENDERS`). `0` (not specified), `3` (non-binary) or a missing value write nothing: the person vocabulary is `男` / `女` / NULL, and neither of those has a value in it. |
| `profile_path` | `photo_file` | `TMDB_IMAGE_BASE_URL` + `profile_path`, downloaded by `download_cover_image(url, "staff", str(system_id))` when `cover_needs_download` says so — never over a photo MAL or an upload already supplied. |

Deliberately dropped: `biography`, `birthday`, `place_of_birth` and the rest — the person table has no columns for them.

`autofill_person_from_tmdb(person, db)` is fill-only for every column and **runs after the MAL fill** wherever both run: in Fill All (`person-mal` precedes `person-tmdb` in `PIPELINES`), on `POST` / `PUT /api/person` and on **Autofill & update** — so TMDB only ever fills what MAL left blank. It swallows and logs every failure, like the MAL one, and on `PUT` it runs only while a column it writes is blank (`has_missing_values_person_tmdb`: `name_en`, `photo_file`, `gender`). A person TMDB reports no gender for therefore stays eligible, at two requests per Fill run.

### Mapping — `map_tmdb_to_tv_show_data` / `map_tmdb_to_cartoon_data` (season response)

| TMDB field | Mapped key | Written to |
|---|---|---|
| `air_date` | `release_date` | `release_date` (fill-only) |
| `len(episodes)` | `ep_total` | `ep_total` (fill-only, and only when non-zero) |
| `poster_path` | `cover_image_url` | cover download; falls back to the **show-level** `poster_path` when the season has none |
| most common `episodes[].runtime` | `runtime_min` | `runtime_min` on a TV show (fill-only). On a cartoon **mapped but never written** — `autofill_cartoon_from_imdb` does not set the column, so it stays manual (falls back to show-level `episode_run_time[0]` inside the mapper). See [business-rules.md](../business-rules.md) § known gaps. |
| `air_date`, `episodes` | `_season_air_date`, `_episodes` | private; used by `_derive_tv_season_airing_status` |

A movie's `release_status` is **derived**, fill-only with `Not Released` counting as unfilled: TMDB's `release_date` on or before today → `"Released"`, else `"Not Released"`. A movie-cartoon's `airing_status` compares the same way (`<= today` → `"Finished Airing"`, else `"Not Yet Aired"`); TV / TV-cartoon use `_derive_tv_season_airing_status` — future season air date → `"Not Yet Aired"`, any episode missing a date or dated in the future → `"Airing"`, otherwise `"Finished Airing"`. Worked example: [notes/autofill-tv-show-example.md](../notes/autofill-tv-show-example.md).

## OMDb

OMDb is called for the one thing TMDB does not expose: IMDb ratings. A movie gets the title's. A TV show or TV cartoon entry is one season, so it gets two: the season's own in `imdb_rating`, and the whole show's in `imdb_series_rating`.

| Item | Value |
|---|---|
| Endpoint | `GET http://www.omdbapi.com/?i={imdb_id}&apikey={key}` (`fetch_omdb_data`); for a season, `GET …?i={imdb_id}&Season={n}&apikey={key}` (`fetch_omdb_season_data`), which lists the season's episodes, each with its own `imdbRating`. Both go through one `_fetch`, so they share the quota, the retries and the failure handling. |
| Rate limiter | `OMDbRateLimiter`: 1000 requests per 86400 s — a free-tier daily quota tracker. Because it is in-memory it only counts requests made by this process since it started. |
| Extra failure | A body with `"Response": "False"` (title not found) logs a warning and returns `None`. |
| Mapping | `map_omdb_to_movie_data`: `imdbRating` → `imdb_rating`, stripped string; `"N/A"` → `None`. `map_omdb_to_tv_data`: `imdbRating` → `imdb_series_rating`, and `season_rating(season listing)` → `imdb_rating` - the season's rule is `business-rules.md` §10c. |
| Season number | `_parse_season_number(season_part)`: the `N` of `Season N`, and 1 for anything else - the same number the TMDB season call uses. The season lookup is skipped when OMDb did not find the title, and a failed one leaves the season unrated rather than failing the autofill. |
| Write rule | **Overwrite**: every IMDb autofill sets `imdb_rating` and `imdb_series_rating` whenever the fetched value is not `None`, regardless of what was there. |

## IMDb orchestration (TMDB + OMDb together)

`app/services/integrations/imdb.py` — `fetch_imdb_data(imdb_id)` calls `fetch_tmdb_data` then `fetch_omdb_data`, each in its own `try/except`, so one source failing (including a `RetryError`) does not stop the other. It returns `{"tmdb_raw": …, "omdb_raw": …}` with `None` for whichever failed. `app/utils/imdb_utils.py` then merges: `map_imdb_to_movie_data`, `map_imdb_to_tv_show_data`, `map_imdb_to_cartoon_data` apply the TMDB mapper first and the OMDb mapper last (OMDb wins on the only overlapping key, `imdb_rating`).

Requests per entry: movies make 3 (Find, movie details, OMDb); TV shows and TV cartoons make 5 (plus TMDB's season call and OMDb's).

Cartoons route on `airing_type`: `"Movie"` takes the movie path, `"TV"` the season path, anything else is skipped entirely (`specs.py` also excludes them from Fill eligibility and from bulk Replace).
