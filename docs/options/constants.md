# Options: constants and book units

Last verified: 2026-12-16

## `app/utils/constants.py`

Served by `GET /api/constants` under the key in the last column. Two
`Enum` classes (`FranchiseType`, `AnimeAiringType`) are **not** what the
endpoint serves; the tuples beside them are, and the two lists differ - see
[Known discrepancies](../options.md#known-discrepancies).

The payload is **viewer-scoped on one axis**: what exists only for gated
types the viewer cannot see is left out
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#what-a-narrow-session-is-not-told)). For
any session outside `unrestricted` that means no `h_comic_*`, `h_game_*` or
`hentai_*` keys at all, no `H-Comic`, `H-Game` or `Hentai` in
`franchise_type`, no `h-comic`, `h-game` or `hentai` in `media_type`, no
`club` in `person_role`, and none of the three H Genre categories or the two
H Game categories in `option_categories` or `tag_categories`. A vocabulary shared by several gated types
(`h_comic_originality` and `h_comic_usefulness`, which hentai and - for
usefulness - h-game read too, and the H Genre categories) is served while any
type it serves is seeable; one that serves a single gated type (`H Game
Genre` and `H Game Theme`, h-game's alone) goes with that type.

| Name | Values (in order) | Used by | `/api/constants` key |
|---|---|---|---|
| `WatchStatus` (Enum) | `Might Watch`, `Plan to Watch`, `Watch When Airs`, `Watch When Released`, `Active Watching`, `Passive Watching`, `Paused`, `Completed`, `Completed (解說)`, `Temp Dropped`, `Dropped`, `Won't Watch` | `watching_status` on anime, anime_movies, movies, tv_shows, cartoons, hentai. `Watch When Released` is the film types' (`FILM_MEDIA_TYPES`: movie, anime movie) spelling of `Watch When Airs`: a film offers it in place of `Watch When Airs`, the other four offer `Watch When Airs` and never it, and every grouping that counts one as planned counts both | `watching_status` |
| `ReadStatus` (Enum) | `Might Read`, `Plan to Read`, `Active Reading`, `Passive Reading`, `Paused`, `Completed`, `Completed (解說)`, `Temp Dropped`, `Dropped`, `Won't Read` | `reading_status` on manga, book, comic, h_comic | `reading_status` |
| `COMPLETED_WATCH_STATUSES` | `{Completed, Completed (解說)}` | completion checks (`Completed (解說)` = finished via a summary/commentary video; counts as completed everywhere) | not served |
| `COMPLETED_READ_STATUSES` | `{Completed, Completed (解說)}` | same, for reading types | not served |
| `PlayStatus` (Enum) | `Might Play`, `Plan to Play`, `Play When Released`, `Active Playing`, `Passive Playing`, `Play Anytime`, `Paused`, `Completed`, `Temp Dropped`, `Dropped`, `Won't Play` | `playing_status` on games and h_game. `Play When Released` is `Watch When Airs`'s analogue and more load-bearing here: a pre-ordered or wishlisted unreleased title is an ordinary state in a collection organised by purchasable. `Play Anytime` covers titles with nothing to resume and nothing to finish - sandbox (Minecraft), live-service (Valorant) and roguelike (Slay the Spire) alike, because what differs between those three is the game, not the state | `playing_status` |
| `COMPLETED_PLAY_STATUSES` | `{Completed}` | completion checks for games. One value: there is no games analogue of `Completed (解說)`. Declared anyway so it reads beside its two siblings | not served |
| `AiringStatus` (Enum) | `Not Yet Aired`, `Airing`, `Finished Airing`, `Canceled` | `airing_status` on anime, tv_shows, cartoons and hentai (business logic compares string literals, the Enum itself is only served). Checked on change on all four ([above](../options.md#fixed-choice-fields-refused-on-change)), and `hentai.airing_status` decides a derived h-comic `animation_status` (`Airing` / `Finished Airing` -> `Animated`) | `airing_status` |
| `FILM_RELEASE_STATUSES` | `Not Released`, `Released`, `Canceled` | `movies.release_status`, `anime_movies.release_status` - a film is released once, so it has no `Airing`. `Not Released` (`FILM_RELEASE_STATUS_DEFAULT`) on a new entry | `film_release_status` |
| `ANIME_MOVIE_RELEASE_TYPES` | `Cinema`, `ONA`, `Other` | `anime_movies.release_type`, required and checked on change. `Cinema` (`ANIME_MOVIE_RELEASE_TYPE_DEFAULT`) on a new entry; an `ONA` has one release date, held in both `release_date_jp` and `release_date_tw`; `Other` is a film MAL types as neither Movie nor ONA | `anime_movie_release_type` |
| `AnimeAiringType` (Enum) | `TV`, `ONA`, `OVA`, `OAD`, `Special`, `Movie` | backend-internal only | not served |
| `ANIME_AIRING_TYPES` | `TV`, `Movie`, `ONA`, `OVA`, `OAD`, `Special`, `Other` | `anime.airing_type` dropdown | `anime_airing_type` |
| `CARTOON_AIRING_TYPES` | `TV`, `Movie`, `Special` | `cartoons.airing_type` dropdown. Fill and Replace take every airing type: `TV` and `Movie` by their own path, a `Special` routed by TMDB's Find | `cartoon_airing_type` |
| `TV_SHOW_AIRING_TYPES` | `TV`, `Special` | `tv_shows.airing_type` dropdown; `TV` is the column's default | `tv_show_airing_type` |
| `FranchiseType` (Enum) | `Movie`, `TV`, `Cartoon`, `Comic`, `Anime`, `Anime Movie`, `Manga`, `Book`, `Game`, `H-Comic`, `Hentai`, `H-Game` | backend-internal only | not served |
| `FRANCHISE_TYPES` | `Anime`, `Manga`, `Anime Movie`, `TV`, `Movie`, `Cartoon`, `Comic`, `Book`, `Game`, `H-Comic`, `Hentai`, `H-Game` | `franchise.franchise_type` dropdown. `H-Comic`, `H-Game` and `Hentai` are the types code branches on: a franchise carrying one carries that gated type's label and only entries of its family resolve into it ([entry-types.md](../entry-types.md#franchise_type-values)) | `franchise_type` |
| `FRANCHISE_FAMILY_FOR_TYPE` | `H-Comic`, `Hentai` and `H-Game` -> `restricted` (`RESTRICTED_FAMILY`); any other type is `mainstream` (`MAINSTREAM_FAMILY`) | which franchise types may share a franchise, and which franchises an entry may sit in. A franchise type list spanning two families is refused (422) | not served |
| `FRANCHISE_EXPECTATIONS` | `Highest`, `High`, `Medium`, `Low` | `user_rating.expectation`, the viewer's own expectation of a collection, franchise or series (served as `collection_expectation` / `franchise_expectation` / `series_expectation`). **Enforced** by `PUT /api/me/ratings`: anything else is a 422 | `franchise_expectation` |
| `MY_RATINGS` | `S`, `A+`, `A`, `B`, `C`, `D`, `E`, `F` | `my_rating` on `user_media_list` (entries), `seasonal`, `user_book_unit_rating` and `user_rating` (collection, franchise, series, person, character, studio, publisher). **Enforced** on every `user_rating` and unit write through `PUT /api/me/ratings` and `PUT /api/me/book-units`: a write naming anything else is a 422 and `""` is NULL (`check_my_rating`, `app/utils/entity_vocab.py`). On an entry's list row it is a fixed choice, checked on change | `my_rating` |
| `GENDERS` | `男`, `女`, `中性/無性`, `雙性混和`, `其他` | `gender` on `character` (and `character_identity`). NULL means not set and is not a sixth value. A fixed choice, checked on change: a save changing it to anything else is a 422, and `""` is NULL. A Sheets Pull folds an old free-text cell instead of refusing it - `male` -> `男`, `female` -> `女` (trimmed, any case), anything else unreadable -> NULL - and folds `my_rating` by trimming and upper-casing | `gender` |
| `PERSON_GENDERS` | `男`, `女` | `gender` on `person`, seiyuu included; a studio or publisher has no gender. NULL means not set. **Enforced** the same way as `GENDERS`, and a Pull restores a character-only value (`中性/無性`, `雙性混和`, `其他`) on a person as NULL | `person_gender` |
| `IS_MAIN` | `本傳`, `外傳`, `前傳`, `後傳`, `總集篇`, `其他` | `is_main` on anime, movies, tv_shows, cartoons, manga, book (comic has no `is_main`; games read `GAME_IS_MAIN`) | `is_main` |
| `MOVIE_TYPES` | `Reality`, `Animation` | movie type | `movie_type` |
| `TV_REGIONS` | `歐美劇`, `韓劇`, `日劇`, `陸劇`, `台劇`, `動畫` | `tv_shows.region` | `tv_region` |
| `MANGA_REGIONS` | `日漫`, `韓漫`, `國漫`, `台漫`, `其他` | `manga.region` | `manga_region` |
| `BOOK_REGIONS` | `歐美`, `日本`, `中國`, `韓國`, `台灣` | `book.region` | `book_region` |
| `BOOK_TYPES` | `小說`, `輕小說`, `網路小說`, `短篇集`, `指南/設定集`, `其他` | `book.type`; also the Plan page book grouping, the unit kinds a book offers (below), and which books Statistics' Novel section counts (`輕小說`, `小說`, `網路小說`, `短篇集`) | `book_type` |
| `COMIC_TYPES` | `Ongoing`, `Limited`, `One-Shot`, `Annual` | `comic.comic_type` | `comic_type` |
| `GAME_TYPES` | `Base Game`, `DLC`, `Expansion`, `Bundle` | `games.game_type`, `h_game.game_type`; `Base Game` is the value `ck_games_base_no_parent` / `ck_h_game_base_no_parent` name | `game_type` |
| `GAME_IS_MAIN` | `Main`, `Remake`, `Remaster` | `games.is_main`, `h_game.is_main` - the game types' own `is_main` vocabulary in place of `IS_MAIN`. A plain label with no tie to the `remake` / `remaster` relation kinds. Checked on change on both types, and the Sheets parser drops an unknown cell to NULL. The Add form starts a new entry on `Main` | `game_is_main` |
| `COMPLETION_LEVELS` | `Main Story`, `Main + Extras`, `Post-game`, `Completionist` | `games.completion_level`, `h_game.completion_level`. A ladder of **content depth only** - every ending seen and achievements earned are separate columns, because they move independently of this | `completion_level` |
| `GAME_RELEASE_STATUSES` | `Unreleased`, `Early Access`, `Released`, `Ongoing`, `Discontinued`, `Cancelled` | `games.release_status`, `h_game.release_status`. Pull reads a retired `Rumored` as `Unreleased` (`_game_release_status_from_sheet`) | `game_release_status` |
| `GAME_COMPLETION_FLAGS` | `Yes`, `No`, `Inapplicable` | `games.all_endings`, `games.all_collected`, `h_game.all_endings`, `h_game.all_cg`. `NULL` is outside the vocabulary and means "not recorded yet"; `Inapplicable` means the game has none of that thing to find. `games.steam_progress_sync` is **not** one of these - it is a boolean lock on Steam writes | `game_completion_flag` |
| `GAME_ACHIEVEMENT_FLAGS` | `Fully`, `Yes`, `No`, `Inapplicable` | `games.all_achievements` only (h-game has no such column). `Fully` is every achievement including the hidden ones, `Yes` every one except them; `No`, `Inapplicable` and `NULL` mean what they mean on `GAME_COMPLETION_FLAGS`. A Sheets Pull reads it case-insensitively and maps an older backup's `TRUE` / `FALSE` to `Yes` / `No` | `game_achievement_flag` |
| `GAME_STOREFRONTS` | `Steam`, `Nintendo eShop`, `PlayStation Store`, `Xbox Store`, `GOG`, `Epic Games Store`, `Physical Store`, `Other` | `game_copy.storefront`. A Sheets Pull reads an older backup's `Physical` as `Physical Store` | `game_storefront` |
| `GAME_OWNERSHIP_KINDS` | `Owned`, `Wishlist`, `Subscription`, `Not Owned` | `game_copy.ownership` - whether I have the game, not how I got it: a copy claimed for nothing is `Owned`, with `Free` as its acquisition. `derive_game_ownership` reads them in the precedence Owned -> Subscription -> Wishlist -> Not Owned | `game_ownership` |
| `GAME_COPY_FORMATS` | `Digital`, `Physical`, `Key Card` | `game_copy.copy_format`. `Key Card` is a boxed copy that holds only a download code | `game_copy_format` |
| `GAME_ACQUISITION_KINDS` | `Bought`, `Gifted`, `Free`, `Bundled`, `Subscription` | `game_copy.acquisition` | `game_acquisition` |
| `PRICE_CURRENCIES` | `USD`, `JPY`, `TWD`, `EUR`, `GBP`, `KRW`, `CNY` | `game_copy.price_currency` and `game_copy.sell_currency`; mirrored as `PRICE_CURRENCIES` in `frontend/src/config/fieldOptions.js` and pinned by `fixedChoices.test.js` | not served |
| `MANGA_SERIALIZATION_STATUSES` | `連載中`, `停更`, `腰斬`, `完結` | `comic.serialization_status` | `manga_serialization_status` |
| `H_COMIC_SERIALIZATION_STATUSES` | `未出`, `連載中`, `停更`, `腰斬`, `完結` | `h_comic.serialization_status`; `未出` is what MAL's Not yet published maps to | `h_comic_serialization_status` |
| `BOOK_SERIALIZATION_STATUSES` | `未出`, `連載中`, `連載中 (不穩定)`, `連載中 (有生之年)`, `停更`, `可能更多`, `完結`, `腰斬` | `book.serialization_status`, `manga.serialization_status`; `完結` gates the volume/chapter checks, `未出` the MAL and AniList score checks | `book_serialization_status` |
| `WEEKDAYS` | `Monday`, `Tuesday`, `Wednesday`, `Thursday`, `Friday`, `Saturday`, `Sunday` | `anime.broadcast_day`, `anime.my_watch_day` (fixed choices, checked on change) | `day_of_week` |
| `MUSIC_STATUSES` | `Need`, `Pending`, `No Full Version`, `Done` | A song's status on the `op`, `ed`, `insert_songs`, `ost` sections - each viewer's own, in its `note_mark`, read into `note.status`. `No Full Version` is a song whose full-length cut is not released yet. The note registry imports this tuple; it is not restated there | `music_status` |
| `MUSIC_TYPE_STATUSES` | `All Done`, `Done`, `Need`, `Pending`, `No Full Version`, `Not Done` | A song list's status, on its `music_status` row - each viewer's own, in its `note_mark`, read into `note.status`: how far one whole song list of an anime has got. A viewer who has not set one reads `Not Done` (`MUSIC_TYPE_STATUS_DEFAULT`) | `music_type_status` |
| `REQUEST_KINDS` | `new_entry`, `data_error`, `incomplete_data`, `bug`, `other` | `user_request.kind`, CHECK-constrained (`ck_user_request_kind`), so a new kind needs a migration too ([systems/requests.md](../systems/requests.md)) | `request_kind` |
| `REQUEST_STATUSES` | `open`, `done`, `declined` | `user_request.status`, CHECK-constrained (`ck_user_request_status`); only `open` counts against the open-request limit and only `open` is editable by the author | `request_status` |
| `CHARACTER_ROLES` (`app/utils/character_roles.py`) | `Main`, `Core`, `Important Supporting`, `Supporting`, `Other` | Two independent columns: `character_casting.role` (what the character is in one entry) and `character.role` (what the character is overall). A NULL `character.role` is filled from the highest-ranked casting role (this order) on each cast save and by Calculate All; a set one is never overwritten, and nothing flows from it to a casting. Both are optional - blank or `""` is NULL. `character.role` is a fixed choice, checked on change; a casting's role is checked on every cast save. A Sheets Pull restores a value outside the list as blank | `character_role` |
| `H_COMIC_REGIONS` | `JP`, `KR` | `h_comic.region`, required, and checked on change; decides which columns the entry keeps ([entry-types/per-type.md](../entry-types/per-type.md#h-comic-regions-region_clears-appservicesdomainh_comicpy)) | `h_comic_region` |
| `H_COMIC_ORIGINALITY` | `原版`, `同人` | `h_comic.originality` (JP only), `hentai.originality`. A Sheets Pull reads an older backup's `原創` as `原版` | `h_comic_originality` |
| `H_COMIC_ANIMATION_STATUSES` | `Not Animated`, `Announced`, `Animated` | `h_comic.animation_status` (JP only): hand-set, or derived from hentai adaptations (`Announced` / `Animated`) | `h_comic_animation_status` |
| `H_COMIC_USEFULNESS` | `非常實用`, `實用`, `特定情況實用`, `不實用` | `user_media_list.usefulness` (personal, on h-comic, h-game and hentai) and the `status` field of the `h_comic_highlights` and `h_game_highlights` note sections | `h_comic_usefulness` |
| `HENTAI_SOURCE_MATERIALS` | `Original`, `Manga`, `Novel`, `Game` | `hentai.source_material`: what the entry adapts, or Original. Always hand-set: MAL records no source material, so no fill writes it | `hentai_source_material` |
| `H_GAME_PLAYSTYLES` | `ADV`, `VN`, `RPG`, `SLG`, `ACT`, `Other` | `h_game.playstyle`, single choice | `h_game_playstyle` |
| `H_GAME_LANGUAGE_AVAILABILITY` | `官方中文`, `非官方中文`, `中文補丁`, `無中文` | `h_game.language_availability`, single choice. 非官方中文 is a Chinese edition the developer did not make; 中文補丁 a patch applied to the original | `h_game_language_availability` |
| `H_GAME_AUDIO_AVAILABILITY` | `一般對話`, `H場景` | `h_game.dialogue_audio` and `h_game.sound_effect`, each a JSONB list kept in this order | `h_game_audio_availability` |
| `H_GAME_H_PRESENTATIONS` | `靜態`, `動態`, `間接互動`, `直接互動`, `null`, `unknown` | `h_game.h_presentation` (H 演出形式), a JSONB list kept in this order. `null` and `unknown` are options the owner picks, stored as those strings - not the column's null | `h_game_h_presentation` |
| `H_GAME_ART_STYLES` | `2D`, `2.5D`, `3D`, `Pixel`, `Live2D`, `Live-action-like`, `Live-action` | `h_game.art_style`, a JSONB list kept in this order. What the game looks like, independent of `h_presentation` | `h_game_art_style` |
| `H_GAME_H_ART_STYLES` | `2D`, `Live2D`, `2.5D`, `3D模型`, `Pixel`, `Live-action-like`, `Live-action`, `null`, `unknown` | `h_game.h_art_style` (H 演出 art style), a JSONB list kept in this order. What the H scenes look like, beside `art_style`; `null` and `unknown` are options the owner picks, stored as those strings - not the column's null | `h_game_h_art_style` |
| `H_GAME_PLATFORMS` | `Steam`, `DLsite`, `Nintendo`, `Other` | `h_game.platform`, a JSONB list kept in this order; hand-set, never filled from IGDB, and unrelated to the `game_platform` tag field | `h_game_platform` |

**All eleven game lists reach `/api/constants`.** `get_constants()`
(`app/routers/constants.py`) returns `playing_status`, `game_type`,
`game_is_main`, `completion_level`, `game_completion_flag`,
`game_achievement_flag`, `game_release_status`, `game_storefront`,
`game_ownership`, `game_copy_format` and `game_acquisition`. The four
`game_copy` vocabularies are prefixed `game_` because the column name alone
(storefront, ownership, acquisition) would not say which table it belongs to
in one flat map. Two derived keys widen with every new type, because both are
built from lists: `franchise_type` carries `Game`, `H-Comic`, `H-Game` and
`Hentai`, and `media_type` carries `game`, `h-comic`, `h-game` and `hentai`.
The four h-comic vocabularies are served under `h_comic_`-prefixed keys, and
the six h-game ones under `h_game_`-prefixed keys, for the same
one-flat-map reason - hentai reads `h_comic_originality` and
`h_comic_usefulness` under those names rather than a copy - and hentai's own
under `hentai_source_material`. Every h-game vocabulary is a fixed choice, checked on change through the
API, and dropped (logged) by the Sheets parser.

All eleven are wired into `CONSTANTS_FALLBACK` in
`frontend/src/config/fieldOptions.js`, so `applyConstants()` overwrites each
from the endpoint and the literals in that file are only the pre-fetch
fallback.

`/api/constants` also serves keys from other modules: `character_role`
(`app/utils/character_roles.py`, in the table above), `content_rating`
(`CONTENT_RATINGS` in `app/utils/content_rating.py`: `normal`,
`borderline`, `unrestricted` - the `content_rating` column of `person`,
`studio`, `publisher` and `image_attachment`) with `content_rating_label`
beside it (`Normal`, `Borderline (15+)`, `Unrestricted (18+)`),
`order_importance` ([below](kinds.md#order-built-ins-appservicesdomainorderpy)),
`person_role`, `option_categories`, `tag_categories` and
`common_option_categories`
([below](credits-and-tags.md#credit-roles-and-tag-fields-apputilscredit_rolespy)) and
`media_type` ([below](kinds.md#media-type-and-owner-keys-apputilsmedia_resolverpy)).

## Book unit kinds (`app/utils/constants.py`)

Not served by `/api/constants` - `book_unit.unit_kind` and the per-type
offering are hand-maintained in the frontend the way `planNextGroups.js`
mirrors `plan_next_kinds.py` (see
[Frontend copies of backend vocabulary](../options.md#frontend-copies-of-backend-vocabulary)).
Tier 1 because code branches on the exact values: which kinds the
`BookUnitsEditor` offers for a given `book.type`, and which counter pair
the tracker renders.

| Name | Values | Used by |
|---|---|---|
| `BOOK_UNIT_KINDS` | `volume`, `arc`, `story`, `chapter` | the closed set every `book_unit.unit_kind` must be one of; also `ck_book_unit_kind` |
| `BOOK_UNIT_KINDS_BY_TYPE` | `輕小說` -> `(volume,)`; `小說` -> `(volume,)`; `網路小說` -> `(arc,)`; `短篇集`, `指南/設定集` and `其他` -> `(volume, story, chapter)` | which kinds a book of that `type` holds, checked on the server (`check_book_unit_kinds`, book's `save_check` in `app/registry.py`) and offered by `BookUnitsEditor`; a type with no entry - none, or one off its list - holds volumes; mirrored in `frontend/src/lib/bookUnits.js` as `BOOK_UNIT_KINDS_BY_TYPE` and pinned to this map by `frontend/src/config/bookUnitKinds.test.js` |
| `BOOK_UNIT_KEY_PREFIX` | `volume` -> `Vol`, `arc` -> `Arc`, `story` -> `Story`, `chapter` -> `Ch` | the generated display key (`unit_display_key` / `unitDisplayKey`) when a unit has no explicit `unit_key`, e.g. `"Vol 1"` |

**The server checks a book's units on change.** A unit a save sends with a
kind off `BOOK_UNIT_KINDS`, or one its book's type does not hold, is a 422
naming the kind and what the type holds. A unit whose kind the save leaves
as it is, under a type the save leaves as it is, is not checked - a stored
unit the type does not take (restored by a Pull) never blocks a save. A
type change checks every unit, so a book is retyped only once its units fit
the new type; `BookUnitsEditor` shows a stored kind the type does not take
as a disabled option marked `<kind> (not on its list)`.

Only `arc` rows feed progress derivation: a `volume`, `story` or `chapter`
row is display-only enrichment. Rules:
[R12](../business-logic/R12-personal-tracking.md#book-progress-through-arcs-and-chapters).

`book.vol_total_original` keeps its column name, but its form label (`fieldMeta.js`,
`BookAddTab.jsx`/`BookModifyTab.jsx`) reads "Total Volumes (JP/KR)" to make
the JP/KR-vs-TW pairing with `vol_total_tw` ("Total Volumes (TW)") explicit.
