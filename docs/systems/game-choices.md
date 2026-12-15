# Game Choices

Last verified: 2026-12-15

Rules: [R12](../business-logic/R12-personal-tracking.md#game-choice-graph-game-h-game-data); the editor: [P2](../business-logic/P2-editors.md#game-choice-graph-game-h-game).

## What this is for

A game's choice graph maps where its story splits. Every piece of it is an **item**: a **block** (a part of the story, whose **kind** is start, part or ending), a **choice** (something the player picks) or a **condition** (something the game decides - a roll, an earlier decision, affection ≥ 5). All three are the same shape and connect the same way; the type is for the reader, and only a block has a kind. Items are joined by **connections**: plain arrows from one item to another. Paths may rejoin and the story may loop back to a hub, so it is a directed graph, not a tree.

The **main story** is every item in no group. A game may also have named **groups** - a side quest, say - each its own story on its own tab; a connection never leaves its group. One graph per game or h-game, shared by everyone and written by catalogue admins. On top of it each person keeps their own **marks** - a done tick and a private note on any item - and their own 存檔 Saves can each be pinned to an item.

The main story is drawn as a still preview card on the game and h-game detail pages. The whole graph opens in a popup ("View all") or on a page of its own ("Open page"), where it is browsed, marked and edited.

Nothing derives the graph. It exists because somebody drew it.

## Model

Four tables, `app/models/game_choice.py`: every column and constraint is in [data-model.md](../data-model.md#game_choice_group-game_choice_node-game_choice_edge-game_choice_mark). All four hang off `media.system_id`, as `game_copy` does, so one set of tables covers game and h-game. Each table's primary key is `system_id`; the API sends it as `id`. Column order is the Sheets column order (`format_model_for_sheet` walks `__table__.columns`).

An item is a `game_choice_node` row (`type`, and `kind` on a block only - a CHECK). A connection is a `game_choice_edge` row: two items, an order among the connections leaving the first, nothing else; an item never connects to itself and two items connect at most once (a CHECK and a unique constraint). A group is a `game_choice_group` row, and an item's `group_id` names it (NULL: the main story). A mark (`game_choice_mark`) is one person's mark on one item.

### The revision is irreversible

`c1h2oitems3` turns every branch - an edge that was a `choice` or a `condition` with a title - into an item carrying the branch's own uuid, a connection from its block to it and, when it led somewhere, a connection from it on; marks on a branch move to that item, and duplicate links collapse to one. It declares `irreversible = True`, so `deploy/migrations downgrade` never steps over it: once a choice is an item it may gain several parents and children, which no branch can hold. Going back means restoring the dump the deploy took. Its downgrade, run by hand or by the migration tests, restores the old shape only for a graph of blocks and connections - every connection becomes a link - and refuses, changing nothing, while any group, choice or condition exists.

## Rules

### Items, groups and connections - `app/routers/game_choice.py`

| Rule | Behaviour | Where |
| --- | --- | --- |
| Owner | The game must exist, be visible to the caller and be a `game` or `h-game` (`GRAPH_OWNER_TYPES`, which is `GAME_OWNERS`). Hidden or missing → `404` "Game not found."; a visible entry of another type → `422` | `_require_game` (`require_visible_media`) |
| Type and kind | `type` is `block`, `choice` or `condition` (default `block`), else `422` "Unknown item type …". A block's `kind` is `start`, `part` or `ending` (default `part`), else `422` "Unknown block kind …"; a choice or a condition stores no kind, whatever was sent. A PATCH turning a block into a choice drops its kind; turning one into a block gives it the kind sent, or `part` | `_validate_type_kind` |
| Title | Trimmed; blank → `422` "An item needs a title." A group's name likewise: "A group needs a name." | `_validate_title`, `_validate_name` |
| Group | A new item's `group_id` must be one of the game's groups, else `422` "The group must be one of this game's groups."; an item never changes group | `_validate_group` |
| Connection | Both ends items of the edge's game (`422` "Both ends of a connection must be items of the same game."), in the same group (`422` "… in the same group."), not the same item (`422` "An item cannot connect to itself."), and not already connected (`409` "These items are already connected.") | `create_edge` |
| Blank text | An item's `content` and a mark's `note` are trimmed, and a blank one is stored as NULL | `_blank_to_none`, `write_mark` |
| Order | A new item takes `sort_index` after every item of the game; a new connection after the connections already leaving its item; a new group after the game's groups | `_last_node_sort`, `connect`, `create_group` |
| Bad path id | Not a uuid, or names no row → `404` "Node not found." / "Edge not found." / "Group not found." | `_uuid_or_404` and the `_get_*_or_404` helpers |

### Rewiring an item - `app/services/domain/game_choice.py`

"A leads to B" means a connection from A to B. Each operation below is one commit, and a new item always goes in the group of the item it is made from.

**What follows an item** (its **tree**, `tree_from`): the item, and every item of its group reachable from it that no root of that group reaches without passing through it. A group's roots are the layout's (`graph_roots`, mirroring step 1 of `choiceLayout`): its start blocks; failing those, its items nothing leads to; failing those, its first item by `sort_index`. So an item shared with another path is not in the tree, nor is an ancestor a loop returns to.

| Operation | Behaviour | Where |
| --- | --- | --- |
| Add next (`POST /nodes/{id}/next`) | A new item, and a connection from this one to it | `create_next`, `connect` |
| Insert after (`POST /nodes/{id}/insert`, `position: "after"`) | A new item takes over every connection out of this one, in order, and this one leads to it: A → B and C becomes A → D → B and C | `insert_beside` |
| Insert before (`position: "before"`) | Every connection into this one now leads to the new item, and the new item leads to this one. Any other `position` → `422` "Insert an item 'after' or 'before' another." | `insert_beside` |
| Unlink alone (`POST /nodes/{id}/unlink`, `with_tree: false`) | The item stays and loses every connection. When it leads to exactly **one** other item, every connection into it goes on there instead (A → B → C becomes A → C), except one that would connect an item to itself or repeat a connection it already has, which is deleted. When it leads to none or several, every connection into it is deleted | `unlink_alone` |
| Unlink with what follows (`with_tree: true`, the default) | Every connection into the item from outside its tree is deleted; the tree keeps its own connections, a loop back into it included | `unlink_tree` |
| Delete alone (`DELETE /nodes/{id}`) | Unlinked alone, so its neighbours are joined, then deleted | `unlink_alone`, `delete_items` |
| Delete with what follows (`DELETE /nodes/{id}?with_tree=true`) | Every item of its tree is deleted; nothing is joined | `delete_items` |
| Disconnect (`DELETE /edges/{id}`) | The one connection goes; its items stay | `delete_edge` |

### Deletes

| Delete | What goes with it |
| --- | --- |
| An item | Every connection into or out of it and every mark on it (foreign keys, `ON DELETE CASCADE`), and `choice_node` is removed from the `fields` of every note naming it (`clear_save_links`). None of it is recorded in Data History. |
| A group | Every item in it (foreign key), each as above, the save links cleared first. |
| A connection | Nothing else. |
| A game | All four tables' rows for it (foreign keys onto `media`). |
| A user | Their marks (foreign key onto `users`). |

`clear_save_links` is one `UPDATE note SET fields = fields - 'choice_node' WHERE fields->>'choice_node' = :node_id`, so the rest of each save's fields are left as they were. Saves are personal, so this rewrites other users' rows; that is correct, because the item they named no longer exists.

### Personal marks - `write_mark` in `app/services/domain/game_choice.py`

The graph is shared, but whether you have reached an item, and what you thought of it, is yours. A mark is that: `done` plus a `note`, on one item of any type.

- **Who may write one**: a signed-in account holding `self.personal_notes` - the same gate as a personal note. Anyone else gets `401` "You may not write personal notes." (`_authorize_mark`). The `admin` role has every `self.*` key locked off, so the admin account holds no marks and cannot write one, as it holds no personal notes.
- **Who sees one**: only its owner. The graph read returns the caller's own marks, and `[]` for a caller who may not hold any (a guest, the `admin` account) (`_viewer_marks_user`).
- **An upsert of the whole mark**: `PUT` sends `{done, note}`; the row is created or overwritten. A mark that is not done and has no note says nothing, so it is deleted rather than stored, and the response carries `id: null`.
- Marking needs the game visible, as reading it does.

### The save link

A save (the personal 存檔 Saves note section, `saves` in `app/utils/note_sections.py`) has an **At node** field, key `choice_node`, of the field type `choice_node` (`FIELD_CHOICE_NODE`). It holds an item's uuid in `note.fields["choice_node"]`, beside `based_on`; there is no column for it and no migration of `note`. It may name an item of any type, in any group.

| Rule | Where |
| --- | --- |
| The value must be a string that parses as a uuid | `_check_field` in `app/schemas/note.py` (422 via `validate_note_payload`) |
| It must name an item of the note's **own** game | `_require_choice_nodes` in `app/routers/note.py`, on POST and on the merged row of a PATCH: `422` "At node must be a node of this game's choice graph." |
| A blank value clears the link and is not checked | same |
| Many saves may sit at one item; a save sits at most at one | the field is one value |
| Deleting the item, alone, in a tree or with its group, removes the key from every save naming it | `clear_save_links` |

The graph endpoint does not send saves. The page already holds the viewer's own `saves` rows through its `NotesProvider`, so the notes router stays the only place that decides whose saves a viewer sees, and the graph overlays them client-side.

## API

Router: `app/routers/game_choice.py`, prefix `/api/game-choice`, kept apart from the generic media factory as `media_relation` is. Schemas: `app/schemas/game_choice.py`. Frontend endpoint map: `endpoints.gameChoice` in `frontend/src/api/endpoints.js`.

| Method & path | Auth | Params / body | Response | Errors |
| --- | --- | --- | --- | --- |
| `GET /graph` | public, viewer-aware | query `game_id` | `GameChoiceGraphResponse` `{groups, nodes, edges, marks}`. Group: `id, game_id, name, sort_index`. Item: `id, game_id, group_id, type, kind, title, content, sort_index`. Connection: `id, game_id, from_node_id, to_node_id, sort_index`. Mark: `id, node_id, done, note`. Each list ordered by `sort_index`, then creation; marks are the caller's own | `404` game hidden or unknown; `422` not a game |
| `GET /nodes/{node_id}/tree` | public, viewer-aware | — | `{node_ids}`: the item first, then the rest of its tree in graph order | `404` |
| `POST /groups` | `manage.catalog` | `game_id, name, sort_index?` | `201` group | `404`; `422` name / not a game |
| `PATCH /groups/{group_id}` | `manage.catalog` | any of `name, sort_index` | group | `404`; `422` |
| `DELETE /groups/{group_id}` | `manage.catalog` | — | `204`; its items deleted | `404` |
| `POST /nodes` | `manage.catalog` | `game_id, group_id?, type? = "block", kind?, title, content?, sort_index?` | `201` item, connected to nothing | `404`; `422` type / kind / title / group / not a game |
| `PATCH /nodes/{node_id}` | `manage.catalog` | any of `type, kind, title, content, sort_index` | item | `404`; `422` |
| `DELETE /nodes/{node_id}` | `manage.catalog` | query `with_tree? = false` | `204` | `404` |
| `POST /nodes/{node_id}/next` | `manage.catalog` | `type? = "block", kind?, title, content?` | `201` the new item | `404`; `422` |
| `POST /nodes/{node_id}/insert` | `manage.catalog` | as `/next`, plus `position` (`after` / `before`) | `201` the new item | `404`; `422` position / type / kind / title |
| `POST /nodes/{node_id}/unlink` | `manage.catalog` | `with_tree? = true` | `204` | `404` |
| `PUT /nodes/{node_id}/mark` | `self.personal_notes` | `done, note?` | `GameChoiceMarkResponse`; `id: null` when the write removed the mark | `401`; `404` |
| `POST /edges` | `manage.catalog` | `game_id, from_node_id, to_node_id, sort_index?` | `201` connection | `404`; `409` already connected; `422` per the connection rule |
| `DELETE /edges/{edge_id}` | `manage.catalog` | — | `204` | `404` |

A missing capability is `401`, as everywhere ([../authorization.md](../authorization.md)).

## UI

Files: `frontend/src/components/game-choices/`, `frontend/src/lib/choiceLayout.js`, `frontend/src/api/mutations/useGameChoiceMutations.js`. Drawn with `@xyflow/react`, as the relations canvas is.

### Where it appears

| Surface | Component | Mode |
| --- | --- | --- |
| `Game.jsx`, `HGame.jsx`: the 分歧 Choices slip right after the Progress and Todo slip, inside the page's `NotesProvider` | `ChoiceGraphCard` | still preview of the main story |
| "View all" from that card | `ChoiceGraphModal` | browse, mark, edit, every group on its own tab |
| "Open page" from that card: `/choices/game/:publicId`, `/choices/h-game/:publicId` | `ChoicesPage` (`pages/detail/ChoicesPage.jsx`) | the popup's workspace (`ChoiceGraphWorkspace`) filling the window under the nav, with **Back to the page** in place of Close |
| A save's form and row in the 存檔 Saves section | `ChoiceNodeSelect`, `ChoiceNodeName` (`ChoiceNodeField.jsx`), rendered by `StructuredSection` for a `choice_node` field | a select of this game's items, grouped Start / Part / Ending / Choice / Condition, a side group's item followed by its group's name; a tag "At node: {title}" |

### Data

`useChoiceGraph(gameId)` is the graph read, keyed `["game-choice-graph", gameId]`; `useChoiceTree(gameId, nodeId, enabled)` reads an item's tree under the same key prefix, so it is refetched with the graph. Every write (`useCreateChoiceGroup`, `usePatchChoiceGroup`, `useDeleteChoiceGroup`, `useCreateChoiceNode`, `usePatchChoiceNode`, `useDeleteChoiceNode`, `useAddNextChoiceNode`, `useInsertChoiceNode`, `useUnlinkChoiceNode`, `useCreateChoiceEdge`, `useDeleteChoiceEdge`, `useSetChoiceMark`) invalidates that prefix when it settles. No optimistic update: the graph is small and the layout is a pure function of the rows. The card, the popup, the page and every save's select share that one query.

`useChoiceGraphView(gameId)` adds the viewer's saves: it reads `notes` and `reloadNotes` from the page's provider through `useOptionalNotes()`, and `savesByNode` groups the `saves` rows by their `fields.choice_node`. Outside a provider there are simply no save badges. After an item is deleted the modal calls `reloadNotes`, since the server has just cleared every save's link to it. The pure readers of the rows are in `choiceGraphData.js` (`ITEM_TYPES`, `BLOCK_KINDS`, `itemLabel`, `groupGraph`, `edgesFrom`, `edgesInto`, `marksByNode`, `endingCounts`, `blocksOfKind`, `itemsByLabel`, `savesByNode`).

### Card - `ChoiceGraphCard.jsx`

A still picture of the main story: fixed height (`h-64`), fitted to view, no pan, zoom or clicks. Its header carries the endings count over the whole graph, the main story's and every group's (`endingCounts`) - "x / y endings", x the endings the viewer marked done, for a viewer who can mark, and "y endings" for anyone else - then **View all** and **Open page**. Parts and choices are not counted. A group's items are not drawn in the preview; they are on the tabs. Loading, error and empty states each read in place. A graph with no items says "No story parts yet." and offers a manage.catalog holder **Add the first block**, which opens the modal on the new-item form.

### Popup - `ChoiceGraphModal.jsx`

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

### Permissions in the page

Two different gates, as on the server. `isAdmin` (AuthContext: holds `manage.catalog`) shows every edit control. `canMark` is `has("self.personal_notes")`, a plain membership test as on the server, so the `admin` account - which reads no game page at all - would see no Mine section and no done count either. Hiding is cosmetic: the server refuses what the page hides.

### Layout - `frontend/src/lib/choiceLayout.js`

`choiceLayout(nodes, edges, marks)` lays out one story - a tab's items and connections - and returns `{items, arrows}`: for every item a top-left position, a size, a rank and a branch, and for every connection an arrow with its waypoints (`points`). Pure, DOM-free, unit-tested (`choiceLayout.test.js`); the same rows always draw the same way. The steps:

1. **Roots**: the `start` blocks; failing those, the items nothing leads to; failing those, the first by `sort_index`.
2. **Back arrows**: an iterative depth-first walk from the roots marks every arrow that leads back to an item still on the walk's stack. Those are returns, drawn differently and left out of ranking, which makes the rest acyclic. Items no root reaches are walked afterwards, in `sort_index` order.
3. **Branches**: a story with two or more starts is drawn as one branch per start, side by side in start order (`sort_index`), `CHOICE_BRANCH_GAP` (96) apart, all tops level. A start's branch is every item its forward arrows reach without passing through another start. An item several starts reach belongs to the first of them, and the later start's arrow crosses over to it. Items no start reaches form one last branch at the right. A story with one start, or none, is one branch. Each branch is ranked, ordered and placed on its own. An arrow from one branch to another plays no part in that and is drawn as a plain curve between them.
4. **Ranks**: within a branch, an item's rank is its longest path from an item nothing in the branch leads to - longest, so a rejoin sits below every path that rejoins there.
5. **Lanes**: a forward arrow that skips ranks gets a lane, one narrow virtual item (`CHOICE_LANE_WIDTH`, 8) in every rank it passes, ordered and placed like a real item. So an item never sits on an arrow passing its rank. These are the usual layered-layout (Sugiyama) waypoints.
6. **Order within a rank**: an item, or a lane, under its leftmost parent, in the order of that parent's connections. `sort_index` only breaks ties, such as between items nothing leads to, so the order items were created in never crosses two arrows.
7. **Place**: a rank is as tall as its tallest item, and the next starts `CHOICE_RANK_GAP` (44) below it. Items and lanes sit side by side `CHOICE_COLUMN_GAP` (32) apart, each item vertically centred in its rank. An arrow's `points` are its lane's top and bottom in each rank it passes, so it runs straight down through a rank and bends only between ranks. Nothing overlaps, whatever the sizes.

**Sizes are estimated from the content, not measured.** `sizeOf(item, note, done)` computes an item's width and height from its title, its shared description, the viewer's note and the done check, with `textWidth(text, charWidth)` counting a CJK or other full-width character as two Latin ones. Every line counts, with no cap. Wrapped text is counted 1.1× wide, so the estimate errs tall, and a description's or note's own line breaks each start a line. A title-only item is as wide as its title, within the type's bounds. A description or a note widens it to the maximum. A block uses `BLOCK` (120-220 px wide), a choice or a condition `PILL` (72-180 px). The components apply the width and use the height as a minimum, with the same paddings and line heights, so layout and drawing agree. Text the estimate fell short of grows the box rather than being cut.

### Drawing - `ChoiceGraph.jsx`, `ChoiceNode.jsx`, `ChoicePill.jsx`, `ChoiceEdge.jsx`

- **A block** (`ChoiceNode`) is a plain rectangle. Kind is drawn only where it matters to the story's shape: a start carries a play icon, an ending a flag; a part carries nothing.
- **A choice or a condition** (`ChoicePill`) is a pill on an accent tint, in smaller type, led by its type's icon - `fa-code-branch` for a choice, `fa-circle-question` for a condition. A title-only pill is fully round; one with a description or note rounds only its corners.
- Either shows its whole title and description, and the viewer's whole note behind a note icon, wrapped and never cut.
- **Done** is the accent: a done item gets a brand border, ring and check, and an arrow between two done items - a path taken - is drawn thicker in the brand colour, as is the selected arrow.
- **Saves**: an item with saves at it wears a badge at its corner (`SaveBadge`) - a disk icon and the slot numbers - with a tooltip listing each save.
- **Arrows** (`ChoiceEdge`) carry no text. A forward arrow is a curve from the bottom of one item to the top of the next. One that skips ranks follows its lane's points (`pathThrough`), one vertical curve per step. A **return** (a back arrow) is a dashed, stepped line out of the right side of the later item into the right side of the earlier one, so a loop reads as "goes back to". Return handles are never offered for a drag.
- Stroke colours come from theme tokens through `tokenColor` (exported by `components/relations/RelationGraph.jsx`), because React Flow's arrowhead markers cannot resolve `var(...)`. `colorMode` follows `useThemeOrLight()`.

## Sheets

Four tabs, registered in `app/services/pipelines/tabs.py` right after "Game Copy", for the same reason: each table's `game_id` is a real FK onto `media`. Order: **"Game Choice Group"**, **"Game Choice Node"** (an item may name a group), **"Game Choice Edge"** (both ends are FKs onto items), then **"Game Choice Mark"** (it names one item). Parsers: `parse_game_choice_group_from_sheet`, `parse_game_choice_node_from_sheet`, `parse_game_choice_edge_from_sheet`, `parse_game_choice_mark_from_sheet` in `app/utils/formatter.py`.

- **Groups, items and connections travel with their uuid.** They are written by hand on one machine, and a save's `fields.choice_node` names an item by that uuid, so the Note tab, further down the list, needs nothing translated. A sheet row breaking a CHECK fails the tab at its commit.
- **An older node tab still Pulls.** A row without `type` is a block, and a block of the old kind `choice` or `scene` reads as a `part`.
- **An older edge tab is refused.** A tab backed up while an edge could be a branch carries `kind`, `title` or `option`; a branch is now an item, which the node tab has already restored without it, so Pull refuses the whole tab with "This Game Choice Edge tab was backed up before choices and conditions became items. Back up from a machine that has the new graph first, then Pull." (`_refuse_stale_shape` in `pull.py`) rather than restore half a graph.
- **An older mark tab still Pulls.** A row naming `edge_id` marked a branch, which is now the item carrying the same uuid, so the parser reads it as `node_id`; `RENAMED_HEADERS` lists `edge_id` for the tab, so the header is not reported as unexpected.
- **Marks are personal and restored like Game Copy.** Pull files every mark under the installation owner (`installation_owner_id`) rather than the `user_id` the sheet carries, which names whichever database wrote it; with no installation owner the row is skipped and reported as `no installation owner` ([google-sheets.md](../external-sources/google-sheets.md#the-installation-owner)). Marks are written through the page on each machine, so the same person's mark carries a different `system_id` here and there: "Game Choice Mark" is in `DERIVED_IDENTITY_KEYS` (`app/services/pipelines/pull.py`) with the natural key `(user_id, node_id)` - what the unique constraint names - so a mark whose uuid is unknown here updates the local mark on the same item rather than inserting beside it.

The full tab list and its ordering contract are in [../external-sources/google-sheets.md](../external-sources/google-sheets.md).

## Related

- Tests: `tests/api/test_game_choice.py` (gates with both the allow and the refuse case, items, groups, connections, every rewiring operation, deletes and save links, marks), `tests/unit/test_game_choice_tree.py` (roots, trees and next items), `tests/api/test_game_choice_sheets.py` (the round trip and the older tabs), `tests/api/test_choice_items_migration.py` (the revision's data half), `tests/unit/test_game_note_sections.py` (the `choice_node` field); frontend `frontend/src/lib/choiceLayout.test.js`, the `*.test.jsx` files in `frontend/src/components/game-choices/`, and `frontend/src/pages/notes/sections/StructuredSection.choiceNode.test.jsx`.
- Why the graph has tables of its own, why it is shared while marks are personal, why no positions are stored and why the save link is a note field: [../notes/decisions/2026-10-05-game-choice-graph.md](../notes/decisions/2026-10-05-game-choice-graph.md). Why blocks, choices and conditions are one shape, why groups are tabs with no connection between them, and why the revision is irreversible: [../notes/decisions/2026-12-13-choice-items-are-one-shape.md](../notes/decisions/2026-12-13-choice-items-are-one-shape.md). Why removing an item joins its neighbours only when it leads to one item, why a tree is what only that item reaches, and why its count comes from the server: [../notes/decisions/2026-12-12-moving-choice-blocks.md](../notes/decisions/2026-12-12-moving-choice-blocks.md).
- The notes registry and the Saves section: [notes.md](notes.md). The relations canvas this is modelled on: [relations.md](relations.md).
