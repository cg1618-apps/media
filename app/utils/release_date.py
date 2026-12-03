"""
The single owner of the truncated ISO-8601 release date format.

Every media release date is stored as one of three shapes:

    YYYY          year known, month and day unknown
    YYYY-MM       year and month known, day unknown
    YYYY-MM-DD    exact date

Precision is self-describing from the string's length, so no companion
precision column is needed, and lexicographic ordering equals chronological
ordering. Parsing, validating, normalizing and displaying these values all
live here so the format has exactly one implementation.
"""

import calendar
import re
from datetime import date
from typing import Any, Dict, Optional, Tuple

# The canonical shape. Mirrored by a CHECK constraint on every release column
# and by isValidReleaseDate() in frontend/src/lib/releaseDate.js.
RELEASE_DATE_PATTERN = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")

# Sorts after every real date, so undated entries land at the bottom.
UNDATED: Tuple[int, int, int] = (9999, 99, 99)

# The historical "JUL 2001" format, still arriving from stored data during the
# migration. Only the three-letter abbreviations were ever written.
_MONTH_ABBREVIATIONS = {
    "JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
    "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12,
}

# Which release columns represent an entry, most preferred first. Consulted by
# sorting, list display, and airing-status derivation. Keyed by media-type slug
# to match the routing vocabulary the frontend and order already use.
RELEASE_PRIORITY: Dict[str, tuple] = {
    "anime": ("release_date_jp", "release_date_tw"),
    "anime-movie": ("release_date_jp", "release_date_tw"),
    "movie": ("release_date_tw", "release_date_usa"),
    "tv-show": ("release_date",),
    "cartoon": ("release_date",),
    "manga": ("release_date",),
    "book": ("release_date_jp", "release_date_tw"),
    "comic": ("release_date",),
    "game": ("release_date",),
    "h-comic": ("release_date",),
    "hentai": ("release_date",),
    "h-game": ("release_date",),
}

# Every column on every table holding an ISO release value, including the run-end
# columns that carry no priority meaning. Keyed by __tablename__ so the Google
# Sheets formatter can look up a model instance's date columns without restating
# them per worksheet.
DATE_COLUMNS: Dict[str, tuple] = {
    "anime": ("release_date_jp", "release_date_tw"),
    "anime_movies": ("release_date_jp", "release_date_tw"),
    "movies": ("release_date_usa", "release_date_tw"),
    "tv_shows": ("release_date",),
    "cartoons": ("release_date",),
    "manga": (
        "release_date",
        "end_date",
        "next_vol_release_date_jp",
        "next_vol_release_date_tw",
    ),
    "book": ("release_date_jp", "release_date_tw", "end_date"),
    "book_unit": ("release_date_jp", "release_date_tw"),
    "comic": ("release_date", "end_date"),
    "games": ("release_date",),
    "h_comic": ("release_date", "end_date"),
    "hentai": ("release_date",),
    "h_game": ("release_date",),
    "game_copy": ("acquired_date",),
    "studio": ("founded_date", "defunct_date"),
}


# Every date column a media entry carries, by name. A name means a date on
# every media table that has it, so a field key is enough to tell. The
# studio's founded and defunct dates and a game copy's acquired date are not a
# media entry's, and book_unit's dates are its units', not the book's.
MEDIA_DATE_FIELDS: frozenset = frozenset(
    column
    for table, columns in DATE_COLUMNS.items()
    if table not in ("studio", "game_copy", "book_unit")
    for column in columns
)


def primary_release_value(media_type: str, entry) -> Optional[str]:
    """The entry's most meaningful release date, per RELEASE_PRIORITY."""
    for column in RELEASE_PRIORITY.get(media_type, ()):
        value = getattr(entry, column, None)
        if value:
            return value
    return None


# The status column each type is released by, and the values meaning "not out
# yet". Mirrors isUnreleased in frontend/src/lib/comingNext.js. The films and
# games spell it release_status, each with its own vocabulary
# (FILM_RELEASE_STATUSES, GAME_RELEASE_STATUSES - "Early Access" is playable,
# so it is out); the reading types spell it serialization_status, where
# book's, manga's and h-comic's vocabularies have 未出. Comic's has none, so a
# set status always means out there.
UNRELEASED_STATUS: Dict[str, Tuple[str, tuple]] = {
    "anime": ("airing_status", ("Not Yet Aired",)),
    "tv-show": ("airing_status", ("Not Yet Aired",)),
    "cartoon": ("airing_status", ("Not Yet Aired",)),
    "hentai": ("airing_status", ("Not Yet Aired",)),
    "movie": ("release_status", ("Not Released",)),
    "anime-movie": ("release_status", ("Not Released",)),
    "game": ("release_status", ("Unreleased",)),
    "h-game": ("release_status", ("Unreleased",)),
    "manga": ("serialization_status", ("未出",)),
    "book": ("serialization_status", ("未出",)),
    "comic": ("serialization_status", ()),
    "h-comic": ("serialization_status", ("未出",)),
}


