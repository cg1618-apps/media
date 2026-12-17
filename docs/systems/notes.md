# Notes

Last verified: 2026-12-16

Rules: [R17](../business-logic/R17-notes-quotes-memes.md#notes-which-sections-and-what-a-write-must-pass); the editing UI: [P2](../business-logic/P2-editors.md#notes-editing-ui).

## Pages

| Page | Holds |
|---|---|
| [Notes: shapes and structured sections](notes/structure.md) | the shapes a section takes and how structured rows work |
| [Notes: groups and nesting](notes/groups.md) | grouped sections, story and quests, geography, not needed sections |
| [Notes: the section registry](notes/registry.md) | every section, and which owner each is offered to |
| [Notes: highlights and guides](notes/highlights-and-guides.md) | the gated types' notes and the guides fields |
| [Notes: suggestions, marks, mixed sections and validation](notes/values.md) | suggested values, personal marks, the kind picker, what a write refuses |
| [Notes: the pages](notes/ui.md) | remark, personal notes, the template, group notes on an entry |
| [Notes: section components](notes/section-components.md) | music, links and the component behind each shape |

## What this is for

Notes are the structured commentary you attach to anything in the library: a media entry (anime, comic, book...), one of the three grouping tiers (collection, franchise, series), or - for 備註 Remark, 個人筆記 Personal Notes and 資源 Resources only - one of the five entities (studio, publisher, person, character, identity). Every bullet — an advantage, an episode comment, an OP you still need to find, a link to a resource — is one row in the single `note` table, and a backend registry decides which *sections* exist, which owners they apply to, and what each row may contain. The frontend notes page reads that registry and renders it; it does not know section names itself (with two narrow, documented exceptions). An owner's remarks are just one more section, `remark`, read and written in the Notes card like the rest.

## Model

The table lives in `app/models/note.py` (class `Note`, `__tablename__ = "note"`); its columns, constraint and indexes are in [data-model/notes-quotes-resources.md](../data-model/notes-quotes-resources.md#note). It is deliberately **one wide table**: every section stores into the same columns and leaves the ones its shape does not use as null. Adding a section is a registry entry, not a migration; adding a *shape* costs one nullable column.

- **`author_id` is never read from the payload** (`NoteBase` has no such field): the router stamps whoever is asking, whatever the section's scope.
- **`parent_id` CASCADEs rather than SET NULL**: promoting every child to a root on a delete reads as a flat pile rather than as a loss, which is harder to notice. In a [mixed section](notes/values.md#mixed-sections) the delete route re-homes members' rows before the CASCADE runs, so it takes only catalogue rows. Nothing at the database level keeps a child in its parent's section — a CHECK cannot read another row — so `_validate_parent` in `app/routers/note.py` owns that, along with refusing a cycle at any depth.
- **`status`** on the sections whose status is personal — the song lists, `music_status`, and the structured `collected`, `beaten`, `done`, `completion` and mods `status` fields — is never stored: it stays null on the row, and every read fills it with the viewer's own value from `note_mark` (see [Personal values on catalogue rows](notes/values.md#personal-values-on-catalogue-rows-note-marks)).
- **`created_at` / `updated_at`** are nullable — a Pull from a blank sheet cell leaves them None, so `NoteResponse` tolerates that.

**`owner_type` and `owner_id` are not stored.** The nine owner columns replace the pair, because a pair cannot cascade — it leaves orphan rows behind that `media_resolver` can only flag as missing. Both survive as **read-only Python properties** derived from whichever column is set, so the API wire format, the SPA and the Google Sheets tab all speak the pair — and, being properties rather than columns, they stay out of the sheet row. The API still takes `?owner_type=&owner_id=` and translates them onto the columns (`_owner_filters`, `_owner_columns` in `app/routers/note.py`). `meme` has the same shape over the four entry and tier columns; `quote` is entry-only and so takes one `media_id` alone.

Column declaration order is also the Google Sheets column order, because `format_model_for_sheet` in `app/utils/formatter.py` walks `__table__.columns`.

## Rules

Design rules baked into the registry:

| Rule | Where it shows |
| --- | --- |
| **Episode-anchored sections stop at entry level.** Anything whose point is a locator (`episode_comments`, `highlights`, `highlight_episodes`, `op_ed_changes`, `extended_episodes`) is limited to episodic entries — never series/franchise/collection. `cinematography`, `foreshadowing`, `symmetry`, `speculation`, `easter_eggs` and `adaptation` reach series (and franchise for all but `cinematography`) because their locator is optional. | `owners` on each entry in `NOTE_SECTIONS`. |
| **`quotes` is entry-only.** A quote is said in a specific work (`ENTRY_OWNERS`; see the docstring in `app/models/quote.py`). | `NOTE_SECTIONS["quotes"]`. |
| **`memes` is allowed on every owner but the gated types**, because a running gag often spans a franchise; `meme` carries the four entry and tier owner columns `note` does, so the series, franchise and collection owners are reachable. | `NOTE_SECTIONS["memes"]`. |
| **Similar sections are deliberately distinct** (`highlights` vs `highlight_episodes` vs `highlight_passages` vs `highlight_moments`; `cinematography` vs `craft`) so they can drift on purpose. | Module docstring of `app/utils/note_sections.py`. |
| **A game's guide vocabulary is the 攻略 group, not one section.** Eighteen sections across five cards (for a game) rather than one with a `kind`, because each is a list kept separately: which build to run is not the same question as where the collectibles are. `guide_resources` holds pointers to somebody else's walkthrough; the site-wide `resources` section (name_links, every owner and the five entities, standalone) is a separate section games also inherit, and a second card labelled "Resources" would be unreadable — hence distinct keys *and* distinct labels. | The 攻略 run in `NOTE_SECTIONS` and its banner comment. |
| **The 待辦 buckets are four sections, not one section with a `kind`.** `sort_index` orders rows within one `(owner, section)` pair and `/api/notes/reorder` renumbers the whole section, so a kind-tagged single section could not order items *within* a bucket. Moving an item between buckets is a PATCH of `section`, which appends it to the end of the bucket it lands in. The four are `quick_move`: `/api/notes/sections` serves each one's `move_targets` (the owner's other `quick_move` sections in the same card, in registry order), and every row carries a "Move to…" list of them beside Edit and Delete, so moving one is a single step rather than an edit. | The 待辦 run in `NOTE_SECTIONS` and its banner comment; `NoteSection.quick_move`, `NoteSectionOut.move_targets`. |
| **劇情列表&任務 records what happens; 解析 records what it means.** The two are separate cards, and `story_other` exists so a stray story observation lands there rather than drifting into Analysis. | `NOTE_GROUPS`. |
| **`episode_comments` was widened, not duplicated.** A manga is cut into chapters and a game into chapters or parts rather than episodes, but a comment on one segment of the work is the same section, so each gets a `labels` override (manga 各話評論 Chapter Comments, game 各章評論 Part Reviews) and a `locator_placeholders` override rather than a section of its own. An h-game does not take it: it is not reviewed part by part. | `NOTE_SECTIONS["episode_comments"]`. |
| **Music sections stay separate** (`op`, `ed`, `insert_songs`, `ost`, `op_ed_changes`) rather than one section with a dropdown, so "which OPs do I still need?" stays a section, not a filter. Each song list's own status hangs on a `music_status` row keyed by the list's section key, not a fifth list. | Comment above `music_status` in the registry. |
| `group` and `standalone` are mutually exclusive; a test forbids setting both. | `NoteSection` docstring. |
| `locator_required` is section-wide; `desc_required` is per owner. | `NoteSection` fields. |
| **`takes_links` is for `episode_text` alone**: it gives that shape's rows any number of titled links, as a `text_links` row has. `op_ed_changes` is the one section that sets it — where the changed OP or ED can be watched; the other episode_text sections stay a locator, a kind and a description. Every other link-carrying shape takes links by construction, so a test keeps the flag to episode_text. Validation is the same either way (check 5 below), and a row's links never count toward check 9: an episode_text row still needs content or a locator. | `takes_links` on `NoteSection`; served on `NoteSectionOut`. |

### Viewer visibility

`GET /api/notes` applies the RBAC layer:

- If the owner is a media entry and `entry_visible()` (`app/services/rbac/enforcement.py`) says the viewer may not see it, the endpoint answers **404 "Owner not found."** rather than an empty list. A collection, franchise or series owner hidden from the viewer — by a label on it that the viewer's mode lacks, or on a group above it — answers the same 404 (`tier_visible`); every write resolves the tier from the id through `require_visible_owner` and answers it too.
- An **entity** owner is visible when its row exists, the viewer holds its view permission (`view.studio`, `view.publisher`, `view.person`, `view.character`; an identity answers to `view.character`, as its page does) and `shared_record_visible` passes (`entity_visible`, `app/services/rbac/shared_visibility.py`). An identity is not a shared record of its own, so the last check is its character's (`identity_visible`): it is seen exactly when its character is. Anything else is the same 404, on reads and writes alike. A write resolves the entity type from the id itself; a claimed entity `owner_type` is used only to refuse, so an id that is missing or is another kind of entity is 404 too.
- **Personal sections filter by author.** Rows in a `personal`-scope section are returned only when `author_id` matches the viewer; a logged-out visitor, having no id, gets none of them. Catalogue sections fall through untouched. See [Scope](notes/registry.md#scope).
- **Personal rows of a mixed section filter the same way** (`note.personal`): the viewer's own beside the catalogue rows, after them. See [Mixed sections](notes/values.md#mixed-sections).
- No field group names a note section.
- `GET /api/notes/sections` lists every section of the owner type, with its `scope`. What it leaves out is a personal value granted by a feature the viewer lacks (see [Personal values on catalogue rows](notes/values.md#personal-values-on-catalogue-rows-note-marks)). A gated owner type the viewer cannot see answers 400 as an unknown one.
- **Personal values are the viewer's.** Every row carries the viewer's own values in place of the personal ones, or their defaults.

## API

Router: `app/routers/note.py`, prefix `/api/notes`. Thin fetch wrappers on the frontend: `frontend/src/pages/notes/api.js`. Every endpoint, its body and its errors: [api/notes.md](../api/notes.md#note--apinotes).

The NG reset clears, from the caller's own marks only, every value the registry marks `ng_resets`: `collected` and `amount_collected` on the 物品 rows whose `ng_reset` is yes (a row without the key reads yes), `beaten` on every enemy and `done` on every side quest. Rows marked no, every other value (My Remark included) and other accounts' marks stay.

## Sheets

The Google Sheets backup has a **"Note" tab** (`SheetTab("Note", models.Note, f.parse_note_from_sheet)` in `app/services/pipelines/tabs.py`), and each account's marks travel on the **"Note Mark"** tab after it. How Pull matches a row to its local twin, folds `music_status` rows, restores personal rows and marks, and reads an old backup's personal values and music rows is in [google-sheets.md](../external-sources/google-sheets.md).

| Aspect | Detail |
| --- | --- |
| Columns | `note` column declaration order: `system_id, media_id, collection_id, franchise_id, series_id, studio_id, publisher_id, person_id, character_id, identity_id, section, personal, parent_id, locator, kind, status, title, content, links, entries, fields, sort_index, created_at, updated_at`, then `username` (`format_model_for_sheet`, `app/utils/formatter.py`). `author_id` is dropped for `username`, the author's name, because the uuid is minted per database; Pull resolves the name back, and an unknown, blank or absent one files the row under the installation owner. A sheet written before the column existed carries `author_id`, and Pull tries that uuid first. `links`, `entries` and `fields` are serialised as JSON text. `owner_type` / `owner_id` are **not** columns — they are read-only properties, which is what keeps them out of the sheet row. |
| Restore order | Near the end of `SHEET_TABS`: after every owner tab, Quote and Meme, before Seasonal — owners must exist first. |
| Parser | `parse_note_from_sheet` (`app/utils/formatter.py`): `owner_id` becomes None rather than failing if unparseable (no name-resolution step exists for it); the pre-rename `episode` header is still accepted as `locator` so old backups Pull. **`entries` and `fields` are each parsed exactly like `links` beside them, and `parent_id` like the owner columns** — without those keys Backup would still write the columns (the formatter walks real columns) and Pull would drop them, losing every item of every `name_entries` row, every structured field, and the nesting of every hierarchical row on a round trip. A `section` naming a key that has left the registry, or was renamed, is filed where the migration filed the local rows (`_RETIRED_NOTE_SECTIONS`): `reviews_and_comments` becomes `public_reviews`, and `remark_list` becomes `personal_notes`. |
| Old-shape note rows | A sheet backed up before 操作 Controls, 職業 Classes, 地理 Geography and 各集評論 lost their links, 主線劇情 and 支線劇情 their description, 角色劇情 became titled links and 小知識 became structured is reshaped on Pull exactly as revision `n1l2inkpairs3` reshaped the local rows (`_reshape_pulled_note` in `app/utils/formatter.py`), so no pulled row keeps a value in a column its section no longer draws: links become lines of the description; a plot row's description becomes its chapter and the old chapter its first link's title (otherwise the description is appended to the chapter after " — "); an arc's text becomes its first link's title, or moves to 其他 Other prefixed "【角色劇情】 " when it has no link; a trivia row's stray locator becomes its title. Each step is a no-op on a row already in the new shape, so a newer sheet pulls unchanged. |
| Round-trip | The owner tables have no `remark` column, so **remarks round-trip only via the Note tab**. An entity tab (Studio, Publisher, Person, Character, Character Identity) from a backup that still carries a `remark` header is read rather than refused: each non-blank cell becomes a Remark row of that entity when the entity's Remark list is still empty - see [data-actions.md](../data-actions.md). The `remark` still parsed on Order tabs is those tables' own column, unrelated. |

## Related

- [external-sources/google-sheets.md](../external-sources/google-sheets.md) — the Note Mark tab among the others.
- [data-model/notes-quotes-resources.md](../data-model/notes-quotes-resources.md#note) — the `note` and `note_mark` columns.
- [api/notes.md](../api/notes.md#note--apinotes), [frontend/pages.md](../frontend/pages.md), [frontend/components.md](../frontend/components.md).
- RBAC: `app/services/rbac/field_groups.py`, `field_gate.py`, `enforcement.py`.
- Quotes and memes: `app/models/quote.py`, `app/models/meme.py`, their routers, and `app/utils/media_resolver.py` for owner resolution.
- Tests: `frontend/src/pages/notes/NotesTemplate.test.jsx`, `sections/*.test.jsx`, and the backend note tests under `tests/`.
