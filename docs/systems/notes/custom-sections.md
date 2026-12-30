# Notes: a game's own sections

Last verified: 2026-12-30

專屬系統 Unique Systems is the card for what only one game has. A game can
define any number of sections, each with its own title and fields; no other game
shows them. The definitions are data (`game_note_section`,
[data-model/games.md](../../data-model/games.md#game_note_section)), written on
the page. Why: [the decision](../../notes/decisions/2026-12-30-game-sections-are-data.md).

Only a `game` has them (`CUSTOM_SECTION_OWNERS` in
`app/services/domain/game_note_sections.py`, `UNIQUE_SECTION_OWNERS` in
`NotesContext.jsx`).

## A definition is turned into a registry section

- A row is an ordinary `note` whose `section` is `custom:<definition id>`.
- `as_note_section` builds the same `NoteSection` the registry is made of:
  `structured`, catalogue scope, card `unique_systems`. Validation, marks,
  grouping, reordering and the page treat its rows as any structured section's.
- `resolve_section(db, key)` looks in the registry, then in the definitions.
  `section_by_key` knows the registry alone, so a caller that can meet a game's
  own rows uses `resolve_section`.
- `GET /api/notes/sections` lists a game's own sections, after the last section
  of 裝備&武器, when it is given the game's `owner_id`; each carries
  `custom: true`.
- A write naming another game's section is refused (422).

## Fields

Every section has a Name (`note.title`), which the definition does not list.

| Type | Stored in | Notes |
| --- | --- | --- |
| `text` | `fields` | |
| `textarea` | `fields` | |
| `number` | `fields`, as text | "40/60" is accepted; − and + when it is Mine |
| `choice` | `fields` | a closed list of at least one choice |
| `links` | `note.links` | one per section |

- **Mine** (`personal`): each account's own value, kept in `note_mark`
  ([Personal values](values.md#personal-values-on-catalogue-rows-note-marks)).
  Not offered on links.
- **Group by** (`group`): one shared `text` or `choice` field a section. A text
  one suggests the groups the section has, takes `A > B` paths, and its groups
  can be renamed from their header; a choice is renamed in the definition.

## Changing a section that has rows

- A field's `key` is minted by the server and never changes, so renaming a
  field keeps its values.
- Removing a field hides it (`removed: true`); so does leaving it out of a
  `PATCH`. Its values stay on the rows through any edit, are in no response,
  and return when it is restored. A removed links field still counts as the
  section's one.
- Mine is fixed once a field is saved, and so is being links: each decides
  where the values live. The other types all store text and may change.
- A choice taken off the list stays on the rows that hold it, and a save that
  leaves it alone is accepted.
- Deleting a section deletes its rows and every account's values on them.
- Merging two games moves the loser's sections, with their rows, after the
  survivor's.

## The page

- The card follows 裝備&武器. A viewer with `manage.catalog` sees it on every
  game, with **Add section**; anyone else only when the game has a section.
- Each section's header carries Move up, Move down (with two or more sections)
  and Edit section. They stand in for the Not needed toggle, which these
  sections do not take.
- `UniqueSectionEditor.jsx` is the form: title, fields (drag to reorder), the
  removed fields to restore, and Delete section, which asks in place and names
  how many rows go.

API: [Game Note Sections](../../api/games.md#game-note-sections--apigame-note-sections).
Sheet: the `Game Note Section` tab, before `Note`.

Not offered: nested rows, a list inside a row, and copying a section to another
game.

Tests: `tests/api/test_game_note_sections.py`,
`frontend/src/pages/notes/NotesTemplate.unique.test.jsx`.
