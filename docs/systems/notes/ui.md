# UI

Last verified: 2026-12-25

## 備註 and 個人筆記

Two sections of the same shape - `text_links`, a list of rows each with the
links it rests on - told apart by whose rows they are. 備註 Remark is the
catalogue's: shared, written under `manage.catalog`. 個人筆記 Personal Notes
is personal-scope, each viewer's own. Both reach **every owner**, the five
entities included (which own only these two and 資源 Resources), and the two
are read as a pair wherever 備註 appears; a test asserts they share an
`owners` tuple.

Remarks are written only here, in the Notes card: no Add or Modify form and
no detail page carries a remark field of its own - an entity's included: the
studio, publisher, person, character and identity pages draw the same Notes
card for their own owner type.

Four services write entity remarks besides the notes API, all through
`app/services/domain/entity_remarks.py`. `add_remark` appends a trimmed row at
the end of the list unless a row with the same trimmed text is already there;
its author defaults to the installation owner (`remark_author_id`).

- **Sync from cast** adds the cast row's remark to the original's list, under
  the editor syncing (`manage.catalog`).
- **Calculate's cast sync** gives an original whose list is empty its
  highest-ranked cast row's remark as the first row
  ([credits-and-tags.md](../credits-and-tags.md)).
- **A character created inside a cast save** (`cast_save.py`) starts its list
  with the remark typed for it.
- **An entity merge** (`move_entity_notes`, called by `merge_fill.finish_merge`)
  moves the loser's rows - remarks, resources and every account's personal rows -
  onto the survivor, after the survivor's own rows in each section, before the
  loser is deleted.

## NotesTemplate

