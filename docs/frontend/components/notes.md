# Components: notes

Last verified: 2026-12-30

What each piece of the notes page is for, and what is surprising about using
it. The sections, their rules and the page's behaviour are in
[systems/notes.md](../../systems/notes.md); the shape-to-component table is in
[Section components](../../systems/notes/section-components.md#section-components-frontendsrcpagesnotessections).

## The page (`pages/notes`)

| Piece | What it is for |
|---|---|
| `NotesContext.jsx`: `NotesProvider`, `useNotes` | The data: fetches the registry and the rows, owns the mutations, dispatches a section on its shape. Its value also carries `notes`, `ownerType`, `ownerId` and `reloadNotes`, for a card outside the notes layout that reads the page's rows |
| `useOptionalNotes()` | `useNotes()` that answers null outside a provider, for a component that may sit on a notes page or off it |
| `NotesTemplate.jsx`: `NotesBlocks` | Every card, minus `hideGroups` |
| `NotesTemplate.jsx`: `NotesGroup` | One group's sections with no card, for a screen placing it elsewhere |
| `UniqueSectionEditor.jsx` | [A game's own sections](../../systems/notes/custom-sections.md) |
| `NotesTemplate.jsx`: default export | A provider wrapped around the blocks |
| `useNoteSectionMarks.js`, `MarkEmptySectionsButton.jsx` | A game's [Not needed marks](../../systems/notes/groups.md#not-needed-sections) on the Modify tabs (`GameNotes`, `HGameNotes`). The marks reach the page as props, not from the registry; the detail pages pass them as `hiddenSections` |

- **One provider per page.** The game and h-game pages put 待辦 Todo in their
  Progress slip and the rest at the bottom. Two `NotesTemplate`s would be two
  fetches of the same two endpoints, so they compose the pieces themselves
  ([NotesTemplate](../../systems/notes/ui.md#notestemplate)).
- **`beforeGroup`** maps a group key to something that is not a note. It is
  drawn as a sibling just before that group's card, never inside it, so the
  card's count and collapse stay the registry's. While the notes load, or when
  the owner has no such group, it is drawn after the cards.

## Who may write: the provider's, not a prop

`NotesTemplate`, `NotesProvider` and the `*Notes.jsx` wrappers take no admin
flag. Each section's `scope` names the permission its writes need
(`writePermissionFor`): `manage.catalog` for a catalogue section and for the
external Quotes and Memes, `self.personal_notes` for a personal one. The
provider asks the viewer's `has()` and hands each section component what it
may do:

| Handed to the section | Gates |
|---|---|
| `canWrite` | Add, Edit, Delete, reorder grips, inline selects and group-order grips |
| `canEditRow(note)` | Edit, Delete and a quick edit of one row |
| `canMoveRow(note)` | one row's reorder grip |
| `canAddUnder(note)` | a hierarchical row's Add under |
| `canMark` | the viewer's own values: `has("self.personal_notes")` and, for a value `granted` by a feature, `hasFeature(name)` |

- The admin holds neither write key, so no section draws it a control.
- A series' and franchise's rows shown on an entry (`GroupNotes`) are drawn
  with `canWrite` false. Their memes go through `GroupMemeRows`, which draws no
  write control and the favourite star as a read-only mark.
- Outside a mixed section the three per-row rules are all `canWrite`. A new
  component must still read them, not `canWrite`, per row.

**In a [mixed section](../../systems/notes/values.md#mixed-sections)** each
row is gated by its kind (`rowAccessFor`), because each row carries `personal`.
`manage.catalog` writes catalogue rows; anyone else holding
`self.personal_notes` writes its own personal rows; never both.

- `canWrite` (Add) holds for either.
- `canAddUnder` is any row for a personal writer, but a catalogue row only for
  a catalogue writer, since the server refuses a catalogue row under a personal
  parent.
- Rows arrive catalogue first, then the viewer's own, each kind in the order it
  came (`catalogueFirst`), so every group drawn from them keeps that order.
- A reorder sends only the ids of the rows the viewer may move, and
  `withSectionOrder` puts them back into the places they held, so the other
  kind never moves on screen.
- A personal row carries a **Mine** chip (`MineChip`, `ui.jsx`). The look is
  **provisional UI**, pending the owner's design.

**In a `kind_choice` section** (優點, 缺點, 優缺點;
[Picking the kind](../../systems/notes/values.md#picking-the-kind)) a holder of
both keys writes and moves rows of both kinds (`choosesKind`).

- `TextLinksSection` draws a **Public** group then a **Personal** group, a
  group with no rows left out. Each has its own reorder, which sends `personal:
  false` or `true` to `reorderNotes`.
- The add and edit forms carry `KindChoice` (`ui.jsx`). It starts on Personal
  for a new row, and on edit is offered on the viewer's own rows only.
- A changed kind saves through `onSwitchKind`, which writes changed content
  first and then calls `switchNoteKind` (`PATCH /api/notes/{id}/kind`).
- There is no Mine chip here: the Personal heading says it.

## The viewer's own values: marks

Some values on a catalogue row are the viewer's own
([Personal values](../../systems/notes/values.md#personal-values-on-catalogue-rows-note-marks)),
so they are gated apart from the section. Two handlers write them:

- `onMark(id, values)` - `PUT /api/notes/{id}/mark` (`api.markNote`), then a
  reload.
- `onNgReset()` - `POST /api/notes/ng-reset` for the whole owner
  (`api.ngReset`), then a reload and a success toast with the cleared count.

A value the viewer lacks the feature for never reaches the page: the sections
listing leaves it out.

## Section components (`pages/notes/sections`)

One component per note shape: `TextSection`, `TextLinksSection`,
`EpisodeTextSection`, `NameLinksSection`, `MusicTrackSection`, `QuoteSection`,
`MemeSection`, `NameEntriesSection` and `StructuredSection`, plus the shared
chrome in `ui.jsx`. `NotesTemplate`'s `SHAPES` map covers every stored shape
but the hidden `music_status`.

**Suggested values.** The provider fetches the values of every category a
section (`kind_category`, `link_text_category`) or one of its structured fields
(`option_category`) names, from `GET /api/options/{category}?scope=<owner
type>`, once per page, and passes them as `optionValues`. A category that fails
to load is an empty list.

### `ui.jsx`: what every section shares

Reuse these rather than copying them into a shape:

- **The fold** - `useEntryCap` and `ShowAllToggle`: a list shows its first
  three rows and folds the rest behind "Show all (N)". The row being edited is
  never folded away. `noun="groups"` words it for groups.
- **The draft popup** - `DraftPopup`: every Add opens the new row's form in a
  non-modal dialog at the bottom right, so text can be copied from the page
  into it.
- **Reordering a flat list** - `useRowReorder`, `ReorderList`, `ReorderRow`,
  `ReorderHandle`: a grip per row (none on the row being edited, none while
  there is one row), each move sent to `onReorder` as the section's whole
  order. `noteLabel` names a grip: the row's name, locator, text or first link.
- **Renaming a group** - `GroupName`: a pencil labelled "Rename group <name>",
  drawn when the section was given `onRenameGroup` and the viewer may edit any
  row of the group. Enter or leaving the input saves the trimmed value, Escape
  cancels, and a blank or unchanged value sends nothing. The nameless group and
  Resources' "Other" carry none.

The rules behind the first three are in
[NotesTemplate](../../systems/notes/ui.md#notestemplate), behind the last in
[Structured sections](../../systems/notes/structure.md#structured-sections).
`GroupName` is used by `GroupBlock` in `StructuredSection` and by a Resources
heading in `NameLinksSection`. The provider's `onRenameGroup(section, from,
to)` sends one `POST /api/notes/rename-group` and reloads the rows. On a
`group_by` section the renamed order arrives with the entry (`groupOrder`), so
it also invalidates the entry's `["media-item", ownerType]` query when the page
has a query client.

**Group headings** come in two looks. `KindGroupHeading` (`kindGroups.jsx`:
Resources, Easter Eggs) is set like a structured group header. The small faint
caption (`groupHeadingCls`) is for the Public / Personal headings only.

### `LinkPairs.jsx`: titled links

The one link editor and read view of every notes section. The pure helpers are
in `linkPairValues.js` - not `linkPairs.js`, which Windows would resolve for
`./LinkPairs`.

- `LinkPairsEditor` - repeatable rows of an optional title above a URL, the
  title at full width because it is usually the longer of the two. The title is
  a `SuggestInput` when the caller passes `textOptions` (a song's "Song
  Source"), a plain input when it passes none. Every section holds Save back
  while a title has no URL.
- `LinkPairPills` - each stored link as a `LinkPill` labelled with its title,
  else its host. A titled link reads as body text and wraps, since it is
  usually the whole entry; an untitled one stays a small mono host tag. A
  stored URL string reads as a link with no title.

### `MusicTrackSection`

All four song lists (OP, ED, 插入曲, OST); the rows and both statuses are in
[Music](../../systems/notes/section-components.md#music).

- Song Type is on OP and ED only, starting on `default_kind`. A song on that
  default draws no Song Type tag.
- Save stays inert on a row carrying nothing but its prefilled type: the
  server's rule, mirrored.
- The **song's status** is on the row. For a viewer who may mark, "Need" and
  "Pending" are a button that makes the song "Done". Every other status, and
  every status for anyone else, is a tag; a blank one draws nothing.
- A viewer who may mark picks any song status in the song's form, where blank
  clears it. It is passed as the mark beside the catalogue save. One who may
  mark but not write the song gets an Edit that holds the status alone.
- The **list's status** is in the card header (`SectionCard`'s `actions`): a
  compact select for a viewer who may mark, a tag for anyone else.
- The list's status is the mark on the `music_status` row whose `kind` is the
  section's key, handed in as `typeStatusNote`. A list with no such row reads
  `type_status_default` as a tag, since there is nothing to mark.

### `TextLinksSection` and `NameEntriesSection`

- `TextLinksSection` draws a "Move to…" select beside a row's Edit and Delete
  when the section serves `move_targets` (the 待辦 buckets). Picking one PATCHes
  the row's `section`, and the backend appends it to the end of the new one.
- `NameEntriesSection` draws the `name_entries` shape: a titled list whose items
  are each `{type: "text" | "link", value, label}`, stored in the note's own
  `entries` column, never in `links`, with a kind dropdown when the registry
  declares `section.kinds`. **No section uses it**, but it stays, because rows
  in that shape are still in the database and a later section may want it.

## StructuredSection

The one component here that does not know its own fields: it builds the form
and the read view from `section.fields`, the spec the backend registry serves
([Structured sections](../../systems/notes/structure.md#structured-sections)).
It serves every `structured` section: most of the game guide cards, the 劇情列表&任務 sections, 存檔 Saves and both 亮點 Highlights.

`fromNote` and `toPayload` are the only places that know a field naming a
`column` is sent at the top level of the payload and one naming none inside
`fields`.

**Fields**

- A `quick_edit` input saves on blur without opening the row, with − and +
  beside it (`SteppedText`).
- A field with `shown_when` is left out of the form and the read view while its
  steering field (read as its default when blank) holds anything else
  (`shownFor`). A `view_hidden` field is never drawn on the read view.
- A field with `view_labels` is read only while it holds one of the values
  named, as that label, at the right end of the row's line.
- A tag's look says what it is (`sections/ui.jsx`): `tagCls`, grey fill and no
  border, is only read; `tagButtonCls`, a border and no fill, is a button;
  `brandTagCls` is done, chosen or stressed, filled in light and outlined in dark.
- A tag draws its bare value. A field with `view_named` starts with its label
  ("Min 19"), and one with `view_accent` is in brand ink (屬性&配點's Rec).
- A free-text `select` naming an `option_category` is a `SuggestInput`.
- A `suggest_kind_from` field is one too, over `sectionKinds`
  (`kindSuggestions` in `groupPaths.js`).
- A `loadout` section's lists are drawn by `Loadout.jsx`: a stats line over one
  table from `sm` up, a stats panel and a block per list on a phone. Its form
  keeps a list with no rows to a `+ <list>` button.
- A `names` field is a `NamesInput`, suggesting `nameSuggestions`, or the names
  of the owner's rows in a `suggest_from` section.
- A `choice_node` field is `ChoiceNodeSelect` in the form and a "{label}: {item
  title}" tag in the row (`components/game-choices/ChoiceNodeField.jsx`).
- In both forms a closed select and the two amounts carry their name in a
  column to the input's left (`labelledInForm`), since a value such as "yes"
  does not say what it answers. Every other input has its name as its
  placeholder only.
- A `singleton` section loses its Add button once it holds its row. No
  structured section is one, but the rule stays with the component.

**Personal fields** (the marks above) are never part of a catalogue save
(`catalogueFields`), and the not-empty rule never counts one. Both forms carry
them all the same for a viewer who may mark, so a form holds everything its row
shows, `shown_when` applying as to any field:

- The **create** form passes the values that differ from their default through
  `onCreate(payload, marks)`, which posts the row and then marks it
  (`draftMarks`).
- The **edit** form passes the values that differ from what the row read
  through `onUpdate(id, payload, marks)`, which PATCHes and then marks; an
  emptied value goes as null to clear it (`editMarks`).
- With nothing personal changed, no mark is written. A viewer who may not mark
  gets no personal field in either form.
- **A viewer who may mark a row but not write it** still gets its Edit, not its
  Delete. The form then holds only the personal fields (`personalSection`), and
  Save sends only those it changed, through `onMark` (`saveMarksOnly`).

**On the read view** `PersonalValue` draws them, as **provisional UI** pending
the owner's design:

- For a viewer who may mark, a closed select (a blank option clears it) saving
  on change, or a short text input saving on blur, each sending only its own
  key. For anyone else, a tag.
- Four statuses are buttons instead (`STATUS_TOGGLES`). Two flip both ways:
  `collected` between "not collected" and "collected", and 敵人's `beaten`
  between "to beat" and "beaten". Two go forward only: 支線任務's `done` one step
  at a time, "to do" to "in progress" to "done", and 結局's `completion` from
  "not yet" to "reached". Any other value reads as a tag for everyone and is changed in the
  edit form.
- Those four are brand tags, button or tag, on "collected", "enough
  collected", "fully collected", "beaten", "cheesed", "done" and "reached", and
  muted otherwise. An "inapplicable" `collected` draws nothing.
- A personal textarea (角色 and 敵人's My Remark) is drawn under the row's
  bodies by `PersonalRemark`, its line breaks kept, and nothing when blank. It
  is written in the edit form only.
- `amount_collected` and `amount_total` read as one `collected/total` value
  (`AmountPair`); for anyone who may not mark, a tag, a blank half reading `–`.
- The collected half and a stat's Mine have − and + (`SteppedText`), stepping
  by `lib/progressStep.js`: − stops at 0, + at a numeric total (Mine has none),
  a blank reads as 0, and both are disabled on a value that is not a number.
  Writes go one at a time and each step counts from the last, saved or not.

**NG reset** sits in the header of a section holding a personal value the
registry marks `ng_resets` (裝備, 武器, 飾品, 道具, 收集物, 敵人, 支線任務; not 素材), for a
viewer who may mark, also provisional. It reads `ng_resets` off the served
field spec. It asks in place ("Clear my collected and
beaten for this game?", no browser dialog) and resets the whole owner, not one
card. Personal values and NG reset work on a mixed section's personal rows too.

**Moving rows.** It has its own drag-to-reorder, because it orders a tree and
groups rather than a flat list. The pure rules are in `groupedRows.js`.

- A `hierarchical` section draws the tree: an Add per row that opens a draft
  under it, children indented behind a rule. A row moves among its own siblings
  only. The whole tree is sent depth-first, because the reorder endpoint takes
  ids naming exactly the section and refuses a sibling-only list.
- A `group_by` section reads as one group per name. The groups are reorderable
  through `onGroupOrderChange`; their rows are not, since a row can sit in two
  groups. The **Group by** toggle switches to the flat list, where they are.
- A `groupable_by` section gets the same toggle, named after its field (*Group
  by type*, *Group by tier*), and there both groups and rows move, a row within
  its own group. An `always_grouped` section draws no toggle. Nothing stores
  the group order but the rows' own order.
- A `set_groupable_by` section (裝備, 武器, 飾品) gets a second toggle beside it,
  *Group by 套裝 set*, off until turned on and remembered apart
  (`notes.groupedSet.<key>`). On, it takes over from the type view: the rows
  with no set, grouped by type; then one group per set, its header carrying
  the field's label; then the rows with neither, under "No type or 套裝 set"
  (`setGroups`). Nothing moves or is renamed there. The type toggle turns it
  off and goes back to the type view.
- A section both `hierarchical` and `groupable_by` groups its top-level rows,
  each with its whole subtree, and leaves the group field out for a child row,
  since only a top-level row carries one. With `nested_groups` the groups nest
  (`groupTree`), each level its own sortable list.
- In a mixed section a row takes a grip only when `canMoveRow` passes it, and
  the rows it steps over keep their places (`movedAmong`). A group's grip shows
  only when every row of the section is the viewer's to move, since a group
  move renumbers them all.
- The fold counts top-level rows, or the rows of each group, and the groups
  themselves are folded to the first three behind "Show all groups (N)".

`NotesContext` also drops a section whose `owner_where` the owner row fails
(`ownerMatches`).
