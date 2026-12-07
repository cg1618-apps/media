"""
routers/images.py
Upload an image from your own machine and attach it to something.

Every other image this application holds arrived by download from an external
API. This is the one place bytes come from the user.

Upload and attach are deliberately SEPARATE calls. An image can be uploaded to
the library with no owner in mind, and an existing image can be attached to a
second owner without re-uploading; the picker widget simply makes both calls in
sequence.
"""

import os
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Iterable, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import false
from sqlalchemy.orm import Session

from app import models
from app.config import settings
from app.dependencies import get_db
from app.schemas.image import (
    AttachmentIn,
    AttachmentOut,
    EntryCoverIn,
    ImageListOut,
    ImageOut,
)
from app.services.domain.quote_meme_content import (
    CONTENT_IMAGE_OWNERS,
    is_blank,
    refuse_removing_the_only_content,
)
from app.services.integrations import image_library, image_manager, image_usage
from app.services.rbac.enforcement import (
    book_unit_visible,
    entry_visible,
    filter_visible_pairs,
)
from app.services.rbac.resolver import Viewer, require_manage_images, viewer_user_id
from app.services.rbac.shared_visibility import (
    ENTITY_OWNER_MODELS,
    IDENTITY_OWNER,
    hidden_record_ids,
    identity_visible,
    shared_record_visible,
)
from app.utils.media_resolver import MEDIA_TABLES

router = APIRouter(prefix="/api/images", tags=["Images"])

# One unit of a book (app/models/book.py, BookUnit). Seen exactly when its
# book is - see enforcement.book_unit_visible.
BOOK_UNIT_OWNER = "book-unit"

MAX_UPLOAD_BYTES = settings.max_image_upload_mb * 1024 * 1024

# Read in 1MB chunks so an oversized body is refused partway through rather
# than after the whole thing is in memory.
CHUNK_SIZE = 1024 * 1024

# Every owner an image may be attached to. The media types come from
# MEDIA_TABLES so the hyphen/underscore split stays in one place; the rest are
# named explicitly. Note this is NOT the same set as image_manager.COVER_OWNERS,
# which has no `quote`, `meme` or `book-unit` - the shape reads uniform and is
# not. Those three only ever hold an uploaded image (`library/...`): nothing
# downloads one, so there is no `covers/<owner_type>/` folder for them.
ATTACHABLE_OWNERS: frozenset[str] = frozenset(MEDIA_TABLES) | frozenset(
    {
        "staff",
        "character",
        "character-identity",
        "publisher",
        "studio",
        "quote",
        "meme",
        BOOK_UNIT_OWNER,
    }
)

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


def _owner_image_key(db, owner_type, owner_id) -> Optional[str]:
    """The key the owner's mirror column holds, or None."""
    if owner_type in MEDIA_TABLES:
        row = db.get(models.Media, owner_id)
        return row.cover_image_file if row is not None else None
    model, column = _ENTITY_MODELS.get(owner_type), MIRROR_COLUMNS.get(owner_type)
    if model is None or column is None:
        return None
    row = db.get(model, owner_id)
    return getattr(row, column) if row is not None else None


def _cast_photo_keys(db):
    """
    The storage keys cast rows use as photos, as a subquery.

    A casting cannot own an attachment - `replace_casting` deletes and
    re-inserts every row on each save, so its ids do not last - and its
    photo_file is the only record that it uses an image. Anything asking
    whether an image is in use has to read this as well as the attachments.
    """
    return db.query(models.CharacterCasting.photo_file).filter(
        models.CharacterCasting.photo_file.isnot(None)
    )


