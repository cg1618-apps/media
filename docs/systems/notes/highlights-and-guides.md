# Notes: highlights and guides

Last verified: 2026-12-16

## The gated types' notes

H-comic, hentai and h-game (`H_OWNERS`) take a pared-down set of notes rather
than everything their owner group would give them.

- **H-comic and hentai** keep 備註, 個人筆記, Resources and - h-comic, KR only -
  亮點 Highlights. Of 評論 they keep only 大眾評價 Public Reviews and 我的評價
  Personal Reviews, which make up their whole 評論 card; they have no 介紹, 優點,
  缺點, 優缺點, 解析, Questions or 名言&梗.
- **H-game** keeps game's notes less what does not describe how it plays:
  - 介紹: 介紹 and 玩法系統, no 新手.
  - 評論: everything but 各章評論 and 彩蛋 - 優點, 缺點, 優缺點, 大眾評價,
    我的評價 and 解析.
  - Highlights: only `h_game_highlights`, not game's 神場景.
  - 攻略: no 小知識. 圖鑑&名詞: no 玩家術語.
  - 劇情列表&任務: the whole card, as a game has it.
  - No 世界觀 and no 名言&梗.

A row already stored in a section its owner no longer has stays in the table
and still travels to the sheet, but no card renders it and the API refuses a
new one (422).

Per-owner overrides (`labels`, `kinds_by_owner`, `locator_placeholders`, `desc_required`) are resolved for one owner by `section_out()` in `app/schemas/note.py` before they reach the frontend, so the page only ever sees a flat `NoteSectionOut`.

## H-Comic highlights (`h_comic_highlights`)

A KR h-comic's standout scenes, grouped by the female characters in them.
Personal scope, owners `("h-comic",)`, `group_by = "female_characters"`,
`owner_where = {"region": ("KR",)}` - a JP entry is refused a row (422).

| Field | Type | Stored in | Notes |
|---|---|---|---|
| `female_characters` | names | `fields.female_characters` | **required**; the grouping key |
| `male_characters` | names | `fields.male_characters` | |
| `chapter` | text | `locator` | free text, e.g. `1-5` |
| `location` | text | `fields.location` | |
| `label` | names | `fields.label` | tags of the `H-Comic Highlight Label` category (`tag_category`), several per row - see below |
| `usefulness` | select | `status` | `H_COMIC_USEFULNESS` |
| `description` | textarea | `content` | |

**The Label is tags, not free text.** Each value is a value of the
`H-Comic Highlight Label` system_option category, a tag category
(`TAG_CATEGORIES`, gated with h-comic). A save resolves every label against
the category - width, case and interior whitespace folded, as an entry's tag
is matched (`resolve_option`) - and stores it as the category spells it; a
label the category does not hold is created there inside the same save,
after every check, so a refused save creates none
(`app/services/domain/note_tags.py`, `resolve_tag_fields`). The editor offers
the category's values most-used first: `GET /api/notes/tag-values` counts the
rows of the field naming each value, every account's rows counted, and
`NotesContext` re-reads it whenever the rows reload. The field is a `names`
field, so the editor is `NamesInput` and a saved row reads its labels as
tags. H-Game's Label stays free text in `kind`.

**The group order is the viewer's, not the rows'.** Rows inside a group
follow `sort_index`. The order of the groups is the viewer's own row in
`user_highlight_group_order`, served on the entry as `highlight_group_order`
(null for nobody signed in and for no order): a list of names written whole
through `PUT /api/me/highlight-group-order/{media_id}` under
`self.personal_notes`, deduplicated with blanks dropped, a non-list a 422, and
deleted for every account when the entry turns JP. Groups follow the list; a
name the list lacks renders after it in first-appearance order, and a listed
name no row carries any more is ignored. The entry update does not take it.

## H-Game highlights (`h_game_highlights`)

An h-game's standout scenes, grouped the same way by `female_characters`.
Personal scope, owners `("h-game",)`, and **no** `owner_where` - every h-game
takes it. The group order is the viewer's own, kept and written exactly as
h-comic's (`normalize_group_order`), without any region clear.

| Field | Type | Stored in | Notes |
|---|---|---|---|
| `female_characters` | names | `fields.female_characters` | **required**; the grouping key |
| `male_characters` | names | `fields.male_characters` | |
| `route_scene` | text | `locator` | labelled **Route / Scene**, free text, e.g. `Route A, scene 3` |
| `audio` | select | `fields.audio` | labelled **Dialogue Audio**; `H_GAME_AUDIO_AVAILABILITY` |
| `h_presentation` | select | `fields.h_presentation` | labelled **H 演出形式**; `H_GAME_H_PRESENTATIONS` |
| `art_style` | select | `fields.art_style` | `H_GAME_ART_STYLES` |
| `label` | text | `kind` | free text |
| `usefulness` | select | `status` | `H_COMIC_USEFULNESS` |
| `description` | textarea | `content` | |

**Dialogue audio, H 演出形式 and art style describe the scene the way the
entry describes the game**, so each offers the options of the `h_game` column
of the same meaning (`dialogue_audio`, `h_presentation`, `art_style`). They are
single-choice where the entry's columns are multi-choice: the entry says what
the game has anywhere, a row says what one scene is. They take the place of
h-comic's `location`, which an h-game highlight does not have.

