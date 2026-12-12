# Moving, removing and deleting choice blocks

A game's choice graph needs a block's connections to be moved without
redrawing them by hand: take B out of A → B → C, move it under D alone or with
what follows it, or delete it alone or with what follows it. The behaviour is
on [systems/game-choices.md](../../systems/game-choices.md); this file keeps
why it is shaped this way.

## Joining the neighbours only when there is one way on

Removing B rewires what led into B to the block B led to - but only when B
leads to exactly one distinct block. With none there is nothing to join to;
with several, picking one would invent a story the admin did not draw. So a
branch into B is left leading nowhere (it keeps its title, description and
marks, and shows "+ next part" for the admin to finish), and a link into B,
which cannot lead nowhere, is deleted.

Rejected: joining to the first next block by `sort_index`. It is a guess that
reads as a decision, and undoing it costs more than drawing the edge.

Two retargets are refused even with one way on. A link that would lead back to
its own block is deleted, because the table forbids a link self-loop; a branch
may, because "ask again" is a real shape. A link that would duplicate a link
its block already has to the same target is deleted rather than doubled, since
two identical arrows say nothing more than one.

## A single delete joins too

`DELETE /nodes/{id}` used to leave every branch into the block leading nowhere.
It now removes the block from the story first, so deleting B of A → B → C
leaves A → C. There is one "Delete block", not two: when B leads to none or to
several blocks the result is exactly the old delete, and when it leads to one,
the join is what deleting a step out of a chain means. An admin who wants A
left open clears it afterwards, which is one click; rebuilding a join the
delete threw away is a picker and a save.

## What follows a block is what only it reaches

The tree of B, for a move with what follows and for "Delete block and what
follows", is B plus every block reachable from B that no root reaches without
passing through B. Plain reachability from B would be wrong in a graph that
rejoins and loops: a block shared with another path would be deleted out from
under that path, and a loop back to the start would make every story's tree the
whole graph. The roots are the layout's (start blocks, else blocks nothing
leads to, else the first block), so "what follows" agrees with what the
drawing puts below the block.

Moving with what follows refuses a target inside the tree: the moved part
would hang under itself with no way in. A shared block is outside the tree and
allowed; it makes a loop, which the graph already permits.

## The count comes from the server

The tree delete's confirmation names how many blocks go, and the move picker
hides the tree's blocks. Both read `GET /nodes/{id}/tree` rather than a copy of
the rule in JavaScript, so the number the admin confirms is the set the server
deletes - the rule has three root cases and two exclusions, exactly what two
copies would let drift. The cost is one small request when the admin asks,
which the graph's own refetch then invalidates.

## A move into a branch that leads somewhere is refused

Moving under a branch that already leads to a block answers `409`, as
`/next` does, rather than replacing the branch's next part. Replacing would
silently disconnect whatever it led to; clearing it first is one click and
says what is meant. The check runs before anything changes, so a refused move
leaves the graph as it was.
