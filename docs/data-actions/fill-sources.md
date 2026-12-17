# Fill: per source and entity

Last verified: 2026-12-12

**Game's Fill.** Every type in `MEDIA_TABLES` needs a spec in `PIPELINES` -
`tests/api/test_pipeline_runner.py` asserts it, and the data-control route builder generates
`/api/data-control/fill/game` and `/replace/game/...` from the registry. The
Steam autofill also writes the Metacritic reference row from the same answer.
No source writes the three `hltb_*` times or the HowLongToBeat reference row;
they are typed by hand. The SteamDB row is derived in `post_process`
(`game_post_processing`) rather than in `fill` — it fetches nothing, and
post-processing runs over every media entry in the run rather than only the
queue, which is what lets it reach a game whose columns `fill_eligible`
already considers complete. A media entry admitted by any one clause of
`fill_eligible` still runs every autofill, each of which skips what it has
nothing to do for.

**Game's Replace runs every source too**, in Fill's order (section 5 has
what each overwrites). IGDB stays fill-only for its columns: nothing in an
IGDB record drifts, and overwriting would rewrite hand-shortened names,
curated tags and chosen covers for no new information. It runs because it
can supply the appid Steam keys off, so one Replace (or one press of the
detail page's Autofill button) finishes a media entry that carries only an
IGDB link.

**IGDB's half of Fill Game has no budget guard**, unlike Comic. IGDB's limit
is 4 requests/second with no hourly quota, so the client's sliding-window
limiter paces the run and nothing ever has to abandon it part-way;
`has_missing_values_game` looks only at `GAME_FIELDS_TO_FILL` (`igdb_link`,
`release_date`, `cover_image_file`) — deliberately **not** at the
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
(`_steam_store_open`, [external-sources/steam.md](../external-sources/steam.md#throttling)). See [external-sources/igdb.md](../external-sources/igdb.md) and
[external-sources/steam.md](../external-sources/steam.md).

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
[external-sources/igdb.md](../external-sources/igdb.md#companies).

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
take the entry's model and owner type, so they write the credits and cover
under `h-game`, skip a credit or tag whose scope lacks it (`publisher`, and
every tag: `game_genre`, `game_theme`, `game_mode` and `game_platform` serve
game alone, and h-game's own `h_game_genre` / `h_game_theme` have no aliases,
so an h-game records and tags nothing from IGDB), write a column only when `h_game` has it (no
`hours_played`, no Metacritic score), and look the DLC parent up among
h-games. Its own fill, `_fill_h_game`, and Replace,
`apply_single_replace_h_game`, run `autofill_h_game_from_dlsite` first, the
IGDB slug lookup, IGDB with its cover held back, Steam (with the same
`overwrite` as game's: `False` in Fill, `True` in Replace), then
`autofill_cover_from_steam`,
`autofill_game_cover_from_igdb` and `autofill_cover_from_steam_header` - so
the cover comes from DLsite, then Steam's library capsule, then IGDB, then
Steam's header image ([external-sources/dlsite.md](../external-sources/dlsite.md)). Its
`fill_eligible` adds a fifth clause to game's four,
`has_missing_values_h_game_dlsite`, so an entry with only a DLsite link is
filled. Its own Sync, `run_sync_h_game` (tag scopes, built-in orders,
labels), ends a Fill, a Replace and the single-entry Replace.

**Comic Vine budget stop**: the limiter allows 200 requests per rolling hour. Before each comic, `has_capacity()` is checked; when it is `False` the loop breaks instead of blocking, and the remaining entries are named in the final message and the log row, which is `Partial`. A request that would still go past the cap inside one entry is refused by the limiter (`LimitUsedUp`), never slept on, and the entry keeps a `Comic Vine: hourly request limit used up; skipped` warning. The single-entry Replace does not stop: it skips the fetch and answers a warning (section 5.2).

**Studio, Publisher, Person (MAL), Person (TMDB) and Character are the five non-media types in the registry.** Studio fills from MAL's producer endpoint (logo, `mal_link`, `founded_date`, `name_jp`, `website_url` — all fill-only; see [external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-studio--map_tenrai_to_studio_data)), then what is still blank from IGDB's company record (logo, `igdb_link`, `founded_date`, `website_url`, `countries`). Publisher, right after it, fills from IGDB's company record alone (the same columns, `country` for `countries`; see [external-sources/igdb.md](../external-sources/igdb.md#a-companys-own-record)). Person (MAL) walks the `person` table and fills **every person with a `mal_id`**, whatever role they hold, from MAL's people endpoint (photo, `mal_link`, `name_en`, `name_jp`, `name_alt` — all fill-only, the names skipped together when they would collide with another person's; see [external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-person-mal--map_tenrai_to_person_data)). Person (TMDB) walks it again, after Person (MAL), and fills every person with an `imdb_id` from TMDB's person record, found through `/find` (`name_en` under the same collision check, the photo, and `gender` only when TMDB says male or female — all fill-only, so only what MAL left blank; see [external-sources/tmdb-omdb.md](../external-sources/tmdb-omdb.md#person-tmdb---map_tmdb_to_person_data)). Character walks the `character` table and fills any character with a `mal_id` from MAL's characters endpoint (portrait, `mal_link`, `name_en`, `name_jp`, `name_alt` — all fill-only, with no name-collision check, since character names are not unique; see [external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-character--map_tenrai_to_character_data)). Only the character row is filled: a `character_identity` carries no `mal_link` or `mal_id`, so an identity has nothing to fill from, and there is no separate identity Fill. All five carry `fill_only=True`, so `_register_replace_routes` is skipped for them entirely: there is no bulk or single Replace, because none of those records holds a score or rank that drifts. No save fetches: `POST`, `PUT` and `PATCH` on a studio, publisher, person or character derive the ids from the links and stop. Each detail page's **Autofill & update**, the Add page after its save (when the saved record has a source link, so an entity entered with a MAL, IMDb or IGDB link is filled without visiting this page), and a person's or character's Modify **Save & Replace** after its save, run them on demand through `POST /api/{studio|publisher|person|character}/{system_id}/autofill` ([api.md](../api.md)), not through this router; that route answers the entity with each failed source's reason in `autofill_warnings`.

**Fill All** (`execute_fill_all` → `run_all("Fill", FILL_ALL, ...)`) runs the specs with `in_fill_all=True` in `PIPELINES` order — anime, anime-movie, movie, tv-show, cartoon, manga, book, game, h-comic, hentai, h-game, studio, publisher, person-mal, person-tmdb, character — and **excludes comic** (`in_fill_all=False`, because its budget is hourly). Then it runs Calculate All (`run_auto_calculate`, a run of its own logged `Auto`, section 6) - whose Sync adds the Tag scopes every type's Sync left to the run, once - then `execute_backup(db, action_type="Auto")`, and logs one master row `Fill` / `Fill All`. Each type writes its own row, and so does the Backup; the master row adopts them as its children (`log_ids`; section 10). If any sub-pipeline emitted an `error` event, the master row is `Failed` with the joined messages, Calculate All and Backup are skipped, and the stream ends with an `error` event `"Fill All completed with errors: ..."`. A Calculate All that fails fails the run the same way, with `Calculate All: {error}`, and skips the Backup.

---
