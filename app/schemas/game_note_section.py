"""Game note section request/response schemas."""

from typing import List, Optional
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class GameNoteSectionField(BaseModel):
    """
    One field as the editor sends it. `key` is null on a new field; the
    server mints it. Values are checked by checked_fields, so a bad one
    answers with a one-line `detail`.
    """

    model_config = ConfigDict(extra="forbid")

    key: Optional[str] = None
    label: Optional[str] = None
    type: str = "text"
    options: List[str] = []
    # Each viewer's own value rather than the row's.
    personal: bool = False
    # The field the section's rows are grouped by; one at most.
    group: bool = False
    # Hidden, its values kept.
    removed: bool = False


class GameNoteSectionCreate(BaseModel):
    game_id: UUID
    title: Optional[str] = None
    fields: List[GameNoteSectionField] = []


class GameNoteSectionUpdate(BaseModel):
    """Partial. `fields`, when sent, is the whole list in its new order."""

    title: Optional[str] = None
    fields: Optional[List[GameNoteSectionField]] = None


class GameNoteSectionReorder(BaseModel):
    game_id: UUID
    ordered_ids: List[UUID]


class GameNoteSectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(validation_alias=AliasChoices("system_id", "id"))
    game_id: UUID
    title: str
    fields: List[GameNoteSectionField]
    sort_index: int
    # How many rows a delete would take.
    row_count: int = 0
