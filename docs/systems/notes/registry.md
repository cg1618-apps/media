# Notes: the section registry

Last verified: 2026-12-16

## Section registry

`NOTE_SECTIONS` in `app/utils/note_sections.py`, in display order. "All" = all fifteen owners (`ALL_OWNERS`); "Entries" = the twelve media types (`ENTRY_OWNERS`). Both derive from `media_resolver`, so a new media type joins them automatically. "All + entities" adds the five entities (`ENTITY_OWNERS`: studio, publisher, person, character, identity), which own those three sections and no other. "All but H" leaves out the three gated types (`H_OWNERS`); "All but h-comic, hentai" leaves out two of them — see "The gated types' notes" below the table.

| Key | Label | Shape | Group / standalone | Owners | Kinds (`kind`) | Statuses | Locator placeholder | Locator req. | Singleton | Content req. |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `remark` | 備註 Remark | text_links | flat | All + entities | — | — | — | no | no | no |
| `personal_notes` | 個人筆記 Personal Notes | text_links | flat | All + entities | — | — | — | no | no | no |
| `introduction` | 介紹 Introduction | text_links | reviews (first); **intro_group** (first) for game and h-game | All but h-comic, hentai | — | — | — | no | no | no |
| `advantages` | 優點 Advantages (mixed, kind choice) | text_links | reviews | All but h-comic, hentai | — | — | — | no | no | no |
| `disadvantages` | 缺點 Disadvantages (mixed, kind choice) | text_links | reviews | All but h-comic, hentai | — | — | — | no | no | no |
| `double_edged` | 優缺點 (mixed, kind choice) | text_links | reviews | All but h-comic, hentai | — | — | — | no | no | no |
| `public_reviews` | 大眾評價 Public Reviews | text_links | reviews | All | — | — | — | no | no | no |
| `personal_reviews` | 我的評價 Personal Reviews | text | reviews | All | — | — | — | no | no | no |
| `episode_comments` | 各集評論 Episode Comments (manga: 各話評論 Chapter Comments; game: 各章評論 Part Reviews) | episode_text | reviews | anime, tv-show, cartoon, manga, game | — | — | "Episode, e.g. ep 1" (manga: "Chapter, e.g. ch 1"; game: "Chapter / Part, e.g. Ch 3") | **yes** | no | **every owner it has** |
| `highlights` | 神回/神片段 Highlights | episode_text | flat | anime | 神回, 神片段, 神篇章 | — | "Episode(s), e.g. ep 6" | **yes** | no | no |
| `highlight_episodes` | 神回/神片段 (manga: 神回) | episode_text | flat | tv-show, cartoon, manga | tv-show & cartoon: 神回, 神片段, 神篇章; manga: none | — | "Episode(s), e.g. ep 3" (manga: "Chapter(s), e.g. ch 6") | **yes** | no | no |
| `highlight_passages` | 神片段 | text | flat | book | — | — | — | no | no | no |
| `highlight_moments` | 神場景 Highlights | episode_text | flat | game | — | — | "Chapter / Boss, e.g. Ch 3" | **yes** | no | no |
| `h_comic_highlights` | 亮點 Highlights | **structured** | flat | h-comic (**KR only**, `owner_where`) | — | — | *(on its `chapter` field)* | no | no | no |
| `h_game_highlights` | 亮點 Highlights | **structured** | flat | h-game | — | — | *(on its `route_scene` field)* | no | no | no |
| `analysis` | 解析/解惑/討論 Analysis/Discussion | text_links | analysis_group (**reviews** for game and h-game) | All but h-comic, hentai | — | — | — | no | no | no |
| `cinematography` | 分鏡/演出/巧思/細節 | text_links | analysis_group | anime, anime-movie, tv-show, cartoon, manga, series | — | — | "Episode(s), e.g. ep 3" | no | no | no |
| `craft` | 巧思 | text_links | analysis_group | book | — | — | — | no | no | no |
| `foreshadowing` | 伏筆/前後呼應 Foreshadowing | text_links | analysis_group | anime, anime-movie, tv-show, cartoon, manga, book, series, franchise | — | — | "Episode(s), e.g. ep 3" | no | no | no |
| `symmetry` | 對稱 Symmetry | text_links | analysis_group | same as foreshadowing | — | — | "Episode(s), e.g. ep 3" | no | no | no |
| `speculation` | 猜測 Speculation | text_links | analysis_group | same as foreshadowing | — | — | "Episode(s), e.g. ep 3" | no | no | no |
| `easter_eggs` | 彩蛋/致敬/細節 Easter Eggs/References/Details | text_links | analysis_group (**reviews** for game) | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic, game, series, franchise | free-text Group (`kind_is_group`), suggested from "Easter Egg Group" | — | "Episode(s), e.g. ep 3" (anime-movie, movie: "Scene, e.g. 1:02:30"; manga, book: "Chapter(s), e.g. ch 6"; comic: "Issue(s), e.g. #3"; game: "Chapter / Part, e.g. Ch 3") | no | no | no |
| `beginner` | 新手 Beginner | text_links | intro_group | game | — | — | — | no | no | no |
| `gameplay_systems` | 玩法系統 Gameplay Systems | **structured** | intro_group | game, h-game | — | — | — | no | no | no |
| `controls` | 操作 Controls | **structured** | guides | game, h-game | — | — | — | no | no | no |
| `guide_notes` | 攻略筆記 Guide Notes | text | guides | game, h-game | — | — | — | no | no | no |
| `trivia` | 小知識&技巧 Trivia & Tips | **structured** | guides | game | — | — | — | no | no | no |
| `stats_and_points` | 屬性&配點 Stats & Points | **structured** | builds | game, h-game | — | — | — | no | no | no |
| `classes` | 職業 Classes | **structured** | builds | game, h-game | — | — | — | no | no | no |
| `skills` | 技能 Skills | **structured** | builds | game, h-game | — | — | — | no | no | no |
| `builds_and_styles` | 配裝&流派 Builds & Styles | **structured** | builds | game, h-game | — | — | — | no | no | no |
| `team_composition` | 隊伍組成 Team Composition | **structured** | builds | game, h-game | — | — | — | no | no | no |
| `weapons_and_gear` | 武器&裝備 Weapons & Gear | **structured** | gear | game, h-game | — | — | — | no | no | no |
| `items` | 道具 Items | **structured** | gear | game, h-game | — | — | — | no | no | no |
| `collectibles` | 收集物 Collectibles | **structured** | gear | game, h-game | — | — | — | no | no | no |
| `characters_guide` | 角色 Characters | **structured** | compendium | game, h-game | — | — | — | no | no | no |
| `enemies` | 敵人 Enemies | **structured** | compendium | game, h-game | — | — | — | no | no | no |
| `game_terms` | 遊戲名詞 Game Terms | **structured** | compendium | game, h-game | — | — | — | no | no | no |
| `player_terms` | 玩家術語 Player Terms | **structured** | compendium | game | — | — | — | no | no | no |
| `story_list_main` | 主線 Main | **structured** | story_list | game, h-game | — | — | — | no | no | no |
| `story_list_side` | 支線 Side | **structured** | story_list | game, h-game | — | — | — | no | no | no |
| `story_list_character` | 角色 Character | **structured** | story_list | game, h-game | — | — | — | no | no | no |
| `story_list_event` | 事件 Event | **structured** | story_list | game, h-game | — | — | — | no | no | no |
| `side_quests` | 支線任務 Side Quests | **structured** | story_list | game, h-game | — | — | — | no | no | no |
| `endings` | 結局 Endings | **structured** | story_list | game, h-game | — | — | — | no | no | no |
| `lore` | 設定 Lore | text_links | worldbuilding | game | — | — | — | no | no | no |
| `story_terms` | 劇情名詞 Story Terms | **structured** | worldbuilding | game | — | — | — | no | no | no |
| `geography` | 地理 Geography | **structured** | worldbuilding (**compendium** for h-game) | game, h-game | — | — | — | no | no | no |
| `timeline` | 時間線 Timeline | text_links | worldbuilding | game | — | — | — | no | no | no |
| `mysteries` | 未解之謎 Mysteries | text_links | worldbuilding | game | — | — | — | no | no | no |
| `story_other` | 其他 Other | text_links | worldbuilding | game | — | — | — | no | no | no |
| `ng_flow` | 流程 Flow | **structured** | ng_plus | game, h-game | — | — | — | no | no | no |
| `ng_carried_over` | 繼承內容 Carried Over | **structured** | ng_plus | game, h-game | — | — | — | no | no | no |
| `ng_before_starting` | 新周目前需完成 Before Starting | **structured** | ng_plus | game, h-game | — | — | — | no | no | no |
| `ng_goals` | 下周目目標 NG+ Goals | text_links | ng_plus | game, h-game | — | — | — | no | no | no |
| `todo_now` | 現在進行 Doing now | text_links | todo | game, h-game | — | — | — | no | no | no |
| `todo_next` | 接下來 To do next | text_links | todo | game, h-game | — | — | — | no | no | no |
| `todo_later` | 未來 To do in the future | text_links | todo | game, h-game | — | — | — | no | no | no |
| `todo_maybe` | 可能 Might do | text_links | todo | game, h-game | — | — | — | no | no | no |
| `saves` | 存檔 Saves | **structured** | todo | game, h-game | — | — | — | no | no | no |
| `music_status` | 音樂狀態 Music Status | music_status | music (**hidden**) | anime | op, ed, insert_songs, ost — one row each (`one_per_kind`) | All Done, Done, Need, Pending, No Full Version, Not Done (default `Not Done`) | — | no | per kind | no |
| `op` | OP | music_track | music | anime | free text, suggested from "Song Type" (default `normal`) | Need, Pending, No Full Version, Done | "Episode(s), e.g. ep 3" | no | no | no |
| `ed` | ED | music_track | music | anime | same as `op` | Need, Pending, No Full Version, Done | "Episode(s), e.g. ep 3" | no | no | no |
| `insert_songs` | 插入曲 Insert Song | music_track | music | anime | — | Need, Pending, No Full Version, Done | "Episode(s), e.g. ep 3" | no | no | no |
| `ost` | OST | music_track | music | anime | — | Need, Pending, No Full Version, Done | "Episode(s), e.g. ep 3" | no | no | no |
| `op_ed_changes` | OP/ED 變動 | episode_text, **takes links** | music | anime, tv-show, cartoon | 變化OP, 變化ED, 無OP, 無ED, 特殊OP, 特殊ED | — | "Episode(s), e.g. ep 3" | **yes** | no | no |
| `extended_episodes` | 加長 | episode_text | flat | anime, tv-show, cartoon | — | — | "Episode(s), e.g. ep 3" | **yes** | no | no |
| `adaptation` | 改編 Adaptation | text_links | flat | anime, anime-movie, tv-show, cartoon, book, series, franchise | — | — | — | no | no | anime, anime-movie, book |
| `mods_and_tools` | 模組&工具 Mods & Tools | **structured** | tools | game, h-game | — | — | — | no | no | no |
| `guide_resources` | 攻略資源 Guide Resources | **structured** | tools | game, h-game | — | — | — | no | no | no |
| `resources` | 資源 Resources | name_links | **standalone** (**tools** for game and h-game) | All + entities | free-text Group (`kind_is_group`) | — | — | no | no | no |
| `questions` | 問題 Questions | episode_text | **standalone** | All but h-comic, hentai | — | — | "Source, e.g. ep 3" | no | no | **every owner it has** |
| `quotes` | 名言 Quotes | external | quotes_memes | Entries only, but not H | — | — | — | — | — | — |
| `memes` | 梗/迷因 Memes | external | quotes_memes | All but H | — | — | — | — | — | — |