**On the h-game page** (`frontend/src/pages/detail/HGame.jsx`): the page's one
`NotesProvider` - Game's composition, with 待辦 Todo in the Progress slip - is
handed the entry row, the viewer's `highlight_group_order` and the callback
that saves a new order through `PUT /api/me/highlight-group-order/{media_id}`, and the section renders exactly as on a KR h-comic: one group per
female character, groups dragged by their header's handle or stepped with the arrow keys on it, rows reordered in the flat list behind the **Group by female characters** toggle. An h-game has
no cast, so the `names` inputs offer no suggestions and take any name typed.

**On the h-comic page** (`frontend/src/pages/detail/HComic.jsx`, `HComicNotes.jsx`):
the detail page hands the notes page the entry row, the cast's character names
and the stored group order. A JP entry gets no Highlights card at all
(`owner_where`, see below). The rows render one group per female character
name; each group is dragged by the grip on its header (or moved one place with
ArrowUp / ArrowDown on that grip), and the drop PUTs the viewer's whole new
order of the names on screen to `/api/me/highlight-group-order/{media_id}` -
which is how a name no row carries any more drops out of the list. The new
order shows at once and every group handle is disabled until the save
settles; a failed save puts the stored order back. The rows inside a group have no handle: they follow
`sort_index`. To reorder the rows, turn off **Group by female characters** in
the card header: the rows then read as one list, each once, with a grip apiece,
and a move saves the section's whole order through `PATCH /api/notes/reorder`.
Turned back on, every group shows its rows in that order. The toggle is
remembered per section in the reader's browser. A row naming two female characters is drawn under both, and
under each it lists the other female characters it names, not the group's own.
The `names` inputs suggest the entry's cast by display name and accept any
other name typed (Enter, a comma, the `Add "<name>"` row the suggestions
end with, or leaving the field).

## The 攻略 Guides field specs

Most of the 攻略 sections are `structured`, so their columns are declared
per section rather than by their shape. They are listed together here because
they share one spec vocabulary, whichever of the five cards each renders in. `→ col` names the `note`
column a field claims; a field with no arrow lives in `fields`.

