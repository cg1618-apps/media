# Notes

Last verified: 2026-12-30

Rules: [R17](../business-logic/R17-notes-quotes-memes.md#notes-which-sections-and-what-a-write-must-pass); the editing UI: [P2](../business-logic/P2-editors.md#notes-editing-ui).

## Pages

| Page | Holds |
|---|---|
| [Notes: shapes and structured sections](notes/structure.md) | the shapes a section takes and how structured rows work |
| [Notes: groups and nesting](notes/groups.md) | grouped sections, story and quests, geography, not needed sections |
| [Notes: the section registry](notes/registry.md) | every section, and which owner each is offered to |
| [Notes: a game's own sections](notes/custom-sections.md) | 專屬系統: sections one game defines for itself |
| [Notes: highlights and guides](notes/highlights-and-guides.md) | the gated types' notes and the guides fields |
| [Notes: suggestions, marks, mixed sections and validation](notes/values.md) | suggested values, personal marks, the kind picker, what a write refuses |
| [Notes: the pages](notes/ui.md) | remark, personal notes, the template, group notes on an entry |
| [Notes: section components](notes/section-components.md) | music, links and the component behind each shape |

## What this is for

Notes are the structured commentary attached to anything in the library:

- a media entry (anime, comic, book...);
- one of the three grouping tiers (collection, franchise, series);
- one of the five entities (studio, publisher, person, character, identity) - for 備註 Remark, 個人筆記 Personal Notes and 資源 Resources only.

Every bullet — an advantage, an episode comment, an OP you still need to find, a link to a resource — is one row in the single `note` table. A backend registry decides which *sections* exist, which owners they apply to, and what each row may contain. The frontend notes page reads that registry and renders it; it does not know section names itself (with two narrow, documented exceptions).

## Model

The table lives in `app/models/note.py` (class `Note`, `__tablename__ = "note"`); its columns, constraint and indexes are in [data-model/notes-quotes-resources.md](../data-model/notes-quotes-resources.md#note). It is deliberately **one wide table**: every section stores into the same columns and leaves the ones its shape does not use as null. Adding a section is a registry entry, not a migration; adding a *shape* costs one nullable column.

- **`author_id` is never read from the payload** (`NoteBase` has no such field): the router stamps whoever is asking, whatever the section's scope.
- **`parent_id` CASCADEs rather than SET NULL**: promoting every child to a root on a delete reads as a flat pile rather than as a loss, which is harder to notice. In a [mixed section](notes/values.md#mixed-sections) the delete route re-homes members' rows first, so the CASCADE takes only catalogue rows.
- **Nothing at the database level keeps a child in its parent's section** — a CHECK cannot read another row — so `_validate_parent` in `app/routers/note.py` owns that, along with refusing a cycle at any depth.
- **`status`** is never stored on a section whose status is personal: it stays null on the row, and every read fills it with the viewer's own value from `note_mark` ([Personal values on catalogue rows](notes/values.md#personal-values-on-catalogue-rows-note-marks)).
- **`created_at` / `updated_at`** are nullable — a Pull from a blank sheet cell leaves them None, so `NoteResponse` tolerates that.

**`owner_type` and `owner_id` are not stored.** The nine owner columns replace the pair, because a pair cannot cascade — it leaves orphan rows behind that `media_resolver` can only flag as missing.

- Both survive as **read-only Python properties** derived from whichever column is set, so the API wire format and the SPA speak the pair, and, not being columns, they stay out of the sheet row.
- The API still takes `?owner_type=&owner_id=` and translates them onto the columns (`_owner_filters`, `_owner_columns` in `app/routers/note.py`).
- `meme` has the same shape over the four entry and tier columns; `quote` is entry-only and so takes one `media_id` alone.

Column declaration order is also the Google Sheets column order, because `format_model_for_sheet` in `app/utils/formatter.py` walks `__table__.columns`.

## Rules

Design rules baked into the registry (`NOTE_SECTIONS`, `NOTE_GROUPS` and `NoteSection` in `app/utils/note_sections.py`):

- **Episode-anchored sections stop at entry level.** Anything whose point is a locator (`episode_comments`, `highlights`, `highlight_episodes`, `op_ed_changes`, `extended_episodes`) is limited to episodic entries, never a series, franchise or collection. `cinematography`, `foreshadowing`, `symmetry`, `speculation`, `easter_eggs` and `adaptation` reach series (and franchise for all but `cinematography`) because their locator is optional.
- **`quotes` is entry-only**, because a quote is said in a specific work.
- **`memes` is allowed on every owner but the gated types**, because a running gag often spans a franchise.
- **Similar sections are deliberately distinct** (`highlights` vs `highlight_episodes` vs `highlight_passages` vs `highlight_moments`; `cinematography` vs `craft`) so they can drift on purpose.
- **劇情列表&任務 records what happens; 解析 records what it means.** The two are separate cards, and `story_other` exists so a stray story observation lands there rather than drifting into Analysis.
- **`episode_comments` was widened, not duplicated.** A comment on one segment of the work is the same section whether the segment is an episode, a chapter or a part, so manga and game get a `labels` and a `locator_placeholders` override rather than a section of their own. An h-game does not take it: it is not reviewed part by part.
- **Music sections stay separate** (`op`, `ed`, `insert_songs`, `ost`, `op_ed_changes`) rather than one section with a dropdown, so "which OPs do I still need?" stays a section, not a filter. Each song list's own status hangs on a `music_status` row keyed by the list's section key, not a fifth list.
- `group` and `standalone` are mutually exclusive; a test forbids setting both.
- `locator_required` is section-wide; `desc_required` is per owner.

**Why the 攻略 guide and the 待辦 buckets are several sections each** rather than one with a `kind`, and why `guide_resources` is not `resources`: [options/note-sections.md](../options/note-sections.md).

**Moving a 待辦 row between buckets.** The four are `quick_move`: `/api/notes/sections` serves each one's `move_targets` (the owner's other `quick_move` sections in the same card, in registry order), and every row carries a "Move to…" list of them beside Edit and Delete, so a move is a single step rather than an edit.

**`takes_links` is for `episode_text` alone.** It gives that shape's rows any number of titled links, as a `text_links` row has.

- `op_ed_changes` is the one section that sets it: where the changed OP or ED can be watched. The other `episode_text` sections stay a locator, a kind and a description.
- Every other link-carrying shape takes links by construction, so a test keeps the flag to `episode_text`.
- A row's links never count toward its emptiness: an `episode_text` row still needs content or a locator ([Validation](notes/values.md#validation-validate_note_payload-appschemasnotepy)).

### Viewer visibility

A hidden owner answers **404 "Owner not found."** on every read and write, rather than an empty list. Which owners that is, and the check behind each kind, is in [authorization/enforcement.md](../authorization/enforcement.md#notes) and [api/notes.md](../api/notes.md#note--apinotes):

- **An entry**: `entry_visible()` (`app/services/rbac/enforcement.py`).
- **A collection, franchise or series**: `tier_visible`, hidden by a label on it that the viewer's mode lacks or on a group above it. Every write resolves the tier from the id through `require_visible_owner`.
- **An entity**: `entity_visible` (`app/services/rbac/shared_visibility.py`). An identity is not a shared record of its own, so it is seen exactly when its character is (`identity_visible`).

What a visible owner's read returns:

- **Personal sections filter by author**: only the viewer's own rows, and none for a logged-out visitor, who has no id. Catalogue sections fall through untouched. See [Scope](notes/registry.md#scope).
- **Personal rows of a mixed section** (`note.personal`) filter the same way: the viewer's own, after the catalogue rows. See [Mixed sections](notes/values.md#mixed-sections).
- **Personal values are the viewer's.** Every row carries the viewer's own values in place of the personal ones, or their defaults.
- No field group names a note section.
- `GET /api/notes/sections` lists every section of the owner type, with its `scope`. It leaves out only a personal value granted by a feature the viewer lacks. A gated owner type the viewer cannot see answers 400 as an unknown one.

## API

Router: `app/routers/note.py`, prefix `/api/notes`. Thin fetch wrappers on the frontend: `frontend/src/pages/notes/api.js`. Every endpoint, its body and its errors: [api/notes.md](../api/notes.md#note--apinotes).

The NG reset clears, from the caller's own marks only, every value the registry marks `ng_resets` ([the table](notes/values.md#personal-values-on-catalogue-rows-note-marks)). Rows marked no, every other value (My Remark included) and other accounts' marks stay.

## Sheets

The Google Sheets backup has a **"Note" tab** (`SheetTab("Note", models.Note, f.parse_note_from_sheet)` in `app/services/pipelines/tabs.py`), and each account's marks travel on the **"Note Mark"** tab after it. How Pull matches a row to its local twin, folds `music_status` rows, restores personal rows and marks, and reads an old backup's personal values and music rows is in [google-sheets.md](../external-sources/google-sheets.md).

- **Columns**: the `note` columns in declaration order, with `author_id` dropped for `username`, the author's name, because the uuid is minted per database. Pull resolves the name back; an unknown, blank or absent one files the row under the installation owner. A sheet written before the column existed carries `author_id`, and Pull tries that uuid first. `links`, `entries` and `fields` travel as JSON text.
- **Restore order**: near the end of `SHEET_TABS`, after every owner tab, Quote and Meme, before Seasonal — owners must exist first.
- **Parser**: `parse_note_from_sheet` (`app/utils/formatter.py`). An unparseable `owner_id` becomes None rather than failing (no name-resolution step exists for it), and the old `episode` header is still accepted as `locator` so old backups Pull.
- **`entries`, `fields` and `parent_id` each need their own parser key.** Without it Backup would still write the column (the formatter walks real columns) and Pull would drop it, losing every item of every `name_entries` row, every structured field, and the nesting of every hierarchical row on a round trip.
- **A `section` naming a key that has left the registry**, or was renamed, is filed where the migration filed the local rows (`_RETIRED_NOTE_SECTIONS`): `reviews_and_comments` becomes `public_reviews`, and `remark_list` becomes `personal_notes`.
- **Remarks round-trip only via the Note tab**, because the owner tables have no `remark` column. An entity tab from an old backup that still carries a `remark` header is [read rather than refused](../external-sources/google-sheets/tabs-personal.md). The `remark` still parsed on Order tabs is those tables' own column, unrelated.

### Old-shape note rows

`_reshape_pulled_note` in `app/utils/formatter.py` reshapes a row from an old backup exactly as revision `n1l2inkpairs3` reshaped the local rows, so no pulled row keeps a value in a column its section no longer draws. Each step is a no-op on a row already in the new shape, so a newer sheet pulls unchanged.

- **操作 Controls, 職業 Classes, 地理 Geography, 各集評論**: links become lines of the description.
- **主線劇情, 支線劇情**: the description becomes the chapter and the old chapter its first link's title; otherwise the description is appended to the chapter after " — ".
- **角色劇情**: the text becomes its first link's title, or moves to 其他 Other prefixed "【角色劇情】 " when it has no link.
- **小知識**: a stray locator becomes the title.

## Related

- [external-sources/google-sheets.md](../external-sources/google-sheets.md) — the Note Mark tab among the others.
- [data-model/notes-quotes-resources.md](../data-model/notes-quotes-resources.md#note) — the `note` and `note_mark` columns.
- [api/notes.md](../api/notes.md#note--apinotes), [frontend/pages.md](../frontend/pages.md), [frontend/components.md](../frontend/components.md).
- RBAC: `app/services/rbac/field_groups.py`, `field_gate.py`, `enforcement.py`.
- Quotes and memes: `app/models/quote.py`, `app/models/meme.py`, their routers, and `app/utils/media_resolver.py` for owner resolution.
- Tests: `frontend/src/pages/notes/NotesTemplate.test.jsx`, `sections/*.test.jsx`, and the backend note tests under `tests/`.
