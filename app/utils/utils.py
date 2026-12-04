"""
utils.py
Domain-agnostic utility functions.
Handles pure math, date logic, and regex string parsing.
Must NOT import from models or schemas to prevent circular imports.
"""

import math
import re
from typing import Any, Optional, Tuple

# ==========================================
# PRE-COMPILED REGEX PATTERNS
# ==========================================
MAL_ID_PATTERN = re.compile(r"myanimelist\.net/anime/(\d+)")
MAL_MANGA_ID_PATTERN = re.compile(r"myanimelist\.net/manga/(\d+)")
# A studio lives under /anime/producer/<id>/<slug>, so MAL_ID_PATTERN above
# cannot match it ("producer" is not digits) and this one cannot match a
# plain anime link. The two never poach each other.
MAL_PRODUCER_ID_PATTERN = re.compile(r"myanimelist\.net/anime/producer/(\d+)")
MAL_PERSON_ID_PATTERN = re.compile(r"myanimelist\.net/people/(\d+)")
MAL_CHARACTER_ID_PATTERN = re.compile(r"myanimelist\.net/character/(\d+)")
IMDB_ID_PATTERN = re.compile(r"imdb\.com/title/tt(\d+)")
# A person is a name page, /name/nm<digits>/, never a /title/ - the two never
# poach each other.
IMDB_PERSON_ID_PATTERN = re.compile(r"imdb\.com/name/nm(\d+)")
# AniDB anime URLs: `https://anidb.net/anime/<aid>`, the short
# `anidb.net/a<aid>`, and the old `perl-bin/animedb.pl?...aid=<aid>` form.
ANIDB_ANIME_PATH_PATTERN = re.compile(r"anidb\.net/(?:anime/|a)(\d+)(?![\d])", re.IGNORECASE)
ANIDB_PERL_PATTERN = re.compile(
    r"anidb\.net/perl-bin/animedb\.pl\?(?:[^#]*&)?aid=(\d+)(?![\d])", re.IGNORECASE
)
SEASON_PART_PATTERN = re.compile(r"(?i)(season\s*\d+|part\s*\d+|cour\s*\d+)")
SEASON_PATTERN = re.compile(r"season\s*(\d+)", re.IGNORECASE)
# "Cour N" is read as Part N: a split season's second cour is its Part 2.
PART_PATTERN = re.compile(r"(?:part|cour)\s*(\d+)", re.IGNORECASE)

# ==========================================
# CONSTANTS & MAPPINGS & CONFIGURATIONS
# ==========================================

MONTH_MAP = {
    "JAN": "01",
    "FEB": "02",
    "MAR": "03",
    "APR": "04",
    "MAY": "05",
    "JUN": "06",
    "JUL": "07",
    "AUG": "08",
    "SEP": "09",
    "OCT": "10",
    "NOV": "11",
    "DEC": "12",
}

# Column fields only. official_link and twitter_link used to be listed here;
# Fill writes them as media_source reference rows now and the columns are
# being dropped, so naming them would make getattr() return None forever and
# mark every anime "needs Fill" on every run - the same trap the comment
# below MOVIE_FIELDS_TO_FILL describes.
ANIME_FIELDS_TO_FILL = [
    "airing_type",
    "airing_status",
    "release_date_jp",
    "release_season",
    "mal_rating",
    "mal_rank",
    "ep_total",
    "runtime_min",
    "cover_image_file",
]

# What the Tenrai producers endpoint can supply for a studio. my_rating,
# countries and defunct_date are absent on purpose: MAL reports none of them.
STUDIO_FIELDS_TO_FILL = [
    "mal_link",
    "founded_date",
    "name_jp",
    "website_url",
    "logo_file",
]

# The columns whose blankness makes a person worth fetching from the Tenrai
# people endpoint. Birthday, website and the about blurb are absent on
# purpose: the owner keeps those by hand. name_alt is absent too, though the
# fill still writes it when it runs: many people have no alternate name on
# MAL, so a blank one alone is no reason to fetch.
PERSON_FIELDS_TO_FILL = [
    "mal_link",
    "name_en",
    "name_jp",
    "photo_file",
]

