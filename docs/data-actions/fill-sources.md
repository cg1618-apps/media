# Fill: per source and entity

Last verified: 2026-12-23

Which columns each source writes is on its page under [external sources](../external-sources/README.md); this page is what is specific to a type's Fill.

## Games

- Every type in `MEDIA_TABLES` needs a spec in `PIPELINES` (`tests/api/test_pipeline_runner.py` asserts it): the data-control route builder generates `/api/data-control/fill/game` and `/replace/game/...` from the registry.
- **The SteamDB row is derived in `post_process`** (`game_post_processing`) rather than in `fill`. It fetches nothing, and post-processing runs over every media entry of the type rather than only the queue, so it reaches a game whose columns `fill_eligible` already considers complete.
- **No source writes the three `hltb_*` times** or the HowLongToBeat reference row; they are typed by hand.
- **IGDB's half has no budget guard.** Its limit is 4 requests/second with no hourly quota, so the client's limiter paces the run and nothing ever has to abandon it part-way.
- **Steam's half does.** The storefront's window stops the run and names the remainder, and Steam's pause paces the whole game pipeline, since its window is far tighter than IGDB's. A single action skips Steam with a warning instead ([Throttling](../external-sources/steam.md#throttling)).
- Why the tags do not count as missing columns: [IGDB, Eligibility](../external-sources/igdb.md#eligibility). How developers and publishers are credited: [Companies](../external-sources/igdb.md#companies).

## Gated types

**H-Comic** (`PIPELINES["h-comic"]`) is manga's spec minus AniList and the ratings, which `h_comic` has no column for. [What it writes](../external-sources/tenrai.md#mapping-for-h_comic--map_tenrai_to_manga_data-the-columns-it-has) is all fill-only, so its bulk Replace completes what is blank.

**Hentai** (`PIPELINES["hentai"]`) is anime's spec minus AniList: [three fields and two links](../external-sources/tenrai.md#mapping-for-hentai--map_tenrai_to_anime_data-three-fields-and-two-links), all fill-only.

- Fill eligibility looks at the three fields alone, so an entry whose three fields are set gains its links on a Replace, not a Fill.
- Replace ends in `apply_validate_episode_math`, cartoon's `ep_total` clamp.
- An entry with only an AniDB link is neither fill-eligible nor selected by Replace, because nothing fetches from AniDB.

**H-Game** (`PIPELINES["h-game"]`) runs Game's pipeline on its own table, with DLsite in front: game's extractor, pacing, budget and post-processing. The IGDB and Steam autofills take the entry's model and owner type, so they

- write the credits and cover under `h-game`;
- skip a credit or tag whose scope lacks it: `publisher`, and every tag;
- write a column only when `h_game` has it (no `hours_played`, no Metacritic score);
- look the DLC parent up among h-games.

The source order, and why the cover comes DLsite, Steam, IGDB, Steam's header, is [DLsite](../external-sources/dlsite.md#the-h-game-order-and-why-the-cover-comes-dlsite-steam-igdb-steams-header). `_fill_h_game` calls Steam with `overwrite=False` and `apply_single_replace_h_game` with `True`, as game's do. Its `fill_eligible` adds a clause to game's, `has_missing_values_h_game_dlsite`, so an entry with only a DLsite link is filled.

Each gated type's every run, and its single-entry Replace, end in its own Sync (`run_sync_h_comic`, `run_sync_hentai`, `run_sync_h_game`), whose Labels part keeps the type's label on.

## Comic

Fill Comic stops when Comic Vine's 200 requests an hour are used up, and the remaining entries are named in the final message and the `Partial` log row ([The hourly limit](../external-sources/comic-vine.md#the-hourly-limit)). It is not part of Fill All.

## Entities

Studio, Publisher, Person (MAL), Person (TMDB) and Character are the five non-media types in the registry. Every column is fill-only.

| Key | Picks | Fills | From |
|---|---|---|---|
| `studio` | a studio with a `mal_id`, or an IGDB id or page link | logo, `mal_link`, `founded_date`, `name_jp`, `website_url`; then what is still blank of logo, `igdb_link`, `founded_date`, `website_url`, `countries` | [MAL's producer record](../external-sources/tenrai.md#mapping-for-studio--map_tenrai_to_studio_data), then [IGDB's company record](../external-sources/igdb.md#a-companys-own-record) |
| `publisher` | an IGDB id or page link; runs right after studio | logo, `igdb_link`, `founded_date`, `website_url`, `country` | IGDB's company record |
| `person-mal` | **every person with a `mal_id`**, whatever role they hold | photo, `mal_link`, `name_en`, `name_jp`, `name_alt` | [MAL's people record](../external-sources/tenrai.md#mapping-for-person-mal--map_tenrai_to_person_data) |
| `person-tmdb` | every person with an `imdb_id`; runs after `person-mal`, so only what MAL left blank | `name_en`, photo, and `gender` only when TMDB says male or female | [TMDB's person record](../external-sources/tmdb-omdb.md#person-tmdb---map_tmdb_to_person_data), found through `/find` |
| `character` | any character with a `mal_id` | portrait, `mal_link`, `name_en`, `name_jp`, `name_alt` | [MAL's characters record](../external-sources/tenrai.md#mapping-for-character--map_tenrai_to_character_data) |

- Names are written even when they then equal another record's: names are not unique.
- A `character_identity` carries no `mal_link` or `mal_id`, so it has nothing to fill from and there is no separate identity Fill.
- **No Replace**, bulk or single: all five carry `fill_only=True`, because none of those records holds a score or rank that drifts.
- **No save fetches.** `POST`, `PUT` and `PATCH` on one of them derive the ids from the links and stop.
- **On demand**, they run through `POST /api/{studio|publisher|person|character}/{system_id}/autofill` ([api.md](../api.md)), not through this router. It is called by each detail page's **Autofill & update**, by the Add page after its save (when the saved record has a source link), and by Modify's **Save & Replace**. It answers the entity with each failed source's reason in `autofill_warnings`.

## Fill All

`execute_fill_all` → `run_all("Fill", FILL_ALL, ...)` runs the specs with `in_fill_all=True` in `PIPELINES` order — anime, anime-movie, movie, tv-show, cartoon, manga, book, game, h-comic, hentai, h-game, studio, publisher, person-mal, person-tmdb, character — and **excludes comic** (`in_fill_all=False`, because its budget is hourly).

1. Each type runs and writes its own log row.
2. [Calculate All](calculate.md#when-it-runs-and-when-it-is-refused) runs (`run_auto_calculate`, a run of its own logged `Auto`). Its Sync adds, once, the Tag scopes every type's Sync left to the run.
3. `execute_backup(db, action_type="Auto")` runs.
4. One master row `Fill` / `Fill All` is logged, which adopts the types' rows and the Backup's as its children ([the audit log](../data-actions.md#10-the-audit-log-datacontrollog)).

If any sub-pipeline emitted an `error` event, the master row is `Failed` with the joined messages, Calculate All and Backup are skipped, and the stream ends with an `error` event `"Fill All completed with errors: ..."`. A Calculate All that fails fails the run the same way, with `Calculate All: {error}`, and skips the Backup.
