"""
A media entry's cast as its save writes it (P2, D5): the characters,
identities and seiyuu the cast editor only marked new are created here,
inside the save, and then the whole cast is replaced.

Nothing in a cast is created before the save - not a character typed into
the box ("Create new character named X"), not one a MAL import did not find,
not an identity or a seiyuu typed in. Each row carries what creating it
needs, and this turns those rows into ids. Nothing commits: a refused save
creates none of them.
"""

from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.schemas.record_save import CastRowIn, NewCastCharacter, NewCastPerson
from app.services.domain import casting as casting_service
from app.services.domain.character_display_names import prefer_cn_display_name
from app.services.domain.credits import find_person, resolve_person
from app.services.domain.derivation import apply_extract_mal_id_character
from app.services.domain.entity_remarks import add_remark
from app.services.domain.fixed_choices import RECORD_CHOICES, check_changed_or_422
from app.services.domain.person_roles import grant_role
from app.services.integrations.image_manager import cover_key, download_cover_image
from app.services.rbac.shared_visibility import own_hiding

IDENTITY_NAME_FIELDS = ("name_en", "name_cn", "name_jp", "name_alt", "display_name_field")


class CastSave:
    """One save's new cast records, so rows naming the same new character,
    and voices naming the same new seiyuu, share one created record."""

    def __init__(self, db: Session, media_type: str):
        self.db = db
        self.media_type = media_type
        self.characters: dict[str, models.Character] = {}
        self.people: dict[str, models.Person] = {}
        # (url, character id) for the MAL portraits, fetched after the commit.
        self.portraits: list[tuple[str, str]] = []

    def character(self, new: NewCastCharacter) -> models.Character:
        key = new.key or str(id(new))
        if key in self.characters:
            return self.characters[key]
        data = new.model_dump(exclude={"key", "remark", "photo_url"})
        check_changed_or_422(RECORD_CHOICES["character"], data)
        character = models.Character(**data)
        self.db.add(character)
        self.db.flush()
        apply_extract_mal_id_character(character)
        prefer_cn_display_name(character)
        if new.photo_url:
            character.photo_file = cover_key("character", str(character.system_id))
            self.portraits.append((new.photo_url, str(character.system_id)))
        if new.remark:
            add_remark(self.db, "character", character.system_id, new.remark)
        self.characters[key] = character
        return character

    def identity(self, character_id, new) -> models.CharacterIdentity:
        character = self.db.get(models.Character, character_id)
        if character is None:
            raise HTTPException(status_code=422, detail="Character not found.")
        source = character if new.same_as_character else new
        data = {field: getattr(source, field, None) for field in IDENTITY_NAME_FIELDS}
        last = (
            self.db.query(func.max(models.CharacterIdentity.position))
            .filter(models.CharacterIdentity.character_id == character.system_id)
            .scalar()
        )
        identity = models.CharacterIdentity(
            character_id=character.system_id,
            position=0 if last is None else last + 1,
            **data,
        )
        prefer_cn_display_name(identity)
        self.db.add(identity)
        self.db.flush()
        return identity

    def seiyuu(self, new: NewCastPerson) -> models.Person:
        """Found by MAL id, then by name (several → the 422 every typed name
        gets), or created; holding the seiyuu role on this media type."""
        key = f"mal:{new.mal_id}" if new.mal_id else f"name:{new.name.casefold()}"
        if key in self.people:
            return self.people[key]
        person = None
        if new.mal_id:
            person = (
                self.db.query(models.Person)
                .filter(models.Person.mal_id == new.mal_id)
                .first()
            )
        if person is None:
            person = find_person(self.db, new.name)
        if person is None:
            person = resolve_person(
                self.db, new.name, role="seiyuu", scope=self.media_type
            )
        else:
            grant_role(self.db, person, "seiyuu", self.media_type)
        if new.mal_id and not person.mal_id:
            person.mal_id = new.mal_id
            person.mal_link = person.mal_link or new.mal_link
        self.db.flush()
        self.people[key] = person
        return person

    def row(self, row: CastRowIn) -> dict:
        """The row as replace_casting takes it: every record named by id."""
        out = row.model_dump(exclude={"new_character", "new_identity", "voices"})
        if row.new_character is not None:
            out["character_id"] = self.character(row.new_character).system_id
        if row.new_identity is not None:
            out["identity_id"] = self.identity(out["character_id"], row.new_identity).system_id
        out["voices"] = [
            {
                "person_id": (
                    voice.person_id
                    if voice.person_id is not None
                    else self.seiyuu(voice.new_person).system_id
                ),
                "remark": voice.remark,
            }
            for voice in row.voices
        ]
        return {k: v for k, v in out.items() if v is not None}


def save_cast(
    db: Session, viewer, media_type: str, entry_id, rows: Optional[list[CastRowIn]]
) -> list[tuple[str, str]]:
    """
    Create what the cast marks new, then replace the entry's whole cast.
    Answers the MAL portraits to fetch once the save has committed
    (download_new_portraits). None - the save carried no cast - writes
    nothing.
    """
    if rows is None:
        return []
    if media_type not in casting_service.CASTING_MEDIA_TYPES:
        raise HTTPException(
            status_code=422, detail=f"A {media_type} media entry has no cast."
        )
    save = CastSave(db, media_type)
    resolved = [save.row(row) for row in rows]
    try:
        casting_service.replace_casting(
            db, media_type, entry_id, resolved, own_hiding(db, viewer)
        )
    except casting_service.CastingValidationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return save.portraits


def download_new_portraits(portraits: list[tuple[str, str]]) -> None:
    """The MAL portraits of the characters a cast save created, fetched after
    the response: straight to each character's own key."""
    for url, system_id in portraits:
        download_cover_image(url, "character", system_id)