def _require_reachable_owner(db, viewer, owner_type, owner_id) -> None:
    """
    400 on an owner type no image can belong to; 404 on an owner the caller
    cannot see.

    The permission gate is NOT sufficient on its own. manage.catalog says
    nothing about WHICH entries a writer may reach, so a media owner is checked
    against entry_visible and 404s exactly as a missing entry does - writes
    follow reads. An entity owner (staff, character, publisher, studio) is a
    shared record and is checked against shared_record_visible the same way.
    A book unit is checked through its book, and 404s when it does not exist.
    A quote or meme is checked through the entry or group it belongs to.
    """
    if owner_type not in ATTACHABLE_OWNERS:
        raise HTTPException(
            status_code=400, detail=f"Unknown owner type: {owner_type}"
        )
    if owner_type in MEDIA_TABLES:
        if not entry_visible(db, viewer, owner_type, owner_id):
            raise HTTPException(status_code=404, detail="Entry not found.")
    elif owner_type == IDENTITY_OWNER:
        if not identity_visible(db, viewer, owner_id):
            raise HTTPException(status_code=404, detail="Entry not found.")
    elif owner_type == BOOK_UNIT_OWNER:
        if not book_unit_visible(db, viewer, owner_id):
            raise HTTPException(status_code=404, detail="Entry not found.")
    elif owner_type in ENTITY_OWNER_MODELS:
        model = ENTITY_OWNER_MODELS[owner_type]
        if not shared_record_visible(db, viewer, model, owner_id):
            raise HTTPException(status_code=404, detail="Entry not found.")
    elif _hidden_owners(db, viewer, [(owner_type, owner_id)]):
        raise HTTPException(status_code=404, detail="Entry not found.")


# The (kind, id) a quote's or meme's owner column names, for the visibility
# check: a quote belongs to an entry, a meme to an entry or one group tier.
_MEME_OWNER_COLUMNS = (
    ("collection", models.Meme.collection_id),
    ("franchise", models.Meme.franchise_id),
    ("series", models.Meme.series_id),
)


def _hidden_owners(
    db: Session, viewer, owners: Iterable[tuple[str, UUID]]
) -> set[tuple[str, UUID]]:
    """
    The (owner_type, owner_id) pairs among `owners` whose owner is hidden from
    `viewer`, batched: a handful of queries per owner TYPE, never per owner.

    The same answer `_require_reachable_owner` gives one owner, with one
    difference that matters to detach: an owner that no longer exists is NOT
    hidden, so the attachment it left behind can still be taken off. A quote
    is hidden with its entry, a meme with its entry or group, a book unit
    with its book, an identity with its character.
    """
    owners = set(owners)
    if viewer is None or not owners:
        return set()
    ids_by_type: dict[str, set[UUID]] = defaultdict(set)
    for owner_type, owner_id in owners:
        ids_by_type[owner_type].add(owner_id)

    hidden: set[tuple[str, UUID]] = set()
    # Owners judged through an entry or a group: owner -> (type, id).
    through: dict[tuple[str, UUID], tuple[str, UUID]] = {}
    for owner_type, ids in ids_by_type.items():
        if owner_type in MEDIA_TABLES:
            through.update({(owner_type, i): (owner_type, i) for i in ids})
        elif owner_type == BOOK_UNIT_OWNER:
            for unit_id, book_id in db.query(
                models.BookUnit.system_id, models.BookUnit.book_id
            ).filter(models.BookUnit.system_id.in_(ids)):
                through[(owner_type, unit_id)] = ("book", book_id)
        elif owner_type == "quote":
            for quote_id, media_id, media_type in (
                db.query(models.Quote.system_id, models.Media.system_id, models.Media.media_type)
                .join(models.Media, models.Media.system_id == models.Quote.media_id)
                .filter(models.Quote.system_id.in_(ids))
            ):
                through[(owner_type, quote_id)] = (media_type, media_id)
        elif owner_type == "meme":
            rows = (
                db.query(
                    models.Meme.system_id,
                    models.Meme.media_id,
                    models.Media.media_type,
                    *(column for _tier, column in _MEME_OWNER_COLUMNS),
                )
                .outerjoin(models.Media, models.Media.system_id == models.Meme.media_id)
                .filter(models.Meme.system_id.in_(ids))
            )
            for meme_id, media_id, media_type, *tier_ids in rows:
                if media_id is not None and media_type is not None:
                    through[(owner_type, meme_id)] = (media_type, media_id)
                    continue
                for (tier, _column), tier_id in zip(_MEME_OWNER_COLUMNS, tier_ids):
                    if tier_id is not None:
                        through[(owner_type, meme_id)] = (tier, tier_id)
                        break
        elif owner_type == IDENTITY_OWNER:
            characters = dict(
                db.query(
                    models.CharacterIdentity.system_id,
                    models.CharacterIdentity.character_id,
                ).filter(models.CharacterIdentity.system_id.in_(ids))
            )
            hidden_characters = hidden_record_ids(
                db, viewer, models.Character, characters.values()
            )
            hidden |= {
                (owner_type, identity_id)
                for identity_id, character_id in characters.items()
                if character_id in hidden_characters
            }
        elif owner_type in ENTITY_OWNER_MODELS:
            model = ENTITY_OWNER_MODELS[owner_type]
            hidden |= {
                (owner_type, record_id)
                for record_id in hidden_record_ids(db, viewer, model, ids)
            }

    if through:
        visible = filter_visible_pairs(db, viewer, set(through.values()))
        hidden |= {owner for owner, target in through.items() if target not in visible}
    return hidden


