# Linking a choice item adds one connection

Link, in an item's drawer, adds exactly one connection between the open item
and an item the admin picks. Above (the default) leads from the open item to
the picked one, and Below leads from the picked one to the open item. Nothing
else changes. The behaviour is described in
[systems/game-choices.md](../../systems/game-choices.md).

## Why one connection

The owner asked for Link to be simple. A form that both connects and moves
needs a checkbox (keep the current connections or not) and a scope (with what
follows, or this item only). Those two settings change each other's meaning,
and the admin has to work out the resulting graph before saving. Moving
something is already two steps the drawer offers: Unlink with the scope
wanted, then Link. Doing it as two steps leaves each step's effect visible on
the canvas in between.

## Why both directions

Dragging between handles can only connect an item to something below it on
the canvas. On a large graph, the item that should lead into the open one is
often far away, so the drawer offers both directions from either end, with
Above as the default.

## Rejected

- **Keeping `POST /nodes/{id}/link` with a `keep` flag.** A Link that only
  adds a connection is `POST /edges`, which already refuses an item
  connecting to itself, a connection across groups, and a duplicate. A second
  route doing the same job would only be a second place for those rules to
  drift. The route and its `GameChoiceLink` body are removed.
