# Note sections (`app/utils/note_sections.py`)

Last verified: 2026-12-30

The registry of what a `note` row may be. Full behaviour is in
[systems/notes.md](../systems/notes.md); this lists only the vocabularies.

**Shapes**: `text`, `text_links`, `episode_text`,
`name_links`, `name_entries`, `music_track`, `music_status`,
`structured` (the eight
`STORED_SHAPES`) plus `external` (quotes and memes, which live in their own
tables). A `structured` section declares its own ordered
field spec and one component renders it. `name_entries` is owned by no
section today: a title plus one ordered `entries` array whose items are each a
line of text or a labelled link, which neither `name_links` (URLs only) nor
`text_links` (no title) can hold. What each shape holds:
[systems/notes/structure.md](../systems/notes/structure.md).

**Groups** (`NOTE_GROUPS`, the collapsible cards):

| Key | Label |
|---|---|
| `intro_group` | 介紹 Introduction (game and h-game only: 介紹, 新手, 玩法系統; above 評論) |
| `reviews` | 評論&細節 Reviews & Details (for an h-comic or a hentai, only 大眾評價 and 我的評價) |
| `analysis_group` | 解析/解惑/討論 Analysis/Discussion (a game and an h-game read `analysis` in `reviews` instead) |
| `guides` | 攻略 Guides |
| `builds` | 養成&流派 Builds & Growth |
| `items_group` | 物品 Items |
| `gear` | 裝備&武器 Gear & Weapons |
| `unique_systems` | 專屬系統 Unique Systems (game only; [the game's own sections](../systems/notes/custom-sections.md)) |
| `compendium` | 圖鑑&名詞 Compendium & Terms (characters, enemies, terms; for an h-game also geography) |
| `story_list` | 劇情列表&任務 Story & Quests (the four story strands, 支線任務 Side Quests, 結局 Endings; game and h-game alike) |
| `worldbuilding` | 世界觀 Worldbuilding (game only; holds 地理 Geography above 時間線) |
| `ng_plus` | NG 多周目 |
| `todo` | 待辦 Todo (rendered inside the game page's Progress slip) |
| `music` | 音樂 Music |
| `tools` | 資源&工具 Resources & Tools (mods and tools, guide resources, then the site-wide Resources) |
| `quotes_memes` | 名言&梗 Quotes and Memes |

**Sections** (`NOTE_SECTIONS`, in display order). "All" means every media
type plus `series`, `franchise`, `collection` - and, on `remark`,
`personal_notes` and `resources`, the five entities (`studio`, `publisher`,
`person`, `character`, `identity`) too; "Entries" means the twelve
media types only; "but H" leaves out h-comic, hentai and h-game. "game,
h-game" is `GAME_OWNERS`, and h-game reads those under game's labels,
placeholders and groups; a section marked "game" alone is one an h-game leaves
out. What the three gated types keep is in
[systems/notes/highlights-and-guides.md](../systems/notes/highlights-and-guides.md#the-gated-types-notes).
The section keys by owner: [entry-types/note-sections.md](../entry-types/note-sections.md).

The last column of the six item and gear sections (`items`,
`materials`, `collectibles`, `equipment`, `weapons`, `accessories`) is the same but for the category that suggests the
type: type, name, variant, description, links, collect status (default `not
collected`; personal), total, collected amount (personal), NG reset (`yes` /
`no`, default `no`); groupable by type. `materials` has no NG reset, and
`equipment`, `weapons` and `accessories` add 套裝 Set.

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
| `gameplay_systems` | structured | 玩法系統 Gameplay Systems | game, h-game | intro_group | type (suggested from `Gameplay System Type`), name (CN), alt name, description; groupable by type |
| `controls` | structured | 操作 Controls | game, h-game | guides | Fields: type (`kind`, free text), control (`title`), description (`content`); no links; groupable by type |
| `guide_notes` | text | 攻略筆記 Guide Notes | game, h-game | guides | no links |
| `trivia` | structured | 小知識&技巧 Trivia & Tips | game | guides | title (`title`), description (`content`), titled links; any one makes a row |
| `stats_and_points` | structured | 屬性&配點 Stats & Points | game, h-game | builds | name, min/rec/soft-cap, my value (quick-edit; personal), description |
| `classes` | structured | 職業 Classes | game, h-game | builds | type, name, 定位 role, 解鎖條件 unlock, 核心屬性 key stats, description; no links; groupable by type |
| `talents` | structured | 天賦 Talents | game, h-game | builds | group (free text, a path: `A > B`), name (required), remark; no links; nestable; groupable by group, and groups nest |
| `skills` | structured | 技能 Skills | game, h-game | builds | type, name, description, links; groupable by type |
| `builds_and_styles` | structured | 配裝&流派 Builds & Styles | game, h-game | builds | style (free text), name, stats and six lists of type, name, remark (armor, accessories, weapons, consumables, 天賦, skills), description, links; groupable by style |
| `team_composition` | structured | 隊伍組成 Team Composition | game, h-game | builds | name, members list (name, 定位, build, notes), description, links |
| `items` | structured | 道具 Items | game, h-game | items_group | type (suggested from `Item Type`); the gear fields above |
| `consumables` | structured | 消耗品 Consumables | game, h-game | items_group | group (suggested from `Consumable Group`), name, description, links, NG reset (`yes` / `no`, default `no`); always grouped by group |
| `materials` | structured | 素材 Materials | game, h-game | items_group | type (suggested from `Material Type`); the gear fields above but NG reset |
| `collectibles` | structured | 收集物 Collectibles | game, h-game | items_group | type (suggested from `Collectible Type`); the gear fields above |
| `equipment` | structured | 裝備 Gear | game, h-game | gear | type (suggested from `Gear Type`); 套裝 Set (free text, optional), after variant; the gear fields above; groupable by 套裝 Set instead of type |
| `weapons` | structured | 武器 Weapons | game, h-game | gear | type (suggested from `Weapon Type`); 套裝 Set (free text, optional), after variant; the gear fields above; groupable by 套裝 Set instead of type |
| `accessories` | structured | 飾品 Accessories | game, h-game | gear | type (suggested from `Accessory Type`); 套裝 Set (free text, optional), after variant; the gear fields above; groupable by 套裝 Set instead of type |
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
| `ng_goals` | text_links | 下周目目標 NG+ Goals | game, h-game | ng_plus | personal scope |
| `todo_now` | text_links | 現在進行 Doing now | game, h-game | todo | personal scope; quick move |
| `todo_next` | text_links | 接下來 To do next | game, h-game | todo | personal scope; quick move |
| `todo_later` | text_links | 未來 To do in the future | game, h-game | todo | personal scope; quick move |
| `todo_maybe` | text_links | 可能 Might do | game, h-game | todo | personal scope; quick move |
| `saves` | structured | 存檔 Saves | game, h-game | todo | personal scope; number, name, checkpoint (`regular` / `main`, default `regular`), note, based on slot, at node (an item of the game's choice graph, [systems/game-choices.md](../systems/game-choices.md)) |
| `music_status` | music_status | 音樂狀態 Music Status | anime | music (hidden) | kinds `MUSIC_TYPE_KEYS` (`op`, `ed`, `insert_songs`, `ost`), one row each; statuses `MUSIC_TYPE_STATUSES` (personal, behind the `music_status` feature), default `Not Done` |
| `op` | music_track | OP | anime | music | Song Type free text from category `Song Type`, default `normal`; statuses `MUSIC_STATUSES` (personal, behind the `music_status` feature); link text from category `Song Source` |
| `ed` | music_track | ED | anime | music | same as `op` |
| `insert_songs` | music_track | 插入曲 Insert Song | anime | music | statuses `MUSIC_STATUSES` (personal, behind the `music_status` feature); no Song Type; link text from `Song Source` |
| `ost` | music_track | OST | anime | music | same as `insert_songs` |
| `op_ed_changes` | episode_text | OP/ED 變動 | anime, tv-show, cartoon | music | kinds `OP_ED_KINDS`; `takes_links` (URL-string links) |
| `extended_episodes` | episode_text | 加長 | anime, tv-show, cartoon | | |
| `adaptation` | text_links | 改編 Adaptation | anime, anime-movie, tv-show, cartoon, book, series, franchise | | description required on anime, anime-movie, book |
| `mods_and_tools` | structured | 模組&工具 Mods & Tools | game, h-game | tools | type `Mod`/`Tool`, name, developer, description, status (personal, behind the `mod_status` feature); groupable by type |
| `guide_resources` | structured | 攻略資源 Guide Resources | game, h-game | tools | group (suggested from `Guide Resource Group`), name, description, links; always grouped by group |
| `resources` | name_links | 資源 Resources | All | standalone; **tools** for game and h-game | optional free-text Group in `kind` (`kind_is_group`), suggested from `Resource Group` and the owner's own groups; last in the 資源&工具 card on a game |
| `questions` | episode_text | 問題 Questions | All but h-comic, hentai | standalone | description required everywhere |
| `quotes` | external | 名言 Quotes | Entries but H | quotes_memes | |
| `memes` | external | 梗/迷因 Memes | All but H | quotes_memes | |

Kind vocabularies:

| Constant | Values |
|---|---|
| `OP_ED_KINDS` | `變化OP`, `變化ED`, `無OP`, `無ED`, `特殊OP`, `特殊ED` |
| `MUSIC_TYPE_KEYS` | `op`, `ed`, `insert_songs`, `ost` — the kinds of `music_status` |
| `HIGHLIGHT_KINDS` | `神回`, `神片段`, `神篇章` |

The music group's two status vocabularies are `MUSIC_STATUSES` and
`MUSIC_TYPE_STATUSES` in [constants.md](constants.md#apputilsconstantspy),
imported by the registry. An OP or ED's Song Type is free text, suggested from
the [`Song Type`](system-options.md#common-options) option category.

**`guide_resources` is not `resources`, and neither replaces the other.** The
site-wide `resources` section (`name_links`, all owners, standalone) holds
plain bookmarks and games inherit it - in the 資源&工具 card, after
`guide_resources`, rather than as a card of its own; `guide_resources`
(`structured`, game and h-game only) holds a pointer to somebody else's
walkthrough with notes attached. Two keys and two labels, because two
subsections called "Resources" in one card would be unreadable.

**The 攻略 sections are separate sections across five cards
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
([systems/notes.md](../systems/notes.md#rules)).

The API rejects a kind the section does not list.
