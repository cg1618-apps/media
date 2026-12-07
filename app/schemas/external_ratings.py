"""
External ratings and ranks past their limits are refused on every write
schema that carries them.

Mixed into the Create and Update schemas, never into a Response: a Pull keeps
what the sheet held, and a read must not refuse a stored value. The limits
are app/services/domain/external_ratings.py's, which the entry PATCH applies
too.
"""

from pydantic import BaseModel, ValidationInfo, field_validator

from app.services.domain.external_ratings import (
    EXTERNAL_RATING_LIMITS,
    RatingRefused,
    check_external_rating,
)


class ExternalRatingLimits(BaseModel):
    @field_validator(*EXTERNAL_RATING_LIMITS, check_fields=False)
    @classmethod
    def _within_limits(cls, value, info: ValidationInfo):
        try:
            check_external_rating(info.field_name, value)
        except RatingRefused as exc:
            raise ValueError(str(exc)) from exc
        return value
