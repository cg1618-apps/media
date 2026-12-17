# API: covers and images

Last verified: 2026-12-16

## Covers — `/api/covers`

The only way bytes leave `static/covers/`. That folder is **not** mounted as
static: a cover's storage key is `<owner_type>/<system_id>.jpg`, so its URL is
constructible by anyone who learns an entry id, and a cover image is exactly
what a content label exists to hide. Library uploads and quote images keep
their plain `/static/` mounts, because a content hash cannot be derived from an
entry.

| Method | Path                            | Auth   | Description                                                                                                       |
| ------ | ------------------------------- | ------ | ----------------------------------------------------------------------------------------------------------------- |
| `GET`  | `/{owner_type}/{entry_id}.jpg`  | Public | One cover image, or **404**. Public means unauthenticated *reads*, not unguarded: the viewer's gates run first. Optional query `size=thumb` serves the small version (below). |

**`?size=thumb`** serves the cover with its long edge capped at
`image_library.THUMB_EDGE` (400 px, the same edge library uploads' thumbnails
use) — what a list card shows, at about 200 CSS px. Without `size`, the
original is served. Any other `size` value is a 404, like every other input
that does not name a cover. The visibility gate runs first, exactly as for the
original, so a refused request generates and caches nothing.

The thumbnail is made on the first request and cached at
`static/covers/thumbs/<owner_type>/<id>.jpg` (`image_manager.cover_thumbnail`).
A cached thumbnail carries its cover's mtime, and any other mtime on the cover
means the cover changed, so a re-downloaded, restored or moved cover gets a
fresh thumbnail on its next request. A cover already no bigger than the thumb
edge is served as itself rather than copied, and so is one Pillow cannot
decode. The write goes to a temporary file renamed into place, so concurrent
requests for one thumbnail never see a half-written file. Deleting or moving a
cover (`delete_cover_image`, `move_cover_image`) takes its thumbnail with it.

**The media type comes from the `media` row, never from the path.** Both halves
of the pair are caller-supplied here, and a caller-supplied type gates the
request under the wrong `media_type.<key>` permission — the trap
`require_visible_media` documents for writes. An id naming no `media` row is an
entity owner (`staff`, `character`, `publisher`, `studio`) — a shared record,
hidden when every connection it has is hidden, or (not a character) when it is
rated above the viewer's access mode (see
[authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)) — and its photo or logo
answers 404 to exactly the viewers its own page does. A `character-identity`
owner is answered as its character is: the identity is visible exactly when its
character is. For those the owner type
is read from the path, which is safe: the file opened is
`<owner_type>/<id>.jpg`, so naming another folder names another file.

**Everything that is not a hit answers 404** with the same body: an unknown
owner type, a filename that is not a UUID plus `.jpg`, an unknown `size`, an
absent file, and a refusal. A distinct status for any of them would be the existence oracle the
gate exists to close. Path traversal has nothing to traverse — the filename
opened is the canonical form of a parsed UUID, so no caller text reaches the
filesystem call.

**Caching:** `Cache-Control: private, max-age=86400` plus an `ETag` derived
from the served file's mtime and size; a thumbnail's ETag carries a `-thumb`
suffix, so it never equals its original's even when a small cover is served as
its own thumbnail. The browser keeps a cover for a day, and after
that a still-current cover costs a 304 rather than the bytes. A day because
every cover crosses the box's upload, the same one the tunnel serves the whole
site on; the cost is that a re-downloaded cover can show its old image for up
to a day in a browser that already held it, until a hard refresh. `private`
matters — the response depends on who is asking, and a shared cache holding one
would hand a narrowed session the image this route withholds, so Cloudflare
never caches a cover.

---

## Images — `/api/images`

Upload an image from the caller's own machine and attach it to anything else
in the catalogue. Every route is behind `require_manage_images`
(`manage.images`, held by the `admin` and `super` roles) — there is no public
read, and `manage.catalog` alone does not open it. The Auth column's
"Images" is that key.

