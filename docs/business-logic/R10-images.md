# R10. Images

## Where cover files are stored

- Covers are on local disk; the repository docs' External APIs page (catalog) says Google Cloud Storage
- A cover download writes a new file when another record uses the current one, so that record's cover does not change (decided, R4; today it overwrites `covers/<type>/<id>.jpg` in place)

## Which picture a character, person or company shows

| Record | Picture shown: first one found, left to right |
| --- | --- |
| Character | Own photo; cast photo in the entry chosen as picture source; that entry's cover; newest cast photo; newest cast entry's cover |
| Identity | Own photo; else the character's picture |
| Person | Own photo; cover of the entry chosen as picture source; newest credited or voiced entry's cover |
| Studio, publisher | Own logo; newest credited entry's cover |

- Only entries the viewer can see are used; chosen entry no longer linked or visible → skipped, next step used
- Newest = latest primary release date; undated entries last
- Cast row shows: photo = row's own, else identity's, else character's

## Image library: uploads, attachments, deletion

- Upload (one or several files)
    1. Over the size limit (10 MB default) → refused
    2. Re-encoded as a safety check; undecodable → refused
    3. Same checksum already in the library → reused
- Attach to an entry's cover: twice is harmless; entry must be visible
- Detach: an uploaded image stays in the library; a downloaded one goes with its last attachment
- Delete: only once every attachment and cast photo is gone (no force on the page); cast photos changed in the cast editor

## Found while checking

1. **Image detach skips the visibility check**: attach checks the entry is visible; detach does not — rec: same check as attach

Corrected from the inventory: identity photo falls back to the character's resolved picture, not its own column; image Delete has a server-side force the page does not offer.
