# Cover images (local disk)

Last verified: 2026-12-02

Images are stored one per row at `"{owner_type}/{system_id}.jpg"` under `COVER_DIR = "static/covers"`, and the column that references one (`cover_image_file`, `photo_file`, `logo_file`) holds that whole key, folder included. The owner type is the table the id belongs to - each table has its own id space, so a bare id does not identify a file. `image_manager.cover_key()` is the only place the layout is spelled out, and `COVER_OWNERS` lists the seventeen folders: the twelve media types plus `staff`, `character`, `character-identity`, `publisher` and `studio`.

Local disk is the only storage path. `app/services/integrations/image_manager.py` is plain local-disk cover storage and is the only module that knows where the files live. In production that directory is a bind mount into the container, so the files sit on the box's disk as ordinary files - see [deployment-selfhost.md](../deployment-selfhost.md#a-volume-for-the-database-bind-mounts-for-the-images).

| Item | Value |
|---|---|
| Where | `app/main.py` creates one subdirectory per owner type under `static/covers/` at startup and mounts `/static`. |
| `copy_legacy_cover_folders(root)` | Runs in the lifespan, right after the secrets check. For each pair in `LEGACY_COVER_FOLDERS` - `novel` → `book`, the folder the Book type's covers had before it was named Book - copies every file of `static/covers/<old>/` and `static/covers/thumbs/<old>/` into the new folder, with `shutil.copy2` so a thumbnail keeps the mtime the staleness check compares. A copy, not a move: the old folder is left whole, so a rolled-back release, whose stored keys still say `novel/`, finds every cover. It never overwrites, so a cover saved under `book/` since wins and every boot after the first copies nothing; what it copied is logged. The stored keys themselves were rewritten by the migration. Deleting the old folders, and this step, is an open item ([open-items.md](../open-items.md)). |
| `download_cover_image(url, owner_type, system_id)` | Always fetches - `requests.get` with the MediaTracker User-Agent and a 15 s timeout - and writes over whatever file is at the owner's key, through a temporary file renamed into place so a failed download leaves the old file untouched. A file already there is never the answer: callers download only when the owner needs a cover, so it is a leftover, usually the cover of the external id the entry pointed at before. **No resizing or format conversion** - a WebP from Tenrai is stored under a `.jpg` name as-is. Returns the storage key to record on the row, or `None` on any error (logged). |
| `cover_needs_download(current_key, owner_type, system_id)` | What every autofill asks before downloading, and what "only when the entry has no cover" means throughout this page: the column is empty, **or** it names the owner's own download (`<owner_type>/<id>.jpg`, a backfilled row's `covers/<owner_type>/<id>.jpg`, or the flat layout's bare `<id>.jpg` that a Pull can still bring in) and that file is not on this machine. No file ever answers to the bare spelling, so such an entry always needs a download, and the download writes the canonical `<owner_type>/<id>.jpg` over it. A cover that is anything else - a `library/` upload, another entry's download - is never replaced, even when its file is missing: nothing can supply an upload's bytes again. So changing an entry's external id does not replace a cover that is there; clearing it (the picker's **Remove**, `DELETE /api/images/owners/...`) is the explicit step, and the next Replace downloads the new id's. |
| `cover_image_exists(owner_type, id)`, `list_all_cover_images(owner_type=None)`, `delete_cover_image(owner_type, id)` | The checks behind the Calculate-page cover tools (`bulk_check_cover_image`, `bulk_download_missing_covers`, `bulk_delete_orphaned_cover_images` in `app/services/calculation.py`) and the delete-entry background task. All swallow errors and log. `list_all_cover_images` returns keys and ignores anything left at `static/covers/` root, so an un-migrated file belongs to no owner and is never matched to a row; it walks the `COVER_OWNERS` folders only, so it never sees the thumbnail cache either. `delete_cover_image` removes the cover's cached thumbnail with it. |
| `move_cover_image(old_key, new_key)` | Renames one image onto another key (a merge moving the loser's download onto the survivor). The cached thumbnail moves with it; when the moved image has none, the target's old thumbnail is dropped. |
| `cover_thumbnail(source_path)` | Behind `GET /api/covers/...?size=thumb` (see [api.md](../api.md#covers--apicovers)). Returns the file to serve: the thumbnail cached at `static/covers/thumbs/<owner_type>/<id>.jpg`, generated now when missing or when its mtime no longer equals the cover's, or the cover itself when it is no bigger than `THUMB_EDGE` or cannot be decoded. The cache lives inside `static/covers/` because that is the folder production bind-mounts, so it is writable there and survives a redeploy; `thumbs` is not an owner type (asserted in `image_manager.py`), so the cover route cannot address it and the orphan sweep cannot see it. The weekly R2 mirror excludes it - every thumbnail can be rebuilt. The thumbnail recipe is `image_library.thumbnail_jpeg`, shared with library uploads. |
| Frontend URL | `getCoverUrl(coverFile)` in `frontend/src/lib/covers.js` returns `/api/covers/{key}` on every host - the route applies the visibility gates - except when `key` starts with `library/` (an uploaded, content-addressed image), in which case it returns `/static/{key}` instead, and a key already starting with `covers/` (a backfilled `image.storage_key`) becomes `/api/{key}`. It concatenates whatever the column holds, so the folder comes along for free; the "convention filename" fallbacks for an entry with no stored key build `{media_type}/{system_id}.jpg` and need the caller to have tagged the entry with its media type (`withMediaType`). |

## Placeholder handling

- **In the app**: there is no placeholder file on disk. When `cover_image_file` is empty or `"N/A"`, `getCoverUrl` returns `FALLBACK_SVG`, an inline grey "No Image" SVG; cards also set `onError` to swap in the same SVG if the real URL 404s.
- **From Comic Vine**: its stock placeholder is filtered out before download (see above), so a comic with no real cover keeps `cover_image_file` empty and shows the app's fallback.
- **From Tenrai**: an entry's cover URL is downloaded as the mapper finds it. A person's or character's photo is not: `_mal_photo` (`app/utils/tenrai_utils.py`) drops MAL's question-mark placeholder image (`MAL_PLACEHOLDER_IMAGE_MARKER` in the URL), so a person or character MAL has no picture for keeps an empty photo.
- **From TMDB**: no filtering — whatever URL the mapper finds is downloaded.

## Download missing covers

The Control Center's **Download missing covers** (`bulk_download_missing_covers`) re-fetches the cover of every entry whose stored cover file is gone, and writes the cover **only** - no other column, no rating, no credit, no reference row. It does not run the autofills: `app/services/domain/covers.py` reads each source's record through the autofill's own client and mapper and downloads the url they pick. Each type's sources are tried in its Fill cover order until one lands a cover:

| Type | Cover sources |
|---|---|
| anime (every airing type, Other included), anime movie, hentai | Tenrai's anime record |
| manga, h-comic | Tenrai's manga record |
| book | Tenrai's manga record; then, while there is still none and the book has an `openlibrary_id`, Open Library's |
| movie | TMDB's poster |
| TV show | the TMDB season's poster, else the show's |
| cartoon | as movie on a `Movie` cartoon, as TV show on a `TV` one; any other airing type has no source |
| comic | Comic Vine's volume image |
| game | IGDB, Steam's library capsule, Steam's header image |
| h-game | DLsite, Steam's library capsule, IGDB, Steam's header image |

An entry with no id any of its sources reads is counted and skipped ("N skipped (no external source on the entry)"), and one whose cover is an upload is skipped and counted separately. A source that fails is logged and the next is tried.
