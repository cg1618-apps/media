# R17. Notes, quotes, requests, Needs Work

## Notes: which sections, and what a write must pass

- Every entry, group and entity page carries Notes; which sections depends on the type of the page's record (the owner)
- Add a row
    1. Owner visible; section applies to the owner type
    2. Row checked: kind and status in the section's vocabulary; required content / locator present; each link has a URL; not empty for its shape; KR-only section only on a KR entry; At node in this game
    3. Second row refused where the section allows one per owner (or one per song list)
    4. Appended at the end of the section
- Edit: the row with the edits applied checked as a new one; moved to another section → last there; a personal row moves only to a mixed section
- Nesting a row under a parent: not under itself, no loop, no catalogue row under a personal one
- Delete: logged as a deleted record today; decided (R4): no longer recorded; every account's personal values on it go too; personal rows nested under a deleted catalogue row move to the section's top level
- My value on a catalogue row (collected, amount, beaten, ending done, stat Mine, mod status, song and song-list status)
    1. Only fields the section marks personal, each within its vocabulary
    2. Blank clears it; a row with no values left is deleted

## Quotes and memes

- Quote / Meme on Add: created; image attached; entry kept picked for the next
- Quote's author: always the account writing it
- A meme has one owner: setting one clears any other; a quote already linked to another meme → refused

## Requests: filing and editing

- Filing (Report a problem or New request, P4)
    1. Kind: new entry, data error, incomplete data, bug, other; a bug may carry a page address
    2. Description required; remark optional
    3. Target record: type and id both given or neither; type known; record exists; whether the filer can see it not checked
    4. Author's open requests counted; at the limit → refused, draft kept
    5. Stored open, with the target's name copied and the page filed from
- Edit my request: description and remark, only while open; another account's → not found; no delete for the author

## Needs Work (待補充) marks

- Save: one mark per record; blank note stored empty

## Announcements

- Add, or Save while editing
    1. Both trimmed; empty title or body → refused; title cannot start with the internal key prefix
    2. Add: title already in use → refused ("An announcement titled '\<t\>' already exists.")
    3. Edit: original title must still exist; renaming onto another's title → refused
- Stored as system configs → travel through «Backup» and «Pull All»; not logged

## Found while checking

1. **Empty quote or meme accepted by the server**: text-or-image and owner checked only by the form — rec: server refuses a quote with no text and no image, a meme with no image or no owner
2. **My values on notes and NG reset skip the visibility check on entity pages**: checked on entry and group pages; not on person, studio, publisher, character pages — rec: same visibility check as reading that page's notes
3. **Report a problem does not check the filer can see the target**: a hand-made request can name a hidden record and copy its name — rec: target must be visible to the filer, else not found

Corrected from the inventory: my values on notes and NG reset are checked on entry and group pages, unchecked only on entity pages