@dataclass
class _HiddenUses:
    """The attachments and cast rows hidden from one viewer, by id."""

    attachment_ids: set[UUID] = field(default_factory=set)
    casting_ids: set[UUID] = field(default_factory=set)


def _hidden_uses(db: Session, viewer, image_ids: Optional[Iterable[UUID]] = None) -> _HiddenUses:
    """
    Which attachments and cast photos are hidden from `viewer`, for the images
    named, or for the whole library when none are. A cast photo is hidden
    with the media entry its cast row is on.
    """
    if viewer is None:
        return _HiddenUses()
    attachments = db.query(
        models.ImageAttachment.system_id,
        models.ImageAttachment.owner_type,
        models.ImageAttachment.owner_id,
    )
    castings = db.query(
        models.CharacterCasting.system_id,
        models.CharacterCasting.media_type,
        models.CharacterCasting.entry_id,
    ).filter(models.CharacterCasting.photo_file.isnot(None))
    if image_ids is not None:
        image_ids = list(image_ids)
        if not image_ids:
            return _HiddenUses()
        attachments = attachments.filter(models.ImageAttachment.image_id.in_(image_ids))
        keys = db.query(models.Image.storage_key).filter(
            models.Image.system_id.in_(image_ids)
        )
        castings = castings.filter(models.CharacterCasting.photo_file.in_(keys))
    attachment_rows = attachments.all()
    hidden_owners = _hidden_owners(
        db, viewer, {(owner_type, owner_id) for _id, owner_type, owner_id in attachment_rows}
    )
    casting_rows = castings.all()
    visible_entries = filter_visible_pairs(
        db, viewer, {(media_type, entry_id) for _id, media_type, entry_id in casting_rows}
    )
    return _HiddenUses(
        attachment_ids={
            row_id
            for row_id, owner_type, owner_id in attachment_rows
            if (owner_type, owner_id) in hidden_owners
        },
        casting_ids={
            row_id
            for row_id, media_type, entry_id in casting_rows
            if (media_type, entry_id) not in visible_entries
        },
    )


def _wholly_hidden_image_ids(db: Session, hidden: _HiddenUses) -> set[UUID]:
    """The images with at least one use, every one of which is hidden: the
    library leaves them out for that viewer, and treats them as missing."""
    if not hidden.attachment_ids and not hidden.casting_ids:
        return set()
    uses: dict[UUID, list[bool]] = defaultdict(list)
    for image_id, attachment_id in db.query(
        models.ImageAttachment.image_id, models.ImageAttachment.system_id
    ):
        uses[image_id].append(attachment_id in hidden.attachment_ids)
    for image_id, casting_id in (
        db.query(models.Image.system_id, models.CharacterCasting.system_id)
        .join(
            models.CharacterCasting,
            models.CharacterCasting.photo_file == models.Image.storage_key,
        )
    ):
        uses[image_id].append(casting_id in hidden.casting_ids)
    return {image_id for image_id, flags in uses.items() if flags and all(flags)}


def _read_capped(upload: UploadFile) -> bytes:
    """
    Read the body, refusing anything over the cap.

    Content-Length is checked first because it is free, and then ignored: it is
    a claim from the client, so the streaming check below is the one that
    actually holds. `upload.size` is only populated by newer Starlette
    versions, so it is read defensively.
    """
    declared = getattr(upload, "size", None)
    if declared is not None and declared > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Image exceeds the {settings.max_image_upload_mb}MB limit.",
        )

    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = upload.file.read(CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=413,
                detail=f"Image exceeds the {settings.max_image_upload_mb}MB limit.",
            )
        chunks.append(chunk)

    return b"".join(chunks)