# The same for TMDB's person record, reached through the person's IMDb id:
# the three columns it fills. gender counts although TMDB often has none to
# give (0, unknown) - the fill then leaves it NULL and the person stays
# eligible, one request per Fill run, which is the price of not guessing.
PERSON_TMDB_FIELDS_TO_FILL = [
    "name_en",
    "photo_file",
    "gender",
]

# The same for a character and the Tenrai characters endpoint. name_cn is
# absent on purpose - MAL carries no Chinese name - and name_alt for the
# person's reason: a blank nickname list alone is no reason to fetch.
CHARACTER_FIELDS_TO_FILL = [
    "mal_link",
    "name_en",
    "name_jp",
    "photo_file",
]

# What Tenrai fills on a hentai, and nothing else.
HENTAI_FIELDS_TO_FILL = [
    "airing_status",
    "release_date",
    "ep_total",
    "cover_image_file",
]

# What Tenrai fills on an h-comic: manga's columns minus the ratings, which
# h_comic has no column for. ch_total is filled too, on a finished KR entry
# only - see has_missing_values_h_comic.
H_COMIC_FIELDS_TO_FILL = [
    "serialization_status",
    "release_date",
    "end_date",
    "cover_image_file",
]

ANIME_MOVIE_FIELDS_TO_FILL = [
    "release_status",
    "release_date_jp",
    "length_min",
    "mal_rating",
    "mal_rank",
    "cover_image_file",
]

# Column fields only. Credit/tag links (director) are checked separately via
# MOVIE_LINK_FIELDS_TO_FILL - naming a dropped column here made every movie
# "missing" on every Fill run.
MOVIE_FIELDS_TO_FILL = [
    "length_min",
    "release_status",
    "release_date_usa",
    "imdb_rating",
    "cover_image_file",
]

TV_SHOW_FIELDS_TO_FILL = [
    "airing_status",
    "release_date",
    "imdb_rating",
    "imdb_series_rating",
    "ep_total",
    "runtime_min",
    "cover_image_file",
]

CARTOON_TV_FIELDS_TO_FILL = [
    "airing_status",
    "release_date",
    "imdb_rating",
    "imdb_series_rating",
    "ep_total",
    "runtime_min",
    "cover_image_file",
]

CARTOON_MOVIE_FIELDS_TO_FILL = [
    "airing_status",
    "release_date",
    "imdb_rating",
    "runtime_min",
    "cover_image_file",
]

# A Special - a cartoon's, a TV show's, or a cartoon of any airing type other
# than TV and Movie - is routed by what TMDB's Find returns, to the movie, TV
# or episode path. Only these three are filled on all three paths (an
# episode's runtime is not always given), so they are what makes it eligible.
SPECIAL_FIELDS_TO_FILL = [
    "release_date",
    "imdb_rating",
    "cover_image_file",
]

MANGA_FIELDS_TO_FILL = [
    "serialization_status",
    "release_date",
    "end_date",
    "mal_rating",
    "mal_rank",
    "cover_image_file",
]

BOOK_FIELDS_TO_FILL = [
    "serialization_status",
    "release_date_jp",
    "end_date",
    "mal_rating",
    "mal_rank",
    "cover_image_file",
]

# Only what Open Library actually returns for a work. serialization_status,
# end_date, mal_rating and mal_rank are in BOOK_FIELDS_TO_FILL but have no
# Open Library equivalent, so listing them here would leave every entry
# permanently "needs filling" and re-request it on every run.
BOOK_OPENLIBRARY_FIELDS_TO_FILL = [
    "release_date_jp",
    "release_date_tw",
    "cover_image_file",
]

BOOK_OPENLIBRARY_LINK_FIELDS_TO_FILL = [("credit", "author")]

