"""
What a record's save carries beside its own columns (D5: every Add and
Modify save is one request and one commit).

- A media entry's save: its credits and tags, its cast, its content labels,
  the cover picked before it existed, its 待補充 mark (EntrySaveExtras).
- A collection's, franchise's or series' save: the editor's rating and
  expectation, its content labels, its 待補充 mark (GroupSaveExtras).
- A studio's, publisher's, person's or character's save: the editor's rating
  and the logo or photo picked before it existed (EntitySaveExtras).

Each key is optional, and a key left out writes nothing - so a client that
sends only the record's columns saves only those.
"""

from typing import Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.schemas.image_focus import ImageFocus
from app.schemas.peer_relation import PeerRelationItem
from app.utils.constants import FRANCHISE_EXPECTATIONS
from app.utils.entity_vocab import check_my_rating


def _blank_to_none(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    value = str(value).strip()
    return value or None


class RatingWrite(BaseModel):
    """{my_rating?, expectation?}. A key not sent is left as it is."""

    model_config = ConfigDict(extra="forbid")

    my_rating: Optional[str] = None
    expectation: Optional[str] = None

    @field_validator("my_rating")
    @classmethod
    def _known_rating(cls, v):
        return check_my_rating(v)

    @field_validator("expectation")
    @classmethod
    def _known_expectation(cls, v):
        v = _blank_to_none(v)
        if v is not None and v not in FRANCHISE_EXPECTATIONS:
            raise ValueError(
                f"'{v}' is not an expectation. Expected one of: "
                + ", ".join(FRANCHISE_EXPECTATIONS)
            )
        return v


class NeedsWorkSave(BaseModel):
    """The 待補充 mark as the form holds it: flagged with an optional note,
    or not flagged (a Modify save clears a stored mark)."""

    flagged: bool = True
    note: Optional[str] = None

    @field_validator("note", mode="before")
    @classmethod
    def _blank_note_is_none(cls, v):
        return _blank_to_none(v)


# ---------------------------------------------------------------------------
# Cast rows. A row names its character, identity and seiyuu by id - or, for
# one typed or imported and not created yet, carries what creating it needs
# (P2: nothing in the cast is created before the save).
# ---------------------------------------------------------------------------


class _CastNames(BaseModel):
    name_en: Optional[str] = None
    name_cn: Optional[str] = None
    name_jp: Optional[str] = None
    name_alt: Optional[str] = None
    display_name_field: Optional[str] = None

    @field_validator("name_en", "name_cn", "name_jp", "name_alt",
                     "display_name_field", mode="before")
    @classmethod
    def _trim(cls, v):
        return _blank_to_none(v)

    def has_a_name(self) -> bool:
        return any((self.name_en, self.name_cn, self.name_jp, self.name_alt))


class NewCastCharacter(_CastNames):
    """A character the save creates: Quick create sends what the row holds
    (a typed name as CN, MAL's names and id); Fill in details sends the
    form's names, gender and remark. Rows sharing a `key` - a new character
    and its identity rows - share the one character created."""

    key: Optional[str] = None
    gender: Optional[str] = None
    remark: Optional[str] = None
    mal_id: Optional[int] = None
    mal_link: Optional[str] = None
    # A MAL portrait, downloaded once the save has committed.
    photo_url: Optional[str] = None

    @field_validator("gender", "remark", mode="before")
    @classmethod
    def _trim_more(cls, v):
        return _blank_to_none(v)

    @model_validator(mode="after")
    def _named(self):
        if not self.has_a_name():
            raise ValueError("A new character needs at least one name.")
        return self


class NewCastIdentity(_CastNames):
    """An identity the save creates under the row's character: the typed
    name, or - `same_as_character` - every name the character has."""

    same_as_character: bool = False

    @model_validator(mode="after")
    def _named(self):
        if not self.same_as_character and not self.has_a_name():
            raise ValueError("A new identity needs a name.")
        return self


class NewCastPerson(BaseModel):
    """A seiyuu the save finds by MAL id, then by name, or creates."""

    name: str
    mal_id: Optional[int] = None
    mal_link: Optional[str] = None

    @field_validator("name", mode="before")
    @classmethod
    def _trim(cls, v):
        v = _blank_to_none(v)
        if v is None:
            raise ValueError("A new seiyuu needs a name.")
        return v


class CastVoiceIn(BaseModel):
    person_id: Optional[UUID] = None
    new_person: Optional[NewCastPerson] = None
    # What tells this voice apart from the casting's others - "child", "ep 13-".
    remark: Optional[str] = None

    @model_validator(mode="after")
    def _one_person(self):
        if (self.person_id is None) == (self.new_person is None):
            raise ValueError("A voice names a person or a new person, not both.")
        return self


class CastRowIn(BaseModel):
    character_id: Optional[UUID] = None
    new_character: Optional[NewCastCharacter] = None
    # NULL is the character's main identity; otherwise one of ITS identities
    # (casting_service._validate_rows checks which).
    identity_id: Optional[UUID] = None
    new_identity: Optional[NewCastIdentity] = None
    # In display order. Empty on a type nobody voices (casting.VOICED_MEDIA_TYPES).
    voices: List[CastVoiceIn] = []
    # Optional: NULL means no role recorded. One of CHARACTER_ROLES otherwise,
    # checked by casting_service._validate_row.
    role: Optional[str] = None
    position: Optional[int] = None
    photo_file: Optional[str] = None
    photo_focus: ImageFocus = None
    # The name the character goes by in this entry; blank is none.
    credited_name: Optional[str] = None
    remark: Optional[str] = None

    @field_validator("credited_name", mode="before")
    @classmethod
    def _trim_credited_name(cls, v):
        """Trimmed; blank or whitespace is no credited name, as NULL is."""
        if isinstance(v, str):
            return v.strip() or None
        return v

    @field_validator("role", mode="before")
    @classmethod
    def _blank_role_is_none(cls, v):
        """
        A select's empty option arrives as "" - and "" is neither None nor
        a CHARACTER_ROLES value, so without this one blank role refused the
        whole cast. Blank or whitespace means no role, as NULL does.
        """
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @model_validator(mode="after")
    def _one_character(self):
        if (self.character_id is None) == (self.new_character is None):
            raise ValueError(
                "A cast row names a character or a new character, not both."
            )
        if self.new_identity is not None and self.identity_id is not None:
            raise ValueError("A cast row names an identity or a new identity, not both.")
        return self


# ---------------------------------------------------------------------------
# The extras each kind of save carries.
# ---------------------------------------------------------------------------


class EntrySaveExtras(BaseModel):
    """A media entry's Add / Modify save, beside its columns."""

    # {role: [names]} and {field: [values]}: the roles and fields named are
    # replaced whole, the rest left alone.
    credits: Optional[Dict[str, List[str]]] = None
    tags: Optional[Dict[str, List[str]]] = None
    # The whole cast, in order. Left out, the cast is untouched.
    cast: Optional[List[CastRowIn]] = None
    # The whole label set, written last. Left out, the labels are untouched.
    content_labels: Optional[List[str]] = None
    # An image picked from the library before the media entry existed.
    cover_image_id: Optional[UUID] = None
    needs_work: Optional[NeedsWorkSave] = None


class GroupSaveExtras(BaseModel):
    """A collection's, franchise's or series' Add / Modify save."""

    rating: Optional[RatingWrite] = None
    content_labels: Optional[List[str]] = None
    needs_work: Optional[NeedsWorkSave] = None
    # A franchise's or series' whole related list as its Related box holds
    # it (peer_relation); left out, the relations stay as they are.
    related: Optional[List[PeerRelationItem]] = None


class EntitySaveExtras(BaseModel):
    """A studio's, publisher's, person's or character's Add / Modify save."""

    rating: Optional[RatingWrite] = None
    # A logo or photo picked from the library before the record existed.
    image_id: Optional[UUID] = None
    # A studio's or publisher's whole related list (peer_relation); left
    # out, the relations stay as they are.
    related: Optional[List[PeerRelationItem]] = None


def take_extras(model: BaseModel, extras_cls, **dump_kwargs):
    """(the record's own columns as a dict, the extras as `extras_cls`) of a
    validated save body. The extras keep their models - a rating keeps which
    keys were sent."""
    keys = set(extras_cls.model_fields)
    data = model.model_dump(exclude=keys, **dump_kwargs)
    extras = extras_cls(**{k: getattr(model, k, None) for k in keys})
    return data, extras
