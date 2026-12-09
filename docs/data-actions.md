# Data actions (admin Data Control)

Last verified: 2026-12-09

## What this is for

The admin Data Control page is where the whole database gets maintained in bulk: **Backup** copies every table to Google Sheets, **Pull** restores tables from those sheets, **Fill** fetches missing metadata from the external APIs, **Replace** re-fetches metadata and overwrites what is there, **Calculate All** re-runs every derivation, and a few smaller actions maintain cover images and list duplicates and other records worth a look. What each action does, as rules and steps, is [D2](business-logic/D2-will-create-reviewable-results.md) to [D7](business-logic/D7-running-and-logging.md); this page is the code behind it: functions, locks, log rows, SSE events and routes. Tables are [data-model.md](data-model.md); the external services are [external-sources/README.md](external-sources/README.md).

Code map:

| File | Owns |
|---|---|
| `app/routers/data_control.py` | every `/api/data-control/...` route |
| `app/services/pipelines/runner.py` | the one Fill / Replace loop (`run_fill`, `run_replace`, `run_replace_single`, `run_all`) and the SSE messages |
| `app/services/pipelines/specs.py` | `PIPELINES` — what varies per media type (`PipelineSpec`) |
| `app/services/pipelines/fill.py`, `replace.py` | named entry points (`execute_fill_anime`, `execute_replace_single_movie`, ...) bound to a spec |
| `app/services/pipelines/tabs.py` | `SHEET_TABS` — the one registry of sheet tabs, in restore order |
| `app/services/pipelines/worker.py` | the advisory locks Backup, Pull and the pipeline lock hold (`claim`, `claim_pipeline`, `refuse_while_sheet_busy`, every lock key) and the worker thread they run on (`start_worker`) |
| `app/services/pipelines/auto_calculate.py` | `run_auto_calculate` — Calculate All started by a Fill, Replace or Pull, logged `Auto` |
| `app/services/pipelines/backup.py` | `execute_backup`, `start_backup` |
| `app/services/pipelines/marker.py` | the Backup Info marker: its format and Pull's check of it |
| `app/services/pipelines/areas.py` | the areas an area Pull restores, and how each filters its child tabs |
| `app/services/pipelines/clean.py` | `scan_orphans`, `count_orphans`, `apply_clean` — the diff against the sheet, its list-only count, and the reviewed delete |
| `app/services/pipelines/pull.py` | `execute_pull_specific`, `execute_pull_all`, `execute_pull_area`, `start_pull` |
| `app/services/calculation.py` | `run_calculate_all` and the cover-image bulk actions |
| `app/utils/data_control_utils.py` | `log_data_control` (the audit row) and `log_deleted_record` |

All routes need **one** gate, declared on the router: `Depends(require_manage_pipelines)` — may this account run pipelines. The session's access mode is not consulted, so `admin` and `super` run pipelines from whatever mode they are in. Router level rather than per handler, because most of these routes are registered in a loop over `PIPELINES` and a per-handler gate would miss them silently.

---

## Which runs refuse which