The notes page is three pieces ([frontend/components/notes.md](../../frontend/components/notes.md#the-page-pagesnotes)):
a provider holding the data (`NotesProvider`, `NotesContext.jsx`), the layout
deciding which sections go in which card (`NotesBlocks`), and one group's
sections with no card of their own, for a screen that puts a group somewhere else
(`NotesGroup`; both in `NotesTemplate.jsx`). `NotesTemplate` is a provider
wrapped around the blocks, which the **fifteen** thin wrappers under
`frontend/src/pages/detail/*Notes.jsx` render — they fix the owner type and
forward the rest.

What a page hands the provider, none of it naming a section:

- **The owner row**, which drops a section whose `owner_where` the row fails.
  Without the row every section is kept.
- **Name suggestions** for every `names` input, and the viewer's **group order**
  with the callback that saves a new one. An owner type has at most one
  `group_by` section, so one order suffices. `HComicNotes.jsx` and
  `HGameNotes.jsx` pass them, the latter without name suggestions, since an
  h-game has no cast.
- **The [Not needed marks](groups.md#not-needed-sections)**: on the game Modify
  tabs the marked keys and the callback that draws each card's toggle; on the
  detail pages the marked keys as sections to hide.

**The game and h-game detail pages compose the three themselves**, and
`GameNotes.jsx` and `HGameNotes.jsx` exist for their Modify tabs only: each page puts
待辦 Todo inside its Progress slip with `NotesGroup`, and renders everything
else with `NotesBlocks hideGroups={["todo"]}`. One provider wraps both, because
two `NotesTemplate`s would be two fetches of the same two endpoints, two
loading states and two error banners on one page. `hideGroups` and `NotesGroup`
are complementary by construction, and a test asserts the group appears exactly
once when both are used.

**Loading.** The registry and the rows load in parallel; after a mutation only
the rows are refetched, since the registry is static for the session. A failed
load shows in one banner above all cards, because a group card is a sibling of
Notes and an error must not report inside the wrong one.

**Saving.** Every write toasts its outcome, a value edited in place (a stat's Mine,
a collected amount, a one-click status) as much as a form: "Added", "Saved",
"Deleted", "Order saved", "Group renamed", or the server's reason when it fails.
Quotes and Memes do the same. An input edited in place saves on leaving it, only
when its value changed, and keeps what was typed when the save fails.

**Dispatch.** A section is drawn by the component for its `shape` (`SHAPES`); a
shape with none renders nothing.

- `external` shapes dispatch on **section key** (`EXTERNAL_SHAPES`: `quotes`,
  `memes`) — the first scoped exception to "the frontend never names sections".
- A section the registry marks `hidden` (`music_status`) is dropped before layout,
  so its rows neither render nor count towards the Music card, and each song list
  is handed its row instead.

**Cards.**

- The **Notes card** holds the ungrouped, non-standalone sections and renders only
  when at least one is visible, so a page whose sections are all grouped has no
  empty headed card. It shows no count.
- Each group is its own card *beside* Notes (Music is a peer of Notes, not inside
  it). Standalone sections (`resources`, `questions`) are lifted out with no
  wrapper, since every section already draws its own card.

### Collapse when empty

A group card and a section card start collapsed when they hold no rows; the user
can toggle either. Two things stay open:

- **A song list with a status of its own** (`type_status_section`) opens with no
  songs, because its status says something on its own, and 音樂 Music opens with it,
  so a new anime's lists all show their status.
- **An external section still loading**: while its row count is unknown, its card
  stays open.

### The entry cap

A section shows its first **three** rows and folds the rest behind "Show all (N)" /
"Show less" under the list; three rows or fewer have no button.

- It starts folded on every page load and is per section, per page - nothing is
  stored.
- It never hides what is being written: the row being edited stays on screen in its
  own place, and a new row's draft is not in the list at all.
- Every list shape, Quotes and Memes included, has it; a singleton text section's
  textarea is not a list and has none. A structured section applies it
  [two ways](section-components.md#section-components-frontendsrcpagesnotessections).

### The personal mark

- A `personal`-scope section carries a small circled **P** after its title,
  "Personal - only you see your rows here".
- 優點, 缺點 and 優缺點, whose writer picks each row's kind (`kind_choice`), carry a
  circled **M**, "Mixed - public rows everyone reads, plus your own personal rows".
- Catalogue sections, and the other mixed ones, whose personal rows already wear a
  "Mine" chip, carry neither.

### The draft popup

Every Add - a section header's, and a hierarchical row's Add under it - opens the
new row's form in a floating panel rather than at the end of its card, so a long
section never puts the form a scroll away from its button. Editing an existing row
stays inline, in the row's place.

- It is a **non-modal** dialog: no backdrop, focus trap or scroll lock, so the page
  behind stays readable, scrollable and selectable, and text can be copied from the
  existing rows into it.
- It opens docked at the bottom right, titled "Add to <section>" (or "Add under
  <row>"), takes focus, drags by its header, scrolls inside itself, and sits under
  the modals. Two open at once step apart so neither hides the other.
- It closes only through Save, Cancel or its ×, which is Cancel: never on Escape or
  an outside click, which with the page still in use are what a reader does while
  copying.

### Reordering

Every list section the viewer may write, with two rows or more the viewer may move,
carries a grip per such row: drag it, or press ArrowUp / ArrowDown on it.

- Rows are only ever reordered within their own section; sections and groups of
  sections have a fixed place.
- Each move sends the section's whole order - in a mixed section, the order of the
  viewer's kind of row - through `PATCH /api/notes/reorder`. The page shows it at
  once and disables that section's grips until the save settles.
- The grip moves a row by its place among all the rows, folded or not, so the last
  row shown can be moved past the fold, which unfolds the section. The row being
  edited has no grip.
- The flat shapes share one implementation; `StructuredSection` has its own,
  because it orders a tree and groups.
- A locator-led section (`episode_text`) is ordered by hand like the rest, not by
  its locator: a locator is free text — an episode, a chapter, a boss, a source —
  and has no order to sort by.

## Series and franchise notes on an entry

An entry's notes also show what its **series** and its **franchise** say in
the same sections. They are plugged into the entry's own section cards, not
drawn as a block of their own, because the reader of an entry's 伏筆 wants the
series-wide 伏筆 beside it.

- **Where.** The entry detail pages only, which pass the series and franchise rows
  they already resolve for the header. The Modify tabs and the Add page's notes
  panel show the entry's own rows alone.
- **Which sections.** Only sections the entry itself has: a group's row in a section
  the entry's owner type lacks (a franchise's `symmetry` on a game) is not shown.
  - Singleton sections take none: a singleton is one editable textarea, not a list a
    group's row can join.
  - 名言 Quotes takes nothing, because the registry offers it on entries alone - a
    quote is said in one work.
- **Memes.** A meme is a row of the `meme` table, not a note, so a group's memes are
  read from `GET /api/meme/?owner_type=series｜franchise&owner_id=` and drawn after
  the entry's own under the same headings.
  - They have no Edit, Delete or Add, and the favourite star is a mark rather than a
    toggle, shown only on a row the viewer has favourited.
  - Nothing is fetched for a viewer without the `quotes_memes` feature, and a refused
    or failed read leaves that group out.
- **Order.** The entry's own rows first, unchanged and editable; then the series'
  rows; then the franchise's. Each group's rows are their own sub-list, never
  interleaved with the entry's and never part of its reorder.
- **Labelled.** Each sub-list sits under a "From series" / "From franchise" heading
  with the group's display name, linked to the group's page - there is no separate
  notes route; Notes is a tab on that page.
- **Read-only.** A group's rows are drawn by the section's own component in its read
  view, hierarchical, structured and music ones included, so no row gets Edit,
  Delete, a grip, a quick-edit input or an Add-child button. The entry cap applies
  per sub-list.
- **Visibility.** Each group's rows come from
  `GET /api/notes?owner_type=series｜franchise&owner_id=`, the endpoint the group's
  own page reads, so personal-scope sections return the viewer's own rows, gated
  sections return none, and a group the viewer may not see answers 404.
  - A group whose fetch fails contributes nothing and raises no banner: the entry's
    own notes are the page's subject.
  - The rows are fetched once per group and are not refetched after a mutation on the
    entry; nothing on the entry page writes them.
- **Empty sections.** A section with no rows of its own but some of its groups' counts
  them: its card and its group card open rather than collapse, the count shows the
  total, and its "No entries." hint is not drawn. Memes counts its groups' memes the
  same way.
- **Nothing to show.** An entry with no series or franchise, or an anime movie (no
  `series_id`) for the series half, shows nothing extra.

The plumbing is in `GroupNotes.jsx` and the section-card context in
`sections/ui.jsx`; no shape component knows about it. The notes page fetches through
`pages/notes/api.js` rather than TanStack Query, so the group rows do too.
