"""
Cover-only fetches, for the Control Center's Download missing covers.

Each source here reads one record and writes the entry's cover and nothing
else - no column, no rating, no credit, no reference row - which is what
sets this apart from the autofills: re-downloading a lost file must not
quietly run a Fill. The clients, mappers and download helper are the
autofills' own; only the writes are left out.

`download_missing_cover` walks a type's sources in its cover order and stops
at the first that lands a cover. A source that fails is logged and the next
one is tried. Does not commit.
"""

import logging
from typing import Callable, Optional

from app.services.domain.autofill import (
    autofill_cover_from_steam,
    autofill_cover_from_steam_header,
    autofill_game_cover_from_igdb,
)
from app.services.integrations.comicvine import fetch_comicvine_volume
from app.services.integrations.dlsite import fetch_dlsite_product
from app.services.integrations.image_manager import download_cover_image
from app.services.integrations.imdb import fetch_imdb_data
from app.services.integrations.openlibrary import fetch_openlibrary_work
from app.services.integrations.tenrai import (
    fetch_tenrai_anime_data,
    fetch_tenrai_manga_novel_data,
)
from app.services.integrations.tmdb import fetch_tmdb_tv_season_data
from app.utils.comicvine_utils import map_comicvine_to_comic_data
from app.utils.dlsite_utils import dlsite_product_id_for, map_dlsite_to_h_game_data
from app.utils.imdb_utils import (
    _parse_season_number,
    map_imdb_to_cartoon_data,
    map_imdb_to_movie_data,
    map_imdb_to_tv_show_data,
)
from app.utils.openlibrary_utils import map_openlibrary_to_book_data

logger = logging.getLogger(__name__)


def _tenrai_image(raw: Optional[dict]) -> Optional[str]:
    """The cover url the Tenrai mappers pick: the large webp, the large jpg,
    then the jpg."""
    images = (raw or {}).get("images") or {}
    return (
        (images.get("webp") or {}).get("large_image_url")
        or (images.get("jpg") or {}).get("large_image_url")
        or (images.get("jpg") or {}).get("image_url")
    )


def _mal_anime_url(entry) -> Optional[str]:
    return _tenrai_image(fetch_tenrai_anime_data(entry.mal_id))


def _mal_manga_url(entry) -> Optional[str]:
    return _tenrai_image(fetch_tenrai_manga_novel_data(entry.mal_id))


def _openlibrary_url(entry) -> Optional[str]:
    raw = fetch_openlibrary_work(
        entry.openlibrary_id, want_editions=False, want_authors=False
    )
    return map_openlibrary_to_book_data(raw).get("cover_image_url") if raw else None


def _imdb_film_url(entry) -> Optional[str]:
    result = fetch_imdb_data(entry.imdb_id)
    return map_imdb_to_movie_data(result.get("tmdb_raw"), result.get("omdb_raw")).get(
        "cover_image_url"
    )


def _imdb_season_url(mapper) -> Callable:
    """A season's poster, TMDB's show poster when the season has none - the
    TV show and TV cartoon autofills' cover. OMDb's season listing is for
    ratings, so it is not fetched."""

    def url(entry) -> Optional[str]:
        result = fetch_imdb_data(entry.imdb_id)
        tmdb_raw = result.get("tmdb_raw")
        season_raw = None
        if tmdb_raw and tmdb_raw.get("id"):
            season_raw = fetch_tmdb_tv_season_data(
                tmdb_raw["id"], _parse_season_number(entry.season_part)
            )
        return mapper(tmdb_raw, season_raw, result.get("omdb_raw"), None).get(
            "cover_image_url"
        )

    return url


def _cartoon_url(entry) -> Optional[str]:
    if entry.airing_type == "Movie":
        return _imdb_film_url(entry)
    return _imdb_season_url(map_imdb_to_cartoon_data)(entry)


def _comicvine_url(entry) -> Optional[str]:
    raw = fetch_comicvine_volume(entry.comicvine_id)
    return map_comicvine_to_comic_data(raw).get("cover_image_url") if raw else None


def _dlsite_url(entry) -> Optional[str]:
    raw = fetch_dlsite_product(dlsite_product_id_for(entry))
    return map_dlsite_to_h_game_data(raw).get("cover_image_url") if raw else None


def _from_url(source: str, url_of: Callable) -> Callable:
    """A cover source from a url lookup: downloads what it names."""

    def fetch(entry, owner_type: str) -> None:
        url = url_of(entry)
        if url:
            key = download_cover_image(url, owner_type, str(entry.system_id))
            if key:
                entry.cover_image_file = key

    fetch.source = source
    return fetch


def _game_cover(source: str, autofill: Callable) -> Callable:
    """The game cover autofills are cover-only already."""

    def fetch(entry, owner_type: str) -> None:
        autofill(entry)

    fetch.source = source
    return fetch


def _has(*columns: str) -> Callable:
    return lambda entry: any(getattr(entry, c, None) for c in columns)


_MAL_ANIME = (_has("mal_id"), _from_url("MAL", _mal_anime_url))
_MAL_MANGA = (_has("mal_id"), _from_url("MAL", _mal_manga_url))
_IGDB = (_has("igdb_id"), _game_cover("IGDB", autofill_game_cover_from_igdb))
_STEAM = (_has("steam_appid"), _game_cover("Steam", autofill_cover_from_steam))
_STEAM_HEADER = (_has("steam_appid"), _game_cover("Steam", autofill_cover_from_steam_header))

# owner type -> its cover sources in order, each (has an id for it, fetch).
# The order is each type's Fill cover order.
COVER_SOURCES: dict[str, tuple] = {
    "anime": (_MAL_ANIME,),
    "anime-movie": (_MAL_ANIME,),
    "hentai": (_MAL_ANIME,),
    "manga": (_MAL_MANGA,),
    "h-comic": (_MAL_MANGA,),
    "book": (
        _MAL_MANGA,
        (_has("openlibrary_id"), _from_url("Open Library", _openlibrary_url)),
    ),
    "movie": ((_has("imdb_id"), _from_url("IMDb", _imdb_film_url)),),
    "tv-show": ((_has("imdb_id"), _from_url("IMDb", _imdb_season_url(map_imdb_to_tv_show_data))),),
    "cartoon": (
        (
            lambda e: bool(e.imdb_id) and e.airing_type in ("Movie", "TV"),
            _from_url("IMDb", _cartoon_url),
        ),
    ),
    "comic": ((_has("comicvine_id"), _from_url("Comic Vine", _comicvine_url)),),
    "game": (_IGDB, _STEAM, _STEAM_HEADER),
    "h-game": (
        (lambda e: bool(dlsite_product_id_for(e)), _from_url("DLsite", _dlsite_url)),
        _STEAM,
        _IGDB,
        _STEAM_HEADER,
    ),
}


def has_cover_source(owner_type: str, entry) -> bool:
    """Whether the entry carries an id any of its type's cover sources reads."""
    return any(has(entry) for has, _ in COVER_SOURCES.get(owner_type, ()))


def download_missing_cover(owner_type: str, entry) -> bool:
    """
    Fetch the entry's cover from its type's sources, in order, until one
    lands. The caller has cleared cover_image_file. True when a cover was
    written.
    """
    for has, fetch in COVER_SOURCES.get(owner_type, ()):
        if entry.cover_image_file:
            break
        if not has(entry):
            continue
        try:
            fetch(entry, owner_type)
        except Exception as e:
            logger.error(
                "%s cover download failed for %s %s: %s",
                fetch.source,
                owner_type,
                entry.system_id,
                e,
            )
    return bool(entry.cover_image_file)