def _to_out(
    db: Session, image: models.Image, viewer, hidden: Optional[_HiddenUses] = None
) -> ImageOut:
    """One image, plus the two things only a request can know. Its
    attachments and its cast photo count leave out what is hidden from
    `viewer`; `hidden` is that answer when the caller already has it."""
    if hidden is None:
        hidden = _hidden_uses(db, viewer, [image.system_id])
    out = ImageOut.model_validate(image)
    out.missing = not image_library.file_exists(image.storage_key)
    out.attachments = [
        AttachmentOut.model_validate(row)
        for row in db.query(models.ImageAttachment)
        .filter(models.ImageAttachment.image_id == image.system_id)
        .all()
        if row.system_id not in hidden.attachment_ids
    ]
    out.cast_photo_count = sum(
        1
        for (casting_id,) in db.query(models.CharacterCasting.system_id).filter(
            models.CharacterCasting.photo_file == image.storage_key
        )
        if casting_id not in hidden.casting_ids
    )
    return out


@router.post("", status_code=201, response_model=ImageOut, summary="Upload an image")
def upload_image(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_images),
):
    """
    Validate, normalize and store one image. Attaches it to nothing.

    The re-encode inside normalize_image is the security control: the filename
    extension and the multipart content type are both client-supplied and are
    used for nothing here.
    """
    normalized = read_upload(file)
    image = save_upload(db, normalized, file.filename, admin)
    db.commit()
    db.refresh(image)

    return _to_out(db, image, admin)


def read_upload(upload: UploadFile) -> image_library.NormalizedImage:
    """
    One uploaded file, read under the cap and normalized: 413 over the cap,
    422 when it is not an image. Writes nothing, so a caller taking several
    files can refuse the whole request before any of them is stored.
    """
    raw = _read_capped(upload)
    try:
        return image_library.normalize_image(raw)
    except image_library.ImageValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def save_upload(
    db: Session,
    normalized: image_library.NormalizedImage,
    filename: Optional[str],
    uploader: Viewer,
) -> models.Image:
    """
    Store a normalized upload and return its library row, uncommitted.

    The same picture already in the library is that row: the bytes are
    re-stored anyway, since they may be missing on this machine even though
    the row is not. Every upload in the application comes through here -
    POST /api/images and a person's gallery of works.
    """
    existing = (
        db.query(models.Image)
        .filter(models.Image.checksum == normalized.checksum)
        .first()
    )
    if existing:
        image_library.store(normalized)
        return existing

    storage_key, thumb_key = image_library.store(normalized)
    image = models.Image(
        storage_key=storage_key,
        thumb_key=thumb_key,
        checksum=normalized.checksum,
        original_filename=filename,
        byte_size=len(normalized.jpeg),
        width=normalized.width,
        height=normalized.height,
        uploaded_by=viewer_user_id(uploader),
    )
    db.add(image)
    db.flush()
    return image


def _entry_cover_path(cover_key: str) -> str:
    """
    Where an entry's `cover_image_file` lives on disk. The column is relative
    to static/covers/ for a download (`<owner_type>/<id>.jpg`), but may also
    hold a library key or a backfilled `covers/...` storage key - the same two
    roots lib/covers.js getCoverUrl tells apart.
    """
    if cover_key.startswith(f"{image_library.LIBRARY_SUBDIR}/"):
        return os.path.join(image_library.STATIC_DIR, *cover_key.split("/"))
    cover_key = cover_key.removeprefix("covers/")
    return os.path.join(image_manager.COVER_DIR, *cover_key.split("/"))


