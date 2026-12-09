"""Pydantic schemas for the Add / Modify duplicate warning,
POST /api/<type>/name-matches."""

from typing import Optional
from uuid import UUID

from pydantic import BaseModel


class NameMatchRequest(BaseModel):
    # The form's name columns, {column: value}. Columns that are not one of
    # the type's name columns are ignored.
    names: dict[str, Optional[str]]
    # The media entry being modified, left out of the matches. None on Add.
    exclude_id: Optional[UUID] = None


class NameMatch(BaseModel):
    system_id: UUID
    public_id: int
    name: str
    franchise: Optional[str] = None  # the franchise's display name
    season: Optional[str] = None  # season_part, on the types that have one


class GroupNameMatch(NameMatch):
    """A collection, franchise or series sharing a name - POST
    /api/<group>/name-matches. A franchise carries its types, a series its
    franchise's id, so a page can keep only those of one family or one
    franchise."""

    franchise_id: Optional[UUID] = None
    franchise_type: Optional[str] = None


class EntityNameMatch(BaseModel):
    """A studio, publisher or person the Add form's first name already
    belongs to - POST /api/<kind>/name-matches - for the page to link to."""

    system_id: UUID
    public_id: int
    name: str
