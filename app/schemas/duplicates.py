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
