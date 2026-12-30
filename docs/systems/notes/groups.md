# Notes: groups and nesting

Last verified: 2026-12-30

## Groups

Display-only. A grouped section is still an ordinary registry entry; `group` only decides which card it renders inside, so filing a section in another card is a registry edit: no migration, no data change, no frontend change. Each card collapses on its own when empty. Defined in `NOTE_GROUPS` (`app/utils/note_sections.py`); every key, label and owner is in [options/note-sections.md](../../options/note-sections.md).

| Key | Label | What it answers |
| --- | --- | --- |
| `intro_group` | 介紹 Introduction | game and h-game only: 介紹, then for game 新手, then 玩法系統. Keyed `intro_group` because a section already owns `introduction` |
| `reviews` | 評論&細節 Reviews & Details | opinions; for a game and an h-game it does not hold 介紹 |
| `analysis_group` | 解析/解惑/討論 Analysis/Discussion | keyed `analysis_group` because a section already owns `analysis` |
| `guides` | 攻略 Guides | the way in, not the content: controls, guide notes, and for game trivia. It names a group and no section, so it needs no suffix |
| `builds` | 養成&流派 Builds & Growth | how to build: stats, classes, talents, skills, builds, team composition |
| `items_group` | 物品 Items | what to get: items, consumables, materials, collectibles. **Not** keyed `items`: a section owns that key |
| `gear` | 裝備&武器 Gear & Weapons | what is worn and wielded: gear, weapons, accessories. Its first section is keyed `equipment`, not `gear`, for the same reason |
| `unique_systems` | 專屬系統 Unique Systems | game only: the sections the game [defines for itself](custom-sections.md). None is in the registry |
| `compendium` | 圖鑑&名詞 Compendium & Terms | who you meet, and the glossaries read while playing |
| `story_list` | 劇情列表&任務 Story & Quests | the four **hierarchical** story strands, then 支線任務 Side Quests (hierarchical too), then 結局 Endings. Keyed `story_list` though it holds quests and endings too: keys are what code and tests name, the label is what a reader sees |
| `worldbuilding` | 世界觀 Worldbuilding | game only: the world it happens in |
| `ng_plus` | NG 多周目 | what starting over keeps, what to finish before it, and what I mean to do next time |
| `todo` | 待辦 Todo | the 4 personal-scope buckets, then 存檔 Saves. Not called `progress`: the game detail page already renders a `<Slip title="Progress">` (playtime and achievements), and two cards with one name is unreadable |
| `music` | 音樂 Music | |
| `tools` | 資源&工具 Resources & Tools | what sits outside the game: mods and tools, guide resources, then the site-wide Resources section, which is its own card for every other owner |
| `quotes_memes` | 名言&梗 Quotes and Memes | every owner but h-comic, hentai and h-game |

**攻略 is six cards, not one** (`guides`, `builds`, `items_group`, `gear`, `compendium`, `tools`). Its sections in one card would read as a wall of collapsed headers rather than as a guide, so a section is filed by the question it answers rather than by elimination. A test keeps every card at two sections or more; a card of one is a section wearing a second header.

**結局 Endings is in 劇情列表&任務, not 攻略**, because an ending is what the story *does* rather than a guide topic. 圖鑑&名詞 is then cleanly about the cast, the bestiary, the map and the glossaries.

**劇情列表&任務 is what happens; 世界觀 is the world it happens in.** The story card is the same, in the same order, for a game and an h-game. 世界觀 (game only) holds what the plot stands on: 設定 Lore, 劇情名詞 Story Terms, 地理 Geography, 時間線 Timeline, 未解之謎 Mysteries, and 其他 Other, the overflow for a stray story observation.

**The game's vocabulary is split by where it is looked up.**

