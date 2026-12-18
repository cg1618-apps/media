# 5. Replace (re-fetch and overwrite)

Last verified: 2026-12-12

## 5.1 Bulk — `run_replace(spec, ...)` (SSE)

0. If the spec has `pre_run`, it runs first, as in Fill — game and h-game drop the cached Steam owned-games library, so the run reads today's playtime.
1. `spec.replace_select(db)` picks the entries with any of these not null:

   | Types | Ids and links |
   |---|---|
   | anime, anime-movie, manga, h-comic, hentai | `mal_id`, `mal_link` |
   | book | the same, or `openlibrary_id`, `openlibrary_link` |
   | game | `steam_appid`, `steam_link`, `igdb_id`, `igdb_link` |
   | h-game | as game, or `dlsite_link_jp`, `dlsite_link_tw` |
   | movie, tv-show, cartoon (any airing type) | `imdb_id`, `imdb_link` - the [stalest ratings first](../external-sources/tmdb-omdb.md#bulk-replace-order) |
   | comic | `replace_select=None` — **no bulk Replace** |

   Except for the IMDb three, they come in no particular order.
2. Zero entries → a progress event `"No {type} entries found to replace"`, and the run goes on to step 4. Otherwise, if the spec has `prime`, it runs with the selected entries (the AniList batch, as in Fill's step 2).
3. Per entry, exactly as [Fill's step 3](fill.md#4-fill-fetch-what-is-missing), the `budget` check included, with `spec.replace(db, entry, bulk=True)`; then `replace_sleep`: 1 s for the MAL types (anime, anime-movie, manga, book, h-comic, hentai), 0 for the TMDB/OMDb types, `STEAM_PAUSE` = 0.5 s for game and h-game.
4. Post-processing over **every** media entry of the type, fetched or not, as Fill's step 4 - also when no entry has a link.
5. `replace_after` steps, each committed: the same as the type's `fill_after`, ending in the type's Sync (movie's included). Under Replace All the Tag scopes are added once, after the last type, as in Fill All.
6. Log `Replace` / `Replace {label}`, `rows_updated` = replaced count, with the status, `rows_failed`, `details_json` and `started_at` Fill's step 6 describes.

### What `spec.replace` runs, per type

Each type's `apply_single_replace_<type>(db, e, bulk=bulk)` derives the ids from the links, runs the type's autofills ([which, in order](../external-sources/pipelines-and-services.md)) and ends in its post-processing. Score, rank and progress columns are overwritten; everything else is fill-only ([Overwritten or fill-only](../external-sources/README.md#overwritten-or-fill-only)). What differs:

- **Anime movie**: the bulk run passes `write_release_type=False`, so a bulk Replace never rewrites `release_type`, while the single Replace writes it over a stored `Cinema`.
- **Movie, TV show, cartoon** pass `always_fetch=bulk`: the bulk run asks TMDB for every entry and OMDb for every entry within the daily quota, while the single Replace asks each source only while it has an empty column to fill ([When each source is asked](../external-sources/tmdb-omdb.md#when-each-source-is-asked)).
- **Book**: one with no `mal_link` and an `openlibrary_id` runs `autofill_book_from_openlibrary` (fill-only); every other book runs MAL and AniList.
- **Game**: every source, as Fill. `derive_steamdb_source` runs between IGDB and Steam: it costs no request and comes before the Steam fetch, so the link lands even when the storefront is out of budget, and after IGDB, so an appid IGDB just supplied gets its row.
  - In a bulk run the `budget` gate (the Steam limiter) is checked for every entry, IGDB-only ones included, because IGDB can hand Steam an appid mid-entry.
  - The single Replace skips Steam with a warning when the storefront window has no room for the game ([Throttling](../external-sources/steam.md#throttling)).
- **H-Game**: the same, with DLsite first and IGDB's cover after Steam's capsule.
- **H-Comic**: Tenrai alone; the region rule and the label are the spec's syncs.
- **Hentai**: Tenrai alone, then the `ep_total` clamp (`apply_validate_episode_math`).

### Replace All

`execute_replace_all` → `run_all("Replace", REPLACE_ALL, ...)` covers the eleven types with `in_replace_all=True` — game, h-comic, h-game and hentai included — (comic, studio, publisher, person-mal, person-tmdb and character excluded), then Calculate All - adding the Tag scopes once - and Backup (both `Auto`), one master row `Replace` / `Replace All`, same error handling as [Fill All](fill-sources.md#fill-all).

**Replace tags only a media entry that holds no tag, as Fill does**, so a tag
removed by hand is not brought back
([systems/aliases.md](../systems/aliases.md#tagging-fill-and-replace)).

## 5.2 Single entry — `run_replace_single(spec, db, entry_id, ...)`

The detail page's **Autofill & update**, and what the Add page (after a create) and Modify's **Save & Replace** (after a save) call. Returns a status dict, never raises. `action_specific` is `"Replace for single {label} entry"`.

1. Look up `spec.model.system_id == entry_id`; missing → logs `Failed` (`"{label} not found 404"`) and returns `status_code: 404`.
2. If the spec has `replace`, run it with `bulk=False` in a worker thread inside a fetch report; clear the marks of the fields it filled; commit. A source that failed or warned does not undo what the others wrote.
3. Run the type's Sync (`single_after`, `run_sync_<type>`; every media type has one) and commit it. A Sync that raises is rolled back on its own: the fetched values stay saved, and the answer is a yellow warning naming it - `"Sync: {label} failed: {error}"` - not an error.
4. With nothing reported: log `Replace` / `Success` with `rows_updated=1`; return `{"status": "success", "message": "Successfully updated {display_name}."}`. With a failure or warning reported: log `Partial` (a failure) or `Success` (warnings only) with the reasons in `details_json`, and return `{"status": "warning", "message": "{display_name} saved, but: {reasons joined by '; '}", "warnings": [...]}`. Any exception → rollback, log `Failed`, `status_code: 500`.

**A used-up rate limit skips its source, never the save.** The entry keeps what the other sources wrote, and the answer carries one of these warnings:

| Type | Warning |
|---|---|
| Comic (one fill-only Comic Vine fetch, `_replace_comic`) | `"Comic Vine: hourly budget spent; try again later"` |
| Movie, TV Show, Cartoon | `"OMDb: daily quota spent; ratings not refreshed"` |
| Game, H-Game | `"Steam: storefront limit reached; try again later"` |

The route `POST /replace/{key}/{entry_id}` calls it with `action_type="Manual"`, `log_action=False` — so a single Replace never writes a `DataControlLog` row, whichever page triggers it.

## What a save derives

A save fetches nothing: the media routers' `POST`, `PUT` and `PATCH` run no source (`app/routers/_factory.py`). The sources and the type's Sync run on the single Replace, on Fill and on bulk Replace. After a create, the Add page calls the single Replace and re-reads the entry (`enrichEntry`, `frontend/src/lib/enrich.js`), and so does Modify's **Save & Replace**; Modify's **Save** does not.

What a save does derive is one server function, `run_save_derivations` (`app/services/domain/save_derivations.py`), called after the row, its parents and its list row are written and before the commit. In this order:

1. Ids read from links (`link_ids.read_ids_from_links`).
2. The type's post-processing (`post_processing.POST_PROCESSORS`, ending in the status default and Completion agreement).
3. The built-in orders of the entry's franchise, series and collection, and of those it left.
4. Anime, Movie, TV Show, Cartoon and Comic: the size groups of its franchise and series.
5. Anime: the empty previous-episode counts of its franchise and series group, and the missing seasonal rows - these two in a savepoint each, so a failure there is logged and does not block the save.

The whole save, step by step, is [D5](../business-logic/D5-saves.md).
