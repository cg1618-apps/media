"""Manga request/response schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, computed_field

from app.schemas.completed_at_field import CompletedAt
from app.schemas.counts import NonNegativeCounts
from app.schemas.external_ratings import ExternalRatingLimits
from app.schemas.image_focus import ImageFocus
from app.schemas.link_fields import MangaLinkFields
from app.schemas.release_date_field import release_date_validator
from app.schemas.sources import SourceWriteFields
from app.utils.name_order import display_order_for, first_name


class MangaBase(BaseModel):
    franchise_id: Optional[UUID] = None
    series_id: Optional[UUID] = None

    manga_name_en: Optional[str] = None
    manga_name_cn: Optional[str] = None
    manga_name_roman: Optional[str] = None
    manga_name_jp: Optional[str] = None
    manga_name_alt: Optional[str] = None

    region: Optional[str] = None
    is_main: Optional[str] = None
    serialization_status: Optional[str] = None
    reading_status: str = "Might Read"

    vol_total: Optional[float] = None
    vol_fin: Optional[float] = 0
    vol_fin_page: Optional[int] = 0
    ch_total: Optional[float] = None
    ch_fin: Optional[float] = 0

    my_rating: Optional[str] = None
    # Pinned to the viewer's dashboard (user_media_list.is_pinged).
    is_pinged: bool = False
    mal_rating: Optional[float] = None
    mal_rank: Optional[str] = None
    anilist_rating: Optional[int] = None
    anilist_rank: Optional[int] = None
    anilist_popularity_rank: Optional[int] = None

    release_date: Optional[str] = None
    end_date: Optional[str] = None
    next_vol_release_date_jp: Optional[str] = None
    next_vol_release_date_tw: Optional[str] = None
    anime_studio: Optional[str] = None

    mal_id: Optional[int] = None
    mal_link: Optional[str] = None

    read_next: Optional[bool] = None
    to_reread: Optional[bool] = None
    cover_image_file: Optional[str] = None
    cover_image_focus: ImageFocus = None
    completed_at: CompletedAt = None

    _validate_release_dates = release_date_validator(
        "release_date", "end_date", "next_vol_release_date_jp", "next_vol_release_date_tw"
    )


class MangaCreate(NonNegativeCounts, ExternalRatingLimits, MangaBase, SourceWriteFields):
    pass


class MangaUpdate(NonNegativeCounts, ExternalRatingLimits, MangaBase, SourceWriteFields):
    pass


class MangaResponse(MangaBase, MangaLinkFields):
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
            ("manga_name_cn", "manga_name_en", "manga_name_alt", "manga_name_roman", "manga_name_jp"),
            display_order_for("manga"),
        )


class MangaSheetSync(MangaCreate):
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
