"""
Data completeness: the tier a media entry has reached, and the Does not exist
mark.

Every media type has one field table (FIELD_TABLES): each field names the
tiers that need it, and a field shown only on some media entries carries the
condition under which it is needed at all. The tier is always computed from
that table, never stored and never set by hand:

    Complete              every field of the Complete column filled
    Temporarily complete  Manga, Book and Comic only, while the Serialization
                          Status is on-going (ONGOING_STATUSES); every field
                          of its own column filled
    Sufficient            every field of the Sufficient column filled
    Minimum               every field of the Minimum column filled
    Incomplete            anything less

Temporarily complete and Sufficient are not steps of one another - each needs
fields the other does not - and a media entry meeting both shows Temporarily
complete, which is why it ranks above Sufficient (TIER_RANK).

A field counts as filled when it holds a value or carries the Does not exist
mark. A date short of a day - a year, or a year and month - does not count as
a value (release_date.is_unfilled), so it misses every tier that needs the
field until it is complete or marked. A mark may stand on such a date: it
says no fuller date exists, and the date is kept. The marks are one JSONB value per media entry, `field_marks` on the
type's own table, holding only the marked fields: {"mal_link":
"does_not_exist"}. A mark is cleared once its field holds a value
(clear_filled_marks), so a value and a mark never stand on one field.

The field keys are the names the media entry's edit form uses: columns by
their column name, credits and tags as the form names them (_link_keys -
anime's composer is `music`), plus five keys of this module's own for what is
not a single value: `main_sources`, `reference_sources`, `cast`, `units` and
`content_labels`.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from typing import Callable, Iterable, Iterator, Mapping, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app import models
from app.utils import release_date
from app.utils.credit_roles import credit_roles_for, sheet_column_for, tag_fields_for
from app.utils.media_resolver import MEDIA_TABLES

COMPLETE = "Complete"
TEMPORARILY_COMPLETE = "Temporarily complete"
SUFFICIENT = "Sufficient"
MINIMUM = "Minimum"
INCOMPLETE = "Incomplete"

# Highest first: the order a media entry is tested in, and the order the
# Control Center's Data Completeness list ranks tiers by.
TIERS: tuple[str, ...] = (COMPLETE, TEMPORARILY_COMPLETE, SUFFICIENT, MINIMUM, INCOMPLETE)
TIER_RANK: dict[str, int] = {tier: len(TIERS) - 1 - i for i, tier in enumerate(TIERS)}
# The tiers a field can be needed for; Incomplete needs nothing.
FIELD_TIERS: tuple[str, ...] = TIERS[:-1]

DOES_NOT_EXIST = "does_not_exist"

# The Serialization Status values that mean on-going. Temporarily complete
# applies only while a Manga, Book or Comic holds one of them.
# A series that has not ended: still running, paused (停更), possibly
# continuing (可能更多) or not started yet (未出). 完結 and 腰斬 have ended.
ONGOING_STATUSES: frozenset[str] = frozenset(
    {"連載中", "連載中 (不穩定)", "連載中 (有生之年)", "停更", "可能更多", "未出"}
)
TEMPORARY_TYPES: frozenset[str] = frozenset({"manga", "book", "comic"})

_TIER_LETTERS = {
    "C": COMPLETE,
    "T": TEMPORARILY_COMPLETE,
    "S": SUFFICIENT,
    "M": MINIMUM,
}


@dataclass(frozen=True)
class Condition:
    """When a field shown only on some media entries is needed."""

    text: str                                   # e.g. "region 日漫"
    fields: tuple[str, ...]                     # the keys it reads
    test: Callable[[Mapping], bool]


@dataclass(frozen=True)
class FieldRule:
    key: str
    label: str
    tiers: tuple[str, ...]
    condition: Optional[Condition] = None

    def applies(self, values: Mapping) -> bool:
        return self.condition is None or self.condition.test(values)


def _f(key: str, label: str, letters: str, condition: Optional[Condition] = None) -> FieldRule:
    return FieldRule(
        key, label, tuple(_TIER_LETTERS[letter] for letter in letters), condition
    )


def _value_is(key: str, *allowed: str, text: str) -> Condition:
    return Condition(text, (key,), lambda v: v.get(key) in allowed)


def _value_is_not(key: str, *refused: str, text: str) -> Condition:
    return Condition(text, (key,), lambda v: v.get(key) not in refused)


NOT_A_MOVIE = _value_is_not("airing_type", "Movie", text="not for airing type Movie")
BASE_GAME_NEEDED = _value_is(
    "game_type", "DLC", "Expansion", "Bundle", text="for DLC, expansion, bundle"
)
H_COMIC_JP = _value_is("region", "JP", text="JP")
H_COMIC_KR = _value_is("region", "KR", text="KR")
# A book's chapter and arc counters exist where the type is not volume-only,
# its volume counters where it is not a 網路小說 - what the edit form shows.
BOOK_CHAPTERS = _value_is_not("type", "小說", "輕小說", text="where the type has it")
BOOK_VOLUMES = _value_is_not("type", "網路小說", text="where the type has it")

COVER = ("cover_image_file", "Cover Image")
FRANCHISE = ("franchise_id", "Franchise")
MAIN_SOURCES = ("main_sources", "Main Sources")
REFERENCE_SOURCES = ("reference_sources", "Reference Sources")
CAST = ("cast", "Cast")
CONTENT_LABELS = ("content_labels", "Content Labels")


FIELD_TABLES: dict[str, tuple[FieldRule, ...]] = {
    "anime": (
        _f("anime_name_cn", "Name CN", "CSM"),
        _f("anime_name_en", "Name EN", "CS"),
        _f("anime_name_jp", "Name JP", "CS"),
        _f(*FRANCHISE, "CSM"),
        _f("is_main", "Main / Spinoff", "CSM"),
        _f("original_or_remake", "Original / Remake", "CSM"),
        _f("season_part", "Season / Part", "CSM", NOT_A_MOVIE),
        _f("airing_type", "Airing Type", "CSM"),
        _f("airing_status", "Airing Status", "CSM"),
        _f("runtime_min", "Runtime", "C"),
        _f("mal_rating", "MAL Rating", "CS"),
        _f("mal_rank", "MAL Rank", "CS"),
        _f("anilist_rating", "AniList Rating", "C"),
        _f("anilist_rank", "AniList Rank", "C"),
        _f("anilist_popularity_rank", "AniList Popularity Rank", "C"),
        _f("release_season", "Release Season", "CSM"),
        _f("release_date_jp", "Release Date JP", "CSM"),
        _f("release_date_tw", "Release Date TW", "C"),
        _f("ep_total", "EP Total", "CSM"),
        _f("ep_previous", "EP Previous", "C"),
        _f("studio", "Studio", "CSM"),
        _f("distributor_tw", "Distributor TW", "CS"),
        _f("director", "Director", "CS"),
        _f("producer", "Producer", "C"),
        _f("music", "Music / Composer", "C"),
        _f("genre_main", "Genre Main", "CS"),
        _f("genre_sub", "Genre Sub", "CS"),
        _f(*CAST, "C"),
        _f(*COVER, "CS"),
        _f(*MAIN_SOURCES, "CS"),
        _f(*REFERENCE_SOURCES, "C"),
        _f("mal_link", "MAL Link", "CSM"),
    ),
    "anime-movie": (
        _f("anime_movie_name_cn", "Name CN", "CSM"),
        _f("anime_movie_name_en", "Name EN", "CS"),
        _f("anime_movie_name_jp", "Name JP", "CS"),
        _f(*FRANCHISE, "CSM"),
        _f("release_status", "Release Status", "CSM"),
        _f("release_type", "Release Type", "CSM"),
        _f("length_min", "Runtime", "CS"),
        _f("mal_rating", "MAL Rating", "CS"),
        _f("mal_rank", "MAL Rank", "CS"),
        _f("anilist_rating", "AniList Rating", "C"),
        _f("anilist_rank", "AniList Rank", "C"),
        _f("anilist_popularity_rank", "AniList Popularity Rank", "C"),
        _f("release_date_jp", "Release Date JP", "CSM"),
        _f("release_date_tw", "Release Date TW", "C"),
        _f("studio", "Studio", "CSM"),
        _f("distributor_tw", "Distributor TW", "CS"),
        _f("director", "Director", "CS"),
        _f("genre_main", "Genre Main", "CS"),
        _f("genre_sub", "Genre Sub", "CS"),
        _f(*CAST, "C"),
        _f(*COVER, "CS"),
        _f(*MAIN_SOURCES, "CS"),
        _f(*REFERENCE_SOURCES, "C"),
        _f("mal_link", "MAL Link", "CSM"),
    ),
    "movie": (
        _f("movie_name_cn", "Name CN", "CSM"),
        _f("movie_name_en", "Name EN", "CS"),
        _f(*FRANCHISE, "CSM"),
        _f("is_main", "Main / Spinoff", "CSM"),
        _f("movie_type", "Movie Type", "CSM"),
        _f("release_status", "Release Status", "CSM"),
        _f("length_min", "Runtime", "CS"),
        _f("imdb_rating", "IMDb Rating", "CS"),
        _f("release_date_tw", "Release Date TW", "CSM"),
        _f("release_date_usa", "Release Date USA", "C"),
        _f("director", "Director", "CSM"),
        _f("genre_main", "Genre Main", "CS"),
        _f("genre_sub", "Genre Sub", "CS"),
        _f(*COVER, "CS"),
        _f("original_source", "Exclusive Source", "C"),
        _f(*MAIN_SOURCES, "CS"),
        _f(*REFERENCE_SOURCES, "C"),
        _f("imdb_link", "IMDb Link", "CSM"),
    ),
    "tv-show": (
        _f("tv_name_cn", "Name CN", "CSM"),
        _f("tv_name_en", "Name EN", "CS"),
        _f(*FRANCHISE, "CSM"),
        _f("is_main", "Main / Spinoff", "CSM"),
        _f("season_part", "Season", "CSM"),
        _f("region", "Region", "CSM"),
        _f("airing_type", "Airing Type", "CSM"),
        _f("airing_status", "Airing Status", "CSM"),
        _f("runtime_min", "Runtime", "C"),
        _f("imdb_rating", "IMDb Rating", "CS"),
        _f("imdb_series_rating", "IMDb Show Rating", "CS"),
        _f("release_date", "Release Date", "CSM"),
        _f("ep_total", "Total Episodes", "CSM"),
        _f("genre_main", "Genre Main", "CS"),
        _f("genre_sub", "Genre Sub", "CS"),
        _f(*COVER, "CS"),
        _f("original_source", "Original Source", "C"),
        _f(*MAIN_SOURCES, "CS"),
        _f(*REFERENCE_SOURCES, "C"),
        _f("imdb_link", "IMDb Link", "CSM"),
    ),
    "cartoon": (
        _f("cartoon_name_cn", "Name CN", "CSM"),
        _f("cartoon_name_en", "Name EN", "CS"),
        _f(*FRANCHISE, "CSM"),
        _f("is_main", "Main / Spinoff", "CSM"),
        _f("season_part", "Season", "CSM", NOT_A_MOVIE),
        _f("airing_type", "Airing Type", "CSM"),
        _f("airing_status", "Airing Status", "CSM"),
        _f("runtime_min", "Runtime", "C"),
        _f("imdb_rating", "IMDb Rating", "CS"),
        _f("imdb_series_rating", "IMDb Show Rating", "CS"),
        _f("release_date", "Release Date", "CSM"),
        _f("ep_total", "Total Episodes", "CSM"),
        _f("genre_main", "Genre Main", "CS"),
        _f("genre_sub", "Genre Sub", "CS"),
        _f(*COVER, "CS"),
        _f("original_source", "Original Source", "C"),
        _f(*MAIN_SOURCES, "CS"),
        _f(*REFERENCE_SOURCES, "C"),
        _f("imdb_link", "IMDb Link", "CSM"),
    ),
    "manga": (
        _f("manga_name_cn", "Name CN", "CTSM"),
        _f("manga_name_en", "Name EN", "CTS"),
        _f("manga_name_jp", "Name JP", "CTS", _value_is("region", "日漫", text="region 日漫")),
        _f(*FRANCHISE, "CTSM"),
        _f("serialization_status", "Serialization Status", "CTSM"),
        _f("region", "Region", "CTSM"),
        _f("is_main", "Main / Spinoff", "CTSM"),
        _f("mal_rating", "MAL Rating", "CTS"),
        _f("mal_rank", "MAL Rank", "CTS"),
        _f("anilist_rating", "AniList Rating", "CT"),
        _f("anilist_rank", "AniList Rank", "CT"),
        _f("anilist_popularity_rank", "AniList Popularity Rank", "CT"),
        _f("release_date", "Release Date", "CTSM"),
        _f("end_date", "End Date", "C"),
        _f("ch_total", "Ch Total", "CSM"),
        _f("vol_total", "Vol Total", "CS"),
        _f("author_plot", "Author (Plot)", "CTS"),
        _f("author_draw", "Author (Art)", "CTS"),
        _f("publisher_tw", "Publisher TW", "CTS"),
        _f("genre_main", "Genre Main", "CTS"),
        _f("genre_sub", "Genre Sub", "CTS"),
        _f("serialization_platform", "Serialization Platform", "CT"),
        _f(*CAST, "CT"),
        _f(*COVER, "CTS"),
        _f(*MAIN_SOURCES, "CTS"),
        _f(*REFERENCE_SOURCES, "CT"),
        _f("mal_link", "MAL Link", "CTSM"),
    ),
    "book": (
        _f("book_name_cn", "Name CN", "CTSM"),
        _f("book_name_en", "Name EN", "CTS"),
        _f("book_name_jp", "Name JP", "CTS", _value_is("region", "日本", text="region 日本")),
        _f(*FRANCHISE, "CTSM"),
        _f("region", "Region", "CTSM"),
        _f("type", "Type", "CTSM"),
        _f("is_main", "Main / Spinoff", "CTSM"),
        _f("serialization_status", "Serialization Status", "CTSM"),
        _f("release_date_jp", "Release Date JP", "CTSM"),
        _f("release_date_tw", "Release Date TW", "CT"),
        _f("end_date", "End Date", "C"),
        _f("ch_total", "Ch Total", "C", BOOK_CHAPTERS),
        _f("arc_total", "Arc Total", "C", BOOK_CHAPTERS),
        _f("vol_total_original", "Total Volumes JP / KR", "CSM", BOOK_VOLUMES),
        _f("vol_total_tw", "Vol Total TW", "C", BOOK_VOLUMES),
        _f("author", "Author", "CTS"),
        _f("illustrator", "Illustrator", "CTS"),
        _f("publisher_tw", "Publisher TW", "CTS"),
        _f("genre_main", "Genre Main", "CTS"),
        _f("genre_sub", "Genre Sub", "CTS"),
        _f("serialization_platform", "Serialization Platform", "CT"),
        _f(*CAST, "CT"),
        _f("units", "Units", "CT"),
        _f(*COVER, "CTS"),
        _f(*MAIN_SOURCES, "CTS"),
        _f(*REFERENCE_SOURCES, "CT"),
        _f("mal_link", "MAL Link", "CTSM", _value_is("type", "輕小說", text="type 輕小說")),
        _f(
            "openlibrary_link", "Open Library Link", "CT",
            _value_is_not("type", "輕小說", "網路小說", text="type not 輕小說 or 網路小說"),
        ),
    ),
    "comic": (
        _f("comic_name_cn", "Name CN", "CTSM"),
        _f("comic_name_en", "Name EN", "CTS"),
        _f(*FRANCHISE, "CTSM"),
        _f("comic_type", "Comic Type", "CTSM"),
        _f("volume_label", "Volume Label", "CT"),
        _f("serialization_status", "Serialization Status", "CTSM"),
        _f("read_order", "Read Order", "CT"),
        _f("release_date", "Release Date", "CTSM"),
        _f("end_date", "End Date", "C"),
        _f("issue_total", "Total Issues", "CSM"),
        _f("writer", "Writer", "CTSM"),
        _f("artist", "Artist", "CTS"),
        _f("publisher", "Publisher", "CTS"),
        _f("imprint", "Imprint", "CT"),
        _f("continuity", "Continuity", "CT"),
        _f("era", "Era", "CT"),
        _f("genre_main", "Genre Main", "CT"),
        _f("genre_sub", "Genre Sub", "CT"),
        _f(*COVER, "CTS"),
        _f(*MAIN_SOURCES, "CTS"),
        _f(*REFERENCE_SOURCES, "CT"),
        _f("comicvine_link", "Comic Vine Link", "CTSM"),
    ),
    "game": (
        _f("game_name_cn", "Name CN", "CSM"),
        _f("game_name_en", "Name EN", "CS"),
        _f(*FRANCHISE, "CSM"),
        _f("is_main", "Main / Remake", "CSM"),
        _f("game_type", "Game Type", "CSM"),
        _f("base_game_id", "Base Game", "CSM", BASE_GAME_NEEDED),
        _f("release_status", "Release Status", "CSM"),
        _f("metacritic_score", "Metacritic", "CS"),
        _f("metacritic_user_score", "Metacritic User", "CS"),
        _f("hltb_main", "HLTB Main", "C"),
        _f("hltb_main_extra", "HLTB Main + Extra", "C"),
        _f("hltb_completionist", "HLTB Completionist", "C"),
        _f("price_original_us", "MSRP US", "C"),
        _f("price_original_jp", "MSRP JP", "C"),
        _f("price_original_tw", "MSRP TW", "C"),
        _f("release_date", "Release Date", "CSM"),
        _f("achievements_total", "Achievements Total", "C"),
        _f("studio", "Developer", "CS"),
        _f("publisher", "Publisher", "C"),
        _f("director", "Director", "C"),
        _f("composer", "Composer", "C"),
        _f("game_platform", "Platform", "CS"),
        _f("game_mode", "Mode", "CS"),
        _f("combat_mode", "Combat Mode", "CS"),
        _f("game_genre", "Genre", "CS"),
        _f("game_theme", "Theme", "CS"),
        _f(*COVER, "CS"),
        _f(*REFERENCE_SOURCES, "C"),
        _f("igdb_id", "IGDB ID", "CSM"),
        _f("igdb_link", "IGDB Link", "CSM"),
        _f("steam_link", "Steam Link", "C"),
    ),
    "h-comic": (
        _f("h_comic_name_cn", "Name CN", "CSM"),
        _f("h_comic_name_en", "Name EN", "C"),
        _f("h_comic_name_jp", "Name JP", "CS", H_COMIC_JP),
        _f("h_comic_name_kr", "Name KR", "CS", H_COMIC_KR),
        _f(*FRANCHISE, "CSM"),
        _f("region", "Region", "CSM"),
        _f("serialization_status", "Serialization Status", "CSM"),
        _f("originality", "Originality", "CS", H_COMIC_JP),
        _f("animation_status", "Animation Status", "C", H_COMIC_JP),
        _f("release_date", "Release Date", "CS"),
        _f("end_date", "End Date", "C"),
        _f("page_total", "Page Total", "CS", H_COMIC_JP),
        _f("ch_total", "Chapter Total", "CS", H_COMIC_KR),
        _f("club", "Club", "C"),
        _f("illustrator", "繪師", "C"),
        _f("author", "Author", "C", H_COMIC_KR),
        _f("h_genre_plot", "Genre Plot", "CS"),
        _f("h_genre_appearance", "Genre Appearance", "CS"),
        _f("h_genre_relation", "Genre Relation", "CS"),
        _f("original_source", "Official Source", "CSM", H_COMIC_KR),
        _f(*CONTENT_LABELS, "CSM"),
        _f(*CAST, "C"),
        _f(*COVER, "CS"),
        _f(*MAIN_SOURCES, "CS"),
        _f(*REFERENCE_SOURCES, "C"),
    ),
    "h-game": (
        _f("h_game_name_cn", "Name CN", "CSM"),
        _f("h_game_name_en", "Name EN", "CS"),
        _f("h_game_name_jp", "Name JP", "CS"),
        _f(*FRANCHISE, "CSM"),
        _f("is_main", "Main / Remake", "CSM"),
        _f("game_type", "Game Type", "CSM"),
        _f("base_game_id", "Base Game", "CSM", BASE_GAME_NEEDED),
        _f("release_status", "Release Status", "CSM"),
        _f("playstyle", "Play Style", "C"),
        _f("series_number", "Series Number", "CS"),
        _f("language_availability", "Language", "CS"),
        _f("platform", "Platform", "CS"),
        _f("hltb_main", "HLTB Main", "C"),
        _f("hltb_main_extra", "HLTB Main + Extra", "C"),
        _f("hltb_completionist", "HLTB Completionist", "C"),
        _f("art_style", "Art Style", "CS"),
        _f("h_art_style", "H 演出 Art Style", "CS"),
        _f("h_presentation", "H 演出形式", "CS"),
        _f("dialogue_audio", "Dialogue Audio", "C"),
        _f("sound_effect", "Sound Effect", "C"),
        _f("price_original_us", "MSRP US", "C"),
        _f("price_original_jp", "MSRP JP", "C"),
        _f("price_original_tw", "MSRP TW", "C"),
        _f("release_date", "Release Date", "CS"),
        _f("achievements_total", "Achievements Total", "C"),
        _f("studio", "Developer", "CS"),
        _f("h_game_genre", "Genre", "CS"),
        _f("h_game_theme", "Theme", "CS"),
        _f("h_genre_plot", "Genre Plot", "CS"),
        _f("h_genre_appearance", "Genre Appearance", "CS"),
        _f("h_genre_relation", "Genre Relation", "CS"),
        _f(*CONTENT_LABELS, "CSM"),
        _f(*COVER, "CS"),
        _f(*REFERENCE_SOURCES, "C"),
        _f("steam_link", "Steam Link", "C"),
        _f("dlsite_link_jp", "DLsite Link JP", "CSM"),
        _f("dlsite_link_tw", "DLsite Link TW", "C"),
    ),
    "hentai": (
        _f("hentai_name_cn", "Name CN", "CSM"),
        _f("hentai_name_en", "Name EN", "CS"),
        _f("hentai_name_jp", "Name JP", "CS"),
        _f(*FRANCHISE, "CSM"),
        _f("airing_status", "Airing Status", "CSM"),
        _f("source_material", "Source Material", "CS"),
        _f("originality", "Originality", "CS"),
        _f("series_number", "Series Number", "CSM"),
        _f("release_date", "Release Date", "CSM"),
        _f("ep_total", "Total Episodes", "CSM"),
        _f("studio", "Studio", "CS"),
        _f("director", "Director", "CS"),
        _f("author", "Author", "C"),
        _f("h_genre_plot", "Genre Plot", "CS"),
        _f("h_genre_appearance", "Genre Appearance", "CS"),
        _f("h_genre_relation", "Genre Relation", "CS"),
        _f(*CONTENT_LABELS, "CSM"),
        _f(*CAST, "C"),
        _f(*COVER, "CS"),
        _f(*MAIN_SOURCES, "CS"),
        _f(*REFERENCE_SOURCES, "C"),
        _f("mal_link", "MAL Link", "CSM"),
    ),
}

# The keys that are not a column of the type's own table: read off another
# table by load_values.
_SOURCE_KEYS = {
    "main_sources": "access",
    "reference_sources": "reference",
}
_ROW_KEYS = frozenset({*_SOURCE_KEYS, "cast", "units", "content_labels"})


class UnknownMarkField(ValueError):
    """A mark names a field the media type's table does not have."""


