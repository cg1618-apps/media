"""Request and response schemas for the Alias Review page (/api/aliases)."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field


class PendingEntry(BaseModel):
    media_id: UUID
    media_type: str
    display_name: Optional[str] = None
    nav_path: Optional[str] = None


class PendingValue(BaseModel):
    """One pending value: a source's value, ignoring case, of one kind."""

    source: str
    kind: str
    value: str
    entry_count: int
    last_seen_at: Optional[datetime] = None
    media_types: list[str]
    blocked_types: list[str] = []
    entries: list[PendingEntry]


class PendingCount(BaseModel):
    count: int


class MapRequest(BaseModel):
    source: str
    kind: str
    value: str
    option_ids: list[UUID] = Field(default_factory=list)
    # Empty: the alias covers every type.
    media_types: list[str] = Field(default_factory=list)
    preview: bool = False


class NewOptionRequest(BaseModel):
    source: str
    kind: str
    value: str
    category: str
    option_value: str
    media_types: list[str] = Field(default_factory=list)
    preview: bool = False


class BlockRequest(BaseModel):
    source: str
    value: str
    media_types: list[str]
    preview: bool = False


class UnblockRequest(BaseModel):
    source: str
    value: str
    media_types: list[str]


class ReviewOption(BaseModel):
    option_id: Optional[UUID] = None
    category: str
    value: str


class ScopeAddition(BaseModel):
    option_id: UUID
    category: str
    value: str
    media_types: list[str]


class AliasChange(BaseModel):
    alias_id: int
    category: str
    option_value: str
    from_types: list[str]
    to_types: list[str]
    deleted: bool


class ReviewResult(BaseModel):
    """What an action changes - or, with `preview`, would change."""

    source: str
    value: str
    kind: Optional[str] = None
    media_types: list[str] = []
    options: list[ReviewOption] = []
    new_option_scopes: list[str] = []
    scope_additions: list[ScopeAddition] = []
    alias_changes: list[AliasChange] = []
    entries: int = 0
    tags_added: int = 0
    tags_removed: int = 0


class BlockedAlias(BaseModel):
    id: int
    source: str
    value: str
    media_types: list[str]


class UnblockResult(BaseModel):
    source: str
    value: str
    media_types: list[str]
