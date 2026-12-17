# Notes sections (`app/utils/note_sections.py`)

Last verified: 2026-12-16

Sections every owner has (all twelve types plus `series`, `franchise`, `collection`): `remark`, `personal_notes`, `public_reviews`, `personal_reviews`, `resources`. The gated types are left out of the rest of the shared sections: `introduction`, `advantages`, `disadvantages`, `double_edged`, `analysis` and `questions` reach every owner but h-comic and hentai; `memes` every owner but h-comic, hentai and h-game; `quotes` every media type but those three. So an h-comic's or a hentai's 評論 card holds only 大眾評價 Public Reviews and 我的評價 Personal Reviews. Hentai has nothing else, so it appears in none of the columns below. The type-specific sections:

| Section key | `anime` | `anime-movie` | `movie` | `tv-show` | `cartoon` | `manga` | `book` | `comic` | `game` | `h-comic` | `h-game` | series / franchise |
|---|---|---|---|---|---|---|---|---|---|---| --- |---|
| `episode_comments` | x | | | x | x | x (label `各話評論 Chapter Comments`, locator "Chapter") | | | x (label `各章評論 Part Reviews`, locator "Chapter / Part") | |  | |
| `highlights` (kinds `神回`/`神片段`/`神篇章`) | x | | | | | | | | | |  | |
| `highlight_episodes` | | | | x (kinds) | x (kinds) | x (label `神回`, locator "Chapter(s)") | | | | |  | |
| `highlight_passages` | | | | | | | x | | | |  | |
| `highlight_moments` (label `神場景 Highlights`, locator "Chapter / Boss") | | | | | | | | | x | |  | |
| 攻略 group — `guide_notes` (`text`), `gameplay_systems`, `controls` (`structured`) | | | | | | | | | x | | x | |
| 攻略 group — `beginner` (`text_links`), `trivia` (`structured`) | | | | | | | | | x | |  | |
| 養成&流派 group — `stats_and_points`, `classes`, `skills`, `builds_and_styles`, `team_composition` (`structured`) | | | | | | | | | x | | x | |
| 物品 group — `weapons_and_gear`, `items`, `collectibles` (`structured`) | | | | | | | | | x | | x | |
| 圖鑑&名詞 group — `characters_guide`, `enemies`, `game_terms` (`structured`); for h-game also `geography` (nestable), which a game has in 世界觀 | | | | | | | | | x | | x | |
| 圖鑑&名詞 group — `player_terms` (`structured`) | | | | | | | | | x | |  | |
| 資源&工具 group — `mods_and_tools`, `guide_resources` (`structured`) | | | | | | | | | x | | x | |
| 劇情列表&任務 group — `story_list_main`, `story_list_side`, `story_list_character`, `story_list_event` (`structured`, nestable), `side_quests` (`structured`, nestable), `endings` (`structured`) | | | | | | | | | x | | x | |
| 世界觀 group — `lore`, `timeline`, `mysteries`, `story_other` (`text_links`), `story_terms`, `geography` (`structured`, nestable; above `timeline`) | | | | | | | | | x | |  | |
| NG 多周目 group — `ng_flow`, `ng_carried_over`, `ng_before_starting` (`structured`) | | | | | | | | | x | | x | |
| 待辦 group — `todo_now`, `todo_next`, `todo_later`, `todo_maybe` (`text_links`), `saves` (`structured`), all personal scope | | | | | | | | | x | | x | |
| `cinematography` (`分鏡/演出/巧思/細節`) | x | x | | x | x | x | | | | |  | series |
| `craft` (`巧思`) | | | | | | | x | | | |  | |
| `foreshadowing` | x | x | | x | x | x | x | | | |  | both |
| `symmetry` | x | x | | x | x | x | x | | | |  | both |
| `easter_eggs` (`彩蛋`; in 評論 for game) | x | x | x | x | x | x | x | x | x | |  | both |
| `music_status` (hidden; one row per song list, created with the anime) | x | | | | | | | | | |  | |
| `op`, `ed`, `insert_songs`, `ost` (`music_track`) | x | | | | | | | | | |  | |
| `op_ed_changes` | x | | | x | x | | | | | |  | |
| `extended_episodes` (`加長`) | x | | | x | x | | | | | |  | |
| `adaptation` | x (desc required) | x (desc required) | | x | x | | x (desc required) | | | |  | both |
| `h_comic_highlights` (`structured`, grouped by `female_characters`, KR entries only) | | | | | | | | | | x |  | |
| `h_game_highlights` (`structured`, grouped by `female_characters`, locator "Route / Scene", audio / H 演出形式 / art style selects) |  |  |  |  |  |  |  |  |  |  | x |  |

Movie and comic get only the shared sections, and H-Comic one of its own, `h_comic_highlights`, which a JP entry refuses (422) through the section's `owner_where`. H-Game takes game's sections less the ones that do not describe how it plays - 各章評論, 神場景, 新手, 小知識, 玩家術語, 世界觀 and 名言&梗 - with game's labels, placeholders and groups. It adds `h_game_highlights`: female and male characters, a locator labelled "Route / Scene", dialogue audio, H 演出形式 and art style (selects over the `h_game` columns' options), label, usefulness and description, with no `owner_where`. Game carries 42 of its own - `highlight_moments` plus the 介紹 (2), 攻略 (3), 養成&流派 (5), 物品 (3), 圖鑑&名詞 (4), 資源&工具 (2), 劇情列表&任務 (6), 世界觀 (6), NG 多周目 (5) and 待辦 (5) groups - beside the shared ones. The guide is five cards, each answering one question, rather than one card of twenty sections. It is also the one owner type that reads 解析 Analysis inside 評論 Reviews rather than in a card of its own (`groups_by_owner`), the one whose shared 介紹 Introduction opens a 介紹 card of its own above 評論, with 新手 Beginner and 玩法系統 Gameplay Systems beneath it (h-game alike, less 新手), and the one whose 待辦 buckets render inside the detail page's Progress slip rather than as a card. Its guide bookmarks are **`guide_resources`, in the 資源&工具 card immediately before Resources**; the site-wide `resources` section (shape `name_links`, `ALL_OWNERS`, its own card everywhere else) is a separate section games also inherit, and on a game and an h-game it is the last subsection of that same card. Two keys with two labels is deliberate, because two subsections called "Resources" in one card would be unreadable. Shapes, groups and validation: [systems/notes.md](../systems/notes.md).
