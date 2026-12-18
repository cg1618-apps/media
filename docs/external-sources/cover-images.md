# Cover images (local disk)

Last verified: 2026-12-10

Rules: [R10](../business-logic/R10-images.md); Check & Download Covers: [D2](../business-logic/D2-will-create-reviewable-results.md#check--download-covers).

Images are stored one per row at `"{owner_type}/{system_id}.jpg"` under `COVER_DIR = "static/covers"`, and the column that references one (`cover_image_file`, `photo_file`, `logo_file`) holds that whole key, folder included. The owner type is the table the id belongs to - each table has its own id space, so a bare id does not identify a file. `image_manager.cover_key()` is the only place the layout is spelled out, and `COVER_OWNERS` lists the seventeen folders: the twelve media types plus `staff`, `character`, `character-identity`, `publisher` and `studio`.

Local disk is the only storage path. `app/services/integrations/image_manager.py` is plain local-disk cover storage and is the only module that knows where the files live. In production that directory is a bind mount into the container, so the files sit on the box's disk as ordinary files - see [deployment-selfhost.md](../deployment-selfhost.md#a-volume-for-the-database-bind-mounts-for-the-images).

`app/main.py` creates one subdirectory per owner type under `static/covers/` at
startup and mounts `/static`.

### Downloading

**`cover_needs_download(current_key, owner_type, system_id)`** is what every
autofill asks first, and what "only when the entry has no cover" means
throughout these pages. It is true when the column is empty, **or** when it
names the owner's own download and that file is not on this machine.

- The own download is `<owner_type>/<id>.jpg`, or the suffixed
  `<owner_type>/<id>-<suffix>.jpg` a shared file made it download to, either
  with a backfilled row's `covers/` prefix; or the flat layout's bare
  `<id>.jpg` that a Pull can still bring in. No file ever answers to the bare
  spelling, so such an entry always needs a download, and the download writes a
  real key in its place.
- A cover that is anything else - a `library/` upload, another entry's download
  - is never replaced, even when its file is missing: nothing can supply an
  upload's bytes again.
- So changing an entry's external id does not replace a cover that is there.
  Clearing it (the picker's **Remove**, `DELETE /api/images/owners/...`) is the
  explicit step, and the next Replace downloads the new id's.

**`download_stem(db, owner_type, system_id)`** names the file a download writes:
the owner's id, unless another record uses `<owner_type>/<id>.jpg` - another
record's image column, an image attachment or a cast photo
(`image_usage.file_in_use`) - when it is a fresh `<id>-<suffix>`. A download
therefore never changes another record's picture. Every autofill
(`autofill._download_cover`) and Download missing covers ask it.

**`download_cover_image(url, owner_type, stem)`** always fetches (the
MediaTracker User-Agent, a 15 s timeout) and writes over whatever file is at
`<owner_type>/<stem>.jpg`, through a temporary file renamed into place, so a
failed download leaves the old file untouched. A file already there is never
the answer: callers download only when the owner needs a cover, so it is a
leftover, usually the cover of the external id the entry pointed at before.
There is **no resizing or format conversion** - a WebP from Tenrai is stored
under a `.jpg` name as-is. It returns the storage key to record on the row, or
`None` on any error (logged).

### Checking, moving and deleting

- **Checks and deletes.** `cover_image_exists(owner_type, id)`,
  `list_all_cover_images(owner_type=None)`, `delete_cover_image(owner_type,
  stem)` and `delete_cover_file(key)` are behind
  [Check & Download Covers](../data-actions.md#7-cover-image-maintenance) and the file removal of
  every delete. All swallow errors and log.
- **A deleting caller asks `image_usage.file_in_use` first** and keeps a file
  anything else names (another record's image column, an attachment, a cast
  photo); `delete_cover_image` itself does not ask. It removes the cover's
  cached thumbnail with it.
- **`list_all_cover_images`** walks the `COVER_OWNERS` folders only, so it never
  sees the thumbnail cache, nor anything left at the `static/covers/` root: an
  un-migrated file there belongs to no owner and is never matched to a row.
- **`move_cover_image(old_key, new_key)`** renames one image onto another key (a
  merge moving the loser's download onto the survivor). The cached thumbnail
  moves with it; when the moved image has none, the target's old thumbnail is
  dropped.

### Thumbnails

`cover_thumbnail(source_path)` is behind `GET /api/covers/...?size=thumb` (see
[api/images.md](../api/images.md#covers--apicovers)). It returns the file to
serve: the thumbnail cached at `static/covers/thumbs/<owner_type>/<id>.jpg`,
generated now when missing or when its mtime no longer equals the cover's, or
the cover itself when it is no bigger than `THUMB_EDGE` or cannot be decoded.

- The cache lives inside `static/covers/` because that is the folder production
  bind-mounts, so it is writable there and survives a redeploy.
- `thumbs` is not an owner type (asserted in `image_manager.py`), so the cover
  route cannot address it and the orphan sweep cannot see it.
- The weekly R2 mirror excludes it - every thumbnail can be rebuilt.
- The recipe is `image_library.thumbnail_jpeg`, shared with library uploads.

### The frontend URL

`getCoverUrl(coverFile)` in `frontend/src/lib/covers.js` turns whatever key the
column holds into a URL:

| Key | URL |
|---|---|
| `<owner_type>/...` | `/api/covers/{key}` on every host - the route applies the visibility gates |
| starts with `library/` (an uploaded, content-addressed image) | `/static/{key}` |
| starts with `covers/` (a backfilled `image.storage_key`) | `/api/{key}` |

The "convention filename" fallbacks for an entry with no stored key build
`{media_type}/{system_id}.jpg` and need the caller to have tagged the entry with
its media type (`withMediaType`).

### The old `novel` folder

`copy_legacy_cover_folders(root)` runs in the lifespan, right after the secrets
check. For each pair in `LEGACY_COVER_FOLDERS` - `novel` → `book` - it copies
every file of `static/covers/<old>/` and `static/covers/thumbs/<old>/` into the
new folder, with `shutil.copy2` so a thumbnail keeps the mtime the staleness
check compares.

- A copy, not a move: the old folder is left whole, so a rolled-back release,
  whose stored keys still say `novel/`, finds every cover.
- It never overwrites, so a cover already under `book/` wins and every boot
  after the first copies nothing; what it copied is logged.
- Deleting the old folders, and this step, is an open item
  ([open-items.md](../open-items.md)).

## Placeholder handling

- **In the app**: there is no placeholder file on disk. When `cover_image_file` is empty or `"N/A"`, `getCoverUrl` returns `FALLBACK_SVG`, an inline grey "No Image" SVG; cards also set `onError` to swap in the same SVG if the real URL 404s.
- **From Comic Vine**: its stock placeholder is filtered out before download ([Comic Vine](comic-vine.md)), so a comic with no real cover keeps `cover_image_file` empty and shows the app's fallback.
- **From Tenrai**: an entry's cover URL is downloaded as the mapper finds it. A person's or character's photo is not: `_mal_photo` (`app/utils/tenrai_utils.py`) drops MAL's question-mark placeholder image (`MAL_PLACEHOLDER_IMAGE_MARKER` in the URL), so a person or character MAL has no picture for keeps an empty photo.
- **From TMDB**: no filtering — whatever URL the mapper finds is downloaded.

## Download missing covers

The Control Center's **Download missing covers** (`bulk_download_missing_covers`) re-fills every media entry whose stored cover file is gone. Its cover field is cleared and its type's **Fill** runs for that one media entry (`runner.fill_one`, the per-entry fetch Fill itself uses), so the cover comes from the type's Fill sources, with Fill's routing, and any other blank field is filled too. Fill's rules apply: a field marked Does not exist is never written.

- **A used-up rate limit** (the spec's `budget`: OMDb's day, Comic Vine's hour, the Steam storefront's window) stops that type rather than waiting. Its remaining media entries are named as skipped and the log row is Partial.
- **Skipped before any fetch, and counted: no source** - a media entry with no id its Fill reads (`has_cover_source`, `app/services/domain/covers.py`; per type in [D2](../business-logic/D2-will-create-reviewable-results.md#check--download-covers)).
- **Skipped and counted separately: an upload** - a cover attachment pointing at an uploaded `image` row (`uploaded_by` set). Re-fetching over it would destroy the only reference to a file no API can supply.
- **Each media entry is committed as it is done.** One whose Fill raises is rolled back on its own; one whose Fill reports a source failure without landing a cover is not counted as downloaded. Either is named in `failed`, and the run goes on.

The message is `Downloaded X of Y missing cover images.` plus, when each applies:

- `N skipped (uploaded image, not re-fetchable).`
- `N skipped (no source).`
- `N skipped - the source's rate limit is used up (A, B). Run again later to finish.`
- `Failed: A, B.`
