# Notes: suggestions, marks, mixed sections and validation

Last verified: 2026-12-16

## Suggestion categories

A free-text value can be offered suggestions from a `system_option` category
without being closed to them. A section names one for its `kind`
(`kind_category`, the OP and ED Song Type, and the Group of 彩蛋 Easter Eggs
— "Easter Egg Group", no seeded values) or for its link text
(`link_text_category`, Song Source); a structured field names one for itself
(`NoteField.option_category`). Seven fields do:

| Category | Field | Seeded values |
| --- | --- | --- |
| `Character Group` | 角色 Characters `group` | 商人, 重要NPC, 主角, 同伴, 可攻略, 反派 |
| `Collectible Type` | 收集物 Collectibles `type` | 重要物品 |
| `Item Type` | 道具 Items `type` | 重要道具, 任務道具 |
| `Weapon & Gear Type` | 武器&裝備 Weapons & Gear `type` | none |
| `Enemy Tier` | 敵人 Enemies `tier` | none |
| `Side Quest Type` | 支線任務 Side Quests `type` | 大支線, 小支線 |
| `Geography Group` | 地理 Geography `group` | none |

Seeded by migrations `n1o2tesrwk3` and (`Side Quest Type`) `s1q2uests345` with **no scope rows**, so game and h-game
both get them (`GET /api/options/{category}?scope=` treats a value with no
scope rows as offered everywhere). The editor renders such a field as a
`SuggestInput` over the category's values, which `NotesContext` fetches once
per page with the section-level ones; any value typed is stored as typed.

A `names` field may name a **`tag_category`** instead, and then its values
are tags of that category rather than suggestions: the H-Comic highlight
Label, above, is the one. `NOTE_TAG_CATEGORIES` collects them with the owner
types of their sections; they join `OPTION_CATEGORIES` and `TAG_CATEGORIES`,
never the common options, and `gated_tag_categories` withholds one whose
owners are all gated types a session cannot see. An import check
(`_check_tag_category`) keeps `tag_category` on a `names` field stored in
`fields`.

