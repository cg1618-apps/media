# Data model: notes, quotes, memes and resources

Last verified: 2026-12-16

## Notes, quotes and memes

### `note`

One note item - one bullet, one linked resource, one episode comment - on any
owner (a media entry, a grouping tier or an entity). Model: `Note` (`app/models/note.py`). Which columns a row uses is decided by
its section's *shape* in `app/utils/note_sections.py`
(see [options.md - Note sections](../options/note-sections.md#note-sections-apputilsnote_sectionspy)).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `media_id` | UUID | yes | | FK `media.system_id` ON DELETE CASCADE, indexed - set when the owner is one of the twelve media types |
| `collection_id` / `franchise_id` / `series_id` | UUID | yes | | FK to the matching tier table, ON DELETE CASCADE, indexed - set when the owner is a grouping tier |
| `studio_id` / `publisher_id` / `person_id` / `character_id` / `identity_id` | UUID | yes | | FK to `studio`, `publisher`, `person`, `character` and `character_identity`, ON DELETE CASCADE, indexed - set when the owner is an entity. An entity owns only the `remark`, `personal_notes` and `resources` sections. `ENTITY_NOTE_COLUMNS` (`app/models/note.py`) maps each owner type to its column |
| `author_id` | UUID | yes | | FK `users.id` ON DELETE SET NULL, indexed. Who wrote the row; null once its author's account is deleted - see [`note`, `quote` and `meme`: who wrote it](../data-model.md#note-quote-and-meme-who-wrote-it) |
| `section` | String | yes | | Key in NOTE_SECTIONS, indexed |
| `personal` | Boolean | **no** | false (server default) | A personal row of a mixed section (`NoteSection.mixed`): one account's own, read and written by its `author_id` alone, beside the section's catalogue rows. False on a catalogue row and on a row of a personal-scope section, which is personal by its section. Set by the server on create from `manage.catalog`; nothing changes it after. A catalogue row may not nest under a personal one (the router refuses it). In a section with `kind_choice` (優點, 缺點, 優缺點) its writer picks it, and an editor may switch it on a row it wrote |
| `parent_id` | UUID | yes | | FK `note.system_id` ON DELETE CASCADE, indexed. The row this one nests under, for a section the registry marks `hierarchical`; unbounded depth. In a mixed section, deleting a catalogue row first moves members' personal rows under it to the top level, so the CASCADE takes only catalogue rows. A child is kept in its parent's owner and section by the router, not by the database - a CHECK cannot read another row. |
| `locator` | String | yes | | Where in the work: episode, chapter, scene, timestamp, or a question's source. The section supplies the label and whether it is required. |
| `kind` | String | yes | | Only where the section declares `kinds`, a `kind_category` (free text - an OP or ED's Song Type) or `kind_is_group` (free text - a Resources row's group). On a `music_status` row, the song list it is about (`op`, `ed`, `insert_songs`, `ost`) |
| `status` | String | yes | | The second dropdown's column. On every section whose status is a viewer's own - the song lists, `music_status`, and the structured `collected` / `beaten` / `completion` / mods `status` / side quests' `status` - it is never stored and stays null: the value lives in [`note_mark`](#note_mark) and each read fills the column with the viewer's own |
| `title` | String | yes | | Name half of `name_links` / song name of a `music_track` row |
| `content` | Text | yes | | Body |
| `links` | JSONB | yes | | List of titled links, `{"text": str or null, "url": str}` - the text an optional title - on every section that takes links (`note_sections.takes_links`). One shape for every section and every row |
| `entries` | JSONB | yes | | The `name_entries` shape's ordered items - each `{"type": "text" or "link", "value": str, "label": str or null}`. Deliberately not folded into `links`: one column meaning two things is how subtle bugs start. |
| `fields` | JSONB | yes | | The `structured` shape's registry-declared fields, keyed by `NoteField.key`, plus any nested list. Only what the section's spec does not map onto a column - a structured name is `title` and its description `content` - so this holds the leftovers and the nested lists. Validated against the spec; an unknown key is a 422. |
| `sort_index` | Float | yes | | Ordering within (owner, section) - in a mixed section within one kind: the catalogue rows, and each account's personal rows after them |
| `created_at` / `updated_at` | DateTime | yes | now | |

`ck_note_one_owner` CHECKs `num_nonnulls(media_id, collection_id,
franchise_id, series_id, studio_id, publisher_id, person_id, character_id,
identity_id) = 1`, so exactly one owner is set. **`owner_type` and `owner_id`
are not stored**: nine real foreign keys stand in for the pair so every owner
cascades. The column order is the Note sheet tab's column order, and the tab
carries the owner columns (Pull still reads an `owner_type` / `owner_id` pair
from a sheet that has one). Both are read-only Python properties derived from
whichever column is set, which is how the API and the SPA keep the pair's
vocabulary. The API's `owner_type` / `owner_id` parameters are translated
onto the columns in `app/routers/note.py`.

Each section also declares a **scope** - `catalog` (shared) or `personal` (one
set per user) - which decides who may write a row and whose rows a read
returns; see [systems/notes/registry.md](../systems/notes/registry.md#scope) and
[authorization/writes-and-notes.md](../authorization/writes-and-notes.md#note-scope).

Indexes: `ix_note_owner_section` (the four entry and tier owner columns +
`section`), and one index on each entity owner column - the
notes page's only read path; **`ix_note_one_music_status_per_kind`**
- partial UNIQUE over `(media_id, kind)`, `WHERE section = 'music_status'`,
because each song list of an anime has one row for its status to hang on
(and `music_status` is anime-only, so `media_id` is the whole owner). The
status itself is each viewer's own note mark. No other section is limited
in how many rows an owner holds: `remark` is a list like the rest.

### `note_mark`

One account's personal values on one catalogue note row: collected and the
amount collected on the three 物品 sections, beaten on 敵人, completion on 結局,
my value on 屬性&配點, and the status of the song lists, `music_status`,
模組&工具 and 支線任務 (`QUEST_STATUSES`, `done` among them). The row is catalogue; these values on it are each reader's own, and
the registry names them (`personal_values` in `app/utils/note_sections.py`,
see [systems/notes/values.md](../systems/notes/values.md#personal-values-on-catalogue-rows-note-marks)).
Model: `NoteMark` (`app/models/note_mark.py`). Keyed by `(user_id, note_id)` -
`uq_note_mark_user_note`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `user_id` | UUID | **no** | | FK `users.id` ON DELETE CASCADE, indexed |
| `note_id` | UUID | **no** | | FK `note.system_id` ON DELETE CASCADE, indexed |
| `values` | JSONB | **no** | | `{key: value}`, each a non-blank string, keyed by the registry's personal-value key (`collected`, `amount_collected`, `beaten`, `completion`, `my_value`, or `status`) |
| `created_at` / `updated_at` | DateTime | yes | now | |

A mark with no value left is **not stored**: `write_mark`
(`app/services/domain/note_marks.py`, used by `PUT /api/notes/{id}/mark`, the
NG reset and the old-sheet carry in `legacy_personal.py`) merges a write into
the row and deletes it once it is empty. `notes_out` puts the viewer's values
back onto each `NoteResponse` where the field lives, one query per page.

### `quote`

One memorable line from a single media entry (entry-only: a quote is said in
a specific work). Model: `Quote`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `media_id` | UUID | yes | | FK `media.system_id` ON DELETE SET NULL - see [Tables that hang off an entry or a group](../data-model.md#tables-that-hang-off-an-entry-or-a-group) |
| `author_id` | UUID | yes | | FK `users.id` ON DELETE SET NULL, indexed; null once its author's account is deleted - see [`note`, `quote` and `meme`: who wrote it](../data-model.md#note-quote-and-meme-who-wrote-it) |
| `text` | Text | yes | | |
| `translation` | Text | yes | | |
| `language` | String | yes | | |
| `speaker` | String | yes | | |
| `original_source` | String | yes | | Set when the speaker is themselves quoting something |
| `episode` | String | yes | | Free text: "S2E4", "Ch. 12", "Vol. 3" |
| `link` | String | yes | | |
| `image_file` | String | yes | | Bare filename under `static/quotes/` - a flat directory of its own, not the owner-typed `static/covers/` layout |
| `tags` | JSONB | yes | | |
| `is_general` | Boolean | yes | `False` | Works in any conversation ("hi") - meant to be sent as a message |
| `needs_review` | Boolean | yes | `False` | A row still to be checked; the quote list filters on it (`?needs_review=`) |
| `sort_index` | Float | yes | | |
| `remark` | Text | yes | | Real column |
| `created_at` / `updated_at` | DateTime | yes | now | |

`media_type` and `entry_id` are not stored: `entry_id` is a **synonym** for
`media_id` (readable, writable, filterable) and `media_type` a read-only
`column_property` off the `media` row, both attached at the bottom of
`app/models/__init__.py` - the same treatment `order_item` gets. So the
pair cannot disagree with the entry it points at.

### `meme`

One meme - one text and/or one image, never a list - on any owner (a running
gag often spans a franchise). Sibling of Quote, not a variant of it. Model: `Meme`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `media_id` | UUID | yes | | FK `media.system_id` ON DELETE CASCADE, indexed - set when the owner is a media entry |
| `collection_id` / `franchise_id` / `series_id` | UUID | yes | | FK to the matching tier table, ON DELETE CASCADE, indexed - set when the owner is a grouping tier. `ck_meme_one_owner` CHECKs that exactly one of the four is set |
| `author_id` | UUID | yes | | FK `users.id` ON DELETE SET NULL, indexed - provenance only; memes are universal and no read consults it. Null once its author's account is deleted |
| `text` | Text | yes | | |
| `image_file` | String | yes | | Bare filename under `static/quotes/`, local only |
| `quote_id` | UUID | yes | | FK `quote.system_id` ON DELETE SET NULL, **UNIQUE** (a quote belongs to at most one meme; many NULLs allowed), indexed |
| `episode` | String | yes | | |
| `link` | String | yes | | |
| `sort_index` | Float | yes | | |
| `remark` | Text | yes | | |
| `created_at` / `updated_at` | DateTime | yes | now | |

`owner_type` and `owner_id` are derived read-only properties over the four
owner columns, exactly as on [`note`](#note): the API speaks the pair, and
the Meme sheet tab carries the owner columns.

---

## Resources page

### `resource_node`

One node of the site-wide Resources page: a `group`, or an `item` inside
one. The whole page is this one table - no owner, no author, one tree for
the whole site. Groups nest to any depth through `parent_id`, and groups and
items share one `sort_index` order inside their parent. Model:
`ResourceNode`. See [systems/resources.md](../systems/resources.md).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, indexed |
| `parent_id` | UUID | yes | | FK `resource_node.system_id` ON DELETE CASCADE, **DEFERRABLE INITIALLY DEFERRED**, indexed. NULL is the top level. Deferred so a Pull can restore a child row before its parent |
| `kind` | String | no | | `group` or `item` (`ck_resource_node_kind`) |
| `title` | String | yes | | A group's name - required and non-blank; an item's optional heading |
| `content` | Text | yes | | An item's plain-text body - required and non-blank; always NULL on a group |
| `sort_index` | Float | yes | | Order among the siblings of one parent |
| `created_at` / `updated_at` | DateTime | yes | now | Taipei time |

`ck_resource_node_group_shape` and `ck_resource_node_item_shape` CHECK the
two shapes. That a parent is a group, and that a group is not moved under
itself, read another row, so the router enforces them rather than a
constraint.

---
