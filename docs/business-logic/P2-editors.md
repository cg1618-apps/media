# P2. Editors

## Editing relations on the canvas (/relations)

- Shows one franchise, series or collection at a time (the lens)
- Entries drawn: every entry of that group the editor can see, linked or not; Anime Movie has no series, so a series view shows it only as a ghost
- Relation to an entry outside the group: that entry drawn as a ghost; a ghost hidden from the editor left out, with its links
- Layout: Sequels as a horizontal spine, other families above / below, unconnected entries in a tray; positions kept across edits; Tidy recomputes from scratch
- Adding a relation: drag from one entry to another, or to empty canvas to search for any entry; from a side handle → Sequel / Prequel only; from a top / bottom handle → the other kinds
- Add-relation popup: "{subject} is the {kind} of {object}"; Swap; optional remark; a refusal keeps the popup open with the message
- Clicking a relation line: change kind, Swap (not on same-both-ways kinds), remark, Remove
- Clicking a ghost → canvas switches to its franchise
- Undo: the last change made since the canvas was opened; lost on reload; emptied by Reset
- Reset: confirm → every relation the canvas shows (links to ghosts included) deleted at once, logged; refused entirely when any of them touches an entry hidden from the editor

## Built-in orders: where they are created

| Built-in order | Created by |
|---|---|
| Release Order | button on the owner's page (editors); Backfill |
| Release Order (Anime) | Backfill only (franchises, series) |

- Backfill button (/orders): both built-ins for every franchise and series, Release Order for every collection; skips owners that already have it, have under 2 entries, or opted out; hand-built orders never touched
- Duplicate: hand-built copy "… (Copy)" with every step, flags cleared; the only way to edit a built-in's steps

## Building an order by hand (/orders)

- Search collections, franchises, series, orders; chosen owner and open order kept in the URL
- Create: name, type, remark, exactly one owner
- Add a step: picked from the owner's entries the editor can see (search, type filter, hide ones already added)
- Move steps and parts (drag, ArrowUp / ArrowDown, typed position)
    1. A move sends the whole new order: every step, its part, every part's position
    2. Saved at once; further moves wait until that save finishes
- Parts: add, rename, remark

## Plan page (/plan)

- Marks set on franchise / series pages, entry pages and Modify, not here
- Platform group: changed on the card (empty = Ungrouped), saved on the plan row, rows reloaded

## Cast editor: importing a cast, Sync from original

- Import from another entry of the same franchise that has a cast (entries the editor can see, newest first)
- Import from MAL: each character matched by MAL id, else by name among the characters already in the form; seiyuu matched by MAL id, else by name; option to take Main characters only; characters not found created at once, before the cast is saved
- Sync from original (per row): the row's role and seiyuu replaced by its identity's (no identity → the character's), each only when that original has one; remark never touched; the row's own photo cleared

## Game choice graph (Game, H-Game)

- Shows: counts of parts, choices, endings; viewers who can mark also see "x / y endings done"; rail of Starts and Endings
- Editors: add a block (Start on an empty graph, else Part), choice, condition, link, next part; edit; delete

## Notes editing UI

- Drag to reorder: one section (one kind in a mixed section) at a time; the list sent must be exactly the section's rows, each once
- Rename a group: renames that group label across the section's rows
- Move to… (待辦 buckets): todo appended at the end of the other bucket
- NG reset (item and enemy cards)
    1. Asked in place
    2. Clears the viewer's own collected / amount on items flagged to reset (an item with no flag counts as flagged) and beaten on every enemy, across the page's record
    3. Toast with how many were cleared
- H-Comic / H-Game Highlights group order (provisional)
    1. Drag a group by its header grip (or ArrowUp / ArrowDown)
    2. Saves the viewer's whole order; an empty order clears it
    - JP h-comic: no highlights, so no group order accepted

## Image library (/images)

- Editor, admin account
- Filters: Unused (no attachment, no cast photo), Not on this machine (uploads never travel through Backup / Pull) [rule → R10], Duplicates
- Attach to an entry's cover: from the library or another entry's cover ("N/A" = no cover)

## System Options page

- Four tiers: 1 Internal Keys, 2 System Options, 3 Tags, 4 Common Options; tier 1's and tier 2's lists arranged in reading groups, not alphabetically; its three category lists hidden (the tiers already show that split); a category with many values folded behind Show all
- Number column = position in the list, not the stored sort order

## Found while checking

1. **Canvas Reset refused entirely over one hidden entry**: an editor cannot reset a canvas holding any relation to an entry they cannot see — rec: reset what the editor sees, keep the rest (as related records keep hidden rows)
2. **Release Order (Anime) only through Backfill**: the button on the owner's page makes Release Order only — rec: hub offers both kinds, as Backfill creates
3. **MAL cast import creates characters before the save**: Cancel leaves them uncast — rec: create on cast save only; Remove Uncast stays the sweep