def table_for(media_type: str) -> tuple[FieldRule, ...]:
    return FIELD_TABLES[media_type]


def type_tiers(media_type: str) -> tuple[str, ...]:
    """The tiers this media type can show, highest first."""
    return tuple(
        tier for tier in TIERS
        if tier != TEMPORARILY_COMPLETE or media_type in TEMPORARY_TYPES
    )


def condition_fields(media_type: str) -> tuple[str, ...]:
    """Every key a condition of this type's table reads, plus the status
    Temporarily complete reads - what a preview must be sent to judge them."""
    keys = {
        key
        for rule in FIELD_TABLES[media_type]
        if rule.condition
        for key in rule.condition.fields
    }
    if media_type in TEMPORARY_TYPES:
        keys.add("serialization_status")
    return tuple(sorted(keys))


def is_unfilled(key: str, value) -> bool:
    """A field that needs a value or a mark: None, a blank string, an empty
    collection, or a date short of a day. 0 is a value."""
    return release_date.is_unfilled(key, value)


def marked_fields(marks: Optional[Mapping]) -> frozenset[str]:
    """The keys a field-marks value marks Does not exist."""
    if not marks:
        return frozenset()
    return frozenset(k for k, v in marks.items() if v == DOES_NOT_EXIST)


# ---------------------------------------------------------------------------
# Loading what a stored media entry holds
# ---------------------------------------------------------------------------


