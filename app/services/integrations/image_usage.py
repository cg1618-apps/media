"""
image_usage.py
Whether a stored image file is still used by anything - the one question every
path that deletes or overwrites a file asks first.

A file is named in three kinds of place, and all three are read:

  * a record's own image column - `media.cover_image_file`, `photo_file` on
    person, character and character identity, `logo_file` on studio and
    publisher, `cover_image_file` on a book unit, `image_file` on a quote or a
    meme;
  * an image attachment, through the `image` row whose storage key names the
    file;
  * a cast photo (`character_casting.photo_file`), which has no attachment
    behind it.

One file has several spellings. A download sits at
`static/covers/<owner_type>/<stem>.jpg`, which a column names as
`<owner_type>/<stem>.jpg` and a backfilled `image` row as
`covers/<owner_type>/<stem>.jpg`; a library upload is `library/<checksum>.jpg`
everywhere. The bare `<id>.jpg` of the flat layout names no file - the root is
not an owner folder - so it is never a use of one.

A user is an `(owner_type, owner_id)` pair: the media type for a media entry,
the image router's owner type for the rest (`staff`, `character`,
`character-identity`, `studio`, `publisher`, `book-unit`, `quote`, `meme`),
and `casting` for a cast row. A caller passes the owners it is deleting or
re-pointing as `ignoring`, so their own references do not keep the file.

Only the models are imported here, so image_library and image_manager can
both ask without importing each other.
"""

from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app import models

COVERS_PREFIX = "covers/"
LIBRARY_PREFIX = "library/"
CASTING_USER = "casting"

User = tuple[str, str]

# Every column that names an image file, as (owner_type, model, column).
# owner_type None means the row's own media_type: the twelve media types keep
# their cover on the `media` supertable.
FILE_COLUMNS: tuple[tuple[Optional[str], type, str], ...] = (
    (None, models.Media, "cover_image_file"),
    ("staff", models.Person, "photo_file"),
    ("character", models.Character, "photo_file"),
    ("character-identity", models.CharacterIdentity, "photo_file"),
    ("studio", models.Studio, "logo_file"),
    ("publisher", models.Publisher, "logo_file"),
    ("book-unit", models.BookUnit, "cover_image_file"),
    ("quote", models.Quote, "image_file"),
    ("meme", models.Meme, "image_file"),
    (CASTING_USER, models.CharacterCasting, "photo_file"),
)


def file_spellings(key: Optional[str]) -> tuple[str, ...]:
    """
    Every value a column can hold that names the same file as `key`. Empty
    when `key` names no file at all (blank, or a bare flat-layout name).
    """
    if not key:
        return ()
    if key.startswith(LIBRARY_PREFIX):
        return (key,)
    bare = key.removeprefix(COVERS_PREFIX)
    if "/" not in bare:
        return ()
    return (bare, f"{COVERS_PREFIX}{bare}")


def _user(owner_type: str, owner_id) -> User:
    return (owner_type, str(owner_id))


def file_users(db: Session, key: Optional[str]) -> set[User]:
    """
    Every record that names the file `key` names. Flushes first, so a delete
    or a cleared column staged in this session is already not a use.
    """
    names = file_spellings(key)
    if not names:
        return set()
    db.flush()

    users: set[User] = set()
    for owner_type, model, column in FILE_COLUMNS:
        col = getattr(model, column)
        if owner_type is None:
            rows = db.query(model.media_type, model.system_id).filter(col.in_(names))
            users |= {_user(media_type, system_id) for media_type, system_id in rows}
        else:
            rows = db.query(model.system_id).filter(col.in_(names))
            users |= {_user(owner_type, system_id) for (system_id,) in rows}

    attachments = (
        db.query(models.ImageAttachment.owner_type, models.ImageAttachment.owner_id)
        .join(models.Image, models.Image.system_id == models.ImageAttachment.image_id)
        .filter(models.Image.storage_key.in_(names))
    )
    users |= {_user(owner_type, owner_id) for owner_type, owner_id in attachments}
    return users


def file_in_use(
    db: Session,
    key: Optional[str],
    ignoring: Iterable[tuple[str, object]] = (),
) -> bool:
    """
    Whether anything other than the `ignoring` owners names the file `key`
    names. A key that names no file is never in use.
    """
    ignored = {_user(owner_type, owner_id) for owner_type, owner_id in ignoring}
    return bool(file_users(db, key) - ignored)


def stale_download_rows(db: Session, key: str) -> list:
    """
    The `image` rows that name the downloaded file `key` and are attached to
    nothing. Such a row is a library entry for a file that is about to go: it
    is deleted with the file, as drop_if_unused_download deletes one whose
    last attachment goes.
    """
    names = file_spellings(key)
    if not names:
        return []
    db.flush()
    return [
        image
        for image in db.query(models.Image).filter(
            models.Image.storage_key.in_(names),
            models.Image.uploaded_by.is_(None),
        )
        if db.query(models.ImageAttachment)
        .filter(models.ImageAttachment.image_id == image.system_id)
        .first()
        is None
    ]
