# Game Choices

Last verified: 2026-12-15

Rules: [R12](../business-logic/R12-personal-tracking.md#game-choice-graph-game-h-game-data); the editor: [P2](../business-logic/P2-editors.md#game-choice-graph-game-h-game).

## Pages

| Page | Holds |
|---|---|
| [Game choices: the card and the popup](game-choices/ui.md) | where the graph appears, layout, drawing |

## What this is for

A game's choice graph maps where its story splits. Every piece of it is an **item**: a **block** (a part of the story, whose **kind** is start, part or ending), a **choice** (something the player picks) or a **condition** (something the game decides - a roll, an earlier decision, affection ≥ 5). All three are the same shape and connect the same way; the type is for the reader, and only a block has a kind. Items are joined by **connections**: plain arrows from one item to another. Paths may rejoin and the story may loop back to a hub, so it is a directed graph, not a tree.

The **main story** is every item in no group. A game may also have named **groups** - a side quest, say - each its own story on its own tab; a connection never leaves its group. One graph per game or h-game, shared by everyone and written by catalogue admins. On top of it each person keeps their own **marks** - a done tick and a private note on any item - and their own 存檔 Saves can each be pinned to an item.

The main story is drawn as a still preview card on the game and h-game detail pages. The whole graph opens in a popup ("View all") or on a page of its own ("Open page"), where it is browsed, marked and edited.

Nothing derives the graph. It exists because somebody drew it.

## Model

Four tables, `app/models/game_choice.py`; every column and constraint is in [data-model/games.md](../data-model/games.md#game_choice_group-game_choice_node-game_choice_edge-game_choice_mark). All four hang off `media.system_id`, as `game_copy` does, so one set of tables covers game and h-game. Each table's primary key is `system_id`; the API sends it as `id`. Column order is the Sheets column order (`format_model_for_sheet` walks `__table__.columns`).

An item is a `game_choice_node` row, a connection a `game_choice_edge` row, a group a `game_choice_group` row (an item's `group_id` names it; NULL is the main story), and a mark a `game_choice_mark` row.

### The revision is irreversible

`c1h2oitems3` turns every branch - an edge that was a `choice` or a `condition` with a title - into an item carrying the branch's own uuid, a connection from its block to it and, when it led somewhere, a connection from it on; marks on a branch move to that item, and duplicate links collapse to one. It declares `irreversible = True`, so `deploy/migrations downgrade` never steps over it: once a choice is an item it may gain several parents and children, which no branch can hold. Going back means restoring the dump the deploy took. Its downgrade, run by hand or by the migration tests, restores the old shape only for a graph of blocks and connections - every connection becomes a link - and refuses, changing nothing, while any group, choice or condition exists.

## Rules

### Items, groups and connections - `app/routers/game_choice.py`

What is refused, and with which words, is in [api/games.md](../api/games.md#game-choice--apigame-choice). The rules behind it:

- The graph's owner must be a game or an h-game (`GRAPH_OWNER_TYPES`) the caller can see; a hidden one answers as a missing one.
- A choice or a condition stores no kind, whatever was sent. Turning a block into one drops its kind; turning one into a block gives it the kind sent, or `part`.
- An item never changes group, and a connection joins two items of one game and one group, never an item to itself, and two items at most once.
- A title and a group's name are trimmed and may not be blank; a blank `content` or mark `note` is stored as NULL.
- A new item takes `sort_index` after every item of the game, a new connection after the connections already leaving its item, a new group after the game's groups.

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

`clear_save_links` removes that one key and leaves the rest of each save's fields as they were. Saves are personal, so this rewrites other users' rows; that is correct, because the item they named no longer exists.

### Personal marks - `write_mark` in `app/services/domain/game_choice.py`

The graph is shared, but whether you have reached an item, and what you thought of it, is yours. A mark is that: `done` plus a `note`, on one item of any type.

- **Who may write one**: a signed-in account holding `self.personal_notes` - the same gate as a personal note. Anyone else gets `401` "You may not write personal notes." (`_authorize_mark`). The `admin` role has every `self.*` key locked off, so the admin account holds no marks and cannot write one, as it holds no personal notes.
- **Who sees one**: only its owner. The graph read returns the caller's own marks, and `[]` for a caller who may not hold any (a guest, the `admin` account) (`_viewer_marks_user`).
- **An upsert of the whole mark**: a mark that is not done and has no note says nothing, so it is deleted rather than stored.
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

Router: `app/routers/game_choice.py`, prefix `/api/game-choice`, kept apart from the generic media factory as `media_relation` is. Schemas: `app/schemas/game_choice.py`. Every route, its body and its errors are in [api/games.md](../api/games.md#game-choice--apigame-choice). Reading the graph is public and viewer-aware, every graph write needs `manage.catalog`, and a mark needs `self.personal_notes`.

## Sheets

Four tabs, right after "Game Copy": **"Game Choice Group"**, **"Game Choice Node"**, **"Game Choice Edge"**, then **"Game Choice Mark"**. Their order, their parsers, how an older sheet's tabs are read or refused, and how marks are matched are in [google-sheets/tabs-catalogue.md](../external-sources/google-sheets/tabs-catalogue.md). What follows from the model:

- **Groups, items and connections travel with their uuid**, because they are written by hand on one machine and a save's `fields.choice_node` names an item by that uuid.
- **An edge tab backed up while an edge could be a branch is refused whole**, rather than restoring half a graph.
- **Marks are personal and restored like Game Copy**: every mark is filed under the installation owner, whatever `user_id` the sheet carries.

## Related

- Tests: `tests/api/test_game_choice.py` (gates with both the allow and the refuse case, items, groups, connections, every rewiring operation, deletes and save links, marks), `tests/unit/test_game_choice_tree.py` (roots, trees and next items), `tests/api/test_game_choice_sheets.py` (the round trip and the older tabs), `tests/api/test_choice_items_migration.py` (the revision's data half), `tests/unit/test_game_note_sections.py` (the `choice_node` field); frontend `frontend/src/lib/choiceLayout.test.js`, the `*.test.jsx` files in `frontend/src/components/game-choices/`, and `frontend/src/pages/notes/sections/StructuredSection.choiceNode.test.jsx`.
- Why the graph has tables of its own, why it is shared while marks are personal, why no positions are stored and why the save link is a note field: [notes/decisions/2026-10-05-game-choice-graph.md](../notes/decisions/2026-10-05-game-choice-graph.md). Why blocks, choices and conditions are one shape, why groups are tabs with no connection between them, and why the revision is irreversible: [notes/decisions/2026-12-13-choice-items-are-one-shape.md](../notes/decisions/2026-12-13-choice-items-are-one-shape.md). Why removing an item joins its neighbours only when it leads to one item, why a tree is what only that item reaches, and why its count comes from the server: [notes/decisions/2026-12-12-moving-choice-blocks.md](../notes/decisions/2026-12-12-moving-choice-blocks.md).
- The notes registry and the Saves section: [notes.md](notes.md). The relations canvas this is modelled on: [relations.md](relations.md).
