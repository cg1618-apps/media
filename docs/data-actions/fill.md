# 4. Fill (fetch what is missing)

Last verified: 2026-12-12

Steps and pick rules: [D4](../business-logic/D4-autofill-fill-and-replace.md#fill-per-type). `run_fill(spec, db, request, ...)` in `runner.py` is an SSE generator. What varies per type comes from `PIPELINES[key]` in `specs.py`.

Steps:

1. If the spec has `pre_run`, run it first — game and h-game use it to drop the cached Steam library. Load every row of `spec.model`. If the spec has `extract_id`, run it on **every** entry ([below](#ids-read-from-links)) and commit.
2. Clear settled source values ([why here](../systems/aliases.md#settled-values-are-cleared)), then queue the entries where `spec.fill_eligible(db, entry)` is true. Eligibility is Fill's own per-type logic and does not read the data completeness tier ([D4](../business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type)). An empty queue → one progress message `"No entries need filling."`. Otherwise `spec.prime`, if any, runs with the queue: anime, anime-movie, manga and book fetch the queued entries' [AniList](../external-sources/anilist.md) records in blocks of 50.
3. Per queued entry:
   - Check the client is still connected. If `spec.budget` exists and returns `False` - the source's rate limit is used up - stop, and keep the names of every entry not yet reached as skipped.
   - Emit progress with the entry's `display_name`, run `spec.fill` in a worker thread (so the event loop and other requests stay alive during the synchronous `requests` calls) inside a [fetch report](../external-sources/README.md#a-failed-fetch), and commit. Then sleep `spec.fill_sleep`, if set.
   - An entry whose fill raised is rolled back, logged and counted failed with the error as its reason. An entry whose sources reported a failure keeps what the other sources wrote - it is committed - and is counted failed with those reasons. A warning alone does not fail it. The run continues either way.
   - A field marked Does not exist is never written: the fetch runs inside `marked_fields_kept`, which puts back whatever it wrote into one ([R3](../business-logic/R03-data-completeness.md#does-not-exist-mark)). The single Replace runs the same way.
4. Emit `"Running post-processing..."` and run the type's post-processing (`spec.post_process`, every media type has one) on **every** media entry of the type, not just the queue, then commit. One that raises is logged and skipped.
5. Run each `fill_after` step in order, emitting its message first, and commit after each. The last is always the type's Sync (`"Sync: {label}..."`). Under Fill All a Sync leaves its Tag scopes part to the run, which adds them once after the last type.
6. Log `Fill` / `Fill {label}` with `rows_updated` = entries filled and `started_at` = when the run began, and send the final SSE `success` message, carrying `failed` (the count).

**The log row's status** is `Success`; `Partial` when some entries failed and some filled, or a used-up rate limit skipped any, even when nothing failed; `Failed` when every entry it tried failed. `rows_failed` counts the failed entries.

**Its `details_json`** holds, each only when it applies:

| Key | Holds | Added to the final message |
|---|---|---|
| `failed`, `reasons` | the failed names, and `{name: [reasons]}`; a reason reads `"<source>: fetch failed (<detail>)"` | `"N entries failed; their names are in the log."` |
| `warnings` | `{name: [warnings]}` | — |
| `skipped_rate_limit` | the names a used-up rate limit skipped | `"N entries skipped - the source's rate limit is used up (A, B). Run again later to finish."` |
| `ratings_not_refreshed` | the names whose OMDb request the spent daily quota skipped; such an entry counts as filled when nothing else failed | `"N entries' ratings were not refreshed - the OMDb daily quota is spent; their names are in the log."` |

Per type, from `specs.py`. **No tags** in the second column means every tag field is empty and no value of the source is recorded for the entry (`needs_source_values(db, e.system_id, "<type>", "<source>")`; [when Fill asks for genres](../systems/aliases.md#tagging-fill-and-replace)).

| Key | Eligible when | Autofill | Sleep | Post-process (every entry) | After steps (in order) | Budget |
|---|---|---|---|---|---|---|
| `anime` | `mal_id` set and `has_missing_values_anime`, `has_missing_credits(db, "anime", e)` or `has_missing_values_anilist(db, e)`, **or** no tags (`mal`) | `autofill_anime_from_mal(e, force_replace_ratings=False, db=db)`, then `autofill_from_anilist(e, ANIME, db, overwrite=False)` | `MAL_PAUSE` = 1 s | `anime_post_processing` | `"Deriving episode counts..."` → `derive_ep_previous_all_anime`; `"Sync: Anime..."` → `run_sync_anime` | — |
| `anime-movie` | `mal_id` set and `has_missing_values_anime_movie` (`length_min` among its columns), `has_missing_credits(db, "anime-movie", e)` or `has_missing_values_anilist(db, e)`, **or** no tags (`mal`) | `autofill_anime_movie_from_mal(e, force_replace_ratings=False, db=db)`, then `autofill_from_anilist(e, ANIME, db, overwrite=False)` | 1 s | `anime_movie_post_processing` | `"Sync: Anime Movie..."` → `run_sync_anime_movie` | — |
| `movie` | `imdb_id` set and `has_missing_values_movie(db, e)` (a column of `MOVIE_FIELDS_TO_FILL` blank, or no director credit), **or** no tags (`tmdb`) | `autofill_movie_from_imdb(e, db, force_replace_ratings=False)` | 0 | `movie_post_processing` | `"Sync: Movie..."` → `run_sync_movie` | `_omdb_open` |
| `tv-show` | `imdb_id` set and `has_missing_values_tv_show` (`TV_SHOW_FIELDS_TO_FILL` on TV or with no airing type, `SPECIAL_FIELDS_TO_FILL` on a Special), **or** no tags (`tmdb`) | `autofill_tv_show_from_imdb(e, db, force_replace_ratings=False)` | 0 | `tv_show_post_processing` | `"Sync: TV Show..."` → `run_sync_tv_show` | `_omdb_open` |
| `cartoon` | `imdb_id` set and `has_missing_values_cartoon` - every airing type: `CARTOON_TV_FIELDS_TO_FILL` on TV, `CARTOON_MOVIE_FIELDS_TO_FILL` on Movie, `SPECIAL_FIELDS_TO_FILL` on anything else, **or** no tags (`tmdb`) | `autofill_cartoon_from_imdb(e, db, force_replace_ratings=False)` | 0 | `cartoon_post_processing` | `"Sync: Cartoon..."` → `run_sync_cartoon` | `_omdb_open` |
| `manga` | `mal_id` set and `has_missing_values_manga`, `has_missing_credits(db, "manga", e)` or `has_missing_values_anilist(db, e)`, **or** no tags (`mal`) | `autofill_manga_from_mal(e, force_replace_ratings=False, db=db)`, then `autofill_from_anilist(e, MANGA, db, overwrite=False)` | 1 s | `manga_post_processing` | `"Sync: Manga..."` → `run_sync_manga` | — |
| `book` | Two branches: `mal_link` set and `has_missing_values_book` or `has_missing_credits(db, "book", e)` (or, with a `mal_id`, `has_missing_values_anilist(db, e)` or no tags (`mal`)); **or** `mal_link` unset, `openlibrary_id` set, and `has_missing_values_book_openlibrary(db, e)` | `autofill_book_from_mal(e, force_replace_ratings=False, db=db)` then `autofill_from_anilist(e, MANGA, db, overwrite=False)` when `mal_link` is set, else `autofill_book_from_openlibrary(e, db)` alone | 1 s | `book_post_processing` | `"Sync: Book..."` → `run_sync_book` | — |
| `comic` | `comicvine_id` set and `has_missing_values_comic(db, e)` | `autofill_comic_from_comicvine(e, db)` | `COMICVINE_PAUSE` = 1 s | `comic_post_processing` | `"Sync: Comic..."` → `run_sync_comic` | `comicvine_rate_limiter.has_capacity` |
| `game` | `igdb_id` set and `has_missing_values_game(e)`, `has_missing_credits(db, "game", e)` or no tags (`igdb`; the four game tag fields and Label), **or** `needs_igdb_id_lookup(e)` (a public IGDB link and no id), **or** `has_missing_values_game_steam(e)`, **or** `has_unlinked_igdb_companies(db, e)` (an `igdb_id`, and a credited studio or publisher with none) | `_fill_game`: `autofill_igdb_id_from_link(e)`, `autofill_game_from_igdb(e, db)`, `autofill_game_from_steam(e, db, overwrite=False)`, then `autofill_cover_from_steam(e)` and `autofill_cover_from_steam_header(e)` while the cover is empty | `STEAM_PAUSE` = 0.5 s | `game_post_processing` | `"Sync: Game..."` → `run_sync_game` | `steam_store_rate_limiter.has_capacity` |
| `h-comic` | `mal_id` set and `has_missing_values_h_comic` (`serialization_status`, `release_date`, `end_date` or the cover blank, or `ch_total` on a `完結` KR entry) | `autofill_h_comic_from_mal(e, db=db)` - no AniList | `MAL_PAUSE` = 1 s | `h_comic_post_processing` | `"Sync: H-Comic..."` → `run_sync_h_comic` | — |
| `h-game` | as game less the tag clause (`has_missing_credits(db, "h-game", e)`, the unlinked-company clause included), **or** `has_missing_values_h_game_dlsite(db, e)` | `_fill_h_game`: DLsite, then game's IGDB and Steam autofills, then the Steam and IGDB covers ([order](../external-sources/dlsite.md#the-h-game-order-and-why-the-cover-comes-dlsite-steam-igdb-steams-header)) | `STEAM_PAUSE` = 0.5 s | `h_game_post_processing` | `"Sync: H-Game..."` → `run_sync_h_game` | `steam_store_rate_limiter.has_capacity` |
| `hentai` | `mal_id` set and `has_missing_values_hentai` (`airing_status`, `release_date`, `ep_total` or the cover blank) | `autofill_hentai_from_mal(e, db=db)` - also the Official site / Twitter reference rows; no AniList | `MAL_PAUSE` = 1 s | `hentai_post_processing` | `"Sync: Hentai..."` → `run_sync_hentai` | — |
| `studio` | `mal_id` set and `has_missing_values_studio`, **or** an IGDB source (`has_igdb_source`: an `igdb_id`, or a `www.igdb.com/companies/<slug>` link) and `has_missing_values_company_igdb(e, "studio")` (`igdb_link`, `logo_file`, `founded_date`, `website_url` or `countries` blank) | `autofill_studio_from_sources(e)`: `autofill_studio_from_mal`, then the slug lookup and `autofill_company_from_igdb` - blank columns only, so IGDB fills what MAL left | `MAL_PAUSE` = 1 s | — | — | — |
| `publisher` | an IGDB source and `has_missing_values_company_igdb(e, "publisher")` (as studio's, `country` for `countries`) | `autofill_publisher_from_igdb(e)`: the slug lookup, then `autofill_company_from_igdb` | `IGDB_PAUSE` = 0.25 s | — | — | — |
| `person-mal` | `mal_id` set and `has_missing_values_person` — whatever role the person holds | `autofill_person_from_mal(e, db)` | `MAL_PAUSE` = 1 s | — | — | — |
| `person-tmdb` | `imdb_id` set and `has_missing_values_person_tmdb` (`name_en`, `photo_file` or `gender` blank) | `autofill_person_from_tmdb(e, db)` | 0 (`tmdb_rate_limiter` throttles each call) | — | — | — |
| `character` | `mal_id` set and `has_missing_values_character` | `autofill_character_from_mal(e)` | `MAL_PAUSE` = 1 s | — | — | — |

A media entry admitted by any one clause still runs every autofill of its type, each of which skips what it has nothing to do for.

## Ids read from links

Each type's `extract_id` parses the ids out of the pasted links. A link that carries no id leaves the stored one untouched: a `www.igdb.com` **slug** URL, a `steamcommunity.com` hub link and a Comic Vine issue URL all do.

| Types | `extract_id` | Reads |
|---|---|---|
| anime, anime-movie | `apply_extract_mal_id_anime` | `mal_link` |
| hentai | `apply_extract_hentai_ids` | `mal_link`, and `anidb_link`; nothing fetches from AniDB, so the AniDB id is only kept |
| movie, tv-show, cartoon | `apply_extract_imdb_id` | `imdb_link` |
| manga, h-comic | `apply_extract_mal_id_manga_book` | `mal_link` |
| book | `apply_extract_book_ids` | `mal_link` and `openlibrary_link`, since one entry can carry both |
| comic | `apply_extract_comicvine_id` | `comicvine_link` |
| game, h-game | `apply_extract_game_ids` | `igdb_link` and `steam_link`, since a game can carry either or both |
| studio | `apply_extract_studio_ids` | a MAL producer link (`myanimelist.net/anime/producer/<id>/<slug>`, [its own pattern](../external-sources/tenrai.md#the-client)) and an `api.igdb.com/v4/companies/<id>` link |
| publisher | `apply_extract_igdb_id_company` | the same IGDB link |
| person-mal | `apply_extract_mal_id_person` | `myanimelist.net/people/<id>/<slug>` |
| person-tmdb | `apply_extract_imdb_id_person` | `imdb.com/name/nm<digits>/`, stored as the string `nm<digits>` |
| character | `apply_extract_mal_id_character` | `myanimelist.net/character/<id>/<slug>` |

Every person write derives both person ids, through `apply_extract_person_ids`.

## Notes per source

**Book's two Fill sources.** `mal_link` wins when both ids are present — Tenrai returns strictly more (`serialization_status`, `end_date`, volume/chapter totals, ratings) than Open Library ever will. [Open Library](../external-sources/open-library.md) only ever fills a book that has no `mal_link`. [Replace](replace.md) routes the same way.

**Fill writes scores and ranks only where they are empty**: the MAL and IMDb fills pass `force_replace_ratings=False`, and AniList `overwrite=False`. [Replace](replace.md) is what rewrites them.

**Movie, TV Show and Cartoon ask each source only for what is empty.** So an entry that lacks only its rating costs one or two OMDb requests and no TMDB request. Which columns count, how a Special is routed, the daily quota and every write rule are [TMDB and OMDb](../external-sources/tmdb-omdb.md#when-each-source-is-asked).

**AniList is a second source on anime, anime movie, manga and book**, run after Tenrai (for book, only on the Tenrai branch) and keyed on the `mal_id` the entry already carries. An empty rating, rank, popularity rank or AniList reference row makes the entry Fill-eligible (`has_missing_values_anilist`), except the three values of an unreleased entry ([AniList](../external-sources/anilist.md)).

**Genres, themes, modes and platforms go through the alias layer**, for Fill and Replace alike ([systems/aliases.md](../systems/aliases.md)). The ordinary course is two Fills: the first records the values, the owner settles them on the Alias Review page, and the next clears them and skips the entry. An entry with one value still pending stays out of Fill until it is settled; one whose source returns no genre, or only blocked ones, is selected again on every Fill.

**The four MAL autofills credit studios and authors** into a role that has no credit: studios on anime and anime movie, Story and Art people as `author` / `illustrator` on manga and book ([Tenrai](../external-sources/tenrai.md#what-autofill-actually-writes-fill-only-vs-overwrite)). The cover re-download writes no credit. A role Fill's source credits that has no credit and is not marked Does not exist makes the entry Fill-eligible (`has_missing_credits`, `app/services/domain/checking.py`). The roles are `FILL_CREDIT_ROLES`: studio on anime and anime movie, author and illustrator on manga and book, studio and publisher on game, studio on h-game.
