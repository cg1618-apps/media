"""Character request/response schemas."""

from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.schemas.image_focus import ImageFocus
from app.utils.character_roles import check_character_role
from app.utils.entity_vocab import check_gender

# MergeRequest is not redefined here - schemas.MergeRequest (app/schemas/staff.py)
# is the one shape {"source_id": UUID} and the character router reuses it.


class CharacterBase(BaseModel):
    name_en: Optional[str] = None
    name_cn: Optional[str] = None
    name_jp: Optional[str] = None
    name_alt: Optional[str] = None
    display_name_field: Optional[str] = None
    gender: Optional[str] = None
    photo_file: Optional[str] = None
    photo_focus: ImageFocus = None
    # The entry whose picture stands in when photo_file is NULL; see
    # app/services/domain/entity_photos.py. A write must name an entry this
    # character is cast on (the router checks; 422 otherwise).
    photo_fallback_entry_id: Optional[UUID] = None
    # What the character is to their story overall - CHARACTER_ROLES or None.
    # When None, a cast save or Calculate fills it from the castings' roles.
    role: Optional[str] = None
    # Where the character is first named, first shown and first met by the
    # main character - free text, see app/models/character.py.
    first_mention: Optional[str] = None
    first_appearance: Optional[str] = None
    first_encounter: Optional[str] = None
    # MAL's character record; mal_id is derived from mal_link on every write.
    mal_id: Optional[int] = None
    mal_link: Optional[str] = None
    # The AniList character page, stored as given - nothing is derived from it.
    anilist_link: Optional[str] = None

    @model_validator(mode="after")
    def _display_field_is_known(self):
        if self.display_name_field not in (None, "en", "cn", "jp", "alt"):
            raise ValueError("display_name_field must be en, cn, jp or alt.")
        return self


class CharacterWrite(CharacterBase):
    """
    What Create and Update share: gender and role are closed
    vocabularies (app/utils/entity_vocab.py, app/utils/character_roles.py),
    "" meaning NULL.

    Not on CharacterBase, which CharacterResponse also extends: a response
    reports what is stored and has no business refusing it.

    appearance and trait are the character's tag lists
    (credit_roles.CHARACTER_TAG_FIELDS). None leaves a list as it is; a list
    replaces it whole. Values are stripped, blanks dropped and duplicates
    folded by the service, and a value with no system_option yet creates one.
    """

    appearance: Optional[List[str]] = None
    trait: Optional[List[str]] = None

    @field_validator("gender")
    @classmethod
    def _known_gender(cls, v):
        return check_gender(v)

    @field_validator("role")
    @classmethod
    def _known_role(cls, v):
        return check_character_role(v)


def _has_a_name(payload: CharacterBase) -> bool:
    return any(
        (payload.name_en, payload.name_cn, payload.name_jp, payload.name_alt)
    )


class CharacterCreate(CharacterWrite):
    """
    A character to create.

    Deliberately NO unslotted `name` field and NO `roles`, unlike PersonCreate:
    a character holds no roles, and there is no find-or-create path (see
    Decision G on the router) that would need name_slot_for to place an
    unslotted name into one of the four columns.
    """

    @model_validator(mode="after")
    def _at_least_one_name(self):
        """
        Mirrors ck_character_has_a_name, so a nameless character is a 422 from
        the API rather than a 500 surfacing the database's IntegrityError.
        """
        if not _has_a_name(self):
            raise ValueError("A character needs at least one name.")
        return self


class CharacterUpdate(CharacterWrite):
    @model_validator(mode="after")
    def _at_least_one_name(self):
        """Mirrors ck_character_has_a_name; see CharacterCreate."""
        if not _has_a_name(self):
            raise ValueError("A character needs at least one name.")
        return self


