# Game Choices

Last verified: 2026-12-13

Rules: [R12](../business-logic/R12-personal-tracking.md#game-choice-graph-game-h-game-data); the editor: [P2](../business-logic/P2-editors.md#game-choice-graph-game-h-game).

## What this is for

A game's choice graph maps where its story splits. Its **blocks** are the parts of the story: a start, a part, an ending. Out of a block hang **branches** - a **choice** the player makes, or a **condition** the game decides (a roll, an earlier decision, affection ≥ 5) - and each branch leads to at most one next block. A block may also **link** straight to another block, with no branch between them. Branches may rejoin, a branch may lead back to its own block, and the story may loop back to a hub, so it is a directed graph, not a tree. One graph per game or h-game, shared by everyone and written by catalogue admins. On top of it each person keeps their own **marks** - a done tick and a private note on any block or branch - and their own 存檔 Saves can each be pinned to the block they sit in.

The graph is drawn as a still preview card on the game and h-game detail pages, and opened whole in a popup ("View all") where it is browsed, marked and edited.

Nothing derives the graph. It exists because somebody drew it.

## Model

Three tables, `app/models/game_choice.py`: every column and constraint is in [data-model.md](../data-model.md#game_choice_node-game_choice_edge-game_choice_mark). All three hang off `media.system_id`, as `game_copy` does, so one set of tables covers game and h-game. Each table's primary key is `system_id`; the API sends it as `id`. Column order is the Sheets column order (`format_model_for_sheet` walks `__table__.columns`).

A block is a `game_choice_node` row. A branch and a link are both `game_choice_edge` rows, told apart by `kind`. A mark (`game_choice_mark`) is one person's mark on one block or one branch.

A link takes no mark: `PUT /edges/{edge_id}/mark` on a link answers `422` "Only blocks and branches can be marked." (`mark_edge`). The table does not enforce it - a mark row cannot see its edge's kind - so the router is the only guard.

### The revision is irreversible

`g2c3hbranch4` folds the block kinds `choice` and `scene` into `part`, makes an edge with option text a `choice` titled with it and one without a `link`, renames `option` to `title`, and adds `kind` and `content`. It declares `irreversible = True`, so the platform's rollback will not run its downgrade: once folded, nothing records which part was a choice and which a scene. Run by hand, the downgrade turns every part into a `scene`, drops branch descriptions and reads a condition as an option - and refuses, changing nothing, while any branch leads nowhere or back to its own block, since the older shape cannot hold either.

## Rules

### Graph writes — `app/routers/game_choice.py`

| Rule | Behaviour | Where |
| --- | --- | --- |
| Owner | The game must exist, be visible to the caller and be a `game` or `h-game` (`GRAPH_OWNER_TYPES`, which is `GAME_OWNERS`). Hidden or missing → `404` "Game not found."; a visible entry of another type → `422` | `_require_game` (`require_visible_media`) |
| Block kind | One of the three, else `422` "Unknown node kind …" | `_validate_kind` |
| Block title | Trimmed; blank → `422` "A node needs a title." | `_validate_title` |
| Edge kind | One of the three, else `422` "Unknown edge kind …" | `_validated_edge` |
| Branch | Needs a title (`422` "A branch needs a title."). May have no `to_node_id`; may lead to its own block | `_validated_edge` |
| Link | Needs a target (`422` "A link must lead to a block."), carries no title or description (`422` "A link carries no title or description."), and may not lead to its own block (`422` "A link cannot lead back to its own block.") | `_validated_edge` |
| Same game | Every end an edge names must be a block of the edge's `game_id`, else `422` "Both ends of an edge must be blocks of the same game." A CHECK cannot see across rows, so the router is the only guard | `_validated_edge`, `node_of_game` |
| Blank text | A block's `content`, a branch's `title` and `content`, and a mark's `note` are trimmed, and a blank one is stored as NULL | `_blank_to_none`, `write_mark` |
| `sort_index` | Missing or null is `0` | `create_*`, `update_*` |
| Block PATCH | Only the fields sent (`kind`, `title`, `content`, `sort_index`); a block never moves to another game | `update_node` |
| Edge PATCH | Only the fields sent (`kind`, `to_node_id`, `title`, `content`, `sort_index`), and the merged row is checked as a new one would be. `kind` may switch between `choice` and `condition` only - a branch never becomes a link nor a link a branch (`422` "An edge may only switch between choice and condition."). `to_node_id` may be set or, on a branch, cleared with `null`; the block an edge hangs from never changes | `update_edge` |
| Next part | `POST /edges/{id}/next` creates a block (kind `part` unless sent, after every block already in the game by `sort_index`) and points the branch at it, in one commit. A link is `422` "Only a branch takes a next block, not a link."; a branch already leading somewhere is `409` "This branch already leads to a block." | `create_next` |
| Bad path id | Not a uuid, or names no row → `404` "Node not found." / "Edge not found." | `_uuid_or_404`, `_get_node_or_404`, `_get_edge_or_404` |

### Moving and removing a block — `app/services/domain/game_choice.py`

"A leads to B" means an edge out of A whose `to_node_id` is B: a branch of A, or a link from A. Each operation below is one commit.

**What follows a block** (its **tree**, `tree_from`): the block, and every block reachable from it through branches and links that no root reaches without passing through it. The roots are the layout's (`graph_roots`, mirroring step 1 of `choiceLayout`): the `start` blocks; failing those, the blocks nothing leads to (a branch looping onto its own block is not an entrance); failing those, the first block by `sort_index`. So a block shared with another path is not in the tree, nor is an ancestor a loop returns to; a block no root reaches is in the tree of whatever leads into it.

| Operation | Behaviour | Where |
| --- | --- | --- |
| Remove from story (`POST /nodes/{id}/detach`) | The block stays and loses its connections. When it leads to exactly **one** distinct block other than itself, every edge into it from another block now leads there instead (A → B → C becomes A → C). When it leads to none or to several, a branch into it leads nowhere and a link into it is deleted. A link is also deleted rather than retargeted when it would lead back to its own block or duplicate a link its block already has to that target; a branch may end up leading to its own block. The block's own branches stay on it, leading nowhere; its own links are deleted | `splice_out` |
| Move alone (`POST /nodes/{id}/move`) | Removed from the story as above, then connected under the target: under a **block**, by a new link from it (`sort_index` after that block's other edges); under a **branch**, as its next part | `splice_out`, `attach_under` |
| Insert after (`POST /nodes/{id}/insert`, `position: "after"`) | A new block takes over every edge out of the block - its branches and its links, in their order - and the block links to it: A → B and C becomes A → D → B and C. A branch that looped onto the block now loops onto the new one, the block that now asks. The new block goes after every block by `sort_index`; the link after the block's other edges (it has none left) | `insert_beside` |
| Insert before (`position: "before"`) | Every edge into the block from another block now leads to the new one, and the new one links to the block. A branch looping onto the block stays on it. Any other `position` → `422` "Insert a block 'after' or 'before' another."; kind and title as on a new block | `insert_node`, `insert_beside` |
| Move with what follows (`with_tree: true`) | The block keeps every edge out of it, so its tree comes along. Every edge into it from outside its tree is closed - a branch leads nowhere, a link is deleted; a loop back into it from inside its tree stays. Then connected under the target as above | `tree_from`, `cut_entrances`, `attach_under` |
| Move target | Exactly one of `to_node_id` / `to_edge_id`, else `422` "Move a block under one block or one branch."; a block of the same game, else `422` "The target must be a block of the same game."; a branch of the same game, else `422` "The target must be a branch of the same game."; a link → `422` "Only a branch takes a next block, not a link."; the block itself or one of its own branches → `422` "A block cannot move under itself."; a branch already leading somewhere → `409` "This branch already leads to a block.", checked before anything changes. With `with_tree`, a target block in the tree, or a branch hanging from one, → `422` "A block cannot move under what follows it.", since the moved part would have no way in; a shared block is not in the tree and is allowed | `_move_target`, `move_node` |

### Deletes

| Delete | What goes with it |
| --- | --- |
| A block (`DELETE /nodes/{id}`) | First removed from the story as `detach` does, so A → B → C becomes A → C, and a branch into a block that leads to none or several leads nowhere. Then every edge **out** of it, and every mark on the block or on those edges (foreign keys), and `choice_node` is removed from the `fields` of every note naming the block (`clear_save_links`). One commit covers all of it; none of it is recorded in Data History (`splice_out`, `delete_blocks`). |
| A block and what follows (`DELETE /nodes/{id}/tree`) | Every block of its tree, each with its edges out and its marks. Nothing is joined: every **link into** the tree from a block that stays is deleted first, since `SET NULL` would leave a link the CHECK refuses, and every **branch into** it survives, leading nowhere again (`ON DELETE SET NULL`), keeping its title, description and marks. Edges from the tree into blocks that stay go with their blocks. Every save naming a deleted block loses its `choice_node`. One commit (`delete_blocks`). |
| An edge | Its marks (foreign key). The blocks it joins are untouched. |
| A game | All three tables' rows for it (foreign keys onto `media`). |
| A user | Their marks (foreign key onto `users`). |

`clear_save_links` is one `UPDATE note SET fields = fields - 'choice_node' WHERE fields->>'choice_node' = :node_id`, so the rest of each save's fields are left as they were. Saves are personal, so this rewrites other users' rows; that is correct, because the block they named no longer exists.

### Personal marks — `write_mark` in `app/services/domain/game_choice.py`

The graph is shared, but whether you have played a part or taken a choice, and what you thought of it, is yours. A mark is that: `done` plus a `note`, on one block or one branch.

- **Who may write one**: a signed-in account holding `self.personal_notes` - the same gate as a personal note. Anyone else gets `401` "You may not write personal notes." (`_authorize_mark`). The `admin` role has every `self.*` key locked off, so the admin account holds no marks and cannot write one, as it holds no personal notes.
- **Who sees one**: only its owner. The graph read returns the caller's own marks, and `[]` for a caller who may not hold any (a guest, the `admin` account) (`_viewer_marks_user`).
- **An upsert of the whole mark**: `PUT` sends `{done, note}`; the row is created or overwritten. A mark that is not done and has no note says nothing, so it is deleted rather than stored, and the response carries `id: null`.
- Marking needs the game visible, as reading it does.

### The save link

A save (the personal 存檔 Saves note section, `saves` in `app/utils/note_sections.py`) has an **At node** field, key `choice_node`, of the field type `choice_node` (`FIELD_CHOICE_NODE`). It holds a block's uuid in `note.fields["choice_node"]`, beside `based_on`; there is no column for it and no migration of `note`. A save sits in a block, never on a branch.

| Rule | Where |
| --- | --- |
| The value must be a string that parses as a uuid | `_check_field` in `app/schemas/note.py` (422 via `validate_note_payload`) |
| It must name a block of the note's **own** game | `_require_choice_nodes` in `app/routers/note.py`, on POST and on the merged row of a PATCH: `422` "At node must be a node of this game's choice graph." |
| A blank value clears the link and is not checked | same |
| Many saves may sit in one block; a save sits in at most one | the field is one value |
| Deleting the block, alone or in a tree, removes the key from every save naming it | `clear_save_links` |

The graph endpoint does not send saves. The page already holds the viewer's own `saves` rows through its `NotesProvider`, so the notes router stays the only place that decides whose saves a viewer sees, and the graph overlays them client-side.

## API

Router: `app/routers/game_choice.py`, prefix `/api/game-choice`, kept apart from the generic media factory as `media_relation` is. Schemas: `app/schemas/game_choice.py`. Frontend endpoint map: `endpoints.gameChoice` in `frontend/src/api/endpoints.js`.

| Method & path | Auth | Params / body | Response | Errors |
| --- | --- | --- | --- | --- |
| `GET /graph` | public, viewer-aware | query `game_id` | `GameChoiceGraphResponse` `{nodes, edges, marks}`. Node: `id, game_id, kind, title, content, sort_index`. Edge: `id, game_id, kind, from_node_id, to_node_id, title, content, sort_index`. Mark: `id, node_id, edge_id, done, note`. Nodes and edges ordered by `sort_index`, then creation; marks are the caller's own | `404` game hidden or unknown; `422` not a game |
| `POST /nodes` | `manage.catalog` | `GameChoiceNodeCreate`: `game_id, kind, title, content?, sort_index?` | `201` node | `404`; `422` kind / title / not a game |
| `PATCH /nodes/{node_id}` | `manage.catalog` | `GameChoiceNodeUpdate`: any of `kind, title, content, sort_index` | node | `404`; `422` |
| `DELETE /nodes/{node_id}` | `manage.catalog` | — | `204`; the block's neighbours joined, then the block deleted | `404` |
| `POST /nodes/{node_id}/detach` | `manage.catalog` | — | `204`; the block kept, out of every connection | `404` |
| `POST /nodes/{node_id}/move` | `manage.catalog` | `GameChoiceMove`: `to_node_id?`, `to_edge_id?` (exactly one), `with_tree? = false` | `204` | `404`; `409` the target branch already leads somewhere; `422` per the move target rule |
| `POST /nodes/{node_id}/insert` | `manage.catalog` | `GameChoiceInsert`: `position` (`after` / `before`), `title`, `kind? = "part"`, `content?` | `201` the new block | `404`; `422` position, kind or title |
| `GET /nodes/{node_id}/tree` | public, viewer-aware | — | `GameChoiceTreeResponse` `{node_ids}`: the block first, then the rest of its tree in graph order | `404` |
| `DELETE /nodes/{node_id}/tree` | `manage.catalog` | — | `204` | `404` |
| `PUT /nodes/{node_id}/mark` | `self.personal_notes` | `GameChoiceMarkWrite`: `done, note?` | `GameChoiceMarkResponse`; `id: null` when the write removed the mark | `401`; `404` |
| `POST /edges` | `manage.catalog` | `GameChoiceEdgeCreate`: `game_id, kind, from_node_id, to_node_id?, title?, content?, sort_index?` | `201` edge | `404`; `422` per the rules above |
| `PATCH /edges/{edge_id}` | `manage.catalog` | `GameChoiceEdgeUpdate`: any of `kind, to_node_id, title, content, sort_index` | edge | `404`; `422` |
| `POST /edges/{edge_id}/next` | `manage.catalog` | `GameChoiceNextCreate`: `title, kind? = "part", content?` | `201` `GameChoiceNextResponse` `{node, edge}` - the new block and the branch now leading to it | `404`; `409` the branch already leads somewhere; `422` a link, or a bad block kind or title |
| `DELETE /edges/{edge_id}` | `manage.catalog` | — | `204` | `404` |
| `PUT /edges/{edge_id}/mark` | `self.personal_notes` | as the node mark | as the node mark, for a branch | `401`; `404`; `422` the edge is a link |

A missing capability is `401`, as everywhere ([../authorization.md](../authorization.md)).

## UI

Files: `frontend/src/components/game-choices/`, `frontend/src/lib/choiceLayout.js`, `frontend/src/api/mutations/useGameChoiceMutations.js`. Drawn with `@xyflow/react`, as the relations canvas is.

### Where it appears

| Surface | Component | Mode |
| --- | --- | --- |
| `Game.jsx`, `HGame.jsx`: the 分歧 Choices slip right after the Progress and Todo slip, inside the page's `NotesProvider` | `ChoiceGraphCard` | still preview |
| "View all" from that card | `ChoiceGraphModal` | browse, mark, edit |
| A save's form and row in the 存檔 Saves section | `ChoiceNodeSelect`, `ChoiceNodeName` (`ChoiceNodeField.jsx`), rendered by `StructuredSection` for a `choice_node` field | a select of this game's blocks (never branches), grouped Start / Part / Ending; a tag "At node: {title}" |

### Data

`useChoiceGraph(gameId)` is the graph read, keyed `["game-choice-graph", gameId]`; `useChoiceTree(gameId, nodeId, enabled)` reads a block's tree under the same key prefix, so it is refetched with the graph. Every write (`useCreateChoiceNode`, `usePatchChoiceNode`, `useDeleteChoiceNode`, `useDeleteChoiceTree`, `useDetachChoiceNode`, `useMoveChoiceNode`, `useInsertChoiceNode`, `useCreateChoiceEdge`, `usePatchChoiceEdge`, `useDeleteChoiceEdge`, `useCreateNextPart`, `useSetChoiceMark`) invalidates that prefix when it settles. No optimistic update: the graph is small and the layout is a pure function of the rows. The card, the modal and every save's select share that one query, so the page fetches the graph once however many saves it lists.

`useChoiceGraphView(gameId)` adds the viewer's saves: it reads `notes` and `reloadNotes` from the page's provider through `useOptionalNotes()`, and `savesByNode` groups the `saves` rows by their `fields.choice_node`. Outside a provider there are simply no save badges. After a block or a tree is deleted the modal calls `reloadNotes`, since the server has just cleared every save's link to the deleted blocks. The pure readers of the rows are in `choiceGraphData.js` (`BLOCK_KINDS`, `BRANCH_KINDS`, `branchesFrom`, `linksFrom`, `nextEdgeSortIndex`, `graphCounts`, `blocksOfKind`, `nodesByKind`, `marksByTarget`, `savesByNode`).

### Card — `ChoiceGraphCard.jsx`

A still picture: fixed height (`h-64`), fitted to view, no pan, zoom or clicks. Its header carries the counts - "n parts · n choices · n endings", where parts counts every block (starts and endings included) and choices counts both kinds of branch, and, for a viewer who can mark, "x / y endings done" - and **View all**. Loading, error and empty states each read in place. An empty graph says "No story parts yet." and offers a manage.catalog holder **Add the first block**, which opens the modal on the new-block form. The preview canvas is re-mounted whenever the number of items or arrows changes, so it fits again.

### Popup — `ChoiceGraphModal.jsx`

The `AnnouncementModal` pattern, wider: `w-[95vw] max-w-7xl h-[90vh]`, at `z-[90]`. Clicking the backdrop or pressing Escape closes it. The page behind stops scrolling while it is open, and gets its scroll back however the popup goes away. Three columns:

- **The canvas** in the middle: pan, zoom, controls and a minimap. An admin sees a hint for dragging; a drag that the server refuses shows its error at the canvas's foot.
- **The right rail** (`w-64`): the story's **Starts** and **Endings**, each a collapsible list with its count. An item expands in place to its description and, for a viewer who can mark, whether it is done and their note; an ending also shows a done tick in the list. **Show in graph** centres the canvas on the block and selects it. The rail is open by default and hidden or shown by **Starts & endings** in the header.
- **The left drawer** (`w-80`): opens with whatever is selected or being written, and closes with its own button or a click on the empty canvas. It is on the opposite side from the rail, so opening it never moves the lists being read.

| Drawer | Shows | Actions (`isAdmin`) |
| --- | --- | --- |
| A block | kind, title, shared description, "My saves here", its branches (each with its next block, or "no next part yet") and its links - each opens that edge | **+ Add choice**, **+ Add condition** (title and description), **+ Link to block** (pick another block), **+ Insert before** / **+ Insert after** (kind, title and description of the new block - Start offered first before a start, Part otherwise - then the drawer opens it), **Edit block**, **Move block** (Move: "This block alone" or "With what follows"; Under: a block, or a branch with no next part, listed "{block} · {branch}" - with what follows, nothing in the block's tree is offered, read through `useChoiceTree`), **Remove from story**, **Delete block**, **Delete block and what follows** (its confirmation reads "Delete n blocks", counted by `GET /nodes/{id}/tree`) |
| A branch | kind with its icon, title, description, the block it hangs from and the block it leads to (or "No next part yet.") | **Add next part** (a new block, kind Part, Ending or Start - through `POST /edges/{id}/next`, then the drawer opens the new block), **Link to existing block** (any block, its own included), **Clear next part**, **Edit choice/condition** (kind switch, title, description), **Delete** |
| A link | "From {a} straight to {b}" | **Delete link** |
| New block | kind, title, description; **Add block** in the header opens it. The kinds offered start with Start on an empty graph and with Part otherwise | |

For a viewer holding `self.personal_notes` (`canMark`), a block's and a branch's drawer also holds **Mine**: a **Done** checkbox that saves as it is ticked, and **My note**, which reads as text ("No note." when empty) until **Edit note** opens it, then saves with **Save** or is dropped with **Cancel**. Both answer to `canMark` alone, so a viewer who cannot edit the catalogue still edits their own note.

Dragging on the canvas (admin only): from a block's bottom handle onto another block adds a **link**; from a branch's bottom handle onto any block - its own included - sets that block as the branch's **next part** and opens the branch. Nothing is ever dropped onto a branch (`connectionIntent` in `ChoiceGraph.jsx`). On the editable canvas, a branch with no next part also carries a **+ next part** button under its pill, which opens the branch's drawer on the new-block form. A new block takes `sort_index` after every existing block; a new edge the next after the edges already leaving its block (`nextEdgeSortIndex`). Deletes, and Remove from story, confirm in place rather than through `ConfirmModal`, whose own Escape listener would close the popup with it.

Items are never dragged: positions are not stored, so a hand-placed item would jump back on the next refetch.

### Permissions in the page

Two different gates, as on the server. `isAdmin` (AuthContext: holds `manage.catalog`) shows every edit control. `canMark` is `has("self.personal_notes")`, a plain membership test as on the server, so the `admin` account — which reads no game page at all — would see no Mine section and no "endings done" count either. Hiding is cosmetic: the server refuses what the page hides.

### Layout — `frontend/src/lib/choiceLayout.js`

`choiceLayout(nodes, edges, marks)` returns `{blocks, branches, arrows}`: a top-left position, a size and a rank for every block and every branch, and the arrows between them. Pure, DOM-free, unit-tested (`choiceLayout.test.js`); the same rows always draw the same way.

Two kinds of **item** are laid out: a block, and a branch, which is drawn as its own pill under its block and so takes a place in the layout like a block does. Three kinds of **arrow** join them: block → branch (every branch, from its block), branch → block (a branch's next part, when it has one) and block → block (a link). A branch whose block is not in the graph is not drawn; one whose next block is missing is drawn as a branch with none. The steps:

1. **Roots**: the `start` blocks; failing those, the blocks nothing leads to (a branch looping onto its own block is not an entrance); failing those, the first by `sort_index`.
2. **Back arrows**: an iterative depth-first walk from the roots marks every arrow that leads back to an item still on the walk's stack. Those are returns, drawn differently and left out of ranking, which makes the rest acyclic. Blocks no root reaches are walked afterwards, in `sort_index` order. An arrow into a branch is never a return.
3. **Ranks**: an item's rank is its longest path from an item nothing leads to - longest, so a rejoin sits below every branch that rejoins there.
4. **Order within a rank**: an item under its leftmost parent, in the order of that parent's arrows - a branch among its block's branches by their `sort_index`, a next part under its branch. A block's own `sort_index` only breaks ties, such as between blocks nothing leads to, so the order blocks were created in never crosses two arrows.
5. **Place**: a rank is as tall as its tallest item, the next starts `CHOICE_RANK_GAP` (44) below it, and items sit side by side `CHOICE_COLUMN_GAP` (32) apart, centred on x = 0, each vertically centred in its rank. Nothing overlaps, whatever the sizes.

**Sizes are estimated from the content, not measured.** `sizeOf(item)` computes an item's width and height from its title, its shared description and the viewer's note, with `textWidth(text, charWidth)` counting a CJK or other full-width character as two Latin ones. A title-only item is as wide as its title within a clamp and one or two lines tall; a description widens it to the maximum and adds a two-line excerpt; the viewer's note adds one line. The constants live in `BLOCK` (120-220 px wide) and `BRANCH` (72-180 px), and the components apply the computed size inline with the same paddings and line heights, so layout and drawing agree; text the estimate fell short of is clamped rather than spilling out.

### Drawing — `ChoiceGraph.jsx`, `ChoiceNode.jsx`, `ChoiceBranch.jsx`, `ChoiceEdge.jsx`

- **A block** (`ChoiceNode`) is a plain rectangle, sized by `sizeOf`. Kind is drawn only where it matters to the story's shape: a start carries a play icon, an ending a flag; a part carries nothing. A block with a description shows a two-line excerpt; one holding the viewer's note shows a one-line excerpt of it behind a note icon.
- **A branch** (`ChoiceBranch`) is a pill on an accent tint, in smaller type, so it is never mistaken for a block, led by its kind's icon - `fa-code-branch` for a choice, `fa-circle-question` for a condition. A title-only pill is fully round; one with a description or note rounds only its corners and carries the excerpts. In React Flow it is a node whose id is prefixed `branch:`, so it cannot collide with a block's.
- **Done** is the accent: a done block or branch gets a brand border, ring and check, and the arrows into and out of a done branch are drawn thicker in the brand colour.
- **Saves**: a block with saves in it wears a badge at its corner - a disk icon and the slot numbers - with a tooltip listing each save.
- **Arrows** (`ChoiceEdge`) carry no text: a branch's words are on its pill. A forward arrow is a curve from the bottom of one item to the top of the next. A **return** (a back arrow) is a dashed, stepped line out of the right side of the later item into the right side of the earlier block, so a loop reads as "goes back to" rather than as one more branch. Return handles are never offered for a drag. Clicking an arrow selects its branch or link.
- Stroke colours come from theme tokens through `tokenColor` (exported by `components/relations/RelationGraph.jsx`), because React Flow's arrowhead markers cannot resolve `var(...)`. `colorMode` follows `useThemeOrLight()`.

## Sheets

Three tabs, registered in `app/services/pipelines/tabs.py` right after "Game Copy", for the same reason: each table's `game_id` is a real FK onto `media`. Order: **"Game Choice Node"**, then **"Game Choice Edge"** (both ends are FKs onto nodes), then **"Game Choice Mark"** (it names one node or one edge). Parsers: `parse_game_choice_node_from_sheet`, `parse_game_choice_edge_from_sheet`, `parse_game_choice_mark_from_sheet` in `app/utils/formatter.py`.

- **Blocks and edges travel with their uuid.** They are written by hand on one machine, and a save's `fields.choice_node` names a block by that uuid, so the Note tab, further down the list, needs nothing translated. The edge tab's columns are `system_id, game_id, kind, from_node_id, to_node_id, title, content, sort_index, created_at, updated_at`; a blank `to_node_id` is a branch leading nowhere. A sheet row breaking a CHECK - a bad kind, a blank title, a link with no target or with text - fails the tab at its commit.
- **An older edge tab still Pulls.** A sheet backed up before edges had a kind carries `option` and neither `kind` nor `title`. The parser reads the option text as the title and derives the kind from it - text was a `choice`, none a `link` - which is what the revision did to the stored rows; Pull puts the two derived keys back after its header filter, only when the sheet carries neither. `RENAMED_HEADERS` in `pull.py` lists `option` for the tab, so the header is not reported as unexpected. Its node tab is read the same way: `parse_game_choice_node_from_sheet` reads a block of the old kind `choice` or `scene` as a `part`, as the revision did, so the whole older graph restores.
- **Marks are personal and restored like Game Copy.** Pull files every mark under the installation owner (`installation_owner_id`) rather than the `user_id` the sheet carries, which names whichever database wrote it; with no installation owner the row is skipped and reported as `no installation owner` ([google-sheets.md](../external-sources/google-sheets.md#the-installation-owner)). Marks are written through the page on each machine, so the same person's mark carries a different `system_id` here and there: "Game Choice Mark" is in `DERIVED_IDENTITY_KEYS` (`app/services/pipelines/pull.py`) with the natural key `(user_id, node_id, edge_id)` - what the two partial unique indexes name, the unset one compared as `IS NULL` - so a mark whose uuid is unknown here updates the local mark on the same block or edge rather than inserting beside it.

The full tab list and its ordering contract are in [../external-sources/google-sheets.md](../external-sources/google-sheets.md).

## Related

- Tests: `tests/api/test_game_choice.py` (gates with both the allow and the refuse case, the branch and link rules, moving, removing and deleting blocks and trees, deletes and save links, marks), `tests/unit/test_game_choice_tree.py` (roots, trees and next blocks), `tests/api/test_game_choice_sheets.py` (the round trip, an older edge tab, and a whole older graph), `tests/unit/test_game_note_sections.py` (the `choice_node` field); frontend `frontend/src/lib/choiceLayout.test.js`, the `*.test.jsx` files in `frontend/src/components/game-choices/`, and `frontend/src/pages/notes/sections/StructuredSection.choiceNode.test.jsx`.
- Why the graph has tables of its own, why it is shared while marks are personal, why no positions are stored, why the save link is a note field, why branches are drawn items with nullable targets, and why the revision is irreversible: [../notes/decisions/2026-10-05-game-choice-graph.md](../notes/decisions/2026-10-05-game-choice-graph.md). Why removing a block joins its neighbours only when it leads to one block, why a tree is what only that block reaches, and why its count comes from the server: [../notes/decisions/2026-12-12-moving-choice-blocks.md](../notes/decisions/2026-12-12-moving-choice-blocks.md).
- The notes registry and the Saves section: [notes.md](notes.md). The relations canvas this is modelled on: [relations.md](relations.md).
