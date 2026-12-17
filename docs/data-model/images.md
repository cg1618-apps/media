# Image library

Last verified: 2026-12-16

An uploaded file (`image`) and what it is being used for (`image_attachment`)
— a two-table library on the Rails ActiveStorage / Django shape: one row per
stored file, joined polymorphically to whatever uses it. This is the source
of truth for an uploaded image; `cover_image_file` and the entity photo/logo
columns above are kept written-through by the attach, detach and clear
endpoints, so a reader of those columns never needs the library.

One use has no attachment: a cast photo. `character_casting.photo_file` holds
the storage key itself, because its rows are re-inserted on every cast save
and so have no lasting id to attach to. An image is in use when it has an
attachment **or** a cast row names its `storage_key`.

A stored **file** is in use when anything names it: a record's image column
(`media.cover_image_file`, the entity `photo_file` / `logo_file` columns,
`book_unit.cover_image_file`, `quote.image_file`, `meme.image_file`), a cast
photo, or an attachment of the `image` row whose `storage_key` names it. A
download has two spellings - `<owner_type>/<stem>.jpg` in a column,
`covers/<owner_type>/<stem>.jpg` as a storage key - and both count. Every path
that deletes a file asks first (`app/services/integrations/image_usage.py`,
`file_in_use`) and keeps a file in use, and a cover download for an owner
whose own file another record uses writes a new
`<owner_type>/<id>-<suffix>.jpg` and points only that owner at it.

A **downloaded** image (`uploaded_by` NULL) is not library content in the same
sense: its file is keyed on the owner it was downloaded for, and the next
download for that owner overwrites it in place. So it lives only as long as an
attachment does - detaching or clearing its last use deletes the row and the
file - and a cover downloaded after the backfill has no `image` row at all,
only the file and the mirror column.

## `image`

One stored file, content-addressed by the sha256 of its **normalized** JPEG
bytes. Model: `Image`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `storage_key` | String | no | | Path relative to `static/`. An uploaded row is `library/<checksum>.jpg`; a backfilled legacy row is `covers/<owner_type>/<system_id>.jpg` |
| `thumb_key` | String | yes | | `library/thumbs/<checksum>.jpg` for an uploaded row; NULL for a backfilled legacy row, which has no thumbnail |
| `checksum` | String(64) | no | | sha256 of the normalized bytes, **unique** - this is the dedup. A backfilled row's value is `legacy:<owner_type>/<system_id>.jpg`, since the original file is not re-read during the backfill |
| `original_filename` | String | yes | | What the uploader called it. Display and search only |
| `byte_size` | Integer | yes | | |
| `width` / `height` | Integer | yes | | |
| `uploaded_by` | UUID | yes | | FK `users.id` ON DELETE SET NULL, indexed. NULL for every backfilled (downloaded) image; set only when a person uploaded it - this is how `bulk_download_missing_covers` tells an upload apart from a download it may re-fetch |
| `uploaded_at` | DateTime | yes | now | |

Identical bytes uploaded twice, and identical pixels arriving in two lossless
containers (PNG, lossless WebP), dedup to one row. A lossy JPEG of the same
picture does not: re-encoding decodes to different pixels than its source, so
content addressing cannot bridge the two — dedup is over pixels, not over
"the same picture".

## `image_attachment`

