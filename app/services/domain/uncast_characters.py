"""
Characters cast on nothing, found and removed in bulk - the System page's
Remove Uncast Characters.

Import Cast from MAL mints a character for every name on a MAL cast list, and
most of them are not worth keeping. The cast editor unlinks them one entry at
a time, which leaves them as characters with zero castings; this is the sweep
that removes what is left.

Only the CHARACTER is the unit. An identity is never swept on its own - an
identity with no casting of its own still belongs to a character that may be
cast elsewhere - but a removed character's identities go with it, because the
database cascades them (CharacterIdentity.character_id ondelete="CASCADE").

Removing a character also releases every image it and its identities own
(image_release.release_owner_images): each attachment is deleted, an uploaded
image stays in the library, a downloaded one goes with its file, and the file
downloaded for the owner goes - each file only while nothing else uses it.

Each removed character is recorded in Data History. Its identities go with
it, and are not recorded one by one.
"""

from uuid import UUID

from sqlalchemy import exists
from sqlalchemy.orm import Session

from app import models
from app.services.domain.image_release import release_owner_images
from app.utils.data_control_utils import log_deleted_record

CHARACTER_OWNER = "character"
IDENTITY_OWNER = "character-identity"


def _uncast_query(db: Session):
    has_casting = exists().where(
        models.CharacterCasting.character_id == models.Character.system_id
    )
    return db.query(models.Character).filter(~has_casting)


def find_uncast_characters(db: Session) -> dict:
    """
    Every character with no casting at all, sorted by display name.

    Read-only. `identity_count` is how many identities would go with each,
    and `has_photo` whether it holds a portrait of its own - the two things
    worth knowing before unticking one to keep.
    """
    characters = _uncast_query(db).all()
    characters.sort(key=lambda c: c.display_name.casefold())
    rows = [
        {
            "system_id": str(c.system_id),
            "public_id": c.public_id,
            "name": c.display_name,
            "identity_count": len(c.identities),
            "has_photo": c.photo_file is not None,
        }
        for c in characters
    ]
    return {"status": "success", "characters": rows, "count": len(rows)}


def remove_uncast_characters(db: Session, system_ids: list[UUID]) -> dict:
    """
    Delete the named characters that are STILL uncast, with their identities
    and images.

    The list is what the admin ticked; whether each one still qualifies is
    re-derived here. A character cast since the list was drawn is skipped and
    counted, not deleted - the admin agreed to remove characters with no
    casting history, and that one has some now.
    """
    wanted = set(system_ids)
    characters = (
        _uncast_query(db).filter(models.Character.system_id.in_(wanted)).all()
        if wanted
        else []
    )

    owners = []
    for character in characters:
        owners.append((CHARACTER_OWNER, character.system_id, character.photo_file))
        owners.extend(
            (IDENTITY_OWNER, identity.system_id, identity.photo_file)
            for identity in character.identities
        )

    released = release_owner_images(db, owners, keep_uploads=True)
    for character in characters:
        log_deleted_record(db, character, "Character")
        db.delete(character)
    db.commit()
    released.delete()

    removed = len(characters)
    skipped = len(wanted) - removed
    message = f"Removed {removed} uncast character{'s' if removed != 1 else ''}."
    if skipped:
        message += f" Skipped {skipped} no longer uncast or already gone."
    return {
        "status": "success",
        "message": message,
        "removed_count": removed,
        "skipped_count": skipped,
    }
