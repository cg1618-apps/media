"""Movie request/response schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, computed_field

from app.schemas.completed_at_field import CompletedAt
from app.schemas.counts import NonNegativeCounts
from app.schemas.external_ratings import ExternalRatingLimits
from app.schemas.image_focus import ImageFocus
from app.schemas.link_fields import MovieLinkFields
from app.schemas.release_date_field import release_date_validator
from app.schemas.sources import SourceWriteFields
from app.utils.name_order import display_order_for, first_name


class MovieBase(BaseModel):
    franchise_id: Optional[UUID] = None
    series_id: Optional[UUID] = None

    movie_name_en: Optional[str] = None
    movie_name_cn: Optional[str] = None
    movie_name_alt: Optional[str] = None

    # FILM_RELEASE_STATUSES; a new movie starts Not Released.
    release_status: Optional[str] = "Not Released"
    watching_status: str = "Might Watch"
    my_rating: Optional[str] = None
    # Pinned to the viewer's dashboard (user_media_list.is_pinged).
    is_pinged: bool = False
    # "Paused at": free text, stored stripped and NULL when blank.
    time_fin: Optional[str] = None
    imdb_rating: Optional[float] = None
    movie_type: Optional[str] = None
    is_main: Optional[str] = None

    length_min: Optional[int] = None
    release_date_usa: Optional[str] = None
    release_date_tw: Optional[str] = None

    imdb_id: Optional[str] = None
    imdb_link: Optional[str] = None
    type_slots: Optional[dict] = None

    watch_next: Optional[bool] = None
    to_rewatch: Optional[bool] = None
    cover_image_file: Optional[str] = None
    cover_image_focus: ImageFocus = None
    completed_at: CompletedAt = None

    _validate_release_dates = release_date_validator("release_date_usa", "release_date_tw")


class MovieCreate(NonNegativeCounts, ExternalRatingLimits, MovieBase, SourceWriteFields):
    pass


class MovieUpdate(NonNegativeCounts, ExternalRatingLimits, MovieBase, SourceWriteFields):
    pass


class MovieResponse(MovieBase, MovieLinkFields):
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
            ("movie_name_cn", "movie_name_en", "movie_name_alt"),
            display_order_for("movie"),
        )


class MovieSheetSync(MovieCreate):
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
