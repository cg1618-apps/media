# R17. Notes, quotes and memes

## Notes: which sections, and what a write must pass

- Every entry, group and entity page carries Notes; which sections depends on the type of the page's record (the owner)
- Add a row
    1. Owner visible; section applies to the owner type
    2. Row checked: kind and status in the section's vocabulary; required content / locator present; each link has a URL; not empty for its shape; KR-only section only on a KR entry; At node in this game
    3. Second row refused where the section allows one per owner (or one per song list)
    4. Appended at the end of the section
- Edit: the row with the edits applied checked as a new one; moved to another section → last there; a personal row moves only to a mixed section
- Nesting a row under a parent: not under itself, no loop, no catalogue row under a personal one
- Delete: not recorded in Data History (R4); every account's personal values on it go too; personal rows nested under a deleted catalogue row move to the section's top level
- My value on a catalogue row (collected, amount, beaten, ending done, stat Mine, mod status, song and song-list status)
    1. Only fields the section marks personal, each within its vocabulary
    2. Blank clears it; a row with no values left is deleted
- My values and NG reset: owner must be visible to the viewer, as for reading that page's notes; entry, group and entity pages alike

## Notes: a game's own sections (專屬系統, Game only)

- `manage.catalog` defines them: a title, and fields of short text, long text, number, choice (at least one) or links (one per section)
- Field names: required, each once, none called Name
- Mine: fixed once the field is saved; never on links. Group by: one shared short text or choice field
- Renaming a field keeps its values; removing one hides them until it is restored
- A choice taken off a field's list stays on the rows holding it
- A row may only be added to its own game's section
- Cannot be marked Not needed

## Notes: sections marked Not needed (Game, H-Game)

- One mark per media entry per section, the media entry's own: hides the section from every viewer on the detail page; `manage.catalog` writes it
- Markable: the sections the type's detail page shows (personal ones, Quotes and Memes included); any other section → refused (422)
- Set only on the Modify page; Add and the detail page have no control
- A section holding rows may be marked; its rows stay
- Mark empty sections: marks each section holding no rows, counted over every row - catalogue, every account's personal rows, the media entry's quotes and memes; a series' or franchise's rows do not count; marks already set stay
- Written by the Modify page's Save, in its one request (D5); a toggle or Mark empty alone writes nothing, and leaving without saving drops them
- A Save that did not change the marks leaves the stored ones as they are
- Travels on the Game and H-Game tabs (D6)

## Quotes and memes

- Quote / Meme on Add: created; image attached; entry kept picked for the next
- Quote's author: always the account writing it
- Quote or meme: text only, image only, or both; no text and no image → refused (422); a meme with no owner → refused; detaching the last image of a quote or meme with no text → refused
- A meme has one owner: setting one clears any other; a quote already linked to another meme → refused