def _link_keys(media_type: str) -> dict[tuple[str, str], str]:
    """
    {("credit"|"tag", role or field): field key} for the type's table.

    A credit or tag is keyed as the edit form keys it: by its legacy header
    (sheet_column_for) where the form uses that - anime's composer is
    `music` - and by its own key where the form does, which is TV Show's and
    Cartoon's `original_source` (served as `source_official`).
    """
    wanted = {rule.key for rule in FIELD_TABLES[media_type]}
    keys = {}
    links = [("credit", r.key) for r in credit_roles_for(media_type)]
    links += [("tag", f.key) for f in tag_fields_for(media_type)]
    for kind, link in links:
        for key in (link, sheet_column_for(media_type, link)):
            if key in wanted:
                keys[(kind, link)] = key
                break
    return keys


def mark_key(media_type: str, kind: str, link: str) -> Optional[str]:
    """The field key a credit role or tag field is marked under on this
    type's table (_link_keys), or None when the table does not list it."""
    if media_type not in FIELD_TABLES:
        return None
    return _link_keys(media_type).get((kind, link))


def load_values(db: Session, media_type: str, entries: Iterable) -> dict[UUID, dict]:
    """
    {system_id: {field key: value}} for stored media entries of one type, in
    a fixed number of queries whatever the number of entries.

    A column key holds the column's value; a credit, tag or row key holds a
    non-empty list when the media entry has any and an empty one otherwise.
    Read from the catalogue as stored, not through any viewer's hiding: the
    tier is a fact about the media entry, not about who is looking.
    """
    entries = list(entries)
    if not entries:
        return {}
    rules = FIELD_TABLES[media_type]
    ids = [e.system_id for e in entries]
    values: dict[UUID, dict] = {}
    for entry in entries:
        row = {}
        for rule in rules:
            if rule.key not in _ROW_KEYS:
                row[rule.key] = getattr(entry, rule.key, None)
        for key in condition_fields(media_type):
            row.setdefault(key, getattr(entry, key, None))
        values[entry.system_id] = row

    link_keys = _link_keys(media_type)
    roles = [role for (kind, role) in link_keys if kind == "credit"]
    fields = [field for (kind, field) in link_keys if kind == "tag"]
    present: dict[UUID, set[str]] = {i: set() for i in ids}
    if roles:
        for media_id, role in (
            db.query(models.MediaCredit.media_id, models.MediaCredit.role)
            .filter(models.MediaCredit.media_id.in_(ids), models.MediaCredit.role.in_(roles))
            .distinct()
        ):
            present[media_id].add(link_keys[("credit", role)])
    if fields:
        for media_id, field in (
            db.query(models.MediaTag.media_id, models.MediaTag.field)
            .filter(models.MediaTag.media_id.in_(ids), models.MediaTag.field.in_(fields))
            .distinct()
        ):
            present[media_id].add(link_keys[("tag", field)])
    wanted = {rule.key for rule in rules}
    if wanted & set(_SOURCE_KEYS):
        kinds = {kind: key for key, kind in _SOURCE_KEYS.items()}
        for media_id, kind in (
            db.query(models.MediaSource.media_id, models.MediaSource.kind)
            .filter(
                models.MediaSource.media_id.in_(ids),
                models.MediaSource.bucket == "main",
                models.MediaSource.kind.in_(list(kinds)),
            )
            .distinct()
        ):
            present[media_id].add(kinds[kind])
    if "cast" in wanted:
        for (entry_id,) in (
            db.query(models.CharacterCasting.entry_id)
            .filter(
                models.CharacterCasting.media_type == media_type,
                models.CharacterCasting.entry_id.in_(ids),
            )
            .distinct()
        ):
            present[entry_id].add("cast")
    if "units" in wanted:
        for (book_id,) in (
            db.query(models.BookUnit.book_id)
            .filter(models.BookUnit.book_id.in_(ids))
            .distinct()
        ):
            present[book_id].add("units")
    if "content_labels" in wanted:
        for (media_id,) in (
            db.query(models.MediaContentLabel.media_id)
            .filter(models.MediaContentLabel.media_id.in_(ids))
            .distinct()
        ):
            present[media_id].add("content_labels")

    row_keys = [key for key in link_keys.values()] + [k for k in _ROW_KEYS if k in wanted]
    for entry_id, row in values.items():
        for key in row_keys:
            row[key] = [key] if key in present[entry_id] else []
    return values


