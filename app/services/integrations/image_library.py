"""
image_library.py
The uploaded-image library: bytes in, stored file out.

Layout: every library image lives at `library/<checksum>.jpg` under
`static/`, with a thumbnail beside it at `library/thumbs/<checksum>.jpg`.
Storage is CONTENT-ADDRESSED, which buys two things the per-row layout in
image_manager.py cannot give:

  * dedup - the same bytes uploaded twice are one file and one row;
  * a safe replace - a replaced image is a NEW url, so no browser serves the
    old bytes from cache. Under `<owner>/<id>.jpg` the url never changes and a
    replaced cover goes stale in every open tab.

The `library/` tree is a sibling of `covers/`, not part of it, so it is
invisible to `list_all_cover_images()`, which walks COVER_OWNERS folders under
`static/covers/` only - the orphan sweep can never mistake a library file for
a stray cover and delete it.
"""

import hashlib
import io
import logging
import os
from dataclasses import dataclass
from typing import Iterable, Optional

from PIL import Image as PILImage
from PIL import UnidentifiedImageError
from sqlalchemy.orm import Session

from app import models
from app.services.integrations import image_usage

logger = logging.getLogger(__name__)

STATIC_DIR = "static"
LIBRARY_SUBDIR = "library"
THUMB_SUBDIR = "library/thumbs"

# The long edge a stored image is capped at, and the long edge of its
# thumbnail. A cover is displayed at a few hundred pixels; 2000 leaves room to
# zoom without storing a 12-megapixel phone photo forever. THUMB_EDGE is also
# the size of a cover's thumbnail (image_manager.cover_thumbnail): a list card
# is about 200 CSS px wide, so 400 stays sharp on a 2x screen.
MAX_EDGE = 2000
THUMB_EDGE = 400

JPEG_QUALITY = 88


class ImageValidationError(Exception):
    """The uploaded bytes are not an image this application will store."""


@dataclass(frozen=True)
class NormalizedImage:
    jpeg: bytes
    thumb: bytes
    width: int
    height: int
    checksum: str


def _decode(raw: bytes) -> PILImage.Image:
    """
    Decide what the bytes actually are.

    The filename extension and the multipart Content-Type are both supplied by
    the client and are used for nothing. `verify()` consumes the file object,
    so the image has to be opened a second time to be usable - that is Pillow's
    documented contract, not a workaround.
    """
    if not raw:
        raise ImageValidationError("The uploaded file is empty.")

    try:
        PILImage.open(io.BytesIO(raw)).verify()
        return PILImage.open(io.BytesIO(raw))
    except UnidentifiedImageError as exc:
        raise ImageValidationError(
            "That file is not a PNG, JPEG or WebP image."
        ) from exc
    except Exception as exc:
        raise ImageValidationError(f"The image could not be read: {exc}") from exc


def to_rgb(image: PILImage.Image) -> PILImage.Image:
    """
    The image as plain RGB, ready to be written as a JPEG.

    RGB because JPEG has no alpha channel; a transparent PNG would otherwise
    raise on save. The white background is what transparency flattens onto.
    """
    if image.mode in ("RGBA", "LA", "P"):
        backdrop = PILImage.new("RGB", image.size, (255, 255, 255))
        converted = image.convert("RGBA")
        backdrop.paste(converted, mask=converted.split()[-1])
        return backdrop
    if image.mode != "RGB":
        return image.convert("RGB")
    return image