class IdentityBase(BaseModel):
    name_en: Optional[str] = None
    name_cn: Optional[str] = None
    name_jp: Optional[str] = None
    name_alt: Optional[str] = None
    display_name_field: Optional[str] = None
    # None is "the same as the character's" - resolved into display_gender
    # on read, never copied.
    gender: Optional[str] = None
    # The identity's own firsts; never the character's.
    first_mention: Optional[str] = None
    first_appearance: Optional[str] = None
    first_encounter: Optional[str] = None
    photo_file: Optional[str] = None
    photo_focus: ImageFocus = None

    @model_validator(mode="after")
    def _display_field_is_known(self):
        if self.display_name_field not in (None, "en", "cn", "jp", "alt"):
            raise ValueError("display_name_field must be en, cn, jp or alt.")
        return self


class IdentityWrite(IdentityBase):
    @field_validator("gender")
    @classmethod
    def _known_gender(cls, v):
        return check_gender(v)

    @model_validator(mode="after")
    def _at_least_one_name(self):
        """Mirrors ck_character_identity_has_a_name."""
        if not _has_a_name(self):
            raise ValueError("An identity needs at least one name.")
        return self


class IdentityCreate(IdentityWrite):
    # Required: an identity never exists without its character. Fixed once
    # created - IdentityUpdate has no character_id.
    character_id: UUID


class IdentityUpdate(IdentityWrite):
    position: Optional[int] = None


class IdentityResponse(IdentityBase):
    system_id: UUID
    # The id the identity page's URL carries, as CharacterResponse.public_id.
    public_id: int
    character_id: UUID
    display_name: str = ""
    display_gender: Optional[str] = None
    # The identity's own photo, else the character's displayed one.
    display_photo_file: Optional[str] = None
    display_photo_focus: Optional[str] = None
    position: int = 0


class IdentityDetailResponse(IdentityResponse):
    """The identity page: the identity, and the character it belongs to -
    enough to name and link it. Public, so no casting_count."""

    character_public_id: int
    character_display_name: str = ""
    # The VIEWER'S own rating of this identity, as CharacterResponse's.
    my_rating: Optional[str] = None


class IdentityAdminResponse(IdentityResponse):
    """What the admin tabs read: which character it belongs to, and the cast
    rows a delete would fold - the count DELETE checks its ?castings= against."""

    character_display_name: str = ""
    character_public_id: int
    casting_count: int = 0
    # The VIEWER'S own rating of this identity, as CharacterResponse's; the
    # Modify form reads it and writes it through PUT /api/me/ratings.
    my_rating: Optional[str] = None


class CharacterResponse(CharacterBase):
    system_id: UUID
    # The VIEWER'S own rating, from user_rating (services.domain.user_rating
    # .attach_ratings); null for a guest. Not on the Base: a catalogue write
    # does not carry it - PUT /api/me/ratings/... does.
    my_rating: Optional[str] = None
    # The id the SPA puts in the URL. Never gated: a viewer allowed to see the
    # entry must be able to link to it.
    public_id: int
    display_name: str = ""
    # Castings, not credits: this counts CharacterCasting rows, filtered
    # through the same visibility check the entries list uses, so the number
    # on the card and the list on the page can never disagree.
    casting_count: int = 0
    # Resolved per viewer by app/services/domain/entity_photos.py: the storage
    # key to show (photo_file, else a visible entry's picture), or None.
    display_photo_file: Optional[str] = None
    # The focal point stored beside whichever source display_photo_file came
    # from, or None (centred).
    display_photo_focus: Optional[str] = None
    # Hyphenated media types of the visible entries this character is cast
    # on, sorted and distinct; restricted is True when one is a gated type.
    media_types: List[str] = []
    restricted: bool = False
    # The tag lists, in stored order; empty when the character has none.
    appearance: List[str] = []
    trait: List[str] = []
    # The character's other identities, in position order. The character
    # itself is the main identity and is not repeated here.
    identities: List[IdentityResponse] = []

    model_config = ConfigDict(from_attributes=True)


class CharacterAutofillResponse(CharacterResponse):
    """POST /api/character/{id}/autofill: the character as GET answers it, plus
    what each source that failed or warned said ("MAL: fetch failed (no such
    record)"); empty when every fetch went through."""

    autofill_warnings: List[str] = []
