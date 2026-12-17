# UI

Last verified: 2026-12-15

Files: `frontend/src/components/game-choices/`, `frontend/src/lib/choiceLayout.js`, `frontend/src/api/mutations/useGameChoiceMutations.js`. Drawn with `@xyflow/react`, as the relations canvas is.

## Where it appears

| Surface | Component | Mode |
| --- | --- | --- |
| `Game.jsx`, `HGame.jsx`: the 分歧 Choices slip right after the Progress and Todo slip, inside the page's `NotesProvider` | `ChoiceGraphCard` | still preview of the main story |
| "View all" from that card | `ChoiceGraphModal` | browse, mark, edit, every group on its own tab |
| "Open page" from that card: `/choices/game/:publicId`, `/choices/h-game/:publicId` | `ChoicesPage` (`pages/detail/ChoicesPage.jsx`) | the popup's workspace (`ChoiceGraphWorkspace`) filling the window under the nav, with **Back to the page** in place of Close |
| A save's form and row in the 存檔 Saves section | `ChoiceNodeSelect`, `ChoiceNodeName` (`ChoiceNodeField.jsx`), rendered by `StructuredSection` for a `choice_node` field | a select of this game's items, grouped Start / Part / Ending / Choice / Condition, a side group's item followed by its group's name; a tag "At node: {title}" |

## Data

`useChoiceGraph(gameId)` is the graph read, keyed `["game-choice-graph", gameId]`; `useChoiceTree(gameId, nodeId, enabled)` reads an item's tree under the same key prefix, so it is refetched with the graph. Every write (`useCreateChoiceGroup`, `usePatchChoiceGroup`, `useDeleteChoiceGroup`, `useCreateChoiceNode`, `usePatchChoiceNode`, `useDeleteChoiceNode`, `useAddNextChoiceNode`, `useInsertChoiceNode`, `useUnlinkChoiceNode`, `useCreateChoiceEdge`, `useDeleteChoiceEdge`, `useSetChoiceMark`) invalidates that prefix when it settles. No optimistic update: the graph is small and the layout is a pure function of the rows. The card, the popup, the page and every save's select share that one query.

`useChoiceGraphView(gameId)` adds the viewer's saves: it reads `notes` and `reloadNotes` from the page's provider through `useOptionalNotes()`, and `savesByNode` groups the `saves` rows by their `fields.choice_node`. Outside a provider there are simply no save badges. After an item is deleted the modal calls `reloadNotes`, since the server has just cleared every save's link to it. The pure readers of the rows are in `choiceGraphData.js` (`ITEM_TYPES`, `BLOCK_KINDS`, `itemLabel`, `groupGraph`, `edgesFrom`, `edgesInto`, `marksByNode`, `endingCounts`, `blocksOfKind`, `itemsByLabel`, `savesByNode`).

## Card - `ChoiceGraphCard.jsx`

A still picture of the main story: fixed height (`h-64`), fitted to view, no pan, zoom or clicks. Its header carries the endings count over the whole graph, the main story's and every group's (`endingCounts`) - "x / y endings", x the endings the viewer marked done, for a viewer who can mark, and "y endings" for anyone else - then **View all** and **Open page**. Parts and choices are not counted. A group's items are not drawn in the preview; they are on the tabs. Loading, error and empty states each read in place. A graph with no items says "No story parts yet." and offers a manage.catalog holder **Add the first block**, which opens the modal on the new-item form.

## Popup - `ChoiceGraphModal.jsx`

`ChoiceGraphWorkspace` is the whole graph - header, tabs, drawer, canvas and rail - filling its container; the popup and `ChoicesPage` both draw it, each putting its own control at the header's right end (Close; Back to the page). The popup is the `AnnouncementModal` pattern, wider: `w-[95vw] max-w-7xl h-[90vh]`, at `z-[90]`. A click that starts and ends on the backdrop, or Escape, closes it. A press inside released over the backdrop - selecting a field's text by dragging past the popup's edge - closes nothing. The page behind stops scrolling while it is open, and gets its scroll back however the popup goes away.

