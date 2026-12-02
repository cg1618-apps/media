# R4. Deleting

## Deleting an entry

- Removes:
    - The entry (`media` + the type's table, e.g. `anime`)
    - Cover file (on disk; its name in `media.cover_image_file`); kept while anything else uses it (another record's cover, an attachment, a cast photo); the same guard on every path that deletes a cover file (decided)
    - Credits (`media_credit`)
    - Tags (`media_tag`)
    - Sources (`media_source`)
    - Labels (`media_content_label`)
    - Relations: every relation it is on, from either side (`media_relation`; no foreign key, removed by the delete code)
    - Every list row (`user_media_list`)
    - Copies (`game_copy`)
    - Game choice data (`game_choice_node`, `game_choice_edge`, `game_choice_mark`)
    - Notes (`note`, and their `note_mark`)
    - Memes (`meme`)
    - Needs Work mark (`needs_work`)
    - Order steps (`order_item`)
    - Plan-next rows (`plan_next`; no foreign key, removed by the delete code)
    - Highlight orders (`user_highlight_group_order`)
    - Book units and their ratings (`book_unit`, `user_book_unit_rating`)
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

- Recently deleted records (`deleted_record`, the Data History page): deleting a group (collection, franchise, series), a media entry, or an entity (person, character, character identity, studio, publisher) — nothing else; also a merge's loser, Remove Uncast and Clean Orphans when they delete one of these (decided)
- Today also recorded, to stop: order (with its steps and parts), note, meme, quote, plan-next row, option, resource, relation, canvas Reset, game choice block (and its links) and link
- Today not recorded, to add: entity deletes (person, character, identity, studio, publisher, a merge's loser, Remove Uncast)

## Found while checking

1. **Cast rows and image attachments survive their entry**, pointing at nothing; a downloaded cover's library row also stays, its file deleted — rec: deleted with the entry; a downloaded cover's library row goes too, as Detach does; an uploaded image stays
2. **Nothing re-derived after a delete**: siblings' previous-episode counts, seasonal rows stale until Calculate — rec: re-derive the franchise's counts and the season's rows, as a save does
3. **Studio delete leaves its logo file** — rec: delete it, as publisher
4. **A shared downloaded cover changes under its other users**: the picker lists downloaded covers (`covers/<type>/<entry id>.jpg`) and Attach takes them for another entry, so B points at A's file; A's next download overwrites it and B's cover changes (deleting A no longer removes it: decided, the file stays while used) — rec: a download writes a new file when another record uses the current one

Corrected from the inventory: order steps are deleted with their entry (not left missing or shown as missing); roles have no delete
