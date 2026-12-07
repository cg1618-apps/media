"""Publisher request/response schemas.

Mirrors StudioBase in app/schemas/staff.py minus the two MAL columns: MAL
has no record of a games publisher or a Taiwanese distributor, so there is
nothing to autofill from and nothing to link to.
"""

from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from app.schemas.image_focus import ImageFocus
from app.schemas.release_date_field import release_date_validator
from app.utils.content_rating import check_optional_content_rating
from app.utils.credit_roles import legal_scopes


class PublisherBase(BaseModel):
    name_en: Optional[str] = None
    name_cn: Optional[str] = None
    name_jp: Optional[str] = None
    name_alt: Optional[str] = None
    display_name_field: Optional[str] = None
    logo_file: Optional[str] = None
    logo_focus: ImageFocus = None
    founded_date: Optional[str] = None
    defunct_date: Optional[str] = None
    country: Optional[str] = None
    website_url: Optional[str] = None
    # The IGDB company page; igdb_id is derived from an API URL on every write.
    igdb_id: Optional[int] = None
    igdb_link: Optional[str] = None
    # Which media types this publisher is offered on. A bare list, not the
    # {role, scope} pairs PersonRoleIn carries: a publisher holds exactly one
    # role, so there is no second axis to name.
    scopes: list[str] = []
    # The record's content rating (app/utils/content_rating.py). Optional on a
    # write: a form that does not send it leaves the stored rating as it is,
    # and a create without it is `normal`.
    content_rating: Optional[str] = None

    @field_validator("content_rating")
    @classmethod
    def _known_content_rating(cls, v):
        return check_optional_content_rating(v)

    @field_validator("scopes", mode="before")
    @classmethod
    def _scope_rows_to_values(cls, v):
        """
        Accept PublisherScope ORM rows as well as plain strings.

        For the reason PersonRoleIn carries from_attributes: /api/search hands
        the ORM publisher to the response model rather than building it field
        by field the way routers/publisher.py does, and a bare list[str] would
        reject the rows it finds on `Publisher.scopes`.
        """
        if isinstance(v, (list, tuple)):
            return [getattr(s, "scope", s) for s in v]
        return v

    @model_validator(mode="after")
    def at_least_one_name(self):
        """
        Mirrors ck_publisher_has_a_name, so a nameless publisher is a 422 from
        the API rather than a 500 surfacing the database's IntegrityError.
        """
        if not any((self.name_en, self.name_cn, self.name_jp, self.name_alt)):
            raise ValueError("A publisher needs at least one name.")
        if self.display_name_field not in (None, "en", "cn", "jp", "alt"):
            raise ValueError("display_name_field must be en, cn, jp or alt.")
        legal = legal_scopes("publisher")
        for scope in self.scopes:
            if scope not in legal:
                raise ValueError(
                    f"{scope} is not a media type a publisher may be offered on."
                )
        return self


class PublisherCreate(PublisherBase):
    # On the write schemas only, so a stored value off the calendar still reads.
    _validate_dates = release_date_validator("founded_date", "defunct_date")


class PublisherUpdate(PublisherBase):
    # On the write schemas only, so a stored value off the calendar still reads.
    _validate_dates = release_date_validator("founded_date", "defunct_date")


class PublisherResponse(PublisherBase):
    system_id: UUID
    # normal | borderline | unrestricted (app/utils/content_rating.py).
    content_rating: str = "normal"
    # The VIEWER'S own rating, from user_rating (services.domain.user_rating
    # .attach_ratings); null for a guest. Not on the Base: a catalogue write
    # does not carry it - PUT /api/me/ratings/... does.
    my_rating: Optional[str] = None
    # The id the SPA puts in the URL. Never gated: a viewer allowed to see the
    # entry must be able to link to it.
    public_id: int
    display_name: str = ""
    credit_count: int = 0
    # The picture to show: logo_file, else a visible credited entry's cover.
    # Same semantics as StudioResponse's.
    display_logo_file: Optional[str] = None
    display_logo_focus: Optional[str] = None
    # Hyphenated media types of the visible entries this publisher is
    # credited on, sorted and distinct; restricted is True when one is a
    # gated type. Same semantics as StudioResponse's.
    media_types: List[str] = []
    restricted: bool = False
    # Whether this publisher relates to at least one company the viewer may
    # see (COMPANY_RELATIONS.related_counts). Same semantics as
    # StudioResponse's.
    has_relations: bool = False

    model_config = ConfigDict(from_attributes=True)


class PublisherAutofillResponse(PublisherResponse):
    """POST /api/publisher/{id}/autofill: the publisher as GET answers it,
    plus what IGDB said when it failed ("IGDB: fetch failed (no such
    record)"); empty when the fetch went through."""

    autofill_warnings: List[str] = []