# ---------------------------------------------------------------------------
# The tier
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Completeness:
    media_type: str
    tier: str
    # {tier: [field keys it still needs]}, for every tier the type can show
    # bar Incomplete. Temporarily complete is present only while it applies.
    missing: dict[str, list[str]]
    marks: frozenset[str]
    values: Mapping

    def as_dict(self) -> dict:
        rules = FIELD_TABLES[self.media_type]
        return {
            "media_type": self.media_type,
            "tier": self.tier,
            "tiers": list(type_tiers(self.media_type)),
            "missing": self.missing,
            "marks": sorted(self.marks),
            "fields": [
                {
                    "key": rule.key,
                    "label": rule.label,
                    "tiers": list(rule.tiers),
                    "condition": rule.condition.text if rule.condition else None,
                    "applies": rule.applies(self.values),
                    "filled": not is_unfilled(rule.key, self.values.get(rule.key)),
                    "lacks_day": release_date.lacks_day(
                        rule.key, self.values.get(rule.key)
                    ),
                    "marked": rule.key in self.marks,
                }
                for rule in rules
            ],
            "condition_fields": list(condition_fields(self.media_type)),
        }


def temporarily_complete_applies(media_type: str, values: Mapping) -> bool:
    return (
        media_type in TEMPORARY_TYPES
        and values.get("serialization_status") in ONGOING_STATUSES
    )