def _encode_jpeg(image: PILImage.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return buf.getvalue()


def thumbnail_jpeg(image: PILImage.Image) -> bytes:
    """
    The JPEG thumbnail of `image`: its long edge capped at THUMB_EDGE, aspect
    kept. The one thumbnail recipe in the application - library uploads and
    the cover route's `?size=thumb` both come through here, so a list card
    gets the same size whichever kind of image it shows. The caller's image is
    not modified.
    """
    thumbnail = to_rgb(image).copy()
    thumbnail.thumbnail((THUMB_EDGE, THUMB_EDGE), PILImage.LANCZOS)
    return _encode_jpeg(thumbnail)


def normalize_image(raw: bytes) -> NormalizedImage:
    """
    Validate, re-encode to JPEG, cap the dimensions, build a thumbnail.

    The re-encode is the SECURITY control and not a format preference: it
    strips EXIF - a phone screenshot carries GPS coordinates - and it cannot
    carry over a payload hidden in a container segment the decoder skipped,
    because the output is written from decoded pixels rather than copied.

    The checksum is taken over the NORMALIZED bytes: identical bytes uploaded
    twice dedup to a single row, and so do identical pixels arriving in two
    LOSSLESS containers (PNG, lossless WebP). A lossy JPEG of the same picture
    deliberately does not - it decodes to different pixels than its source,
    so content addressing cannot bridge the two.
    """
    image = to_rgb(_decode(raw))

    if max(image.size) > MAX_EDGE:
        image.thumbnail((MAX_EDGE, MAX_EDGE), PILImage.LANCZOS)

    jpeg = _encode_jpeg(image)

    return NormalizedImage(
        jpeg=jpeg,
        thumb=thumbnail_jpeg(image),
        width=image.width,
        height=image.height,
        checksum=hashlib.sha256(jpeg).hexdigest(),
    )


def _local_path(key: str) -> str:
    return os.path.join(STATIC_DIR, *key.split("/"))


def store(normalized: NormalizedImage) -> tuple[str, str]:
    """
    Write the image and its thumbnail, returning `(storage_key, thumb_key)`.

    Idempotent by construction: the key is the checksum, so re-storing the same
    picture overwrites identical bytes with identical bytes.
    """
    storage_key = f"{LIBRARY_SUBDIR}/{normalized.checksum}.jpg"
    thumb_key = f"{THUMB_SUBDIR}/{normalized.checksum}.jpg"

    for key, payload in ((storage_key, normalized.jpeg), (thumb_key, normalized.thumb)):
        path = _local_path(key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(payload)

    logger.info("Stored library image: %s", storage_key)
    return storage_key, thumb_key


def file_exists(storage_key: str) -> bool:
    """
    Whether the bytes are on THIS machine.

    False is a normal answer, not an error: uploaded images deliberately do not
    travel through Backup or Pull, so after a machine switch every uploaded
    image is a live reference with no local file.
    """
    if not storage_key:
        return False
    return os.path.exists(_local_path(storage_key))


def uploaded_image_ids(db: Session) -> set:
    """
    Every image that was UPLOADED rather than downloaded.

    `bulk_download_missing_covers` needs this: it re-fetches a missing cover
    from MAL, and an uploaded image cannot be re-fetched by anything, so doing
    that to one destroys the only reference to the file. Lives here rather
    than in the router so a service can read it without reaching upward into
    a router module.
    """
    return {
        row[0]
        for row in db.query(models.Image.system_id)
        .filter(models.Image.uploaded_by.isnot(None))
        .all()
    }


def delete_file(storage_key: str, thumb_key: str) -> None:
    """Remove an image and its thumbnail. Absent files are not an error."""
    for key in (storage_key, thumb_key):
        if not key:
            continue
        try:
            path = _local_path(key)
            if os.path.exists(path):
                os.remove(path)
        except Exception as exc:
            # Non-critical: the row is already gone or going. Log and continue.
            logger.error("Failed to delete library image %s: %s", key, exc)


def _drop(db: Session, image, ignoring) -> Optional[tuple[str, str]]:
    """
    Delete the image row, returning its file keys to remove after the commit
    - or None when something other than the `ignoring` owners still names
    the file (another record's image column, an attachment of another row of
    the same bytes, a cast photo), which keeps the file.
    """
    keys = (image.storage_key, image.thumb_key)
    db.delete(image)
    if image_usage.file_in_use(db, image.storage_key, ignoring):
        return None
    return keys


def drop_if_unused_download(
    db: Session, image, ignoring: Iterable[tuple[str, object]] = ()
) -> Optional[tuple[str, str]]:
    """
    Delete a DOWNLOADED image once nothing is attached to it, returning the
    file keys to remove after the commit - None when the row stays, or when
    the file is still used by something other than the `ignoring` owners
    (the owner being cleared or deleted, whose column may still name it).

    An uploaded image stays in the library when its last use goes: that is
    what the library is for. A downloaded one cannot be reused safely - its
    file is `covers/<owner_type>/<id>.jpg`, keyed on the owner it was fetched
    for. Left in the library it becomes an "unused" image that aliases the
    owner's cover, and deleting it from there deletes that cover.

    Lives here rather than in the images router so a service that deletes an
    image's owner can release it the same way the Remove button does.
    """
    if image is None or image.uploaded_by is not None:
        return None
    db.flush()
    still_used = (
        db.query(models.ImageAttachment)
        .filter(models.ImageAttachment.image_id == image.system_id)
        .first()
    )
    if still_used is not None:
        return None
    return _drop(db, image, ignoring)


def drop_if_unused(
    db: Session, image, ignoring: Iterable[tuple[str, object]] = ()
) -> Optional[tuple[str, str]]:
    """
    Delete an image, uploaded or downloaded, once nothing uses it - no
    attachment and no cast row naming its key - returning the file keys to
    remove after the commit, or None when the row or the file stays.

    For a use whose pictures are its own rather than the library's: a
    person's gallery of works, and a deleted media entry's cover. Removing a
    picture there removes the file, unless the same bytes (one row, by
    checksum) are also some other owner's image.
    """
    if image is None:
        return None
    db.flush()
    attached = (
        db.query(models.ImageAttachment)
        .filter(models.ImageAttachment.image_id == image.system_id)
        .first()
    )
    cast = (
        db.query(models.CharacterCasting)
        .filter(models.CharacterCasting.photo_file == image.storage_key)
        .first()
    )
    if attached is not None or cast is not None:
        return None
    return _drop(db, image, ignoring)
