"""
The limits on external ratings and ranks that every edit is held to.

MAL and IMDb ratings run 0-10, an AniList rating 0-100, and an AniList rank
or popularity rank starts at 1; 0 and the maximum are allowed. A MAL rank is
free text ("#1234") and is not checked. The write schemas refuse a value
past a limit (`ExternalRatingLimits` in app/schemas/external_ratings.py) and
so does the entry PATCH, whose body is a raw dict. Data no person typed -
Pull, Fill, Autofill - keeps a source's value whatever it is.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class RatingLimit:
    label: str
    low: float
    # None: no upper end.
    high: Optional[float] = None

    @property
    def message(self) -> str:
        if self.high is None:
            return f"{self.label} must be {self.low:g} or more."
        return f"{self.label} must be between {self.low:g} and {self.high:g}."

    def allows(self, value: float) -> bool:
        return value >= self.low and (self.high is None or value <= self.high)


EXTERNAL_RATING_LIMITS: dict[str, RatingLimit] = {
    "mal_rating": RatingLimit("MAL rating", 0, 10),
    "anilist_rating": RatingLimit("AniList rating", 0, 100),
    "anilist_rank": RatingLimit("AniList rank", 1),
    "anilist_popularity_rank": RatingLimit("AniList popularity rank", 1),
    "imdb_rating": RatingLimit("IMDb rating", 0, 10),
    "imdb_series_rating": RatingLimit("IMDb series rating", 0, 10),
}


class RatingRefused(ValueError):
    """A write refused by one of the limits above; the message is the 422's."""


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_external_rating(field: str, value) -> None:
    """Raise RatingRefused when a number in `field` is past its limit. A
    field with no limit, or a value that is not a number, passes."""
    limit = EXTERNAL_RATING_LIMITS.get(field)
    if limit is not None and _is_number(value) and not limit.allows(value):
        raise RatingRefused(limit.message)


def as_number(value) -> Optional[float]:
    """A rating as a number: a number as it is, a numeric string parsed, and
    anything else (blank, "N/A") None. What a source's text becomes on the
    way into a numeric column."""
    if value is None or isinstance(value, bool):
        return None
    if _is_number(value):
        return float(value)
    try:
        return float(str(value).strip())
    except ValueError:
        return None


def normalize_patch_ratings(values: dict) -> None:
    """
    The rated keys of a raw PATCH body, checked as the write schemas check
    them: a blank string clears the value, a numeric string is read as its
    number, anything else that is not a number is refused, and a number past
    its limit is refused. Changes `values` in place; raises RatingRefused.
    """
    for field, limit in EXTERNAL_RATING_LIMITS.items():
        if field not in values:
            continue
        value = values[field]
        if isinstance(value, str):
            if not value.strip():
                values[field] = None
                continue
            number = as_number(value)
            if number is None:
                raise RatingRefused(f"{limit.label} must be a number.")
            values[field] = value = number
        if value is not None and not _is_number(value):
            raise RatingRefused(f"{limit.label} must be a number.")
        check_external_rating(field, value)
