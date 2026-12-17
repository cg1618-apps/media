# Components: notes

Last verified: 2026-12-16

- **`pages/notes`** — `NotesContext.jsx` holds the data (`NotesProvider`,
  `useNotes`): it fetches the registry and the rows, owns the mutations, and
  dispatches a section on its shape. Its value also carries `notes`,
  `ownerType`, `ownerId` and `reloadNotes`, for a card outside the notes
  layout that reads the page's rows - the choice graph badges its blocks with
  the viewer's saves and reloads them after deleting an item.
  `useOptionalNotes()` is `useNotes()` that answers null outside a provider,
  for a component that may sit on a notes page or off it. `NotesTemplate.jsx` holds the layout —
  `NotesBlocks` (every card, minus `hideGroups`; `beforeGroup` maps a group
  key to something that is not a note, drawn as a sibling just before that
  group's card - never inside it, so the card's count and collapse stay the
  registry's - and after the cards while the notes load or when the owner has
  no such group), `NotesGroup`
  (one group's sections with no card, for a screen placing it elsewhere) and
  the default export that wraps a provider around blocks. The split exists for
  the game detail page, which renders 待辦 Todo in its Progress slip and the
  rest at the bottom: two `NotesTemplate`s would be two fetches of the same two
  endpoints on one page.
  **Who may write a section is the provider's, not a prop.** Each section's
  `scope` names the permission its writes need (`writePermissionFor`):
  `manage.catalog` for a catalogue section and for the external Quotes and
  Memes, `self.personal_notes` for a personal one. The provider asks the
  viewer's `has()` and hands each section component `canWrite`, which gates
  its Add, Edit, Delete, reorder grips, inline selects and group-order grips
  (per row in a mixed section, below).
  The admin holds neither key, so no section draws it a control, and a
  `user` writes its own personal sections and reads the catalogue ones. The series' and franchise's
  rows shown on an entry (`GroupNotes`) are drawn with `canWrite` false, and
  their memes by `GroupMemeRows`, which draws no write control and the
  favourite star as a read-only mark.
  `NotesTemplate` and `NotesProvider` take no admin flag, and nor do the
  `*Notes.jsx` wrappers.
  **A game's Not needed marks are props, not registry.** The detail pages
  pass the marked keys as `hiddenSections`, dropped with the `hidden`
  sections before layout. The Modify tabs (`GameNotes`, `HGameNotes`) pass
  `notNeeded`, `onNotNeededChange` and `notNeededBusy` from
  `useNoteSectionMarks.js`, over the form's `not_needed_sections`, which the
  form's Save writes, and the provider hands each card a
  `{ marked, onToggle, busy }` through `SectionCardProvider`'s `notNeeded`,
  which `SectionCard` draws as `NotNeededToggle` in its header;
  `MarkEmptySectionsButton.jsx` sits above the cards. See
  [systems/notes/groups.md](../../systems/notes/groups.md#not-needed-sections).
  **A `mixed` section gates each row by its kind** (`rowAccessFor`). The
  sections listing marks thirteen catalogue sections `mixed` - 優點, 缺點,
  優缺點, 武器&裝備, 道具, 收集物, 敵人, 角色 (`characters_guide`), 地理,
  配裝&流派, 隊伍組成, 攻略資源 and Resources - and each row carries
  `personal`. Which kind a viewer
  writes is fixed by `manage.catalog`: its holder writes catalogue rows,
  anyone else holding `self.personal_notes` its own personal rows, never
  both. So the provider hands such a section `canWrite` (Add) for either,
  and three per-row rules the components read where they used `canWrite`
  per row: `canEditRow(note)` (Edit, Delete, a quick edit) - a personal
  row for `self.personal_notes`, a catalogue row for `manage.catalog`;
  `canMoveRow(note)` (the reorder grip) - the rows of the kind the viewer
  writes; and `canAddUnder(note)` (a hierarchical row's Add under) - any
  row for a personal writer, a catalogue row only for a catalogue writer,
  since the server refuses a catalogue row under a personal parent. Outside
  a mixed section all three are `canWrite`. A mixed section's rows are
  handed over catalogue rows first and the viewer's own after, each kind in
  the order it arrived (`catalogueFirst`), so every group drawn from them
  holds its catalogue rows first. A reorder sends only the ids of the rows
  the viewer may move - `PATCH /api/notes/reorder` renumbers that kind
  alone - and `withSectionOrder` puts the named rows back into the places
  they held, so the other kind never moves on screen. A personal row
  carries a **Mine** chip (`MineChip` in `ui.jsx`, the ink `Chip`). The
  look is **provisional UI**, pending the owner's design.

  A section flagged `kind_choice` (優點, 缺點, 優缺點) lets a holder of both
  `manage.catalog` and `self.personal_notes` write and move rows of both
  kinds (`choosesKind`). `TextLinksSection` draws it as a **Public** group
  then a **Personal** group, each under the in-card group heading
  (`groupHeadingCls` from `kindGroups.jsx`), a group with no rows left out,
  and each with its own reorder, which sends `personal: false` or `true` to
  `reorderNotes`. The add and edit forms carry `KindChoice` (`ui.jsx`, a
  Personal / Public pair), Personal on a new row; on edit it is offered on
  the viewer's own rows - every personal row, and a public row whose
  `author_id` is `useAuth().userId` - and a changed kind saves through
  `onSwitchKind`, which writes changed content first and then calls
  `switchNoteKind` (`PATCH /api/notes/{id}/kind`). No Mine chip there: the
  Personal heading says it.
  **Personal values on catalogue rows are marks, gated apart from the
  section.** A field the registry marks `personal` (an item's collected and
  collected amount, an enemy's beaten, an ending's completion, a stat's
  Mine, a mod's status) and a section's `personal_status` (each song's and
  each song list's status) are the viewer's own. The provider hands each
  section `canMark` - `has("self.personal_notes")` and, for every value
  `granted` by a feature, `hasFeature(name)` - and two handlers: `onMark(id,
  values)` (`PUT /api/notes/{id}/mark` through `api.markNote`, then a
  reload) and `onNgReset()` (`POST /api/notes/ng-reset` for the owner through
  `api.ngReset`, then a reload and a success toast with the cleared count).
  A value the viewer lacks the feature for never reaches the page: the
  sections listing leaves it out. `hasFeature` lives on `useAuth()`
  (`contexts/AuthContext.jsx`) and is a membership test on `/me`'s
  `features`.
- **`pages/notes/sections`** — one component per note shape (`TextSection`,
  `TextLinksSection`, `EpisodeTextSection`, `NameLinksSection`,
  `MusicTrackSection`, `QuoteSection`, `MemeSection`,
  `NameEntriesSection`, `StructuredSection`) plus `ui.jsx` chrome. The hidden
  `music_status` shape has no component: `NotesProvider` drops every section
  the registry marks `hidden` before layout, counting or rendering sees it.
  `MusicTrackSection` serves all four song lists (OP, ED, 插入曲, OST): song
  name; Song Type on OP and ED only, a `SuggestInput` over the section's
  `kind_category` values ("Song Type") starting on `default_kind`; the
  the episode; titled links; and a remark. Save stays inert on a row carrying
  nothing but its prefilled type, and on a link title with no URL - the
  server's rules, mirrored. The **per-song status** is not in the form: it is
  the viewer's own, drawn on the row as a compact select over `statuses`
  (blank clears it) for a viewer who may mark (`canMark`), and as a tag for
  anyone else; a change calls `onMark(song id, {status})`. The **list status**
  sits in the card header (`SectionCard`'s `actions`), and a list carrying one
  opens even with no songs (`openWhenEmpty`), as does the 音樂 Music group card
  around it: a compact mono `<select>` over
  `type_statuses` for a viewer who may mark (`canMark`), a
  `brandTagCls` tag for anyone else. Its value
  is the viewer's own status on the `music_status` row whose `kind` is the
  section's key, which the provider hands in as `typeStatusNote`; a change
  marks that row (`onMark(row id, {status})`). Every anime is created with
  its four rows; a list with none reads `type_status_default` as a tag,
  since there is nothing to mark. A viewer without the `music_status`
  feature is sent no `type_status_section`, so no list status at all. The
  provider also fetches the values of every category a
  section names (`kind_category`, `link_text_category`) or one of its
  structured fields names (`option_category`) from
  `GET /api/options/{category}?scope=<owner type>` once per page and passes
  them as `optionValues`; a category that fails to load is an empty list.
  **Titled links** (`LinkPairs.jsx`, pure helpers in `linkPairValues.js` -
  not `linkPairs.js`, which Windows would resolve for `./LinkPairs`) are the
  one link editor and read view of every notes section: `TextLinksSection`,
  `NameLinksSection`, `EpisodeTextSection`, `MusicTrackSection` and every
  `links` field of `StructuredSection`. `LinkPairsEditor` is a repeatable
  row of an optional title above a URL - stacked at every width, the title
  at full width, because a title is usually the longer of the two - the
  title a `SuggestInput` when the caller passes `textOptions` (a song's
  "Song Source") and a plain input when it passes none; `LinkPairPills`
  draws each stored link as a `LinkPill` labelled with its title, falling
  back to the host. A titled link (`LinkPill titled`) reads as body text -
  `text-sm` in the body face - and wraps instead of being cut to a fixed
  width, since a link with a title is usually the whole entry; an untitled
  one stays the small mono host tag. A stored
  URL string reads as a link with no title. Every section holds Save back
  while a title has no URL. `NameEntriesSection` renders the `name_entries` shape — a titled
  list whose items are each `{type: "text" | "link", value, label}` stored in
  the note's own `entries` column, never in `links` — and offers a kind
  dropdown built from `section.kinds` when the registry declares any. **No
  section uses it today**, but the component stays, because rows written in
  that shape are still in the database and a later section may want it.
  `StructuredSection` renders the `structured` shape, and is the one
  component here that does not know its own fields: it builds both the form
  and the read view from `section.fields`, the spec the backend registry
  serves. A field naming a `column` is sent at the top level of the payload
  and one naming none inside `fields`, which `fromNote` and `toPayload` are
  the only places to know. A `singleton` section loses its Add button once
  it holds its row, so that row changes by Edit; no structured section is a
  singleton today, but the rule stays with the component. It owns its own
  drag-to-reorder, because it orders a tree and groups rather than a flat
  list, and an inline
  `quick_edit` input that saves on blur without opening the row. A field
  naming `shown_when` is left out of the form and the read view while its
  steering field (read as its default when blank) holds anything else
  (`shownFor`), and a `view_hidden` field is never drawn on the read view. A
  field naming `view_labels` is read only while it holds one of the values
  named, as that value's label, last on the row's line and pushed to its
  right end (`ml-auto`) - NG Reset's "Won't Reset" on a `no` row. A
  section carrying both `amount_collected` and `amount_total` reads them as
  one unlabelled `collected/total` value (`AmountPair`): for a viewer who may
  mark, − and + around the collected half, which is an input that marks on
  blur, followed by `/total`; for anyone else one tag, a blank half reading
  `–`. − and + step by the media tracker's rule (`lib/progressStep.js`): to
  the next whole number, − stopping at 0 and + at the total when the total
  is a number, a blank read as 0; on a collected amount that is not a number
  both are disabled. In both forms a closed select and the two amounts
  carry their name in a column to the input's left (`labelledInForm`,
  `data-form-label`), since a value such as "yes" does not say what it
  answers; every other input carries its name as its placeholder only. **A
  `personal` field is never part of a catalogue save** (`catalogueFields`):
  a catalogue write never sends one, and the not-empty rule never counts
  one. **Both forms carry them all the same**, for a viewer who may mark, so
  a form holds everything its row shows - an item's collect status and
  collected amount, an enemy's beaten, a stat's Mine, an ending's
  completion, a mod's status - subject to `shown_when` like any field. The
  **create** form's values that differ from their default go through
  `onCreate(payload, marks)`, which posts the row and then puts the mark on
  the row it got back (`draftMarks`); the **edit** form's values that differ
  from what the row read go through `onUpdate(id, payload, marks)`, which
  PATCHes the row and then PUTs the mark, a value emptied in the form sent
  as null to clear it (`editMarks`). With nothing personal changed, neither
  passes `marks` and no mark is written. A viewer who may not mark gets
  neither form's personal fields. A saved row's personal values are also
  drawn on the read view, by
  `PersonalValue`, as a **provisional UI** pending the owner's design: for a
  viewer who may mark (`canMark`), a closed select (a blank option clears
  it) that marks on change, or a short text input (the `quick_edit` one for
  Mine) that marks on blur, each sending only its own key through `onMark`;
  for anyone else, a select's value as a tag and free text as a labelled
  tag. Two statuses are the exception (`STATUS_TOGGLES`): a collect status
  (`collected`) on "not collected" or "collected", and an ending's status
  (結局 Endings' `status`, told from other sections' `status` by offering
  "not yet" and "reached") on either of those, are each a button that flips
  to the other; any other status ("fully collected", "skip", "skipped")
  reads as a tag for everyone, changed in the edit form, which keeps the
  select for all of them. A personal textarea (角色 and 敵人's My Remark) is drawn under the
  row's bodies instead, by `PersonalRemark`: the label over the text with
  its line breaks kept, and nothing when it is blank. It is read only on the
  row and written in the edit form. **A viewer who may mark a row but not
  write it** still gets its Edit (not its Delete): the form holds only the
  personal fields (`personalSection`), and Save sends the values it changed
  through `onMark` alone (`saveMarksOnly`), nothing when none changed. So a
  `user` sets its own values on rows it cannot edit, inline or through
  Edit, and a catalogue writer edits the row and its own values through
  Edit. A
  section holding `collected`, `amount_collected` or `beaten` (武器&裝備,
  道具, 收集物, 敵人 - the keys are named in the component, since the
  registry's `ng_resets` is not served) carries an **NG reset** button in
  its header for a viewer who may mark, also provisional: it asks in place -
  "Clear my collected and beaten for this game?" with Reset and Cancel, no
  browser dialog - and Reset calls `onNgReset`, which resets the whole
  owner, not one card. Personal values and the NG reset work on a mixed
  section's personal rows as on its catalogue rows. In a mixed section a row
  takes a grip only when `canMoveRow` passes it, a move's indexes count
  those rows alone and the rows it steps over keep their places
  (`movedAmong` in `groupedRows.js`), and a group's grip shows only when
  every row of the section is the viewer's to move, since a group move
  renumbers them all; `useRowReorder` in `ui.jsx` applies the same rule to
  a flat shape (Resources). For a
  `hierarchical` section it also draws the tree: an Add button per row opening
  a draft that carries that row's id as `parent_id`, children indented behind
  a rule, and a move - among a row's own siblings only - that flattens the
  whole tree depth-first (the reorder
  endpoint takes ids naming exactly the section, so a sibling-only payload is
  refused). It serves every `structured` section - thirty-two of them, most
  of the game guide cards, the 劇情列表&任務 sections, 存檔 Saves and both 亮點
  Highlights; `docs/systems/notes.md` lists each one's spec. A free-text
  `select` naming an `option_category` renders as a `SuggestInput` over that
  category's values (the provider's `optionValues`) and stays free text. Two registry
  features are rendered here and named nowhere else: a `names` field gets
  `NamesInput` (several free-text names, suggesting `nameSuggestions`, or the
  names of the owner's rows in a `suggest_from` section) - and a
  `choice_node` field gets `ChoiceNodeSelect` in the form and a "{label}: {item
  title}" tag in the row, from `components/game-choices/ChoiceNodeField.jsx`,
  reading the owner's id from a context the component sets from its `ownerId`
  prop - and a
  section with `group_by` reads as one group per name (`groupedRows.js`), the
  groups reorderable by the grip on each header (drag, or ArrowUp / ArrowDown)
  through `onGroupOrderChange` - every group grip disabled until the owner's
  save settles. A row there can sit in two groups, so the rows are not
  reorderable in the grouped view; a **Group by** toggle in the card header
  (remembered per section in the browser, like the one below) switches to the
  flat list, where they are. The
  provider passes both in from the owner page; `NotesContext` also drops a
  section whose `owner_where` the owner row fails (`ownerMatches`). A section
  with `groupable_by` gets a **Group by** toggle named after that field -
  *Group by type*, *Group by tier* - (`SectionCard`'s `actions`) over the same grouped view, one group per `select` value, except on an
  `always_grouped` section (the three grouped by `group`), which draws no
  toggle and is always grouped; its
  groups and rows move by their grips - a row only within its own group
  (`movedRow` in `groupedRows.js`) - and each move goes to `onReorder` as the
  section's whole row order, grouped - nothing else stores the group order.
  A section both `hierarchical` and `groupable_by` (地理 Geography) groups its
  top-level rows, each drawn with its whole subtree (`groupRoots`,
  `movedTreeIds` in `groupedRows.js`), and the form leaves the group field out
  for a child row, since only a top-level row carries one.
  `TextLinksSection` draws a native "Move to…" `<select>` beside a row's Edit
  and Delete when the section serves `move_targets` (the 待辦 buckets); picking
  one PATCHes the row's `section`, and the backend appends it to the end of
  the new section.
  `NotesTemplate`'s `SHAPES` map covers every stored shape but the hidden `music_status`.
  Every list section shows its first three rows and folds the rest behind
  "Show all (N)" - `useEntryCap` and `ShowAllToggle` in `ui.jsx`, one hook
  and one control shared by all of them rather than a copy per shape. The row
  being edited is never folded away, and a new row's form is not in the list
  at all: every Add opens it in `DraftPopup` (`ui.jsx`), a non-modal dialog
  docked at the bottom right that leaves the page behind it usable, so text
  can be copied from the rows into it (see `docs/systems/notes.md`, "The
  draft popup"). `StructuredSection`
  caps top-level rows, or each group of a grouped section - whose groups are
  capped to the first three too, behind "Show all groups (N)" (`ShowAllToggle`
  with `noun="groups"`). Every list section
  is also reorderable by a viewer who may write it (`canWrite`), the same way: a `DragHandle` per row (none
  on the row being edited, none while there is only one row), each move sent
  to `onReorder` as the section's whole order for `PATCH /api/notes/reorder`
  (in a mixed section, the whole order of the viewer's kind of row),
  applied on screen at once through the provider's pure `withSectionOrder`,
  and the section's grips disabled until the save settles. The flat shapes
  share `useRowReorder`, `ReorderList`, `ReorderRow` and `ReorderHandle` in
  `ui.jsx`; a grip is labelled by `noteLabel` (the row's name, locator, text
  or first link). The rules are in `docs/systems/notes.md`.
  A named group header - `GroupBlock` in `StructuredSection` (a
  `groupable_by` section, the grouped tree, a `group_by` section) and a
  Resources group heading in `NameLinksSection` - renames its group through
  `GroupName` (`ui.jsx`): a pencil labelled "Rename group <name>", shown when
  the section was given `onRenameGroup` and the viewer may edit any row of the
  group (`canEditRow`), turns the name into an input labelled "Group name",
  prefilled; Enter or leaving it saves the trimmed value, Escape cancels, and
  a blank or unchanged value sends nothing. The nameless group and Resources'
  "Other" carry none, and the group's drag handle stays beside it. A
  `kind_is_group` section's group heading (Resources, Easter Eggs;
  `KindGroupHeading` in `kindGroups.jsx`) is set like a structured group
  header, `text-sm font-medium text-text`, not as the small faint caption
  (`groupHeadingCls`) the Public / Personal headings use. The
  provider's `onRenameGroup(section, from, to)` sends one
  `POST /api/notes/rename-group` and reloads the rows; on a `group_by`
  section, whose renamed order arrives with the entry (`groupOrder`), it also
  invalidates the entry's `["media-item", ownerType]` query when the page has
  a query client.