@router.post(
    "/from-entry",
    status_code=201,
    response_model=ImageOut,
    summary="Copy an entry's cover into the library",
)
def copy_entry_cover(
    payload: EntryCoverIn,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_images),
):
    """
    Import an entry's stored cover into the library, as an upload of the same
    file would be: re-encoded, stored at `library/<checksum>.jpg` with its
    thumbnail, and deduplicated by checksum. Attaches it to nothing - the
    picker attaches the returned row like any other library pick.

    A COPY, not a reference: the source's file is keyed on the source entry,
    so its next download overwrites it and its Remove deletes it. The copy is
    the caller's own and outlives both. The price is that a library image is
    not gated by content labels, so a cover copied from a labelled entry is
    served ungated through its new owner - see
    docs/notes/decisions/2026-11-20-entry-covers-are-copied-into-the-library.md.

    404 when the entry does not exist, is not the type named, is hidden from
    the caller (indistinguishable from missing), has no cover, or its cover
    file is not on this machine; 422 when that file is not an image.
    """
    media = db.get(models.Media, payload.entry_id)
    if (
        media is None
        or media.media_type != payload.media_type
        or not entry_visible(db, admin, media.media_type, media.system_id)
    ):
        raise HTTPException(status_code=404, detail="Entry not found.")

    cover_key = media.cover_image_file
    if not cover_key or cover_key == "N/A":
        raise HTTPException(status_code=404, detail="That entry has no cover.")

    # Already a library image: it is that row. Re-importing it would re-encode
    # a JPEG into different bytes and a second row of the same picture.
    if cover_key.startswith(f"{image_library.LIBRARY_SUBDIR}/"):
        existing = (
            db.query(models.Image)
            .filter(models.Image.storage_key == cover_key)
            .first()
        )
        if existing is not None:
            return _to_out(db, existing, admin)

    path = _entry_cover_path(cover_key)
    if not os.path.isfile(path):
        raise HTTPException(
            status_code=404, detail="That entry's cover is not on this machine."
        )
    with open(path, "rb") as handle:
        raw = handle.read()
    try:
        normalized = image_library.normalize_image(raw)
    except image_library.ImageValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    image = save_upload(db, normalized, f"{media.display_name}.jpg", admin)
    db.commit()
    db.refresh(image)
    return _to_out(db, image, admin)