# Only the fields Comic Vine actually returns for a volume. imprint,
# continuity, era, events and end_date are deliberately excluded: Comic Vine
# models none of them, so listing them here would leave every entry permanently
# "needs filling" and re-request it on every run.
# (kind, key) pairs resolved through media_credit / media_tag.
MOVIE_LINK_FIELDS_TO_FILL = [("credit", "director")]
COMIC_LINK_FIELDS_TO_FILL = [
    ("credit", "author"),
    ("credit", "illustrator"),
    # A publisher entity credit since the comic_publisher vocabulary retired.
    ("credit", "publisher"),
]

COMIC_FIELDS_TO_FILL = [
    "release_date",
    "issue_total",
    "cover_image_file",
]

# What IGDB actually returns for a game. Genres, themes and modes are NOT here:
# they are tags, and IGDB's English only becomes a stored value when the alias
# table already knows it - so a game whose genre has no alias yet would be
# re-requested on every run forever. No summary column exists to fill, and the
# price, patch and achievement columns are personal data IGDB does not model.
# The three hltb_* times are HowLongToBeat's, gated by has_missing_values_hltb.
GAME_FIELDS_TO_FILL = [
    "igdb_link",
    "release_date",
    "cover_image_file",
]

# What an h-game's DLsite product record supplies: the release date, the
# cover, and the circle or brand as the studio credit. Only these, so an
# entry whose other columns DLsite does not model is not re-requested forever.
H_GAME_DLSITE_FIELDS_TO_FILL = [
    "release_date",
    "cover_image_file",
]

H_GAME_DLSITE_LINK_FIELDS_TO_FILL = [("credit", "studio")]

# ==========================================
# VALIDATION
# ==========================================


def _progress_number(value: Any, blanks: tuple = (None, "")) -> Optional[float]:
    """A progress count or total as a float, or None when it is not one.

    Progress numbers are floats - 2.5 episodes, 17.5 chapters - so nothing
    here truncates. A blank, an unparseable value and a non-finite one
    (nan, inf) are all "no value".
    """
    if value in blanks:
        return None
    try:
        number = float(value)
    except (ValueError, TypeError):
        return None
    return number if math.isfinite(number) else None


def _clamp_progress(
    total: Any, fin: Any, blanks: tuple = (None, "")
) -> Tuple[Optional[float], float]:
    """Clamps both at 0 and the finished count at the total."""
    safe_total = _progress_number(total, blanks)
    safe_fin = _progress_number(fin) or 0

    if safe_total is not None and safe_total < 0:
        safe_total = 0
    if safe_fin < 0:
        safe_fin = 0

    if safe_total is not None and safe_fin > safe_total:
        safe_fin = safe_total

    return safe_total, safe_fin


def validate_episode_math(ep_total: Any, ep_fin: Any) -> Tuple[Optional[float], float]:
    """
    Sanitizes episode inputs and enforces logical bounds.
    Ensures finished episodes do not fall below zero or exceed total episodes.
    A "?" total is unknown.
    """
    return _clamp_progress(ep_total, ep_fin, blanks=(None, "", "?"))


def validate_vol_math(vol_total: Any, vol_fin: Any) -> Tuple[Optional[float], float]:
    """Sanitizes volume inputs and clamps vol_fin <= vol_total."""
    return _clamp_progress(vol_total, vol_fin)


def validate_ch_math(ch_total: Any, ch_fin: Any) -> Tuple[Optional[float], float]:
    """Sanitizes chapter inputs and clamps ch_fin <= ch_total."""
    return _clamp_progress(ch_total, ch_fin)


# ==========================================
# Data Extraction & Transformation
# ==========================================


def extract_imdb_id(url: str) -> Optional[str]:
    """
    Extracts the IMDb ID (e.g. 'tt1234567') from a standard IMDb URL.
    Returns None if the URL is invalid or the ID cannot be found.
    """
    if not url:
        return None
    match = IMDB_ID_PATTERN.search(url)
    if match:
        return f"tt{match.group(1)}"
    return None


