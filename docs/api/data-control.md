# Data Control — `/api/data-control`

Last verified: 2026-12-16

Every route needs `manage.pipelines` ([below](#every-route-on-apidata-control-and-apisystem-needs-one-thing)).

The per-type Fill / Replace routes are **generated** from `PIPELINES` (`app/services/pipelines/specs.py`) by `_register_fill_route` and `_register_replace_routes` in `app/routers/data_control.py`, so a new media type gets its routes by adding a spec, not a handler. Each spec yields `POST /fill/{key}` and `POST /replace/{key}/{entry_id}` always, and `POST /replace/{key}` (bulk) only when the spec has a `replace_select` — every type except comic.

**One pipeline lock.** A Fill or bulk Replace of one type, `/fill/all`, `/replace/all`, `/calculate/all` and `/calculate/review` share one PostgreSQL advisory lock (`claim_pipeline` in `app/services/pipelines/worker.py`), across every tab, account and process. Each is **409** before anything starts while another of them, a Pull or a Backup runs - `A Fill, Replace or Calculate is already running. …`, `A pull is running. Run this once it has finished.` or `A backup is running. Run this once it has finished.` - and a refused run writes nothing and logs no row. Two started at the same moment may both be refused. A single-entry Replace (`/replace/{key}/{entry_id}`, Autofill) takes no lock. A Backup and a Pull are refused by this lock too (below), except the Backup that ends Fill All / Replace All, which is part of that run.

**Calculate All after a Fill or Replace.** A Fill or bulk Replace of one type whose row is Success or Partial - a Replace with nothing linked included - ends with Calculate All, trigger `Auto`, on a worker of its own that inherits the run's lock and releases it when it ends. After the run's `success` (or `info`) event the stream sends `{status: "calculating"}`, then `{status: "calculated", message}` or `{status: "calculate_error", message}`. The worker never waits on the stream: a dropped connection (Force Stop, leaving the page) stops only the events.

## Clean — find and delete rows the sheet has forgotten

Pull only inserts and updates, so an entry deleted on one machine survives every
Pull on the other. Clean is the reviewed diff-and-delete that fixes that.
Full behaviour: [data-actions.md](../data-actions.md) section 8.

| Method | Path | Description |
| ------ | ---- | ----------- |
| `GET` | `/clean/scan` | Every local row the sheet no longer mentions, grouped by tab, each with its blast radius, timestamps and `public_id`. Read-only; writes no log row. Returns `last_backup_at` so the caller can tell a genuine orphan from a row created since the last Backup. A media entry of a gated type the caller cannot see is left out, and so is an anomaly naming one; `/clean/apply` re-scans unfiltered. A media entry's `blast_radius.deleted` counts `credits`, `tags`, `sources`, `content_labels`, `notes`, `memes`, `needs_work`, `order_steps`, `plan_rows`, `list_rows`, `relations`, `game_copies`, `book_units`, `ratings`, `cast_rows`, `image_attachments` and `cover_file` (1 when its cover file leaves the disk); `blast_radius.detached` counts `quotes`. **503** if any in-scope tab is unreadable, or has no data rows while its local table holds rows — a partial read is indistinguishable from "everything is orphaned". An empty tab over an empty local table is skipped. |
| `POST` | `/clean/apply` | Body `{"items": [{"tab", "system_id"}, ...]}`. Re-runs the scan and deletes only the named ids that are **still** candidates; the rest come back in `skipped` with a reason. Returns `{deleted, per_tab, skipped}`. **503** as above, in which case nothing is deleted. **409**, deleting nothing, while a Pull or a Backup runs; a Fill, Replace or Calculate does not refuse it. |

Both inherit the router's single gate, `manage.pipelines`. Clean is the one
route on the router where the access mode matters: the
scan report names every orphan in the database, including entries a narrow mode
conceals, and apply deletes by `system_id`. Both are reachable from any mode —
see [authorization.md](../authorization.md) for why that is accepted.

## Fill

| Method | Path                | Description                                                                  |
| ------ | ------------------- | ---------------------------------------------------------------------------- |
| `POST` | `/fill/anime`       | Fill missing metadata for all anime from Tenrai. Streams SSE progress.        |
| `POST` | `/fill/anime-movie` | Fill missing metadata for all anime movies from Tenrai. Streams SSE progress. |
| `POST` | `/fill/movie`       | Fill missing metadata for every movie with an IMDb id and an empty fillable column, from TMDB (only while a TMDB column is empty) and OMDb (only while the rating is empty); the rating is fill-only. Streams SSE progress. |
| `POST` | `/fill/tv-show`     | As `/fill/movie`, for TV shows; a Special routed by TMDB's Find. Streams SSE progress. |
| `POST` | `/fill/cartoon`     | As `/fill/movie`, for cartoons of every airing type; a Special routed by TMDB's Find. Streams SSE progress. |
| `POST` | `/fill/manga`       | Fill missing metadata for all manga from Tenrai. Streams SSE progress.        |
| `POST` | `/fill/book`        | Fill missing metadata for all books from Tenrai, or from Open Library for a book with no MAL link. Streams SSE progress. |
| `POST` | `/fill/comic`       | Fill missing volume label, release year, issue total, credits and cover for every comic with a `comicvine_id` and a blank column, from Comic Vine; stops when the hourly budget is spent and reports how many were left. Then options extraction. Not part of Fill All. Streams SSE progress. |
| `POST` | `/fill/game`        | Fill every game with an IGDB or Steam reference and something missing: the IGDB id from a public link's slug, IGDB (columns, credits, tags), Steam (prices, Metacritic score, progress), then the cover from IGDB, Steam's library capsule or Steam's header image, each only while it is empty. All fill-only. Streams SSE progress. |
| `POST` | `/fill/h-comic`     | Fill `serialization_status`, `release_date`, `end_date`, the cover and - on a finished (`完結`) KR entry - `ch_total` from Tenrai's manga record, for every h-comic with a MAL id that is missing one of them. All fill-only, 1 s between entries; then `run_sync_h_comic` (region clears over the whole table) and `run_sync_gated_labels`. Streams SSE progress. Part of Fill All. |
| `POST` | `/fill/h-game`      | Game's Fill on the h-game table, with DLsite first: DLsite (release date, studio, cover), the IGDB id from a public link's slug, IGDB (columns and the `studio` credit; no tag - the genre and theme are hand-entered), Steam (prices, achievements; the earned count only where empty), then `run_sync_game` and `run_sync_gated_labels`. Streams SSE progress. Part of Fill All. |
| `POST` | `/fill/hentai`      | Fill `airing_status`, `release_date`, `ep_total` and the cover (plus the Official site / Twitter reference rows) from Tenrai for every hentai with a MAL id that is missing one of the four, fill-only, 1 s between entries; then `run_sync_hentai` (system options) and `run_sync_gated_labels`. Streams SSE progress. Part of Fill All. |
| `POST` | `/fill/studio`      | Fill missing logo, MAL link, founding date, Japanese name and website for every studio that has a MAL id, from Tenrai's producers endpoint, then what is still missing - logo, IGDB link, founding date, website, countries - for every studio with an IGDB id or page link, from IGDB's company record. Fill-only; there is no `/replace/studio`. Streams SSE progress. |
| `POST` | `/fill/publisher`   | Fill missing logo, IGDB link, founding date, website and country for every publisher with an IGDB id or page link, from IGDB's company record. Fill-only; there is no `/replace/publisher`. Part of Fill All, right after studio. Streams SSE progress. |
| `POST` | `/fill/person-mal`  | Fill missing photo, MAL link, English, Japanese and alternate names for every person that has a MAL id, whatever their role, from Tenrai's people endpoint. Fill-only; there is no `/replace/person-mal`. Part of Fill All, before `person-tmdb`. Streams SSE progress. |
| `POST` | `/fill/person-tmdb` | Fill a missing English name, photo and gender (male or female only) for every person that has an IMDb id, from TMDB's person record found through `/find`. Fill-only, and run after `person-mal` in Fill All, so it fills only what MAL left blank; there is no `/replace/person-tmdb`. Streams SSE progress. |
| `POST` | `/fill/character`   | Fill missing photo, MAL link, English, Japanese and alternate names for every character that has a MAL id, from Tenrai's characters endpoint. Identities have no MAL link and are not filled. Fill-only; there is no `/replace/character`. Part of Fill All. Streams SSE progress. |
| `POST` | `/fill/all`         | Fill every type, then Calculate All (trigger `Auto`, its own run) and Backup, unless a type crashed; a failed Calculate fails the run and skips the Backup. Streams SSE progress. |

## Replace

| Method | Path                                    | Description                                                                          |
| ------ | --------------------------------------- | ------------------------------------------------------------------------------------ |
| `POST` | `/replace/anime`                        | Replace (overwrite) metadata for all anime that have a MAL ID. Streams SSE progress. |
| `POST` | `/replace/anime/{entry_id}`             | Replace metadata for a single anime entry by UUID. Returns JSON.                     |
| `POST` | `/replace/anime-movie`                  | Replace metadata for all anime movies that have a MAL ID. Streams SSE progress.      |
| `POST` | `/replace/anime-movie/{entry_id}` | Replace metadata for a single anime movie entry by UUID. Returns JSON.               |
| `POST` | `/replace/movie`                        | Replace for every movie with an `imdb_id` or `imdb_link`, the stalest `ratings_refreshed_at` first and never-refreshed ones before all: TMDB every time (its columns fill-only), OMDb every time within its daily quota (the IMDb rating overwritten when OMDb has one). Entries the spent quota left unrated are not failed; the final message counts them. Streams SSE progress. |
| `POST` | `/replace/movie/{entry_id}`             | The same for one movie - the Autofill button, the Add save, Save & Replace - except that each source is asked only while it has an empty column to fill; then the Movie Sync. Every type's single-entry Replace ends in its Sync, and a Sync that fails after the save keeps the fetched values and answers a warning naming it (`Sync: Movie failed: ...`), not an error. Returns JSON. |
| `POST` | `/replace/tv-show`                      | As `/replace/movie`, for every TV show with an IMDb id or link; a Special routed by TMDB's Find. Streams SSE progress. |
| `POST` | `/replace/tv-show/{entry_id}`         | As `/replace/movie/{entry_id}`, for one TV show, ending in the TV Show Sync. Returns JSON. |
| `POST` | `/replace/cartoon`                      | As `/replace/movie`, for every cartoon with an IMDb id or link, of any airing type; a Special (or any type other than TV and Movie) routed by TMDB's Find. Streams SSE progress. |
| `POST` | `/replace/cartoon/{entry_id}`         | As `/replace/movie/{entry_id}`, for one cartoon of any airing type. Returns JSON. |
| `POST` | `/replace/manga`                        | Replace metadata for all manga that have a MAL ID. Streams SSE progress.             |
| `POST` | `/replace/manga/{entry_id}`             | Replace metadata for a single manga entry by UUID. Returns JSON.                     |
| `POST` | `/replace/book`                         | Replace metadata for all books with a MAL id or link (from Tenrai and AniList) or, with no MAL link, an Open Library id or link (from Open Library, fill-only). Streams SSE progress. |
| `POST` | `/replace/book/{entry_id}`              | Replace metadata for a single book entry by UUID, routed as the bulk Replace. Returns JSON. |
| `POST` | `/replace/game`                         | Replace for every game with a `steam_appid`, `steam_link`, `igdb_id` or `igdb_link`: the IGDB id from a public link's slug, IGDB (fill-only), then Steam (overwrites the Metacritic score and the two progress columns; the list prices are fill-only). Stops cleanly when the Steam storefront budget is spent. Streams SSE progress. Part of Replace All. |
| `POST` | `/replace/game/{entry_id}`              | The same for one game — the detail page's Autofill button, the Add save, Save & Replace — then `run_sync_game`. When the Steam storefront window has no room for the game's four requests (one per region, plus the header-image fallback), Steam is skipped rather than waited for, and the answer is a warning (`Steam: storefront limit reached; try again later`). Returns JSON. |
| `POST` | `/replace/comic/{entry_id}`             | The detail page's Autofill button: one Comic Vine volume fetch for a comic with a `comicvine_id`, fill-only (`autofill_comic_from_comicvine`, as Fill Comic), then `run_sync_comic`. When the hourly Comic Vine budget is spent it sends nothing, rather than blocking for the hour, leaves the entry as saved and answers 200 with a warning. Returns JSON. |
| `POST` | `/replace/h-comic`                      | Replace for every h-comic with a `mal_id` or `mal_link`: the same Tenrai fields as Fill, still fill-only, so it completes what is blank and overwrites nothing. Streams SSE progress. Part of Replace All. |
| `POST` | `/replace/h-comic/{entry_id}`           | The same for one h-comic — the detail page's Autofill button — then the H-Comic Sync (`run_sync_h_comic`). Returns JSON. |
| `POST` | `/replace/h-game`                       | Game's Replace for every h-game with a `steam_appid`, `steam_link`, `igdb_id`, `igdb_link`, `dlsite_link_jp` or `dlsite_link_tw`: DLsite (fill-only), the IGDB slug lookup, IGDB (fill-only), then Steam, as for game. Streams SSE progress. Part of Replace All. |
| `POST` | `/replace/h-game/{entry_id}`            | The same for one h-game — the detail page's Autofill button, the Add save, Save & Replace — then the H-Game Sync (`run_sync_h_game`); Steam is skipped with a warning when the storefront window is spent, as for game. Returns JSON. |
| `POST` | `/replace/hentai`                       | Re-run Tenrai for every hentai that has a `mal_id` or `mal_link` - the same fill-only fields and reference rows, so it completes what is blank and overwrites nothing - then post-processing over every hentai and the Hentai Sync (`run_sync_hentai`). Streams SSE progress. |
| `POST` | `/replace/hentai/{entry_id}`            | The same for one hentai — the detail page's Autofill button: the Tenrai fetch, then the Hentai Sync (`run_sync_hentai`). Returns JSON. |
| `POST` | `/replace/all`                          | Replace every type, then Calculate All and Backup, as `/fill/all`. Streams SSE progress. |

**Single replace answers.** Every `/replace/<type>/{entry_id}` is the detail page's **Autofill & update**, and also what the Add page calls after a create and Modify's **Save & Replace** after a save. It answers **200** `{"status": "success", "message"}` when every source answered, or **200** `{"status": "warning", "message": "<name> saved, but: <reasons>", "warnings": [...]}` when a source failed or warned: the entry is saved with what the other sources wrote, and each reason reads like `"MAL: fetch failed (<detail>)"`, `"Comic Vine: hourly budget spent; try again later"` or `"OMDb: daily quota spent; ratings not refreshed"`. The errors are **404** for a missing entry and **500** when the replace itself raised; the router raises the code the status dict names in `status_code`, falling back to **400**.

**No bulk `/replace/comic`.** Comic Vine allows about 200 requests an hour, so a pass over every comic would not finish; Fill Comic is the bulk pass, and it stops when the budget is gone. There is no `execute_replace_comic` and no `/replace/comic` route — only the single-entry route above.

## Backup & Pull

| Method | Path               | Description                                                                                   |
| ------ | ------------------ | --------------------------------------------------------------------------------------------- |
| `POST` | `/backup`          | Backup entire DB to Google Sheets: every tab overwritten, every tab not on the list deleted, the `Backup Info` marker written first and last. Streams SSE progress (one event per tab, then `success`, `warning` - a tab skipped because its table is empty here and the sheet's tab is not - or `error`); **409** while another Backup, a Pull, or a Fill, Replace or Calculate runs. An empty `Media` table refuses the whole Backup (`error`, nothing written). The Backup finishes and logs even if the client disconnects. |
| `POST` | `/pull`            | Pull all tabs from Google Sheets in restore order, as upserts. Streams SSE progress (one `processing` event per tab, then Pull All's result dict as the last event - `status` `success`, or `warning` with `message` "Pull completed with warnings: …" - or `{status: "error", message}`, which is also the answer for a sheet whose last Backup started and did not complete); **409** while another Pull, a Backup, or a Fill, Replace or Calculate runs. A Pull that neither crashed nor left a tab unread - warnings included - is followed by Calculate All, trigger `Auto`, under the Pull's lock: one more `processing` event, `current_entry` `Calculate All`, then the result; a failed Calculate turns the result into a `warning` whose message ends `Calculate All failed: …`. A label or account tab skipped for want of `admin.authz` logs its own `Skipped` row under the run. The Pull finishes and logs even if the client disconnects. See [external-sources/google-sheets.md](../external-sources/google-sheets.md). |
| `GET`  | `/pull/areas`      | The areas `/pull/areas/{area}` takes, in the order the admin page offers them: `[{key, label, tabs}]` - the twelve entry types, `groups`, `orders`, `options`, `system-configs`, `seasonal`. A gated type's area is listed only for a session that may see the type. |
| `POST` | `/pull/areas/{area}` | Pull one area: its parent tabs whole, its own tabs, and its child tabs filtered to the rows that cite the area's rows. Streams SSE like `/pull`, and the result lists the `tabs` it pulled. An unknown area - a gated type's, for a session that may not see it - is **400** (`Unknown pull area: …`) before the stream begins; **409** as `/pull`. |

## Every route on `/api/data-control` and `/api/system` needs ONE thing

`require_manage_pipelines`. The caller's access mode is not consulted — 401
only when the role lacks the permission.

`manage.pipelines` is unscoped on the object axis: no pipeline filters by
label, field group or media type, so a pipeline reads the whole database and
writes the same complete sheet whatever mode the caller sits in, so a gate on
the mode would refuse requests without changing a byte of output.

The mode is consulted for what a REPORT names, never for whether a route
runs: the three structure checks (`/check/without-franchise`,
`/check/franchises-without-type`, `/check/empty-groups`), Values Not on Their
List (`/check/values-not-on-list`), the two count checks
(`/check/progress-above-total`, `/check/book-totals`), Order Steps Beyond
Their Total, Media Entries Without a Known Total, Single-Entry Groups, Find
Duplicates and the two game price checks, leave out a gated record the
caller's mode cannot see, so a list read by a narrowed session does not name
records it hides everywhere else. Every derivation still runs over the whole database.

The gate is at **router** level on both routers, not per handler, because most of
`data_control.py`'s routes are registered in a loop over `PIPELINES` rather
than declared — a per-handler gate would miss them silently.

---