"game, h-game" is `GAME_OWNERS` (`("game", "h-game")`): a section written for games names it rather than `("game",)`, so a future game section reaches h-game by default, and its per-owner overrides (介紹 in its own card, 解析 inside 評論) are built over it with `_for_game_owners`. The sections marked "game" alone are the ones an h-game leaves out.

## Scope

Every section declares a **`scope`**, and the field has **no default** — a section that forgets it fails a test rather than inheriting one, because the wrong inheritance publishes one person's private notes or buries a shared one. Two values plus a null:

| Scope | Sections | Meaning |
| --- | --- | --- |
| `catalog` | 56 — `remark` among them, and the thirteen [mixed sections](values.md#mixed-sections) | One shared set of rows, read by everyone unfiltered |
| `personal` | 16 — `personal_notes`, `personal_reviews`, `episode_comments`, the six highlight sections `highlights`, `highlight_episodes`, `highlight_passages`, `highlight_moments`, `h_comic_highlights`, `h_game_highlights`, 下周目目標 `ng_goals`, `questions`, the four 待辦 buckets `todo_now`, `todo_next`, `todo_later`, `todo_maybe`, and `saves` | One set per user; a viewer sees their own rows and nobody else's |
| `None` | `quotes`, `memes` | The two `external` sections, backed by their own tables. Quotes and memes are **universal** — shared, unfiltered, no per-user copies — so scope does not apply |

The distinction lives in the registry rather than in the schema, so reclassifying a section is a registry edit plus a data reassignment, never an `ALTER TABLE`. `/api/notes/sections` serves `scope` on every entry (`NoteSectionOut.scope`), and the notes page decides from it who may write each section.

Who may write, and whose rows a read returns, follow from it — the router reads `section.scope` rather than carrying its own list:

| Scope | Write (`_authorize_write` / `_authorize_edit`) | Read |
| --- | --- | --- |
| `catalog` | `manage.catalog` | everyone, unfiltered |
| `personal` | any signed-in account holding `self.personal_notes`, own rows only: a row is edited and deleted by its author alone, whatever anyone else's role, and anyone else gets the 404 a missing note gets | `WHERE author_id = viewer`; a logged-out visitor has no id and sees none |

A catalogue row may still carry **personal values** — see the next section — and thirteen catalogue sections also hold each account's own **personal rows** beside the catalogue's — see [Mixed sections](values.md#mixed-sections).

Personal rows are private to their author. There is no way to read another account's, the admin's included: `GET /api/notes` takes no author parameter, and an `author` in the query string is ignored. The six highlight sections are personal like the rest, so every account reads its own highlights and a logged-out visitor none. The full rules live in [authorization/writes-and-notes.md](../../authorization/writes-and-notes.md#note-scope).

**`remark` is the catalogue's.** It is a shared list - any number of rows per owner - written under `manage.catalog` through the notes API and read by everyone who can see the owner, a logged-out visitor included. A viewer's own notes on an owner go in 個人筆記 `personal_notes`, which is personal.
