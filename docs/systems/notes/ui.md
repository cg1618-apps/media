# UI

Last verified: 2026-12-16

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
`app/services/domain/entity_remarks.py`. `add_remark(db, owner_type,
owner_id, text, author_id=None)` appends a trimmed row at the end of the
list unless a row with the same trimmed text is already there; its author
defaults to the installation owner (`remark_author_id`). **Sync from cast**
adds the cast row's remark to the original's list, under the editor syncing (`manage.catalog`);
**Calculate's cast sync** gives an original whose list is empty its
highest-ranked cast row's remark as the first row (see
[credits-and-tags.md](../credits-and-tags.md)); a character created inside a
cast save (`cast_save.py`) starts its list with the remark typed for it. An entity **merge**
(`move_entity_notes`, called by `merge_fill.finish_merge`) moves the loser's
rows - remarks, resources and every account's personal rows - onto the survivor, after
the survivor's own rows in each section, before the loser is deleted.

## NotesTemplate

The notes page is three pieces:

| Piece | File | What it is |
| --- | --- | --- |
| `NotesProvider` / `useNotes` | `NotesContext.jsx` | The data. Fetches the registry and the rows, owns the mutations (`onCreate` / `onUpdate` / `onDelete` / `onReorder` — a reorder is applied locally first through the pure `withSectionOrder`, and while one section's reorder is in flight a second one for that section is dropped and the section is told to disable its grips), dispatches a section on its shape (`renderSection`, which also hands each section the `ownerId`) and counts a card's rows (`blockCount`). The value also carries `notes`, `ownerType`, `ownerId` and `reloadNotes`, for a card outside the notes layout that reads the page's rows: the game's choice graph badges each block with the viewer's saves and reloads the notes after deleting an item. `useOptionalNotes()` returns the value, or null outside a provider, for a component that can sit on a notes page or off it. |
| `NotesBlocks` | `NotesTemplate.jsx` | The layout: which sections go in which card. Takes `hideGroups`. |
| `NotesGroup` | `NotesTemplate.jsx` | **One** group's sections with no card of their own, for a screen that puts a group somewhere else. |

`NotesTemplate` is a provider wrapped around `NotesBlocks`, which is what the
**fifteen** thin wrappers under `frontend/src/pages/detail/*Notes.jsx` (e.g.
`AnimeNotes.jsx`, `ComicNotes.jsx`, `FranchiseNotes.jsx`) render — they fix the
owner type and forward the rest.

Four optional props reach the provider through `NotesTemplate` and matter only
to a section declaring the matching registry feature, so no wrapper names a
section: **`owner`** (the owner row) drops a section whose `owner_where` the
row fails (`ownerMatches` in `NotesContext.jsx`; without the row every section
is kept); **`nameSuggestions`** feeds every `names` input; **`groupOrder`** and
**`onGroupOrderChange`** are the owner's stored order for its grouped section
and the callback that saves a new one. Three more carry the [Not needed marks](groups.md#not-needed-sections)
on the game Modify tabs: **`notNeeded`** (the marked keys),
**`onNotNeededChange(key, marked)`**, which draws each card's toggle, and
**`notNeededBusy`**, which disables them while a write is in flight. The
detail pages give the provider the marked keys as **`hiddenSections`** instead. An owner type has at most one grouped
section, so one order suffices. `HComicNotes.jsx` and `HGameNotes.jsx` are
the wrappers passing them - `HGameNotes` without `nameSuggestions`, since an
h-game has no cast.

**The game and h-game detail pages compose the three themselves**, and
`GameNotes.jsx` and `HGameNotes.jsx` exist for their Modify tabs only: each page puts
待辦 Todo inside its Progress slip with `NotesGroup`, and renders everything
else with `NotesBlocks hideGroups={["todo"]}`. One provider wraps both, because
two `NotesTemplate`s would be two fetches of the same two endpoints, two
loading states and two error banners on one page. `hideGroups` and `NotesGroup`
are complementary by construction, and a test asserts the group appears exactly
once when both are used.

| Behaviour | How |
| --- | --- |
| Loads registry + rows in parallel (`fetchSections`, `fetchNotes`), then refetches only rows after a mutation; the registry is static for the session. | `useEffect` / `reloadNotes`. |
| Dispatches on `section.shape` via the `SHAPES` map — every stored shape but `music_status` has a component, `structured` → `StructuredSection` among them; a shape with none renders null. A section the registry marks `hidden` (`music_status`) never gets this far: the provider drops it from `sections` before layout or `blockCount` sees it, so its rows neither render nor count towards the Music card, and hands each song list its row as `typeStatusNote` instead. `external` shapes dispatch on **section key** via `EXTERNAL_SHAPES` (`quotes` → `QuoteSection`, `memes` → `MemeSection`) — the first scoped exception to "the frontend never names sections". An external key with no component renders null. | `renderSection`. |
| `splitBlocks()` splits the registry into `flat` (ungrouped, non-standalone), `groups` (one card per group key, registry order), `standalone`. | `splitBlocks`. |
| The **Notes card** holds the flat sections and **renders only when ≥1 flat section is visible** (`flat.length > 0`). A page whose sections are all grouped has no flat section, so no empty headed card. | JSX near the bottom. |
| Each group renders as its own `GroupCard` *beside* Notes (Music is a peer of Notes, not inside it). Standalone sections (`resources`, `questions`) render lifted out with no wrapper — every shape component already draws its own `SectionCard`. | Same. |
| **Collapse-when-empty**: `GroupCard` and `SectionCard` start collapsed when `count === 0` (`useCollapsed` in `sections/ui.jsx`); the user can toggle either. The exception is `openWhenEmpty`: a song list with a status of its own (`type_status_section`) opens with no songs, because its status says something on its own, and a group holding such a list - 音樂 Music - opens with it, so a new anime's lists all show their status. Notes card wears the same chrome but `showCount={false}`. External sections report their row count via `onCount`; while any is still `null` the card counts as unknown and stays open. | `blockCount`, `reporterFor`. |
| **Entry cap**: a section shows its first **three** rows (`VISIBLE_ENTRIES`) and folds the rest behind a mono "Show all (N)" / "Show less" text button under the list; a section of three rows or fewer has no button. It starts folded on every page load and is per section, per page - nothing is stored. It never hides what is being written: the row being edited stays on screen when the section folds (in its own place in the list), and a new row's draft is not in the list at all (see the next row). Every list shape, `QuoteSection` and `MemeSection` included, gets it from `useEntryCap` + `ShowAllToggle` in `sections/ui.jsx`; a singleton text section's textarea is not a list and has none. `StructuredSection` applies it two ways, below. | `useEntryCap`, `capEntries`, `ShowAllToggle`. |
| **The personal mark**: every section whose `scope` is `personal` - its rows are each viewer's own - carries a small circled **P** after its title (`PersonalBadge`, passed as `SectionCard`'s `personal`, and drawn in a singleton section's own header too), titled "Personal - only you see your rows here" and named "Personal" to a screen reader. The three sections whose writer picks each row's kind (`kind_choice`: 優點, 缺點, 優缺點), which hold public rows beside each viewer's own, carry a circled **M** instead (`MixedBadge`, `SectionCard`'s `mixed`), titled "Mixed - public rows everyone reads, plus your own personal rows" and named "Mixed". Catalogue sections, and the other mixed ones, whose personal rows already wear a "Mine" chip, carry neither. | `PersonalBadge`, `isPersonal`, `MixedBadge`, `isMixedByChoice`. |
| **The draft popup**: every Add - a section header's, and a hierarchical row's Add under it - opens the new row's form in a floating panel (`DraftPopup` in `sections/ui.jsx`) rather than at the end of its card, so a long section never puts the form a scroll away from its button. It is a **non-modal** dialog (`role="dialog"`, `aria-modal="false"`): no backdrop, no focus trap, no scroll lock, so the page behind it stays readable, scrollable and selectable - text can be copied from the existing rows into it. It opens docked at the bottom right of the viewport, titled "Add to <section>" (or "Add under <row>"), takes focus on open, drags anywhere by its header, scrolls inside itself past 80% of the viewport's height, and is portalled to `<body>` at `z-40`, under the modals. It closes only through Save, Cancel or its ×, which is Cancel: never on Escape or an outside click, which with the page still in use are what a reader does while copying. Two open at once step 24px apart so neither hides the other. Editing an existing row stays inline, in the row's place. | `DraftPopup`. |
| **Reordering**: every list section the viewer may write, with two rows or more the viewer may move, carries a grip per such row (`components/ui/Sortable.jsx` — drag it, or press ArrowUp / ArrowDown on it). Rows are only ever reordered within their own section; sections and groups of sections have a fixed place. Each move sends the section's whole order - in a mixed section, the order of the viewer's kind of row - through `PATCH /api/notes/reorder`; the provider shows it at once and disables that section's grips until the save settles. The grip moves a row by its place among all the rows, folded or not, so the last row shown can be moved past the fold, which unfolds the section. The row being edited has no grip. The flat shapes share one implementation (`useRowReorder`, `ReorderList`, `ReorderRow`, `ReorderHandle` in `sections/ui.jsx`); `StructuredSection` has its own, because it orders a tree and groups. A locator-led section (`episode_text`) is ordered by hand like the rest, not by its locator: a locator is free text — an episode, a chapter, a boss, a source — and has no order to sort by. | `onReorder`, `reordering`, `sections/ui.jsx`. |
| Errors from any card show in one banner above all cards (a group card is a sibling of Notes, so an error must not report inside the wrong one). | `error` state. |

## Series and franchise notes on an entry

An entry's notes also show what its **series** and its **franchise** say in
the same sections. They are plugged into the entry's own section cards, not
drawn as a block of their own, because the reader of an entry's 伏筆 wants the
series-wide 伏筆 beside it.

| Rule | How |
| --- | --- |
| **Where.** The entry detail pages only. Each passes the `series` and `franchise` rows it already resolves for its header (`NotesTemplate` / `NotesProvider` props `series`, `franchise`). The Modify tabs and the Add page's notes panel pass neither and show the entry's own rows alone. | `pages/detail/*.jsx`, `*Notes.jsx` |
| **Which sections.** Only sections the entry itself has. A group's row in a section the entry's owner type lacks (a franchise's `symmetry` on a game) is not shown on the entry. Singleton sections take none: a singleton is one editable textarea, not a list a group's row can join. Of the external sections, 梗/迷因 Memes takes the group's memes (next rule); 名言 Quotes takes nothing, because the registry offers it on entries alone - a quote is said in one work. | `groupNotesFor` in `NotesContext.jsx` |
| **Memes.** A meme is a row of the `meme` table, not a note, so a group's memes never arrive with its notes. For an entry showing 梗/迷因 Memes, the provider reads each group's from `GET /api/meme/?owner_type=series｜franchise&owner_id=` - the read the group's own Memes card makes - and they follow the entry's own memes under the same headings as every other section's group rows, drawn by `GroupMemeRows` (`MemeSection.jsx`): the meme's read view with no Edit, Delete or Add, and the favourite star as a mark (`FavoriteStar readOnly`) rather than a toggle, shown only on a row the viewer has favourited. The endpoint takes the `quotes_memes` feature and drops a meme whose owner the viewer may not see; the section is already gone for a viewer without the feature, so nothing is fetched for one, and a refused or failed read leaves that group out. Which external sections take group rows, and how they read and draw them, is `EXTERNAL_GROUP_ROWS`. | `EXTERNAL_GROUP_ROWS`, `api.fetchMemes`, `GroupMemeRows` |
| **Order.** The entry's own rows first, unchanged and editable; then the series' rows; then the franchise's. Each group's rows are their own sub-list, never interleaved with the entry's and never part of its reorder. | `GroupNotes.jsx` |
| **Labelled.** Each sub-list sits under a dashed rule and a mono "From series" / "From franchise" heading with the group's display name, linked to the group's page (`entityPath`) - there is no separate notes route; Notes is a tab on that page. The sub-list is `role="group"` named "From series: <name>". | `GroupNotes.jsx` |
| **Read-only.** A group's rows are drawn by the section's own shape component in its read view - `canWrite={false}`, no mutation handlers, and `bare` (no card, no header, no Add) - so no row gets Edit, Delete, a grip, a quick-edit input or an Add-child button, and the read view is the one the section already has, hierarchical, structured and music ones included. The entry cap applies per sub-list. | `SectionCardProvider` in `sections/ui.jsx` |
| **Visibility.** Each group's rows come from `GET /api/notes?owner_type=series｜franchise&owner_id=` - the endpoint the group's own page reads - so personal-scope sections return the viewer's own rows, gated sections return none, and a group the viewer may not see answers 404. A group whose fetch fails contributes nothing and raises no banner: the entry's own notes are the page's subject. The rows are fetched once per group and are not refetched after a mutation on the entry; nothing on the entry page writes them. | `NotesProvider` |
| **Empty sections.** A section with no rows of its own but some of its groups' counts them: its card and its group card open rather than collapse (the count badge shows the total), and its "No entries." hint is not drawn. Memes counts its groups' memes the same way. | `appendixCount` in `sections/ui.jsx`, `blockCount` |
| **Nothing to show.** An entry with no series or franchise, or an anime movie (no `series_id`) for the series half, shows nothing extra. | `groupOwners` in `NotesProvider` |

The plumbing is one context in `sections/ui.jsx`: the provider wraps a section
in `SectionCardProvider` with an `appendix` (the `GroupNotes` sub-lists) and an
`appendixCount`; `SectionCard` draws the appendix after the section's own body
and adds the count, and a group's own render is wrapped in a `bare` provider so
its `SectionCard` draws its rows and nothing else. No shape component knows
about it. The notes page fetches through `pages/notes/api.js` rather than
TanStack Query - it has never used a query hook - so the group rows do too.
