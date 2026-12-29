# Tier 2: system options

Last verified: 2026-12-29

An open vocabulary: values only humans read. The tables are in
[data-model/vocabulary.md](../data-model/vocabulary.md#vocabulary-and-configuration);
models are in `app/models/system.py`; the router is `app/routers/options.py`.
Scopes, usage, aliases, seeding and writes:
[option rules](option-rules.md).

The category string is free text on the API (`SystemOptionCreate.category:
str`), but the ones anything reads are the ones in `OPTION_CATEGORIES`, below.

## Tag categories of the ungated types

"The eight" are anime, anime-movie, movie, tv-show, cartoon, manga, book and
comic.

| Category | Offered in (scopes) | Read by |
|---|---|---|
| `Genre Main` | per value, among the eight | tag field `genre_main` |
| `Genre Sub` | per value, among the eight | tag field `genre_sub` |
| `Label` | per value, among the eight and game | tag field `label` (標籤: viewing-experience tags such as 會跳OP) |
| `Serialization Platform` | manga, book | tag field `serialization_platform`, and a manga's and a book's [Main Sources](#platform-and-the-source-categories) |
| `Comic Imprint` | comic | tag field `comic_imprint` |
| `Comic Continuity` | comic | tag field `comic_continuity` |
| `Comic Era` | comic | tag field `comic_era` |
| `Comic Event` | comic | tag field `comic_event` |
| `Game Genre` | game | tag field `game_genre`; 23 Chinese values seeded |
| `Game Theme` | game | tag field `game_theme`; 20 seeded |
| `Game Mode` | game | tag field `game_mode`; 5 seeded |
| `Combat Mode` | game | tag field `combat_mode`; `PvE` and `PvP` seeded |
| `Exclusive Platform` | game | tag field `exclusive_platform`, a game's Exclusive Source: `PC`, `PlayStation`, `Xbox`, `Nintendo`, `Mobile` |
| `Game Platform` | game | tag field `game_platform`; six main platforms, then every console |

- **`Genre Main`, `Genre Sub` and `Label` are one vocabulary each** for every
  type they serve: a value with no scope rows is offered on every type, and
  one scoped to several (`奇幻` on anime and manga, say) on exactly those. They
  take aliases: MAL's genres and themes (anime, anime movie, manga, book) and
  TMDB's genres (movie, TV show, cartoon) land here once reviewed
  ([systems/aliases.md](../systems/aliases.md)). Game is not among the genre
  types - its genres are `Game Genre`.
- **The game categories serve game alone**: no value of `Game Genre` or
  `Game Theme` carries an `h-game` scope. Each seeded genre, theme, mode and
  platform has an IGDB alias. `Combat Mode` has **none**: PvE / PvP is a
  hand-made classification IGDB does not model.
- **`Exclusive Platform`** is the main-platform order of `Game Platform`
  without `Browser` (`EXCLUSIVE_PLATFORMS`, seeded by
  `seed_exclusive_platforms`), and the Game form offers them in that order.
  Single-valued - the form offers one or none. It is not anime's
  `exclusive_source`, which draws from `Platform` and brings its main access
  row with it.
- **`Game Platform`** offers the six families first - `PC`, `PlayStation`,
  `Xbox`, `Nintendo`, `Mobile`, `Browser` - then every console under its short
  name (`PS5`, `Switch`, …), grouped by family in the same order. Brand names,
  so English rather than Chinese. The list, and how a console brings its
  family: [families and consoles](game-platforms.md#game-platform-families-and-consoles).

## Gated and character tag categories

None of these is seeded.

| Category | Offered in (scopes) | Read by |
|---|---|---|
| `H Game Genre` | h-game | tag field `h_game_genre` |
| `H Game Theme` | h-game | tag field `h_game_theme` |
| `H Genre Plot` | h-comic, h-game, hentai | tag field `h_genre_plot` |
| `H Genre Appearance` | h-comic, h-game, hentai | tag field `h_genre_appearance` |
| `H Genre Relation` | h-comic, h-game, hentai | tag field `h_genre_relation` |
| `H-Comic Highlight Label` | unscoped; gated with h-comic as a category (`NOTE_TAG_CATEGORIES`) | the tags of an `h_comic_highlights` row's Label (`fields.label`, several per row); the picker reads it most-used first (`GET /api/notes/tag-values`) |
| `Character Appearance` | unscoped (every character) | character tag field `appearance` |
| `Character Trait` | unscoped (every character) | character tag field `trait` |

A value typed into the form that the category does not hold is created by the
save. The two H Game categories are hidden whole from a session that cannot see
h-game, hand-entered and alias-free: no source fills them
([why](credits-and-tags.md#gated-and-ungated-vocabularies)).

## Platform and the source categories

| Category | Offered in (scopes) | Read by |
|---|---|---|
| `Platform` | varies per value | tag fields `original_source` (tv-show, cartoon, movie, h-comic) and `exclusive_source` (anime, anime-movie), **and** `media_source` `kind='access', bucket='main'` rows |
| `Reference Source` | varies per value | `media_source` `kind='reference', bucket='main'` rows only - no `TagField`, in `FILTER_ONLY_CATEGORIES` |
| `Guide Source` | `game`, `h-game` | the names **Guides and Notes** and **Restricted Guides and Notes** rows (`media_source` `kind='guide'`) suggest while typing (`GUIDE_CATEGORY`, `app/utils/source_fields.py`). Ships empty; a [common option](#common-options) |

- **`Platform`** serves two different questions, split by the
  [`usage` axis](option-rules.md#usage).
- **A manga's and a book's Main Sources do not read `Platform`.** Their `main`
  access rows read `Serialization Platform` (`category_for_kind` in
  `app/utils/source_fields.py`, `SERIALIZATION_ACCESS_TYPES`): the picker
  offers every value of it, whatever it is scoped to, and no `Platform` value.
- **`Prime Video` carries explicit scopes** for the five watched types (anime,
  anime-movie, movie, tv-show, cartoon) rather than none: a value with no scope
  rows is offered on **every** type, which would put a streaming service in the
  Main Sources picker of every read and gated type.
- **`Reference Source`**: `SteamDB`, `HowLongToBeat` and `Metacritic` serve
  games, and `Official site` carries a `game` scope; `Wikipedia` and
  `Fandom wiki` are unscoped and so reach every type.
- **Games have no `Platform` values at all**: where a game can be *played* is
  the `game_platform` tag, and which copy was owned is `game_copy`, so a game
  has no `media_source` access row and the Sources editor hides that group.

### Values of the gated types

| Type | `Platform` values | `Reference Source` values |
|---|---|---|
| h-comic | `watch` (Main Sources, the storefronts it is read on): `DLsite TW`, `DLsite JP`, `Toptoon TW`, `Toptoon KR`, `Toomics TW`, `Toomics KR`, `Lezhin TW`, `Lezhin KR`. `origin` (Official Source, the publishers a KR work is officially serialised by): `DLsite`, `Toptoon`, `Toomics`, `Lezhin` | `Official site`, `Twitter` |
| hentai | every value scoped to `anime`, plus `DLsite TW` and `DLsite JP` (`watch` only, so Main Sources and not an origin picker) | `Official site`, `Twitter` - the two links Tenrai writes for it |
| h-game | none: like game, it has no access rows | every value scoped to `game` (`SteamDB`, `HowLongToBeat`, `Metacritic`, `Official site`), plus `Twitter` |

The h-comic `Platform` values are scoped to h-comic, apart from the two
`DLsite` storefronts hentai shares. Two rules hold for hentai's and h-game's
copied scopes:

- A value carrying no scope rows is left alone, since it already reaches every
  type (`Wikipedia` and `Fandom wiki` do).
- **The scope is copied once, not derived.** A `Platform` value later given an
  `anime` scope needs its `hentai` scope added on the Options page too, and a
  `Reference Source` value given a `game` scope its `h-game` one: `game` and
  `h-game` are different scopes.

### Restricted sources are not a vocabulary

A `restricted` `media_source` row is free text, so the names each type offers,
and which of them it prefills by default - `Gimy` on the watch types, `Anime1`
on anime, `BatCave` on comic, the book sites, `禁漫天堂` and the six KR names on
h-comic, `Hanime1` on hentai, and the rest - live in the frontend
(`lib/restrictedSources.js`; the full table is in
[Admin Pages](../frontend/admin-pages/add.md#add-addjsx)), not in
`system_option`. The server never checks them, and any other name is still
accepted. Which names a new entry is actually prefilled with is picked per type
on `/defaults` and stored with the form defaults.

## Common options

A common option is a **suggestion only**: the field it suggests for is free
text, and a value not in the list is stored as typed, never added to it. Which
scope a new value is given:
[Common option scopes](kinds.md#common-option-scopes).

| Category | Read on | Suggests | Seeded values |
|---|---|---|---|
| `Song Type` | anime | the Song Type (`note.kind`) of an `op` or `ed` row | `normal`, `different version`, `all inclusive version` |
| `Song Source` | anime | a song link's title (`text` of a titled link on `op`, `ed`, `insert_songs`, `ost`) | `YouTube`, `YouTube Music`, `Spotify`, `Apple Music`, `Bilibili` |
| `Easter Egg Group` | the 彩蛋 owners | a 彩蛋 Easter Eggs row's Group (`easter_eggs`, `note.kind`) | none |
| `Gameplay System Type` | game, h-game | a 玩法系統 Gameplay Systems row's type (`gameplay_systems`, `note.kind`) | none |
| `Character Group` | game, h-game | a 角色 Characters row's group (`characters_guide`, `note.kind`) | `商人`, `重要NPC`, `主角`, `同伴`, `可攻略`, `反派` |
| `Collectible Type` | game, h-game | a 收集物 Collectibles row's type (`collectibles`, `note.kind`) | `重要物品` |
| `Item Type` | game, h-game | a 道具 Items row's type (`items`, `note.kind`) | `重要道具`, `任務道具` |
| `Consumable Group` | game, h-game | a 消耗品 Consumables row's group (`consumables`, `note.kind`) | none |
| `Material Type` | game, h-game | a 素材 Materials row's type (`materials`, `note.kind`) | none |
| `Gear Type` | game, h-game | a 裝備 Gear row's type (`equipment`, `note.kind`) | none |
| `Weapon Type` | game, h-game | a 武器 Weapons row's type (`weapons`, `note.kind`) | none |
| `Accessory Type` | game, h-game | a 飾品 Accessories row's type (`accessories`, `note.kind`) | none |
| `Enemy Tier` | game, h-game | a 敵人 Enemies row's tier (`enemies`, `note.kind`) | none |
| `Side Quest Type` | game, h-game | a 支線任務 Side Quests row's type (`side_quests`, `note.kind`) | `大支線`, `小支線` |
| `Geography Group` | game, h-game | a 地理 Geography row's group (`geography`, `note.kind`) | none |
| `Guide Resource Group` | game, h-game | a 攻略資源 Guide Resources row's group (`guide_resources`, `note.kind`) | none |
| `Resource Group` | every owner type, entities included | a 資源 Resources row's Group (`resources`, `note.kind`), beside the owner's own groups | none |
| `Guide Source` | game, h-game | a guide row's name ([above](#platform-and-the-source-categories)) | none |
| `Needs Work Note` | the 待補充 note field | a 待補充 Needs Work mark's note (`NEEDS_WORK_NOTE_CATEGORY`, `app/utils/credit_roles.py`) | none |
| `Country` | the studio Countries field and the publisher Country field | the country names (`COUNTRY_CATEGORY`, `app/utils/credit_roles.py`) | none |

- The seeded values of the game guide categories (`Character Group`,
  `Collectible Type`, `Item Type`, `Side Quest Type`) are unscoped.
- **`Needs Work Note`**'s values are one-click picks beside the note field on
  Add, Modify, the detail page badge and the Needs Work page, and the field's
  only suggestions: the notes other marks carry are not offered.
- **`Country`**'s values are typing suggestions on the studio and publisher Add
  and Modify tabs, with no chip picks.
