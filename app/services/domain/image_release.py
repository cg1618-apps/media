"""
Releasing the images of records that are being deleted - a media entry, a
person, a character and its identities, a character identity, a studio, a
publisher.

An owner's image can live in three places, and all three are released:

  * its image attachments - deleted. The image they point at goes too once
    nothing else uses it: always for a media entry's (`keep_uploads=False`),
    and otherwise only when it is a download, since an uploaded image stays in
    the library for reuse (`image_library.drop_if_unused_download`);
  * its image column, which goes with the row itself;
  * the file downloaded for it, `covers/<owner_type>/<id>.jpg` (or the
    suffixed name its column holds - image_manager.own_download_keys).

No file is deleted while anything other than the owners being released still
names it - another record's image column, an image attachment, a cast photo
(image_usage.file_in_use). Files are removed only after the caller commits,
so a failed delete never leaves a row pointing at a file that is already
gone.
"""

from dataclasses import dataclass, field
from typing import Optional

from sqlalchemy.orm import Session

from app import models
from app.services.integrations import image_library, image_manager, image_usage

# Owner types in the image library (images.BOOK_UNIT_OWNER, COVER_OWNERS).
BOOK_UNIT_OWNER = "book-unit"
PERSON_OWNER = "staff"
CHARACTER_OWNER = "character"
IDENTITY_OWNER = "character-identity"

# (owner_type, owner_id, the key its image column holds)
Owner = tuple[str, object, Optional[str]]


@dataclass
class ReleasedFiles:
    """The files to remove once the caller's commit has landed."""

    library: list[tuple[str, str]] = field(default_factory=list)
    covers: list[str] = field(default_factory=list)

    def delete(self) -> None:
        for keys in self.library:
            image_library.delete_file(*keys)
        for key in self.covers:
            image_manager.delete_cover_file(key)


def release_owner_images(
    db: Session, owners: list[Owner], *, keep_uploads: bool
) -> ReleasedFiles:
    """
    Detach every image these owners hold and stage the deletes of whatever
    only they used. Call before or after deleting the owners' rows, but
    before the commit; then call `.delete()` on the result after it.
    """
    released = ReleasedFiles()
    ignoring = [(owner_type, owner_id) for owner_type, owner_id, _ in owners]
    drop = (
        image_library.drop_if_unused_download
        if keep_uploads
        else image_library.drop_if_unused
    )

    images: dict = {}
    for owner_type, owner_id, _ in owners:
        for attachment in (
            db.query(models.ImageAttachment)
            .filter(
                models.ImageAttachment.owner_type == owner_type,
                models.ImageAttachment.owner_id == owner_id,
            )
            .all()
        ):
            images.setdefault(attachment.image_id, db.get(models.Image, attachment.image_id))
            db.delete(attachment)
    db.flush()
    for image in images.values():
        dropped = drop(db, image, ignoring)
        if dropped:
            released.library.append(dropped)

    for owner_type, owner_id, current_key in owners:
        if owner_type not in image_manager.COVER_OWNERS:
            continue
        for key in image_manager.own_download_keys(owner_type, owner_id, current_key):
            if image_usage.file_in_use(db, key, ignoring):
                continue
            for stale in image_usage.stale_download_rows(db, key):
                db.delete(stale)
            released.covers.append(key)
    return released


def character_owners(character) -> list["Owner"]:
    """A character and every one of its identities, which go with it."""
    return [(CHARACTER_OWNER, character.system_id, character.photo_file)] + [
        (IDENTITY_OWNER, identity.system_id, identity.photo_file)
        for identity in character.identities
    ]


def release_media_entry_images(
    db: Session, media_type: str, system_id, cover_key: Optional[str]
) -> ReleasedFiles:
    """
    Release a media entry's images, for whatever path deletes it (Delete,
    Clean Orphans): its cover's attachment and its book units' covers, each
    image with them when nothing else uses it, uploaded or downloaded; and
    its downloaded cover file, kept while anything else uses it.
    """
    owners: list[Owner] = [(media_type, system_id, cover_key)]
    if media_type == "book":
        owners.extend(
            (BOOK_UNIT_OWNER, unit.system_id, unit.cover_image_file)
            for unit in db.query(models.BookUnit).filter(
                models.BookUnit.book_id == system_id
            )
        )
    return release_owner_images(db, owners, keep_uploads=False)


def media_entry_cover_would_go(
    db: Session, media_type: str, system_id, cover_key: Optional[str]
) -> bool:
    """
    Whether deleting this media entry would delete its cover file from disk:
    the file is on this machine and nothing else uses it.

    A dry run of release_media_entry_images inside a SAVEPOINT that is always
    rolled back, so the answer is the delete's own guard rather than a copy
    of it.
    """
    own_keys = set(image_manager.own_download_keys(media_type, system_id, cover_key))
    # The library images attached to the media entry itself, not to its book
    # units: those are the units' covers.
    own_images = {
        storage_key
        for (storage_key,) in db.query(models.Image.storage_key)
        .join(models.ImageAttachment, models.ImageAttachment.image_id == models.Image.system_id)
        .filter(
            models.ImageAttachment.owner_type == media_type,
            models.ImageAttachment.owner_id == system_id,
        )
    }
    savepoint = db.begin_nested()
    try:
        released = release_media_entry_images(db, media_type, system_id, cover_key)
    finally:
        savepoint.rollback()
    return any(
        image_manager.cover_file_exists(key)
        for key in released.covers
        if key in own_keys
    ) or any(
        image_library.file_exists(storage_key)
        for storage_key, _ in released.library
        if storage_key in own_images
    )
