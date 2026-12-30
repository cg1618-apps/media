# P2. Editors

## Relations and orders

### Editing relations on the canvas (/relations)

- Shows one franchise, series or collection at a time (the lens)
- Entries drawn: every entry of that group the editor can see, linked or not; Anime Movie has no series, so a series view shows it only as a ghost
- Relation to an entry outside the group: that entry drawn as a ghost; a ghost hidden from the editor left out, with its links
- Layout: Sequels as a horizontal spine, other families above / below, unconnected entries in a tray; positions kept across edits; Tidy recomputes from scratch
- Adding a relation: drag from one entry to another, or to empty canvas to search for any entry; from a side handle → Sequel / Prequel only; from a top / bottom handle → the other kinds
- Add-relation popup: "{subject} is the {kind} of {object}"; Swap; optional remark; a refusal keeps the popup open with the message
- Clicking a relation line: change kind, Swap (not on same-both-ways kinds), remark, Remove
- Clicking a ghost → canvas switches to its franchise
- Undo: the last change made since the canvas was opened; lost on reload; emptied by Reset
- Reset: confirm → every relation the canvas shows that the editor can see (links to ghosts included) deleted at once, logged; relations touching an entry hidden from the editor kept

### Built-in orders: where they are created

| Built-in order | Created by |
|---|---|
| Release Order | Built-in orders only (D1: every save, every type's Sync); no button on the owner's page |
| Per-type Release Order | Built-in orders only (franchises, series) |

- No Backfill button on /orders: built-ins are created and removed by Built-in orders (D1); hand-built orders never touched
- Duplicate: hand-built copy "… (Copy)" with every step, flags cleared; the only way to edit a built-in's steps

### Building an order by hand (/orders)

- Search collections, franchises, series, orders; chosen owner and open order kept in the URL
- Create: name, type, remark, exactly one owner
- Add a step: picked from the owner's entries the editor can see (search, type filter, hide ones already added)
- Move steps and parts (drag, ArrowUp / ArrowDown, typed position)
    1. A move sends the whole new order: every step, its part, every part's position
    2. Saved at once; further moves wait until that save finishes
- Parts: add, rename, remark

## Inside a media entry

### Cast editor: importing a cast, Sync from original

- Import from another entry of the same franchise that has a cast (entries the editor can see, newest first)
- Import from MAL: each character matched by MAL id, else by name among the characters already in the form; seiyuu matched by MAL id, else by name; option to take Main characters only; characters not found held in the form as new characters, nothing created until the cast is saved (New characters on save, below)
- Nothing in the cast created before the save: a character, identity or seiyuu typed and not picked ("Create new character named X" included), or brought in by an import, only marks the row as new
- New characters on save: the save asks first, naming how many new characters the cast holds, typed and imported together
    - Quick create: every one created from what the row holds (typed: the name as CN, the type's default gender; from MAL: MAL's names and MAL id), the cast row's remark carried to the character's remark
    - Fill in details: one form per new character, as the franchise dialog: gender, remark (the cast row's remark prefilled), every name field; "Character 2 of 5", Back / Next; "Quick create the rest" on every form, so the first few can be edited and the rest quick-created
    - Cancel: nothing created, nothing saved
    - New identities (the typed name, under their character) and new seiyuu (matched by MAL id or name first) created inside the save without asking
    - Characters, identities and seiyuu created inside the save, with the cast (D5); a failed save creates none
- Sync from original (per row): the row's role and seiyuu replaced by its identity's (no identity → the character's), each only when that original has one; remark never touched; the row's own photo cleared

### Game choice graph (Game, H-Game)

- Tabs: Main story, then one per group; each shows only its own items and connections. Editors: + Group, Rename group, Delete group (confirmed, naming how many items go)
- Mine (any viewer who can mark, catalogue editor or not): Done saves as ticked; My note reads as text until its pen (Edit note), then Save or Cancel
- Card: the main story's preview; the count of endings across the main story and every group, as "x / y endings" done for viewers who can mark, "y endings" for anyone else; View all (the popup) and Open page (the same graph on its own page)
- Shows: rail of the tab's Starts and Endings
- Popup: closes on Escape or a click that starts and ends outside it; a text selection dragged out of it does not close it
- Editors: Add block on the tab (Start on an empty tab, else Part); connect two items by dragging; Disconnect a selected connection
- An item (block, choice or condition): Edit; Add next; Insert before (taking everything that led into it) or after (taking over everything it led to), as a block, choice or condition; Link above (the default) or below another item of the tab, adding that one connection and nothing else; Unlink and Delete, alone or with what follows, the confirmation naming how many items go

### Notes editing UI

- Drag to reorder: one section (one kind in a mixed section) at a time; the list sent must be exactly the section's rows, each once
- Rename a group: renames that group label across the section's rows
- Move to… (待辦 buckets): todo appended at the end of the other bucket
- Not needed (Game, H-Game Modify page only; `manage.catalog`) [rule → R17]
    - Each section card: a Not needed toggle in its header, pressed while marked; a marked section stays on the page
    - Mark empty sections not needed, above the cards: toast with how many it marked, and to press Save to keep them
    - Both change the page only; Save writes them, leaving without saving drops them
- 專屬系統 (Game only; `manage.catalog`) [rule → R17]
    - Add section; per section Move up, Move down, Edit section
    - A refused save keeps the form open with what was typed
    - Delete section: asked in place, naming how many rows go
- NG reset (item and enemy cards)
    1. Asked in place
    2. Clears the viewer's own collected / amount on items flagged to reset (an item with no flag counts as flagged), beaten on every enemy and done on every side quest, across the page's record
    3. Toast with how many were cleared
- H-Comic / H-Game Highlights group order
    1. Drag a group by its header grip (or ArrowUp / ArrowDown)
    2. Saves the viewer's whole order; an empty order clears it
    - JP h-comic: no highlights, so no group order accepted
- H-Comic highlight Label: tags, not free text; several per row
    - Picked from the H-Comic highlight label list (a vocabulary category, R8), ordered by appearances: most H-Comic highlight rows first, every account's rows counted
    - H-Game highlight Label stays free text
    - A label typed and not on the list → a new value, created inside the save (as other new vocabulary values)

## Personal

### Plan page (/plan)

- Marks set on franchise / series pages, entry pages and Modify, not here
- Platform group: changed on the card (empty = Ungrouped), saved on the plan row, rows reloaded

## Libraries and vocabulary

### Image library (/images)

- Editor, admin account
- Filters: Unused (no attachment, no cast photo), Not on this machine (uploads never travel through Backup / Pull) [rule → R10], Duplicates
- Attach to an entry's cover: from the library or another entry's cover ("N/A" = no cover)

### System Options page

- Entity rows (Studio, Publisher, the person roles, Character): served by the server with their roles and scopes, as the other tiers; the page holds no description of its own
- Four tiers: 1 Internal Keys, 2 System Options, 3 Tags, 4 Common Options; tier 1's and tier 2's lists arranged in reading groups, not alphabetically; its three category lists hidden (the tiers already show that split); a category with many values folded behind Show all
- Number column = position in the list, not the stored sort order
