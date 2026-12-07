"""
The list row's completed date, as every write takes it.

Two forms and nothing else: a date (YYYY-MM-DD), or an ISO date-time
(YYYY-MM-DDTHH:MM, with optional :SS and fraction - the form the API serves
it in). A unix number, another separator, a time zone suffix or a date off
the calendar is refused, so the value stored is always the one meant.

The time of day is kept: the completion page orders the finishes of one day
by it. A date alone carries no time, so it keeps the time already stored when
it names the stored day - a form that shows only the date can be saved back
without reordering the day - and is midnight otherwise (resolve_completed_at).
"""

import re
from datetime import date, datetime, time
from typing import Annotated, Any, Optional, Union

from pydantic import BeforeValidator

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_DATE_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d{1,6})?)?")

FORMS = "Use YYYY-MM-DD or YYYY-MM-DDTHH:MM[:SS]."


def coerce_completed_at(value: Any) -> Optional[Union[datetime, date]]:
    """
    A date for a date alone, a datetime for a date-time, None for blank;
    ValueError for anything else. A datetime or date object passes through
    (a response schema reading the stored column).
    """
    if value is None or isinstance(value, (datetime, date)):
        return value
    if not isinstance(value, str):
        raise ValueError(f"{value!r} is not a date. {FORMS}")
    text = value.strip()
    if not text:
        return None
    try:
        if _DATE.fullmatch(text):
            return date.fromisoformat(text)
        if _DATE_TIME.fullmatch(text):
            return datetime.fromisoformat(text)
    except ValueError:
        pass
    raise ValueError(f"{value!r} is not a date. {FORMS}")


def resolve_completed_at(
    stored: Optional[datetime], value: Optional[Union[datetime, date]]
) -> Optional[datetime]:
    """The datetime to store: a date-time as sent; a date alone at the stored
    time when it names the stored day, else at midnight."""
    if value is None or isinstance(value, datetime):
        return value
    if stored is not None and stored.date() == value:
        return stored
    return datetime.combine(value, time.min)


# The field every media schema declares completed_at as.
CompletedAt = Annotated[
    Optional[Union[datetime, date]], BeforeValidator(coerce_completed_at)
]