@router.get("", response_model=ImageListOut, summary="The image library")
def list_images(
    unused: bool = Query(False),
    missing: bool = Query(False),
    duplicates: bool = Query(False),
    owner_type: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    limit: int = Query(60, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_images),
):
    """
    The library, filtered by the questions the manager page and picker ask.

    Only what the caller can see: an attachment or cast photo whose owner is
    hidden from them is left out of every image, of the owner-type filter and
    of the cast photo count, and an image every use of which is hidden is
    left out altogether, `total` included.
    """
    if owner_type is not None and owner_type not in ATTACHABLE_OWNERS:
        raise HTTPException(
            status_code=400, detail=f"Unknown owner type: {owner_type}"
        )

    hidden = _hidden_uses(db, admin)
    query = db.query(models.Image)
    wholly_hidden = _wholly_hidden_image_ids(db, hidden)
    if wholly_hidden:
        query = query.filter(models.Image.system_id.notin_(wholly_hidden))

    if q:
        query = query.filter(models.Image.original_filename.ilike(f"%{q}%"))

    if unused:
        attached = db.query(models.ImageAttachment.image_id)
        query = query.filter(
            models.Image.system_id.notin_(attached),
            models.Image.storage_key.notin_(_cast_photo_keys(db)),
        )

    # `unused` (no attachments at all) and `owner_type` (has an attachment of
    # a given type) are contradictory: no image can satisfy both. Rather than
    # 400 on the combination - a picker wiring both chips together is a UI
    # bug, not a request worth failing loudly for - `unused` wins and the
    # owner_type filter is skipped, which is what already falls out of
    # applying `unused`'s NOT IN first: adding the owner_type filter here
    # would always yield zero rows, silently. Skipping it instead returns the
    # (already well-defined) unused set rather than an empty page that looks
    # like a bug.
    if owner_type is not None and not unused:
        owned = db.query(models.ImageAttachment.image_id).filter(
            models.ImageAttachment.owner_type == owner_type
        )
        if hidden.attachment_ids:
            owned = owned.filter(
                models.ImageAttachment.system_id.notin_(hidden.attachment_ids)
            )
        query = query.filter(models.Image.system_id.in_(owned))

    if duplicates:
        # Should always be empty: checksum is unique, so this exists to PROVE
        # dedup works rather than to fix anything. `query.filter(False)` is not
        # valid SQLAlchemy - it needs the sql-expression false().
        query = query.filter(false())

    total = query.count()

    # `missing` is computed per row from the filesystem, not from the
    # database, so it cannot be pushed into the SQL query above. Filtering it
    # in Python after LIMIT/OFFSET would give a short page (rows that turn out
    # present are silently dropped) and a `total` that only counts the current
    # page. The honest fix costs a full scan of the filtered set on every
    # `missing` request - this is an admin-only library of ~2000 rows, not a
    # hot path, so trading that scan for a correct page and a correct total is
    # the right side of the tradeoff.
    if missing:
        rows = query.order_by(models.Image.uploaded_at.desc()).all()
        out_all = [_to_out(db, row, admin, hidden) for row in rows]
        out_all = [row for row in out_all if row.missing]
        total = len(out_all)
        page = out_all[offset : offset + limit]
        return ImageListOut(images=page, total=total)

    rows = (
        query.order_by(models.Image.uploaded_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    out = [_to_out(db, row, admin, hidden) for row in rows]

    return ImageListOut(images=out, total=total)


@router.post(
    "/{image_id}/attach",
    status_code=201,
    response_model=AttachmentOut,
    summary="Attach an image to an owner",
)
def attach_image(
    image_id: UUID,
    payload: AttachmentIn,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_images),
):
    """
    Point an owner at this image. Idempotent per (owner, role): re-attaching
    replaces, so "change the cover" is one call and never leaves two rows.
    Who may reach which owner is `_require_reachable_owner`'s question.
    """
    if payload.owner_type not in ATTACHABLE_OWNERS:
        raise HTTPException(
            status_code=400, detail=f"Unknown owner type: {payload.owner_type}"
        )

    image = db.get(models.Image, image_id)
    if image is None:
        raise HTTPException(status_code=404, detail="Image not found.")

    _require_reachable_owner(db, admin, payload.owner_type, payload.owner_id)

    existing = (
        db.query(models.ImageAttachment)
        .filter(
            models.ImageAttachment.owner_type == payload.owner_type,
            models.ImageAttachment.owner_id == payload.owner_id,
            models.ImageAttachment.role == payload.role,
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
            owner_type=payload.owner_type,
            owner_id=payload.owner_id,
            role=payload.role,
            position=0,
        )
        db.add(attachment)

    mirror_to_owner_column(
        db, payload.owner_type, payload.owner_id, payload.role, image.storage_key
    )

    db.commit()
    db.refresh(attachment)
    return AttachmentOut.model_validate(attachment)


@router.delete(
    "/{image_id}/attach/{attachment_id}",
    status_code=204,
    summary="Detach an image",
)
def detach_image(
    image_id: UUID,
    attachment_id: UUID,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_images),
):
    """
    Unlink. An uploaded image stays in the library for reuse; a downloaded one
    goes with its last attachment (`image_library.drop_if_unused_download`).

    The owner must be visible, as for attach: a hidden one answers exactly as
    a missing attachment. An owner that no longer exists is not hidden, so
    what it left behind can still be detached.
    """
    attachment = db.get(models.ImageAttachment, attachment_id)
    if (
        attachment is None
        or attachment.image_id != image_id
        or _hidden_owners(db, admin, [(attachment.owner_type, attachment.owner_id)])
    ):
        raise HTTPException(status_code=404, detail="Attachment not found.")
    if attachment.owner_type in CONTENT_IMAGE_OWNERS:
        # A quote or meme with no text is its image: taking it off would
        # leave the record empty.
        refuse_removing_the_only_content(
            attachment.owner_type,
            db.get(_ENTITY_MODELS[attachment.owner_type], attachment.owner_id),
        )

    mirror_to_owner_column(
        db, attachment.owner_type, attachment.owner_id, attachment.role, None
    )

    image = db.get(models.Image, image_id)
    db.delete(attachment)
    dropped = image_library.drop_if_unused_download(db, image)
    db.commit()
    if dropped:
        image_library.delete_file(*dropped)
    return Response(status_code=204)


@router.delete(
    "/owners/{owner_type}/{owner_id}/{role}",
    status_code=204,
    summary="Clear an owner's image",
)
def clear_owner_image(
    owner_type: str,
    owner_id: UUID,
    role: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_images),
):
    """
    Take the owner's image away, so it has none - the Remove button on an
    entry's cover.

    Keyed on the OWNER rather than on an attachment, because an owner's image
    need not have one: a cover downloaded after the library was introduced is
    only a file and the mirror column, with no `image` row at all. All three
    places an owner's image can live are cleared:

      * the attachment, if there is one - an uploaded image stays in the
        library, a downloaded one is deleted (`image_library.drop_if_unused_download`);
      * the mirror column (`cover_image_file` and friends);
      * the file downloaded for this owner, `covers/<owner_type>/<id>.jpg`
        (or the suffixed name its column holds), unless anything else uses
        it - another record's image column, an attachment, a cast photo
        (image_usage.file_in_use).

    The file matters as much as the column. Left on disk, Set Cover Image
    Fields would stamp it straight back onto the cleared column, and it is the
    old title's picture - clearing is what you do before pointing an entry at
    a different external id, and the next Replace downloads that id's cover.

    Idempotent: clearing an owner with no image is a 204 that does nothing.
    """
    _require_reachable_owner(db, admin, owner_type, owner_id)
    if owner_type in CONTENT_IMAGE_OWNERS:
        owner = db.get(_ENTITY_MODELS[owner_type], owner_id)
        if owner is not None and not is_blank(owner.image_file):
            refuse_removing_the_only_content(owner_type, owner)

    to_delete: list[tuple[str, str]] = []
    this_owner = [(owner_type, owner_id)]
    current_key = _owner_image_key(db, owner_type, owner_id)

    attachment = (
        db.query(models.ImageAttachment)
        .filter(
            models.ImageAttachment.owner_type == owner_type,
            models.ImageAttachment.owner_id == owner_id,
            models.ImageAttachment.role == role,
            models.ImageAttachment.position == 0,
        )
        .first()
    )
    if attachment is not None:
        image = db.get(models.Image, attachment.image_id)
        db.delete(attachment)
        dropped = image_library.drop_if_unused_download(db, image, this_owner)
        if dropped:
            to_delete.append(dropped)

    mirror_to_owner_column(db, owner_type, owner_id, role, None)

    own_downloads: list[str] = []
    if role == "cover" and owner_type in image_manager.COVER_OWNERS:
        for key in image_manager.own_download_keys(owner_type, owner_id, current_key):
            if image_usage.file_in_use(db, key, this_owner):
                continue
            for stale in image_usage.stale_download_rows(db, key):
                db.delete(stale)
            own_downloads.append(key)

    db.commit()
    for keys in to_delete:
        image_library.delete_file(*keys)
    for key in own_downloads:
        image_manager.delete_cover_file(key)
    return Response(status_code=204)


