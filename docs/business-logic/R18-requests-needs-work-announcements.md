# R18. Requests, Needs Work, announcements

## Requests: filing and editing

- Filing (Report a problem or New request, P4)
    1. Kind: new entry, data error, incomplete data, bug, other; a bug may carry a page address
    2. Description required; remark optional
    3. Target record: type and id both given or neither; type known; record exists; must be visible to the filer, else not found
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
