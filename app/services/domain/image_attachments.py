"""
Pointing an owner at an image: the attachment row and the owner's mirror
column. Shared by POST /api/images/{id}/attach and by every Add save that
carries an image picked before its record existed (D5: the cover, logo or
photo is written inside the save's one commit). Nothing here commits.
"""

from app import models
from app.utils.media_resolver import MEDIA_TABLES

# One unit of a book (app/models/book.py, BookUnit).
BOOK_UNIT_OWNER = "book-unit"

# The owner tables that carry a mirror column, and what that column is called.
# Media entries mirror onto the `media` supertable's cover_image_file; the
# entity tables carry their own. Read each definition rather than assuming the
# shape is uniform - staff and character use `photo_file`, publisher and
# studio use `logo_file` (not `cover_image_file`), and `quote` and `meme` both
# use `image_file` and resolve against static/quotes/ rather than
# static/covers/. A book unit's cover is `cover_image_file` on `book_unit`.
MIRROR_COLUMNS = {
    "staff": "photo_file",
    "character": "photo_file",
    "character-identity": "photo_file",
    "publisher": "logo_file",
    "studio": "logo_file",
    "quote": "image_file",
    "meme": "image_file",
    BOOK_UNIT_OWNER: "cover_image_file",
}

# The focal-point column beside each mirror column, named `_file` -> `_focus`.
# `quote` and `meme` have none: their images are shown uncropped, so there is
# no crop to aim. Nor has `book-unit`: its cover is a thumbnail beside the
# unit's name, never cropped to a frame.
FOCUS_COLUMNS = {
    "staff": "photo_focus",
    "character": "photo_focus",
    "character-identity": "photo_focus",
    "publisher": "logo_focus",
    "studio": "logo_focus",
}

# `staff` maps to Person, not a `Staff` class - app/models/staff.py defines
# Person, Studio and Publisher; Character lives in app/models/character.py.
_ENTITY_MODELS = {
    "staff": models.Person,
    "character": models.Character,
    "character-identity": models.CharacterIdentity,
    "publisher": models.Publisher,
    "studio": models.Studio,
    "quote": models.Quote,
    "meme": models.Meme,
    BOOK_UNIT_OWNER: models.BookUnit,
}

# Owners that attach with a role other than "cover". Everything else only
# ever mirrors a "cover" role - expressed as set membership rather than a
# growing list of `!= "quote"`-style comparisons, so the next non-cover owner
# type does not have to remember to touch this guard too.
NON_COVER_ROLE_OWNERS: frozenset[str] = frozenset({"quote", "meme"})


def mirror_to_owner_column(db, owner_type, owner_id, role, storage_key):
    """
    Write the storage key onto the owner's legacy column.

    Phase 1 of the expand/contract keeps `cover_image_file` and friends
    written-through so that the Sheets formatters, the download pipelines, the
    orphan checks and every getCoverUrl call in the SPA keep working with no
    change at all. Phases 2 and 3 - moving readers, then dropping the columns -
    are deliberately deferred, and this function is what they eventually delete.

    A focal point belongs to the picture it was set on, so whenever the key
    changes the owner's focus column (`cover_image_focus`, `photo_focus`,
    `logo_focus`) goes back to NULL - centred - in the same write. Writing the
    key the owner already holds keeps the focus: it is the same picture.
    """
    if role != "cover" and owner_type not in NON_COVER_ROLE_OWNERS:
        return

    if owner_type in MEDIA_TABLES:
        model = MEDIA_TABLES[owner_type].model
        row = db.get(model, owner_id)
        if row is not None:
            if row.cover_image_file != storage_key:
                row.cover_image_focus = None
            row.cover_image_file = storage_key
        return

    column = MIRROR_COLUMNS.get(owner_type)
    if column is None:
        return

    model = _ENTITY_MODELS.get(owner_type)
    if model is None:
        return
    row = db.get(model, owner_id)
    if row is not None:
        focus_column = FOCUS_COLUMNS.get(owner_type)
        if focus_column and getattr(row, column) != storage_key:
            setattr(row, focus_column, None)
        setattr(row, column, storage_key)


def attach_image_row(db, image, owner_type, owner_id, role="cover"):
    """
    Point the owner at `image`. Idempotent per (owner, role): re-attaching
    replaces, so "change the cover" never leaves two rows. Who may reach the
    owner is the caller's question. Flushed, not committed.
    """
    existing = (
        db.query(models.ImageAttachment)
        .filter(
            models.ImageAttachment.owner_type == owner_type,
            models.ImageAttachment.owner_id == owner_id,
            models.ImageAttachment.role == role,
            models.ImageAttachment.position == 0,
        )
        .first()
    )
    if existing:
        existing.image_id = image.system_id
        attachment = existing
    else:
        attachment = models.ImageAttachment(
            image_id=image.system_id,
            owner_type=owner_type,
            owner_id=owner_id,
            role=role,
            position=0,
        )
        db.add(attachment)
    mirror_to_owner_column(db, owner_type, owner_id, role, image.storage_key)
    db.flush()
    return attachment