@router.delete("/{image_id}", status_code=204, summary="Delete an image")
def delete_image(
    image_id: UUID,
    force: bool = Query(False),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_images),
):
    """
    Remove the image and its file. Refuses while anything still uses it, unless
    forced - deleting an attached image is a decision, not a tidy-up. A forced
    delete clears every attachment's mirror column and every cast photo naming
    it; the file itself is still kept while another record's image column
    names it without an attachment (image_usage.file_in_use).
    """
    image = db.get(models.Image, image_id)
    if image is None:
        raise HTTPException(status_code=404, detail="Image not found.")
    attachments = (
        db.query(models.ImageAttachment)
        .filter(models.ImageAttachment.image_id == image_id)
        .all()
    )
    castings = (
        db.query(models.CharacterCasting)
        .filter(models.CharacterCasting.photo_file == image.storage_key)
        .all()
    )
    # Only the uses the caller can see are counted, and an image every use
    # of which is hidden answers as missing, as the library leaves it out.
    hidden = _hidden_uses(db, admin, [image_id])
    visible_attachments = [
        a for a in attachments if a.system_id not in hidden.attachment_ids
    ]
    visible_castings = [c for c in castings if c.system_id not in hidden.casting_ids]
    if (attachments or castings) and not (visible_attachments or visible_castings):
        raise HTTPException(status_code=404, detail="Image not found.")
    if (attachments or castings) and not force:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Image is still attached to {len(visible_attachments)} owner(s) "
                f"and used as {len(visible_castings)} cast photo(s)."
            ),
        )

    # A cast photo is a plain storage key with no attachment row behind it, so
    # nothing cascades to it either.
    for casting in castings:
        casting.photo_file = None
        casting.photo_focus = None

    # A forced delete removes the attachment rows (they cascade with the
    # image below), but the legacy columns those rows were mirroring do not
    # cascade - they are plain string columns, not foreign keys. Left alone
    # they would still point at a file that no longer exists.
    for attachment in attachments:
        mirror_to_owner_column(
            db, attachment.owner_type, attachment.owner_id, attachment.role, None
        )

    storage_key, thumb_key = image.storage_key, image.thumb_key
    db.delete(image)  # attachments cascade
    keep_file = image_usage.file_in_use(db, storage_key)
    db.commit()
    if not keep_file:
        image_library.delete_file(storage_key, thumb_key)
    return Response(status_code=204)