| Section | Fields |
| --- | --- |
| `controls` | type → `kind` (free-text select), control → `title`, description → `content`; `groupable_by = "type"` |
| `trivia` | title → `title`, description → `content`, links → `links` |
| `stats_and_points` | name → `title`, min_value, rec_value, softmax_value, **my_value** *(quick-edit; personal)*, description → `content` |
| `classes` | type → `kind` (free-text select), name → `title`, role, unlock, key_stats, description → `content`; `groupable_by = "type"` |
| `builds_and_styles` | name → `title`, **stats** *(list: name, min_value, rec_value)*, **armor** *(list: body_part, name, special)*, **weapons** *(list: range_type, type, name, special)*, **items** *(list: type, name, amount)*, **skills** *(list: type, name)*, description → `content`, links → `links` |
| `team_composition` | name → `title`, **members** *(list: name, role 定位, build, description)*, description → `content`, links → `links` |
| `skills` | type → `kind`, name → `title`, description → `content`, links → `links` |
| `collectibles` / `items` / `weapons_and_gear` | type → `kind` (free-text select; suggested from `Collectible Type` / `Item Type` / `Weapon & Gear Type`), name → `title`, variant, description → `content`, links → `links`, collected → `status` *(default `not collected`; personal, NG-reset)*, **has_amount** *(label "Amount", `yes` / `no`, default `no`, `view_hidden`)*, **amount_total** *(label "Total", text; shown when has_amount is yes)*, **amount_collected** *(label "Collected amount", text; personal, NG-reset; shown when has_amount is yes)*, **ng_reset** *(label "NG Reset", `yes` / `no`, default `yes`; read only as "Won't Reset" on a `no` row)*; `groupable_by = "type"` |
| `characters_guide` | group → `kind` (free-text select, suggested from `Character Group`), name → `title`, alias, description → `content`, **my_remark** *(label "My Remark", textarea; personal)*; `groupable_by = "group"` |
| `enemies` | tier → `kind` (free-text select, suggested from `Enemy Tier`), region, name → `title`, alias, description → `content`, beaten → `status` *(default `to beat`; personal, NG-reset)*, **my_remark** *(label "My Remark", textarea; personal)*; `groupable_by = "tier"` |
| `geography` | group → `kind` (free-text select, suggested from `Geography Group`; top-level rows only), name → `title`, description → `content`; `hierarchical`, `groupable_by = "group"`, `require_any = (("name",),)` |
| `endings` | name → `title`, completion → `status` *(personal)*, description → `content`, links → `links` |
| `mods_and_tools` | type → `kind`, name → `title`, developer, description → `content`, status → `status` *(personal, granted by `mod_status`)*; `groupable_by = "type"` |
| `guide_resources` | group → `kind` (free-text select, no suggestions), name → `title`, description → `content`, links → `links`; `groupable_by = "group"` |
| `ng_flow` | name → `title`, description → `content`, **points** *(list: text)*, links → `links` |
| `ng_carried_over` / `ng_before_starting` | type → `kind` (free-text select), name → `title`, description → `content`, **points** *(list: text)*, links → `links`; `groupable_by = "type"` |
| the four `story_list_*` strands | order → `locator`, name → `title`, description → `content`, links → `links`; `hierarchical`, `require_any = (("order", "name"),)` |
| `side_quests` | type → `kind` (free-text select, suggested from `Side Quest Type`; top-level rows only), name → `title`, region, cautions *(label "注意事項 Cautions", textarea)*, prerequisite, core_npc *(text, suggested from 角色 Characters)*, **other_npcs** *(`names`, suggested from 角色 Characters)*, **rewards** *(list: text)*, remark → `content`, links → `links`, done → `status` *(label "Status", default `to do`; personal, NG-reset)*; `hierarchical`, `groupable_by = "type"`, `require_any = (("name",),)` |
| `saves` | number → `locator` *(placeholder "This save's slot number")*, name → `title`, checkpoint → `kind` *(`regular` / `main`, default `regular`)*, note → `content`, based on slot *(free text, placeholder "Slot number it was copied from")*, at node *(`choice_node`, key `choice_node`: the item of the game's choice graph the save sits at)*; `require_any = (("number", "name"),)` |

Only a handful of scalar fields in the whole group need `fields` at all —
`variant`, `alias`, `region`, `developer`, `name_alt`, a class's `role`,
`unlock` and `key_stats`, the 物品 sections' `has_amount`, `amount_total` and `ng_reset`, a
save's `based_on` and `choice_node`, a side quest's `cautions`, `prerequisite`,
`core_npc` and `other_npcs` — plus the stat values and the nested lists. Everything else has a column, which is what makes one JSONB column
enough.

**Open vocabularies declare no options and render as free text**: a `type`, a
`group` and a `tier` are the *game's* vocabulary, and a closed list would be
wrong by the second game. The closed ones read the same everywhere: all but
three are facts about my run rather than about the game, and the
exceptions, `HAS_AMOUNT_OPTIONS`, `NG_RESET_OPTIONS` and `MOD_KINDS`, are facts about the
game with only two possible answers:

| Vocabulary | Values |
| --- | --- |
| `COLLECT_STATUSES` (the three 物品 sections' `collected`) | not collected, collected, enough collected, fully collected, skip, inapplicable — a progression with the opt-out after it, like the row below. "Collected" is a one-off thing that is simply had; "enough" and "fully" are about a thing collected in quantity, and "enough" is worth distinguishing from "fully" precisely because most things never reach "fully". "Inapplicable" means the row has nothing to collect at all, so "skip" stays a decision rather than doubling as "can't" |
| `HAS_AMOUNT_OPTIONS` (the three 物品 sections' `has_amount`) | yes, no — whether the row is counted at all. Defaults to no, since most rows are one-off things, and a row stored without the key reads as no; both amounts are drawn only while it says yes |
| `NG_RESET_OPTIONS` (the three 物品 sections' `ng_reset`) | yes, no — whether the NG reset clears a viewer's collect status and amount collected on the row. Defaults to yes, the commoner answer, and a row stored without the key reads as yes. The read view flags only the exception: "Won't Reset" at the end of a `no` row's line, nothing on a `yes` one |
| `ENEMY_STATUSES` (`enemies.beaten`) | to beat, beaten, cheesed, skip — "cheesed" is deliberately not folded into "beaten": it answers "do I still owe this one a fair fight?" |
| `QUEST_STATUSES` (`side_quests.done`) | to do, in progress, done, missed, skip — "missed" is not "skip": a missable quest that closed before I reached it is not a decision I made |
| `ENDING_STATUSES` (`endings.completion`) | not yet, reached, skipped — "skipped" is a decision, not an absence, so it is a value rather than a blank |
| `MOD_STATUSES` (`mods_and_tools.status`) | 常駐, to use, to play, played, won't — 常駐 is the always-on set |
| `MOD_KINDS` (`mods_and_tools.type`) | Mod, Tool |

`skills`, `collectibles`, `items` and `weapons_and_gear` share one spec built
by `_named_thing_fields(variant=…, collected=…, type_category=…)`: they differ
in those three arguments and nothing else. 技能 Skills takes none — a skill is
learned rather than collected, so a collect status on it would be a field
nobody could answer. `collected=True` adds the collect status, Amount, the
amount total, the amount collected and NG Reset together. The two amounts are
text, like the stat values ("12", "12 + DLC"), since there is no number field
type, and both are `shown_when` Amount is yes. Amount, the amount total and NG
Reset describe the game, so they are catalogue; the collect status and the
amount collected describe a run, so they are each viewer's own.


Registry helpers (`app/utils/note_sections.py`): `section_by_key`, `sections_for(owner_type)`, `label_for`, `kinds_for`, `locator_for`, `group_by_key`, `sections_by_scope`, plus the two derived key sets `PERSONAL_SECTIONS` and `CATALOG_SECTIONS`.
