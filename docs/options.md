# Options and Vocabularies

Last verified: 2026-12-09

## What this is for

Every dropdown, status, kind and category in the app draws from a fixed list
of values somewhere. This page is the one place that lists them all and says
where each list lives. Lists sit in one of three tiers, chosen by a single
question: **does code branch on the exact value?** If yes, the list is a Python
constant (Tier 1) and an admin cannot rename it. If no, it is a row in
`system_option` (Tier 2) that an admin edits freely. If the "value" is really a
person or a studio with a name, a rating and a photo, it is an entity table
(Tier 3). A final section lists fixed numbers and field lists that are not
vocabularies but are equally hard-coded. Column types and nullability are in
[data-model.md](data-model.md); the rules that consume these values are in
[business-rules.md](business-rules.md). Values below are quoted verbatim from
code.

## Table of contents

- [The three tiers](#the-three-tiers)
- [Tier 1: closed enums in code](#tier-1-closed-enums-in-code)
  - [Fixed-choice fields: refused on change](#fixed-choice-fields-refused-on-change)
  - [`app/utils/constants.py`](#apputilsconstantspy)
  - [Book unit kinds](#book-unit-kinds-apputilsconstantspy)
  - [Relation kinds](#relation-kinds-apputilsrelation_kindspy)
  - [Note sections](#note-sections-apputilsnote_sectionspy)
  - [Plan-next vocabulary](#plan-next-vocabulary-apputilsplan_next_kindspy)
  - [Credit roles and tag fields](#credit-roles-and-tag-fields-apputilscredit_rolespy)
  - [Order built-ins](#order-built-ins-appservicesdomainorderpy)
  - [RBAC permissions and field groups](#rbac-permissions-and-field-groups)
  - [Media type and owner keys](#media-type-and-owner-keys-apputilsmedia_resolverpy)
- [Tier 2: system options](#tier-2-system-options)
- [Tier 3: people, studios and publishers](#tier-3-people-studios-and-publishers)
- [Fixed constants](#fixed-constants)
- [Frontend copies of backend vocabulary](#frontend-copies-of-backend-vocabulary)
- [Known discrepancies](#known-discrepancies)

---

## The three tiers

| Tier | Lives in | Who changes it | Read by the frontend via | Examples |
|---|---|---|---|---|
| 1 | Python constants and registries under `app/utils/`, `app/services/domain/`, `app/services/rbac/` | a code change | `GET /api/constants`, `GET /api/media-relation/kinds`, `GET /api/plan-next/kinds`, `/api/auth/me` (permissions) | `"Not Yet Aired"`, `"完結"`, `sequel`, `12ep`, `field_group.sources_restricted` |
| 2 | `system_option` + `system_option_scope` tables | an admin, through the Options tab of Add / Modify | `GET /api/options[/{category}]?scope=` | `Genre Main` = `Action`, `Platform` = `Disney+` |
| 3 | `person`, `person_role`, `studio`, linked through `media_credit` | an admin, through `/api/person` and `/api/studio` | the credits endpoints | a director with JP/EN names and a rating |

The admin `/options` page shows these as four tiers of its own: **Internal
Keys** (Tier 1 here, plus the Tier 3 entities), then Tier 2 split the way the
Add / Modify sub-tabs split it - **System Options**, **Tags**
(`TAG_CATEGORIES`) and **Common Options** (`COMMON_OPTION_CATEGORIES`). See
[frontend/admin-pages.md](frontend/admin-pages.md#options-systemoptionsjsx).

The reason Tier 1 is code: `"Not Yet Aired"` makes Fill skip `mal_rating`,
`"完結"` gates the book volume checks, `Completed (解說)` must count as
completed everywhere `Completed` does. If an admin could rename any of these,
the logic would break silently and no migration would notice. Tier 2 values
are only ever read by humans, so renaming one is a content edit and nothing
more. Content labels are not options at all: they decide **who may see** an
entry rather than describe one, and the code branches on each — every label
names the lowest access mode that shows it — so they are defined in code
(`app/services/rbac/labels.py`), the Tier 1 rule, with `content_label` rows
kept only as what the assignment tables cite; see
[authorization.md](authorization.md).

---

## Tier 1: closed enums in code

### Fixed-choice fields: refused on change

A fixed-choice field holds one value - or, on h-game's six list columns, a
list of values, and on `franchise_type` comma-joined type tokens - from a
list fixed in code. `FIXED_CHOICES` in `app/services/domain/fixed_choices.py`
is the one registry of them: per media type (`ENTRY_CHOICES`, keyed by the
write payload's key, the personal list values included) and per record
(`RECORD_CHOICES`: `game-copy`, `book-unit`, `franchise`, `character`,
`character-identity`, `order-item`, `order-follow`), which field reads which
list. A field reads the list its own type's form offers: `watching_status`
on a film (movie, anime movie) reads the watching statuses less `Watch When
Airs`, on the four airing types less `Watch When Released`;
`serialization_status` reads `BOOK_SERIALIZATION_STATUSES` on manga and
book, `MANGA_SERIALIZATION_STATUSES` on comic and
`H_COMIC_SERIALIZATION_STATUSES` on h-comic; `is_main` reads
`GAME_IS_MAIN` on game and h-game and `IS_MAIN` elsewhere.

The server checks **only what a save changes**:

- **Add** checks every fixed-choice field it sends.
- **Modify** (`PUT`), the catalogue `PATCH` and the tracker's
  `PUT /api/me/list/{media_id}` check a field only when the value sent
  differs from the stored one - the entry's column, or for a personal value
  the caller's own list row. A list field or `franchise_type` checks each
  value it adds and none it keeps.
- A value off its list that the save changes to is a **422 naming the field,
  the value and the list**: `Airing status 'Airng' is not on its list (Not
  Yet Aired, Airing, Finished Airing, Canceled).`
- Three fields are required and may not be blanked: `anime.original_or_remake`,
  `anime_movies.release_type` and `h_comic.region`.

So a value already stored and left as it is - restored by a Pull, or older
data - never blocks a save. Each Add / Modify select offers its list and,
for a stored value the list lacks, one extra option marked
`<value> (not on its list)` (`OffListOption`,
`frontend/src/components/ui/OffListOption.jsx`). The Control Center check
**Values Not on Their List** lists every such stored value
([below](#the-values-not-on-their-list-check)).

`frontend/src/config/fixedChoices.json` is the registry written out
(`python -m app.services.domain.fixed_choices`);
`tests/unit/test_fixed_choices.py` pins it to the Python registry and
`frontend/src/config/fixedChoices.test.js` pins every form's select to it.
Tags (genres, labels, the game tag fields) are not fixed choices: their
values are system options. Suggestion-style categories (Song Type, Character
Group, ...) stay free text. Book unit kinds follow the same rule through
their own check ([below](#book-unit-kinds-apputilsconstantspy)).

#### The Values Not on Their List check

`GET /api/data-control/check/values-not-on-list`
(`app/services/domain/off_list_values.py`) is report only. One row per
stored value no list offers, naming the media entry or record, the field,
the value and the list, across: media entries, every account's list rows,
game copies, book units (against their book type's kinds), franchises (each
`franchise_type` token), characters and identities, order steps and
follows, Plan rows (`kind`, and a `scope` its kind and media type do not
take), notes (a kind or status of a section with a fixed list) and note
marks (a personal value with options). Tags are left out. A record tied to a
media entry the session cannot see, or a franchise its mode hides, is left
out. It is not a Calculate All step.

### `app/utils/constants.py`

Served by `GET /api/constants` under the key in the last column. Two
`Enum` classes (`FranchiseType`, `AnimeAiringType`) are **not** what the
endpoint serves; the tuples beside them are, because the frontend dropdown
diverged from the Enum long ago and reconciling them is out of scope (the
file's own comment calls this Ruling R10). See
[Known discrepancies](#known-discrepancies).

The payload is **viewer-scoped on one axis**: what exists only for gated
types the viewer cannot see is left out
([authorization.md](authorization.md#what-a-narrow-session-is-not-told)). For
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
| `AiringStatus` (Enum) | `Not Yet Aired`, `Airing`, `Finished Airing`, `Canceled` | `airing_status` on anime, tv_shows, cartoons and hentai (business logic compares string literals, the Enum itself is only served). Checked on change on all four ([above](#fixed-choice-fields-refused-on-change)), and `hentai.airing_status` decides a derived h-comic `animation_status` (`Airing` / `Finished Airing` -> `Animated`) | `airing_status` |
| `FILM_RELEASE_STATUSES` | `Not Released`, `Released`, `Canceled` | `movies.release_status`, `anime_movies.release_status` - a film is released once, so it has no `Airing`. `Not Released` (`FILM_RELEASE_STATUS_DEFAULT`) on a new entry | `film_release_status` |
| `ANIME_MOVIE_RELEASE_TYPES` | `Cinema`, `ONA`, `Other` | `anime_movies.release_type`, required and checked on change. `Cinema` (`ANIME_MOVIE_RELEASE_TYPE_DEFAULT`) on a new entry; an `ONA` has one release date, held in both `release_date_jp` and `release_date_tw`; `Other` is a film MAL types as neither Movie nor ONA | `anime_movie_release_type` |
| `AnimeAiringType` (Enum) | `TV`, `ONA`, `OVA`, `OAD`, `Special`, `Movie` | backend-internal only | not served |
| `ANIME_AIRING_TYPES` | `TV`, `Movie`, `ONA`, `OVA`, `OAD`, `Special`, `Other` | `anime.airing_type` dropdown | `anime_airing_type` |
| `CARTOON_AIRING_TYPES` | `TV`, `Movie`, `Special` | `cartoons.airing_type` dropdown (Fill only handles `TV` and `Movie`, see business-rules.md section 17) | `cartoon_airing_type` |
| `TV_SHOW_AIRING_TYPES` | `TV`, `Special` | `tv_shows.airing_type` dropdown; `TV` is the column's default | `tv_show_airing_type` |
| `FranchiseType` (Enum) | `Movie`, `TV`, `Cartoon`, `Comic`, `Anime`, `Manga`, `Book`, `Game`, `H-Comic`, `H-Game`, `Hentai` | backend-internal only | not served |
| `FRANCHISE_TYPES` | `Anime`, `Manga`, `Anime Movie`, `TV`, `Movie`, `Cartoon`, `Comic`, `Book`, `Game`, `H-Comic`, `H-Game`, `Hentai` | `franchise.franchise_type` dropdown. `H-Comic`, `H-Game` and `Hentai` are the types code branches on: a franchise carrying one carries that gated type's label and only entries of its family resolve into it ([entry-types.md](entry-types.md#franchise_type-values)) | `franchise_type` |
| `FRANCHISE_FAMILY_FOR_TYPE` | `H-Comic`, `Hentai` and `H-Game` -> `restricted` (`RESTRICTED_FAMILY`); any other type is `mainstream` (`MAINSTREAM_FAMILY`) | which franchise types may share a franchise, and which franchises an entry may sit in. A franchise type list spanning two families is refused (422) | not served |
| `FRANCHISE_EXPECTATIONS` | `Highest`, `High`, `Medium`, `Low` | `user_rating.expectation`, the viewer's own expectation of a collection, franchise or series (served as `collection_expectation` / `franchise_expectation` / `series_expectation`). **Enforced** by `PUT /api/me/ratings`: anything else is a 422 | `franchise_expectation` |
| `MY_RATINGS` | `S`, `A+`, `A`, `B`, `C`, `D`, `E`, `F` | `my_rating` on `user_media_list` (entries), `seasonal`, `user_book_unit_rating` and `user_rating` (collection, franchise, series, person, character, studio, publisher). **Enforced** on every `user_rating` and unit write through `PUT /api/me/ratings` and `PUT /api/me/book-units`: a write naming anything else is a 422 and `""` is NULL (`check_my_rating`, `app/utils/entity_vocab.py`). On an entry's list row it is a fixed choice, checked on change | `my_rating` |
| `GENDERS` | `男`, `女`, `中性/無性`, `雙性混和`, `其他` | `gender` on `character` (and `character_identity`). NULL means not set and is not a sixth value. A fixed choice, checked on change: a save changing it to anything else is a 422, and `""` is NULL. A Sheets Pull folds an old free-text cell instead of refusing it - `male` -> `男`, `female` -> `女` (trimmed, any case), anything else unreadable -> NULL - and folds `my_rating` by trimming and upper-casing, the same rules the revision that closed both vocabularies applied to the stored rows | `gender` |
| `PERSON_GENDERS` | `男`, `女` | `gender` on `person`, seiyuu included; a studio or publisher has no gender. NULL means not set. **Enforced** the same way as `GENDERS`, and a Pull restores a character-only value (`中性/無性`, `雙性混和`, `其他`) on a person as NULL | `person_gender` |
| `IS_MAIN` | `本傳`, `外傳`, `前傳`, `後傳`, `總集篇` | `is_main` on anime, movies, tv_shows, cartoons, manga, book (formerly the `Main / Spinoff` system-option category; comic has no `is_main`; games read `GAME_IS_MAIN`) | `is_main` |
| `MOVIE_TYPES` | `Reality`, `Animation` | movie type | `movie_type` |
| `TV_REGIONS` | `歐美劇`, `韓劇`, `日劇`, `陸劇`, `台劇`, `動畫` | `tv_shows.region` (formerly `Region (TV Show)` option category) | `tv_region` |
| `MANGA_REGIONS` | `日漫`, `韓漫`, `國漫`, `台漫`, `其他` | `manga.region` (formerly `Region (Manga)` option category) | `manga_region` |
| `BOOK_REGIONS` | `歐美`, `日本`, `中國`, `韓國`, `台灣` | `book.region` | `book_region` |
| `BOOK_TYPES` | `輕小說`, `小說`, `網路小說`, `短篇集`, `指南/設定集`, `其他` | `book.type`; also the Plan page book grouping, the unit kinds a book offers (below), and which books Statistics' Novel section counts (`輕小說`, `小說`, `網路小說`, `短篇集`) | `book_type` |
| `COMIC_TYPES` | `Ongoing`, `Limited`, `One-Shot`, `Annual` | `comic.comic_type` | `comic_type` |
| `GAME_TYPES` | `Base Game`, `DLC`, `Expansion`, `Bundle` | `games.game_type`, `h_game.game_type`; `Base Game` is the value `ck_games_base_no_parent` / `ck_h_game_base_no_parent` name | `game_type` |
| `GAME_IS_MAIN` | `Main`, `Remake`, `Remaster` | `games.is_main`, `h_game.is_main` - the game types' own `is_main` vocabulary in place of `IS_MAIN`. A plain label with no tie to the `remake` / `remaster` relation kinds. Checked on change on both types, and the Sheets parser drops an unknown cell to NULL. The Add form starts a new entry on `Main` | `game_is_main` |
| `ANIME_ORIGINAL_OR_REMAKE` | `Original`, `Remake` | `anime.original_or_remake` - anime only, a column beside `is_main` rather than a vocabulary for it. A plain label with no tie to the `remake` relation kind. Never empty: `Original` is the column's default and the Add form's starting value. Required and checked on change: a save changing it to anything else, `null` or `""` included, is a 422; the Sheets parser reads a blank or unknown cell as `Original` | `anime_original_or_remake` |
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
| `REQUEST_KINDS` | `new_entry`, `data_error`, `incomplete_data`, `bug`, `other` | `user_request.kind`, CHECK-constrained (`ck_user_request_kind`), so a new kind needs a migration too ([systems/requests.md](systems/requests.md)) | `request_kind` |
| `REQUEST_STATUSES` | `open`, `done`, `declined` | `user_request.status`, CHECK-constrained (`ck_user_request_status`); only `open` counts against the open-request limit and only `open` is editable by the author | `request_status` |
| `CHARACTER_ROLES` (`app/utils/character_roles.py`) | `Main`, `Core`, `Important Supporting`, `Supporting`, `Other` | Two independent columns: `character_casting.role` (what the character is in one entry) and `character.role` (what the character is overall). A NULL `character.role` is filled from the highest-ranked casting role (this order) on each cast save and by Calculate All; a set one is never overwritten, and nothing flows from it to a casting. Both are optional - blank or `""` is NULL. `character.role` is a fixed choice, checked on change; a casting's role is checked on every cast save. A Sheets Pull restores a value outside the list as blank | `character_role` |
| `H_COMIC_REGIONS` | `JP`, `KR` | `h_comic.region`, required, and checked on change; decides which columns the entry keeps ([entry-types.md](entry-types.md#h-comic-regions-region_clears-appservicesdomainh_comicpy)) | `h_comic_region` |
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

`/api/constants` also serves six keys from other modules:
`order_importance` ([below](#order-built-ins-appservicesdomainorderpy)),
`person_role`, `option_categories`, `tag_categories` and
`common_option_categories`
([below](#credit-roles-and-tag-fields-apputilscredit_rolespy)) and
`media_type` ([below](#media-type-and-owner-keys-apputilsmedia_resolverpy)).

Retired: `Dub Preference` (never existed in code) and the old `Main / Spinoff`,
`Region (TV Show)`, `Region (Manga)` option categories (now `IS_MAIN`,
`TV_REGIONS`, `MANGA_REGIONS`).

### Book unit kinds (`app/utils/constants.py`)

Not served by `/api/constants` - `book_unit.unit_kind` and the per-type
offering are hand-maintained in the frontend the way `planNextGroups.js`
mirrors `plan_next_kinds.py` (see
[Frontend copies of backend vocabulary](#frontend-copies-of-backend-vocabulary)).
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

Only `arc` rows are authoritative for progress derivation (Decision B in the
design doc): a `volume`, `story` or `chapter` row is display-only enrichment.
See [business-rules.md](business-rules.md) for the rollover and derivation
rules this feeds.

Decision F only relabelled a column, it did not rename it: `book.vol_total_original`
keeps its column name, but its form label (`fieldMeta.js`,
`BookAddTab.jsx`/`BookModifyTab.jsx`) reads "Total Volumes (JP/KR)" to make
the JP/KR-vs-TW pairing with `vol_total_tw` ("Total Volumes (TW)") explicit.

### Relation kinds (`app/utils/relation_kinds.py`)

The vocabulary of `media_relation.relation_type`, served at
`GET /api/media-relation/kinds`. Fourteen stored kinds; `prequel` is accepted on
write (`INPUT_ONLY_KINDS = {"prequel": "sequel"}`) and stored as a `sequel`
row with the endpoints swapped. How chains and inverses are read is in
[business-rules.md section 13](business-rules.md#13-media-relations-media_relationpy-apputilsrelation_kindspy)
and [systems/relations.md](systems/relations.md).

`RELATION_FAMILIES`: `timeline`, `equivalence`, `branch`, `derivation`.

`remake` and `remaster` arrived with games (a remake rebuilds the work, a
remaster reissues it) and share `renew`'s inverse label, `Original`. Neither
is media-type-scoped - relation kinds never are - so both are offered on
every type.

`dlc` points a DLC at its base game (inverse label `Base Game`). `related` is
the loose link for two works that are connected when no other kind says how:
symmetric, because neither end is the origin, and not transitive, because it
claims no sameness.

| Key | Label | Inverse label | Family | Symmetric | Transitive |
|---|---|---|---|:-:|:-:|
| `sequel` | Sequel | Prequel | `timeline` | | |
| `alternative` | Alternative | Alternative | `equivalence` | yes | yes |
| `corresponding` | Corresponding | Corresponding | `equivalence` | yes | yes |
| `renew` | Renew | Original | `equivalence` | | |
| `directors_cut` | Director's Cut | Original | `equivalence` | | |
| `extended` | Extended | Original | `equivalence` | | |
| `remake` | Remake | Original | `equivalence` | | |
| `remaster` | Remaster | Original | `equivalence` | | |
| `side_story` | Side Story | Parent Story | `branch` | | |
| `spin_off` | Spin-off | Main Story | `branch` | | |
| `setting` | Setting | Main Story | `branch` | | |
| `dlc` | DLC | Base Game | `branch` | | |
| `related` | Related | Related | `branch` | yes | |
| `adaptation` | Adaptation | Source | `derivation` | | |

### Note sections (`app/utils/note_sections.py`)

The registry of what a `note` row may be. Full behaviour is in
[systems/notes.md](systems/notes.md); this lists only the vocabularies.

**Shapes**: `text`, `text_links`, `episode_text`,
`name_links`, `name_entries`, `music_track`, `music_status`,
`structured` (the eight
`STORED_SHAPES`) plus `external` (quotes and memes, which live in their own
tables). `structured` is the newest: the section declares its own ordered
field spec and one component renders it. `name_entries` is owned by no
section today — a title plus one ordered `entries`
array whose items are each a line of text or a labelled link. `name_links`
can only hold URLs and `text_links` has no title, so neither could say
"here is my Malenia plan: two notes and a video".

**Groups** (`NOTE_GROUPS`, the collapsible cards):

| Key | Label |
|---|---|
| `intro_group` | 介紹 Introduction (game and h-game only: 介紹, 新手, 玩法系統; above 評論) |
| `reviews` | 評論&細節 Reviews & Details (for an h-comic or a hentai, only 大眾評價 and 我的評價) |
| `analysis_group` | 解析/解惑/討論 Analysis/Discussion (a game and an h-game read `analysis` in `reviews` instead) |
| `guides` | 攻略 Guides |
| `builds` | 養成&流派 Builds & Growth |
| `gear` | 物品 Items & Gear |
| `compendium` | 圖鑑&名詞 Compendium & Terms (characters, enemies, terms; for an h-game also geography) |
| `story_list` | 劇情列表&任務 Story & Quests (the four story strands, 支線任務 Side Quests, 結局 Endings; game and h-game alike) |
| `worldbuilding` | 世界觀 Worldbuilding (game only; holds 地理 Geography above 時間線) |
| `ng_plus` | NG 多周目 |
| `todo` | 待辦 Todo (rendered inside the game page's Progress slip) |
| `music` | 音樂 Music |
| `tools` | 資源&工具 Resources & Tools (mods and tools, guide resources, then the site-wide Resources) |
| `quotes_memes` | 名言&梗 Quotes and Memes |

**Sections** (`NOTE_SECTIONS`, in display order). "All" means every media
type plus `series`, `franchise`, `collection`; "Entries" means the twelve
media types only; "but H" leaves out h-comic, hentai and h-game. "game,
h-game" is `GAME_OWNERS`, and h-game reads those under game's labels,
placeholders and groups; a section marked "game" alone is one an h-game leaves
out. What the three gated types keep is in
[systems/notes.md](systems/notes.md#the-gated-types-notes).

| Key | Shape | Label | Owners | Group | Kinds / statuses |
|---|---|---|---|---|---|
| `remark` | text_links | 備註 Remark | All | | Catalogue scope, many rows - the shared list |
| `personal_notes` | text_links | 個人筆記 Personal Notes | All | | Personal scope, many rows - each viewer's own beside the catalogue's 備註 |
| `introduction` | text_links | 介紹 Introduction | All but h-comic, hentai | reviews; **intro_group** for game and h-game | First in the 評論 card, or in the 介紹 card for a game; shaped and scoped like 解析 |
| `advantages` | text_links | 優點 Advantages | All but h-comic, hentai | reviews | |
| `disadvantages` | text_links | 缺點 Disadvantages | All but h-comic, hentai | reviews | |
| `double_edged` | text_links | 優缺點 | All but h-comic, hentai | reviews | |
| `public_reviews` | text_links | 大眾評價 Public Reviews | All | reviews | |
| `personal_reviews` | text | 我的評價 Personal Reviews | All | reviews | personal scope |
| `episode_comments` | episode_text | 各集評論 Episode Comments (manga: 各話評論 Chapter Comments; game: 各章評論 Part Reviews) | anime, tv-show, cartoon, manga, game | reviews | locator and text required, no links; manga's placeholder is "Chapter", game's "Chapter / Part" |
| `highlights` | episode_text | 神回/神片段 Highlights | anime | | kinds `HIGHLIGHT_KINDS` |
| `highlight_episodes` | episode_text | 神回/神片段 (manga: 神回) | tv-show, cartoon, manga | | kinds `HIGHLIGHT_KINDS` for tv-show and cartoon only |
| `highlight_passages` | text | 神片段 | book | | |
| `highlight_moments` | episode_text | 神場景 Highlights | game | | locator required, placeholder "Chapter / Boss" |
| `h_comic_highlights` | structured | 亮點 Highlights | h-comic | | KR entries only (`owner_where`); grouped by the `female_characters` names field; label: tags of `H-Comic Highlight Label`, several per row; usefulness select `H_COMIC_USEFULNESS` |
| `h_game_highlights` | structured | 亮點 Highlights | h-game | | female/male characters, route / scene (`locator`), dialogue audio, H 演出形式 and art style (selects over the `h_game` columns' options), label (free text), usefulness, description; every h-game; grouped by `female_characters` |
| `analysis` | text_links | 解析/解惑/討論 Analysis/Discussion | All but h-comic, hentai | analysis_group; **reviews** for game and h-game | Last in the 評論 card for a game - see `groups_by_owner` |
| `cinematography` | text_links | 分鏡/演出/巧思/細節 | anime, anime-movie, tv-show, cartoon, manga, series | analysis_group | |
| `craft` | text_links | 巧思 | book | analysis_group | |
| `foreshadowing` | text_links | 伏筆/前後呼應 Foreshadowing | anime, anime-movie, tv-show, cartoon, manga, book, series, franchise | analysis_group | |
| `symmetry` | text_links | 對稱 Symmetry | same as foreshadowing | analysis_group | |
| `speculation` | text_links | 猜測 Speculation | same as foreshadowing | analysis_group | |
| `easter_eggs` | text_links | 彩蛋/致敬/細節 Easter Eggs/References/Details | every entry type but h-comic, hentai, h-game; series, franchise | analysis_group; **reviews** for game | Right after 解析 in the 評論&細節 card for a game; optional free-text Group in `kind` (`kind_is_group`), suggested from `Easter Egg Group` |
| `beginner` | text_links | 新手 Beginner | game | intro_group | |
| `gameplay_systems` | structured | 玩法系統 Gameplay Systems | game, h-game | intro_group | type (free text), name (CN), alt name, description; groupable by type |
| `controls` | structured | 操作 Controls | game, h-game | guides | Fields: type (`kind`, free text), control (`title`), description (`content`); no links; groupable by type |
| `guide_notes` | text | 攻略筆記 Guide Notes | game, h-game | guides | no links |
| `trivia` | structured | 小知識&技巧 Trivia & Tips | game | guides | title (`title`), description (`content`), titled links; any one makes a row |
| `stats_and_points` | structured | 屬性&配點 Stats & Points | game, h-game | builds | name, min/rec/soft-cap, my value (quick-edit; personal), description |
| `classes` | structured | 職業 Classes | game, h-game | builds | type, name, 定位 role, 解鎖條件 unlock, 核心屬性 key stats, description; no links; groupable by type |
| `skills` | structured | 技能 Skills | game, h-game | builds | type, name, description, links; groupable by type |
| `builds_and_styles` | structured | 配裝&流派 Builds & Styles | game, h-game | builds | name, five nested lists, description, links |
| `team_composition` | structured | 隊伍組成 Team Composition | game, h-game | builds | name, members list (name, 定位, build, notes), description, links |
| `weapons_and_gear` | structured | 武器&裝備 Weapons & Gear | game, h-game | gear | type (suggested from `Weapon & Gear Type`), name, variant, description, links, collect status (default `not collected`; personal), total, collected amount (personal), NG reset (`yes` / `no`, default `yes`); groupable by type |
| `items` | structured | 道具 Items | game, h-game | gear | type (suggested from `Item Type`), name, variant, description, links, collect status (default `not collected`; personal), total, collected amount (personal), NG reset (`yes` / `no`, default `yes`); groupable by type |
| `collectibles` | structured | 收集物 Collectibles | game, h-game | gear | type (suggested from `Collectible Type`), name, variant, description, links, collect status (default `not collected`; personal), total, collected amount (personal), NG reset (`yes` / `no`, default `yes`); groupable by type |
| `characters_guide` | structured | 角色 Characters | game, h-game | compendium | group (suggested from `Character Group`), name, alias, description, My Remark (multi-line; personal); groupable by group |
| `enemies` | structured | 敵人 Enemies | game, h-game | compendium | tier (suggested from `Enemy Tier`), region, name, alias, description, beaten status (default `to beat`; personal), My Remark (multi-line; personal); groupable by tier |
| `game_terms` | structured | 遊戲名詞 Game Terms | game, h-game | compendium | name (CN), alt name, description |
| `player_terms` | structured | 玩家術語 Player Terms | game | compendium | name (CN), alt name, description |
| `story_list_main` | structured | 主線 Main | game, h-game | story_list | order, name, description, links; nestable |
| `story_list_side` | structured | 支線 Side | game, h-game | story_list | order, name, description, links; nestable |
| `story_list_character` | structured | 角色 Character | game, h-game | story_list | order, name, description, links; nestable |
| `story_list_event` | structured | 事件 Event | game, h-game | story_list | order, name, description, links; nestable |
| `side_quests` | structured | 支線任務 Side Quests | game, h-game | story_list | type (suggested from `Side Quest Type`), name (required), region, cautions, prerequisite, core NPC and other NPCs (suggested from the owner's 角色 Characters), rewards (list), remark, links, status (`QUEST_STATUSES`, default `to do`; personal, NG-reset); nestable, groupable by type |
| `endings` | structured | 結局 Endings | game, h-game | story_list | name, completion status (personal), description, links |
| `lore` | text_links | 設定 Lore | game | worldbuilding | |
| `story_terms` | structured | 劇情名詞 Story Terms | game | worldbuilding | name (CN), alt name, description |
| `geography` | structured | 地理 Geography | game, h-game | worldbuilding; **compendium** for h-game | group (suggested from `Geography Group`, top-level rows only), name, description; no links; nestable; groupable by group. Above 時間線 for a game |
| `timeline` | text_links | 時間線 Timeline | game | worldbuilding | |
| `mysteries` | text_links | 未解之謎 Mysteries | game | worldbuilding | |
| `story_other` | text_links | 其他 Other | game | worldbuilding | |
| `ng_flow` | structured | 流程 Flow | game, h-game | ng_plus | name, description, points (list of text), links |
| `ng_carried_over` | structured | 繼承內容 Carried Over | game, h-game | ng_plus | type, name, description, points (list of text), links; groupable by type |
| `ng_before_starting` | structured | 新周目前需完成 Before Starting | game, h-game | ng_plus | type, name, description, points (list of text), links; groupable by type |
| `todo_now` | text_links | 現在進行 Doing now | game, h-game | todo | personal scope; quick move |
| `todo_next` | text_links | 接下來 To do next | game, h-game | todo | personal scope; quick move |
| `todo_later` | text_links | 未來 To do in the future | game, h-game | todo | personal scope; quick move |
| `todo_maybe` | text_links | 可能 Might do | game, h-game | todo | personal scope; quick move |
| `saves` | structured | 存檔 Saves | game, h-game | todo | personal scope; number, name, checkpoint (`regular` / `main`, default `regular`), note, based on slot, at node (a block of the game's choice graph, [systems/game-choices.md](systems/game-choices.md)) |
| `music_status` | music_status | 音樂狀態 Music Status | anime | music (hidden) | kinds `MUSIC_TYPE_KEYS` (`op`, `ed`, `insert_songs`, `ost`), one row each; statuses `MUSIC_TYPE_STATUSES` (personal, behind the `music_status` feature), default `Not Done` |
| `op` | music_track | OP | anime | music | Song Type free text from category `Song Type`, default `normal`; statuses `MUSIC_STATUSES` (personal, behind the `music_status` feature); link text from category `Song Source` |
| `ed` | music_track | ED | anime | music | same as `op` |
| `insert_songs` | music_track | 插入曲 Insert Song | anime | music | statuses `MUSIC_STATUSES` (personal, behind the `music_status` feature); no Song Type; link text from `Song Source` |
| `ost` | music_track | OST | anime | music | same as `insert_songs` |
| `op_ed_changes` | episode_text | OP/ED 變動 | anime, tv-show, cartoon | music | kinds `OP_ED_KINDS`; `takes_links` (URL-string links) |
| `extended_episodes` | episode_text | 加長 | anime, tv-show, cartoon | | |
| `adaptation` | text_links | 改編 Adaptation | anime, anime-movie, tv-show, cartoon, book, series, franchise | | description required on anime, anime-movie, book |
| `mods_and_tools` | structured | 模組&工具 Mods & Tools | game, h-game | tools | type `Mod`/`Tool`, name, developer, description, status (personal, behind the `mod_status` feature); groupable by type |
| `guide_resources` | structured | 攻略資源 Guide Resources | game, h-game | tools | group (free text, no suggestions), name, description, links; groupable by group |
| `resources` | name_links | 資源 Resources | All | standalone; **tools** for game and h-game | optional free-text Group in `kind` (`kind_is_group`); last in the 資源&工具 card on a game |
| `questions` | episode_text | 問題 Questions | All but h-comic, hentai | standalone | description required everywhere |
| `quotes` | external | 名言 Quotes | Entries but H | quotes_memes | |
| `memes` | external | 梗/迷因 Memes | All but H | quotes_memes | |

Kind vocabularies:

| Constant | Values |
|---|---|
| `OP_ED_KINDS` | `變化OP`, `變化ED`, `無OP`, `無ED`, `特殊OP`, `特殊ED` |
| `MUSIC_TYPE_KEYS` | `op`, `ed`, `insert_songs`, `ost` — the kinds of `music_status` |
| `HIGHLIGHT_KINDS` | `神回`, `神片段`, `神篇章` |

The music group's two status vocabularies are `constants.MUSIC_STATUSES` and
`constants.MUSIC_TYPE_STATUSES` above, imported by the registry. An OP or ED's
Song Type is no longer a constant: it is free text, suggested from the
`Song Type` option category below.

**`guide_resources` is not `resources`, and neither replaces the other.** The
site-wide `resources` section (`name_links`, all owners, standalone) holds
plain bookmarks and games inherit it - in the 資源&工具 card, after
`guide_resources`, rather than as a card of its own; `guide_resources`
(`structured`, game and h-game only) holds a pointer to somebody else's
walkthrough with notes attached. Two keys and two labels, because two
subsections called "Resources" in one card would be unreadable.

**The 攻略 sections are twenty sections (for a game) across five cards
rather than one section with a `kind`**, because
each is a list kept separately: which build to run is not the same question as
where the collectibles are.

**The 待辦 buckets are four sections, not one section with a `kind`.**
`sort_index` orders rows within one `(owner, section)` pair and
`PATCH /api/notes/reorder` renumbers the whole section, so a kind-tagged
single section could not order items *within* a bucket. Moving an item
between buckets is a PATCH of `section`, which appends it to the end of the
bucket it lands in; the four are `quick_move`, so each row carries a
"Move to…" list of the other three
([systems/notes.md](systems/notes.md#rules)).

The API rejects a kind the section does not list. The old `特殊變動` values
`回顧` and `其他` belong to no section and cannot be entered.

### Plan-next vocabulary (`app/utils/plan_next_kinds.py`)

The vocabulary of `plan_next.kind` / `plan_next.scope` and the size buckets
stored in `franchise.size_group_*` / `series.size_group_*`. Served at
`GET /api/plan-next/kinds` (which the frontend does not call, see
[Frontend copies](#frontend-copies-of-backend-vocabulary)). Thresholds and
derivation are in
[business-rules.md section 7](business-rules.md#7-size-groups-size_grouppy-plan_nextpy-plan_next_kindspy);
the page is in [systems/plan-next.md](systems/plan-next.md).

`KINDS`: `next`, `rewatch`. `SCOPES`: `entry`, `series`, `franchise`.

`ALLOWED_SCOPES`, keyed by kind then media type:

| Media type | `next` | `rewatch` |
|---|---|---|
| `anime` | entry, series, franchise | entry, franchise |
| `anime-movie` | entry | entry |
| `movie` | entry, series, franchise | entry, series, franchise |
| `tv-show` | entry, series, franchise | entry, series, franchise |
| `cartoon` | entry, series, franchise | entry, franchise |
| `manga` | entry | entry |
| `book` | entry | entry, series, franchise |
| `comic` | entry, series | entry, series |
| `game` | entry | entry, series, franchise |

`PLAN_FLAG_FIELDS` (the virtual API fields that front `plan_next` at entry
scope): `watch_next` and `to_rewatch` on anime, anime-movie, movie, tv-show,
cartoon and hentai; `read_next` and `to_reread` on manga, book, comic and
h-comic; `play_next` and `to_replay` on game and h-game.

Naming a field here is only half the wiring: the router factory sets it on
every listed entry, but pydantic drops a field the response schema does not
declare, **silently**. `GameBase` therefore declares `play_next` and
`to_replay` outright, the same failure mode the link-field tripwire
(`tests/unit/test_link_fields_schema.py`) guards against.

`SIZE_GROUPS` (key and label, from `SIZE_THRESHOLDS` and `_LABELS`):

| Media type | Keys |
|---|---|
| `anime` | `12ep` "12 EP", `24ep` "24 EP", `30ep_plus` "30+ EP" |
| `tv-show`, `cartoon` | `1season` "1 Season", `2season` "2 Seasons", `3season_plus` "3+ Seasons" |
| `movie` | `standalone` "Standalone", `2_3movies` "2-3 Movies", `4movies_plus` "4+ Movies" |
| `comic` | `1_3` "1-3 Issues", `4_10` "4-10 Issues", `11_plus` "11+ Issues" |

`anime-movie`, `manga`, `book` and `game` have no bucket vocabulary. Games
are deliberately unbucketed for now: length is hours, not a count of
episodes or issues, and no threshold has been agreed.

`PLATFORM_GROUPS` - `PC`, `Console`, `Handheld Console`, `Switch` - is the
vocabulary of `plan_next.platform_group`, taken by a game's or an h-game's
`next` row only (`PLATFORM_GROUP_MEDIA_TYPES`).

The Plan page's anime tab adds two groups after the size buckets, **Movie**
(`movie`) and **Other** (`other`), read off the media entry's own airing type
and episode total at display time (`ANIME_AIRING_GROUPS` in `frontend/src/config/planNextGroups.js`).
They are not size buckets: they are not in `SIZE_GROUPS`, Calculate never
derives them and the size override cannot set them.

### Credit roles and tag fields (`app/utils/credit_roles.py`)

`CREDIT_ROLES` is the vocabulary of `media_credit.role`, and since the collapse
it is also the vocabulary of `person_role.role` - one list, not two.

| Key | Label | Target | Media types |
|---|---|---|---|
| `studio` | Studio | studio | anime, anime-movie, game, h-game, hentai |
| `publisher` | Publisher | publisher | anime, anime-movie, manga, book, comic, game |
| `director` | Director | person | anime, anime-movie, movie, game, hentai |
| `producer` | Producer | person | anime |
| `composer` | Music / Composer | person | anime, game |
| `author` | Author | person | manga, book, comic, h-comic, hentai |
| `illustrator` | Illustrator | person | manga, book, comic, h-comic |
| `club` | Club | person | h-comic |
| `seiyuu` | Seiyuu 聲優 | person | anime, anime-movie, hentai, game |

`PERSON_ROLES` (derived, served as `/api/constants` `person_role`): `director`,
`producer`, `composer`, `author`, `illustrator`, `club`, `seiyuu` -
`CREDIT_ROLES` filtered to `target == "person"`, which excludes both company
keys. `club` is the circle an h-comic comes out of: a person row, so artists
can belong to it through `person_membership`; its only scope is the gated
h-comic type.

**`target` is a three-value axis**: `"person"`, `"studio"` or `"publisher"`,
the last pointing at the `publisher` table (see
[data-model.md](data-model.md#publisher)) rather than at a `system_option`
vocabulary. Every reader dispatches on all three explicitly - a two-way branch
whose `else` means "person" mints a `Person` row for a publisher credit.

**A game's developer *is* its studio.** `studio` widened to `game` rather
than a new `developer` role: one company that made the work is the same fact
the anime role records, and a separate key would split one studio's anime and
game credits across two vocabularies. `director` and `composer` widened the
same way. `publisher` covers all six types that credit one (anime,
anime-movie, manga, book, comic, game) for the same reason - see below.

**There is no `publisher_tw` or `comic_publisher` vocabulary.** A publisher is
an entity with a page, not a tag: every such value is a `publisher` credit on
`media_credit`. `publisher` is now the last of the vocabularies that named an outside **company** rather
than a fact about the work; the remaining comic vocabularies (`comic_imprint`,
`comic_continuity`, `comic_era`, `comic_event`) stay tag fields, because an
imprint is arguably a sub-entity of a publisher and the flat `publisher` table
cannot express that.

**One role, six reader-facing words.** `credit_label("publisher", media_type)`
returns 台灣代理商 on anime and anime-movie, 台灣出版社 on manga and book,
出版商 on comic (a comic's publisher is Marvel - the work's *original*
publisher, not a TW licensor) and 發行商 on game. All six types have an
override, so the role's own `"Publisher"` label is never rendered; it survives
only for admin tooling holding no media type. "Publisher / Distributor" names
the concept in code and never reaches a reader.

**Publishers are scoped, and studios are not.** `publisher_scope`
(see [data-model.md](data-model.md#publisher_scope)) is `person_role`'s idea
without the `role` column: zero rows means offered *nowhere*, and
`resolve_publisher(db, name, scope=)` adds scope rows additively on write. It
exists because a distributor list that offers 木棉花 on a game is wrong in a
way a studio list is not. `system_option_scope`'s opposite rule (zero rows =
everywhere) is what makes the two tables read differently.

`seiyuu` is the one row whose credits are **not** stored in `media_credit`:
`CreditRole` carries a `credited_via` field, `"media_credit"` for the other
five and `"character_casting"` for `seiyuu`, and `credit_roles_for(media_type)`
filters to `credited_via == "media_credit"` so `/api/credits` and the sheet
link-column builder never go looking for seiyuu rows there. A seiyuu still
gets a `person_role` row (so they appear in dropdowns and under the person library's 聲優 type
before their first casting exists), but their actual work is
read through `/api/casting`, keyed off `character_casting` and its
`character_casting_voice` rows - see
[systems/credits-and-tags.md](systems/credits-and-tags.md).

The reader-facing word is **derived, not stored**:
`credit_label(role, media_type)` reads 原作 / Author / Writer for `author` on
manga / book / comic and 作畫 / Illustrator / Artist / 繪師 for `illustrator`
on manga / book / comic / h-comic. One vocabulary, several words.

**Person scope is not option scope.** A person is offered in the union of
their `person_role` rows' media-type scopes; there is no "offered everywhere"
state, and a role held with a NULL scope is offered in no dropdown at all. A `system_option` with **zero**
`system_option_scope` rows, by contrast, IS offered everywhere. The asymmetry
is deliberate, not an oversight to tidy up: person credits are auto-scoped on
write, so an "everywhere" state would let the first credit silently narrow the
person - exactly the trap Ruling R27 removed from tags, where using an unscoped
"Disney+" on one TV show hid it from the Cartoon dropdown. Option values are
not auto-scoped, so their "everywhere" state is safe. `legal_scopes(role)` says
which media types a role may be scoped to - the types credited with it, then
its `extra_scopes`; `GET /api/person/role-scopes` serves the map to the admin
form. An extra scope files a person under a type whose entries carry no such
credit field: `director` adds `tv-show` and `cartoon`, and `producer` and
`composer` add `anime-movie`, `movie`, `tv-show` and `cartoon`. It gives no
entry form a field and no sheet tab a column; it only decides which dropdowns
would offer the person once such a field exists.

`TAG_FIELDS` is the vocabulary of `media_tag.field`; each field reads one
Tier 2 category:

| Key | Label | Tier 2 category | Media types |
|---|---|---|---|
| `genre_main` | Genre Main | `Genre Main` | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic |
| `genre_sub` | Genre Sub | `Genre Sub` | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic |
| `label` | Label | `Label` | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic, game |
| `original_source` | Original Source (labelled Exclusive Source on movie) | `Platform` | tv-show, cartoon, movie, h-comic |
| `exclusive_source` | Exclusive Source | `Platform` | anime, anime-movie |
| `serialization_platform` | Serialization Platform | `Serialization Platform` | manga, book |
| `comic_imprint` | Imprint | `Comic Imprint` | comic |
| `comic_continuity` | Continuity | `Comic Continuity` | comic |
| `comic_era` | Era | `Comic Era` | comic |
| `comic_event` | Events | `Comic Event` | comic |
| `game_genre` | Genre | `Game Genre` | game |
| `game_theme` | Theme | `Game Theme` | game |
| `game_mode` | Mode | `Game Mode` | game |
| `combat_mode` | Combat Mode | `Combat Mode` | game |
| `exclusive_platform` | Exclusive Source | `Exclusive Platform` | game |
| `game_platform` | Platform | `Game Platform` | game |
| `h_game_genre` | Genre | `H Game Genre` | h-game |
| `h_game_theme` | Theme | `H Game Theme` | h-game |
| `h_genre_plot` | Genre Plot | `H Genre Plot` | h-comic, h-game, hentai |
| `h_genre_appearance` | Genre Appearance | `H Genre Appearance` | h-comic, h-game, hentai |
| `h_genre_relation` | Genre Relation | `H Genre Relation` | h-comic, h-game, hentai |

Three `Label` values are the tags of content labels - NSFW (`nsfw`),
輕微色情 (`ecchi`) and 擦邊肉番 (`erotica`) - and are kept in step with the
label on each entry, so editing one changes who can see the entry. They are
scoped to all nine `label` types. See
[systems/credits-and-tags.md](systems/credits-and-tags.md).

The three H genre fields are shared by the gated types - one vocabulary per
axis, not one per type - and serve gated types alone, so their **category
itself is a connection**: every value in `H Genre Plot`, `H Genre Appearance`
or `H Genre Relation` is hidden from a session that can see none of those
types, whatever scope rows it has - an unscoped, unused value
included ([authorization.md](authorization.md#shared-records)). They have no
legacy sheet header; h-comic and hentai credits and tags all surface under
their own keys.

**Gated and ungated vocabularies are separate.** No tag field's category
serves a gated type and an ungated one at once, with the one deliberate
exception of `Platform` (below), so a gated entry never shares a genre or
theme value, its usage count or its picker with an ungated one. h-game's genre and theme are therefore their own
fields, `h_game_genre` and `h_game_theme`, reading the gated categories
`H Game Genre` and `H Game Theme`, while `game_genre` and `game_theme` read
`Game Genre` and `Game Theme` and serve game alone. The two H Game categories
serve h-game alone, so they too are a connection of every value in them: a
value is hidden from a session that cannot see h-game whatever its scopes or
uses, and both categories are left out of `/api/constants` for such a session
(`gated_tag_categories` and `hidden_option_categories` in
`app/services/rbac/gated_types.py`, both derived from `TAG_FIELDS`, so
nothing else declares the two as gated). They carry **no aliases**: a gated
type's vocabulary is hand-entered, so IGDB fills neither field on an h-game
and no source value ever creates or tags one of their values (the alias axis
under [Tier 2](#tier-2-system-options); neither is in `ALIAS_CATEGORIES`).
DLsite, the h-game's other source, writes no genre either. A fresh database starts both empty - nothing seeds
them, as nothing seeds the three H Genre categories. Their sheet header and
API attribute are their keys, `h_game_genre` and `h_game_theme`; Pull also
reads an older H-Game tab's `game_genre` and `game_theme` columns into them
(`OLDER_SHEET_HEADERS`), so a sheet backed up while h-game still used game's
vocabularies restores its genres into the H categories
([google-sheets.md](external-sources/google-sheets.md)).

`Platform` is the exception that keeps the ordinary rule. It serves h-comic's
`original_source` beside ungated types' fields and access rows, so its
category is not a connection: a value is hidden only through its uses and its
gated scopes.

The five game fields mirror IGDB's own four fields plus one that is not an
IGDB field: genre, theme, mode and platform carry `system_option_alias` rows
against source `igdb`, while combat mode (PvE / PvP) is hand-entered and
alias-free. All five serve game alone. None of the five has a `LEGACY_SHEET_COLUMN` entry - **`LEGACY_SHEET_COLUMN`
has no `game` rows at all**, by design: games never had legacy comma-joined
columns, so every game credit and tag surfaces under its own key, in the API
and in the sheet alike.

`CHARACTER_TAG_FIELDS` is the vocabulary of `character_tag.field`: a
character's two tag lists, each reading one Tier 2 category.

| Key | Label | Tier 2 category |
|---|---|---|
| `appearance` | Appearance | `Character Appearance` |
| `trait` | Trait | `Character Trait` |

They are deliberately not `TagField`s. `TAG_FIELDS` is keyed by entry media
types, and `gated_tag_categories`, `extract_system_options` and the entry
tabs' sheet columns all walk it; a character belongs to no media type, so
each of these is one vocabulary for every character - never gated, never
scoped. The key is also the character's API attribute and its Character-tab
sheet header. See [credits-and-tags.md](systems/credits-and-tags.md#character-tags).

`original_source` replaced `source_official` (renamed, not added — same
category rename `Official Source` → `Platform`, since the vocabulary now also
serves `media_source` access rows) and gained `movie` as a third media type
during the media-sources change, which also added `exclusive_source` and
widened `serialization_platform` from a real `manga.serialization_platform`
column (dropped) to a shared `TagField` over `manga` and `book`. See
[data-model.md](data-model.md#manga) and
[data-model.md](data-model.md#media_source). The RESPONSE attribute for
`original_source` is not always its own key: `tv-show` and `cartoon` kept the
legacy sheet header `source_official` (`LEGACY_SHEET_COLUMN`), while `movie`
(new to the field, so nothing legacy to keep) surfaces it as
`original_source` — see the response-attribute note in
[data-model.md](data-model.md#virtual-fields-on-media-entries).

`TAG_CATEGORIES` (served as `/api/constants` `tag_categories`): `Genre Main`,
`Genre Sub`, `Label`, `Game Genre`, `Game Theme`, `H Game Genre`,
`H Game Theme`, `H Genre Plot`, `H Genre Appearance`, `H Genre Relation`,
`Character Appearance`, `Character Trait` and `H-Comic Highlight Label` — the subset of the categories below that the admin Add /
Modify / Delete pages offer under their **Tags** sub-tab instead of
**Options**. The split is navigation only: every sub-tab is the same form
over the same `system_option` rows, and nothing in the data or the API marks
a category as a tag. The list is written out, not derived — what puts a
category here is that its values read as tags *on* the work or the character
they are attached to, while `Platform` and the Comic vocabularies name an
outside party and `Game Mode`, `Combat Mode`, `Game Platform` and `Exclusive
Platform` say how or where a game is played. A new category is therefore not
automatically a tag. The two H Game and the three H Genre categories are
withheld from `tag_categories` as from `option_categories` for a session that
can see none of the types they serve - h-game alone for the H Game two. The
Tags sub-tab's picker reads its categories under five headings - **Tags**,
**Game**, **H Game**, **H Genre** and **Character** - the `TIER2_GROUPS` they
belong to.

`COMMON_OPTION_CATEGORIES` (`app/utils/credit_roles.py`, served as
`/api/constants` `common_option_categories`): the **common options**, which
the same three admin pages offer under a third sub-tab, **Common Options**,
rather than under Options. A common option is a suggestion-only vocabulary:
its values are added on the Add page and edited on the Modify page, and
nothing creates one from what was typed into the field it suggests for - the
field stores its text as typed whether or not the list holds it. That is what
separates it from a tag category, whose typed values are created on save. It
is every category the note registry suggests from (`NOTE_OPTION_CATEGORIES`,
below) plus `Needs Work Note` and `Country`, and the sub-tab's picker groups them:

| Group | Categories |
|---|---|
| Note Suggestion | `Easter Egg Group` - what 彩蛋 Easter Eggs' Group suggests (its `kind_category`); `Weapon & Gear Type`, `Item Type`, `Collectible Type`, `Character Group`, `Enemy Tier`, `Side Quest Type`, `Geography Group` - what a game guide note field's `option_category` names (`NOTE_SUGGESTION_CATEGORIES` in `app/utils/note_sections.py`) |
| Music | `Song Type`, `Song Source` - named by a music section's `kind_category` and `link_text_category` |
| Needs Work | `Needs Work Note` - the 待補充 note's common values |
| Studio & Publisher | `Country` - the common countries of a studio and of a publisher |

The grouping is presentation (`TIER2_GROUPS` in
`frontend/src/lib/optionsPageGroups.js`, the same groups the /options page
reads); the set is the server's. Derived from the registry, so a section
that names a new category is a common option with no second edit. See
[systems/notes.md](systems/notes.md#suggestion-categories).

### Common option scopes

Unlike the Tags split, the Common Options one is not navigation only: a
common option category owns its values' scope, so the Common Options
sub-tab draws no **Scopes** picker on Add, and the Modify editor draws none
for a common option. `COMMON_OPTION_SCOPES` (`app/utils/credit_roles.py`)
gives each category the media types its field is read on - for a note
category, the owners of the note sections that name it; for `Needs Work
Note` (read on every type) and `Country` (a studio's or a publisher's, not
a media type's), none:

| Category | Scope a new value is given |
|---|---|
| `Song Type`, `Song Source` | `anime` |
| `Easter Egg Group` | the types that keep 彩蛋: every entry type but h-comic, hentai and h-game, plus `series` and `franchise` |
| the seven game guide categories | `game`, `h-game` |
| `Needs Work Note`, `Country` | none (offered everywhere) |

`POST /api/options` applies it whatever the body's `scopes` say, so the API
rather than the form keeps a new `Song Type` from being offered on every
type. `PUT` leaves a common option's scope rows as they are, including a
row a seed gave it that the category would not (the game guide values
seeded unscoped stay unscoped; a note field only asks for its category on
the owner types its sections apply to, so the two read the same).

`FILTER_ONLY_CATEGORIES`: `Reference Source` (a Tier 2 category with no
`TagField` behind it — it backs `media_source` `kind='reference'` rows directly, resolved by
`option_id` the same way `main`-bucket access rows are, never through
`media_tag`). `NOTE_OPTION_CATEGORIES` (`app/utils/note_sections.py`):
`Easter Egg Group`, `Weapon & Gear Type`, `Item Type`, `Collectible Type`, `Character Group`,
`Enemy Tier`, `Side Quest Type`, `Geography Group`, `Song Type` and `Song Source`, derived from the note sections that name them (a field's
`option_category`, a section's `kind_category` and `link_text_category`)
rather than listed, so a section that names a new category offers it with no
second edit. `OPTION_CATEGORIES` = the tag-field categories, the two character
tag categories (`CHARACTER_OPTION_CATEGORIES`), these eleven, and
`Needs Work Note` (`NEEDS_WORK_NOTE_CATEGORY`) and `Country` (`COUNTRY_CATEGORY`), served as `/api/constants` `option_categories` and unioned with the
categories present in the stored options to build the category picker on the
Add and Modify pages. Without it a declared category holding no values yet
could not be picked at all, so the first value of a new tag field had nowhere
to go — and since that picker is now closed (`OptionCategorySelect`, no typing
a name in), declaring one here is the only way an admin brings a new category
into existence through the UI. A Pull still writes whatever categories the
sheet holds. Delete's picker unions nothing: it lists the categories that have
rows, because an empty one has nothing to delete.

`LEGACY_SHEET_COLUMN` maps each `(media_type, key)` to the Google
Sheets header it has always used (e.g. `("anime", "composer")` -> `music`,
`("anime", "publisher")` -> `distributor_tw`, `("manga", "publisher")` ->
`publisher_tw`). The five `publisher` pairs replaced the four `publisher_tw`
tag pairs and comic's `comic_publisher` pair when those vocabularies retired,
so every tab kept the header it already had; anime-movie's `distributor_tw` is
the one new column.

### Order built-ins (`app/services/domain/order.py`)

| Name | Values |
|---|---|
| `ITEM_IMPORTANCE` | `Essential`, `Recommended`, `Normal`, `Optional` (served as `/api/constants` `order_importance`) |
| `DEFAULT_IMPORTANCE` | `Normal`; the Sheets parser's `normalize_importance` coerces anything unrecognised (NULL, a bad cell) to it. The API does not: an importance is a fixed choice, and a save changing it to a value off `ITEM_IMPORTANCE` is a 422 |
| `MEDIA_TYPE_MODELS` / `VALID_ORDER_MEDIA_TYPES` | all twelve hyphenated media types, games and the three gated types included, so one order can mix watching, reading and playing. Hand-written, not derived from `MEDIA_TABLES`: a new type is not an order step until it is added here |
| `_STATUS_FIELDS` | `watching_status` for anime, anime-movie, movie, tv-show, cartoon; `reading_status` for manga, book, comic |
| `_TOTAL_FIELDS` | `ep_total` (anime, tv-show, cartoon), `ch_total` (manga, book), `issue_total` (comic); movies and anime movies have none |

Generated release orders have no `order_item` rows, so every step of
one is `Normal`. See [systems/orders.md](systems/orders.md).

### RBAC permissions and field groups

`app/services/rbac/permissions.py` declares the permission vocabulary; only
grants (`role_permission` rows) are stored. A name is `<family>.<key>`, except
the bare `admin`, which implies everything.

| Constant | Value |
|---|---|
| `PERMISSION_FAMILIES` | `admin`, `manage`, `media_type`, `self`, `view` — the role axis. Field groups and content labels are the access-mode axis, decided in code by the mode order, and are not permissions |
| `media_type.<key>` | one per hyphenated media type key, e.g. `media_type.tv-show` |

`app/services/rbac/field_groups.py` (`FIELD_GROUPS`):

| Key | Label | Gates |
|---|---|---|
| `sources_restricted` | Restricted Sources | `media_source` rows with `bucket='restricted'`, every media type. Its lowest mode is `normal` (`FIELD_GROUP_LOWEST_MODE` in `app/services/rbac/seed_modes.py`), so the `safe` access mode — what a logged-out visitor resolves — does not show it |

It is the only group. The `other` bucket, personal notes and credits are not
field groups: every viewer gets the other sources and the credits, and a
personal note is read only by its author.

See [authorization.md](authorization.md) for roles, enforcement and content
labels.

### Media type and owner keys (`app/utils/media_resolver.py`)

`MEDIA_TYPE_KEYS` (hyphenated, stored in `media_relation`, `order_item`,
`plan_next`, `media_credit`, `media_tag`, `system_option_scope`; served as
`/api/constants` `media_type`): `anime`, `anime-movie`, `movie`, `tv-show`,
`cartoon`, `manga`, `book`, `comic`, `game`, `h-comic`, `h-game`, `hentai`. `OWNER_TYPE_KEYS` adds the grouping
tiers `series`, `franchise`, `collection` for note and meme owners.
`REQUEST_TARGET_TABLES` adds the five entities `studio`, `publisher`,
`person`, `character`, `identity` (`ENTITY_TABLES`) to those, for
`user_request.target_type` only.

---

## Tier 2: system options

An open vocabulary: values only humans read. Tables `system_option`,
`system_option_scope`, `system_option_usage`, `system_option_alias` and
`system_option_alias_type` are described in
[data-model.md](data-model.md#vocabulary-and-configuration); models are in
`app/models/system.py`; the router is `app/routers/options.py`.

**Categories.** The category string is free text on the API
(`SystemOptionCreate.category: str`), but the ones anything reads are the
ones in `OPTION_CATEGORIES`:

| Category | Offered in (scopes) | Read by |
|---|---|---|
| `Genre Main` | per value, among the eight mainstream types (anime, anime-movie, movie, tv-show, cartoon, manga, book, comic) | tag field `genre_main`. One vocabulary for all eight: a value with no scope rows is offered on every type, and one scoped to several (`奇幻` on anime and manga, say) is offered on exactly those. Game is not among them - its genres are `Game Genre`. An alias category: MAL's genres and themes (anime, anime movie, manga, book) and TMDB's genres (movie, TV show, cartoon) land here once reviewed ([systems/aliases.md](systems/aliases.md)) |
| `Genre Sub` | per value, among the eight mainstream types | tag field `genre_sub`; shared across the eight the same way as `Genre Main`. An alias category, like `Genre Main` |
| `Label` | per value, among the eight mainstream types and game | tag field `label` (標籤: viewing-experience tags such as 會跳OP; seeded with three values by migration `l1a2b3e4l5o6`). An alias category, like `Genre Main` |
| `Platform` | varies per value | tag fields `original_source` (tv-show, cartoon, movie, h-comic) and `exclusive_source` (anime, anime-movie), **and** `media_source` `kind='access', bucket='main'` rows on every media type. Renamed from `Official Source` (merged the old `TV Show Official Source` / `Cartoon Official Source`); serves two different questions, split by the `usage` axis below |
| `Reference Source` | varies per value | `media_source` `kind='reference', bucket='main'` rows only — no `TagField`, in `FILTER_ONLY_CATEGORIES`. Gained `SteamDB`, `HowLongToBeat` and `Metacritic` for games, and `Official site` gained a `game` scope; every `game`-scoped value and `Twitter` also carry `h-game` (below); `Wikipedia` and `Fandom wiki` are unscoped and so already reach games |
| `Serialization Platform` | manga, book | tag field `serialization_platform`; seeded from the old free-text `manga.serialization_platform` column values. Also the vocabulary of a manga's and a book's **Main Sources** - their `main` access `media_source` rows (`category_for_kind` in `app/utils/source_fields.py`, `SERIALIZATION_ACCESS_TYPES`): the picker offers every value, whatever it is scoped to, and no `Platform` value |
| `Comic Imprint` | comic | tag field `comic_imprint` |
| `Comic Continuity` | comic | tag field `comic_continuity` |
| `Comic Era` | comic | tag field `comic_era` |
| `Comic Event` | comic | tag field `comic_event` |
| `Game Genre` | game | tag field `game_genre`; 23 Chinese values seeded by `g1a2m3e4s5`, each with an IGDB alias. Serves game alone - no value carries an `h-game` scope (`h1g2genrthm3` moves an existing database's h-game values to `H Game Genre`) |
| `Game Theme` | game | tag field `game_theme`; 20 seeded values, each with an IGDB alias. Serves game alone, as `Game Genre` |
| `Game Mode` | game | tag field `game_mode`; 5 seeded values, each with an IGDB alias |
| `Combat Mode` | game | tag field `combat_mode`; `PvE` and `PvP`, seeded **without** aliases - it is not an IGDB field |
| `Exclusive Platform` | game | tag field `exclusive_platform`, a game's Exclusive Source: `PC`, `PlayStation`, `Xbox`, `Nintendo`, `Mobile`, the main-platform order of `Game Platform` without `Browser` (`EXCLUSIVE_PLATFORMS`, seeded by `seed_exclusive_platforms`; `g1m2ainplat3` gives an existing database the same order). The Game form's single choice offers them in that order. Single-valued - the form offers one or none. Not anime's `exclusive_source`, which draws from Platform and must match a main access row |
| `Game Platform` | game | tag field `game_platform`; six **main platforms** (families) - `PC`, `PlayStation`, `Xbox`, `Nintendo`, `Mobile`, `Browser` - offered first, then every **specific platform** (console) under its short name (`PS5`, `Switch`, …), grouped by family in the same order; the list is under [Game Platform: families and consoles](#game-platform-families-and-consoles). A console brings its family on every write, and a game stores its main platforms first. Brand names, so English rather than Chinese |
| `H Game Genre` | h-game | tag field `h_game_genre`; gated, so hidden whole from a session that cannot see h-game. Hand-entered and alias-free: no source fills it, and a value typed into the H-Game form creates itself. A fresh database ships it empty; `h1g2genrthm3` fills an existing one with every `Game Genre` value h-game was offered or tagged with |
| `H Game Theme` | h-game | tag field `h_game_theme`; as `H Game Genre`, from `Game Theme` |
| `H Genre Plot` | h-comic, h-game, hentai | tag field `h_genre_plot`; admin-managed, ships empty |
| `H Genre Appearance` | h-comic, h-game, hentai | tag field `h_genre_appearance`; admin-managed, ships empty |
| `H Genre Relation` | h-comic, h-game, hentai | tag field `h_genre_relation`; admin-managed, ships empty |
| `Character Appearance` | unscoped (every character) | character tag field `appearance`; admin-managed, ships empty, and a value typed into the character form creates itself |
| `Character Trait` | unscoped (every character) | character tag field `trait`; admin-managed, ships empty, and a value typed into the character form creates itself |
| `H-Comic Highlight Label` | unscoped; gated with h-comic as a category (`NOTE_TAG_CATEGORIES`) | the tags of an `h_comic_highlights` row's Label (`fields.label`, several per row); a label typed that it does not hold is created by the note's save; the picker reads it most-used first (`GET /api/notes/tag-values`). `h1l2labeltag3` filled it with every label the rows held as free text |
| `Song Type` | anime (`COMMON_OPTION_SCOPES`) | suggestions for the Song Type (`note.kind`) of an `op` or `ed` row; `normal`, `different version`, `all inclusive version` seeded by `m1s2ongstat3`. Suggestions only - a value not in the list is stored as typed |
| `Easter Egg Group` | the 彩蛋 owners (`COMMON_OPTION_SCOPES`) | suggestions for a 彩蛋 Easter Eggs row's Group (`easter_eggs`, `note.kind`); ships empty. Suggestions only - a group not in the list is stored as typed |
| `Song Source` | anime (`COMMON_OPTION_SCOPES`) | suggestions for a song link's title (`text` of a titled link on `op`, `ed`, `insert_songs`, `ost`); `YouTube`, `YouTube Music`, `Spotify`, `Apple Music`, `Bilibili` seeded by `m1s2ongstat3`. Suggestions only, like `Song Type` |
| `Character Group` | seeded values unscoped, a value added since `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 角色 Characters row's group (`characters_guide`, `note.kind`); `商人`, `重要NPC`, `主角`, `同伴`, `可攻略`, `反派` seeded by `n1o2tesrwk3`. Suggestions only |
| `Collectible Type` | seeded values unscoped, a value added since `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 收集物 Collectibles row's type (`collectibles`, `note.kind`); `重要物品` seeded by `n1o2tesrwk3`. Suggestions only |
| `Item Type` | seeded values unscoped, a value added since `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 道具 Items row's type (`items`, `note.kind`); `重要道具`, `任務道具` seeded by `n1o2tesrwk3`. Suggestions only |
| `Weapon & Gear Type` | seeded values unscoped, a value added since `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 武器&裝備 Weapons & Gear row's type (`weapons_and_gear`, `note.kind`); ships empty. Suggestions only |
| `Enemy Tier` | seeded values unscoped, a value added since `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 敵人 Enemies row's tier (`enemies`, `note.kind`); ships empty. Suggestions only |
| `Side Quest Type` | seeded values unscoped, a value added since `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 支線任務 Side Quests row's type (`side_quests`, `note.kind`); `大支線` and `小支線` seeded by `s1q2uests345`. Suggestions only |
| `Geography Group` | seeded values unscoped, a value added since `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 地理 Geography row's group (`geography`, `note.kind`); ships empty. Suggestions only |
| `Needs Work Note` | unscoped (read by the 待補充 note field) | the common notes a 待補充 Needs Work mark is given (`NEEDS_WORK_NOTE_CATEGORY`, `app/utils/credit_roles.py`): one-click picks beside the note field on Add, Modify, the detail page badge and the Needs Work page, and the field's only suggestions - the notes other marks carry are not offered; ships empty. A common option: suggestions only - the note is free text and a value not in the list is stored as typed, never added to it |
| `Country` | unscoped (read by the studio Countries field and the publisher Country field) | the common countries of a studio and of a publisher (`COUNTRY_CATEGORY`, `app/utils/credit_roles.py`): the typing suggestions of the Countries field on the studio Add and Modify tabs and of the single Country field on the publisher Add and Modify tabs, with no chip picks; seeded by `c1o2untryopt3` with every distinct country a studio already held, most-used first. A common option: suggestions only - a country not in the list is stored as typed, never added to it |

**h-comic has Platform values of its own**, scoped to `h-comic` alone and
split by usage (migration `h5c6malsrc7`). The regional storefronts an
h-comic is read on - `DLsite TW`, `DLsite JP`, `Toptoon TW`, `Toptoon KR`,
`Toomics TW`, `Toomics KR`, `Lezhin TW`, `Lezhin KR` - carry `watch`, so they
are its Main Sources. The publishers a KR work is officially serialised by -
`DLsite`, `Toptoon`, `Toomics`, `Lezhin` - carry `origin`, so they are its
Official Source. `Prime Video` carries explicit scopes for the
five watched types (anime, anime-movie, movie, tv-show, cartoon) rather than
none: a value with no scope rows is offered on **every** type, which put a
streaming service in the Main Sources picker of every read and gated type -
and, with no Platform value of its own, it was the only thing h-comic offered.
`Official site` and `Twitter` are scoped to `h-comic` too.

**hentai is offered what anime is, plus DLsite** (migration `h6e7n8srcs9`).
Every `Platform` value scoped to `anime` carries a `hentai` scope as well, and
so do `DLsite TW` and `DLsite JP` (still `watch`-only, so Main Sources and not
an origin picker). `Official site` and `Twitter` are scoped to `hentai`, the
two links Tenrai writes for it. A value carrying no scope rows is left alone,
since it already reaches every type. The scope is copied once, not derived: a
`Platform` value later given an `anime` scope needs its `hentai` scope added on
the Options page too.

**h-game is offered the reference sources game is, plus Twitter** (migration
`h8g9refsrc0`). Every `Reference Source` value scoped to `game` - `SteamDB`,
`HowLongToBeat`, `Metacritic`, `Official site` - carries an `h-game` scope as
well, and so does `Twitter`. A value scoped to `game` alone is not offered on
h-game: the two are different scopes, and only the unscoped `Wikipedia` and
`Fandom wiki` reach both without one. The same two rules as hentai hold: an
unscoped value is left alone, and the scope is copied once, so a value later
given a `game` scope needs its `h-game` scope added on the Options page too.
h-game has no `Platform` values: like game, it has no access rows.

**Restricted sources are suggested, not a vocabulary.** A `restricted`
`media_source` row is free text, so the names each type offers, and which of
them it prefills by default - `Gimy` on the watch types, `Anime1` on anime, `BatCave` on comic,
the book sites, `禁漫天堂` and the six KR names on h-comic, `Hanime1` on
hentai, and the rest - live in the frontend (`lib/restrictedSources.js`; the
full table is in [Admin Pages](frontend/admin-pages.md#add-addjsx)), not in
`system_option`. The server never checks them, and any other name is still
accepted. Which names a new entry is actually prefilled with is picked per
type on `/defaults` and stored with the form defaults.

**The game vocabulary is seeded from code, not inline SQL.**
`app/utils/game_vocabulary.py` holds `GAME_VOCABULARY` (the five tag
categories above, Chinese values with their IGDB aliases - `Game Platform`
excepted, whose values are brand names), `GAME_REFERENCE_SOURCES` (`SteamDB`,
`HowLongToBeat`, `Metacritic`) and `GAME_SHARED_REFERENCE_SOURCES`
(`Official site` - a value the seed does not own, which only gains a `game`
scope). **Games seed no `Platform` values at all**: where a game can be
*played* is the `game_platform` tag, and which copy was owned is `game_copy`,
so a game has no `media_source` access row and the Sources editor hides that
group for games. `seed_game_vocabulary`
is called by migration `g1a2m3e4s5` **and** by the test fixtures, which is why
the data lives outside the revision file: the suite builds its schema with
`create_all` and never runs Alembic, so a seed buried in a revision could not
be tested at all. It is idempotent on every row.

**The seed refuses to scope a value it did not create.** A `system_option`
with no scope rows is offered *everywhere*, so adding a `game` scope to an
already-shared unscoped value (`Wikipedia`, `Fandom wiki`) would **narrow**
it to games and silently remove it from every other media type's picker.
`_ensure_scope` therefore returns early for a value it did not create that
carries no scopes. Those values already reach games precisely by being
unscoped.

**The `usage` axis (`system_option_usage`, model `SystemOptionUsage`)**
narrows `Platform` further, orthogonally to scope: scope says *which media
types* a value is offered on, usage says *for what*. A value with no usage
rows serves both; `usage='origin'` values (Fox, ABC, The CW, and the same
growing set of broadcast-only networks for TV and cartoons) are filtered out
of every `media_source` access-row picker but still offered on
`original_source`/`exclusive_source`; `usage='watch'` restricts the reverse
way. **Usage is a `Platform`-only axis** (`USAGE_CATEGORIES` in
`app/utils/source_fields.py`): Platform is the one category that feeds two
pickers, so it is the only one a usage can narrow. The API refuses usage rows
on any other category, and the Add / Modify forms show `UsagePicker` only when
the category is Platform. `resolve_option`/the options router read it exactly like `scope` — see
[data-model.md](data-model.md#system_option_usage). Round-tripped through the
`System Option Usage` tab — see [google-sheets.md](external-sources/google-sheets.md) — so a
`usage` row set on one machine reaches the other via Backup/Pull.

**The `alias` axis (`system_option_alias`, model `SystemOptionAlias`)** is the
third sibling: scope says *which media types*, usage says *for what*, alias
says *what an external source calls it*. Values are stored in Chinese because
that is what the pickers show, so a source's English - MAL's and TMDB's
genres and themes, IGDB's genres, themes, modes and platforms - is a wire
format resolved on the way in. Every such value is recorded against its entry
(`source_value`) and resolved for the entry's own media type by
`resolve_source_value` (`app/services/domain/aliases.py`), **ignoring case
and surrounding spaces**, so IGDB's `  Action ` finds a stored `action`. The
whole rule set - recording, resolution, pending, the review page, blocking
and its cleanup, Fill and Replace, provenance and Backup / Pull - is
[systems/aliases.md](systems/aliases.md). What belongs to the vocabulary:

- **Absence is not permissive here**: a source value with no alias row is not
  "matched by everything", it simply cannot be resolved, and it waits as
  **pending** on the Alias Review page (`/alias-review`) until it is mapped to
  an option, given a new one, or blocked. No option is ever created from a
  source value by a fetch.
- **A row may be limited to media types** (`system_option_alias_type`; none
  means every type), and **a row with no option is a block**: the value
  becomes nothing on the row's types. A value may be blocked on one type and
  mapped on another, never both on one type - the option form and the review
  actions refuse it with a 422.
- **One value in another field for one type is two options.** There is no
  per-type field routing: `奇幻` in Genre Main on most types and in Genre Sub
  on one is a Genre Main option and a Genre Sub option, each with an alias
  limited to its types.
- **A mode or a platform lands only in its own category** - `Game Mode`,
  `Game Platform` - and a genre or theme in any other alias category
  (`alias_categories_for_kind`, `app/utils/source_fields.py`).

`source` must be one of `ALIAS_ROW_SOURCES` in `app/utils/source_fields.py` -
`all`, `igdb`, `mal` and `tmdb`. **All** names no source: an All row is read
for a value whatever source returned it, and a row of that source covering
the media entry's type takes precedence over it, so a source-specific alias
or block is an exception carved out of an All rule. The reasoning is
[2026-12-03-alias-source-all.md](notes/decisions/2026-12-03-alias-source-all.md).
The Steam sync writes columns only (prices,
Metacritic score, playtime, achievements) with no tags or credits, so it
never resolves a vocabulary value and `ALIAS_SOURCES` has no `steam` entry;
validated for the same reason scopes are, since a typo'd source saves happily
and then never matches. Values are stored trimmed. Of one option's aliases,
no two of one source may differ only in case or surrounding spaces —
`uq_system_option_alias_normalised` is UNIQUE on (`option_id`, `source`,
`lower(btrim(value))`), and `uq_system_option_alias_blocked` keeps one block
per (`source`, `lower(btrim(value))`). The validator drops an exact repeat,
since either copy is the same row, and refuses two spellings with a 422
naming both, since which one to keep is the admin's call. The same value
under another source or on another option is allowed. Carried on
`SystemOptionCreate`/`SystemOptionResponse` as `{source, value, media_types}`;
the `PUT` replaces the list, but diffs the rows by source and value so a row
that stays keeps its id and the provenance of the tags it gave. Round-tripped
through the `System Option Alias` tab, where a sheet row matches a local
alias by the same normalised value, a block carries a blank `option_id`, and
the types travel as a `media_types` JSON-list cell.

**Seven categories may carry aliases**, listed in `ALIAS_CATEGORIES`
(`app/utils/source_fields.py`): `Game Genre`, `Game Theme`, `Game Mode` and
`Game Platform` - the four game fields IGDB fills, game's alone - and
`Genre Main`, `Genre Sub` and `Label`, which MAL's and TMDB's genres and
themes land in (Genre Main on first review; an alias may send a value to
Genre Sub or Label instead). An alias on any other category is a 422,
`H Game Genre` and `H Game Theme` included: a gated type's vocabulary is
hand-entered, and no source value is recorded for a gated entry. The list is
code rather than an admin setting because an alias is only useful where a
pipeline asks for one; opening a category means teaching a pipeline to read
it. Left open, an admin could alias a value into `Comic Imprint` and watch it
do nothing forever, with nothing to say why.

**Each category takes its own sources and media types**
(`ALIAS_CATEGORY_SOURCES` in `app/utils/source_fields.py`, `alias_media_types`
in `app/services/domain/aliases.py`), and the option form and the review
actions refuse anything else with a 422:

| Category | Sources (the first is the editor's default) | Media types an alias may be limited to |
| --- | --- | --- |
| `Genre Main`, `Genre Sub` | All, MAL, TMDB | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic |
| `Label` | All, IGDB, MAL, TMDB | those eight and game |
| `Game Genre`, `Game Theme`, `Game Mode`, `Game Platform` | IGDB | game alone, so the editor offers no choice |

The types are the ungated types with a field of the category, so they follow
`TAG_FIELDS`; none chosen covers every one of them.

The MAL and TMDB aliases come from the owner's review of the values Fill
recorded. Revision `a1l2iasetup3` applies that review as data: it creates the
options the review adds, and 太空 (Genre Main), 家庭, 超級英雄 and 黑色幽默
(Genre Sub), 有創意 and LGBTQ (Label) when a database lacks them, scoped as
the review scopes them; aliases each reviewed value to its option with source
All limited to the types the option is used on (Iyashikei to the one Genre
Sub option `溫馨 / 療癒`, the slash part of its name); tags the media entries
that recorded the value as the review page's Map does; sets the scope of
every option the review lists, aliased or not, to the review's - "Same as
Usage" is the types it is used on, "All" is no scope rows - replacing the
scope it had; and blocks the values the review blocks, with source All. Every
alias's types fall inside its option's review scope, so a tagged media entry's
type is always one the option is offered on. It is idempotent, skips (and
logs) any other listed option a database does not hold, with its aliases and
scope, leaves pending values and the game categories alone, and is
irreversible.
`scripts/alias_setup_dry_run.py` prints what it would do to a database at its
parent revision, inside a transaction it rolls back. Every later value arrives
as pending once Fill has recorded it. The IGDB aliases
`game_vocabulary.py` seeds cover every type, as every alias with no type rows
does.

`Game Platform` is the many-to-many one: every console's IGDB name is an alias
of the console **and** of its family, so `PlayStation 4` resolves to both
`PlayStation` and `PS4`. Resolution returns every match for exactly that
reason, and tagging adds each option once; in the other categories a value
usually resolves to one option or none. `game_vocabulary.py` seeds the rows, and their
values and aliases are editable by hand — a new console is exactly the case
where waiting for a code change would be silly. Which family a console
belongs to is **not** editable: see below. `Combat Mode` is the game category
with **no** aliases: PvE / PvP is a hand-made classification IGDB does not
model.

### Game Platform: families and consoles

`GAME_PLATFORMS` in `app/utils/game_vocabulary.py` is the one statement of
which console belongs to which family; the seed, the tag write and the picker
all read it. The values are short, compact tag names; the IGDB alias is the
full name IGDB uses. A family is a **main platform** and a console a
**specific platform**; the table lists the families in main-platform order.

| Family | Consoles (IGDB name, where it differs) |
| --- | --- |
| `PC` | `Windows` (PC (Microsoft Windows)), `Mac`, `Linux`, `DOS` |
| `PlayStation` | `PS1` (PlayStation), `PS2`, `PS3`, `PS4`, `PS5` (PlayStation 2–5), `PSP` (PlayStation Portable), `Vita` (PlayStation Vita), `PS VR`, `PS VR2` (PlayStation VR, VR2) |
| `Xbox` | `Original Xbox` (Xbox), `Xbox 360`, `Xbox One`, `Xbox Series X\|S` |
| `Nintendo` | `Switch`, `Switch 2` (Nintendo Switch, Switch 2), `Wii`, `Wii U`, `GameCube` (Nintendo GameCube), `N64` (Nintendo 64), `SNES` (Super Nintendo Entertainment System), `Super Famicom`, `NES` (Nintendo Entertainment System), `Famicom` (Family Computer), `DS`, `DSi`, `3DS`, `New 3DS` (Nintendo DS, DSi, 3DS, New Nintendo 3DS), `Game Boy`, `Game Boy Color`, `Game Boy Advance` |
| `Mobile` | `iOS`, `Android`, `Windows Phone` |
| `Browser` | none - a family alone, aliased `Web browser` |

The first Xbox is `Original Xbox` because `Xbox` is the family's value and
`uq_system_option_value_normalised` allows one per category.

**Main platforms come first, everywhere a list of platforms is shown.** The
`sort_order` the seed and `g1m2ainplat3` give the category is the six families
in the order above, then every console grouped by family in that same order,
so the picker - and anything else ordered by `sort_order` - offers the main
platforms first. There is no heading or separate section: the two grains read
as one list.

**A console brings its family.** `replace_tags` is the one write path for
tags - the credits API, Fill and Pull all go through it - and for
`game_platform` it runs `with_platform_families` first: a console whose family
is not among the values gets the family added, and the families come first in
the fixed main-platform order - PC, PlayStation, Xbox, Nintendo, Mobile,
Browser - whatever order they were handed in, then every other value in the
order it was handed. So `Switch, PS5, PC` is stored as
`PC, PlayStation, Nintendo, Switch, PS5`, and `Windows, PS5, PC` as
`PC, PlayStation, Windows, PS5`. A value that is neither a family nor
a known console counts as specific. A family alone brings no console, and the
rule applies to no other tag field. **Removing a family while one of its
consoles stays tagged keeps the family**: the write puts it straight back.
Remove the consoles too and the family goes with them.

The picker does the same before the save (`lib/gamePlatforms.js`, used by
the Game form's Platform field), so picking `Switch` shows `Nintendo` picked,
ahead of every console, and removing `Nintendo` beside `Switch` does nothing.
It holds no copy of the console-to-family map: every `Game Platform` option on `GET /api/options` carries `family`, the
console's family name (null on a family and on every other category), read
from `GAME_PLATFORMS` rather than stored. It does hold the six main
platforms, as `MAIN_PLATFORMS`, because the library's Platform filter orders
its chips without loading options; a unit test keeps it equal to
`GAME_PLATFORMS`' families.

Fill tags both grains from one IGDB platform, and stores them through
`replace_tags`, so IGDB's `PlayStation 4, PlayStation 5, PC (Microsoft
Windows)` is stored as `PC, PlayStation, PS4, PS5, Windows`. Games tagged
before the consoles existed keep their family tags alone; no console was
guessed for them.

**Deleting a conversion** removes only the external name, never the value it
points at. There is no alias endpoint, so it is a `PUT` of the option without
that row (`optionWithoutAlias` in `frontend/src/components/forms/AliasPicker.jsx`),
matched on the `(source, value)` pair. The tags the alias gave read as set by
hand from then on (`media_tag.alias_id` is set to NULL). Once gone, a fetch
meeting that name records it as pending review.

Aliases are read on **`/aliases`** (Alias Conversion), edited under
**System → Alias** on Add / Modify, where the blocked values are too, and
settled for the values no alias resolves yet on **`/alias-review`** (Alias
Review). See [frontend/admin-pages.md](frontend/admin-pages.md) and
[systems/aliases.md](systems/aliases.md).

**How scopes work.** One vocabulary per category; each value carries the
media types it is offered in as `system_option_scope` rows. A value with
**no** scope rows is offered everywhere. Reads filter with
`GET /api/options?scope=cartoon` or `GET /api/options/{category}?scope=cartoon`,
which returns values that are unscoped *or* scoped to that key. Results are
ordered by `category`, `sort_order`, `value`. Scopes must be one of
`MEDIA_TYPE_KEYS` (validated in `app/schemas/system.py`, duplicates dropped).

**Hidden values.** Both reads apply the shared-record rule
([authorization.md](authorization.md#shared-records)): a value every
`media_tag` row of which is on a label-hidden entry, and that is scoped to no
gated type the viewer can see, is left out for that viewer. A value used
nowhere and scoped to no gated type stays. A scope naming a gated type the
viewer cannot see is dropped from a visible value's `scopes`, and a
`?scope=` naming one answers `[]`.

**Writes.** `POST /api/options/`, `PUT /api/options/{id}`,
`DELETE /api/options/{id}` need `manage.catalog` (`require_manage_catalog`),
the key of the Add and Modify forms where an option is written, which `super`
holds and the admin does not. `manage.options`, the Note pages' key, opens
only reads. Add and update reject a value the category already holds,
ignoring case and surrounding spaces (`uq_system_option_value_normalised`),
with a 400; update replaces the
scope, usage and alias lists wholesale with the ones in the payload (a common
option keeps its scope rows, see [Common option scopes](#common-option-scopes)); delete cascades to the scope rows and is not recorded in Data History.
Scopes are edited under System → System Option on Add / Modify
(`frontend/src/components/forms/ScopePicker.jsx`, used by `OptionsAddTab.jsx`
and `OptionsModifyTab.jsx`), alongside `UsagePicker.jsx` and `AliasPicker.jsx`,
for every category but a common option, whose scope is its category's (see
[Common option scopes](#common-option-scopes)). Those pages ask
`manage.catalog`, the same key the writes do; the admin's Note pages are
read-only.

**Scopes are admin data, never derived from usage.** Saving a tag no longer
stamps the entry's media type onto the value: doing so meant using an unscoped
`Disney+` on one TV show silently removed it from the Cartoon dropdown. The
only automated pass that touches scopes is `extract_system_options`
(`app/services/domain/options_extraction.py`), and it is **purely additive**:
it walks every `media_tag`, and for each `(option_id, media_type)` pair with no
scope row it inserts one. It never removes a row, skips tags whose `field` is
not in `TAG_FIELDS` or whose option no longer exists, skips any option with no
scope rows at all - unscoped already means every media type, so a first row
would narrow it - and reads the existing
pairs once up front so two entries sharing a genre cannot insert a duplicate.
It runs at the end of every `run_sync_<type>` in `app/services/calculation.py`
(so Calculate All calls it seven times) and after credit backfill.

**Retired categories.** `system_option` is a free-text `category` column and
the Options page lists whatever distinct values it holds, so every superseded
vocabulary stayed on screen long after its successor took over. Migration
`o1r2p3h4a5n6` deletes the thirteen that nothing reads: `Distributor TW`,
`Manga Publisher TW` and `Novel Publisher TW` (merged into
`Publisher / Distributor TW`); `TV Official Source` and
`Cartoon Official Source` (merged into `Official Source` — since renamed to
`Platform` by the later media-sources migration `st1a2g3s4`, described
above); and `Director`,
`Studio`, `Manga Author`, `Novel Author`, `Novel Illustrator`, `Comic Writer`,
`Music / Composer` and `Producer`, which are Tier 3 entities now. Three values
existed only in a retired category and were moved first: `bilibili` into
`Publisher / Distributor TW` scoped `anime` (distinct from
`bilibili (GoodShow)`), `FX` into `Official Source` scoped `tv-show` (distinct
from `Fox`), and the studio names `Gonzo`, `Project No.9` and `SANZIGEN`,
which became `studio` rows. Both FKs into `system_option` are
`ON DELETE CASCADE`, so the delete skips any option a `media_tag` still points
at rather than taking entry data with it.

`Publisher / Distributor TW` and `Comic Publisher` are on the drop list too:
their rows are `publisher` credits now. `bilibili` among them is a `publisher`
entity, seeded with the `anime` scope even though no entry credits it, since a
scope row is cheap and a missing one is invisible.


## Tier 3: people, studios and publishers

Categories that named a person, a studio or a publisher are entity rows, not vocabulary
strings, because a director needs multilingual names, a rating, a photo and
a remark. See [systems/credits-and-tags.md](systems/credits-and-tags.md) for
the full system and [data-model.md](data-model.md#people-studios-and-links)
for the `person`, `person_role`, `studio`, `publisher`, `publisher_scope` and
`media_credit` tables.

Keyed by the LIVE role, with the old categories that folded into it. System
Options lists the entity records under its Internal Keys tier as the server
serves them (`GET /api/options/entity-records`, built from `CREDIT_ROLES` in
`app/utils/credit_roles.py`): studio, publisher, every person role - `club`
and `seiyuu` included, which replaced no category - and `character`, each with
its scopes and count. The rows below are the ones that replaced a category.

| Old option categories | New home | Notes |
|---|---|---|
| `Studio` | `studio` | credited via `media_credit` role `studio` |
| `Publisher / Distributor TW` · `Comic Publisher` | `publisher` | credited via `media_credit` role `publisher`, offered per media type through `publisher_scope`. One role, four labels: 台灣代理商 on anime and anime-movie, 台灣出版社 on manga and book, 出版商 on comic, 發行商 on game |
| `Director` | `person`, role `director` | scoped by media type on `person_role`: anime, anime-movie, movie |
| `Producer` | `person`, role `producer` | scoped anime |
| `Music / Composer` | `person`, role `composer` | scoped anime |
| `Manga Author` · `Novel Author` · `Comic Writer` | `person`, role `author` | one role, three labels: 原作 on a manga, Author on a book, Writer on a comic |
| `Manga Author` · `Novel Illustrator` · `Comic Artist` | `person`, role `illustrator` | 作畫 on a manga, Illustrator on a book, Artist on a comic. `Manga Author` covered this half too, before the split |

A rating of a person, studio, publisher or character is the viewer's own
`user_rating` row, on `MY_RATINGS` and enforced on every write; `gender` is
enforced against `GENDERS` on `character` and against `PERSON_GENDERS` on
`person`
([above](#apputilsconstantspy)). A `character` / `character_voice` shape was once
designed but not built (see the old "Deferred" note this replaced in
[systems/credits-and-tags.md](systems/credits-and-tags.md)); the feature that
was actually built uses different names and a different shape - `character`
and `character_casting` (migration `c1h2a3r4a5c6`) - and diverges from that
old design in three deliberate ways detailed there.

---

## Fixed constants

Numbers and field lists that are hard-coded but are not dropdown vocabularies.

**Fields Fill considers "missing"** (`app/utils/utils.py`; used by the
`has_missing_values_<type>` checks in
[business-rules.md section 5](business-rules.md#5-missing-value-checks-that-drive-fill-checkingpy-utilspy)).
Column fields and link fields are listed separately because credits and tags
are no longer columns.

| Constant | Fields |
|---|---|
| `ANIME_FIELDS_TO_FILL` | `airing_type`, `airing_status`, `release_date_jp`, `release_season`, `mal_rating`, `mal_rank`, `ep_total`, `runtime_min`, `cover_image_file` (`official_link`/`twitter_link` were dropped columns and are deliberately not listed — Fill writes them as `media_source` reference rows now) |
| `ANIME_MOVIE_FIELDS_TO_FILL` | `release_status`, `release_date_jp`, `mal_rating`, `mal_rank`, `cover_image_file` (same `official_link`/`twitter_link` exclusion) |
| `MOVIE_FIELDS_TO_FILL` | `length_min`, `release_status`, `release_date_usa`, `imdb_rating`, `cover_image_file` |
| `MOVIE_LINK_FIELDS_TO_FILL` | `("credit", "director")` |
| `TV_SHOW_FIELDS_TO_FILL` | `airing_status`, `release_date`, `imdb_rating`, `imdb_series_rating`, `ep_total`, `runtime_min`, `cover_image_file` |
| `CARTOON_TV_FIELDS_TO_FILL` | `airing_status`, `release_date`, `imdb_rating`, `imdb_series_rating`, `ep_total`, `cover_image_file` |
| `CARTOON_MOVIE_FIELDS_TO_FILL` | `airing_status`, `release_date`, `imdb_rating`, `cover_image_file` |
| `MANGA_FIELDS_TO_FILL` | `serialization_status`, `release_date`, `end_date`, `mal_rating`, `mal_rank`, `cover_image_file` |
| `BOOK_FIELDS_TO_FILL` | `serialization_status`, `release_date_jp`, `end_date`, `mal_rating`, `mal_rank`, `cover_image_file` |
| `BOOK_OPENLIBRARY_FIELDS_TO_FILL` | `release_date_jp`, `release_date_tw`, `cover_image_file` |
| `COMIC_FIELDS_TO_FILL` | `release_date`, `issue_total`, `cover_image_file` |
| `COMIC_LINK_FIELDS_TO_FILL` | `("credit", "author")`, `("credit", "illustrator")`, `("credit", "publisher")` |

`MONTH_MAP` (`JAN` -> `01` ... `DEC` -> `12`) is also in `utils.py` but is
unused (business-rules.md section 17).

**Release-date column priority** (`RELEASE_PRIORITY`, `app/utils/release_date.py`;
first column with a value represents the entry):

| Media type | Columns, in order |
|---|---|
| `anime` | `release_date_jp`, `release_date_tw` |
| `anime-movie` | `release_date_jp`, `release_date_tw` |
| `movie` | `release_date_tw`, `release_date_usa` |
| all others | `release_date` |

**Size thresholds** (`SIZE_THRESHOLDS` / `SIZE_MEASURE`, `plan_next_kinds.py`;
upper bound inclusive, `None` = everything above):

| Media type | Measure | Bands |
|---|---|---|
| `anime` | `sum_ep_total` | 12 -> `12ep`, 24 -> `24ep`, None -> `30ep_plus` |
| `tv-show`, `cartoon` | `count` | 1 -> `1season`, 2 -> `2season`, None -> `3season_plus` |
| `movie` | `count` | 1 -> `standalone`, 3 -> `2_3movies`, None -> `4movies_plus` |
| `comic` | `sum_issue_total` | 3 -> `1_3`, 10 -> `4_10`, None -> `11_plus` |

**Weekdays.** `WEEKDAYS` above (Monday-first) is the dropdown list;
`frontend/src/config/weekdays.js` also exports `SCHEDULE_DAYS` (Sunday-first,
so the index matches `Date.prototype.getDay()`) for the dashboard schedule.

**Expectation sort weight.** `EXPECTATION_WEIGHT = { Highest: 0, High: 1, Medium: 2, Low: 3 }`
exists only in the frontend: in `frontend/src/lib/groupSort.js` (unknown
-> 4), which the collection, franchise and series libraries sort through, and
again in the Plan page sort described in
[systems/plan-next.md](systems/plan-next.md) and the two seasonal pages
(`SeasonalDetail.jsx`, `SeasonalOverall.jsx`), each unknown -> 99. There is no Python equivalent.

**External API rate limits** (sliding-window limiters in
`app/services/integrations/`; details in [external-sources/README.md](external-sources/README.md)):

| Service | Limiter | Limit |
|---|---|---|
| Tenrai (MAL) | `TenraiRateLimiter.DEFAULT_LIMITS = ((4, 1), (120, 60))` | 4 requests / 1 s **and** 120 requests / 60 s |
| TMDB | `TMDbRateLimiter(max_requests=40, time_window=10)` | 40 / 10 s |
| OMDb | no limiter: `OMDB_DAILY_LIMIT = 1000` in `omdb.py`, counted per Taipei day in the database (`external_api_usage`, `api_usage.claim_request`) - see [external-sources/tmdb-omdb.md](external-sources/tmdb-omdb.md#omdbs-daily-quota) | 1000 / day |
| Comic Vine | `ComicVineRateLimiter(max_requests=200, time_window=3600)` | 200 / hour |

**Pipeline pauses** (`app/services/pipelines/specs.py`): `MAL_PAUSE = 1` and
`COMICVINE_PAUSE = 1` seconds, used as `fill_sleep` / `replace_sleep` between
entries in bulk Fill and Replace for the Tenrai-backed types (anime,
anime-movie, manga, book) and comic.

---

## Frontend copies of backend vocabulary

| Frontend file | What it copies | Kept in sync how |
|---|---|---|
| `frontend/src/config/fieldOptions.js` | every `/api/constants` list (`WATCHING_STATUSES`, `FRANCHISE_TYPES`, `PERSON_ROLES`, `MEDIA_TYPES`, ...) plus `CONSTANTS_FALLBACK` | a pre-fetch **fallback only**. `frontend/src/config/useConstants.js` fetches `/api/constants` once and `applyConstants()` overwrites each array's contents in place, so every Add/Modify `<select>` shows API values after the first paint. `App.jsx` calls the hook at the root to force that re-render. |
| `frontend/src/config/weekdays.js` | `WEEKDAYS` | same in-place overwrite via `day_of_week` |
| `frontend/src/config/planNextGroups.js` | `SIZE_GROUPS`, `ALLOWED_SCOPES`, `KINDS`, `PLATFORM_GROUPS` and `PLATFORM_GROUP_MEDIA_TYPES` (as `PLATFORM_GROUP_TYPES`) from `plan_next_kinds.py` | **hand-maintained**; `GET /api/plan-next/kinds` is not called. `planNext.test.js` guards `ALLOWED_SCOPES`, `KINDS`, the five types' `SIZE_GROUPS` keys and `PLATFORM_GROUP_TYPES` against drift. It also adds three frontend-only groupings: manga by `serialization_status` (`完結`, `連載中`, `腰斬`, `停更`, ungrouped label `其他`), book by `type` (`網路小說` first, then `輕小說`, `小說`, `短篇集`, `指南/設定集`, `其他`; an empty type falls into `其他`), and anime's `movie` "Movie" and `other` "Other" by the media entry's own airing type and episode total, after its size buckets (`planNextGroups(mediaType)` returns a tab's whole list). |
| `frontend/src/utils/planNext.js` | `COMIC_BANDS` (a copy of the comic `SIZE_THRESHOLDS`) and `animeBand` (the anime bands) | hand-maintained |
| `frontend/src/config/statusGroups.js` | `COMPLETED_STATUSES`; `WATCHING_STATUS_GROUP` / `READING_STATUS_GROUP` filter buckets (`Might Watch`/`Might Read`/`Might Play`, `Planned`, `Watching`/`Reading`/`Playing`, `Stopped` - Paused and Temp Dropped -, `Completed`, `Dropped`); `STATUS_PICKER_GROUP` / `groupStatusOptions()` picker groups (`Not Released`, `On-Going`, `Done`) | hand-maintained; both groupings exist only in the frontend. The picker groups are a **display aid only** - `components/ui/StatusOptions.jsx` renders them as `<optgroup>`s in every Add/Modify and detail-page status `<select>`, and nothing filters, sorts or counts by them. A status the map does not know still renders, ungrouped, at the end of the list. |
| `frontend/src/components/tracker/OrderEditor.jsx` | `ITEM_IMPORTANCE` | hand-maintained mirror |
| `frontend/src/config/fixedChoices.json` | the fixed-choice registry (`FIXED_CHOICES`), written by `python -m app.services.domain.fixed_choices` | read by `OffListOption` to know which fields are fixed choices; pinned to the Python registry by `tests/unit/test_fixed_choices.py` and to every form's select by `fixedChoices.test.js`, so a list changed on one side alone fails a test |
| `fieldOptions.js` extras | `PROGRESS_DISPLAY_OPTIONS` - two entries, `""` (label "— Default (VOL JP/KR) —") and `vol_tw` (label "VOL TW (Taiwan Volumes)"): `book.type` drives structure, so the only genuine choice left is JP/KR volumes vs TW volumes. A book holding any other stored value (`ch`, `vol_original`, `arc_ch`) has it appended back by `withLegacyProgressDisplay()` as a selectable "(legacy)" entry rather than silently reverting to the default. Also `RELEASE_SEASONS` (`WIN`, `SPR`, `SUM`, `FAL`), `RELEASE_MONTHS`, `SEASON_NUMS` (1-10), `PART_NUMS` (1-7), `TRISTATE` (`"true"`, `"false"`) | frontend-only vocabularies with no backend list |

Relation kinds and note sections are **not** copied: the frontend fetches
`/api/media-relation/kinds` and the note registry over HTTP.

---

## Known discrepancies

Carried over on purpose; do not "fix" one side without reconciling both.

- **Franchise type.** `FRANCHISE_TYPES` (served, shown in the dropdown) has
  `Anime Movie`, which the `FranchiseType` Enum does not. Every Enum value is
  in `FRANCHISE_TYPES`, so a franchise auto-creation stamps is always one the
  dropdown offers. Anime franchises are `Anime` and manga franchises
  `Manga`; there is no `ACG` franchise type, and Pull splits one restored from
  an old sheet into `Anime` and/or `Manga` by what the franchise holds
  (business-rules.md, "Franchise"). The AniManga group - `Anime` and
  `Manga` counted as one by the statistics and the favourite AniManga
  franchises grid - is frontend-only: `ANIMANGA_FRANCHISE_TYPES` in
  `frontend/src/config/fieldOptions.js`, not served.
- **Anime airing type.** `AnimeAiringType` Enum lacks the trailing `Other`
  that `ANIME_AIRING_TYPES` (served) carries.
- **Cartoon airing type.** The dropdown offers `TV`, `Movie`, `Special`,
  but Fill only fetches `TV` and `Movie` (business-rules.md section 17).
- **`MUSIC_STATUSES` and `MUSIC_TYPE_STATUSES`** are defined once in
  `constants.py` (the registry imports them) and once more each in
  `frontend/src/config/fieldOptions.js`, as the pre-fetch fallback
  `/api/constants` overwrites on load.
- **Option categories are free text.** `SystemOptionCreate.category` accepts
  any string and the Options page lists whatever the table holds, so a typo
  creates a category rather than being rejected. `OPTION_CATEGORIES` is what
  the dropdowns read, not what the page shows.
- **`EXPECTATION_WEIGHT`** is defined three times in the frontend with two
  different unknown-value fallbacks (4 vs 99).
