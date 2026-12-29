# Notes: highlights and guides

Last verified: 2026-12-29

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

**The group order is the viewer's, not the rows'.** It is the viewer's own row
in `user_highlight_group_order`, served on the entry as `highlight_group_order`
(null for nobody signed in and for no order) and written whole through
[`PUT /api/me/highlight-group-order/{media_id}`](../../api/personal.md#my-highlight-group-order--apime).

- Groups follow the list; a name the list lacks renders after it in
  first-appearance order, and a listed name no row carries any more is ignored.
- When the entry turns JP the order is deleted for every account.
- The entry update does not take it.

**On the h-comic page** (`frontend/src/pages/detail/HComic.jsx`,
`HComicNotes.jsx`):

- A JP entry gets no Highlights card at all
  ([`owner_where`](structure.md#section-rules)).
- A row naming two female characters is drawn under both, and under each it
  lists the other female characters it names, not the group's own.
- Each group moves by the grip on its header (dragged, or ArrowUp / ArrowDown).
  The drop saves the order of the names on screen, which is how a name no row
  carries any more drops out of the list. The new order shows at once and every
  group handle is disabled until the save settles; a failed save puts the
  stored order back.
- Rows inside a group have no handle: they follow `sort_index`. Turning off
  **Group by female characters** reads them as one list, each once, with a grip
  apiece; turned back on, every group shows its rows in that order.
- The `names` inputs suggest the entry's cast by display name and accept any
  other name typed (Enter, a comma, the `Add "<name>"` row the suggestions end
  with, or leaving the field).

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

**On the h-game page** (`frontend/src/pages/detail/HGame.jsx`) the section
renders exactly as on a KR h-comic. An h-game has no cast, so the `names`
inputs offer no suggestions and take any name typed.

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
| `talents` | group → `kind` (free-text select; a path; top-level rows only), name → `title`, remark → `content`; `hierarchical`, `groupable_by = "group"`, `nested_groups`, `require_any = (("name",),)` |
| `builds_and_styles` | style → `kind` (free-text select), name → `title`, **stats** *(list: name, min_value, rec_value)*, then six lists of type, name, remark: **armor**, **accessories**, **weapons**, **consumables**, **talents**, **skills**; description → `content`, links → `links`; `groupable_by = "style"`, `loadout`; [suggestions](values.md#suggestions-from-another-section) |
| `team_composition` | name → `title`, **members** *(list: name, role 定位, build, description)*, description → `content`, links → `links` |
| `skills` | type → `kind`, name → `title`, description → `content`, links → `links` |
| `items` / `materials` / `collectibles` / `equipment` / `weapons` / `accessories` | see [The item and gear sections](#the-item-and-gear-sections); `groupable_by = "type"`, and on the last three `set_groupable_by = "set"` |
| `consumables` | group → `kind` (free-text select, suggested from `Consumable Group`), name → `title`, description → `content`, links → `links`, ng_reset *(as in [The item and gear sections](#the-item-and-gear-sections))*; `groupable_by = "group"`, `always_grouped` |
| `characters_guide` | group → `kind` (free-text select, suggested from `Character Group`), name → `title`, alias, description → `content`, **my_remark** *(label "My Remark", textarea; personal)*; `groupable_by = "group"` |
| `enemies` | tier → `kind` (free-text select, suggested from `Enemy Tier`), region, name → `title`, alias, description → `content`, beaten → `status` *(default `to beat`; personal, NG-reset)*, **my_remark** *(label "My Remark", textarea; personal)*; `groupable_by = "tier"` |
| `geography` | group → `kind` (free-text select, suggested from `Geography Group`; top-level rows only), name → `title`, description → `content`; `hierarchical`, `groupable_by = "group"`, `require_any = (("name",),)` |
| `endings` | name → `title`, completion → `status` *(personal)*, description → `content`, links → `links` |
| `mods_and_tools` | type → `kind`, name → `title`, developer, description → `content`, status → `status` *(personal, granted by `mod_status`)*; `groupable_by = "type"` |
| `guide_resources` | group → `kind` (free-text select, suggested from `Guide Resource Group`), name → `title`, description → `content`, links → `links`; `groupable_by = "group"`, `always_grouped` |
| `ng_flow` | name → `title`, description → `content`, **points** *(list: text)*, links → `links` |
| `ng_carried_over` / `ng_before_starting` | type → `kind` (free-text select), name → `title`, description → `content`, **points** *(list: text)*, links → `links`; `groupable_by = "type"` |
| the four `story_list_*` strands | order → `locator`, name → `title`, description → `content`, links → `links`; `hierarchical`, `require_any = (("order", "name"),)` |
| `side_quests` | see [支線任務 Side Quests](#支線任務-side-quests); `hierarchical`, `groupable_by = "type"`, `require_any = (("name",),)` |
| `saves` | number → `locator` *(placeholder "This save's slot number")*, name → `title`, checkpoint → `kind` *(`regular` / `main`, default `regular`)*, note → `content`, based_on *(free text, placeholder "Slot number it was copied from")*, choice_node *("At node": the item of the game's choice graph the save sits at)*; `require_any = (("number", "name"),)` |

The scalars with no column live in `fields`, beside the stat values and the
nested lists. Everything else has a column, which is what makes one JSONB
column enough.

### 支線任務 Side Quests

type → `kind` (free-text select, suggested from `Side Quest Type`; top-level
rows only), name → `title`, region, cautions ("注意事項 Cautions", textarea),
prerequisite, core_npc (text) and **other_npcs** (`names`), both suggested from
角色 Characters, **rewards** (list: text), remark → `content`, links → `links`,
done → `status` ("Status", default `to do`; personal, NG-reset).

### The item and gear sections

技能 Skills, 裝備 Gear, 武器 Weapons, 飾品 Accessories, 道具 Items, 素材 Materials
and 收集物 Collectibles share one spec built by
`_named_thing_fields(variant=…, collected=…, type_category=…, ng_reset=…, extra=…)`:
they differ in those arguments and nothing else.

| Field | Stored in | Notes |
| --- | --- | --- |
| type | `kind` | free-text select, suggested from the section's own category |
| name, description, links | `title`, `content`, `links` | |
| `variant` | `fields` | |
| `set` | `fields` | "套裝 Set", free text, optional; `equipment`, `weapons` and `accessories` only (`extra`) |
| `collected` | `status` | default `not collected`; personal, NG-reset |
| `has_amount` | `fields` | "Amount", `yes` / `no`, default `no`; `view_hidden` |
| `amount_total` | `fields` | "Total", text; shown when Amount is yes |
| `amount_collected` | `fields` | "Collected amount", text; personal, NG-reset; shown when Amount is yes |
| `ng_reset` | `fields` | "NG Reset", `yes` / `no`, default `no`; read only as "Resets on NG" on a `yes` row |

- Skills takes none of the arguments: a skill is learned rather than
  collected, so a collect status on it would be a field nobody could answer.
- `collected=True` adds the last five fields together.
- `ng_reset=False` (素材 Materials) drops the NG Reset field, and the NG reset
  leaves the row's collect status and amount collected alone: materials are
  spent and gathered again, so a new cycle clearing them would only lose the
  count.
- 消耗品 Consumables is in the 物品 card but not of this spec: it shares only the
  NG Reset field. Nothing on its rows is personal, so NG Reset there is a flag
  to read and the NG reset clears nothing.
- The two amounts are text, like the stat values ("12", "12 + DLC"), since
  there is no number field type.
- Amount, the total and NG Reset describe the game, so they are catalogue; the
  collect status and the amount collected describe a run, so they are each
  viewer's own.

### Open and closed vocabularies

**Open vocabularies declare no options and render as free text**: a `type`, a
`group` and a `tier` are the *game's* vocabulary, and a closed list would be
wrong by the second game. The closed ones read the same everywhere: all but
three are facts about my run rather than about the game, and the
exceptions, `HAS_AMOUNT_OPTIONS`, `NG_RESET_OPTIONS` and `MOD_KINDS`, are facts about the
game with only two possible answers:

| Vocabulary | Values |
| --- | --- |
| `COLLECT_STATUSES` (the six collected item and gear sections' `collected`) | not collected, collected, enough collected, fully collected, skip, inapplicable |
| `HAS_AMOUNT_OPTIONS` (their `has_amount`) | yes, no |
| `NG_RESET_OPTIONS` (their `ng_reset`) | yes, no |
| `ENEMY_STATUSES` (`enemies.beaten`) | to beat, beaten, cheesed, skip |
| `QUEST_STATUSES` (`side_quests.done`) | to do, in progress, done, missed, skip |
| `ENDING_STATUSES` (`endings.completion`) | not yet, reached, skipped |
| `MOD_STATUSES` (`mods_and_tools.status`) | 常駐, to use, to play, played, won't |
| `MOD_KINDS` (`mods_and_tools.type`) | Mod, Tool |

What the values mean:

- **Collect status** is a progression with the opt-out after it. "Collected" is
  a one-off thing that is simply had; "enough" and "fully" are about a thing
  collected in quantity, and are worth telling apart because most things never
  reach "fully". "Inapplicable" means the row has nothing to collect at all, so
  "skip" stays a decision rather than doubling as "can't". The read view draws
  no status on an inapplicable row; the edit form still shows it.
- **Amount** says whether the row is counted at all. It defaults to no, since
  most rows are one-off things, and a row stored without the key reads as no.
- **NG Reset** says whether the NG reset clears a viewer's collect status and
  amount collected on the row. It defaults to no, and a row stored without the
  key reads as no.
- **"Cheesed"** is deliberately not folded into "beaten": it answers "do I
  still owe this one a fair fight?"
- **"Missed"** is not "skip": a missable quest that closed before I reached it
  is not a decision I made.
- **"Skipped"** on an ending is a decision, not an absence, so it is a value
  rather than a blank.
- **常駐** is the always-on set.
