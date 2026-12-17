# Data model: gated types

Last verified: 2026-12-16

## `h_comic`

Adult comics, seen in the `unrestricted` access mode only. Model: `HComic`
(`app/models/h_comic.py`). One table with two variants keyed on `region`: the
JP and KR variants share most columns, and a column marked JP or KR below is
**cleared on every write path** when the entry is of the other region
(`REGION_CLEARS` in `app/services/domain/h_comic.py`; the forms, the tracker
PATCH, Pull and Calculate all reach it). A name column the region does not use
is kept - a name is harmless.

Every row carries the `h-comic` content label, attached server-side on every
write path; see [authorization/shared-and-gated.md](../authorization/shared-and-gated.md#gated-types).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `h_comic_name_en` / `_cn` / `_alt` | String | yes | | Both regions. `display_name` in the display order, CN -> EN -> Alt -> JP -> KR |
| `h_comic_name_jp` | String | yes | | The JP name |
| `h_comic_name_kr` | String | yes | | The KR name |
| `region` | String | yes | | H_COMIC_REGIONS (JP / KR). Required by the write schemas, and a fixed choice checked on change on every API write (422); nullable here so a Pull row with a blank cell restores rather than fails the tab |
| `originality` | String | yes | | **JP.** H_COMIC_ORIGINALITY (原版 / 同人) |
| `animation_status` | String | yes | | **JP.** H_COMIC_ANIMATION_STATUSES (Not Animated / Announced / Animated), the hand-set value. While the entry has `adaptation` relations from hentai entries, the API serves a **derived** value instead and this column keeps the hand-set one ([entry-types/per-type.md](../entry-types/per-type.md#h-comic-animation-status-attach_animation_status-appservicesdomainh_comicpy)) |
| `series_number` | Integer | yes | | **JP.** The entry's position in its series, like a volume number |
| `serialization_status` | String | yes | | Both. H_COMIC_SERIALIZATION_STATUSES - comic's list with `未出` in front |
| `page_total` | Float | yes | | **JP.** |
| `ch_total` | Float | yes | | **KR.** |
| `ch_behind` | Float | yes | | **KR.** Chapters behind the official source; hand-set, never derived; takes a fraction |
| `release_date` / `end_date` | String | yes | | Truncated ISO-8601, CHECKs `ck_h_comic_release_date_iso` / `ck_h_comic_end_date_iso` |
| `mal_id` | Integer | yes | | Both. Extracted from `mal_link` by the single-entry Replace and every pipeline (`apply_extract_mal_id_manga_book`), not by a save; the key Tenrai is fetched on |
| `mal_link` | String | yes | | Both. The MyAnimeList manga URL, typed by hand |

Constraints and wiring, as for every entry table: composite FK `fk_h_comic_media`
(`system_id`, `media_type`) -> `media` (ON DELETE CASCADE, checked at each statement), CHECK
`ck_h_comic_media_type` (`media_type = 'h-comic'`), the sequence
`h_comic_public_id_seq`, and the AFTER DELETE trigger
`trg_h_comic_delete_media`.

Virtual: `read_next`, `to_reread`, `display_name`,
`animation_status_source` (`"derived"` / `"manual"`, null on KR), and the
`illustrator` / `author` / `club` / `original_source` / `h_genre_plot` /
`h_genre_appearance` / `h_genre_relation` link fields. Personal columns:
`reading_status`, `my_rating`, `page_fin` (JP), `ch_fin` (KR), `usefulness`,
`completed_at` on [`user_media_list`](personal-data.md#user_media_list).

## `h_game`

Adult games, seen in the `unrestricted` access mode only. Model: `HGame`
(`app/models/h_game.py`). To `games` what `h_comic` is to `manga`: its own
table, reusing Game's machinery - the IGDB and Steam fill, `game_copy`, the
DLC chain and the game note sections. One purchasable per row, as on `games`.

Every row carries the `h-game` content label, attached server-side on every
write path; see [authorization/shared-and-gated.md](../authorization/shared-and-gated.md#gated-types). The
fixed-choice columns carry vocabularies from `app/utils/constants.py` with no
CHECK, matching `games`; each is a fixed choice, checked on change on every
API write path ([options.md](../options.md#fixed-choice-fields-refused-on-change)).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `h_game_name_cn` / `_en` / `_jp` / `_roman` / `_alt` | String | yes | | `display_name` in the display order, CN -> EN -> Roman -> Alt -> JP, as `games` |
| `series_number` | Integer | yes | | The entry's position in its series |
| `playstyle` | String | yes | | H_GAME_PLAYSTYLES (ADV / VN / RPG / SLG / ACT / Other) |
| `game_type` | String | yes | | GAME_TYPES |
| `is_main` | String | yes | | GAME_IS_MAIN, as on `games` |
| `base_game_id` | UUID | yes | | FK `h_game.system_id` ON DELETE SET NULL. A DLC's base game, among h-games |
| `release_status` | String | yes | | GAME_RELEASE_STATUSES |
| `release_date` | String | yes | | Truncated ISO-8601, CHECK `ck_h_game_release_date_iso` |
| `current_patch` | String | yes | | |
| `completion_level` | String | yes | | COMPLETION_LEVELS |
| `all_endings` / `all_cg` | String | yes | | GAME_COMPLETION_FLAGS; null is the unrecorded fourth state |
| `steam_progress_sync` | Boolean | yes | | As on `games`: `False` stops Steam writing `achievements_earned` |
| `achievements_earned` / `achievements_total` | Integer | yes | | Steam-fillable |
| `hltb_main` / `_main_extra` / `_completionist` | Float | yes | | HowLongToBeat's time-to-beat in hours, as on `games`: typed by hand, never fetched |
| `price_original_us` / `_jp` / `_tw` | Numeric(10,2) | yes | | List prices (MSRP), Steam-fillable and fill-only as on `games` |
| `language_availability` | String | yes | | H_GAME_LANGUAGE_AVAILABILITY (官方中文 / 非官方中文 / 中文補丁 / 無中文) |
| `dialogue_audio` | JSONB | yes | | Which parts are voiced: a list over H_GAME_AUDIO_AVAILABILITY (一般對話 / H場景), in vocabulary order. `[]` is "none", null "unknown" |
| `sound_effect` | JSONB | yes | | Which parts have sound effects: a list over the same vocabulary |
| `h_presentation` | JSONB | yes | | H 演出形式: a list over H_GAME_H_PRESENTATIONS (靜態 / 動態 / 間接互動 / 直接互動 / null / unknown) |
| `art_style` | JSONB | yes | | A list over H_GAME_ART_STYLES (2D / 2.5D / 3D / Pixel / Live2D / Live-action-like / Live-action): what the game looks like, independent of `h_presentation` |
| `h_art_style` | JSONB | yes | | H 演出 art style: a list over H_GAME_H_ART_STYLES (2D / Live2D / 2.5D / 3D模型 / Pixel / Live-action-like / Live-action / null / unknown): what the H scenes look like |
| `platform` | JSONB | yes | | A list over H_GAME_PLATFORMS (Steam / DLsite / Nintendo / Other). Hand-set, never filled |
| `igdb_id` / `igdb_link` | Integer / String | yes | | As on `games` |
| `steam_appid` / `steam_link` | Integer / String | yes | | As on `games`; the SteamDB reference row is derived from the appid |
| `dlsite_link_jp` / `dlsite_link_tw` | String | yes | | The two DLsite store pages. No id column: the DLsite fill reads the product id (`RJ`/`VJ`/`BJ` + digits) out of the JP link, else the TW link - the same product either way |
| `type_slots` | JSONB | yes | | Favourite-grid slot per grid key, as on `games` |
| `note_section_marks` | JSONB | yes | NULL | The note sections marked Not needed, as on `games`; the H-Game tab carries it |

Constraints and wiring, as for every entry table: composite FK `fk_h_game_media`
(`system_id`, `media_type`) -> `media` (ON DELETE CASCADE, checked at each statement), CHECK
`ck_h_game_media_type` (`media_type = 'h-game'`), the sequence
`h_game_public_id_seq`, and the AFTER DELETE trigger
`trg_h_game_delete_media`. Game's two DLC CHECKs are mirrored:
`ck_h_game_base_no_parent` (a `Base Game` has no parent) and
`ck_h_game_not_self_parent`.

Virtual: `play_next`, `to_replay`, `display_name`, `base_game`,
`copies`, `ownership`, and the `studio` / `h_game_genre` / `h_game_theme` /
`h_genre_plot` / `h_genre_appearance` / `h_genre_relation` link fields. The
genre and theme are h-game's own gated vocabularies, `H Game Genre` and
`H Game Theme` - not game's `game_genre` / `game_theme`, which serve game
alone - hand-entered and never filled from IGDB
([options/credits-and-tags.md](../options/credits-and-tags.md#credit-roles-and-tag-fields-apputilscredit_rolespy)).
Personal columns: `playing_status`, `my_rating`, `usefulness`, `completed_at`
on [`user_media_list`](personal-data.md#user_media_list).

## `hentai`

Adult anime, seen in the `unrestricted` access mode only. Model: `Hentai`
(`app/models/hentai.py`). Tracked like a cartoon: `ep_total` here and the
viewer's `ep_fin` on [`user_media_list`](personal-data.md#user_media_list), with no
`ep_previous` or `ep_special`.

Every row carries the `hentai` content label, attached server-side on every
write path; see [authorization/shared-and-gated.md](../authorization/shared-and-gated.md#gated-types).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `hentai_name_en` / `_cn` / `_roman` / `_jp` / `_alt` | String | yes | | Anime's five. `display_name` in the display order, CN -> EN -> Roman -> Alt -> JP |
| `source_material` | String | yes | | HENTAI_SOURCE_MATERIALS (Original / Manga / Novel / Game): what the entry adapts |
| `originality` | String | yes | | H_COMIC_ORIGINALITY (原版 / 同人) |
| `series_number` | Integer | yes | | The entry's position in its series |
| `airing_status` | String | yes | | AiringStatus, anime's vocabulary. Filled by Tenrai when blank |
| `release_date` | String | yes | | Truncated ISO-8601, CHECK `ck_hentai_release_date_iso`. Filled by Tenrai when blank |
| `ep_total` | Float | yes | | The episode count. Filled by Tenrai (MAL's `episodes`) when blank; clamped by `apply_validate_episode_math` on Replace |
| `mal_id` / `mal_link` | Integer / String | yes | | The MyAnimeList entry; `mal_id` is extracted from `mal_link` as for anime. Tenrai reads it for airing status, release date, episode count and cover only |
| `anidb_id` / `anidb_link` | Integer / String | yes | | The AniDB anime; `anidb_id` is extracted from `anidb_link` (`https://anidb.net/anime/<aid>` or the old `animedb.pl?show=anime&aid=<aid>`), as `mal_id` is from `mal_link`. Typed by hand; nothing fetches from AniDB |

The vocabulary columns are fixed choices, checked on change on every API
write, the tracker's included
([options.md](../options.md#fixed-choice-fields-refused-on-change)).

Constraints and wiring, as for every entry table: composite FK `fk_hentai_media`
(`system_id`, `media_type`) -> `media` (ON DELETE CASCADE, checked at each statement), CHECK
`ck_hentai_media_type` (`media_type = 'hentai'`), the sequence
`hentai_public_id_seq`, and the AFTER DELETE trigger `trg_hentai_delete_media`.

Virtual: `watch_next`, `to_rewatch`, `display_name`, and the
`studio` / `studio_refs` / `director` / `author` / `h_genre_plot` /
`h_genre_appearance` / `h_genre_relation` link fields. Personal columns: `watching_status`,
`my_rating`, `ep_fin`, `time_fin`, `usefulness`, `completed_at` on
[`user_media_list`](personal-data.md#user_media_list).

---
