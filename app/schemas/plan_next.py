"""Pydantic schemas for /api/plan-next."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PlanNextBase(BaseModel):
    # Hyphenated MEDIA_TABLES key. Validated against plan_next_kinds in the
    # router rather than as an Enum here, so a value added in a newer version
    # survives a round trip through an older one.
    media_type: str
    scope: str
    target_id: UUID
    remark: Optional[str] = None
    # Defaults to "next" so every caller written before rewatch existed keeps
    # working without passing the field.
    kind: str = "next"
    # One of PLATFORM_GROUPS, on a game's "next" row only; null is ungrouped.
    platform_group: Optional[str] = None


class PlanNextCreate(PlanNextBase):
    pass


class PlanNextUpdate(BaseModel):
    """What a planned row may change after it is made: its platform group.
    Null moves it back to ungrouped."""

    platform_group: Optional[str] = None


class PlanNextRead(PlanNextBase):
    model_config = ConfigDict(from_attributes=True)

    system_id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    # Resolved at read time from OWNER_TABLES. A deleted target reads as
    # missing rather than vanishing, so the admin page can show and fix it.
    missing: bool = True
    display_name: Optional[str] = None
    # The target's name in the sort order, which the page sorts by.
    sort_name: Optional[str] = None
    label: Optional[str] = None
    is_tier: bool = False
    cover_image_file: Optional[str] = None
    cover_image_focus: Optional[str] = None
    nav_path: Optional[str] = None
    # The caller's own expectation of a franchise or series target, from
    # user_rating; null for an entry, or when the caller has set none.
    # Resolved here rather than fetched by the browser, because the Plan page
    # sorts by it.
    expectation: Optional[str] = None
