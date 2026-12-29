# Notes sections (`app/utils/note_sections.py`)

Last verified: 2026-12-29

Which sections each type has. Every section's label, shape, group and kinds:
[options/note-sections.md](../options/note-sections.md#note-sections-apputilsnote_sectionspy).
Behaviour: [systems/notes.md](../systems/notes.md).

**Shared sections:**

| Sections | Owners |
|---|---|
| `remark`, `personal_notes`, `public_reviews`, `personal_reviews`, `resources` | all twelve types, `series`, `franchise`, `collection` |
| `introduction`, `advantages`, `disadvantages`, `double_edged`, `analysis`, `questions` | all of those but `h-comic` and `hentai` |
| `memes` | all of those but `h-comic`, `hentai` and `h-game` |
| `quotes` | the nine ungated media types |

So an h-comic's or a hentai's 評論 card holds only 大眾評價 Public Reviews and
我的評價 Personal Reviews.

**Sections of its own**, beside the shared ones:

| Type | Sections |
|---|---|
| `anime` | `episode_comments`, `highlights`, `cinematography`, `foreshadowing`, `symmetry`, `speculation`, `easter_eggs`, `adaptation`, `op_ed_changes`, `extended_episodes`, and the music group: `music_status` (hidden; one row per song list, created with the anime), `op`, `ed`, `insert_songs`, `ost` |
| `anime-movie` | `cinematography`, `foreshadowing`, `symmetry`, `speculation`, `easter_eggs`, `adaptation` |
| `tv-show`, `cartoon` | `episode_comments`, `highlight_episodes`, `cinematography`, `foreshadowing`, `symmetry`, `speculation`, `easter_eggs`, `adaptation`, `op_ed_changes`, `extended_episodes` |
| `manga` | `episode_comments`, `highlight_episodes`, `cinematography`, `foreshadowing`, `symmetry`, `speculation`, `easter_eggs` |
| `book` | `highlight_passages`, `craft`, `foreshadowing`, `symmetry`, `speculation`, `easter_eggs`, `adaptation` |
| `movie`, `comic` | `easter_eggs` |
| `game` | `episode_comments`, `highlight_moments`, `easter_eggs` and the guide sections below |
| `h-game` | `h_game_highlights` and the guide sections below |
| `h-comic` | `h_comic_highlights`, KR entries only: a JP entry refuses it (422) through the section's `owner_where` |
| `hentai` | none |
| `series` | `cinematography`, `foreshadowing`, `symmetry`, `speculation`, `easter_eggs`, `adaptation` |
| `franchise` | `foreshadowing`, `symmetry`, `speculation`, `easter_eggs`, `adaptation` |
| `collection` | none |

**The guide sections.** H-game takes game's less the ones that do not describe
how it plays, with game's labels, placeholders and groups:

| Card | `game` and `h-game` | `game` only |
|---|---|---|
| 介紹 | `gameplay_systems` | `beginner` |
| 攻略 | `controls`, `guide_notes` | `trivia` |
| 養成&流派 | `stats_and_points`, `classes`, `talents`, `skills`, `builds_and_styles`, `team_composition` | |
| 物品 | `items`, `consumables`, `materials`, `collectibles` | |
| 裝備&武器 | `equipment`, `weapons`, `accessories` | |
| 圖鑑&名詞 | `characters_guide`, `enemies`, `game_terms`; for an h-game `geography` too | `player_terms` |
| 劇情列表&任務 | `story_list_main`, `story_list_side`, `story_list_character`, `story_list_event`, `side_quests`, `endings` | |
| 世界觀 | | `lore`, `story_terms`, `geography`, `timeline`, `mysteries`, `story_other` |
| NG 多周目 | `ng_flow`, `ng_carried_over`, `ng_before_starting`, `ng_goals` | |
| 待辦 | `todo_now`, `todo_next`, `todo_later`, `todo_maybe`, `saves` | |
| 資源&工具 | `mods_and_tools`, `guide_resources`, then the shared `resources` | |

Three shared sections sit elsewhere on a game and an h-game:

- 介紹 `introduction` opens a 介紹 card of its own above 評論.
- 解析 `analysis` is read inside 評論, not in a card of its own
  (`groups_by_owner`); so is a game's 彩蛋 `easter_eggs`.
- The 待辦 buckets render inside the detail page's Progress slip rather than as
  a card.