Under the header, **tabs**: **Main story**, then one per group in `sort_index` order. A tab shows only its own items and connections, on the canvas and in the rail. A catalogue admin also gets **+ Group** (a name, then the new tab opens), and on a group's tab **Rename group** and **Delete group** (confirmed as "Delete group and n items").

Three columns below:

- **The canvas** in the middle: pan, zoom, controls and a minimap. A drag the server refuses shows its error at the canvas's foot.
- **The right rail** (`w-64`): the tab's **Starts** and **Endings**, each a collapsible list with its count. An item expands in place to its description and, for a viewer who can mark, whether it is done and their note; an ending also shows a done tick in the list. **Show in graph** centres the canvas on it and selects it. Hidden or shown by **Starts & endings** in the header.
- **The left drawer** (`w-80`): opens with whatever is selected or being written, and closes with its own button or a click on the empty canvas.

| Drawer | Shows | Actions (`isAdmin`) |
| --- | --- | --- |
| An item | its kind (a block) or type, title, description, "My saves here", **Comes from** and **Leads to** (each item opens it) | **Edit** (type, kind, title, description), **Add next**, **Insert before**, **Insert after** (each a new item's type - Block by default - kind, title and description; Insert before a start offers Start first, Part otherwise; then the drawer opens the new item), **Link** (Above, the default, or Below, then another item of the tab: one new connection, from this item to the picked one when above and from the picked one to this item when below, through `POST /edges`; nothing else changes, and an item already connected that way is not offered), **Unlink** and **Delete** (With what follows, the default, or This item only; with what follows the button names how many items, counted by `GET /nodes/{id}/tree`) |
| A connection | "From {a} to {b}" | **Disconnect** |
| New item | type, kind, title, description; **Add block** in the header opens it, into the tab's group. The kind starts at Start on an empty tab and Part otherwise | |

For a viewer holding `self.personal_notes` (`canMark`), an item's drawer also holds **Mine**: a **Done** checkbox that saves as it is ticked, and **My note**, which reads as text ("No note." when empty) until the pen beside its label (**Edit note**) opens it, then saves with **Save** or is dropped with **Cancel**. The new-item forms carry **Done** and **My note** too, written to the new item right after it is created. Both answer to `canMark` alone, so a viewer who cannot edit the catalogue still marks and notes.

Dragging on the canvas (admin only): from any item's bottom handle onto another item's top handle adds a connection (`connectionIntent` in `ChoiceGraph.jsx`). Clicking an arrow selects it and opens its drawer. Unlink and Delete confirm in place rather than through `ConfirmModal`, whose own Escape listener would close the popup with it.

Items are never dragged: positions are not stored, so a hand-placed item would jump back on the next refetch.

## Permissions in the page

Two different gates, as on the server. `isAdmin` (AuthContext: holds `manage.catalog`) shows every edit control. `canMark` is `has("self.personal_notes")`, a plain membership test as on the server, so the `admin` account - which reads no game page at all - would see no Mine section and no done count either. Hiding is cosmetic: the server refuses what the page hides.

## Layout - `frontend/src/lib/choiceLayout.js`

`choiceLayout(nodes, edges, marks)` lays out one story - a tab's items and connections - and returns `{items, arrows}`: for every item a top-left position, a size, a rank and a branch, and for every connection an arrow with its waypoints (`points`). Pure, DOM-free, unit-tested (`choiceLayout.test.js`); the same rows always draw the same way. The steps:

1. **Roots**: the `start` blocks; failing those, the items nothing leads to; failing those, the first by `sort_index`.
2. **Back arrows**: an iterative depth-first walk from the roots marks every arrow that leads back to an item still on the walk's stack. Those are returns, drawn differently and left out of ranking, which makes the rest acyclic. Items no root reaches are walked afterwards, in `sort_index` order.
3. **Branches**: a story with two or more starts is drawn as one branch per start, side by side in start order (`sort_index`), `CHOICE_BRANCH_GAP` (96) apart, all tops level. A start's branch is every item its forward arrows reach without passing through another start. An item several starts reach belongs to the first of them, and the later start's arrow crosses over to it. Items no start reaches form one last branch at the right. A story with one start, or none, is one branch. Each branch is ranked, ordered and placed on its own. An arrow from one branch to another plays no part in that and is drawn as a plain curve between them.
4. **Ranks**: within a branch, an item's rank is its longest path from an item nothing in the branch leads to - longest, so a rejoin sits below every path that rejoins there.
5. **Lanes**: a forward arrow that skips ranks gets a lane, one narrow virtual item (`CHOICE_LANE_WIDTH`, 8) in every rank it passes, ordered and placed like a real item. So an item never sits on an arrow passing its rank. These are the usual layered-layout (Sugiyama) waypoints.
6. **Order within a rank**: an item, or a lane, under its leftmost parent, in the order of that parent's connections. `sort_index` only breaks ties, such as between items nothing leads to, so the order items were created in never crosses two arrows.
7. **Place**: a rank is as tall as its tallest item, and the next starts `CHOICE_RANK_GAP` (44) below it. Items and lanes sit side by side `CHOICE_COLUMN_GAP` (32) apart, each item vertically centred in its rank. An arrow's `points` are its lane's top and bottom in each rank it passes, so it runs straight down through a rank and bends only between ranks. Nothing overlaps, whatever the sizes.

**Sizes are estimated from the content, not measured.** `sizeOf(item, note, done)` computes an item's width and height from its title, its shared description, the viewer's note and the done check, with `textWidth(text, charWidth)` counting a CJK or other full-width character as two Latin ones. Every line counts, with no cap. Wrapped text is counted 1.1× wide, so the estimate errs tall, and a description's or note's own line breaks each start a line. A title-only item is as wide as its title, within the type's bounds. A description or a note widens it to the maximum. A block uses `BLOCK` (120-220 px wide), a choice or a condition `PILL` (72-180 px). The components apply the width and use the height as a minimum, with the same paddings and line heights, so layout and drawing agree. Text the estimate fell short of grows the box rather than being cut.

## Drawing - `ChoiceGraph.jsx`, `ChoiceNode.jsx`, `ChoicePill.jsx`, `ChoiceEdge.jsx`

- **A block** (`ChoiceNode`) is a plain rectangle. Kind is drawn only where it matters to the story's shape: a start carries a play icon, an ending a flag; a part carries nothing.
- **A choice or a condition** (`ChoicePill`) is a pill on an accent tint, in smaller type, led by its type's icon - `fa-code-branch` for a choice, `fa-circle-question` for a condition. A title-only pill is fully round; one with a description or note rounds only its corners.
- Either shows its whole title and description, and the viewer's whole note behind a note icon, wrapped and never cut.
- **Done** is the accent: a done item gets a brand border, ring and check, and an arrow between two done items - a path taken - is drawn thicker in the brand colour, as is the selected arrow.
- **Saves**: an item with saves at it wears a badge at its corner (`SaveBadge`) - a disk icon and the slot numbers - with a tooltip listing each save.
- **Arrows** (`ChoiceEdge`) carry no text. A forward arrow is a curve from the bottom of one item to the top of the next. One that skips ranks follows its lane's points (`pathThrough`), one vertical curve per step. A **return** (a back arrow) is a dashed, stepped line out of the right side of the later item into the right side of the earlier one, so a loop reads as "goes back to". Return handles are never offered for a drag.
- Stroke colours come from theme tokens through `tokenColor` (exported by `components/relations/RelationGraph.jsx`), because React Flow's arrowhead markers cannot resolve `var(...)`. `colorMode` follows `useThemeOrLight()`.