- 遊戲名詞 Game Terms (mechanics, currencies, jargon) and 玩家術語 Player Terms (the community's slang and abbreviations, which no menu in the game uses; game only) are in 圖鑑&名詞, read while playing.
- 劇情名詞 Story Terms (places, factions, invented words the plot introduces) is in 世界觀, beside the Lore it names, read while following the story.
- 玩法系統 Gameplay Systems (modes, enhancement and upgrade systems, the pull system, stages, style of play) is in 介紹, straight after 新手 Beginner: Beginner is the advice, this is the inventory of what the advice is about.

All four share one spec, `_term_fields`: Chinese name (`title`), alternative name (`fields.name_alt`, named after the entry tables' `*_name_alt`), description (`content`). 玩法系統 adds a free-text type (`kind`), suggested from `Gameplay System Type`. None takes links: each is looked up, not sourced, and a write-up worth keeping belongs in 攻略資源 Guide Resources.

### A section's group can differ per owner

`groups_by_owner` overrides `group` for named owner types, the same way `labels` and `kinds_by_owner` override their defaults. `group_for(section, owner_type)` resolves it, and `/api/notes/sections` serves the resolved value, so the page never learns that an override exists. A test pins the list of the **five sections** using it, because a reader of `NOTE_SECTIONS` who sees `group=` and misses the override would be wrong about where a section lands:

- **`introduction`** opens the 介紹 card on both game owners. 新手 and 玩法系統 beneath it need no override, since every owner they have is a game.
- **`analysis`** is in 評論 for `game` and `h-game`. For a film or a series it sits beside 分鏡/演出, 伏筆, 對稱 and 猜測, because they are one subject; a game has none of the others, so that card would hold exactly one section, and an analysis of a game is read *with* the opinions rather than apart from them. `analysis_group` is not rendered for either. H-comic and hentai have no 解析 at all.
- **`easter_eggs`** follows it there for `game`, so it is the last subsection of a game's 評論 and 解析 the one before it. No gated type has 彩蛋.
- **`geography`** renders in 圖鑑&名詞 for an h-game, which has no 世界觀.
- **`resources`** joins 資源&工具 on both game owners.

### Card order

Card order is registry position, with a game's own sections placed after 裝備&武器. `splitBlocks` walks `NOTE_SECTIONS` and emits one card per group in first-appearance order, so where a group's *first* section sits is the only thing deciding where its card lands:

Notes → 介紹 (game and h-game) → 評論 → 解析 → 攻略 → 養成&流派 → 物品 → 裝備&武器 → 專屬系統 (game) → 圖鑑&名詞 → 劇情列表&任務 → 世界觀 → NG 多周目 → 待辦 → 音樂 → 資源&工具 (game and h-game) → 名言&梗, and then the standalone sections, 資源 Resources and 問題 Questions.

## 劇情列表&任務 Story & Quests, and nesting

The story is kept as a **structure** — a numbered, nestable list of the
things it is made of, so "chapter 3, scene 2" is two rows and a parent link
rather than a sentence. There is no prose plot section beside it.

Four strands (`story_list_main`, `_side`, `_character`, `_event`) rather than
one section with a `kind`, for the same reason the 待辦 buckets are four:
`sort_index` orders rows within one `(owner, section)` pair, so a kind-tagged
single section could not order entries *within* a strand. They are built from
`STORY_LIST_STRANDS` by `_story_list_sections()` because they differ only in
key and label — four copies of one spec is four places for them to drift.

**They, 支線任務 Side Quests, 天賦 Talents and 地理 Geography (below) are the `hierarchical` sections.** An entry
nests under another to any depth via `note.parent_id`; two or three levels is the expected shape, and
nothing enforces a limit because the limit would be arbitrary and the router
already refuses a cycle. The rules a schema cannot check live in
`_validate_parent` (`app/routers/note.py`): the parent must exist, share this
row's **owner** and **section**, not be the row itself, and not close a loop at
any depth. A flat section refuses a `parent_id` outright, so a section does not
grow a tree because one payload carried a stray id.

**`require_any = (("order", "name"),)`** is what makes an entry an entry: an
order number *or* a name, and it may have both. "3.2" with no name is a
placeholder somebody will fill in; "The Lake" with no number is an entry whose
position is its parent's business; a description with neither is a body with
nothing to call it. The order number is **free text** on the `locator` column,
because an entry is numbered "3", "3.2", "II", "v1.4" or "Act I" depending on
the work.

**How the page reorders one.** A row is dragged among its own siblings only: it
never changes parent by being dragged. The page flattens its whole tree
depth-first with that move applied and sends all of it, because
`PATCH /api/notes/reorder` takes ids naming *exactly* that section's notes, each
once, and answers 400 otherwise. That keeps a partial list from quietly
renumbering half a section, and leaves `sort_index` ascending in the order the
page draws.

A row whose `parent_id` names something not in the fetched list renders as a
**root**. That should not happen — the router refuses a foreign parent and a
delete cascades — but dropping such a row would hide it with nothing to say so.

## 地理 Geography

Where things are in a game: a region holding areas holding rooms, each a row
of its own. For a game it is in 世界觀 Worldbuilding, above 時間線 Timeline -
where, then when; for an h-game it is the last of 圖鑑&名詞 Compendium & Terms.
It takes no links: a map worth keeping belongs in 攻略資源 Guide Resources.

**Nested and grouped.** It is both `hierarchical` and `groupable_by` (`group`),
so [only a top-level row carries a group](structure.md#section-rules): the rows
under it belong to its group by being under it. The form leaves the group field
out when drafting a child or editing one (a column-backed field it leaves out
is sent as null). The grouped view draws each root's whole subtree under it,
the ungrouped roots last. A row still moves only among its own siblings, and a
move sends the whole tree depth-first in the drawn order, group after group.

**Mixed and nested.** Geography is also [mixed](values.md#mixed-sections):

- A member's personal row may sit under a catalogue row or under the member's
  own, and comes after the catalogue children of the same parent.
- A catalogue row may not sit under a personal one (422 "A catalogue note
  cannot nest under a personal note."), and another account's personal row is a
  parent that is not there (422 "Parent note not found.").
- Deleting a catalogue row takes its catalogue subtree (the `parent_id`
  CASCADE), but a member's personal row anywhere under it survives:
  `_rehome_personal_descendants` in `app/routers/note.py` moves it to the
  section's top level first, with its own subtree, after that member's existing
  top-level rows and in the order the rows were listed. A member's row under
  its own row keeps that parent.
- Deleting a personal row takes its own subtree, which is all the author's.

## Not needed sections

A game or an h-game shows some fifty note sections, and most games need a
handful. A catalogue editor marks the rest **Not needed**, and the detail page
leaves a marked section out.

- **The mark is the game's.** One mark per game per section, written under
  `manage.catalog`, and it hides the section from every viewer - it is not
  anyone's own. It is `note_section_marks`, JSONB on `games` and `h_game`: only the
  marked sections, `{"lore": "not_needed"}`, `NULL` for none. The rules are in
  `app/services/domain/note_section_marks.py`.
- **Game and h-game only.** Each marks the sections its own detail page shows
  (`markable_sections`): `sections_for(owner)` less the `hidden` ones
  (`music_status`), personal sections, Quotes and Memes included. Any other key
  is refused (422).
- **Set only on the Modify page, and written by its Save.**
  - Each section card of the game's Modify tab carries a **Not needed** toggle
    in its header, pressed while marked; a marked section stays there, so it
    can be unmarked.
  - Above the cards, **Mark empty sections not needed** marks every section
    that holds no rows, and its toast says to press Save to keep them.
  - Both change the page only: the form's Save writes the marks in its one
    request, and leaving without saving drops them. The note rows in the same
    cards save at once.
  - The Add page and the detail page have no control.
- **"Empty" is decided on the server, over every row** (`section_row_counts`,
  `empty_sections`, asked through
  [`/api/note-section-marks`](../../api/notes.md#note-section-marks--apinote-section-marks)).
  A section is empty when the game holds no row in it: no catalogue row, no
  account's personal row (a todo the editor cannot read counts), and for Quotes
  and Memes no quote or meme of the game. Rows the entry's series or franchise
  hold in the section do not count.
- **A marked section may hold rows.** Marking hides and never deletes: rows
  written before or after the mark stay, unread on the detail page. The Control
  Center's Not-Needed Note Sections With Rows lists each such section, and
  Calculate & Review counts them
  ([D2](../../business-logic/D2-will-create-reviewable-results.md#not-needed-note-sections-with-rows)).
- **The detail page drops a marked section before layout**, with the `hidden`
  ones, so a card left with no section - a group card, the Notes card, 待辦 in
  the Progress slip - is not drawn, and the page's contents lose its entry with
  it.
- **A save sends the set only when the form changed it.** The entry's `PUT` and
  `PATCH` take `not_needed_sections`, the whole set; a body without it leaves
  the marks alone, so a save that never touched them cannot undo a mark cleared
  since the form loaded. The response's own key, `note_section_marks`, sent
  back is ignored.
- **On Sheets** it is one more column of the Game and H-Game tabs
  ([google-sheets.md](../../external-sources/google-sheets.md)).