def extract_mal_id_manga_book(url: str) -> Optional[int]:
    """
    Extracts the numeric ID from a standard MyAnimeList manga URL.
    Returns None if the URL is invalid or the ID cannot be found.
    """
    if not url:
        return None
    match = MAL_MANGA_ID_PATTERN.search(url)
    if match:
        return int(match.group(1))
    return None


def extract_mal_id_producer(url: str) -> Optional[int]:
    """
    Extracts the numeric ID from a MyAnimeList producer (studio) URL, e.g.
    https://myanimelist.net/anime/producer/56/A-1_Pictures -> 56.
    Returns None if the URL is invalid or the ID cannot be found.
    """
    if not url:
        return None

    match = MAL_PRODUCER_ID_PATTERN.search(url)
    if match:
        return int(match.group(1))

    return None


def extract_mal_id_person(url: str) -> Optional[int]:
    """
    Extracts the numeric ID from a MyAnimeList people URL, e.g.
    https://myanimelist.net/people/185/Kana_Hanazawa -> 185.
    Returns None if the URL is invalid or the ID cannot be found.
    """
    if not url:
        return None

    match = MAL_PERSON_ID_PATTERN.search(url)
    if match:
        return int(match.group(1))

    return None


def extract_imdb_id_person(url: str) -> Optional[str]:
    """
    Extracts the IMDb name id from a person's IMDb URL, e.g.
    https://www.imdb.com/name/nm2017929/ -> 'nm2017929'.
    Returns None if the URL is invalid or the ID cannot be found.
    """
    if not url:
        return None
    match = IMDB_PERSON_ID_PATTERN.search(url)
    if match:
        return f"nm{match.group(1)}"
    return None


def extract_mal_id_character(url: str) -> Optional[int]:
    """
    Extracts the numeric ID from a MyAnimeList character URL, e.g.
    https://myanimelist.net/character/11/Edward_Elric -> 11.
    Returns None if the URL is invalid or the ID cannot be found.
    """
    if not url:
        return None
    match = MAL_CHARACTER_ID_PATTERN.search(url)
    return int(match.group(1)) if match else None


def extract_mal_id_anime(url: str) -> Optional[int]:
    """
    Extracts the numeric ID from a standard MyAnimeList URL.
    Returns None if the URL is invalid or the ID cannot be found.
    """
    if not url:
        return None

    match = MAL_ID_PATTERN.search(url)
    if match:
        return int(match.group(1))

    return None


def extract_anidb_aid(url: Optional[str]) -> Optional[int]:
    """
    The anime id in an AniDB anime URL, or None for an empty value or a URL
    that names no anime (an episode, a creator, a search).
    """
    if not url:
        return None
    text = str(url).strip()
    match = ANIDB_ANIME_PATH_PATTERN.search(text) or ANIDB_PERL_PATTERN.search(text)
    if not match:
        return None
    aid = int(match.group(1))
    return aid if aid > 0 else None


def extract_season_from_title(title: str) -> Optional[str]:
    """
    Parses terms like 'Season 2' or 'Part 2' directly from the anime title.
    Returns a normalized, title-cased string.
    """
    if not title:
        return None

    matches = SEASON_PART_PATTERN.findall(title)
    if matches:
        parts = [m.strip().title() for m in matches]
        return " ".join(parts)

    return None


def calculate_seasonal_from_month(month_str: str) -> Optional[str]:
    """
    Infers the standard anime broadcasting season based on the release month.
    Accepts string abbreviations or numeric strings.
    """
    if not month_str:
        return None

    val = str(month_str).upper()

    if val in {"JAN", "FEB", "MAR", "1", "01", "2", "02", "3", "03"}:
        return "WIN"
    if val in {"APR", "MAY", "JUN", "4", "04", "5", "05", "6", "06"}:
        return "SPR"
    if val in {"JUL", "AUG", "SEP", "7", "07", "8", "08", "9", "09"}:
        return "SUM"
    if val in {"OCT", "NOV", "DEC", "10", "11", "12"}:
        return "FAL"

    return None
