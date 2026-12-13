# Blocks, choices and conditions are one shape

How the graph behaves is [systems/game-choices.md](../../systems/game-choices.md);
this file keeps why its items are shaped this way.

## One item table, one plain connection table

A choice and a condition were once branches: an edge with a title, leading
from one block to at most one other. Every action then had to say what it did
to each of three things - a block, a branch and a plain link - and the
answers differed: a branch could not be inserted before, moved under two
parents or given a choice of its own. The owner's model is that the three are
structurally the same and the type is only for the reader, so an item is one
row with a `type`, a block alone carries a `kind`, and a connection is two
item ids and an order. Every action then means one thing for every item.

Rejected: keeping branches and teaching each action their special cases. It
is what made "Remove from story" and "Link to block" confusing, and it would
have grown with every new action.

## The revision reuses each branch's uuid

A branch becomes the item carrying its own uuid. A mark on a branch, and a
Sheets mark row naming it by `edge_id`, then point at the right item without
a lookup table, on this machine and on any machine that Pulls an older sheet.

## The revision is irreversible

Once a choice is an item it can gain a second parent or several children,
which no branch could hold, so there is no faithful way back.
`irreversible = True` keeps the deploy's rollback from trying; the deploy's
dump is the way back. The downgrade itself restores the old shape only when
the graph holds nothing but blocks and connections, and refuses otherwise,
as `g2c3hbranch4`'s does. Rejected: a downgrade that raises outright, which
breaks every older migration's test that steps down through it, and a lossy
one that turns items back into branches by guessing which connection was the
branch.

## An older edge tab is refused, not converted

A sheet backed up before this has branches in its edge tab. Converting them
on Pull would mean creating items in the node tab's place after that tab has
already been restored, and inventing their marks' targets out of order.
Refusing the tab with a message costs one Backup from a machine with the new
shape, which the Sheets channel already requires before every Pull.

## Groups are tabs, and nothing connects across them

A side quest is a story of its own that the ending does not depend on. The
owner chose tabs over frames on one canvas: a frame per group shows them side
by side but crowds the canvas as groups grow, while a tab keeps each story as
readable as the main one. With tabs an arrow into another group would have
nowhere to be drawn, so connections stay inside one group (a router check),
an item never changes group, and the main story's counts and endings ignore
the groups.
