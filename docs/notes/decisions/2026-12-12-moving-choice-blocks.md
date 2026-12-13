# Unlinking, linking and deleting choice items

A game's choice graph needs an item's connections to be moved without
redrawing them by hand: take B out of A → B → C, link it under D alone or with
what follows it, or delete it alone or with what follows it. The behaviour is
on [systems/game-choices.md](../../systems/game-choices.md); this file keeps
why it is shaped this way.

## Joining the neighbours only when there is one way on

Unlinking B alone reconnects what led into B to the item B led to - but only
when B leads to exactly one item. With none there is nothing to join to; with
several, picking one would invent a story the admin did not draw, so every
connection into B goes.

Rejected: joining to the first next item by `sort_index`. It is a guess that
reads as a decision, and undoing it costs more than drawing the connection.

Two reconnections are dropped even with one way on: one that would connect an
item to itself, which the table forbids, and one that repeats a connection the
item already has, since two identical arrows say nothing more than one.

## A delete alone joins too

Deleting B alone unlinks it first, so deleting B of A → B → C leaves A → C.
When B leads to none or several items the result is a plain delete, and when
it leads to one, the join is what deleting a step out of a chain means. An
admin who wants A left open disconnects the arrow afterwards, which is one
click; rebuilding a join the delete threw away is a picker and a save.

## What follows an item is what only it reaches

The tree of B, for Link, Unlink and Delete with what follows, is B plus every
item of its group reachable from B that no root reaches without passing
through B. Plain reachability from B would be wrong in a graph that rejoins
and loops: an item shared with another path would be deleted out from under
that path, and a loop back to the start would make every story's tree the
whole graph. The roots are the layout's (start blocks, else items nothing
leads to, else the first item), so "what follows" agrees with what the
drawing puts below the item.

Linking with what follows refuses a target inside the tree: the moved part
would hang under itself with no way in. A shared item is outside the tree and
allowed; it makes a loop, which the graph already permits.

## With what follows is the default

The owner asked for it: an item is usually moved or removed as the part of
the story it starts, and the single item is the narrower case. Both scopes
sit on one form rather than on two buttons each, so the drawer has one Link,
one Unlink and one Delete.

## The count comes from the server

The tree confirmation names how many items go, and the Link picker hides the
tree's items. Both read `GET /nodes/{id}/tree` rather than a copy of the rule
in JavaScript, so the number the admin confirms is the set the server acts
on - the rule has three root cases and two exclusions, exactly what two
copies would let drift. The cost is one small request when the admin asks,
which the graph's own refetch then invalidates.
