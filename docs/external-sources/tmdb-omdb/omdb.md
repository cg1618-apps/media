# OMDb

Last verified: 2026-12-12

Which rating goes on which entry is [TMDB and OMDb](../tmdb-omdb.md#omdb); when OMDb is asked is [there too](../tmdb-omdb.md#when-each-source-is-asked).

## The client

| Item | Value |
|---|---|
| Endpoint | `GET http://www.omdbapi.com/?i={imdb_id}&apikey={key}` (`fetch_omdb_data`); for a season, `GET …?i={imdb_id}&Season={n}&apikey={key}` (`fetch_omdb_season_data`), which lists the season's episodes, each with its own `imdbRating`. Both go through one `_fetch`, so they share the quota, the retries and the failure handling. |
| Auth | `apikey` query parameter (`OMDB_API_KEY`). A missing key logs an error and returns `None`, which is reported as `unavailable`; no quota unit is claimed for it. |
| Quota | 1000 requests a Taipei day, counted in the database - see [The daily quota](#the-daily-quota). |
| Retry | The shared `@retry`, on `_fetch`. Each attempt claims its own quota unit, because each is a request OMDb counts. |
| Server error | A 5xx returns `None` without retrying. |
| Not found | A body with `"Response": "False"` (e.g. `Incorrect IMDb ID.`, `Series or season not found!`) raises `omdb.RecordNotFound`, not retried. |
| 401 | Read by its `Error` text: `Request limit reached!` is the spent quota (`QuotaSpent`); anything else - `Invalid API key!`, `No API key provided.` - raises `omdb.KeyRejected`, a real error. |
| Season number | `_parse_season_number(season_part)`: the `N` of `Season N`, and 1 for anything else - the same number the TMDB season call uses. |

## Mapping

- `map_omdb_to_movie_data`: `imdbRating` → `imdb_rating` as a number; `"N/A"` or anything else that is not a number → `None`.
- `map_omdb_to_tv_data`: `imdbRating` → `imdb_series_rating`, and `season_rating(season listing)` → `imdb_rating`, the mean of the season's rated episodes to one decimal.
  - Unrated (`N/A`) episodes are left out, and the mean is unweighted, since the season listing carries no vote counts.
  - When no episode is rated, a one-season show's own rating stands in; a season of a show with several seasons stays unrated rather than borrowing the show's rating.

## The daily quota

OMDb's key allows `OMDB_DAILY_LIMIT` (1000) requests a day. The count is kept in the database, in `external_api_usage` - one row per `(source, day)` with a `count` and a `spent` flag ([data-model.md](../../data-model.md)). OMDb is the only source counted.

- **The day is the Taipei day**: `taipei_day()` is the date of `get_taipei_now()`, the app's clock. A new Taipei day starts a new row and a fresh count.
- **Claiming.** Before every OMDb request `_fetch` calls `claim_request("OMDb", OMDB_DAILY_LIMIT)`: one `INSERT … ON CONFLICT (source, day) DO UPDATE SET count = count + 1 WHERE NOT spent AND count < limit RETURNING count`. A row back means the unit is claimed and the request is made; no row back means the day is spent, nothing is counted, and `_fetch` raises `QuotaSpent` without making a request. The decision is one statement, so concurrent claims cannot overshoot the limit.
- **Its own transaction.** `claim_request` and `mark_spent` open a session of their own (`api_usage._session`) and commit at once. The runner rolls an entry back when its fill crashes, and a request that was made is spent at OMDb whatever happens to the entry; counting it in the entry's transaction would un-count it.
- **OMDb's own answer.** A `401` `{"Response": "False", "Error": "Request limit reached!"}` means the key's day is spent: `mark_spent("OMDb")` sets `spent` on today's row (creating it if needed) and `QuotaSpent` is raised, so no further request is made until the Taipei day turns.
- **Per database, and why the 401 is the real stop.** Each database counts only its own requests. The box and the two development machines may use one OMDb key, and none of them sees the others' requests, so the local count is a lower bound on what the key has spent; OMDb also counts its day by its own clock, not Taipei's. The `Request limit reached!` answer is what actually stops requests on a shared key, and the counter is what keeps one database from running its own requests past the limit.
- **Not travelling.** `external_api_usage` is per-machine state. It is not a sheet tab (`SHEET_TABS` in `app/services/pipelines/tabs.py` lists its tabs explicitly), so Backup never writes it and Pull never restores it.

**When the day is spent**, no OMDb request is made and nothing sleeps:

- **In a Fill or a bulk Replace run** of Movie, TV Show or Cartoon the run **stops** before the next entry: the spec's `budget` (`_omdb_open` in `specs.py`) is False, and the entries left are named as skipped, in the closing message and under `skipped_rate_limit` in the `Partial` log row ([Fill](../../data-actions/fill.md)).
  - The entry during which the day ran out keeps TMDB's writes. Its ratings skip is recorded with `fetch_quota_spent("OMDb", "daily quota spent; ratings not refreshed")`, counted apart rather than failed.
  - The final message then adds `N entries' ratings were not refreshed - the OMDb daily quota is spent; their names are in the log.`, and the log row carries the names under `ratings_not_refreshed`.
- **On a single action** - the Autofill button, the Add page's save, Save & Replace (`POST /api/data-control/replace/{type}/{id}`) - the entry is saved with what TMDB returned, OMDb is skipped, and the answer is `200` with status `warning` and the reason `OMDb: daily quota spent; ratings not refreshed`.