`NOTE_SUGGESTION_CATEGORIES` collects the field-level categories from the
registry, so the set is exactly what the registry names — a new one is a
registry edit. `NOTE_OPTION_CATEGORIES` is the wider set — the field-level
categories and the section-level ones (`Easter Egg Group`, `Song Type`,
`Song Source`) — unioned
into `OPTION_CATEGORIES`. Every one of them is a **common option**: a value
typed into a note field is stored as typed and never added to the category,
so the list grows only on the Add page. `COMMON_OPTION_CATEGORIES`
(`app/utils/credit_roles.py`, `/api/constants` `common_option_categories`)
is that wider set plus `Guide Source`, `Needs Work Note` and `Country`, and the admin Add / Modify / Delete
pages edit it under a **Common Options** sub-tab of System Option rather
than under Options, its picker grouped as Note Suggestion (the field-level
seven), Music, Guides and Notes, Needs Work and Studio & Publisher (the rows are ordinary
`system_option` rows, scoped by their category: see
[options/kinds.md](../../options/kinds.md#common-option-scopes)). A category with no value yet still shows in the
picker, because the constant rather than a row is what lists it. See
[options.md](../../options.md).

## Suggestions from another section

A field may instead suggest the names of the owner's rows in another section
(`NoteField.suggest_from`, a section key). 支線任務 Side Quests' `core_npc` and
`other_npcs` both name `characters_guide`, so a quest's NPCs are offered from
the game's 角色 Characters rows. Nothing is fetched for it: `NotesContext`
already holds every row of the owner, and builds `sectionTitles` —
`{section key: [distinct non-blank titles, in row order]}` — from them, which
`StructuredSection` reads through a context. A `text` field naming it renders
as a `SuggestInput` over those names; a `names` field hands them to
`NamesInput` in place of the cast. Both stay free text: a quest giver nobody
wrote a character row for is still named, and the value is a name rather than
a row id, so renaming or deleting the character leaves the quest as it was.
A viewer's own personal rows of a mixed source section are among the
suggestions, since they are among the rows the page holds.

## Personal values on catalogue rows (note marks)

Fourteen catalogue sections split: the **row** — the item, character, enemy,
side quest, ending, stat, song or mod — is catalogue, and some of its
**values** are each viewer's own.
The registry says which (`personal_values(section)` in
`app/utils/note_sections.py`):

| Section | Personal value (mark key) | Lives on the row as | Unmarked reads | Granted by | NG reset |
| --- | --- | --- | --- | --- | --- |
| 武器&裝備 `weapons_and_gear`, 道具 `items`, 收集物 `collectibles` | `collected` | `status` | `not collected` | — | yes, on rows whose `ng_reset` is yes |
| the same three | `amount_collected` | `fields.amount_collected` | absent | — | as above |
| 敵人 `enemies` | `beaten` | `status` | `to beat` | — | yes, every row |
| 角色 `characters_guide`, 敵人 `enemies` | `my_remark` (multi-line) | `fields.my_remark` | absent | — | no |
| 支線任務 `side_quests` | `done` | `status` | `to do` | — | yes, every row |
| 結局 `endings` | `completion` | `status` | null | — | no |
| 屬性&配點 `stats_and_points` | `my_value` | `fields.my_value` | absent | — | no |
| 模組&工具 `mods_and_tools` | `status` | `status` | null | `mod_status` | no |
| `op`, `ed`, `insert_songs`, `ost` | `status` | `status` | null | `music_status` | no |
| `music_status` (hidden) | `status` | `status` | `Not Done` | `music_status` | no |

A personal value is a `NoteField` with `personal=True` (plus `granted` and
`ng_resets`), or, for the two shapes with no field spec, a section with
`personal_status=True` (plus `status_granted`), whose `status` is the value
under the mark key `"status"`. Import-time checks (`_check_personal`) keep a
personal value a plain text, textarea or select field on a catalogue section: never
required, never nested, never what a row is grouped by, and `granted` /
`ng_resets` only on a personal one. `note_marks.py` checks at import that
every `granted` names one of `FEATURE_NAMES`. OP/ED 變動 does not split.

**Storage.** One row per account per note in `note_mark` (`values` JSONB,
`{key: value}`), `app/models/note_mark.py`. A mark left with no non-empty
value is deleted.

**Reads.** Every row `GET /api/notes`, `POST` and `PATCH` return is the
viewer's (`notes_out` / `note_out` in `app/services/domain/note_marks.py`):
each personal value is put back where it lives — the column, or
`fields[key]` — from the viewer's mark, else the value's `default`, else
null (a `fields` key with nothing to show is left out, and a `fields` left
empty reads null). The response shape is unchanged. What the row itself
holds in those places is never read. A value granted by a feature the viewer
lacks is null on the row and missing from `fields`; the sections listing
leaves the field out (`statuses`, `default_status` and the type-status keys
emptied for a personal status), so the viewer does not see it at all. A
logged-out visitor has no account, so no feature and no mark: it reads every
ungranted value's default.

**Writes.** A catalogue write never stores one: `validate_note_payload`
drops every personal value from the payload first (`drop_personal_values`),
so a key sent on `POST` / `PATCH` is ignored rather than refused, and its
option is not checked. The viewer's own values are written by
`PUT /api/notes/{note_id}/mark` and cleared by `POST /api/notes/ng-reset` —
see [API](../notes.md#api).

**Granted features** are asked through `has_feature(db, viewer, name)` in
`app/services/rbac/features.py`, `FEATURE_NAMES` = `quotes_memes`,
`favourites`, `music_status`, `mod_status`. It reads the account's own
switch - only a `user` or `super` account with it on holds one, so the
admin sees neither status - and it is the one place a switch is read from
([authorization/permissions.md](../../authorization/permissions.md#per-account-feature-switches)).

## Mixed sections

Thirteen catalogue sections are **`mixed`** (`NoteSection.mixed`,
`MIXED_SECTIONS`): beside the catalogue rows they hold each account's own
**personal rows**, in the same card and the same groups. They are 優點
`advantages`, 缺點 `disadvantages` and 優缺點 `double_edged` (see [Picking
the kind](#picking-the-kind)), 武器&裝備
`weapons_and_gear`, 道具 `items`, 收集物 `collectibles`, 敵人 `enemies`, 角色
`characters_guide`, 地理 `geography`, 配裝&流派 `builds_and_styles`, 隊伍組成
`team_composition`, 攻略資源 `guide_resources`, and `resources`, which is on
every owner type and not only games. An import-time check (`_check_mixed`)
keeps `mixed` to catalogue sections that are neither `singleton` nor
`one_per_kind`. `/api/notes/sections` serves it as `NoteSectionOut.mixed`.

A row's kind is **`note.personal`**, stored on the row because a mixed
section holds both and its scope cannot say which a row is. It is true only on
a personal row of a mixed section; a catalogue row, and a row of a
personal-scope section (personal by its section), carry false. Every row a
response returns carries it (`NoteResponse.personal`).

| | Catalogue row | Personal row |
| --- | --- | --- |
| Read by | everyone, a logged-out visitor included | its author alone — not another member, not a catalogue editor, not the admin |
| Written (`POST`) by | a viewer holding `manage.catalog`: `super`, any catalogue editor - never the admin, which holds no `manage.catalog` | any other signed-in viewer holding `self.personal_notes` |
| Edited and deleted by | `manage.catalog` (401 otherwise) | its author (404 to anyone else) |
| Reordered by | `manage.catalog`, the section's catalogue rows exactly | its author, its own personal rows exactly |
| Nests under | a catalogue row | a catalogue row, or its author's own personal row |

**The server picks the kind.** `_authorize_write` decides it from
`manage.catalog`, and nothing in the payload can: `NoteCreate.personal` is
read only in a `kind_choice` section (see [Picking the kind](#picking-the-kind)),
so elsewhere a `personal` key is ignored, and no write but
`PATCH /{id}/kind` ever changes the kind of a stored row. A personal row is never promoted into the
catalogue. A PATCH may move it only to another mixed section (422 "A personal
note may move only to a section that takes them."). The admin writes
no row of either kind: it holds neither `manage.catalog` nor
`self.personal_notes`.

**Order.** Within a section the catalogue rows come first, by `sort_index`,
then the viewer's personal rows, by `sort_index` (`_ordered`). The page draws
a section's groups — `groupable_by`, Resources' groups, a hierarchical
section's parents — in first-appearance order and keeps the response order
inside each, so a member's rows sit after the catalogue's within every group
and under every parent. A personal row with a group the catalogue lacks makes
a group after the catalogue's.

**Personal values work on both kinds.** A personal row's collected, amount
collected and beaten are the author's marks like a catalogue row's, written
through `PUT /{id}/mark` and cleared by the NG reset, which reaches the
caller's personal rows as well as the catalogue's.

### Picking the kind

優點, 缺點 and 優缺點 also set **`kind_choice`** (`NoteSection.kind_choice`,
served as `NoteSectionOut.kind_choice`; an import-time check keeps it to mixed
sections). In them the rules above change for a `manage.catalog` holder, which
writes **both** kinds and picks each row's: **personal unless it asks for a
public row**. Public is the catalogue kind, read by everyone.

- `POST` reads `NoteCreate.personal`: a `manage.catalog` holder gets the kind
  it names, personal when it names none. Any other writer gets a personal row,
  and asking for a public one is **401**. A personal row still needs
  `self.personal_notes`.
- `PATCH /{id}/kind` (`{"personal": bool}`) switches a row between the two and
  moves it to the end of its new kind. Only a `manage.catalog` holder may, and
  only on a row it wrote: a public row somebody else wrote is never taken into
  the caller's own list (**422**).
- `PATCH /reorder` renumbers the kind `NoteReorder.personal` names, personal
  when it names none.
- **The page groups each card by kind, Public first**: a Public heading over
  the public rows, then a Personal heading over the viewer's own. The add and
  edit forms show a Personal / Public choice to a `manage.catalog` holder,
  set to Personal on a new row; editing offers it on the editor's own rows -
  every personal row it reads, and a public row whose `author_id` is its
  `user_id` from `/api/auth/me`.
- **On Sheets the kind travels in a `public` column**, not `personal` - see
  [google-sheets.md](../../external-sources/google-sheets.md).

## Validation (`validate_note_payload`, `app/schemas/note.py`)

Runs on every POST and on the *merged* row of every PATCH. Raises `ValueError`, which the router turns into **422**. After check 4 it drops the row's personal values (`drop_personal_values`), so none of the checks below sees, counts or validates one. In order:

| # | Check | Message |
| --- | --- | --- |
| 1 | `owner_type` in `NOTE_OWNER_TABLES` (`OWNER_TABLES` and the five entities) | Unknown owner_type '…'. |
| 2 | `section` is a registry key | Unknown note section '…'. |
| 3 | Section's shape is a stored shape (not `external`) | Section '…' has its own table and is not stored as a note. |
| 4 | Owner type is in the section's `owners` | Section '…' does not apply to owner type '…'. |
| 5 | `links` only on a section that `takes_links`, each a titled link with a non-blank `url`. A bare URL string is read as a link with no title before this runs (`NoteBase`), and a link with any key but `text` and `url` is refused by the request schema itself (`LinkPair`, `extra="forbid"`) | Section '…' takes no links. / Section '…' links link N needs a URL. |
| 5a | If `kind` given and the section declares neither a `kind_category` nor `kind_is_group`: section has kinds for this owner, and the value is one of them. A `kind_category` makes `kind` free text — the category only suggests; `kind_is_group` makes it a free-text group name (Resources, 彩蛋), which a `kind_category` beside it only suggests | Section '…' takes no kind for owner type '…'. / '…' is not a valid kind for section '…'. |
| 6 | If `status` given: section has statuses, and the value is one of them | Section '…' takes no status. / '…' is not a valid status for section '…'. |
| 7 | `desc_required` for this owner ⇒ stripped `content` non-empty | Section '…' requires content. |
| 8 | `locator_required` ⇒ stripped `locator` non-empty | Section '…' requires a locator. |
| 9 | Emptiness, by shape: `name_links` needs content or title or links (a group alone is nothing); `name_entries` needs a title or at least one entry ("Section '…' needs a name or an entry." — a named bookmark with neither a name nor a single entry is nothing); `episode_text` needs content or locator; `music_track` needs any of content/title/locator/links (kind alone never counts, since OP and ED default it to `normal`, and the status is personal); `music_status` needs a kind ("Section '…' needs a kind: one of ….") and takes nothing else ("Section '…' takes no '…'."); every other shape needs content or links | Section '…' note is empty. |

**An already-empty row stays editable.** A song, or a structured row, whose only value was a personal one is empty in the catalogue once that value is somebody's mark. A PATCH of such a row passes `allow_empty` (`catalogue_empty` on the stored row) and skips the emptiness refusal of those two shapes; a PATCH can still never empty a row that says something.

A `structured` section takes none of this path: check 4 is followed by the nesting rule (a flat section refuses a `parent_id`) and then by `_validate_structured`, which returns. Checks 5 to 9 are per-shape, and a structured section's equivalents live in its spec — see [Structured sections](structure.md#structured-sections). A non-structured section given a `fields` payload is refused outright ("Section '…' takes no structured fields.").

Singleton and one-per-kind uniqueness are **not** here — they need a query, so `_reject_second_singleton` in `app/routers/note.py` does them (422 "This owner already has a '<section>' note." / "This owner already has a 'music_status' note for 'op'."). No registry section is a `singleton` at present; the check is generic and `music_status`'s `one_per_kind` shares it. The same goes for `owner_where`: `_require_owner_where` reads the owner row and answers 422 "Section '…' applies only where region is KR." on POST and on the merged row of a PATCH, so a row cannot be moved onto a JP entry either. And for a `choice_node` field: the schema checks only that the value is a uuid, and `_require_choice_nodes` checks that it names an item of the note's own game (`node_of_game` in `app/services/domain/game_choice.py`), answering 422 "At node must be a node of this game's choice graph." It runs on every POST, but on a PATCH only when the PATCH sends `fields` with a value different from the stored one (or moves the note to another owner), so a save whose stored link names a point this machine lacks can still be edited otherwise. The router stores the value canonical - `str(uuid)`, lowercase, no whitespace - and a blank value removes the key from `fields` without being checked.
