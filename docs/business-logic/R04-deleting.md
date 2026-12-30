# R4. Deleting

## Deleting a collection, franchise or series

- Collection: never deletes its franchises; they are kept, with no collection
- Franchise, series, Cascade Delete [P1] unticked: entries and series kept, with no franchise / series; entries and series left with no franchise are listed by the check "Entries and series without a franchise" (D2)
- Deleted with the collection, franchise or series itself: memes, notes, orders, Needs Work mark, plan-next rows, labels, everyone's ratings and expectations, related records

## Deleting a media entry

- Removes:
    - The entry (`media` + the type's table, e.g. `anime`)
    - Cover file (on disk; its name in `media.cover_image_file`); kept while anything else uses it (another record's cover, an attachment, a cast photo); the same guard on every path that deletes a cover file
    - Credits (`media_credit`)
    - Tags (`media_tag`)
    - Sources (`media_source`)
    - Labels (`media_content_label`)
    - Relations: every relation it is on, from either side (`media_relation`; no foreign key, removed by the delete code)
    - Every list row (`user_media_list`)
    - Copies (`game_copy`)
    - Game choice data (`game_choice_group`, `game_choice_node`, `game_choice_edge`, `game_choice_mark`)
    - Its own note sections (`game_note_section`)
    - Notes (`note`, and their `note_mark`)
    - Memes (`meme`)
    - Needs Work mark (`needs_work`)
    - Order steps (`order_item`)
    - Plan-next rows (`plan_next`; no foreign key, removed by the delete code)
    - Highlight orders (`user_highlight_group_order`)
    - Book units and their ratings (`book_unit`, `user_book_unit_rating`)
    - Cast rows and voices (`character_casting`, `character_casting_voice`)
    - Image attachments (`image_attachment`); the image itself too (`image` row and file, uploaded or downloaded) when nothing else uses it, kept when anything does
- Kept: quotes (unlinked), characters, people, studios, user requests ("(deleted)")
- DLC of a deleted game: base game cleared
- Not recalculated afterwards: other media entries' previous-episode counts (filled only while empty, never recomputed: R7); seasonal rows, stale until Calculate

## Deleting other records

| Record | Goes with it |
| --- | --- |
| Character | Castings; identities; photo files and image attachments, kept while anything else uses them |
| Identity | Its cast rows fold into the main identity; photo files and image attachments, kept while anything else uses them |
| Person | Credits, voices, works gallery and its files; photo files and image attachments, kept while anything else uses them; cast rows stay |
| Studio | Credits; logo file, kept while anything else uses it |
| Publisher | Credits; cover file |
| Quote | Image kept |
| Meme | Quote kept |
| Option | Its aliases; one alias alone is removed by re-saving the option without it |
| Image | Refused while attached unless forced |
| Resource group | Everything under it |
| Order | Steps and parts |
| Order part | Nothing; its steps left unfiled |
| A game's own note section (專屬系統) | Its rows and every account's values on them |
| Game choice graph item (block, choice or condition) | Every connection into or out of it and every mark on it; when it led to exactly one item, what led into it leads on there, else the connections into it go; every game save (存檔) naming it loses its At node |
| Game choice graph item and what follows | Every item of it, as above, but nothing is joined; an item shared with another path is kept |
| Game choice graph group | Every item in it, as above |
| Game choice graph connection | Nothing; its items stay |

- Roles: no delete

## What Data History records

- Recently deleted records (`deleted_record`, the Data History page): deleting a group (collection, franchise, series), a media entry, or an entity (person, character, character identity, studio, publisher) — nothing else; also a merge's loser, Remove Uncast and Clean Orphans when they delete one of these
- Old Data History rows of kinds no longer recorded: removed
