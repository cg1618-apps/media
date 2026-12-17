# Tier 2: system options

Last verified: 2026-12-16

An open vocabulary: values only humans read. Tables `system_option`,
`system_option_scope`, `system_option_usage`, `system_option_alias` and
`system_option_alias_type` are described in
[data-model/vocabulary.md](../data-model/vocabulary.md#vocabulary-and-configuration); models are in
`app/models/system.py`; the router is `app/routers/options.py`.

**Categories.** The category string is free text on the API
(`SystemOptionCreate.category: str`), but the ones anything reads are the
ones in `OPTION_CATEGORIES`:

| Category | Offered in (scopes) | Read by |
|---|---|---|
| `Genre Main` | per value, among the eight mainstream types (anime, anime-movie, movie, tv-show, cartoon, manga, book, comic) | tag field `genre_main`. One vocabulary for all eight: a value with no scope rows is offered on every type, and one scoped to several (`奇幻` on anime and manga, say) is offered on exactly those. Game is not among them - its genres are `Game Genre`. An alias category: MAL's genres and themes (anime, anime movie, manga, book) and TMDB's genres (movie, TV show, cartoon) land here once reviewed ([systems/aliases.md](../systems/aliases.md)) |
| `Genre Sub` | per value, among the eight mainstream types | tag field `genre_sub`; shared across the eight the same way as `Genre Main`. An alias category, like `Genre Main` |
| `Label` | per value, among the eight mainstream types and game | tag field `label` (標籤: viewing-experience tags such as 會跳OP). An alias category, like `Genre Main` |
| `Platform` | varies per value | tag fields `original_source` (tv-show, cartoon, movie, h-comic) and `exclusive_source` (anime, anime-movie), **and** `media_source` `kind='access', bucket='main'` rows on every media type. Serves two different questions, split by the `usage` axis below |
| `Reference Source` | varies per value | `media_source` `kind='reference', bucket='main'` rows only — no `TagField`, in `FILTER_ONLY_CATEGORIES`. `SteamDB`, `HowLongToBeat` and `Metacritic` serve games, and `Official site` carries a `game` scope; every `game`-scoped value and `Twitter` also carry `h-game` (below); `Wikipedia` and `Fandom wiki` are unscoped and so reach games too |
| `Guide Source` | `game`, `h-game` | the names a game's and an h-game's **Guides and Notes** and **Restricted Guides and Notes** rows (`media_source` `kind='guide'`) suggest while typing (`GUIDE_CATEGORY`, `app/utils/source_fields.py`). Ships empty. A common option: suggestions only - a guide's name is free text, and one not in the list is stored as typed, never added to it |
| `Serialization Platform` | manga, book | tag field `serialization_platform`. Also the vocabulary of a manga's and a book's **Main Sources** - their `main` access `media_source` rows (`category_for_kind` in `app/utils/source_fields.py`, `SERIALIZATION_ACCESS_TYPES`): the picker offers every value, whatever it is scoped to, and no `Platform` value |
| `Comic Imprint` | comic | tag field `comic_imprint` |
| `Comic Continuity` | comic | tag field `comic_continuity` |
| `Comic Era` | comic | tag field `comic_era` |
| `Comic Event` | comic | tag field `comic_event` |
| `Game Genre` | game | tag field `game_genre`; 23 Chinese values seeded (`game_vocabulary.py`), each with an IGDB alias. Serves game alone - no value carries an `h-game` scope |
| `Game Theme` | game | tag field `game_theme`; 20 seeded values, each with an IGDB alias. Serves game alone, as `Game Genre` |
| `Game Mode` | game | tag field `game_mode`; 5 seeded values, each with an IGDB alias |
| `Combat Mode` | game | tag field `combat_mode`; `PvE` and `PvP`, seeded **without** aliases - it is not an IGDB field |
| `Exclusive Platform` | game | tag field `exclusive_platform`, a game's Exclusive Source: `PC`, `PlayStation`, `Xbox`, `Nintendo`, `Mobile`, the main-platform order of `Game Platform` without `Browser` (`EXCLUSIVE_PLATFORMS`, seeded by `seed_exclusive_platforms`). The Game form's single choice offers them in that order. Single-valued - the form offers one or none. Not anime's `exclusive_source`, which draws from Platform and must match a main access row |
| `Game Platform` | game | tag field `game_platform`; six **main platforms** (families) - `PC`, `PlayStation`, `Xbox`, `Nintendo`, `Mobile`, `Browser` - offered first, then every **specific platform** (console) under its short name (`PS5`, `Switch`, …), grouped by family in the same order; the list is under [Game Platform: families and consoles](game-platforms.md#game-platform-families-and-consoles). A console brings its family on every write, and a game stores its main platforms first. Brand names, so English rather than Chinese |
| `H Game Genre` | h-game | tag field `h_game_genre`; gated, so hidden whole from a session that cannot see h-game. Hand-entered and alias-free: no source fills it, and a value typed into the H-Game form creates itself. Nothing seeds it |
| `H Game Theme` | h-game | tag field `h_game_theme`; as `H Game Genre` |
| `H Genre Plot` | h-comic, h-game, hentai | tag field `h_genre_plot`; admin-managed, ships empty |
| `H Genre Appearance` | h-comic, h-game, hentai | tag field `h_genre_appearance`; admin-managed, ships empty |
| `H Genre Relation` | h-comic, h-game, hentai | tag field `h_genre_relation`; admin-managed, ships empty |
| `Character Appearance` | unscoped (every character) | character tag field `appearance`; admin-managed, ships empty, and a value typed into the character form creates itself |
| `Character Trait` | unscoped (every character) | character tag field `trait`; admin-managed, ships empty, and a value typed into the character form creates itself |
| `H-Comic Highlight Label` | unscoped; gated with h-comic as a category (`NOTE_TAG_CATEGORIES`) | the tags of an `h_comic_highlights` row's Label (`fields.label`, several per row); a label typed that it does not hold is created by the note's save; the picker reads it most-used first (`GET /api/notes/tag-values`) |
| `Song Type` | anime (`COMMON_OPTION_SCOPES`) | suggestions for the Song Type (`note.kind`) of an `op` or `ed` row; `normal`, `different version`, `all inclusive version` seeded. Suggestions only - a value not in the list is stored as typed |
| `Easter Egg Group` | the 彩蛋 owners (`COMMON_OPTION_SCOPES`) | suggestions for a 彩蛋 Easter Eggs row's Group (`easter_eggs`, `note.kind`); ships empty. Suggestions only - a group not in the list is stored as typed |
| `Song Source` | anime (`COMMON_OPTION_SCOPES`) | suggestions for a song link's title (`text` of a titled link on `op`, `ed`, `insert_songs`, `ost`); `YouTube`, `YouTube Music`, `Spotify`, `Apple Music`, `Bilibili` seeded. Suggestions only, like `Song Type` |
| `Character Group` | seeded values unscoped, a new value `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 角色 Characters row's group (`characters_guide`, `note.kind`); `商人`, `重要NPC`, `主角`, `同伴`, `可攻略`, `反派` seeded. Suggestions only |
| `Collectible Type` | seeded values unscoped, a new value `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 收集物 Collectibles row's type (`collectibles`, `note.kind`); `重要物品` seeded. Suggestions only |
| `Item Type` | seeded values unscoped, a new value `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 道具 Items row's type (`items`, `note.kind`); `重要道具`, `任務道具` seeded. Suggestions only |
| `Weapon & Gear Type` | seeded values unscoped, a new value `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 武器&裝備 Weapons & Gear row's type (`weapons_and_gear`, `note.kind`); ships empty. Suggestions only |
| `Enemy Tier` | seeded values unscoped, a new value `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 敵人 Enemies row's tier (`enemies`, `note.kind`); ships empty. Suggestions only |
| `Side Quest Type` | seeded values unscoped, a new value `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 支線任務 Side Quests row's type (`side_quests`, `note.kind`); `大支線` and `小支線` seeded. Suggestions only |
| `Geography Group` | seeded values unscoped, a new value `game`, `h-game` (`COMMON_OPTION_SCOPES`; read by game and h-game notes) | suggestions for a 地理 Geography row's group (`geography`, `note.kind`); ships empty. Suggestions only |
| `Needs Work Note` | unscoped (read by the 待補充 note field) | the common notes a 待補充 Needs Work mark is given (`NEEDS_WORK_NOTE_CATEGORY`, `app/utils/credit_roles.py`): one-click picks beside the note field on Add, Modify, the detail page badge and the Needs Work page, and the field's only suggestions - the notes other marks carry are not offered; ships empty. A common option: suggestions only - the note is free text and a value not in the list is stored as typed, never added to it |
| `Country` | unscoped (read by the studio Countries field and the publisher Country field) | the common countries of a studio and of a publisher (`COUNTRY_CATEGORY`, `app/utils/credit_roles.py`): the typing suggestions of the Countries field on the studio Add and Modify tabs and of the single Country field on the publisher Add and Modify tabs, with no chip picks. A common option: suggestions only - a country not in the list is stored as typed, never added to it |

**h-comic has Platform values of its own**, scoped to `h-comic` alone and
split by usage. The regional storefronts an
h-comic is read on - `DLsite TW`, `DLsite JP`, `Toptoon TW`, `Toptoon KR`,
`Toomics TW`, `Toomics KR`, `Lezhin TW`, `Lezhin KR` - carry `watch`, so they
are its Main Sources. The publishers a KR work is officially serialised by -
`DLsite`, `Toptoon`, `Toomics`, `Lezhin` - carry `origin`, so they are its
Official Source. `Prime Video` carries explicit scopes for the
five watched types (anime, anime-movie, movie, tv-show, cartoon) rather than
none: a value with no scope rows is offered on **every** type, which would
put a streaming service in the Main Sources picker of every read and gated
type.
`Official site` and `Twitter` are scoped to `h-comic` too.

**hentai is offered what anime is, plus DLsite**.
Every `Platform` value scoped to `anime` carries a `hentai` scope as well, and
so do `DLsite TW` and `DLsite JP` (still `watch`-only, so Main Sources and not
an origin picker). `Official site` and `Twitter` are scoped to `hentai`, the
two links Tenrai writes for it. A value carrying no scope rows is left alone,
since it already reaches every type. The scope is copied once, not derived: a
`Platform` value later given an `anime` scope needs its `hentai` scope added on
the Options page too.

**h-game is offered the reference sources game is, plus Twitter**. Every `Reference Source` value scoped to `game` - `SteamDB`,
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
full table is in [Admin Pages](../frontend/admin-pages/add.md#add-addjsx)), not in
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
group for games. `seed_game_vocabulary` lives in code rather than in a
revision because the test fixtures call it too: the suite builds its schema
with `create_all` and never runs Alembic, so a seed buried in a revision could
not be tested at all. It is idempotent on every row.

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
[data-model/vocabulary.md](../data-model/vocabulary.md#system_option_usage). Round-tripped through the
`System Option Usage` tab — see [google-sheets.md](../external-sources/google-sheets.md) — so a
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
[systems/aliases.md](../systems/aliases.md). What belongs to the vocabulary:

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
[2026-12-03-alias-source-all.md](../notes/decisions/2026-12-03-alias-source-all.md).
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
recorded; every later value arrives as pending once Fill has recorded it. The
IGDB aliases `game_vocabulary.py` seeds cover every type, as every alias with
no type rows does.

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