What an image is attached to. Polymorphic: `owner_type` is a plain string
rather than a set of nullable foreign keys, so a new owner type costs a
string, not a migration. Model: `ImageAttachment`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `image_id` | UUID | no | | FK `image.system_id` ON DELETE CASCADE, indexed |
| `owner_type` | String | no | | Hyphenated for media types (`anime-movie`, `tv-show`, matching `app/utils/media_resolver.py`), plain for the rest: `staff`, `character`, `character-identity`, `publisher`, `studio`, `quote`, `meme`, and `book-unit` for a book unit's cover |
| `owner_id` | UUID | no | | **Not a foreign key** - there is no single table to point at, so nothing in the database stops an attachment outliving its owner. The delete code removes them: deleting a media entry, a studio, a publisher or an uncast character deletes its attachments (`app/services/domain/image_release.py`) |
| `role` | String | no | `"cover"` | What the image is for: `cover` for every media/entity owner, `quote`/`quote-image`-shaped roles for quote and meme (see `app/routers/images.py`'s `NON_COVER_ROLE_OWNERS`), and `work` for a picture in a person's gallery of works (below) |
| `position` | Integer | no | `0` | Order within one owner's role. 0 for every single-image role; a `work` gallery numbers its pictures 0, 1, 2 … with no gaps |
| `caption` | String | yes | | What a gallery picture shows. NULL for every single-image role, and for an uncaptioned picture |
| `content_rating` | String | no | `'normal'` | `normal`, `borderline` or `unrestricted` (CHECK `ck_image_attachment_content_rating`). Read only on a `work` gallery picture, which an access mode below the rating does not list; every other role keeps the default. Not in the sheet: attachments do not travel by Backup / Pull |

Unique on `(owner_type, owner_id, role, position)` - re-attaching an owner's
existing role replaces the row rather than creating a second one, so "change
the cover" never leaves two attachments behind.

**A person's gallery of works** is the one multi-image role: a person holding
`author` or `illustrator` (in any scope) has attachments with `owner_type`
`staff`, `role` `work`, ordered by `position`, each with an optional
`caption` (`app/services/domain/person_work_images.py`). Its rows are kept
gapless: removing a picture renumbers the rest, and a reorder or a merge
renumbers in two passes so no row ever lands on a position another still
holds. Unlike a cover, a gallery picture is the person's own rather than
library stock: removing it - one at a time, or with the person - deletes the
`image` row and its file too, unless another attachment or a cast row still
uses the same image (`image_library.drop_if_unused`). Deleting the person
empties the gallery explicitly, since `owner_id` is not a foreign key; merging
two people appends the loser's pictures after the survivor's, dropping any
the survivor already shows. Losing the role later leaves the gallery in place,
still editable, and the API stops taking uploads for it.

## Image focal points

Covers, photos and logos are drawn cropped (CSS `object-fit: cover`), which
shows the middle of the picture. A focal point says where to aim the crop
instead, and how far to zoom. It is stored beside the image column it qualifies, named by
replacing `_file` with `_focus`:

| Image column | Focus column |
|---|---|
| `media.cover_image_file` (proxied onto every entry) | `media.cover_image_focus` (proxied the same way) |
| `person.photo_file`, `character.photo_file`, `character_casting.photo_file` | `photo_focus` on the same table |
| `studio.logo_file`, `publisher.logo_file` | `logo_focus` on the same table |

- **Value.** One of three forms, X and Y each a whole number 0-100:
  - `"X% Y%"` fills the frame aimed at that point (`"50% 20%"`), applied as
    the CSS `object-position`.
  - `"X% Y% Z"` is the same zoomed in by Z, above 1 and at most 4, with at
    most two decimals and no trailing zeros (`"50% 20% 1.5"`, `"30% 15%
    2.25"`). Zoom 1 is written by leaving Z out, so an explicit `1` is
    refused.
  - `"X% Y% fit"` shows the whole picture, letterboxed, placed at X% Y%
    between the bars.

  The SPA turns the value into CSS in one place, `focusStyle` in
  `frontend/src/lib/covers.js`. One Pydantic type,
  `ImageFocus` in `app/schemas/image_focus.py`, validates it on every write
  schema, on entity PATCH and on entry PATCH (`_patch_cover_focus` in
  `app/routers/_factory.py`); an empty string is stored as NULL.
- **NULL means centred at zoom 1**, the default for every image. A fit focus
  is never NULL: a centred fit is `"50% 50% fit"`.
- **It belongs to the picture it was set on.** `mirror_to_owner_column` in
  `app/routers/images.py` is the one place an owner's image key is written
  (attach, detach, clear, forced delete); whenever it changes the key it sets
  the matching focus column to NULL in the same write. Writing the key the
  owner already holds — re-attaching the same image — keeps the focus. A
  forced delete NULLs a cast photo's `photo_focus` along with its
  `photo_file`. An ordinary PUT that leaves the image alone keeps the focus.
- **`quote.image_file` and `meme.image_file` have none.** Those images are
  drawn uncropped, so there is no crop to aim.
- **Not `image_attachment.position`.** That column is ordering within an
  owner's images; the focal-point columns avoid the word "position" for that
  reason.

---