def compute(media_type: str, values: Mapping, marks: Optional[Mapping] = None) -> Completeness:
    """The tier `values` reach under `marks`, and what each tier still needs."""
    marked = marked_fields(marks)
    missing: dict[str, list[str]] = {}
    for tier in FIELD_TIERS:
        if tier == TEMPORARILY_COMPLETE and not temporarily_complete_applies(media_type, values):
            continue
        missing[tier] = [
            rule.key
            for rule in FIELD_TABLES[media_type]
            if tier in rule.tiers
            and rule.applies(values)
            and is_unfilled(rule.key, values.get(rule.key))
            and rule.key not in marked
        ]
    tier = next((t for t in FIELD_TIERS if t in missing and not missing[t]), INCOMPLETE)
    return Completeness(media_type, tier, missing, marked, values)


def entry_completeness(db: Session, media_type: str, entry) -> Completeness:
    values = load_values(db, media_type, [entry])[entry.system_id]
    return compute(media_type, values, entry.field_marks)


def preview_completeness(
    db: Session, media_type: str, entry, sent: Mapping, marks: Mapping
) -> Completeness:
    """
    The tier the media entry would reach if the edit form saved `sent` with
    `marks`. A key the form did not send keeps its stored value; a key the
    type's table and conditions do not read is ignored.
    """
    values = dict(load_values(db, media_type, [entry])[entry.system_id])
    readable = {rule.key for rule in FIELD_TABLES[media_type]} | set(
        condition_fields(media_type)
    )
    for key, value in sent.items():
        if key in readable:
            values[key] = value
    return compute(media_type, values, marks)


