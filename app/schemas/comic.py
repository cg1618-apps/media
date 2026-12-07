"""Comic request/response schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, computed_field

from app.schemas.completed_at_field import CompletedAt
from app.schemas.counts import NonNegativeCounts
from app.schemas.image_focus import ImageFocus
from app.schemas.link_fields import ComicLinkFields
from app.schemas.release_date_field import release_date_validator
from app.schemas.sources import SourceWriteFields
from app.utils.name_order import display_order_for, first_name


class ComicBase(BaseModel):
    franchise_id: Optional[UUID] = None
    series_id: Optional[UUID] = None

    comic_name_en: Optional[str] = None
    comic_name_cn: Optional[str] = None
    comic_name_alt: Optional[str] = None
    volume_label: Optional[str] = None

    comic_type: Optional[str] = None

    release_date: Optional[str] = None
    end_date: Optional[str] = None

    issue_total: Optional[float] = None
    issue_fin: Optional[float] = 0
    serialization_status: Optional[str] = None
    reading_status: str = "Might Read"
    read_order: Optional[float] = None

    my_rating: Optional[str] = None
    # Pinned to the viewer's dashboard (user_media_list.is_pinged).
    is_pinged: bool = False

    comicvine_id: Optional[int] = None
    comicvine_link: Optional[str] = None

    read_next: Optional[bool] = None
    to_reread: Optional[bool] = None
    cover_image_file: Optional[str] = None
    cover_image_focus: ImageFocus = None
    completed_at: CompletedAt = None

    _validate_release_dates = release_date_validator("release_date", "end_date")


class ComicCreate(NonNegativeCounts, ComicBase, SourceWriteFields):
    pass


class ComicUpdate(NonNegativeCounts, ComicBase, SourceWriteFields):
    pass


class ComicResponse(ComicBase, ComicLinkFields):
    # Redeclared from the base as Optional: a logged-out visitor has no
    # list, so attach_list_fields sets nothing and this arrives absent.
    # Only the READ side moves - Create/Update/SheetSync keep the base's
    # default, because a write that omits a status still means the
    # default rather than 'nobody'.
    reading_status: Optional[str] = None
    system_id: UUID
    # The id the SPA puts in the URL. Never gated: a viewer allowed to see the
    # entry must be able to link to it.
    public_id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    @computed_field
    @property
    def display_name(self) -> str:
        # The first filled name in the display order (app/utils/name_order.py).
        return first_name(
            self,
            ("comic_name_en", "comic_name_cn", "comic_name_alt"),
            display_order_for("comic"),
        )


class ComicSheetSync(ComicCreate):
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