| Method   | Path                          | Auth   | Description                                                                                                                                |
| -------- | ----------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `POST`   | `/`                           | Images | Upload one file (`multipart/form-data`, field `file`). Validates, re-encodes to JPEG, stores it, and returns the `image` row. Attaches it to nothing — upload and attach are separate calls. 413 over `MAX_IMAGE_UPLOAD_MB` (default 10), 422 if the bytes are not a PNG/JPEG/WebP image. |
| `GET`    | `/`                           | Images | The library, paginated (`limit` ≤200, `offset`). `?q=` matches `original_filename`; `?unused=true` restricts to images with no attachment and no cast row using them as a photo; `?missing=true` restricts to images whose file is not on this machine; `?duplicates=true` is always empty (checksum is unique) and exists to prove dedup rather than to filter anything. `?owner_type=` restricts to images with a visible attachment of that type. Only what the caller can see: an attachment or cast photo whose owner is hidden from them (the owner check below) is left out of each image's `attachments` and `cast_photo_count` and of the `owner_type` filter, and an image every attachment and cast photo of which is hidden is left out of the page and of `total`. |
| `POST`   | `/from-entry`                 | Images | Body: `{media_type, entry_id}`. Copies the entry's stored cover into the library as an upload of that file would be — re-encoded, stored at `library/<checksum>.jpg` with its thumbnail, `uploaded_by` the caller, `original_filename` `<entry display name>.jpg` — and returns the `image` row (201, `ImageOut`). Attaches it to nothing; the picker attaches it like any library pick. Deduplicated by checksum, so copying the same cover twice returns one row; an entry whose cover is already a library image returns that row. 404 "Entry not found." when the entry does not exist, is not of `media_type`, or is hidden from the caller (`entry_visible`); 404 when it has no cover or its cover file is not on this machine; 422 when that file is not an image. The copy is independent of the source and, as a library image, is not gated by the source's content labels — see the [decision](../notes/decisions/2026-11-20-entry-covers-are-copied-into-the-library.md). |
| `POST`   | `/{image_id}/attach`          | Images | Body: `{owner_type, owner_id, role}`. Points an owner at this image; re-attaching the same `(owner_type, owner_id, role)` replaces rather than duplicating. Detach and clear refuse (422) to take the image off a `quote` or `meme` with no text, which would leave it empty. 400 on an `owner_type` outside `ATTACHABLE_OWNERS` - the twelve media types, `staff`, `character`, `character-identity`, `publisher`, `studio`, `quote`, `meme` and `book-unit`. |
| `DELETE` | `/{image_id}/attach/{attachment_id}` | Images | Detach. 404 "Attachment not found." when the owner is hidden from the caller (the owner check below, as for attach); an owner that no longer exists is not hidden, so its attachment can still be detached. An uploaded image (`uploaded_by` set) stays in the library for reuse. A downloaded one is deleted with its file once its last attachment goes: its file is keyed on the owner it was downloaded for, so the next download for that owner overwrites it, and kept in the library it would alias that owner's live cover. |
| `DELETE` | `/owners/{owner_type}/{owner_id}/{role}` | Images | Clear an owner's image, so it has none — the picker's **Remove**. Clears the attachment if there is one (by the rule detach follows), the mirror column, and — for `role` `cover` on a `COVER_OWNERS` type — the file downloaded for the owner at `covers/<owner_type>/<owner_id>.jpg` (or the suffixed name its column holds), unless anything else names it - another record's image column, an attachment, a cast photo (`image_usage.file_in_use`). Keyed on the owner because a cover downloaded after the library was introduced has no `image` row to detach. The next Replace downloads the cover of whatever external id the entry holds then. 204 when there was nothing to clear; 400 on an `owner_type` outside `ATTACHABLE_OWNERS`. |
| `DELETE` | `/{image_id}`                 | Images | Delete the file and its row. 409 while any attachment or cast photo still points at it, unless `?force=true`; the message counts only the attachments and cast photos the caller can see, and an image every use of which is hidden from the caller is a 404 "Image not found.", as the list leaves it out; a forced delete empties those owners' mirror columns and those cast rows' `photo_file`, and NULLs the focus beside each. The file is kept while another record's image column still names it without an attachment. |

**The 404 on attach, detach and clear.** `manage.images` says nothing about *which* entries a
holder may reach, so attaching to or clearing a media owner (one of `MEDIA_TABLES`) also
runs `entry_visible` — the same content-label check a detail read applies —
and answers **404 "Entry not found."** exactly as a genuinely missing entry
would, rather than a 403 that would confirm the entry exists. An entity owner
(`staff`, `character`, `publisher`, `studio`) is a shared record and is asked
the same way through `shared_record_visible`, with the same 404; a
`character-identity` owner is asked through its character
(`identity_visible`), with the same 404. `character-identity` is in
`ATTACHABLE_OWNERS` and `COVER_OWNERS`, mirrors to `photo_file` and
`photo_focus`, and its covers live under `static/covers/character-identity/`.
A `book-unit` owner is asked through its book (`book_unit_visible`, which
calls `entry_visible` with type `book`), with the same 404, and a unit id that
does not exist answers the same way. `book-unit` is in `ATTACHABLE_OWNERS`
but not `COVER_OWNERS` - a unit's cover is always an upload, so there is no
`static/covers/book-unit/` - and mirrors to `book_unit.cover_image_file`, with
no focus column. A `quote` owner is asked through its media entry and a `meme`
owner through its entry or group (`filter_visible_pairs`), with the same 404.
Detach and the library list ask the same question in batches
(`_hidden_owners`), one set of queries per owner type, and there an owner that
no longer exists counts as visible.

**Cast photos.** A cast row's `photo_file` holds an image's storage key
directly, with no attachment: castings are deleted and re-inserted on every
`PUT /api/casting/...`, so their ids cannot own one. The library reads
`character_casting.photo_file` as well as the attachments wherever it asks
whether an image is in use: each image in a response carries
`cast_photo_count`, `?unused=true` leaves those images out, and a delete
refuses them.

**Focal points reset with the picture.** Attach, detach, clear and a forced
delete write the owner's mirror column through `mirror_to_owner_column`;
whenever that changes the key, the owner's focus column
(`cover_image_focus`, `photo_focus`, `logo_focus`) goes back to `null` in the
same write, because a focal point belongs to the picture it was set on.
Re-attaching the image the owner already shows keeps it. `quote`, `meme`
and `book-unit` have no focus column. See
[data-model/images.md](../data-model/images.md#image-focal-points).

**Response models:** `ImageOut` (adds `missing` — computed per request from
whether the file exists on this machine — and `attachments`, the list of
`AttachmentOut` rows pointing at it), `ImageListOut` (`images` + `total`).

---
