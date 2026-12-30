# Notes: shapes and structured sections

Last verified: 2026-12-30

## Shapes

A shape names which columns a section uses. Declared as constants at the top of `app/utils/note_sections.py`; the eight stored ones are collected in `STORED_SHAPES`.

| Shape | Columns used | Rule of thumb |
| --- | --- | --- |
| `text` | `content` | A plain bullet. |
| `text_links` | `content`, `links`, optional `locator` | A body *and* its sources. |
| `episode_text` | `locator`, `content`, `kind` where declared, `links` where the section `takes_links` | Anchored to an episode/chapter. |
| `name_links` | `title`, `links`, and `kind` where the section is `kind_is_group` | A named resource, optionally filed under a group. |
| `name_entries` | `title`, `entries` | A named list whose items are each a line of text **or** a labelled link, in one ordered array. **Currently owned by no section** — the [component](section-components.md#section-components-frontendsrcpagesnotessections) and its rows stay. |
| `music_track` | `title`, `status`, `locator`, `links`, `content`, and `kind` where the section declares a `kind_category` | One song, whichever list it is in — OP, ED, insert song or OST. |
| `music_status` | `kind`, `status` | How far one whole song list of an anime has got. One row per `(owner, kind)`, never rendered as a card of its own. See [Music](section-components.md#music). |
| `structured` | *(whatever its `fields` spec names)* + `fields` | The registry-driven shape. The SECTION declares an ordered field spec instead of the shape naming fixed columns, so a section that grows a field is a registry edit rather than a new component and a migration. See [Structured sections](#structured-sections). |
| `external` | *(none — its own table)* | `quotes` → `quote` table, `memes` → `meme` table. Never a `note` row; `validate_note_payload` rejects writes to it. |

## Structured sections

`structured` is the one shape that does not name its own columns. The section declares an ordered **field spec** — `NoteSection.fields`, a tuple of `NoteField` — and one component (`frontend/src/pages/notes/sections/StructuredSection.jsx`) and one validator (`_validate_structured`, `app/schemas/note.py`) serve every section that uses it. The game guide sections need a dozen different field sets; a component and a validator apiece would be a dozen near-identical files.

**Where a value is stored is the spec's business.** A field naming a `column` reads and writes that column at the top level of the payload; a field naming none lives at `fields[key]`.

| `NoteField` | Meaning |
| --- | --- |
| `key` | Its key in the `fields` blob, and its identity in `require_any`. Unique within the section. |
| `label` | What the form and the read view call it. |
| `type` | `text`, `textarea`, `select`, `links`, `list`, `names` or `choice_node` - see [Field types](#field-types). |
| `column` | One of `locator`, `kind`, `status`, `title`, `content`, `links`, or `None` to store in `fields`. No two fields of one section may claim the same column. |
| `options` | The values a `select` accepts. **A select with no options is free text** — the guide sections' type, group and tier are open vocabularies stored in the columns a closed dropdown would use. |
| `required` | This field alone may not be blank. |
| `default` | What a **new** row starts this field on. Only ever on a `select` with options, and the value has to be one of them; tests assert both. A defaulted field is **excluded from the emptiness check** (see [Validation](#validation)). |
| `item_fields` | For `list` only: the shape of one nested row. |
| `quick_edit` | Render an inline editor in the read view, saving on blur without opening the row, with − and + to step a number. For a value that changes while playing rather than while writing. |
| `placeholder` | Overrides the label in the input. |
| `option_category` | The `system_option` category whose values the editor suggests. Only on a `select` declaring no `options`; the value stays free text. See [Suggestion categories](values.md#suggestion-categories). |
| `suggest_from` | The key of another section whose rows' names (their `title`) the editor suggests. Only on a `text` field or a `names` field stored in `fields`. See [Suggestions from another section](values.md#suggestions-from-another-section). |
| `suggest_kind_from` | The key of a section whose rows' types (their `kind`) the editor suggests; its own section's key offers what its other rows carry. On a free-text `select` or `text`. See [Suggestions from another section](values.md#suggestions-from-another-section). |
| `shown_when` | `(field key, value)`: the field is drawn only while that field of the same row holds that value. See [What is drawn when](#what-is-drawn-when). |
| `view_hidden` | The read view does not draw the field; it only steers others (the item and gear sections' `has_amount`). |
| `view_labels` | `((value, label), ...)`: the read view draws the field only while it holds one of these values, as that label. See [What is drawn when](#what-is-drawn-when). |
| `view_named`, `view_accent` | The read view's tag starts with the field's label; it is a brand tag, filled in light and outlined in dark. For 屬性&配點's thresholds, bare numbers otherwise. |
| `personal`, `granted`, `ng_resets` | The value is each viewer's own. See [Personal values](values.md#personal-values-on-catalogue-rows-note-marks). |

All are served on `NoteFieldOut` (`shown_when` as `{field, value}`, `view_labels` as `{value: label}`).

### Field types

- **`links`** holds titled links and is always the `links` column: an import-time check refuses a links field stored anywhere else.
- **`names`** is a list of free-text, non-empty strings stored in `fields`, never in a column. They are names, not character ids: the editor may suggest the characters cast on the entry, but any string is accepted, and renaming a character does not rewrite a row that named it.
- **`choice_node`** (`FIELD_CHOICE_NODE`) is the uuid of one item (a block, a choice or a condition, in any group) in the owner game's choice graph, stored in `fields`, never in a column. The editor offers that game's items and the read view shows the item's title. It is the one field type that names a row outside `note` - see [Game choices](../game-choices.md#the-save-link).
- **`list`** is never column-backed, because no column can hold a list of rows. A single item field makes it a list of texts (the NG 多周目 `points`).

### What is drawn when

- A `shown_when` field follows its steering field in the form and on the read view; a blank steering field reads as its `default`. It is display only: a hidden field keeps what it stores, so turning the steering field back brings the value back. The steering field must be a closed `select` of the same section and the value one of its options (`_check_shown_when`, at import).
- `view_labels` is for a field whose usual value says nothing and whose exception is worth a flag: NG Reset reads "Resets on NG" at the right end of a `yes` row's line and nothing on a `no` one (a blank reads as the `default`, `no`). Only on a closed `select`, naming its options (`_check_view_labels`, at import). The form still offers every option.

### Section rules

These sit on the section rather than on a field, and are published on `NoteSectionOut`.

- **`require_any`**: groups of keys where at least one must be filled (an entry needs an order number *or* a name, and may have both).
- **`hierarchical`**: rows may carry a `parent_id` and render as a tree. A flat section refuses a parent outright.
- **`group_by`**: names one of the section's `names` fields. The read view draws one group per name, and a row naming two appears under both. Display-only; naming anything but a `names` field of the same section fails the import.
- **`groupable_by`**: names one of the section's `select` fields. The read view draws one group per value, in the order each value first appears, with the rows carrying none in a trailing group. Checked at import (`_check_groupable_by`); on a `hierarchical` section the field must also be column-backed.
- **`always_grouped`**: a `groupable_by` section with no toggle and no flat view - always drawn grouped, whatever the browser remembered, its rows moved within their groups. Without a `groupable_by` it fails the import (`_check_always_grouped`).
- **`nested_groups`**: the `groupable_by` value is a path, `攻擊系 > 蓄力系`, and the grouped view draws each group inside the one above it: a group's own rows, then its groups. A group exists only while a row is filed in it or under it. The router stores a path one way however it was typed (`canonical_group_path`: `>` or `＞`, any spacing, blank levels dropped). A group moves among the groups of its own level only, taking its groups along, and renaming it renames the paths inside it. Needs a `hierarchical` section with a `groupable_by` (`_check_nested_groups`, at import). 天賦 Talents is the one.
- **`loadout`**: the section's lists read as one build rather than a table each (配裝&流派). Display-only.
- **`set_groupable_by`**: names a free-text `text` field stored in `fields` (the 套裝 Set of 裝備, 武器 and 飾品) the reader may group by instead of `groupable_by`. That view draws the rows with no value first, grouped by `groupable_by`; then one group per value, in the order each first appears; then the rows carrying neither. A way of reading only: nothing is stored and nothing moves there. It needs a flat, toggled `groupable_by` section (`_check_set_groupable_by`, at import).
- **`owner_where`**: limits a section to some owners of its types, as `{owner column: allowed values}`. The router refuses a row on any other owner (422, `_require_owner_where` in `app/routers/note.py`, after the owner is known to be visible) and the page renders no card for it.

**Which sections group by what.** Every game section with an optional, free-text bucket names it:

| Grouped by | Sections |
| --- | --- |
| `type` | 玩法系統 Gameplay Systems, 操作 Controls, 職業 Classes, 技能 Skills, the item and gear sections but 消耗品, the two typed NG 多周目 sections, 支線任務 Side Quests, 模組&工具 Mods & Tools |
| `group` | 天賦 Talents |
| `style` | 配裝&流派 Builds & Styles |
| `group`, always grouped | 角色 Characters, 消耗品 Consumables, 地理 Geography, 攻略資源 Guide Resources |
| `tier` | 敵人 Enemies |

存檔 Saves does not: its checkpoint defaults to `regular`, so every row has one and it is a property of the save rather than a bucket.

**The Group by toggle.** Both kinds of grouping carry one in the card header, named after the field (*Group by type*), on by default and remembered per section in the reader's browser. Turned off, the rows read as one flat list. On a `group_by` section that list is where rows are reordered, since a row in two groups cannot be moved within one of them without moving in the other.

**Where the group order is kept.** A `group_by` section's is the viewer's own ([H-Comic highlights](highlights-and-guides.md#h-comic-highlights-h_comic_highlights)). A `groupable_by` section's is stored nowhere: the groups follow the rows' `sort_index`, so moving a group, or a row within one, saves the whole section's row order through `PATCH /api/notes/reorder`.

**A section both `hierarchical` and `groupable_by`** (地理 Geography, 支線任務 Side Quests, 天賦 Talents) groups its **top-level rows** and draws each one's subtree beneath it. Only a top-level row carries a value: one on a row with a `parent_id` is refused (422 "Only a top-level row carries a group."). It is checked on the row as it will be, so a PATCH that reparents a grouped row must clear its group in the same request.

### Renaming a group

A group's name is a value stored on each of its rows, so a named group's header carries a rename control (for a viewer with a row of that group to edit) that renames it once rather than row by row. [`POST /api/notes/rename-group`](../../api/notes.md#note--apinotes) holds what it rewrites, whose rows, and its refusals.

- It renames exactly the rows the caller could edit one by one, so a member renaming a group shared with the catalogue moves only its own rows into the new name.
- On 地理 Geography only top-level rows are rewritten, since nothing reads a child's.
- On a `group_by` section the name is renamed in the caller's own group order too, keeping its place.
- Renaming onto a name another group already has merges the two. The nameless group has no stored name and cannot be renamed, and a closed vocabulary (模組&工具's Mod / Tool) refuses a name outside it.

### Why one JSONB column

Most of what the structured sections need already has a column — a name is `title`, a description is `content`, a dropdown is `kind` or `status` — so `fields` carries only the leftovers and the nested lists. A column per field would put a dozen mostly-blank columns on a table all twelve owner types share, and those columns are also the Google Sheets Note tab; the nested lists would need JSONB regardless. The cost, stated plainly: the leftover scalars have no database-level type and no column to filter on. The values most worth filtering (a beaten status, a completion status) are each viewer's own and live in `note_mark`, not on the row.

### Validation

**A defaulted field cannot be what makes a row worth storing.** A value that is
always set would make every row non-empty, so an untouched draft with a
prefilled collect status would save itself as a row saying nothing (the
`music_track` shape says the same about `default_kind`). The emptiness check
therefore counts only the fields with no `default`. That is about which fields
count, not about whether the value was touched, so choosing "skip" and filling
in nothing else is refused too. A test asserts no section defaults *every*
field it has, since one that did could never be saved at all.

`_validate_structured` replaces the per-shape rules rather than adding to them: a structured section's `kind` and `status` are checked against its spec, not against `kinds` / `statuses`. In order:

1. Every blob key is declared.
2. Every column no field claims is empty; otherwise a value would be stored where no editor can reach it.
3. Each field matches its type and its options (a `names` value must be a list of non-empty strings; a `choice_node` value must be a string that parses as a uuid).
4. Each `required` field is filled (an empty `names` list counts as blank).
5. Each `require_any` group has one.
6. The row as a whole says something.
7. On a section both hierarchical and groupable, a child carries no group.
