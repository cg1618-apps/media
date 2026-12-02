# R4. Deleting

## Deleting an entry

- Removes:
    - Cover file
    - The entry
    - Credits
    - Tags
    - Sources
    - Labels
    - Relations: every relation it is on, from either side
    - Every list row
    - Copies
    - Game choice data
    - Notes
    - Memes
    - Needs Work mark
    - Order steps
    - Plan-next rows
    - Highlight orders
    - Book units and their ratings
- Kept: quotes (unlinked), characters, people, studios, user requests ("(deleted)")
- Kept pointing at nothing: cast rows and voices, image attachments
- DLC of a deleted game: base game cleared
- Not recalculated afterwards: other entries' previous-episode counts, seasonal rows

## Deleting a collection, franchise or series

- Collection: never deletes its franchises; they are kept, with no collection
- Franchise, series, Cascade Delete [P1] unticked: entries and series kept, with no franchise / series; entries and series left with no franchise are listed by the check "Entries and series without a franchise" (P3)
- Deleted with the collection, franchise or series itself: memes, notes, orders, Needs Work mark, plan-next rows, labels, everyone's ratings and expectations, related records

## Deleting other records

| Record | Goes with it |
| --- | --- |
| Character | Castings; identities |
| Identity | Its cast rows fold into the main identity |
| Person | Credits, voices, works gallery and its files; cast rows stay |
| Studio | Credits; logo file stays |
| Publisher | Credits; cover file |
| Quote | Image kept |
| Meme | Quote kept |
| Option | Its aliases; one alias alone is removed by re-saving the option without it |
| Image | Refused while attached unless forced |
| Resource group | Everything under it |
| Order | Steps and parts |
| Order part | Nothing; its steps left unfiled |
| Game choice graph block | Outgoing edges and their marks, links into it; branches into it lead nowhere; every game save (存檔) naming it loses its At node |

- Roles: no delete

## What Data History records

- Entry delete → recorded under deleted records
- Removing a relation, and canvas Reset → recorded under deleted records
- Order delete → logged
- Game choice graph block delete → recorded under deleted records

## Found while checking

1. **Cast rows and image attachments survive their entry**, pointing at nothing — rec: deleted with the entry
2. **Nothing re-derived after a delete**: siblings' previous-episode counts, seasonal rows stale until Calculate — rec: re-derive the franchise's counts and the season's rows, as a save does
3. **Studio delete leaves its logo file** — rec: delete it, as publisher
4. **Deleting people and characters leaves no Data History record**: deleting a character, identity, person, studio or publisher, a merge's loser, and Remove Uncast write nothing to Data History — rec: log them as entry and group deletes are

Corrected from the inventory: order steps are deleted with their entry (not left missing or shown as missing); roles have no delete
