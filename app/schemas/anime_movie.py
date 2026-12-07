"""Anime Movie request/response schemas."""

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.schemas.completed_at_field import CompletedAt
from app.schemas.counts import NonNegativeCounts
from app.schemas.external_ratings import ExternalRatingLimits
from app.schemas.image_focus import ImageFocus
from app.schemas.link_fields import AnimeMovieLinkFields
from app.schemas.release_date_field import release_date_validator
from app.schemas.sources import ExclusiveSourceWriteFields, SourceWriteFields


class AnimeMovieBase(BaseModel):
    franchise_id: Optional[UUID] = None

    anime_movie_name_en: Optional[str] = None
    anime_movie_name_cn: Optional[str] = None
    anime_movie_name_roman: Optional[str] = None
    anime_movie_name_jp: Optional[str] = None
    anime_movie_name_alt: Optional[str] = None

    # FILM_RELEASE_STATUSES; a new anime movie starts Not Released.
    release_status: Optional[str] = "Not Released"
    # ANIME_MOVIE_RELEASE_TYPES, never empty; the router checks a changed
    # value against the list (fixed_choices.py). An ONA's two release dates
    # are one date - app/services/domain/anime_movie.py keeps them equal on
    # every write.
    release_type: str = "Cinema"
    watching_status: str = "Might Watch"
    my_rating: Optional[str] = None
    # Pinned to the viewer's dashboard (user_media_list.is_pinged).
    is_pinged: bool = False
    # "Paused at": free text, stored stripped and NULL when blank.
    time_fin: Optional[str] = None

    mal_rating: Optional[float] = None
    mal_rank: Optional[str] = None
    anilist_rating: Optional[int] = None
    anilist_rank: Optional[int] = None
    anilist_popularity_rank: Optional[int] = None

    length_min: Optional[int] = None
    release_date_jp: Optional[str] = None
    release_date_tw: Optional[str] = None

    mal_id: Optional[int] = None
    mal_link: Optional[str] = None

    watch_next: Optional[bool] = None
    to_rewatch: Optional[bool] = None
    cover_image_file: Optional[str] = None
    cover_image_focus: ImageFocus = None
    completed_at: CompletedAt = None

    _validate_release_dates = release_date_validator("release_date_jp", "release_date_tw")


class AnimeMovieCreate(NonNegativeCounts, ExternalRatingLimits, AnimeMovieBase, SourceWriteFields, ExclusiveSourceWriteFields):
    pass


class AnimeMovieUpdate(NonNegativeCounts, ExternalRatingLimits, AnimeMovieBase, SourceWriteFields, ExclusiveSourceWriteFields):
    pass


class AnimeMovieResponse(AnimeMovieBase, AnimeMovieLinkFields):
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


class AnimeMovieSheetSync(AnimeMovieCreate):
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