def is_unreleased(media_type: str, entry, today: date) -> bool:
    """
    Whether the entry has not aired or released yet as of `today`.

    The type's status column decides when set. An entry with no status falls
    back to its primary release date lying after today, where a date missing
    its day or month counts from the first of that period; an undated entry
    with no status counts as out.
    """
    field, values = UNRELEASED_STATUS.get(media_type, (None, ()))
    status = getattr(entry, field, None) if field else None
    if status:
        return status in values
    key = sort_key(primary_release_value(media_type, entry))
    return key is not None and key > (today.year, today.month, today.day)


def is_valid(value: Any) -> bool:
    """
    True only for a legal stored value: the right shape AND a real calendar
    date. "2024-13" matches the regex but is not a month, so it fails here.
    """
    if not isinstance(value, str) or not RELEASE_DATE_PATTERN.match(value):
        return False

    parts = value.split("-")
    year = int(parts[0])

    if len(parts) > 1:
        month = int(parts[1])
        if not 1 <= month <= 12:
            return False
        if len(parts) > 2:
            day = int(parts[2])
            if not 1 <= day <= calendar.monthrange(year, month)[1]:
                return False

    return True


def is_complete(value: Any) -> bool:
    """True only for a date complete to the day: a legal YYYY-MM-DD."""
    return is_valid(value) and len(value) == 10


def _blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def lacks_day(field: str, value: Any) -> bool:
    """
    Whether a media entry's `field` holds a date short of a day - a year, or
    a year and month. A blank field does not: it lacks everything.
    """
    return field in MEDIA_DATE_FIELDS and not _blank(value) and not is_complete(value)


def is_unfilled(field: str, value: Any) -> bool:
    """
    The one test of whether a media entry's field counts as filled, for the
    completeness tier and for Fill's selection alike: blank, or a date short
    of a day. A list, tuple, set or dict is blank when empty; 0 is a value.
    """
    if _blank(value):
        return True
    if isinstance(value, (list, tuple, set, frozenset, dict)):
        return len(value) == 0
    return lacks_day(field, value)


def fuller(stored: Any, incoming: Any) -> Any:
    """
    What a fill-only write leaves in a date column, given what is `stored`
    and what a source offers (`incoming`).

    A blank column takes the source's date. A stored date short of a day
    takes a more precise one that agrees on every part already stored - the
    same year, and the same month when a month is stored. Anything else keeps
    what is stored: a complete date, a date the source disagrees with, and a
    source date no more precise than the stored one. So no write ever makes a
    date less complete, and a disagreeing source never overrides one typed.
    """
    offered = normalize(incoming)
    if offered is None:
        return stored
    if _blank(stored):
        return offered
    held = str(stored).strip()
    if len(offered) > len(held) and offered.startswith(held + "-"):
        return offered
    return stored


def fill_date(entry, field: str, incoming: Any) -> None:
    """Fill's write of one date column (fuller); assigns only on a change."""
    current = getattr(entry, field, None)
    value = fuller(current, incoming)
    if value != current:
        setattr(entry, field, value)


def normalize(value: Any) -> Optional[str]:
    """
    A source value in any format this project has ever stored or received,
    converted to the canonical stored form. Returns None for anything empty or
    unrecognizable — the caller decides whether that is worth logging.

    Handles: canonical values (unchanged), the legacy "JUL 2001" format,
    integer and float years (book and comic stored Integer; Sheets hands back
    "2020.0"), and full ISO dates from TMDB and Tenrai.
    """
    if value is None:
        return None

    text = str(value).strip()
    if not text:
        return None

    # Already canonical, or an ISO date needing no work.
    if is_valid(text):
        return text

    # "2020.0" and float 2020.0 — a bare year that took a trip through a
    # spreadsheet or an Integer column.
    if re.match(r"^\d{4}\.0+$", text):
        return text.split(".")[0]

    # "JUL 2001" / "jul 2001"
    pieces = text.upper().split()
    if len(pieces) == 2 and pieces[0] in _MONTH_ABBREVIATIONS:
        if re.match(r"^\d{4}$", pieces[1]):
            return f"{pieces[1]}-{_MONTH_ABBREVIATIONS[pieces[0]]:02d}"
        return None

    # An ISO-shaped value with a bad calendar component is not salvageable
    # without inventing data, so it is rejected rather than clamped.
    return None


def sort_key(value: Any) -> Optional[tuple]:
    """
    A (year, month, day) tuple for ordering, or None when nothing parses.

    Missing precision resolves to the FIRST of the period: a bare year is
    1 January, a month and year the 1st of that month. An entry carrying only
    "2020" therefore sits exactly where a 2020-01-01 release does rather than
    just before it, and the two are separated by name.
    """
    canonical = normalize(value)
    if canonical is None:
        return None

    parts = canonical.split("-")
    year = int(parts[0])
    month = int(parts[1]) if len(parts) > 1 else 1
    day = int(parts[2]) if len(parts) > 2 else 1
    return (year, month, day)


def display(value: Any) -> Optional[str]:
    """
    The stored value as it should be shown, which is verbatim.

    Deliberately NOT derived from sort_key: that key invents missing precision
    ("2020" becomes 2020-01-01) so entries can be ordered against one another.
    Displaying that invented day would claim a precision the entry does not
    have. "2018-09-01", "2025-11" and "2023" are all already readable.
    """
    if value is None:
        return None
    text = str(value).strip()
    return text or None
