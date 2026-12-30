# API: notes

Last verified: 2026-12-30

## Note — `/api/notes`

Structured commentary on any owner: one row per bullet, linked resource or
episode comment. This is the only storage for them — there is no `notes` JSONB
column on any media table. Reads are public.

**Owner.** A media entry, one of the three grouping tiers, or one of the five
entities - `studio`, `publisher`, `person`, `character`, `identity`. An entity
takes only the `remark`, `personal_notes` and `resources` sections; any other
is refused as not applying to that owner type (422).

**A hidden owner** answers **404 "Owner not found."** on the read and on every
write.

- A label-hidden entry is hidden, and so is a collection, franchise or series hidden by its own labels or by a group above it.
- An entity owner is visible when it exists, the viewer holds its view permission (`view.studio`, `view.publisher`, `view.person`, `view.character`; an identity answers to `view.character`) and `shared_record_visible` passes.
- A write resolves the tier or entity type from the id, never from the payload's `owner_type`. A claimed entity `owner_type` is only ever used to refuse, so a missing id, or an id of another kind of entity, is 404.

**Who may write** — "By scope" below — is the section's `scope`
([authorization/writes-and-notes.md](../authorization/writes-and-notes.md#note-scope);
[catalogue.md](../catalogue.md) lists every section's scope):

- **`catalog`**: `manage.catalog`.
- **`personal`**: `self.personal_notes`, which the `admin` account does not hold - its creates, edits and reorders there are **401**. A row is edited, reordered and deleted only by its author; another account's row is **404** to everyone, the `admin` account included. The six highlight sections and 下周目目標 (`ng_goals`) are personal.
- **mixed** (`mixed: true`): decided by `manage.catalog`. Its holders - `super` as seeded - write, edit and reorder the catalogue rows (**401** for anyone else, the `admin` account included). Every other account holding `self.personal_notes` writes its own personal rows, which only it edits, deletes, reorders, marks and nests under (**404** to anyone else).
- **`kind_choice`** (優點, 缺點, 優缺點): a mixed section where a `manage.catalog` holder chooses the kind of each row.

| Method   | Path           | Auth   | Description                                                                                                                                       |
| -------- | -------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET` | `/sections` | Public | The section registry resolved for one owner type, in display order. |
| `GET` | `""` | Public | Every note for one owner, ordered the way the page renders them. |
| `POST` | `""` | By scope | Create (201). |
| `PATCH` | `/reorder` | By scope | Rewrite `sort_index` for one section of one owner. |
| `GET` | `/tag-values` | Public | A tag field's picker. |
| `POST` | `/rename-group` | By scope | Rename one group of one section of one owner, once. |
| `PATCH`  | `/{note_id}/kind` | `manage.catalog`, own rows | Switch a row of a `kind_choice` section (優點, 缺點, 優缺點) between personal and public. Body `{"personal": bool}`; the row moves to the end of its new kind. 401 without `manage.catalog` (or, to personal, without `self.personal_notes`); 422 on a section without `kind_choice` or a row somebody else wrote; 404 on another account's personal row. |
| `PATCH` | `/{note_id}` | By scope | Partial update. |
| `DELETE` | `/{note_id}`   | By scope | Delete, **204 No Content**. Asks the author rule and then the section's write capability, as a `PATCH` does; a row in a section the registry no longer knows is deletable by a `manage.catalog` holder. Not recorded in Data History. Every account's note marks on the row go with it.        |
| `PUT` | `/{note_id}/mark` | `self.personal_notes` | Set or clear the caller's own personal values on one catalogue row. |
| `POST` | `/ng-reset` | `self.personal_notes` | Start a new cycle of one owner for the caller. |

**`GET /sections`**

- Required param: `owner_type`. With a game's `owner_id`, [its own sections](../systems/notes/custom-sections.md) are listed too (`custom: true`); a hidden game is 404.
- 400 on an unknown one, and on a gated type the viewer cannot see (`h-comic`, `h-game` or `hentai` outside `unrestricted`).
- Each section carries its `scope` (`catalog` or `personal`), which says who may write it, and `mixed` (`true` on the seventeen catalogue sections that also hold each viewer's own personal rows).

**`GET /api/notes`**

- Required params: `owner_type`, `owner_id`.
- Catalogue sections for everyone; personal sections only the viewer's own rows, and none for a logged-out viewer.
- A mixed section returns its catalogue rows and then the viewer's own personal rows (`personal: true`), each kind by `sort_index`.
- There is no parameter that reads another account's personal notes, the admin's included.

**`POST /api/notes`**

- Body: `NoteCreate`.
- In a mixed section the server picks the row's kind, never the payload (a `personal` key is ignored): a caller holding `manage.catalog` writes a catalogue row, any other caller holding `self.personal_notes` a personal row.
- In a `kind_choice` section (優點, 缺點, 優缺點) a `manage.catalog` holder gets the kind `personal` names, personal when it names none, and any other caller asking for `personal: false` is 401.
- 422 on a payload the registry rejects, on a catalogue row nesting under a personal one or a row nesting under another account's personal row, on a second row in a singleton section, or on a second `music_status` row for the same anime and `kind`.
- `sort_index` defaults to the end.

**`PATCH /reorder`**

- Body: `NoteReorder`.
- 400 unless `ordered_ids` names exactly that section's notes, each once - in a personal section, exactly the caller's own; in a mixed section exactly its catalogue rows for a `manage.catalog` holder and exactly the caller's own personal rows for anyone else.
- In a `kind_choice` section the body's `personal` names the kind renumbered (personal when absent), so an editor sends its public and its personal rows separately.

**`GET /tag-values`**

- Required params: `section`, `field`.
- Every value of the field's `tag_category` the viewer may see, as `[{value, count}]`, `count` the rows of that field naming the value - every account's rows, numbers only - most first, then by value.
- 404 for a field that is not a tag field, and for a section whose every owner type is a gated type the viewer cannot see.
- Declared before `/{note_id}`.
- The one tag field is the H-Comic highlight Label (`h_comic_highlights`, `label`).

**`POST /rename-group`**

- Body `{"owner_type", "owner_id", "section", "from", "to"}`; both names are trimmed.
- Every row filed under `from` is filed under `to`, in one transaction, and renaming onto an existing group merges the two.
- The group is `kind` on Resources, the `groupable_by` field's column on a section with one (on a hierarchical section, top-level rows only), and one name of the `group_by` names list on a section with one - replaced in each row's list, a repeat dropped, and in the caller's own stored group order.
- On a `nested_groups` section both names are whole paths, and the groups inside `from` keep the rest of theirs.
- Only rows the caller could edit one by one change: every row of a catalogue section; in a mixed section the catalogue rows for a `manage.catalog` holder plus the caller's own personal rows; in a personal section the caller's own rows.
- `from` equal to `to` changes nothing.
- Returns `{"renamed": n}`, the rows changed.
- 400 unknown `owner_type` or section; 401 a caller who may not write the section; 404 owner not visible; 422 a section with no groups, a blank `from` (the nameless group has no stored name) or `to`, or a `to` outside a closed vocabulary.

**`PATCH /{note_id}`**

- Body: `NoteUpdate`, validated as the row *will* be, so a partial update cannot land on an invalid combination.
- A PATCH that changes `section` without sending `sort_index` puts the row at the end of its new section.
- A personal row of a mixed section is edited only by its author, may move only to another mixed section (422 otherwise), and never changes kind.

**`PUT /{note_id}/mark`**

- Body `{"values": {key: value | null}}`: each key is one of the row's personal values (a personal field's key, or `status` for a section-level personal status); a value sets it, `null` or blank clears it, a key not named is left alone.
- Returns the `NoteResponse` as the caller now reads it.
- **401** without the permission and for a value granted by a feature the caller lacks; **404** for a missing note or an owner the caller may not see - an entry, a group or an entity (person, studio, publisher, character, identity) alike, checked before any 422; **422** for a key that is not personal on the row's section, or a value outside its vocabulary.

**`POST /ng-reset`**

- Body `{"owner_type", "owner_id"}`.
- Clears, from the caller's own marks only, `collected` and `amount_collected` on every item and gear row whose `ng_reset` is `yes` (a row without one reads `no`; 素材 Materials has none and is never cleared), `beaten` on every 敵人 row and `done` on every 支線任務 row.
- Returns `{"cleared": n}`, the number of the caller's marks changed.
- 400 unknown `owner_type`, 401 as above, 404 when the owner is not visible - an entry, a group or an entity alike - or is an entity of another type than `owner_type` names.

### Personal values on catalogue rows

Some catalogue rows carry values that are each viewer's own - `collected` on a
item or gear row, `beaten` on 敵人, `status` on a song list. Every one is listed, with
its default, in [systems/notes/values.md](../systems/notes/values.md).

- Every `NoteResponse` - from the list, a create, a PATCH or a mark - carries the **viewer's own** value in the place the field lives (`status`, or `fields[key]`), or the field's default when the viewer has none, else `null` / the key absent.
- A value granted by a feature the viewer lacks is `null` / absent.
- A catalogue `POST` / `PATCH` ignores a personal value it is sent: it is neither stored nor checked. `PUT /{note_id}/mark` writes it.

### Note responses

`NoteResponse` carries `personal`: true on a personal row of a mixed section -
always the viewer's own - and false on every other.

`NoteSectionOut` is one resolved registry entry:

- `key`, `shape`, `label`, `kinds`, `locator_placeholder`, `locator_required`, `singleton`, `desc_required`
- `scope` — `catalog`, `personal`, or `null` for quotes and memes; `mixed`; `kind_choice`
- `takes_links` — an `episode_text` section whose rows also carry links (`op_ed_changes`)
- `move_targets` — `[{key, label}]`, the sections a row can be moved straight to by a PATCH of `section`: the owner's other `quick_move` sections in the same card, `[]` elsewhere
- `owner_where` — `{owner column: [allowed values]}`, `{}` for none
- `hidden` — no card of its own

A structured section adds:

- `fields`, `require_any`, `hierarchical`
- `group_by` — the `names` field the read view groups by, or `null`
- `groupable_by` — the `select` field the reader may toggle a one-group-per-value view on, or `null`. On a `hierarchical` section only a top-level row may carry it, and a child carrying one is a 422 "Only a top-level row carries a group."
- `nested_groups` — the `groupable_by` value is a group path (`A > B`), stored in that one form whatever spacing or `＞` a POST or PATCH sends
- `loadout` — the section's lists read as one build
- `set_groupable_by` — a free-text field the reader may group by instead (裝備, 武器 and 飾品's `set`), or `null`

On a field:

- `type` may be `names`, a list of strings stored under `fields[key]`, or `choice_node`, the uuid of an item of the owner game's choice graph - of any type, in any group - also under `fields[key]`. A value naming another game's item, or none, is a 422 on POST and PATCH.
- `option_category`, on a free-text `select`, is the option category suggesting its values; `suggest_from`, on a `text` or `names` field, the key of a section whose rows' names (`title`) the page suggests; `suggest_kind_from`, the key of a section whose rows' types (`kind`) it suggests, also on a field of a list. Suggestions only: the value stays free text.
- `personal` — the value is the viewer's own; `granted` — the feature it is behind, or `null`; `ng_resets` — the NG reset clears it

The music-group fields:

- `link_text_category` — the option category suggesting a link's title
- `kind_category` — `kind` is free text suggested from this option category
- `kind_is_group` — `kind` is a free-text group name the card draws a heading per (Resources and 彩蛋 Easter Eggs); beside a `kind_category` the category only suggests the group
- `default_status`; `one_per_kind` — one row per owner and `kind`
- `type_status_section` / `type_statuses` / `type_status_default` — the section holding this list's status row, keyed by this section's key as `kind`, with that status's vocabulary and default

And the section's own personal value: `personal_status` (its row's `status` is
the viewer's own, mark key `status`) and `status_granted`. A value granted by
a feature the viewer lacks is not listed: its field is left out, and a
personal status's `statuses` and `default_status` are empty, as are a song
list's `type_status_section` / `type_statuses` / `type_status_default`.

### What a note write checks

`links` on `NoteCreate` / `NoteUpdate` / `NoteResponse` is a list of titled
links, `{"text": str | null, "url": str}`, on every section: `text` is the
link's optional title. A bare URL string in a request is read as a link with
no title, so it is stored - and read back - as `{"text": null, "url": ...}`.
A link with a blank `url` or a key other than those two is a 422, and so is
any link on a section that takes none (`Section '…' takes no links.`).

A section with `owner_where` refuses a row on any other owner with **422**, on
`POST` and on the merged row of a `PATCH`: `h_comic_highlights` is
`{"region": ["KR"]}`, so a JP h-comic takes no highlights.

A field naming a `tag_category` (the H-Comic highlight Label) takes a list of
labels under `fields`. `POST` and `PATCH` resolve each against the category,
store it as the category spells it, and create a label the category does not
hold, after every check, so a refused save creates none.

**The registry is the contract.** `app/utils/note_sections.py` is the single
authority on what a section is; `/sections` is how the frontend learns it, so
the page names no section keys of its own. `label`, `kinds`,
`locator_placeholder` and `desc_required` arrive already resolved for the
requested owner — on `highlight_episodes`, manga reads "神回", "Chapter(s), e.g.
ch 6" and an empty `kinds`, where TV and cartoon read the defaults plus the
神回/神片段/神篇章 dropdown — so the client needs no per-owner branching.

### Ordering

A listing sorts by the section's position in the registry first, then
`sort_index` within it, which is exactly the page's render order.

`/reorder` is declared **before** `/{note_id}`: FastAPI matches in declaration
order, so the dynamic route would otherwise swallow `reorder` as a note id.
`ordered_ids` must
name exactly that section's notes, which is what keeps a partial list from
quietly renumbering half a section, and must not name one twice — set equality
alone would accept `[a, a, b]` and let the later position win. So a
hierarchical section, whose drag moves a row only among its own siblings,
sends its whole tree flattened depth-first with the move applied. That also
leaves `sort_index` ascending in the order the page draws.

---

## Note Section Marks — `/api/note-section-marks`

`app/routers/note_section_marks.py`. Which note sections of a game or h-game
hold no rows, for the Modify page's Mark empty sections
([systems/notes/groups.md](../systems/notes/groups.md#not-needed-sections)). It writes nothing:
the marks are written by the media entry's own save (`not_needed_sections` on
`PUT` and `PATCH /api/game/{id}` and `/api/h-game/{id}`) and read from its
response. It needs `manage.catalog` (401 otherwise). `{media_type}` is
`game` or `h-game`; any other is **400**. A media entry that does not exist,
or an h-game the caller's access mode cannot see, is **404** `Media entry not
found.`

| Method | Path | Returns |
|---|---|---|
| `GET` | `/{media_type}/{entry_id}/empty` | `{sections: [key]}`: every section that holds no rows - no catalogue row, no account's personal row, and for Quotes and Memes no quote or meme of the game - in display order, marked already or not. |
