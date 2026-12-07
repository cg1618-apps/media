"""Cartoon request/response schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, computed_field

from app.schemas.completed_at_field import CompletedAt
from app.schemas.counts import NonNegativeCounts
from app.schemas.external_ratings import ExternalRatingLimits
from app.schemas.image_focus import ImageFocus
from app.schemas.link_fields import CartoonLinkFields
from app.schemas.release_date_field import release_date_validator
from app.schemas.sources import SourceWriteFields
from app.utils.name_order import display_order_for, first_name


class CartoonBase(BaseModel):
    franchise_id: Optional[UUID] = None
    series_id: Optional[UUID] = None

    cartoon_name_en: Optional[str] = None
    cartoon_name_cn: Optional[str] = None
    cartoon_name_alt: Optional[str] = None

    season_part: Optional[str] = None
    airing_type: Optional[str] = None
    airing_status: Optional[str] = None
    watching_status: str = "Might Watch"
    is_main: Optional[str] = None

    ep_total: Optional[float] = None
    ep_fin: Optional[float] = 0
    # "Paused at": free text, stored stripped and NULL when blank.
    time_fin: Optional[str] = None
    runtime_min: Optional[int] = None

    my_rating: Optional[str] = None
    # Pinned to the viewer's dashboard (user_media_list.is_pinged).
    is_pinged: bool = False
    imdb_rating: Optional[float] = None
    imdb_series_rating: Optional[float] = None
    release_date: Optional[str] = None

    imdb_id: Optional[str] = None
    imdb_link: Optional[str] = None

    watch_next: Optional[bool] = None
    to_rewatch: Optional[bool] = None
    cover_image_file: Optional[str] = None
    cover_image_focus: ImageFocus = None
    completed_at: CompletedAt = None

    _validate_release_dates = release_date_validator("release_date")


class CartoonCreate(NonNegativeCounts, ExternalRatingLimits, CartoonBase, SourceWriteFields):
    pass


class CartoonUpdate(NonNegativeCounts, ExternalRatingLimits, CartoonBase, SourceWriteFields):
    pass


class CartoonResponse(CartoonBase, CartoonLinkFields):
    # Redeclared from the base as Optional: a logged-out visitor has no
    # list, so attach_list_fields sets nothing and this arrives absent.
    # Only the READ side moves - Create/Update/SheetSync keep the base's
    # default, because a write that omits a status still means the
    # default rather than 'nobody'.
    watching_status: Optional[str] = None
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
            ("cartoon_name_cn", "cartoon_name_en", "cartoon_name_alt"),
            display_order_for("cartoon"),
        )


class CartoonSheetSync(CartoonCreate):
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