# ---------------------------------------------------------------------------
# The marks
# ---------------------------------------------------------------------------


def checked_marks(media_type: str, fields: Iterable[str]) -> dict[str, str]:
    """A field-marks value for `fields`, refusing any key outside the table."""
    known = {rule.key for rule in FIELD_TABLES[media_type]}
    fields = list(dict.fromkeys(fields))
    unknown = [f for f in fields if f not in known]
    if unknown:
        raise UnknownMarkField(
            f"No such field on {MEDIA_TABLES[media_type].label}: {', '.join(unknown)}"
        )
    return {f: DOES_NOT_EXIST for f in fields}


def _stored(marks: dict[str, str]) -> Optional[dict[str, str]]:
    """NULL rather than {} for an entry with no marks, so the sheet cell is blank."""
    return dict(sorted(marks.items())) or None


def set_marks(db: Session, media_type: str, entry, fields: Iterable[str]) -> Completeness:
    """Replace the media entry's marks with `fields`, less any that hold a
    value - a date short of a day is not one, so its mark is kept."""
    marks = checked_marks(media_type, fields)
    values = load_values(db, media_type, [entry])[entry.system_id]
    kept = {k: v for k, v in marks.items() if is_unfilled(k, values.get(k))}
    entry.field_marks = _stored(kept)
    return compute(media_type, values, kept)