Rules: [D7](business-logic/D7-running-and-logging.md#which-runs-are-refused-while-another-runs).

Every refusal is a **409** before the run starts: nothing is written and no log row is added. The page shows it as a yellow toast.

| Started | Refused while running | Lock |
|---|---|---|
| Backup (manual Push All Data, and the nightly job) | Backup, Pull, Fill, Replace or Calculate | `BACKUP_LOCK_KEY`; see [google-sheets.md](external-sources/google-sheets.md) |
| Pull (all, or an area) | Pull, Backup, Fill, Replace or Calculate | `PULL_LOCK_KEY` |
| Fill or bulk Replace of one type, Fill All, Replace All, Calculate All, Calculate & Review | Fill, Replace or Calculate, Pull, Backup | `PIPELINE_LOCK_KEY` (`claim_pipeline`) |
| Clean Orphans' delete (`/clean/apply`) | Pull, Backup | none held: `refuse_while_sheet_busy` only looks |

- Each lock is a PostgreSQL session-level advisory lock on a connection of its own, so it holds across every tab, account and process - the nightly Backup job included - and PostgreSQL drops it with the connection if the process dies.
- A run takes its own lock first and then looks at the ones it may not overlap, so of two started at the same moment each may see the other and both are refused; neither proceeds unchecked.
- A run started by another is part of it and is not refused by that run's lock. The Backup ending Fill All / Replace All takes the Backup lock, but not the pipeline lock's refusal (`execute_backup(..., part_of_run=True)`); the Calculate All after a Fill, Replace or Pull takes no lock at all (section 6).
- Refused by a Fill, Replace or Calculate, a Backup says "A fill, replace or calculation is running. Back up once it has finished." and a Pull "… Pull once it has finished." The nightly job's refusal fails that night's run with the same message, and nothing is written.
- `pipeline_run()` in `data_control.py` holds the pipeline lock for a request that runs to its end inside it (Calculate All, Calculate & Review); a streamed Fill or Replace holds it in a `StreamLock` (`runner.py`) released when the stream ends - or handed to the Calculate All it starts.
- A single-entry Replace (Autofill, Save & Replace, the Add save) takes no lock.

---

## 1–3. Backup and Pull

Backup, the sheet tab registry and Pull - what each writes and reads, the
Backup Info marker, the restore order, the area Pull and every report and
log row - are [external-sources/google-sheets.md](external-sources/google-sheets.md).

---

## 4. Fill (fetch what is missing)

Steps and pick rules: [D4](business-logic/D4-autofill-fill-and-replace.md#fill-per-type). `run_fill(spec, db, request, ...)` in `runner.py` is an SSE generator. What varies per type comes from `PIPELINES[key]` in `specs.py`.

Steps:

1. If the spec has `pre_run`, run it first — game and h-game use it to drop the cached Steam library. Load every row of `spec.model`. If the spec has `extract_id`, run it on **every** entry (parse the MAL / IMDb / Comic Vine / IGDB id out of the pasted link) and commit.
2. Queue = entries where `spec.fill_eligible(db, entry)` is true. Eligibility is Fill's own per-type logic and is separate from the data completeness tier: it does not read the tier, though both count a date short of a day as not filled and neither counts a field marked Does not exist as empty ([D4](business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type)). Empty queue → one progress message `"No entries need filling."`. If the spec has `prime` and the queue is not empty, it runs with the queue - anime, anime-movie, manga and book use it to fetch the queued entries' AniList records in blocks of 50 (`prime_anilist_cache`, see [external-sources/anilist.md](external-sources/anilist.md)), so an id first read from a link in step 1 is in the batch and nothing outside the queue is asked for.
3. Per queued entry: check the client is still connected; if `spec.budget` exists and returns `False` - the source's rate limit is used up - stop and keep the names of every entry not yet reached as skipped; emit progress with the entry's `display_name`; run `spec.fill` in a worker thread (`run_in_threadpool`, so the event loop and other requests stay alive during the synchronous `requests` calls) inside a fetch report (`collecting`, `app/services/fetch_report.py`) and commit. An entry whose fill raised is rolled back, logged and its `display_name` kept with the error as its reason. An entry whose sources reported a failure (`fetch_failed`, recorded by an autofill that caught its source's exception) keeps what the other sources wrote - it is committed - and is counted failed with those reasons; a warning alone (`fetch_warning`) does not fail it. The run continues either way. The fetch runs inside `marked_fields_kept`, which puts back whatever it wrote into a field marked Does not exist, so a marked field is never written ([R3](business-logic/R03-data-completeness.md#does-not-exist-mark)); the single Replace runs the same way. Then `asyncio.sleep(spec.fill_sleep)` if set.
4. Emit `"Running post-processing..."` and run the type's post-processing (`spec.post_process`, every media type has one) on **every** media entry of the type, not just the queue, then commit. One that raises is logged and skipped.
5. Run each `fill_after` step in order, emitting its message first, and commit after each. The last is always the type's Sync (`"Sync: {label}..."`). Under Fill All a Sync leaves its Tag scopes part to the run, which adds them once after the last type.
6. Log `Fill` / `Fill {label}` with `rows_updated` = entries filled and `started_at` = when the run began. The status is `Success`, or `Partial` when some entries failed and some filled, or `Failed` when every entry it tried failed; failed entries are counted in `rows_failed`, and `details_json` holds `{"failed": [names], "reasons": {name: [reasons]}, "warnings": {name: [warnings]}}` - `failed` and `reasons` when an entry failed, `warnings` when a source warned. A reason reads `"<source>: fetch failed (<detail>)"`. An entry whose OMDb request was skipped because the day's OMDb quota is spent (`fetch_quota_spent`) is not failed: it counts as filled when nothing else failed, and its name goes under `"ratings_not_refreshed"` in `details_json`. Entries a used-up rate limit skipped are named under `"skipped_rate_limit"` in `details_json`, and make the status `Partial` even when nothing failed. Final SSE `success` message, carrying `failed` (the count), with `"N entries skipped - the source's rate limit is used up (A, B). Run again later to finish."` appended when the budget stopped the loop, `"N entries failed; their names are in the log."` when entries failed, and `"N entries' ratings were not refreshed - the OMDb daily quota is spent; their names are in the log."` when the quota left entries unrated.

Per type (verbatim from `specs.py`):

| Key | Eligible when | Autofill | Sleep | Post-process (every entry) | After steps (in order) | Budget |
|---|---|---|---|---|---|---|
| `anime` | `mal_id` set and `has_missing_values_anime` or `has_missing_values_anilist(db, e)`, **or** every genre field empty and no mal source value recorded (`needs_source_values(db, e.system_id, "anime", "mal")`) | `autofill_anime_from_mal(e, force_replace_ratings=False, db=db, additive_tags=False)`, then `autofill_from_anilist(e, ANIME, db, overwrite=False)` | `MAL_PAUSE` = 1 s | `anime_post_processing` | `"Deriving episode counts..."` → `derive_ep_previous_all_anime`; `"Sync: Anime..."` → `run_sync_anime` | — |
| `anime-movie` | `mal_id` set and `has_missing_values_anime_movie` (`length_min` among its columns) or `has_missing_values_anilist(db, e)`, **or** every genre field empty and no mal source value recorded (`needs_source_values(db, e.system_id, "anime-movie", "mal")`) | `autofill_anime_movie_from_mal(e, force_replace_ratings=False, db=db, additive_tags=False)`, then `autofill_from_anilist(e, ANIME, db, overwrite=False)` | 1 s | `anime_movie_post_processing` | `"Sync: Anime Movie..."` → `run_sync_anime_movie` | — |
| `movie` | `imdb_id` set and `has_missing_values_movie(db, e)` (a column of `MOVIE_FIELDS_TO_FILL` blank, or no director credit), **or** every genre field empty and no tmdb source value recorded (`needs_source_values(db, e.system_id, "movie", "tmdb")`) | `autofill_movie_from_imdb(e, db, force_replace_ratings=False, additive_tags=False)` | 0 | `movie_post_processing` | `"Sync: Movie..."` → `run_sync_movie` | — |
| `tv-show` | `imdb_id` set and `has_missing_values_tv_show` (`TV_SHOW_FIELDS_TO_FILL` on TV or with no airing type, `SPECIAL_FIELDS_TO_FILL` on a Special), **or** every genre field empty and no tmdb source value recorded (`needs_source_values(db, e.system_id, "tv-show", "tmdb")`) | `autofill_tv_show_from_imdb(e, db, force_replace_ratings=False, additive_tags=False)` | 0 | `tv_show_post_processing` | `"Sync: TV Show..."` → `run_sync_tv_show` | — |
| `cartoon` | `imdb_id` set and `has_missing_values_cartoon` - every airing type: `CARTOON_TV_FIELDS_TO_FILL` on TV, `CARTOON_MOVIE_FIELDS_TO_FILL` on Movie, `SPECIAL_FIELDS_TO_FILL` on anything else, **or** every genre field empty and no tmdb source value recorded (`needs_source_values(db, e.system_id, "cartoon", "tmdb")`) | `autofill_cartoon_from_imdb(e, db, force_replace_ratings=False, additive_tags=False)` | 0 | `cartoon_post_processing` | `"Sync: Cartoon..."` → `run_sync_cartoon` | — |
| `manga` | `mal_id` set and `has_missing_values_manga` or `has_missing_values_anilist(db, e)`, **or** every genre field empty and no mal source value recorded (`needs_source_values(db, e.system_id, "manga", "mal")`) | `autofill_manga_from_mal(e, force_replace_ratings=False, db=db, additive_tags=False)`, then `autofill_from_anilist(e, MANGA, db, overwrite=False)` | 1 s | `manga_post_processing` | `"Sync: Manga..."` → `run_sync_manga` | — |
| `book` | Two branches: `mal_link` set and `has_missing_values_book` (or, with a `mal_id`, `has_missing_values_anilist(db, e)` or every genre field empty and no `mal` source value recorded); **or** `mal_link` unset, `openlibrary_id` set, and `has_missing_values_book_openlibrary(db, e)` | `autofill_book_from_mal(e, force_replace_ratings=False, db=db, additive_tags=False)` then `autofill_from_anilist(e, MANGA, db, overwrite=False)` when `mal_link` is set, else `autofill_book_from_openlibrary(e, db)` alone | 1 s | `book_post_processing` | `"Sync: Book..."` → `run_sync_book` | — |
| `comic` | `comicvine_id` set and `has_missing_values_comic(db, e)` | `autofill_comic_from_comicvine(e, db)` | `COMICVINE_PAUSE` = 1 s | `comic_post_processing` | `"Sync: Comic..."` → `run_sync_comic` | `comicvine_rate_limiter.has_capacity` |
| `game` | `igdb_id` set and `has_missing_values_game(e)` or its four game tag fields empty and no `igdb` source value recorded, **or** `needs_igdb_id_lookup(e)` (a public IGDB link and no id), **or** `has_missing_values_game_steam(e)`, **or** `has_missing_values_hltb(db, e)` (the HowLongToBeat row or a time empty, a Latin name, no stored miss) , **or** `has_unlinked_igdb_companies(db, e)` (an `igdb_id`, and a credited studio or publisher with no `igdb_id` - the IGDB fill would give it one) | `_fill_game`: `autofill_igdb_id_from_link(e)`, `autofill_game_from_igdb(e, db, additive_tags=False)`, `autofill_game_from_steam(e, db, overwrite=False)`, `autofill_hltb_source(e, db, overwrite=False)`, then `autofill_cover_from_steam(e)` and `autofill_cover_from_steam_header(e)` - Steam's library capsule only when IGDB left the cover empty, and its header image only when the capsule did too | `STEAM_PAUSE` = 0.5 s | `game_post_processing` | `"Sync: Game..."` → `run_sync_game` | `steam_store_rate_limiter.has_capacity` |
| `h-comic` | `mal_id` set and `has_missing_values_h_comic` (`serialization_status`, `release_date`, `end_date` or the cover blank, or `ch_total` on a `完結` KR entry) | `autofill_h_comic_from_mal(e, db=db)` - no AniList | `MAL_PAUSE` = 1 s | `h_comic_post_processing` | `"Sync: H-Comic..."` → `run_sync_h_comic` | — |
| `h-game` | as game (the unlinked-company clause included), **or** `has_missing_values_h_game_dlsite(db, e)` | `_fill_h_game`: DLsite, then game's IGDB slug lookup, IGDB, Steam and HowLongToBeat autofills generalised over the model, then the Steam and IGDB covers (below) | `STEAM_PAUSE` = 0.5 s | `h_game_post_processing` | `"Sync: H-Game..."` → `run_sync_h_game` | `steam_store_rate_limiter.has_capacity` |
| `hentai` | `mal_id` set and `has_missing_values_hentai` (`airing_status`, `release_date`, `ep_total` or the cover blank) | `autofill_hentai_from_mal(e, db=db)` - also the Official site / Twitter reference rows; no AniList | `MAL_PAUSE` = 1 s | `hentai_post_processing` | `"Sync: Hentai..."` → `run_sync_hentai` | — |
| `studio` | `mal_id` set and `has_missing_values_studio`, **or** an IGDB source (`has_igdb_source`: an `igdb_id`, or a `www.igdb.com/companies/<slug>` link) and `has_missing_values_company_igdb(e, "studio")` (`igdb_link`, `logo_file`, `founded_date`, `website_url` or `countries` blank) | `autofill_studio_from_sources(e)`: `autofill_studio_from_mal`, then the slug lookup and `autofill_company_from_igdb` - blank columns only, so IGDB fills what MAL left | `MAL_PAUSE` = 1 s | — | — | — |
| `publisher` | an IGDB source and `has_missing_values_company_igdb(e, "publisher")` (as studio's, `country` for `countries`) | `autofill_publisher_from_igdb(e)`: the slug lookup, then `autofill_company_from_igdb` | `IGDB_PAUSE` = 0.25 s | — | — | — |
| `person-mal` | `mal_id` set and `has_missing_values_person` — whatever role the person holds | `autofill_person_from_mal(e, db)` | `MAL_PAUSE` = 1 s | — | — | — |
| `person-tmdb` | `imdb_id` set and `has_missing_values_person_tmdb` (`name_en`, `photo_file` or `gender` blank) | `autofill_person_from_tmdb(e, db)` | 0 (`tmdb_rate_limiter` throttles each call) | — | — | — |
| `character` | `mal_id` set and `has_missing_values_character` | `autofill_character_from_mal(e)` | `MAL_PAUSE` = 1 s | — | — | — |

`extract_id` per type: `apply_extract_mal_id_anime` (anime, anime-movie), `apply_extract_hentai_ids` (hentai — runs `apply_extract_mal_id_anime` and `apply_extract_anidb_id`, from `anidb_link`, unconditionally, as game's does; nothing fetches from AniDB, so the AniDB id is only kept), `apply_extract_imdb_id` (movie, tv-show, cartoon), `apply_extract_mal_id_manga_book` (manga, h-comic), `apply_extract_book_ids` (book — runs both `apply_extract_mal_id_manga_book` and `apply_extract_openlibrary_id`, unconditionally, since one entry can carry both a MAL link and an Open Library link at once), `apply_extract_comicvine_id` (comic), `apply_extract_game_ids` (game — runs both `apply_extract_igdb_id`, from `igdb_link`, and `apply_extract_steam_appid`, from `steam_link`, unconditionally, since a game can carry an IGDB link, a Steam link, or both; a `www.igdb.com` **slug** URL or a `steamcommunity.com` hub link carries no id and leaves any existing one untouched, mirroring `extract_comicvine_id`'s rejection of issue URLs). `apply_extract_studio_ids` (studio — runs `apply_extract_mal_id_studio`, a producer URL being `myanimelist.net/anime/producer/<id>/<slug>`, which needs its own pattern ([external-sources/README.md](external-sources/tenrai.md)), and `apply_extract_igdb_id_company`, from an `api.igdb.com/v4/companies/<id>` link). `apply_extract_igdb_id_company` (publisher). `apply_extract_mal_id_person` (person-mal — a people URL is `myanimelist.net/people/<id>/<slug>`), `apply_extract_imdb_id_person` (person-tmdb — a name URL is `imdb.com/name/nm<digits>/`, stored as the string `nm<digits>`). Every person write derives both, through `apply_extract_person_ids`. `apply_extract_mal_id_character` (character — a character URL is `myanimelist.net/character/<id>/<slug>`).

**Book's two Fill sources.** `mal_link` wins when both ids are present — Tenrai returns strictly more (`serialization_status`, `end_date`, volume/chapter totals, ratings) than Open Library ever will. Open Library only ever fills a book that has no `mal_link`, and it writes only `release_date_jp`, `release_date_tw` (TW copies the JP date when blank, or completes an agreeing shorter TW date), `cover_image_file` and the `author` credit, each only where blank (see [external-sources/README.md](external-sources/open-library.md)). Replace routes the same way: bulk Replace for `book` selects books linked to either source, and `apply_single_replace_book` fills one linked only to Open Library from Open Library — see section 5.

**Fill writes scores and ranks only where they are empty.** The four Tenrai-and-AniList fills pass `force_replace_ratings=False` and `overwrite=False`, so a stored `mal_rating`, `mal_rank` or AniList value is kept; the movie, TV show and cartoon fills pass `force_replace_ratings=False` too, so a stored `imdb_rating` or `imdb_series_rating` is kept. Replace (section 5) is what rewrites them.

**Movie, TV Show and Cartoon ask each source only for what is empty.** Their Fill selects an entry only once it has an `imdb_id` (`extract_id` reads it from `imdb_link` in step 1, so a link-only entry is selected in the same run). Inside the fill, TMDB is asked only while a column it fills is empty or the cover file is missing, and OMDb only while an IMDb rating is empty, so an entry that lacks only its rating costs one or two OMDb requests and no TMDB request. Cartoon runs on every airing type, and a Special (a cartoon's, or a TV show's) is routed by what TMDB's Find returns for its IMDb id - the movie, TV or episode path - with eligibility read on the three columns all paths fill (`release_date`, `imdb_rating`, `cover_image_file`). Whenever OMDb answers, the entry's `ratings_refreshed_at` is stamped. OMDb's 1000 requests a day are counted in the database by the Taipei day; once the day is spent, the run carries on with TMDB alone and its final message says how many entries' ratings were not refreshed, without counting them failed. The routing, the quota and every write rule are [external-sources/tmdb-omdb.md](external-sources/tmdb-omdb.md). An anime movie's `release_type` is written by Fill too, but only over the `Cinema` default ([external-sources/tenrai.md](external-sources/tenrai.md#mapping-for-anime_movies--map_tenrai_to_anime_movie_data)).

**AniList is a second source on anime, anime movie, manga and book**, run after Tenrai (or, for book, only on the Tenrai branch) inside the same fill/replace step, keyed on the `mal_id` the entry already carries — no id extraction of its own. It writes `anilist_rating`, `anilist_rank` and `anilist_popularity_rank`, and upserts an AniList `reference` row into `media_source` when the record carries a link. An empty one of the four (outside the three values of an unreleased entry) makes the entry Fill-eligible - `has_missing_values_anilist`, which reads the reference row and so takes the session. Manga and book's Tenrai autofills write one `media_source` row of their own, the Twitter reference row. See [external-sources/anilist.md](external-sources/anilist.md).

**Genres, themes, modes and platforms go through the alias layer.** MAL's
genres, explicit genres and themes (anime, anime movie, manga, book), TMDB's
genres (movie, TV show, cartoon) and IGDB's genres, themes, modes and
platforms (game) are recorded against the entry as `source_value` rows and
resolved through `system_option_alias` for the entry's own type
(`record_source_values`, `app/services/domain/aliases.py`). Fill passes
`additive_tags=False`: a resolved option is tagged only into a field that
holds no tag, and a genre and a theme resolving into one blank field both
land. A value no alias resolves is pending on the Alias Review page and tags
nothing; a blocked one is dropped. The gated types - h-comic, h-game,
hentai - record and tag nothing. A media entry whose genre fields are all
empty and that has no value of its source recorded is eligible (the
`needs_source_values` clauses above; on a game the four game fields, on every
other type Genre Main, Genre Sub and Label), and TMDB is asked for such a
movie, TV show or cartoon even when its columns are full. Before it selects,
Fill deletes the source values of every media entry of the type whose values
are all mapped or blocked (`clear_settled_source_values`); a media entry with
one value still pending keeps them all and stays out of Fill until it is
settled. So the first Fill records the values, the owner settles them on the
Alias Review page, and the next Fill clears them and skips the media entry,
whose fields now hold its genres. A media entry whose source returns no genre,
or only blocked ones, is selected again on every Fill, and a value remapped or
unblocked later reaches a cleared media entry only through Replace. The rules
are [systems/aliases.md](systems/aliases.md).

**The four MAL autofills credit studios and authors.** Anime and anime movie take MAL's studios into an empty `studio` role; manga and book take MAL's Story and Art people into an empty `author` / `illustrator` role. A role that already has credits is left as it is. This runs wherever the autofill does with a session - Fill and Replace (bulk, and the single-entry route the Add and Modify pages call after a save); the cover re-download writes no credit - and the matching (MAL id, then name) is [R11](business-logic/R11-people-characters-credits.md#credits-each-entry-type-takes-and-how-credited-names-are-matched). A missing credit does not by itself make an entry Fill-eligible: the `has_missing_values_*` checks are unchanged.

**Game's Fill.** Every type in `MEDIA_TABLES` needs a spec in `PIPELINES` -
`test_sheet_tabs` asserts it, and the data-control route builder generates
`/api/data-control/fill/game` and `/replace/game/...` from the registry. Fill Game calls
`autofill_igdb_id_from_link` (an entry with a public IGDB link and no
`igdb_id` gets the id by the link's slug, one request), then
`autofill_game_from_igdb`, then `autofill_game_from_steam` with
`overwrite=False` (which also writes the Metacritic reference row from the
same answer, and writes the Metacritic score and the two progress columns
only where they are empty), then `autofill_hltb_source` with
`overwrite=False` (the HowLongToBeat row and the three times off the same
search result, the times only where empty; not asked for a game whose
search already missed, `hltb_missed_at`), and derives the SteamDB row in `post_process` (`game_post_processing`) rather than in `fill` —
it fetches nothing, and post-processing runs over every entry in the run
rather than only the queue, which is what lets it reach a game whose columns
`fill_eligible` already considers complete. Games are in Fill All. Its
`fill_eligible` has four clauses, one per reason to fetch: IGDB's columns are
not full (with an `igdb_id`), an IGDB link has no id yet
(`needs_igdb_id_lookup`), Steam has written nothing at all
(`has_missing_values_game_steam`), and HowLongToBeat's row or a time is empty
with no stored miss (`has_missing_values_hltb`). An entry admitted by any one
still runs every autofill, each of which skips what it has nothing to do for.

**Game's Replace runs every source too** (`replace_select = _linked(Game,
Game.steam_appid, Game.steam_link, Game.igdb_id, Game.igdb_link)`,
`in_replace_all=True`): the IGDB slug lookup, then IGDB, still fill-only for
its columns — nothing in an IGDB record drifts, so Replace keeps what is set,
as the MAL Replace keeps everything but its scores; its alias-resolved tags
are added beside what each field holds — then Steam, whose Metacritic score
and two progress columns are what Replace overwrites (its list prices and
achievement total are fill-only), then the HowLongToBeat search, whose three
times Replace overwrites (a 0 is never written) and which is retried here
for a game whose last search missed (Fill does not retry it). IGDB runs because it can supply the appid
Steam keys off, so one Replace (or one press of the detail page's Autofill
button) finishes an entry that carries only an IGDB link.

**IGDB's half of Fill Game has no budget guard**, unlike Comic. IGDB's limit
is 4 requests/second with no hourly quota, so the client's sliding-window
limiter paces the run and nothing ever has to abandon it part-way;
`has_missing_values_game` looks only at `GAME_FIELDS_TO_FILL` (`igdb_link`,
`release_date`, `cover_image_file`; the three `hltb_*` times are
HowLongToBeat's and have their own clause) — deliberately **not** at the
genre/theme/mode tags,
because an IGDB value with no `system_option_alias` row is pending rather
than tagged, so a game with an unmapped genre would otherwise be "needs
filling" forever. What brings a complete game back once is the separate
clause that its IGDB values were never recorded. **Steam's half does have a budget guard**: its
storefront allows ~200 requests per 5 minutes per IP, observed rather than
published, so `steam_store_rate_limiter.has_capacity` is wired as the game
spec's `budget` and stops a run cleanly once the window is spent, naming
the remainder — the same bargain Comic Vine makes with its hourly quota.
The limiter itself never sleeps on a spent window: a storefront request
that does not fit raises `LimitUsedUp`, and the entry keeps a
`Steam: storefront limit used up; skipped` warning.
`STEAM_PAUSE` (0.5 s) is polite spacing on top of that limiter, not the guard
itself, and it paces the whole game pipeline since Steam's window is far
tighter than IGDB's. A single action (section 5.2) does not wait on the
window either: before the Steam step it asks whether a whole game's three
storefront requests fit, and when they do not it skips Steam with a warning
(`_steam_store_open`, [external-sources/steam.md](external-sources/steam.md#throttling)). See [external-sources/README.md](external-sources/igdb.md) and
[external-sources/README.md](external-sources/steam.md).

**IGDB credits a game's companies by their IGDB id.** A game's (and an
h-game's) developers and publishers from IGDB fill a role only while it has
no credit: each company is found by IGDB id, then by name, given IGDB's id
when found by name, and created when none matches. A role that has credits
keeps them; the credited companies IGDB names are only given its id. A
company that cannot be credited - a name several answer to, an id another
company holds - is skipped and reported as a warning on the media entry.
That holds wherever IGDB runs - Fill, Replace and the single-entry Replace
the Add and Modify pages call after a save. H-game has no publisher role, so
IGDB's publishers are not used there. The rules and warnings are
[external-sources/igdb.md](external-sources/igdb.md#companies).

**H-Comic reads Tenrai's manga record.** `PIPELINES["h-comic"]` is manga's
spec minus AniList and the ratings, which `h_comic` has no column for:
`fetch_tenrai_manga_novel_data` and `map_tenrai_to_manga_data`, writing
`serialization_status`, `release_date`, `end_date` (all fill-only) and the
cover (only when the entry has none). `ch_total` follows manga's rule - only
once the serialization is `完結` - and only on KR, the region that counts
chapters; MAL reports no page count, so a JP entry's `page_total` is never
filled. Tenrai is its only source. Every run and the single-entry Replace end
in `run_sync_h_comic`, the H-Comic Sync. Nothing it writes is
overwritten, so its bulk Replace completes what is blank.

**Hentai reads Tenrai for four fields and two links.** `PIPELINES["hentai"]`
is anime's spec minus AniList: `fetch_tenrai_anime_data` and
`map_tenrai_to_anime_data`, which serve Rx titles like any other, and only
`airing_status`, `release_date`, `ep_total` (MAL's `episodes`; all three
fill-only), the cover (downloaded only when the entry has none) and the
`Official site` / `Twitter` reference rows (added only where the entry has
none) are written - no names, studio, scores or AniList. Fill eligibility
looks at the four fields alone, so an entry whose four fields are set gains
its links on a Replace, not a Fill. Replace ends in
`apply_validate_episode_math`, cartoon's `ep_total` clamp. Because nothing
it writes is overwritten, its bulk Replace completes what is blank and
changes nothing else. Every run, and the single-entry Replace, ends in
`run_sync_hentai`, the Hentai Sync, whose Labels part keeps the `hentai`
label on. Tenrai is its only source: `anidb_link` is typed by
hand and `anidb_id` extracted from it, but nothing fetches from AniDB, so an
entry with only an AniDB link is neither fill-eligible nor selected by
Replace.

**H-Game runs Game's pipeline on its own table, with DLsite in front.**
`PIPELINES["h-game"]` has game's extractor, pacing, budget and
post-processing; `autofill_game_from_igdb` and `autofill_game_from_steam`
take the entry's model and owner type, so they write the credits, tags and
cover under `h-game`, skip a credit or tag whose scope lacks it (`publisher`,
`game_mode`, `game_platform`), write a column only when `h_game` has it (no
`hours_played`, no Metacritic score), and look the DLC parent up among
h-games. Its own fill, `_fill_h_game`, and Replace,
`apply_single_replace_h_game`, run `autofill_h_game_from_dlsite` first, the
IGDB slug lookup, IGDB with its cover held back, Steam, HowLongToBeat (with
the same `overwrite` as game's: `False` in Fill, `True` in Replace), then
`autofill_cover_from_steam`,
`autofill_game_cover_from_igdb` and `autofill_cover_from_steam_header` - so
the cover comes from DLsite, then Steam's library capsule, then IGDB, then
Steam's header image ([external-sources/README.md](external-sources/dlsite.md)). Its
`fill_eligible` adds a fifth clause to game's four,
`has_missing_values_h_game_dlsite`, so an entry with only a DLsite link is
filled. Its own Sync, `run_sync_h_game` (tag scopes, built-in orders,
labels), ends a Fill, a Replace and the single-entry Replace.

**Comic Vine budget stop**: the limiter allows 200 requests per rolling hour. Before each comic, `has_capacity()` is checked; when it is `False` the loop breaks instead of blocking, and the remaining entries are named in the final message and the log row, which is `Partial`. A request that would still go past the cap inside one entry is refused by the limiter (`LimitUsedUp`), never slept on, and the entry keeps a `Comic Vine: hourly request limit used up; skipped` warning. The single-entry Replace does not stop: it skips the fetch and answers a warning (section 5.2).

**Studio, Publisher, Person (MAL), Person (TMDB) and Character are the five non-media types in the registry.** Studio fills from MAL's producer endpoint (logo, `mal_link`, `founded_date`, `name_jp`, `website_url` — all fill-only; see [external-sources/README.md](external-sources/tenrai.md#mapping-for-studio--map_tenrai_to_studio_data)), then what is still blank from IGDB's company record (logo, `igdb_link`, `founded_date`, `website_url`, `countries`). Publisher, right after it, fills from IGDB's company record alone (the same columns, `country` for `countries`; see [external-sources/igdb.md](external-sources/igdb.md#a-companys-own-record)). Person (MAL) walks the `person` table and fills **every person with a `mal_id`**, whatever role they hold, from MAL's people endpoint (photo, `mal_link`, `name_en`, `name_jp`, `name_alt` — all fill-only, the names skipped together when they would collide with another person's; see [external-sources/README.md](external-sources/tenrai.md#mapping-for-person-mal--map_tenrai_to_person_data)). Person (TMDB) walks it again, after Person (MAL), and fills every person with an `imdb_id` from TMDB's person record, found through `/find` (`name_en` under the same collision check, the photo, and `gender` only when TMDB says male or female — all fill-only, so only what MAL left blank; see [external-sources/README.md](external-sources/tmdb-omdb.md#mapping-for-person-tmdb--map_tmdb_to_person_data)). Character walks the `character` table and fills any character with a `mal_id` from MAL's characters endpoint (portrait, `mal_link`, `name_en`, `name_jp`, `name_alt` — all fill-only, with no name-collision check, since character names are not unique; see [external-sources/README.md](external-sources/tenrai.md#mapping-for-character--map_tenrai_to_character_data)). Only the character row is filled: a `character_identity` carries no `mal_link` or `mal_id`, so an identity has nothing to fill from, and there is no separate identity Fill. All five carry `fill_only=True`, so `_register_replace_routes` is skipped for them entirely: there is no bulk or single Replace, because none of those records holds a score or rank that drifts. No save fetches: `POST`, `PUT` and `PATCH` on a studio, publisher, person or character derive the ids from the links and stop. Each detail page's **Autofill & update**, the Add page after its save (when the saved record has a source link, so an entity entered with a MAL, IMDb or IGDB link is filled without visiting this page), and a person's or character's Modify **Save & Replace** after its save, run them on demand through `POST /api/{studio|publisher|person|character}/{system_id}/autofill` ([api.md](api.md)), not through this router; that route answers the entity with each failed source's reason in `autofill_warnings`.

**Fill All** (`execute_fill_all` → `run_all("Fill", FILL_ALL, ...)`) runs the specs with `in_fill_all=True` in `PIPELINES` order — anime, anime-movie, movie, tv-show, cartoon, manga, book, game, h-comic, hentai, h-game, studio, publisher, person-mal, person-tmdb, character — and **excludes comic** (`in_fill_all=False`, because its budget is hourly). Then it runs Calculate All (`run_auto_calculate`, a run of its own logged `Auto`, section 6) - whose Sync adds the Tag scopes every type's Sync left to the run, once - then `execute_backup(db, action_type="Auto")`, and logs one master row `Fill` / `Fill All`. Each type writes its own row, and so does the Backup; the master row adopts them as its children (`log_ids`; section 10). If any sub-pipeline emitted an `error` event, the master row is `Failed` with the joined messages, Calculate All and Backup are skipped, and the stream ends with an `error` event `"Fill All completed with errors: ..."`. A Calculate All that fails fails the run the same way, with `Calculate All: {error}`, and skips the Backup.

---

## 5. Replace (re-fetch and overwrite)

### 5.1 Bulk — `run_replace(spec, ...)` (SSE)

0. If the spec has `pre_run`, it runs first — game's `_start_game_run` drops the cached Steam owned-games library so the run reads today's playtime rather than a stale in-memory copy (also wired ahead of Fill Game, for the same reason).
1. `spec.replace_select(db)` picks the entries: for most types `_linked(Model, id_col, link_col)` — rows with `mal_id`/`mal_link` (anime, anime-movie, manga, book, h-comic, hentai; book also `openlibrary_id`/`openlibrary_link`), or any of `steam_appid`/`steam_link`/`igdb_id`/`igdb_link` (game; h-game also `dlsite_link_jp`/`dlsite_link_tw`) not null, in no particular order. Movie, TV Show and Cartoon use `_imdb_linked(Model)`: every row with `imdb_id` or `imdb_link` not null - a cartoon of any airing type - **ordered by `ratings_refreshed_at`, oldest first and never refreshed (NULL) before all**, then by `system_id`. OMDb's daily quota can end a run's rating refreshes part way; the order makes the next run start with the ratings that are stalest instead of the same head of the table. Comic has `replace_select=None` — **no bulk Replace** for it.
2. Zero entries → a progress event `"No {type} entries found to replace"`, and the run goes on to step 4. Otherwise, if the spec has `prime`, it runs with the selected entries (the AniList batch, as in Fill's step 2).
3. Per entry: connection check, progress event, `spec.replace(db, entry, bulk=True)` in a worker thread inside a fetch report, commit, never writing a field marked Does not exist, as in Fill's step 3; an entry that raised is rolled back, logged and its name kept, and one whose sources reported a failure is committed and counted failed, as in Fill's step 3; the run continues; then `replace_sleep` (1 s for the MAL types - anime, anime-movie, manga, book, h-comic, hentai - 0 for TMDB/OMDb types, `STEAM_PAUSE` = 0.5 s for game and h-game).
4. Post-processing over **every** media entry of the type, fetched or not, as Fill's step 4 - also when no entry has a link.
5. `replace_after` steps, each committed: the same as the type's `fill_after`, ending in the type's Sync (movie's included). Under Replace All the Tag scopes are added once, after the last type, as in Fill All.
6. Log `Replace` / `Replace {label}`, `rows_updated` = replaced count, with the status, `rows_failed`, `details_json` and `started_at` Fill's step 6 describes.

`spec.replace` per type: `apply_single_replace_anime(db, e, bulk=bulk)`, `apply_single_replace_anime_movie(db, e, bulk=bulk)` — the bulk run passes `write_release_type=False` to the autofill, so a bulk Replace never rewrites `release_type`, while the single Replace (Autofill, the Add save, Save & Replace) writes it over a stored `Cinema`, `apply_single_replace_movie(db, e, bulk=bulk)`, `apply_single_replace_tv_show(db, e, bulk=bulk)` and `apply_single_replace_cartoon(db, e, bulk=bulk)` — each derives `imdb_id` from its link and passes `always_fetch=bulk` to its autofill, so the bulk run asks TMDB for every entry and OMDb for every entry within the daily quota, overwriting the IMDb ratings OMDb has a value for, while the single Replace asks each source only while it has an empty column to fill (TMDB's columns stay fill-only either way; [external-sources/tmdb-omdb.md](external-sources/tmdb-omdb.md#when-each-source-is-asked)), `apply_single_replace_manga(db, e, bulk=bulk)`, `apply_single_replace_book(db, e, bulk=bulk)` — derives both ids (`apply_extract_book_ids`), then a book with no `mal_link` and an `openlibrary_id` runs `autofill_book_from_openlibrary` (fill-only) and every other book `autofill_book_from_mal` (ratings forced) and `autofill_from_anilist`, `apply_single_replace_game(db, e, bulk=bulk)` — every source, as Fill: it derives `igdb_id` and `steam_appid` from their links (`apply_extract_game_ids`), looks `igdb_id` up by the public link's slug when it is still empty (`autofill_igdb_id_from_link`), runs `autofill_game_from_igdb` (fill-only for its columns, credits and cover; its tags added beside what each field holds, the alias layer's Replace rule), derives the SteamDB `media_source` row (`derive_steamdb_source`), then runs `autofill_game_from_steam` (prices and the achievement total fill-only; the Metacritic score, `hours_played` and `achievements_earned` overwritten; the Metacritic link) and `autofill_hltb_source` (the HowLongToBeat link for a game without one, and the three times overwritten, a 0 never written; a stored miss retried), then the capsule and header-image covers while the cover is empty. The SteamDB row costs no request and comes before the Steam fetch, so the link lands even on a run where the storefront is out of budget; it comes after IGDB, so an appid IGDB just supplied gets its row. In a bulk run the `budget` gate (the Steam limiter) is checked for every entry, IGDB-only ones included, because IGDB can hand Steam an appid mid-entry. With `bulk=False` (the single Replace) `_steam_store_open` asks `steam_store_rate_limiter.has_capacity(len(REGIONS) + 1)` - room for the game's four storefront requests, one per region plus the header-image fallback - and, when there is none, skips `autofill_game_from_steam` and the header-image cover with the warning `Steam: storefront limit reached; try again later` instead of sleeping on the window; the library capsule (image CDN, not the storefront) is still tried. `apply_single_replace_h_game` is the same order with DLsite first and IGDB's cover after Steam's capsule. `apply_single_replace_h_comic(db, e, bulk=bulk)` derives `mal_id` from the link and runs `autofill_h_comic_from_mal` (manga's Tenrai fields, fill-only; no AniList - the region rule and the label are the spec's syncs). `apply_single_replace_hentai(db, e, bulk=bulk)` derives both ids (`apply_extract_hentai_ids`), runs `autofill_hentai_from_mal` (fill-only, as anime's; no AniList) and then the `ep_total` clamp (`apply_validate_episode_math`).

**Replace All** (`execute_replace_all` → `run_all("Replace", REPLACE_ALL, ...)`) covers the eleven types with `in_replace_all=True` — game, h-comic, h-game and hentai included — (comic, studio, publisher, person-mal, person-tmdb and character excluded), then Calculate All - adding the Tag scopes once - and Backup (both `Auto`), one master row `Replace` / `Replace All`, same error handling as Fill All.

**Replace adds alias-resolved tags; it never removes one.** Every Replace -
bulk, and the single one below - calls the autofills with their default
`additive_tags=True`, so each genre, theme, mode or platform a source returns
is recorded, and every option it resolves to is added to its field beside
what is there ([systems/aliases.md](systems/aliases.md#tagging-fill-and-replace)).

### 5.2 Single entry — `run_replace_single(spec, db, entry_id, ...)`

The detail page's **Autofill & update**, and what the Add page (after a create) and Modify's **Save & Replace** (after a save) call. Returns a status dict, never raises. `action_specific` is `"Replace for single {label} entry"`.

1. Look up `spec.model.system_id == entry_id`; missing → logs `Failed` (`"{label} not found 404"`) and returns `status_code: 404`.
2. If the spec has `replace`, run it with `bulk=False` in a worker thread inside a fetch report; clear the marks of the fields it filled; commit. A source that failed or warned does not undo what the others wrote.
3. Run the type's Sync (`single_after`, every media type has one: `run_sync_anime`, `run_sync_anime_movie`, `run_sync_movie`, `run_sync_tv_show`, `run_sync_cartoon`, `run_sync_manga`, `run_sync_book`, `run_sync_comic`, `run_sync_game`, `run_sync_h_comic`, `run_sync_hentai`, `run_sync_h_game`) and commit it. A Sync that raises is rolled back on its own: the fetched values stay saved, and the answer is a yellow warning naming it - `"Sync: {label} failed: {error}"` - not an error. Every type's `replace` ends in its post-processing. Comic's `replace` is `_replace_comic`: one Comic Vine fetch, fill-only, then comic's post-processing; when the hourly budget is spent it sends nothing, leaves the entry as saved and records a `fetch_warning` (`"Comic Vine: hourly budget spent; try again later"`). Movie, TV Show and Cartoon, when the day's OMDb quota is spent, save what TMDB returned, skip OMDb and record `"OMDb: daily quota spent; ratings not refreshed"`, which the answer carries as a warning. Game and H-Game, when the Steam storefront window has no room for the game's four requests, skip Steam (and its header-image cover), save what the other sources wrote and record `"Steam: storefront limit reached; try again later"`.
4. With nothing reported: log `Replace` / `Success` with `rows_updated=1`; return `{"status": "success", "message": "Successfully updated {display_name}."}`. With a failure or warning reported: log `Partial` (a failure) or `Success` (warnings only) with the reasons in `details_json`, and return `{"status": "warning", "message": "{display_name} saved, but: {reasons joined by '; '}", "warnings": [...]}`. Any exception → rollback, log `Failed`, `status_code: 500`.

**A save fetches nothing, and derives what a save derives.** The media routers' `POST`, `PUT` and `PATCH` run no source (`app/routers/_factory.py`); after the row, its parents and its list row are written and before the commit, every one calls `run_save_derivations` (`app/services/domain/save_derivations.py`), the one server function for what a save derives, in this order: ids read from links (`link_ids.read_ids_from_links`); the type's post-processing (`post_processing.POST_PROCESSORS`, ending in the status default and Completion agreement); the built-in orders of the media entry's franchise, series and collection, and of those it left; for Anime, Movie, TV Show, Cartoon and Comic, the size groups of its franchise and series; for Anime, the empty previous-episode counts of its franchise and series group and the missing seasonal rows - these two in a savepoint each, so a failure there is logged and does not block the save. The Add page, after a create, and Modify's **Save & Replace**, after the save - each one request that wrote the media entry with its cover, credits, tags, cast and labels in one commit - call this route (`enrichEntry`, `frontend/src/lib/enrich.js`) and re-read the entry; Modify's **Save** does not. So the sources and the type's Sync run on that route, on Fill and on Replace - not on a plain save.

The route `POST /replace/{key}/{entry_id}` calls it with `action_type="Manual"`, `log_action=False` — so a single Replace never writes a `DataControlLog` row, whichever page triggers it.

---

## 6. Calculate All

Steps, in order: [D3](business-logic/D3-post-processing-sync-calculate-all.md#calculate-all-steps-in-order).

`run_calculate_all(db, action_type="Manual")` in `app/services/calculation.py` runs Calculate All's four work steps (`calculate_work_steps()`, through `run_calculate_steps`), in this order. Each step is one transaction: it is committed whole when it ends, or rolled back whole when it raises. Each logs a `Calculate` row of its own, named in the first column, under the `Calculate All` run's row (`parent_id`), the way Fill All's types do, and its stored details in `details_json`. `action_type` is the log's trigger - `Manual` from the button.

| Step | Function | What it does |
|---|---|---|
| Ids Read from Links | `run_read_ids_from_links` | `link_ids.read_all_ids_from_links` - every media entry's ids from its links (`MEDIA_ID_READERS`), and every person's, studio's, publisher's and character's (`ENTITY_ID_READERS`). Details: `ids_read`, rows read per kind |
| Post-processing | `run_post_processing`, `run_derive_ep_previous` | every media entry of all twelve types through its type's post-processing (`post_processing.POST_PROCESSORS`), with the catalogue editors read once; then `derive_ep_previous_all_anime` - empty previous-episode counts filled for every anime franchise |
| Seed Sequel Relations | `run_seed_sequel_relations` | `seed_sequel_relations(db)` — in every franchise typed Anime, TV or Cartoon that no `media_relation` row touches yet, one `sequel` row per adjacent pair of TV/ONA anime, TV Shows of airing type TV and Cartoons of airing type TV, grouped by media type and series and ordered by season/part; a group with a tied season/part is skipped. A seeded franchise has rows, so later runs skip it ([systems/relations.md](systems/relations.md#sequel-seed--seed_sequel_relations-in-appservicesdomainmedia_relationpy)). Details: `sequel_relations`, its counts |
| Sync | `run_sync` | `run_sync_types` - every type's Sync in `MEDIA_TABLES` order (`sync_type`, below), with each Sync's Tag scopes part deferred and run once after the last (`deferring_tag_scopes`, then `extract_system_options`) - then `sync_cast` (Sync Cast) and `prefer_cn_display_names` (Sync Display Names). Details: `cast`, the fields filled and `person_roles` added; `display_names`, the rows set; `no_installation_owner`, when there is none (below) |

**Each type's Sync** (`sync_type(db, media_type)`; `run_sync_<type>` is the same, as a pipeline after-step) runs its parts in this order, and Labels is always last:

| Type | Parts |
|---|---|
| Anime | seasonal rows and counts (`create_missing_seasonal`, `sync_seasonal_counts`); Tag scopes; size groups; built-in orders; Labels |
| Movie, TV Show, Cartoon, Comic | Tag scopes; size groups; built-in orders; Labels |
| Anime Movie, Manga, Game, Hentai, H-Game | Tag scopes; built-in orders; Labels |
| Book | Tag scopes; book totals and the reader's position (`derive_book_catalog`, `derive_book_list`); built-in orders; Labels |
| H-Comic | Tag scopes; the region rule (`enforce_h_comic_invariants`); built-in orders; Labels |

- **Tag scopes** (`sync_tag_scopes`): every option value a media entry of any type uses that is scoped at all gains that entry's media type; an unscoped one stays unscoped.
- **Size groups** (`derive_size_groups`): rewritten for the franchises and series that hold a media entry of the type.
- **Built-in orders** (`built_in_orders.sync_built_in_orders_for_type`): every franchise, series and collection holding a media entry of the type gets each built-in it qualifies for and loses each it no longer does ([systems/orders.md](systems/orders.md)).
- **Labels** (`enforce_gated_label_invariants(db, [type])`): a gated label on a media entry of another type removed (nsfw stays); the gated type's label on every media entry of the type and every franchise of its franchise type; nsfw added wherever a label that brings it lacks it, on media entries, collections, franchises and series; a label wins over the tag of the same name (`reconcile_label_tags`).

**Sync Cast** (`sync_cast`): `fill_cast_and_characters`, `app/services/domain/casting_sync.py` - empty character and identity role and photo from their cast rows, and the first row of an empty Remark list from the highest-ranked cast row's remark, then empty cast role and seiyuu from their originals, never overwriting - a cast row's remark is never filled, since a remark travels from cast row to original and not back; see [systems/credits-and-tags.md](systems/credits-and-tags.md#a-cast-row-and-its-original); then `person_roles.grant_credited_roles` - every credit's role, for its media type, added to the credited person's roles (a cast voice as `seiyuu`); a role is never removed, and a role's unscoped row gives way to its first scoped one.

**Sync Display Names** (`prefer_cn_display_names`, `app/services/domain/character_display_names.py`): every character and identity with a NULL `display_name_field` and a filled `name_cn` is set to `cn`; an explicit choice is never changed.

The report-only checks (cover images, Progress Above Total, Values Not on Their List, Book Totals and Unit Rows, Companies on Games Without an IGDB Link, Sequels Not Linked, Relations Breaking the Pair Rules, and the structure checks) are not Calculate All steps; each runs from its own Control Center button (section 9).

Each step's row records `started_at`. A step that raises is rolled back - none of its changes are kept, the steps before it keep theirs - and logged `Failed` with its error; the run's row is logged `Failed` with `{step}: {error}` as its message, and the route answers **500** with the same `{step}: {error}` as its `detail`, which the page's red toast shows after "Calculate All failed:"; the later steps do not run, since they read what the earlier ones derive. Otherwise the run's row is `Calculate` / `Calculate All` / `{action_type}` / `Success`. Response on success: `{"status": "success", "message": "Full calculation complete. Created N sequel relation(s) in M franchise(s); K group(s) skipped (tied season/part).", "owner_missing": 0}`, the relation counts coming from Seed Sequel Relations; the admin page shows the message as its toast.

**With no [installation owner](#the-installation-owner)**, `run_sync_book` still derives every book's catalogue half but files no reader's half — the owner's list row is whose progress it derives — and counts each book it could not. The run still succeeds, but `owner_missing` carries the count, the message gains `no installation owner: N row(s) skipped (book list rows).`, and the Sync step's row carries the same line in `details_json` under `no_installation_owner`. Rules behind each step: [D1](business-logic/D1-logic-that-does-work.md) and [D3](business-logic/D3-post-processing-sync-calculate-all.md).

### When it runs, and when it is refused

- **Its button** (`POST /calculate/all`): under the pipeline lock, so **409** "already running" while a Fill, Replace, Calculate, Pull or Backup runs. Its rows are `Manual`.
- **After a Fill or bulk Replace of one type** whose row is Success or Partial (a Replace with nothing linked included): on a worker of its own that inherits the run's lock (`then_calculate` in `runner.py`), so the page's Force Stop or leaving the page does not stop it.
- **Inside Fill All / Replace All**, after the types and before the Backup, when no type crashed.
- **After a Pull** (all or an area) that neither crashed nor left a tab unread - rows not restored and ambiguous names still trigger it - on the Pull's thread, under the Pull's lock (`start_pull`).
- Never after a save or Autofill.

The three automatic ones call `run_auto_calculate` (`auto_calculate.py`): Calculate All as a run of its own, `run_calculate_all(db, action_type="Auto")`, so its run row and its step rows are logged `Auto`. It is part of the run that started it, which already holds the lock it would be refused by, so it claims nothing.

### 6.1 Calculate & Review

`run_calculate_and_review(db, viewer)` in `app/services/review_summary.py`, behind `POST /calculate/review`, runs the same four work steps (`run_calculate_steps`), each logged under its own run row `Calculate` / `Calculate & Review`, then counts every run and check of the Calculate & Fix block **list-only** - nothing removed, set or marked - with `review_counts`. Under the pipeline lock, as Calculate All: **409** "already running" while a Fill, Replace, Calculate, Pull or Backup runs. A failed step fails the run exactly as it fails Calculate All (`{step}: {error}`, **500**) and counts nothing.

`REVIEW_LOGICS` maps each logic to the list function its own route answers with, so a count is the length of the list that count opens, for this caller: gated rows a session cannot see are left out of both.

| Logic | Counted from | Numbers |
|---|---|---|
| `data_completeness` | `find_entries_by_tier` | one per tier |
| `music_to_track` | `find_flagged_music` | `count` (anime) |
| `uncast_characters` | `find_uncast_characters` | `count` |
| `orphan_seasonal_rows` | `find_orphan_seasonal_rows` | `count` |
| `covers` | `bulk_check_cover_image` | `missing`, `not_linked`, `orphaned` |
| `alone_groups` | `find_alone_groups` | `franchise`, `series`, `collection` |
| `without_known_total` | `find_entries_without_known_total` | `finished`, `not_finished` |
| `mal_names_not_matched` | `mal_names_not_matched_counts` | `none_found`, `several_found` |
| `free_games_with_list_price`, `bought_copies_without_list_price` | the two game price checks | `count` each |
| `duplicates` | `find_all_duplicates` | `count` (groups) |
| `clean_orphans` | `clean.count_orphans` | `count`, or `unreadable` with the scan's message |
| every check (section 9) | its own `find_*` | `count` (rows) |

A logic whose count raises is `{error}`; the others are still counted, and the run is `Partial` with `rows_failed` the logics that failed. Clean Orphans' scan aborting (a tab unreadable, or empty while its table holds rows) is `{unreadable}`, not an error. The run's row carries the counts in `details_json`. `GET /check/review-counts` counts again without the work steps - every logic, or each `logic` named - takes no lock and logs nothing; the Review summary asks it for a logic once that logic's pop-up closes.

---

## 7. Cover-image maintenance

All in `calculation.py`; storage helpers come from `app/services/integrations/image_manager.py` (`cover_image_exists`, `list_all_cover_images`, `delete_cover_image`). "Storage" means the local filesystem: every image is a file at `static/covers/{owner_type}/{system_id}.jpg`, and every column holds that whole `{owner_type}/{system_id}.jpg` key. The helpers take the owner type alongside the id. Each of the four routes writes one `DataControlLog` row, `Calculate` / `Manual`: `Check Cover Images` (Details: `total_checked`, `missing_count`, `should_use_count`, `orphaned_count`), `Set Cover Image Fields` (`rows_updated`), `Delete Orphaned Covers` (`rows_deleted`) and `Download Missing Covers` (`rows_updated` the covers downloaded, `rows_failed` the media entries that failed, status from `outcome_status`; Details: `total`, `skipped_uploads`, `skipped_no_source`, `failed` names). An exception rolls the session back, writes the row `Failed` with `error_message`, and is raised on.

| Function | Route | What it does | Response keys |
|---|---|---|---|
| `bulk_check_cover_image(db, entry_type, viewer)` | `GET /calculate/check-cover-image` | Lists entries whose `cover_image_file` is set but whose file is missing in storage, each badged with `entry_type`: an anime's `airing_type`, any other media entry's type. With `entry_type` only Anime rows with that `airing_type` are checked; without it all twelve types are. A gated type `viewer` cannot see is left out of the missing list, of `should_use` and of `total_checked`; an orphaned file has no record and is always listed. Also embeds `bulk_check_unused_cover_images`: keys in storage referenced by nothing, split into `should_use` (the key names an existing row) and `orphaned` (no row owns it). A key counts as referenced when any image column names it (`image_usage.FILE_COLUMNS`: `media`, the four entity tables, character identity, book unit, quote, meme and cast photos) or an attached `image` row does, in either spelling (`<owner_type>/<stem>.jpg` or `covers/<owner_type>/<stem>.jpg`). A table left out of it would have all of its images reported as orphaned, and the delete action below would delete them. | `total_checked`, `missing_count`, `missing[]` (`system_id`, `name`, `entry_type`), `entry_type`, `should_use[]`, `should_use_count`, `orphaned[]`, `orphaned_count` |
| `bulk_set_cover_image_fields(db)` | `POST /calculate/set-cover-image-fields` | For every row in `COVER_OWNER_TABLES` - every media entry (all twelve types, through `media`), person, character, character identity, publisher and studio - whose image column (`cover_image_file`, `photo_file` or `logo_file`) is null or empty and whose file exists in storage, sets that column to `"{owner_type}/{system_id}.jpg"`. One commit at the end. | `updated_count` |
| `bulk_delete_orphaned_cover_images(db)` | `DELETE /calculate/delete-orphaned-covers` | Deletes every `orphaned` key from the check above that `image_usage.file_in_use` still says nothing names, splitting the key back into owner type and file name. **Blind spot:** `list_all_cover_images` only walks the owner folders, so an image left at the `static/covers/` root belongs to no owner and this action cannot see it. `scripts/migrate_cover_layout.py --prune-orphans --apply` sweeps both kinds. | `deleted_count` |
| `bulk_download_missing_covers(db, system_ids)` | `POST /calculate/download-missing-covers` | For entries with `cover_image_file` set but the file missing (optionally limited to `system_ids`), clears the field and **re-runs the type's Fill for that one media entry** (`fill_one` in `app/services/pipelines/runner.py`, the per-entry fetch Fill uses), so the cover comes from the type's Fill sources and any other blank field is filled too; a field marked Does not exist is never written, and a Book follows its Fill's routing (Tenrai with a MAL link, Open Library without). A used-up rate limit (the spec's `budget`) stops that type rather than waiting: its remaining media entries are listed in `skipped_rate_limit` and the log row is Partial. Skipped and counted before any fetch: a media entry with no id its Fill reads, per D2's table (`has_cover_source`, `app/services/domain/covers.py` - an anime also when its airing type is set and outside TV, Movie, ONA, OVA, Special), and any media entry whose cover attachment points at an **uploaded** `image` row (`uploaded_by` set) - re-fetching over an upload would destroy the only reference to a file no API can supply, so it is counted separately. Each media entry is committed as it is done; one whose Fill raises is rolled back on its own, and one whose Fill reports a source failure without landing a cover is not counted as downloaded - either is recorded in `failed` and the run goes on ([external-sources/cover-images.md](external-sources/cover-images.md#download-missing-covers)). | `status`, `message`, `downloaded`, `total`, `skipped_uploads`, `skipped_no_source`, `skipped_rate_limit[]` (names), `failed[]` (`system_id`, `name`, `entry_type`). `message` is `"Downloaded X of Y missing cover images."` plus `"N skipped (uploaded image, not re-fetchable)."`, `"N skipped (no source)."`, `"N skipped - the source's rate limit is used up (A, B). Run again later to finish."` and `"Failed: A, B."` when each applies |

---

## 8. Clean (delete rows the sheet has forgotten)

Steps: [D2](business-logic/D2-will-create-reviewable-results.md#clean-orphans).

`scan_orphans(db)`, `count_orphans(db)` and `apply_clean(db, items)` in
`app/services/pipelines/clean.py`. Routes: `GET /api/data-control/clean/scan`
and `POST /api/data-control/clean/apply`.

`count_orphans` is the same scan, list-only: it skips the per-row costs and
never raises, returning `{"status": "ok", "count": n}` for a finished scan
and `{"status": "aborted", "message": ...}` for one a refusal stopped.

### 8.1 The problem it exists for

**Pull only ever inserts and updates.** `execute_pull_specific` upserts each
sheet row and nothing in `pull.py` deletes, so a local row the sheet no longer
mentions survives every Pull, forever. That is the normal consequence of
the two-machine workflow: delete an entry on **home**, Backup, then
`git pull` + Pull All on **company**, and the entry is still there and no
future Pull will remove it. Deletions do not propagate. Clean is what makes
them propagate, under review.

### 8.2 Scope — sixteen tabs

`Collection`, `Franchise`, `Series`, `Media`, and the twelve detail tabs
(`Anime`, `Anime Movie`, `Movies`, `TV Shows`, `Cartoons`, `Manga`, `Book`,
`Comic`, `Game`, `H-Comic`, `H-Game`, `Hentai`).

Everything else in `SHEET_TABS` is deliberately out of scope. The vocabulary
and entity tabs (`System Options`, `Person`, `Studio`, `Publisher`,
`Character`) are excluded because deleting one of those rows does not remove a
row the operator reviewed — it silently rewrites every entry citing it through
`ON DELETE CASCADE` on `media_credit` and `media_tag`. An unused option is
clutter; an orphaned entry is divergence, and only the second is a correctness
problem. The authorization tabs are excluded because the sheet is an ordinary
Google Sheet anyone with access can edit, and a delete path into `Users` would
let a sheet edit remove an account. The per-user tabs are excluded because
those rows belong to somebody.

### 8.3 The two refusals

Both abort the **entire run**, not the current tab:

| Condition | Why |
|---|---|
| `SheetsUnavailableError` on any in-scope tab | A partial read is indistinguishable from "everything the unread tabs cover is orphaned". |
| An in-scope tab with fewer than 2 rows while its local table holds rows | An empty tab over a non-empty table means "delete this entire table". `bulk_overwrite_sheet` already refuses to *write* one, so reading one back means the sheet is wrong, not the database. |

An empty tab whose local table is empty too has nothing to compare: the scan
goes on past it. The local table is the tab's model in `TAB_MODELS`
(`app/services/pipelines/tabs.py`).

Pull's policy for both is to continue and report. That is right for an upsert
and catastrophic for a delete, and it is the single most important difference
between the two pipelines.

### 8.4 What makes a row a candidate

A row is a candidate only when the sheet knows it by **none** of its
identities. Any single hit spares it.

| Group | Identities, all must miss |
|---|---|
| Entries (found on `Media`) | `system_id`; `(media_type, public_id)`; `display_name` |
| Tiers | `system_id`; `public_id`; `<prefix>_name_en`; `<prefix>_name_cn` |

The arms are **not** equally strong and the code says so. `(media_type,
public_id)` is load-bearing: Backup writes `public_id` on every entity tab and
Pull restores it unchanged, which is what keeps the two machines agreeing on
the ids in URLs. `display_name` is weak and *not* independent — it is
denormalized from the detail tables' `*_name_*` columns — so a rename kills
exactly that one arm.

**Names alone would destroy data.** An entry renamed on the other machine misses on
`system_id` and on both names, so a names-only rule would read it as orphaned and
cascades away its credits, sources, notes and every user's list rows. In
`pull.py` the same failed match is harmless — the row simply inserts. **Upsert
forgives a bad match; delete does not.** Whenever an identity rule moves from a
read or upsert path to one that deletes, re-derive it from what actually
round-trips between the two databases.

### 8.5 Entries are found on `Media`, deleted on `Media`

Backup writes both the `media` row and its detail row, so an entry deleted
elsewhere vanishes from both; scanning `Media` alone is sufficient and better,
because `Media` carries the portable pair while the twelve detail tabs carry twelve
irregular name prefixes (`tv_name_en`, not `tv_show_name_en`).

Deletion targets `media.system_id` because the FK runs
`detail.system_id → media.system_id ON DELETE CASCADE`. Deleting the detail row
alone would leave an orphaned `media` row — a fresh orphan made by the orphan
cleaner.

A detail row with **no** `media` parent is reported as an **anomaly**, never as
a candidate: the FK should make it impossible, and Clean is not the right tool
for a corruption it did not cause.

### 8.6 Blast radius — deleted vs detached

Each candidate carries counts of its collateral, computed before anything is
deleted, split by what the database actually does:

| Group | Rows | On delete |
|---|---|---|
| `deleted` | `credits` (`media_credit`), `tags` (`media_tag`), `sources` (`media_source`), `content_labels` (`media_content_label`), `notes` (`note`), `memes` (`meme`), `needs_work` (`needs_work`), `order_steps` (`order_item`), `plan_rows` (`plan_next`), `list_rows` (`user_media_list`, every person's), `relations` (`media_relation`, either end), `game_copies` (`game_copy`), `book_units` (`book_unit`), `ratings` (`user_book_unit_rating` on those units), `cast_rows` (`character_casting`), `image_attachments` (`image_attachment`) | `CASCADE`, or deleted by the delete itself |
| `deleted` | `cover_file`: 1 when the delete removes the media entry's cover file from disk, else 0 | the file is on this machine and nothing else uses it |
| `detached` | `quotes` (`quote`) | `SET NULL` |

`cover_file` asks the delete's own guard: `media_entry_cover_would_go`
(`app/services/domain/image_release.py`) runs
`release_media_entry_images` inside a SAVEPOINT it always rolls back, then
checks which of the media entry's own files it released are on disk.

**A quote survives its entry.** `quote.media_id` is nullable by design — "a
quote may belong to no entry, either because it was written that way or because
its entry was later deleted". Reporting it as deleted would be false, and the
review screen is the one place where that precision is the entire point.

A tier candidate carries a `children` count instead: `collection_id`,
`franchise_id` and `series_id` are all `SET NULL`, so children survive their
deleted parent orphaned-but-alive.

### 8.7 Apply re-scans

`apply_clean` re-runs the scan and deletes an id only if it is **still** a
candidate; the rest come back in `skipped` with a reason. This is not redundant
with the scan the operator looked at: a stale review page produces a perfectly
successful delete of rows that stopped being orphans in the meantime. The
question is never "did the delete run" but "is what got deleted still the set
that was reviewed". Re-scanning makes the deleted set a subset of the reviewed
set by construction, and makes a Sheets outage a no-op rather than a
catastrophe.

Tiers delete child-first (`Media`, `Series`, `Franchise`, `Collection`).

Apply is refused (**409**, nothing deleted) while a Pull or a Backup runs: a
Pull is restoring the rows apply would judge, and a Backup is rewriting the
sheet the re-scan reads. A Fill, Replace or Calculate does not refuse it. The
review screen shows the refusal as a yellow toast and keeps its list.

### 8.8 Logging

One `deleted_record` row per deleted media entry, series, franchise or
collection via `log_deleted_record`, staged in the same transaction as the
delete so they land or roll back together. A media entry is deleted as its
Delete deletes one: its cast rows go by `fk_casting_media`, its image
attachments are deleted, and its downloaded cover file and any image only it
used are removed after the commit, each only while nothing else uses it
(`image_release.release_media_entry_images`); then one
`data_control_logs` row — `Clean` / `Clean Orphans` / `Manual` — with
`rows_deleted` and a per-tab `details_json`. `scan` writes nothing; it is
read-only, like `check/duplicates`. It leaves out a media entry of a gated
type the caller cannot see, and an anomaly naming one (`scan_orphans(db,
viewer)`); apply's re-scan is unfiltered, since no action is limited by the
access mode.

### 8.9 The review pop-up

`CleanOrphansModal` in `frontend/src/pages/admin/CleanOrphans.jsx`, opened
from the Control Center's Calculate & Fix block. It scans as it opens and
again after every delete. Nothing is selected on load. Select-all skips rows created since
the last **successful** Backup — those are marked and must be ticked by hand,
because a row made ten minutes ago is indistinguishable from an orphan here.
With no successful Backup ever, every row counts as new and select-all selects
nothing. Delete asks to confirm with the count of rows ticked; once apply
answers, each row it spared is listed by name and tab with the server's reason
(`skipped`) above the new scan.

There is deliberately **no freshness gate**: in the workflow that creates the
garbage the sheet is *ahead* of the database, so "back up first" would rewrite
the garbage into the sheet and destroy the evidence.

---

## 9. Check duplicates / music / single-entry groups / catalogue structure / values not on their list / data completeness / relations / order steps / media entries without a known total

| Route | Function | Returns |
|---|---|---|
| `GET /check/duplicates` | `find_all_duplicates(db, viewer)` (`app/services/domain/duplicates.py`) | one key per check: `franchise`, `series`, `collection`, `character`, `anime`, `anime_movie`, `cartoon`, `movie`, `tv_show`, `manga`, `book`, `comic`, `game`, `h_comic`, `h_game`, `hentai`, `system_options`, `entities` — each a list of duplicate groups (lists of dicts, every row carrying its `system_id`). Media entries and series with no franchise are compared with each other. A gated type the caller's access mode cannot see is left out: its key is absent. Matching rules: [R2](business-logic/R02-duplicates-and-uniqueness.md#what-counts-as-a-duplicate). |
| `GET /check/without-franchise` | `find_without_franchise(db, viewer)` (`app/services/domain/structure_checks.py`) | `{entry_count, series_count, entries: [{system_id, public_id, media_type, name}], series: [{system_id, public_id, name}]}`: every media entry of the twelve types whose `media.franchise_id` is NULL, one query over the `media` supertable, sorted by `media_type` and then by name (case-folded), and every series whose `franchise_id` is NULL, by name; `name` is the display name, `media_type` the hyphenated owner type the Modify deep link takes. A gated type's media entries are left out, and not counted, for a caller whose access mode cannot see the type (`unseeable_gated_types`, `app/services/rbac/gated_types.py`), and a series carrying a label the mode hides likewise (`apply_series_visibility`). A check of its own, separate from `check/duplicates`. |
| `GET /check/franchises-without-type` | `find_franchises_without_type(db, viewer)` | `{count, franchises: [{system_id, public_id, name}]}`: every franchise whose `franchise_type` is NULL or only spaces and commas, by name; a franchise carrying a label the mode hides is left out (`apply_franchise_visibility`). |
| `GET /check/values-not-on-list` | `find_values_not_on_list(db, viewer)` (`app/services/domain/off_list_values.py`) | `{count, rows: [{record, name, link_type, link_id, field, value, list}]}`: one row per stored fixed-choice value its list does not offer ([options.md](options.md#the-values-not-on-their-list-check)) - on media entries, every account's list rows, game copies, book units (against their type's kinds), franchise type tokens, characters and identities, order steps and follows, Plan rows, notes and note marks. Tags are left out. A record of a media entry the caller cannot see (`apply_media_visibility`), and a franchise its mode hides, is left out and not counted. Read-only, logs nothing. |
| `GET /check/empty-groups` | `find_empty_groups(db, viewer)` | `{franchise_count, series_count, franchises, series}`: every franchise and every series no `media` row points at, by name, gated groups left out as above. Deletes nothing. |
| `GET /check/progress-above-total` | `find_progress_above_total(db, viewer)` (`app/services/domain/count_checks.py`) | `{count, rows: [{username, system_id, public_id, media_type, name, field, label, value, total, total_label, message}]}`: every list row of every account above the total it displays, by `progress_overruns` - the rule an edit is refused by ([R7](business-logic/R07-counts-and-totals.md#what-the-server-checks-on-counts-and-totals)) - one row per value above its total, by account, media type and name. A gated type the caller's mode cannot see is left out and not counted. Changes nothing. |
| `GET /check/book-totals` | `find_book_totals_over(db, viewer)` | `{count, books: [{system_id, public_id, name, arc_rows, arc_total, arcs_over, ch_sum, ch_total, chapters_over, book_type, wrong_kinds}]}`: every book with more arc rows than `arc_total`, or whose arc rows' `ch_count`s add up to more than `ch_total`, each only when that total is set, or holding unit rows of a kind its book type does not take (`BOOK_UNIT_KINDS_BY_TYPE`, read through `unit_kinds_for_type`), by name. `wrong_kinds` is those kinds, sorted, empty when none. Fewer rows than a total is not listed. Changes nothing. |
| `GET /check/order-steps-beyond-total` | `find_order_steps_beyond_total(db, viewer)` (`app/services/domain/order_checks.py`) | `{count, steps: [{step_id, order_public_id, order_name, system_id, public_id, media_type, name, ep_start, ep_end, total, unit}]}`: every order step of an anime, TV show, cartoon or comic (`RANGE_UNITS`; `unit` `episode` or `issue`) whose `ep_start` or `ep_end` passes its media entry's known total (`ep_total`, or `issue_total` for a comic), by order name and then the step's position. The order editor and the server refuse such a range, but a Pull restores a step as it was backed up, and a total can be lowered after the step was written. A step whose media entry the caller cannot see (`apply_media_visibility`) is left out and not counted. Not a Calculate All step. Changes nothing. |
| `GET /check/without-known-total` | `find_entries_without_known_total(db, viewer)` (`app/services/domain/unknown_totals.py`) | `{count, finished: [...], not_finished: [...]}`, each row `{system_id, public_id, media_type, name, release_status}`: every media entry of a type with a progress counter none of whose totals is set (`TOTALS`: anime, TV show, cartoon and hentai `ep_total`; manga `vol_total`, `ch_total`; book `ch_total`, `vol_total_original`, `vol_total_tw`; comic `issue_total`; h-comic `page_total`, `ch_total`), by media type and then name. One known total leaves a media entry out. `finished` holds a release status of Finished Airing, 完結 or 腰斬 (`airing_status` for the episode types, `serialization_status` for the rest), `not_finished` any other, a blank one included. A media entry the caller cannot see (`apply_media_visibility`) is left out and not counted. Not a Calculate All step. Changes nothing. |
| `GET /check/companies-without-igdb-link` | `find_companies_without_igdb_link(db, viewer)` (`app/services/domain/company_checks.py`) | `{count, companies: [{kind, system_id, public_id, name, entries: [{system_id, public_id, media_type, name}]}]}`: every studio (`kind` `studio`) and publisher credited on a Game or H-Game that has an `igdb_id`, where the company has none, each with the media entries it is credited on; studios first, then by name. A media entry of a gated type the caller cannot see is left out. Changes nothing. |
| `GET /check/mal-names-not-matched` | `find_mal_names_not_matched(db, viewer)` (`app/services/domain/mal_unmatched.py`) | `{count, none_found, several_found}`: every studio, author and illustrator a MAL fill held instead of creating, grouped by whether nothing or several rows matched; gated types the caller cannot see left out. Changes nothing. `POST /mal-names-not-matched/{id}/link` and `/create` settle one row (`link_to_existing`, `create_from`), unlogged. `mal_names_not_matched_counts(db)` gives the numbers alone. See [D2](business-logic/D2-will-create-reviewable-results.md#mal-names-not-matched). |
| `GET /check/sequels-not-linked` | `find_sequels_not_linked(db, viewer)` (`app/services/domain/relation_checks.py`) | `{count, rows: [{franchise: {system_id, public_id, name}, media_type, earlier, later}]}`: in the franchises Seed Sequel Relations skips because a relation names one of their media entries, every neighbouring pair its rule finds (`neighbouring_sequel_pairs`) with no relation of any kind between the two, in either direction, by franchise name, media type and season; each media entry `{media_type, system_id, public_id, name}` ([systems/relations.md](systems/relations.md#check-sequels-not-linked--find_sequels_not_linked-in-appservicesdomainrelation_checkspy)). A pair naming a media entry the caller cannot see is left out and not counted. Links nothing. |
| `GET /check/relation-pair-rules` | `find_relations_breaking_pair_rules(db, viewer)` | `{count, pairs: [{a, b, relations}], dlc: [relation]}`: every stored relation in a pair of media entries related more than once (any kinds, either direction), grouped by pair, and every DLC with a media entry that is not a Game or an H-Game at either end; a relation is `{system_id, relation_type, label, from, to}`. `count` is the distinct relations listed. A row naming a media entry the caller cannot see is left out and not counted. Changes nothing. |
| `GET /check/completeness?media_type=&tier=&page=` | `find_entries_by_tier(db, unseeable_gated_types(db, viewer), media_type)` (`app/services/domain/completeness.py`) | `{media_type, page_size, counts, sections: [{tier, page, entries: [{system_id, public_id, media_type, name, tier, needs: [{tier, fields: [{key, label, lacks_day}]}], marks}]}]}`: every media entry of the twelve types, or of `media_type`, in the section of the data completeness tier it shows, 50 rows a page per section, sorted by media type then name. `counts` holds every tier; `sections` is the asked `tier` alone, otherwise all five (Complete, Sufficient, Temporarily complete, Minimum, Incomplete). `needs` names each tier ranked above the row's own with the fields it still needs for it; a Complete row needs none. `lacks_day` is true on a date that holds a year or a year and month: it is listed because a date short of a day is not filled. The tier is computed for every media entry on every call ([R3](business-logic/R03-data-completeness.md#tiers)), in one batch of queries per type. A gated type the caller's access mode cannot see is left out and not counted. An unknown tier or type is 422. Needs `manage.pipelines`. |
| `GET /check/completeness/{media_type}/{entry_id}` | `entry_tier_row(db, media_type, entry)` | One row of that list, recomputed; asked for after a mark. 404 for a missing media entry or a gated type the caller cannot see; 422 for an unknown type. Needs `manage.pipelines`. |
| `GET /check/music` | `find_flagged_music(db, viewer)` (`app/services/domain/music_review.py`) | a list, one row per anime with a song list (`music_status` row) or a song (`op` / `ed` / `insert_songs` / `ost` row) that the **caller's own** note mark has on `Need`, `Pending` or `No Full Version` (`FLAGGED_MUSIC_STATUSES`), by display name: `system_id`, `public_id`, `anime_name_cn`, `anime_name_en`, `display_name`, `lists` (`[{kind, status}]`, flagged lists only, in song-list order) and `songs` (`[{section, title, status, locator}]`, flagged songs only, in song-list order then notes-page order). `Not Done` flags nothing: every list starts there. Per caller: the rows are catalogue, the statuses each account's own, so another account's statuses list nothing, and a caller without the `music_status` feature is listed nothing (`MusicReviewRow`, `app/schemas/review.py`). |
| `GET /check/alone-groups` | `find_alone_groups(db, viewer)` (`app/services/domain/alone_groups.py`) | `{franchise: [...], series: [...], collection: [...]}`: every franchise holding exactly one `media` row whose media entry is a Movie or an Anime Movie (`FRANCHISE_LONE_TYPES`), every series holding exactly one `media` row of any of the twelve types, and every collection holding exactly one franchise, less those whose lone member is the one recorded as reviewed (`alone_reviewed_media_id`, a collection's `alone_reviewed_franchise_id`), by sort name. A franchise or series row: `system_id`, `public_id`, `display_name`, `entry: {system_id, media_type, public_id, display_name}`; a collection row carries `franchise: {system_id, public_id, display_name}` instead of `entry` (`AloneGroupsReport`, `app/schemas/review.py`). A group the caller cannot see is left out, and so is one whose lone media entry is of a gated type the caller cannot see, or whose lone franchise its mode hides. Rules: [D2](business-logic/D2-will-create-reviewable-results.md#single-entry-groups). |
| `POST /check/alone-groups/{kind}/{system_id}/reviewed` | `mark_alone_group_reviewed(db, kind, system_id)` | records the group's current lone member - the media entry in `alone_reviewed_media_id`, a collection's franchise in `alone_reviewed_franchise_id` - and returns `{system_id, reviewed_id}`. 409 when the group does not hold exactly one member. |

None of them writes a log row; the reviewed action writes the one column.

---

## 10. The audit log (`DataControlLog`)

What the log shows: [D7](business-logic/D7-running-and-logging.md#data-control-log-run-history-on-the-control-center).

`log_data_control(db, action_main, action_specific, action_type, status, rows_added=0, rows_updated=0, rows_deleted=0, error_message=None, details_json=None, parent_id=None, rows_failed=0, started_at=None)` inserts one row into `data_control_logs`, commits on its own and returns the row's id (None when it could not be written); a failure to log is itself only logged, never raised. A batch run writes its own row last, once its outcome is known, so its operations log first and are linked afterwards: `log_run(db, child_ids, ...)` writes the run's row and `adopt_logs` points each id in `child_ids` at it. `run_all` (Fill All, Replace All) collects the ids through `run_fill` / `run_replace`'s `log_ids` and `execute_backup`'s; Pull All and an area Pull through `execute_pull_specific`'s; `run_calculate_all` through its own steps. `outcome_status(processed, failed)` is the status of an operation that ran to its end: `Success`, `Partial` or `Failed`.

| Column | Values used |
|---|---|
| `action_main` | `Fill`, `Replace`, `Pull`, `Backup`, `Calculate`, `Account` |
| `action_specific` | `Fill {label}`, `Fill All`, `Replace {label}`, `Replace All`, `Replace for single {label} entry`, `Pull {tab_name}`, `Pull All`, `Pull {area label}`, `Backup`, `Calculate All`, `Calculate & Review`, `Ids Read from Links`, `Post-processing`, `Seed Sequel Relations`, `Sync`, `Check Cover Images`, `Remove Uncast Characters`, `Remove Seasonal Rows No Anime Holds`, `Zero Free Games' List Price`, `Set Cover Image Fields`, `Delete Orphaned Covers`, `Download Missing Covers`, `Create Account`, `Edit Account`, `Delete Account`, `Approve Registration`, `Decline Registration` |
| `type` | `Manual` (a button on the admin page) or `Auto` (Backup at the end of Fill/Replace All, the nightly Backup, and the Calculate All after a Fill, Replace or Pull) |
| `status` | `Success`, `Partial`, `Aborted`, `Failed`, `Skipped` |
| `rows_added` / `rows_updated` | Pull counts; Fill/Replace put the processed count in `rows_updated` |
| `rows_failed` | Fill/Replace: entries that failed; Fill All / Replace All: their sum |
| `error_message`, `details_json` | failure text, or a Partial run's warnings; Backup's skipped and deleted tabs; a Pull's per-tab summary, warnings, unresolved references, ambiguous links, created entities and skipped tabs; Fill/Replace's `failed` names with their `reasons`, and any `warnings`; each Calculate All step's notes |
| `started_at` | when the operation began; the Details popup shows `timestamp - started_at` as its duration. Every pipeline row records it; the deletes and the smaller Calculate actions do not |
| `timestamp` | `get_taipei_now()`, when the row was written - the operation's end |

Status meanings:

- **Success** — the pipeline finished, no entry failed and no entry was skipped for a used-up rate limit.
- **Partial** — a Fill or Replace finished, and some of its entries failed while others did not, or a used-up rate limit (Comic Vine, the Steam storefront, OMDb) stopped it with entries left; `rows_failed` counts the failed ones and `details_json` names them, the skipped ones under `skipped_rate_limit`. A Fill All / Replace All whose operations lost entries is Partial too, and still ends in its Backup. A Backup that skipped a tab, a Pull that completed with warnings, and a Pull tab that skipped a row are Partial ([google-sheets.md](external-sources/google-sheets.md)).
- **Aborted** — the SSE client disconnected (`request.is_disconnected()` raised `CancelledError`); the current entry is rolled back and the count so far is recorded. Only Fill / Replace / Fill All / Replace All can be Aborted.
- **Skipped** — a Pull tab left out because it carries accounts or labels and the caller lacks `admin.authz`; `error_message` says so. It is one of the Pull run's operations.
- **Failed** — an exception escaped the pipeline, every entry a Fill or Replace tried failed, or (for `*All`) a sub-pipeline reported an error.

Who logs:

| Action | Logs |
|---|---|
| Fill / bulk Replace of one type from its own button | one row (`log_action=True`); the Calculate All after it logs a run of its own, `Auto` |
| Fill All / Replace All | one row for the run, plus one per type and the Auto `Backup` it ends in, each under the run's row; the Calculate All before the Backup logs a run of its own, `Auto` |
| single Replace | never (the route passes `log_action=False`) |
| Pull All | one `Pull All` row **plus** one row per tab (tabs run with `log_action=True`; a tab skipped for want of `admin.authz` is `Skipped`); the Calculate All after it logs a run of its own, `Auto` |
| Pull of an area | one `Pull {area label}` row **plus** one row per tab it pulled |
| Calculate All | one row for the run, plus one per step under it |
| Calculate & Review | one row for the run, the counts in its `details_json`, plus one per work step under it |
| Backup | one row |
| Remove Uncast Characters, Remove Seasonal Rows No Anime Holds, Zero Free Games' List Price | one row; `rows_deleted` / `rows_updated` is how many it changed |
| Cover maintenance (section 7) | one row each |
| An account change on `/users` or Pending Registrations (`app/routers/users.py`) | one `Account` row per change - create, edit (a `PATCH` that changes something, or new access modes), delete, approve, decline - `Manual`, `Success`, written after the change commits; `details_json` holds `account` (its username), `by` (the admin's) and, on an edit, `changed` (which settings, never a value). A refused change logs nothing |
| checks | nothing |

---

## 11. SSE event shapes

Fill, bulk Replace, Fill All and Replace All stream `text/event-stream`; every event is one line `data: {json}\n\n` built by `_sse(**payload)` in `runner.py`. Backup and Pull stream the same framing through `_relay` in `data_control.py`, with `: keepalive` comments between events; their `processing` events carry the tab name as `current_entry`, and their last event is described in [google-sheets.md](external-sources/google-sheets.md).

| `status` | Fields | When |
|---|---|---|
| `processing` | `current_entry`, `processed`, `total` | before each entry (`current_entry` = `display_name` or `"Unknown {label}"`), before post-processing (`"Running post-processing..."`, `total`/`total`), before each after-step (its message), and `"Calculating..."` then `"Synchronizing to Google Sheets..."` (1/1) in `*All` |
| `success` | `message`, `total`, `processed` | the pipeline finished; Fill's message may carry the budget note |
| `info` | `message`, `total: 0`, `processed: 0` | bulk Replace found nothing to replace |
| `calculating` | `message` | a Fill or bulk Replace of one type ended Success or Partial, and its Calculate All started |
| `calculated` | `message` (Calculate All's) | that Calculate All ended |
| `calculate_error` | `message` | that Calculate All failed; its rows say which step |
| `error` | `message` (plus `total: 1`, `processed` for the `*All` summary) | the pipeline crashed, or a sub-pipeline under `*All` did |

`run_all` re-emits every sub-pipeline event unchanged and reads them itself to add up `processed` and collect `error` messages. Nothing is emitted on Abort — the client is gone.

---

## 12. Route table — `/api/data-control`

All routes require `manage.pipelines`, declared on the router; the access mode is not consulted. `{key}` is a pipeline key: the hyphenated media types `anime`, `anime-movie`, `movie`, `tv-show`, `cartoon`, `manga`, `book`, `comic`, `game`, `h-comic`, `h-game`, `hentai`, plus `studio`, `publisher`, `person-mal`, `person-tmdb` and `character` (Fill only). Literal routes are declared before parameterised ones so `/fill/all` and `/pull` are never captured by a sibling.

| Method | Path | Params / body | Response | Does |
|---|---|---|---|---|
| POST | `/fill/all` | — | SSE | Fill All (eleven media types plus studio, publisher, person-mal, person-tmdb and character; no comic) then Auto Calculate All and Auto Backup; 409 under the pipeline lock |
| POST | `/replace/all` | — | SSE | Replace All (eleven types; no comic) then Auto Calculate All and Auto Backup; 409 under the pipeline lock |
| POST | `/fill/{key}` | — | SSE | Fill one type (all seventeen keys, studio, publisher, person-mal, person-tmdb and character included) |
| POST | `/replace/{key}` | — | SSE | bulk Replace one type; **not registered for `comic`** (`replace_select is None`) or `studio` / `publisher` / `person-mal` / `person-tmdb` / `character` (`fill_only`) — `game` (IGDB, then Steam) and `h-game` (DLsite, IGDB, Steam) are registered |
| POST | `/replace/{key}/{entry_id}` | path `entry_id` = `system_id` | 200 JSON `{"status": "success", "message"}`, or `{"status": "warning", "message", "warnings"}` when a source failed or warned (comic's spent Comic Vine budget among them) and the entry is saved with what the others wrote; 404 when the entry is missing, 500 when the replace raised | single Replace (the twelve media keys; **not registered for `studio`, `publisher`, `person-mal`, `person-tmdb` or `character`**) |
| POST | `/backup` | — | SSE (`processing` per tab, then `success`, `warning` (a tab skipped) or `error`; keepalive comments); **409** while another Backup, a Pull, or a Fill, Replace or Calculate runs | Backup every tab, delete every tab not on the list; finishes even if the client disconnects |
| POST | `/pull` | — | SSE (`processing` per tab, then Pull All's result `{"status": "success" or "warning", "message", "tabs", "details": {tab: processed}, "warnings", ...}`, or `{"status": "error", "message"}` when the last Backup did not complete, or a tab was unreadable or failed; keepalive comments); **409** while another Pull, a Backup, or a Fill, Replace or Calculate runs | Pull All; finishes even if the client disconnects |
| GET | `/pull/areas` | — | JSON `[{key, label, tabs}]`; a gated type's area only for a session that may see the type | the areas `/pull/areas/{area}` takes |
| POST | `/pull/areas/{area}` | path `area` = a key from `/pull/areas` (`anime`, `groups`, `options`, ...) | SSE as `/pull`; **400** `Unknown pull area: ...` before the stream for anything else; **409** as `/pull` | Pull one area: its parent tabs whole, its own tabs, its child tabs filtered |
| GET | `/clean/scan` | — | JSON `{tabs, totals, last_backup_at, anomalies}`; **503** when a tab is unreadable, or empty while its local table holds rows | find rows the sheet no longer mentions; read-only, logs nothing |
| POST | `/clean/apply` | body `{"items": [{"tab", "system_id"}]}` | JSON `{deleted, per_tab, skipped}`; **503** as above, and nothing is deleted | re-scan, then delete only the named ids that are still orphans |
| POST | `/calculate/all` | — | JSON `{"status", "message", "owner_missing"}`; 500 `{step}: {error}` on failure | Calculate All |
| POST | `/calculate/review` | — | JSON `{"status", "counts"}`, see section 6.1; 500 `{step}: {error}`; 409 under the pipeline lock | Calculate & Review |
| GET | `/check/review-counts` | query `logic` (repeatable, optional) | JSON `{logic: {name: n}}`; 422 for an unknown logic | Calculate & Review's counts again, without the work steps; read-only, logs nothing |
| GET | `/calculate/check-cover-image` | query `entry_type` (optional, an Anime `airing_type`) | JSON, see section 7 | cover check |
| DELETE | `/calculate/delete-orphaned-covers` | — | `{"status", "deleted_count"}` | delete orphaned cover files |
| POST | `/calculate/set-cover-image-fields` | — | `{"status", "updated_count"}` | link existing files to rows, entities included |
| POST | `/calculate/download-missing-covers` | body `{"system_ids": [..]}` (optional; default all) | `{"status", "message", "downloaded", "total", "skipped_uploads", "skipped_no_source", "failed"}` | re-download missing covers |
| GET | `/check/uncast-characters` | — | `{"status", "count", "characters"}` | list characters with no casting; read-only, logs nothing |
| POST | `/calculate/remove-uncast-characters` | body `{"system_ids": [..]}` (required) | `{"status", "message", "removed_count", "skipped_count"}`; logged `Calculate` / `Remove Uncast Characters` | delete the named characters that are still uncast, with their identities and images ([credits-and-tags.md](systems/credits-and-tags.md#mal-a-characters-link-and-a-cast-import)) |
| GET | `/check/orphan-seasonal-rows` | — | `{"status", "count", "rows": [{"user_id", "username", "seasonal"}]}` | list every seasonal row whose season no anime holds, with all four counts zero and no rating, newest season first; read-only, logs nothing ([D2](business-logic/D2-will-create-reviewable-results.md#seasonal-rows-no-anime-holds)) |
| POST | `/calculate/remove-orphan-seasonal-rows` | body `{"rows": [{"user_id", "seasonal"}, ..]}` (required) | `{"status", "message", "removed_count", "skipped_count"}`; logged `Calculate` / `Remove Seasonal Rows No Anime Holds` | delete the named rows that still qualify; one an anime now holds, or with a count or a rating, is skipped |
| GET | `/check/free-games-with-list-price` | — | `{"status", "count", "entries", "owner_found"}` | list the games and h-games the installation owner holds a Free copy of whose list price is not 0 in all three regions; read-only, logs nothing (`find_free_games_with_list_price`, `app/services/domain/game_price_checks.py`) |
| POST | `/calculate/zero-free-games-list-price` | body `{"system_ids": [..]}` (required) | `{"status", "message", "updated_count", "skipped_count"}`; logged `Calculate` / `Zero Free Games' List Price` | set the three `price_original_*` to 0 on the named entries that still qualify - a Free copy held by the installation owner, a list price not already all 0, a type the caller may see (`zero_free_games_list_price`) |
| GET | `/check/bought-copies-without-list-price` | — | `{"status", "count", "copies", "owner_found"}` | list the installation owner's Bought copies whose game has no list price in any region; read-only, logs nothing (`find_bought_copies_without_list_price`) |
| GET | `/check/duplicates` | — | JSON, see section 9 | duplicate report |
| GET | `/check/without-franchise` | — | JSON `{entry_count, series_count, entries, series}`, see section 9 | every media entry and series with no franchise; read-only, logs nothing |
| GET | `/check/franchises-without-type` | — | JSON `{count, franchises}`, see section 9 | every untyped franchise; read-only, logs nothing |
| GET | `/check/values-not-on-list` | — | JSON `{count, rows}`, see section 9 | every stored fixed-choice value off its list; read-only, logs nothing |
| GET | `/check/empty-groups` | — | JSON `{franchise_count, series_count, franchises, series}`, see section 9 | every franchise and series holding no media entry; read-only, logs nothing |
| GET | `/check/progress-above-total` | — | JSON `{count, rows}`, see section 9 | every list row above the total it displays; read-only, logs nothing |
| GET | `/check/book-totals` | — | JSON `{count, books}`, see section 9 | every book whose arc rows pass its arc or chapter total, or holding unit rows its type does not take; read-only, logs nothing |
| GET | `/check/order-steps-beyond-total` | — | JSON `{count, steps}`, see section 9 | every order step whose range passes its media entry's known total; read-only, logs nothing |
| GET | `/check/without-known-total` | — | JSON `{count, finished, not_finished}`, see section 9 | every media entry with a progress counter and no known total; read-only, logs nothing |
| GET | `/check/sequels-not-linked` | — | JSON `{count, rows}`, see section 9 | the neighbouring season pairs of curated franchises with no relation; read-only, logs nothing |
| GET | `/check/relation-pair-rules` | — | JSON `{count, pairs, dlc}`, see section 9 | the stored relations breaking one relation per pair or DLC only between games; read-only, logs nothing |
| GET | `/check/completeness` | query `media_type`, `tier`, `page` | JSON `{media_type, page_size, counts, sections}`, see section 9; 422 unknown tier or type | every media entry by its data completeness tier; read-only, logs nothing |
| GET | `/check/completeness/{media_type}/{entry_id}` | - | JSON one row, see section 9; 404, 422 | one media entry's row of that list; read-only, logs nothing |
| GET | `/check/music` | — | JSON, see section 9 | anime with music waiting |
| GET | `/check/alone-groups` | — | JSON, see section 9 | Single-Entry Groups: franchises, series and collections with one member |
| POST | `/check/alone-groups/{kind}/{system_id}/reviewed` | path `kind` = `franchise`, `series` or `collection` | `{system_id, reviewed_id}`; 404 unknown group, 409 when it no longer holds exactly one media entry (a collection: one franchise), 422 any other kind | mark the group's lone member reviewed |

Fill / Replace routes for media types are generated from `PIPELINES` at import time, and a Pull area from `MEDIA_TYPE_FOR_TAB`; adding a type to those registries adds its routes and its area. The generic listing in [api.md](api.md) covers the same paths in the context of every router.