def clear_filled_marks(db: Session, media_type: str, entry) -> None:
    """
    Drop every mark whose field now holds a value - typed on Save, written by
    Fill or Replace. A date short of a day keeps its mark; a complete one
    drops it. A no-op, with no query, for a media entry with no marks
    and for a type that has no table (studio, person, character).
    """
    if media_type not in FIELD_TABLES or not getattr(entry, "field_marks", None):
        return
    db.flush()
    values = load_values(db, media_type, [entry])[entry.system_id]
    kept = {
        k: v for k, v in entry.field_marks.items()
        if v == DOES_NOT_EXIST and is_unfilled(k, values.get(k))
    }
    if kept != entry.field_marks:
        entry.field_marks = _stored(kept)


@contextmanager
def marked_fields_kept(db: Session, media_type: str, entry) -> Iterator[None]:
    """
    Around a Fill, Replace or Autofill fetch: whatever the fetch wrote into a
    field marked Does not exist is undone when it ends, so a marked field is
    never written (R3, D4). A marked column gets its value back - None, or
    the partial date a "No day" mark stands on - and credits, tags and source
    rows the fetch added under a marked key are deleted. Cast, units and
    content labels are not written by any fetch. A no-op for a media entry
    with no marks and for a type with no table (studio, person, character).
    """
    marks = (
        marked_fields(getattr(entry, "field_marks", None))
        if media_type in FIELD_TABLES
        else frozenset()
    )
    if not marks:
        yield
        return

    links = {
        link: key for link, key in _link_keys(media_type).items() if key in marks
    }
    # Every other marked key is an attribute of the media entry: a column, or
    # one the media supertable carries (the cover, through its proxy).
    kept = {
        key: getattr(entry, key)
        for key in marks
        if key not in _ROW_KEYS and key not in links.values() and hasattr(entry, key)
    }
    sources = [kind for key, kind in _SOURCE_KEYS.items() if key in marks]
    before = _marked_rows(db, entry.system_id, links, sources)

    yield

    for key, value in kept.items():
        if getattr(entry, key) != value:
            setattr(entry, key, value)
    added = _marked_rows(db, entry.system_id, links, sources) - before
    for model, row_id in added:
        db.query(model).filter(model.system_id == row_id).delete(
            synchronize_session=False
        )
    if added:
        db.flush()


def _marked_rows(db: Session, media_id, links: dict, source_kinds: list) -> set:
    """(model, system_id) of every credit, tag and main-bucket source row the
    media entry holds under the marked keys."""
    rows: set = set()
    roles = [link for (kind, link) in links if kind == "credit"]
    fields = [link for (kind, link) in links if kind == "tag"]
    db.flush()
    if roles:
        rows |= {
            (models.MediaCredit, i)
            for (i,) in db.query(models.MediaCredit.system_id).filter(
                models.MediaCredit.media_id == media_id,
                models.MediaCredit.role.in_(roles),
            )
        }
    if fields:
        rows |= {
            (models.MediaTag, i)
            for (i,) in db.query(models.MediaTag.system_id).filter(
                models.MediaTag.media_id == media_id,
                models.MediaTag.field.in_(fields),
            )
        }
    if source_kinds:
        rows |= {
            (models.MediaSource, i)
            for (i,) in db.query(models.MediaSource.system_id).filter(
                models.MediaSource.media_id == media_id,
                models.MediaSource.bucket == "main",
                models.MediaSource.kind.in_(source_kinds),
            )
        }
    return rows


# ---------------------------------------------------------------------------
# The Control Center list
# ---------------------------------------------------------------------------


# The order the list shows its tiers in, as R3 names them. Ranking is
# TIER_RANK's: Temporarily complete still ranks above Sufficient.
LIST_TIERS: tuple[str, ...] = (COMPLETE, SUFFICIENT, TEMPORARILY_COMPLETE, MINIMUM, INCOMPLETE)


def tier_row(media_type: str, entry, values: Mapping, result: Completeness) -> dict:
    """
    One media entry as the list shows it: its tier, and for every tier above
    it - ranked by TIER_RANK, listed in LIST_TIERS order - the fields it still
    needs, a date short of a day flagged `lacks_day`. A Complete media entry
    needs none.
    """
    labels = {rule.key: rule.label for rule in FIELD_TABLES[media_type]}
    return {
        "system_id": str(entry.system_id),
        "public_id": entry.public_id,
        "media_type": media_type,
        "name": entry.display_name,
        "tier": result.tier,
        "needs": [
            {
                "tier": tier,
                "fields": [
                    {
                        "key": key,
                        "label": labels[key],
                        "lacks_day": release_date.lacks_day(key, values.get(key)),
                    }
                    for key in result.missing[tier]
                ],
            }
            for tier in LIST_TIERS
            if tier in result.missing and TIER_RANK[tier] > TIER_RANK[result.tier]
        ],
        "marks": sorted(result.marks),
    }


def entry_tier_row(db: Session, media_type: str, entry) -> dict:
    """tier_row for one stored media entry: the list's row, recomputed."""
    values = load_values(db, media_type, [entry])[entry.system_id]
    return tier_row(media_type, entry, values, compute(media_type, values, entry.field_marks))


def find_entries_by_tier(
    db: Session, hidden_types: Iterable[str] = (), media_type: Optional[str] = None
) -> dict:
    """
    Every media entry of the twelve types - or of `media_type` alone - by the
    tier it shows: {"counts": {tier: n}, "tiers": {tier: [tier_row, ...]}},
    every tier of LIST_TIERS present, each list sorted by type and then by
    name. A type in `hidden_types` - a gated type the session cannot see - is
    left out entirely, and not counted.
    """
    hidden = set(hidden_types)
    tiers: dict[str, list[dict]] = {tier: [] for tier in LIST_TIERS}
    for key, ref in MEDIA_TABLES.items():
        if key in hidden or (media_type is not None and key != media_type):
            continue
        entries = db.query(ref.model).all()
        values = load_values(db, key, entries)
        for entry in entries:
            result = compute(key, values[entry.system_id], entry.field_marks)
            tiers[result.tier].append(tier_row(key, entry, values[entry.system_id], result))
    for rows in tiers.values():
        rows.sort(key=lambda r: (r["media_type"], (r["name"] or "").casefold()))
    return {"counts": {tier: len(rows) for tier, rows in tiers.items()}, "tiers": tiers}
