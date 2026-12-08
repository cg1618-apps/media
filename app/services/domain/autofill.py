"""External-source enrichment (MAL / IMDb / Comic Vine) for single entries.

Every autofill swallows its source's failure, so the other sources still run
and what they wrote is kept, and records it with `fetch_failed` for the
runner (app/services/fetch_report.py).

Every date a source writes goes through release_date.fill_date, Fill and
Replace alike: a blank date takes the source's, a date short of a day is
completed by a fuller one that agrees on the year (and the month, when one is
stored), and nothing else is overwritten - no write makes a date less
complete."""

import logging
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session, object_session
from sqlalchemy.orm.exc import UnmappedInstanceError
from tenacity import RetryError

from app.config import settings
from app.database import get_taipei_now
from app.models import (
    Anime,
    AnimeMovies,
    Book,
    Cartoon,
    Character,
    Comic,
    Manga,
    Movies,
    Person,
    Studio,
    TVShows,
)
from app.services.domain.aliases import needs_source_values, record_source_values
from app.services.domain.anime_movie import sync_ona_release_date
from app.services.domain.completeness import marked_fields
from app.services.domain.credits import (
    credit_names,
    fill_credits_by_name,
    fill_igdb_company_credits,
    fill_mal_credits,
    replace_credits,
)
from app.services.fetch_report import fetch_failed, fetch_warning
from app.services.integrations.anilist import AniListUnavailable, anilist_record
from app.services.integrations.comicvine import LimitUsedUp as ComicVineLimitUsedUp
from app.services.integrations.comicvine import RecordNotFound as ComicVineNotFound
from app.services.integrations.comicvine import fetch_comicvine_volume
from app.services.integrations.dlsite import RecordNotFound as DLsiteNotFound
from app.services.integrations.dlsite import fetch_dlsite_product
from app.services.integrations.hltb import HLTBUnavailable, find_hltb_game
from app.services.integrations.igdb import RecordNotFound as IGDBNotFound
from app.services.integrations.igdb import (
    fetch_igdb_company,
    fetch_igdb_company_id_by_slug,
    fetch_igdb_game,
    fetch_igdb_id_by_slug,
)
from app.services.integrations.image_manager import (
    cover_needs_download,
    download_cover_image,
    download_stem,
)
from app.services.integrations.imdb import (
    fetch_omdb_season,
    fetch_omdb_title,
    fetch_tmdb_season,
    fetch_tmdb_title,
)
from app.services.integrations.openlibrary import RecordNotFound as OpenLibraryNotFound
from app.services.integrations.openlibrary import fetch_openlibrary_work
from app.services.integrations.steam import LimitUsedUp as SteamLimitUsedUp
from app.services.integrations.steam import RecordNotFound as SteamNotFound
from app.services.integrations.steam import (
    fetch_owned_games,
    fetch_player_achievements,
    fetch_steam_appdetails,
    fetch_steam_library_capsule_url,
    web_api_configured,
)
from app.services.integrations.tenrai import RecordNotFound as MalNotFound
from app.services.integrations.tenrai import (
    fetch_tenrai_anime_data,
    fetch_tenrai_character_data,
    fetch_tenrai_manga_novel_data,
    fetch_tenrai_person_data,
    fetch_tenrai_producer_data,
)
from app.services.integrations.tmdb import fetch_tmdb_person_data
from app.utils.anilist_utils import map_anilist_record
from app.utils.comicvine_utils import map_comicvine_to_comic_data
from app.utils.constants import ANIME_MOVIE_RELEASE_TYPE_DEFAULT, H_COMIC_REGION_KR
from app.utils.credit_roles import CREDIT_ROLES
from app.utils.dlsite_utils import dlsite_product_id_for, map_dlsite_to_h_game_data
from app.utils.hltb_utils import hltb_game_id_from_link, hltb_link_for, hltb_times
from app.utils.igdb_utils import (
    igdb_company_slug,
    igdb_slug,
    map_igdb_to_company_data,
    map_igdb_to_game_data,
)
from app.utils.imdb_utils import (
    _derive_tv_season_airing_status,
    _parse_season_number,
    map_imdb_to_tv_show_data,
)
from app.utils.name_normalize import names_of, split_names
from app.utils.omdb_utils import map_omdb_to_movie_data, map_omdb_to_tv_data
from app.utils.openlibrary_utils import map_openlibrary_to_book_data
from app.utils.release_date import (
    MEDIA_DATE_FIELDS,
    fill_date,
    is_complete,
    is_unfilled,
)
from app.utils.steam_utils import (
    REGIONS,
    map_steam_to_game_data,
    steam_header_image_url,
)
from app.utils.tenrai_utils import (
    anime_release_date_tw,
    anime_runtime_min,
    map_tenrai_credits,
    map_tenrai_source_values,
    map_tenrai_to_anime_data,
    map_tenrai_to_anime_movie_data,
    map_tenrai_to_book_data,
    map_tenrai_to_character_data,
    map_tenrai_to_manga_data,
    map_tenrai_to_person_data,
    map_tenrai_to_studio_data,
)
from app.utils.tmdb_utils import (
    map_tmdb_episode_to_entry_data,
    map_tmdb_movie_to_entry_data,
    map_tmdb_source_values,
    map_tmdb_to_movie_data,
    map_tmdb_to_person_data,
)

logger = logging.getLogger(__name__)

# The warnings a used-up rate limit leaves on a media entry (D4).
COMICVINE_USED_UP = "hourly request limit used up; skipped"
STEAM_USED_UP = "storefront limit used up; skipped"


def _fetch_mal(fetch, mal_id):
    """
    One Tenrai record through `fetch`, or None - reported as a MAL failure
    when the entry's id fetched nothing: "no such record" for a 404,
    "unavailable" for a server error or spent retries. Any other exception
    propagates to the autofill's own handler.
    """
    try:
        raw_data = fetch(mal_id)
    except MalNotFound:
        logger.warning("MAL has no record %s", mal_id)
        fetch_failed("MAL", "no such record")
        return None
    except RetryError as e:
        logger.error("MAL fetch for %s gave up: %s", mal_id, e)
        fetch_failed("MAL", "unavailable")
        return None
    if not raw_data:
        fetch_failed("MAL", "unavailable")
        return None
    return raw_data


def _write_tenrai_reference_rows(db, media_type: str, entry, j_data) -> None:
    """
    Tenrai's Official site and Twitter links, as media_source reference rows,
    fill-only. Manga's and book's mappers carry the Twitter link alone, so
    they get no Official site row; h-comic writes neither.

    They used to be the `official_link` / `twitter_link` columns. `db` is
    optional only so the pure-mapping unit tests can call the autofills
    without a session; every real call site passes one.
    """
    if db is None:
        return
    from app.services.domain.sources import upsert_main_source
    from app.utils.source_fields import OFFICIAL_SITE_VALUE, TWITTER_VALUE

    for value, key in (
        (OFFICIAL_SITE_VALUE, "official_link"),
        (TWITTER_VALUE, "twitter_link"),
    ):
        upsert_main_source(
            db, entry.system_id, "reference", value, j_data.get(key)
        )


def _record_mal_values(db, media_type: str, entry, raw_data, additive: bool) -> None:
    """
    MAL's genres, explicit genres and themes, recorded against the entry and
    tagged through the alias layer (record_source_values): only blank fields
    in Fill (`additive` False), added beside what is there in Replace.
    """
    record_source_values(
        db, entry, media_type, "mal", map_tenrai_source_values(raw_data),
        additive=additive,
    )


def _write_mal_credits(db, media_type: str, entry, raw_data) -> None:
    """
    MAL's studios (anime, anime movie) or authors and illustrators (manga,
    book), credited into each role the entry has no credits for; a credited
    row MAL names by name is given MAL's id. See credits.fill_mal_credits.
    Skipped without a session, like the reference rows.
    """
    if db is None:
        return
    for role, items in map_tenrai_credits(media_type, raw_data).items():
        fill_mal_credits(db, media_type, entry.system_id, role, items)


# The three AniList columns, identical on anime, anime_movies, manga and
# book - checked against all four models, not inferred from one.
_ANILIST_COLUMNS = ("anilist_rating", "anilist_rank", "anilist_popularity_rank")


def autofill_from_anilist(
    entry, anilist_type: str, db: Session = None, overwrite: bool = True
) -> None:
    """
    AniList's score and two all-time ranks for one entry, plus its own link.

    One function for all four media types: they carry the same three columns
    and differ only in which AniList type they query, so four copies would be
    four places to fix one bug.

    Reads through the run-scoped cache, so a bulk run has already fetched this
    entry in a block of 50. The single-entry Replace primes nothing, and
    anilist_record falls back to a one-id fetch there. A failed fetch - the
    block's or the one-id one - is reported; no record is not a failure.

    All three columns are overwrite fields under Replace (`overwrite`, the
    default) - a score and a rank drift, which is what Replace is for - and
    fill-only under Fill (`overwrite=False`). Either way a None NEVER
    overwrites a real value: an idMal can resolve to a stub record carrying
    nulls, and without the per-value guard a Replace would blank a good
    score with it.
    """
    mal_id = entry.mal_id
    if not mal_id:
        return

    try:
        mapped = map_anilist_record(anilist_record(mal_id, anilist_type))

        for column in _ANILIST_COLUMNS:
            value = mapped.get(column)
            if value is None:
                continue
            if overwrite or getattr(entry, column, None) is None:
                setattr(entry, column, value)

        if db is not None and mapped.get("anilist_link"):
            from app.services.domain.sources import upsert_main_source
            from app.utils.source_fields import ANILIST_VALUE

            upsert_main_source(
                db, entry.system_id, "reference", ANILIST_VALUE,
                mapped["anilist_link"],
            )

    except AniListUnavailable:
        logger.warning(
            "AniList unavailable for %s %s (MAL %s)",
            type(entry).__name__,
            entry.system_id,
            mal_id,
        )
        fetch_failed("AniList", "unavailable")
    except Exception as e:
        logger.error(
            "AniList Autofill failed for %s %s (MAL %s): %s",
            type(entry).__name__,
            entry.system_id,
            mal_id,
            e,
        )
        fetch_failed("AniList", str(e))


def autofill_anime_from_mal(
    anime: Anime,
    force_replace_ratings: bool = True,
    db: Session = None,
    additive_tags: bool = True,
) -> None:
    """
    Dedicated logic to fetch MAL data via Tenrai and enrich a single Anime entry.
    Fills empty fields and overwrites ratings/rankings if instructed.
    MAL's genres and themes go through the alias layer (_record_mal_values):
    `additive_tags` False is Fill's blank-fields-only rule.
    """
    mal_id = anime.mal_id
    if not mal_id:
        return

    anime.mal_id = mal_id

    try:
        # MAL Fetch Anime and Anime Movies
        raw_data = _fetch_mal(fetch_tenrai_anime_data, mal_id)
        if raw_data is None:
            return

        # MAL Conversion for Anime
        j_data = map_tenrai_to_anime_data(raw_data)

        # Fill Missing Data
        if anime.airing_type is None:
            anime.airing_type = j_data.get("airing_type")
        if anime.airing_status is None:
            anime.airing_status = j_data.get("airing_status")
        if anime.release_season is None:
            anime.release_season = j_data.get("release_season")
        fill_date(anime, "release_date_jp", j_data.get("release_date_jp"))
        # TW takes MAL's date too, except on an entry typed Movie: the entry's
        # own airing type decides (just filled above when it was empty).
        fill_date(
            anime, "release_date_tw",
            anime_release_date_tw(j_data.get("release_date_jp"), anime.airing_type),
        )
        if anime.ep_total is None:
            anime.ep_total = j_data.get("ep_total")
        # The runtime band skips a Movie, decided by the entry's type too.
        if anime.runtime_min is None:
            anime.runtime_min = anime_runtime_min(
                raw_data.get("duration"), anime.airing_type
            )
        _write_tenrai_reference_rows(db, "anime", anime, j_data)
        _write_mal_credits(db, "anime", anime, raw_data)
        _record_mal_values(db, "anime", anime, raw_data, additive_tags)

        # Overwrite Ratings
        if force_replace_ratings or anime.mal_rating is None:
            anime.mal_rating = (
                j_data.get("mal_rating")
                if j_data.get("mal_rating")
                else anime.mal_rating
            )
        if force_replace_ratings or anime.mal_rank is None:
            anime.mal_rank = (
                str(j_data.get("mal_rank"))
                if j_data.get("mal_rank")
                else anime.mal_rank
            )

        # Conditionally Download Cover Image
        if (
            cover_needs_download(anime.cover_image_file, "anime", str(anime.system_id))
            and j_data.get("cover_image_url")
        ):
            key = _download_cover(anime, "anime", j_data.get("cover_image_url"))
            if key:
                anime.cover_image_file = key

    except Exception as e:
        logger.error("MAL Autofill failed for Anime ID %s (MAL %s): %s", anime.system_id, mal_id, e)
        fetch_failed("MAL", str(e))


def autofill_hentai_from_mal(hentai, db: Session = None) -> None:
    """
    Fetches Tenrai data for a single hentai entry. Does not commit - caller is
    responsible.

    airing_status, release_date, ep_total, the cover, and the Official site
    and Twitter reference rows - each under anime's rule: the three columns
    and the two rows are fill-only, the cover is downloaded only when the
    entry has none. Tenrai serves Rx titles through the same anime endpoint
    and mapper, whose `ep_total` is MAL's episode count.
    """
    mal_id = hentai.mal_id
    if not mal_id:
        return

    try:
        raw_data = _fetch_mal(fetch_tenrai_anime_data, mal_id)
        if raw_data is None:
            return

        j_data = map_tenrai_to_anime_data(raw_data)

        if hentai.airing_status is None:
            hentai.airing_status = j_data.get("airing_status")
        # The anime mapper's JP date: a hentai has the one release date.
        fill_date(hentai, "release_date", j_data.get("release_date_jp"))
        if hentai.ep_total is None:
            hentai.ep_total = j_data.get("ep_total")
        _write_tenrai_reference_rows(db, "hentai", hentai, j_data)

        if (
            cover_needs_download(hentai.cover_image_file, "hentai", str(hentai.system_id))
            and j_data.get("cover_image_url")
        ):
            key = _download_cover(hentai, "hentai", j_data.get("cover_image_url"))
            if key:
                hentai.cover_image_file = key

    except Exception as e:
        logger.error(
            "MAL Autofill failed for Hentai ID %s (MAL %s): %s",
            hentai.system_id,
            mal_id,
            e,
        )
        fetch_failed("MAL", str(e))


def autofill_h_comic_from_mal(h_comic, db: Session = None) -> None:
    """
    Fetches Tenrai data for a single h-comic entry. Does not commit - caller
    is responsible.

    Manga's record and mapper, and manga's rules for what it has columns for:
    serialization_status, release_date and end_date are fill-only, the cover
    is downloaded only when the entry has none, and ch_total is filled only
    once the serialization is 完結 - and only on KR, the region that counts
    chapters. h_comic has no rating columns, so none are read.
    """
    mal_id = h_comic.mal_id
    if not mal_id:
        return

    try:
        raw_data = _fetch_mal(fetch_tenrai_manga_novel_data, mal_id)
        if raw_data is None:
            return

        j_data = map_tenrai_to_manga_data(raw_data)

        if h_comic.serialization_status is None:
            h_comic.serialization_status = j_data.get("serialization_status")
        fill_date(h_comic, "release_date", j_data.get("release_date"))
        fill_date(h_comic, "end_date", j_data.get("end_date"))

        if (
            h_comic.region == H_COMIC_REGION_KR
            and h_comic.serialization_status == "完結"
            and h_comic.ch_total is None
        ):
            h_comic.ch_total = j_data.get("ch_total")

        if (
            cover_needs_download(h_comic.cover_image_file, "h-comic", str(h_comic.system_id))
            and j_data.get("cover_image_url")
        ):
            key = _download_cover(h_comic, "h-comic", j_data.get("cover_image_url"))
            if key:
                h_comic.cover_image_file = key

    except Exception as e:
        logger.error(
            "MAL Autofill failed for H-Comic ID %s (MAL %s): %s",
            h_comic.system_id,
            mal_id,
            e,
        )
        fetch_failed("MAL", str(e))


def autofill_anime_movie_from_mal(
    anime_movie: AnimeMovies,
    force_replace_ratings: bool = True,
    db: Session = None,
    write_release_type: bool = True,
    additive_tags: bool = True,
) -> None:
    """
    Fetches Tenrai data for a single AnimeMovies entry and fills/overwrites fields.
    Does not commit — caller is responsible. MAL's genres and themes go
    through the alias layer, as anime's do (_record_mal_values).

    length_min is MAL's duration, fill-only. release_type is MAL's type
    (Movie Cinema, ONA ONA, anything else Other), written only while the
    stored value is Cinema - the default, so it counts as empty - and only
    when `write_release_type`: Fill and the single Replace pass it, the bulk
    Replace does not, so a Cinema chosen on purpose survives a bulk run. A
    change to ONA carries the JP date to TW (sync_ona_release_date).
    """
    mal_id = anime_movie.mal_id
    if not mal_id:
        return

    try:
        raw_data = _fetch_mal(fetch_tenrai_anime_data, mal_id)
        if raw_data is None:
            return

        j_data = map_tenrai_to_anime_movie_data(raw_data)

        # Fill-only, with Not Released - the status a new anime movie starts
        # at - counting as unfilled: MAL may only ever move it forward.
        if anime_movie.release_status in (None, "Not Released") and j_data.get(
            "release_status"
        ):
            anime_movie.release_status = j_data["release_status"]
        if anime_movie.length_min is None:
            anime_movie.length_min = j_data.get("length_min")
        release_type = j_data.get("release_type")
        type_changed = (
            write_release_type
            and release_type
            and anime_movie.release_type == ANIME_MOVIE_RELEASE_TYPE_DEFAULT
            and release_type != anime_movie.release_type
        )
        if type_changed:
            anime_movie.release_type = release_type
        if not is_complete(anime_movie.release_date_jp) or type_changed:
            fill_date(anime_movie, "release_date_jp", j_data.get("release_date_jp"))
            sync_ona_release_date(db, anime_movie)
        _write_tenrai_reference_rows(db, "anime-movie", anime_movie, j_data)
        _write_mal_credits(db, "anime-movie", anime_movie, raw_data)
        _record_mal_values(db, "anime-movie", anime_movie, raw_data, additive_tags)

        if force_replace_ratings or anime_movie.mal_rating is None:
            anime_movie.mal_rating = j_data.get("mal_rating") or anime_movie.mal_rating
        if force_replace_ratings or anime_movie.mal_rank is None:
            raw_rank = j_data.get("mal_rank")
            anime_movie.mal_rank = str(raw_rank) if raw_rank else anime_movie.mal_rank

        if (

            cover_needs_download(anime_movie.cover_image_file, "anime-movie", str(anime_movie.system_id))

            and j_data.get("cover_image_url")

        ):
            key = _download_cover(anime_movie, "anime-movie", j_data.get("cover_image_url"))
            if key:
                anime_movie.cover_image_file = key

    except Exception as e:
        logger.error(
            "MAL Autofill failed for AnimeMovie ID %s (MAL %s): %s",
            anime_movie.system_id,
            mal_id,
            e,
        )
        fetch_failed("MAL", str(e))


def autofill_manga_from_mal(
    manga: Manga,
    force_replace_ratings: bool = True,
    db: Session = None,
    additive_tags: bool = True,
) -> None:
    """
    Enriches a single Manga entry with Tenrai API data. Does not commit — caller is responsible.
    Fill-only: serialization_status, release_date, end_date.
    vol_total and ch_total are filled only when serialization_status == "完結".
    Ratings always replaced when force_replace_ratings=True.
    With a session, MAL's authors are credited into an empty author or
    illustrator role (_write_mal_credits), and its genres and themes go
    through the alias layer (_record_mal_values).
    """
    mal_id = manga.mal_id
    if not mal_id:
        return

    try:
        raw_data = _fetch_mal(fetch_tenrai_manga_novel_data, mal_id)
        if raw_data is None:
            return

        j_data = map_tenrai_to_manga_data(raw_data)

        if manga.serialization_status is None:
            manga.serialization_status = j_data.get("serialization_status")
        fill_date(manga, "release_date", j_data.get("release_date"))
        fill_date(manga, "end_date", j_data.get("end_date"))
        _write_tenrai_reference_rows(db, "manga", manga, j_data)
        _write_mal_credits(db, "manga", manga, raw_data)
        _record_mal_values(db, "manga", manga, raw_data, additive_tags)

        if manga.serialization_status == "完結":
            if manga.vol_total is None:
                manga.vol_total = j_data.get("vol_total")
            if manga.ch_total is None:
                manga.ch_total = j_data.get("ch_total")

        if force_replace_ratings or manga.mal_rating is None:
            manga.mal_rating = j_data.get("mal_rating") or manga.mal_rating
        if force_replace_ratings or manga.mal_rank is None:
            raw_rank = j_data.get("mal_rank")
            manga.mal_rank = str(raw_rank) if raw_rank else manga.mal_rank

        if (

            cover_needs_download(manga.cover_image_file, "manga", str(manga.system_id))

            and j_data.get("cover_image_url")

        ):
            key = _download_cover(manga, "manga", j_data.get("cover_image_url"))
            if key:
                manga.cover_image_file = key

    except Exception as e:
        logger.error("MAL Autofill failed for Manga ID %s (MAL %s): %s", manga.system_id, mal_id, e)
        fetch_failed("MAL", str(e))


def autofill_book_from_mal(
    book: Book,
    force_replace_ratings: bool = True,
    db: Session = None,
    additive_tags: bool = True,
) -> None:
    """
    Enriches a single Book entry with Tenrai API data. Does not commit — caller is responsible.
    Fill-only: serialization_status, release_date_jp, end_date.
    vol_total_original and ch_total are filled only when serialization_status == "完結".
    Ratings always replaced when force_replace_ratings=True.
    With a session, MAL's authors are credited into an empty author or
    illustrator role (_write_mal_credits), and its genres and themes go
    through the alias layer (_record_mal_values).
    """
    mal_id = book.mal_id
    if not mal_id:
        return

    try:
        raw_data = _fetch_mal(fetch_tenrai_manga_novel_data, mal_id)
        if raw_data is None:
            return

        j_data = map_tenrai_to_book_data(raw_data)

        if book.serialization_status is None:
            book.serialization_status = j_data.get("serialization_status")
        fill_date(book, "release_date_jp", j_data.get("release_date_jp"))
        fill_date(book, "end_date", j_data.get("end_date"))
        _write_tenrai_reference_rows(db, "book", book, j_data)
        _write_mal_credits(db, "book", book, raw_data)
        _record_mal_values(db, "book", book, raw_data, additive_tags)

        if book.serialization_status == "完結":
            if book.vol_total_original is None:
                book.vol_total_original = j_data.get("vol_total_original")
            if book.ch_total is None:
                book.ch_total = j_data.get("ch_total")

        if force_replace_ratings or book.mal_rating is None:
            book.mal_rating = j_data.get("mal_rating") or book.mal_rating
        if force_replace_ratings or book.mal_rank is None:
            raw_rank = j_data.get("mal_rank")
            book.mal_rank = str(raw_rank) if raw_rank else book.mal_rank

        if (

            cover_needs_download(book.cover_image_file, "book", str(book.system_id))

            and j_data.get("cover_image_url")

        ):
            key = _download_cover(book, "book", j_data.get("cover_image_url"))
            if key:
                book.cover_image_file = key

    except Exception as e:
        logger.error("MAL Autofill failed for Book ID %s (MAL %s): %s", book.system_id, mal_id, e)
        fetch_failed("MAL", str(e))


def autofill_book_from_openlibrary(book: Book, db: Session) -> None:
    """
    Enriches a single Book entry with Open Library data. Does not commit —
    caller is responsible.

    For books MAL does not have. Fill-only throughout, and deliberately narrow:
    the stored work id names the entry's *anchor* book, so this writes only what
    is true of the whole entry when read off book one — when it starts, who wrote
    it, what it looks like. end_date, volume and chapter totals and serialization
    status belong to the set, and are never touched. The first-publication year
    fills release_date_jp where blank; then release_date_tw takes whatever
    release_date_jp holds, typed or just filled, where it is blank or a
    shorter date agreeing with it (fill_date).

    A work that comes back with nothing is reported as a failure; an author
    name several people answer to is skipped with a warning (_credit_names).
    """
    work_id = book.openlibrary_id
    if not work_id:
        return

    try:
        want_editions = not book.release_date_jp
        want_authors = not credit_names(db, book.system_id, "author")

        raw_data = fetch_openlibrary_work(
            work_id, want_editions=want_editions, want_authors=want_authors
        )
        if not raw_data:
            fetch_failed("Open Library", "unavailable")
            return

        ol_data = map_openlibrary_to_book_data(raw_data)

        if want_editions:
            fill_date(book, "release_date_jp", ol_data.get("release_date_jp"))
        fill_date(book, "release_date_tw", book.release_date_jp)

        if want_authors and ol_data.get("author"):
            _credit_names(
                db, "Open Library", "book", book, "author", split_names(ol_data.get("author"))
            )

        if (

            cover_needs_download(book.cover_image_file, "book", str(book.system_id))

            and ol_data.get("cover_image_url")

        ):
            key = _download_cover(book, "book", ol_data.get("cover_image_url"))
            if key:
                book.cover_image_file = key

    except OpenLibraryNotFound:
        logger.warning("Open Library has no work %s for Book ID %s", work_id, book.system_id)
        fetch_failed("Open Library", "no such record")
    except RetryError as e:
        logger.error(
            "Open Library Autofill failed for Book ID %s (Work %s): %s",
            book.system_id,
            work_id,
            e,
        )
        fetch_failed("Open Library", "unavailable")
    except Exception as e:
        logger.error(
            "Open Library Autofill failed for Book ID %s (Work %s): %s",
            book.system_id,
            work_id,
            e,
        )
        fetch_failed("Open Library", str(e))


# ---------------------------------------------------------------------------
# The IMDb-keyed types: Movie, TV Show, Cartoon (TMDB + OMDb)
# ---------------------------------------------------------------------------
#
# TMDB fills the dates, runtimes, episode counts, statuses and the cover, all
# fill-only. OMDb fills the IMDb ratings. Each source is asked only while it
# has something to fill - a TMDB field empty or the cover file missing, an
# IMDb rating empty - except under the bulk Replace (`always_fetch`), which
# asks TMDB every time and OMDb within the daily quota, so a drifted rating
# is refreshed. A rating is written only where it is empty under Fill
# (`force_replace_ratings=False`) and overwritten under Replace; OMDb's N/A
# never blanks one. `ratings_refreshed_at` is stamped whenever OMDb answered
# for the entry, which orders the bulk Replace. The fetch helpers
# (app/services/integrations/imdb.py) report each source's failure.


def _is_blank(value) -> bool:
    return value is None or str(value).strip() == ""


def _any_blank(entry, fields) -> bool:
    """A field empty, or a date short of a day (is_unfilled)."""
    return any(is_unfilled(field, getattr(entry, field, None)) for field in fields)


def _fill(entry, field: str, value) -> None:
    """Fill-only: `value` lands only where the field is empty - and on a date
    short of a day, completes it when the two agree (fill_date)."""
    if field in MEDIA_DATE_FIELDS:
        fill_date(entry, field, value)
    elif value is not None and _is_blank(getattr(entry, field, None)):
        setattr(entry, field, value)


def _download_cover(record, owner_type: str, url: Optional[str]) -> Optional[str]:
    """
    Download `url` as this record's image, returning the key to store on it.

    The file is the record's own `<owner_type>/<id>.jpg` unless another record
    uses that file, when it is a fresh name (image_manager.download_stem): a
    download never changes the picture another record shows. Every autofill
    downloads through here.

    None, and nothing downloaded, when the cover is marked Does not exist:
    a marked field is never written (R3).
    """
    if "cover_image_file" in marked_fields(getattr(record, "field_marks", None)):
        return None
    try:
        db = object_session(record)
    except UnmappedInstanceError:
        db = None
    stem = download_stem(db, owner_type, record.system_id)
    return download_cover_image(url, owner_type, stem)


def _cover_missing(entry, owner_type: str) -> bool:
    return cover_needs_download(entry.cover_image_file, owner_type, str(entry.system_id))


def _fill_cover(entry, owner_type: str, url: Optional[str]) -> None:
    if url and _cover_missing(entry, owner_type):
        key = _download_cover(entry, owner_type, url)
        if key:
            entry.cover_image_file = key


def _status_from_date(raw_date: Optional[str], released: str, unreleased: str) -> Optional[str]:
    """`released` when TMDB's full date is today or past, `unreleased` when it
    is ahead, None when there is no date to read."""
    if not raw_date:
        return None
    try:
        when = date.fromisoformat(raw_date)
    except (ValueError, TypeError):
        return None
    return released if when <= date.today() else unreleased


def _write_rating(entry, field: str, value: Optional[float], force: bool) -> None:
    """A fetched rating: overwrites when `force`, else fills; None never writes."""
    if value is None:
        return
    if force or _is_blank(getattr(entry, field, None)):
        setattr(entry, field, value)


def _refresh_title_rating(entry, force: bool, omdb_raw: Optional[dict] = None) -> None:
    """
    imdb_rating from OMDb's record for the entry's own IMDb id - a film's, or
    an episode's. Stamps ratings_refreshed_at when OMDb answered, N/A
    included: the rating was asked for and IMDb has none yet.
    """
    if omdb_raw is None:
        omdb_raw = fetch_omdb_title(entry.imdb_id)
    if omdb_raw is None:
        return
    _write_rating(entry, "imdb_rating", map_omdb_to_movie_data(omdb_raw)["imdb_rating"], force)
    entry.ratings_refreshed_at = get_taipei_now()


def _refresh_season_ratings(entry, force: bool, omdb_raw: Optional[dict] = None) -> None:
    """
    A season entry's two ratings: imdb_series_rating is the show's,
    imdb_rating the season's own - the mean of its episodes' ratings, from
    OMDb's season listing (map_omdb_to_tv_data). The season is asked only
    when the show answered. Stamped only when both answered; a season OMDb
    does not have is an answer (an empty listing).
    """
    if omdb_raw is None:
        omdb_raw = fetch_omdb_title(entry.imdb_id)
    if omdb_raw is None:
        return
    season_raw = fetch_omdb_season(entry.imdb_id, _parse_season_number(entry.season_part))
    mapped = map_omdb_to_tv_data(omdb_raw, season_raw)
    for field in SEASON_RATING_FIELDS:
        _write_rating(entry, field, mapped.get(field), force)
    if season_raw is not None:
        entry.ratings_refreshed_at = get_taipei_now()


def _write_tmdb_season(entry, owner_type: str, tmdb_raw: dict) -> None:
    """
    The TV path: the season the entry is (season_part, Season 1 when none),
    read from TMDB's season record, with the show's poster and runtime where
    the season has none (map_imdb_to_tv_show_data). release_date, ep_total,
    runtime_min (the most common episode runtime) and airing_status
    (_derive_tv_season_airing_status) are fill-only, as is the cover.
    """
    season_raw = None
    if tmdb_raw.get("id"):
        season_raw = fetch_tmdb_season(tmdb_raw["id"], _parse_season_number(entry.season_part))
    mapped = map_imdb_to_tv_show_data(tmdb_raw, season_raw, None)
    _fill(entry, "release_date", mapped.get("release_date"))
    # TMDB lists no episodes for a season it has not detailed; 0 is not a count.
    _fill(entry, "ep_total", mapped.get("ep_total") or None)
    _fill(entry, "runtime_min", mapped.get("runtime_min"))
    if entry.airing_status is None:
        _fill(
            entry,
            "airing_status",
            _derive_tv_season_airing_status(
                mapped.get("_season_air_date"), mapped.get("_episodes")
            ),
        )
    _fill_cover(entry, owner_type, mapped.get("cover_image_url"))


def _write_tmdb_film(entry, owner_type: str, tmdb_raw: dict) -> None:
    """
    The movie path for a season-shaped entry (a Movie cartoon, a Special TMDB
    calls a movie): the release date, the runtime, Finished Airing or Not Yet
    Aired from the date, and the poster - all fill-only.
    """
    mapped = map_tmdb_movie_to_entry_data(tmdb_raw)
    _fill(entry, "release_date", mapped["release_date"])
    _fill(entry, "runtime_min", mapped["runtime_min"])
    _fill(
        entry,
        "airing_status",
        _status_from_date(tmdb_raw.get("release_date"), "Finished Airing", "Not Yet Aired"),
    )
    _fill_cover(entry, owner_type, mapped["cover_image_url"])


def _write_tmdb_episode(entry, owner_type: str, tmdb_raw: dict) -> None:
    """
    The episode path (a Special TMDB calls an episode): the air date, the
    episode's runtime when TMDB gives one, and the show's poster - all
    fill-only. No status and no episode count: an episode has neither.
    """
    mapped = map_tmdb_episode_to_entry_data(tmdb_raw)
    _fill(entry, "release_date", mapped["release_date"])
    _fill(entry, "runtime_min", mapped["runtime_min"])
    _fill_cover(entry, owner_type, mapped["cover_image_url"])


_TMDB_WRITERS = {
    "tv": _write_tmdb_season,
    "movie": _write_tmdb_film,
    "episode": _write_tmdb_episode,
}

# The TMDB-filled columns per path; an empty one (or a missing cover file)
# is what asks TMDB outside the bulk Replace. A routed entry's path is not
# known before TMDB answers, so it is asked on the columns every path fills.
_TMDB_FIELDS = {
    "tv": ("release_date", "ep_total", "runtime_min", "airing_status"),
    "movie": ("release_date", "runtime_min", "airing_status"),
    None: ("release_date", "runtime_min"),
}
SEASON_RATING_FIELDS = ("imdb_rating", "imdb_series_rating")


def _autofill_season_entry(
    entry,
    owner_type: str,
    path: Optional[str],
    force: bool,
    always_fetch: bool,
    db: Optional[Session] = None,
    additive_tags: bool = True,
) -> None:
    """
    One TV show or cartoon. `path` is "tv" or "movie" when the airing type
    decides it, None when TMDB's Find decides it (a Special, and any airing
    type that is neither): movie_results take the movie path, tv_results the
    TV path, tv_episode_results the episode path. The path found is not
    stored. A routed entry TMDB did not answer for is rated by OMDb's own
    Type: a series gets the season's and the show's ratings, anything else
    the title's.

    TMDB is also asked while the entry's genre fields are empty and no TMDB
    value is recorded for it (needs_source_values), and whatever it answers has its genres - the show's, on every
    path - recorded and tagged through the alias layer (_record_tmdb_values).
    """
    kind = path
    if (
        always_fetch
        or _any_blank(entry, _TMDB_FIELDS[path])
        or _cover_missing(entry, owner_type)
        or (db is not None and needs_source_values(db, entry.system_id, owner_type, "tmdb"))
    ):
        tmdb_raw = fetch_tmdb_title(entry.imdb_id)
        if tmdb_raw is not None:
            if path is None:
                kind = tmdb_raw.get("_media_type")
            writer = _TMDB_WRITERS.get(kind)
            if writer is not None:
                writer(entry, owner_type, tmdb_raw)
            _record_tmdb_values(db, owner_type, entry, tmdb_raw, additive_tags)

    rating_fields = SEASON_RATING_FIELDS if kind == "tv" else ("imdb_rating",)
    if not (always_fetch or _any_blank(entry, rating_fields)):
        return
    if kind == "tv":
        _refresh_season_ratings(entry, force)
    elif kind is None:
        omdb_raw = fetch_omdb_title(entry.imdb_id)
        if omdb_raw is not None and omdb_raw.get("Type") == "series":
            _refresh_season_ratings(entry, force, omdb_raw)
        elif omdb_raw is not None:
            _refresh_title_rating(entry, force, omdb_raw)
    else:
        _refresh_title_rating(entry, force)


def _movie_needs_tmdb(db, movie: Movies) -> bool:
    """A TMDB-filled movie field is empty: length, US release date, director
    credit, the cover file - or the status is Not Released, which counts as
    unfilled because TMDB's date is what moves it on - or its genre fields
    are empty and no TMDB value is recorded for it (needs_source_values)."""
    return (
        _any_blank(movie, ("length_min", "release_date_usa"))
        or movie.release_status in (None, "Not Released")
        or not credit_names(db, movie.system_id, "director")
        or _cover_missing(movie, "movie")
        or (db is not None and needs_source_values(db, movie.system_id, "movie", "tmdb"))
    )


def _record_tmdb_values(db, media_type: str, entry, tmdb_raw, additive: bool) -> None:
    """TMDB's genres, recorded against the entry and tagged through the alias
    layer (record_source_values): only blank fields in Fill, added beside what
    is there in Replace."""
    record_source_values(
        db, entry, media_type, "tmdb", map_tmdb_source_values(tmdb_raw),
        additive=additive,
    )


def autofill_movie_from_imdb(
    movie: Movies,
    db: Session,
    force_replace_ratings: bool = True,
    always_fetch: bool = False,
    additive_tags: bool = True,
) -> None:
    """
    TMDB (length, US release date, director, status, cover - fill-only; its
    genres through the alias layer, `additive_tags` False being Fill's rule)
    and OMDb (imdb_rating) for one Movies entry, each asked only when it has
    something to fill unless `always_fetch` (the bulk Replace). Does not
    commit — caller is responsible.
    """
    if movie.imdb_id is None:
        return

    try:
        if always_fetch or _movie_needs_tmdb(db, movie):
            tmdb_raw = fetch_tmdb_title(movie.imdb_id)
            if tmdb_raw is not None:
                mapped = map_tmdb_to_movie_data(tmdb_raw)
                _fill(movie, "length_min", mapped.get("length_min"))
                _record_tmdb_values(db, "movie", movie, tmdb_raw, additive_tags)
                if not credit_names(db, movie.system_id, "director"):
                    replace_credits(
                        db, "movie", movie.system_id, "director",
                        split_names(mapped.get("director")),
                    )
                _fill(movie, "release_date_usa", mapped.get("release_date_usa"))
                # Fill-only, with Not Released - the status a new movie starts
                # at - counting as unfilled.
                if movie.release_status in (None, "Not Released"):
                    status = _status_from_date(
                        tmdb_raw.get("release_date"), "Released", "Not Released"
                    )
                    if status is not None:
                        movie.release_status = status
                _fill_cover(movie, "movie", mapped.get("cover_image_url"))

        if always_fetch or _is_blank(movie.imdb_rating):
            _refresh_title_rating(movie, force_replace_ratings)

    except Exception as e:
        logger.error(
            "IMDb Autofill failed for Movie ID %s (IMDb %s): %s",
            movie.system_id,
            movie.imdb_id,
            e,
        )
        fetch_failed("IMDb", str(e))


def autofill_tv_show_from_imdb(
    tv_show: TVShows,
    db: Session,
    force_replace_ratings: bool = True,
    always_fetch: bool = False,
    additive_tags: bool = True,
) -> None:
    """
    TMDB and OMDb for one TVShows entry (_autofill_season_entry). An entry on
    TV - or with no airing type - takes the TV path; a Special is routed by
    what TMDB's Find returns for its IMDb id. Does not commit — caller is
    responsible.
    """
    if tv_show.imdb_id is None:
        return
    path = "tv" if tv_show.airing_type in (None, "TV") else None
    try:
        _autofill_season_entry(
            tv_show, "tv-show", path, force_replace_ratings, always_fetch,
            db=db, additive_tags=additive_tags,
        )
    except Exception as e:
        logger.error(
            "IMDb Autofill failed for TV Show ID %s (IMDb %s): %s",
            tv_show.system_id,
            tv_show.imdb_id,
            e,
        )
        fetch_failed("IMDb", str(e))


def autofill_cartoon_from_imdb(
    cartoon: Cartoon,
    db: Session,
    force_replace_ratings: bool = True,
    always_fetch: bool = False,
    additive_tags: bool = True,
) -> None:
    """
    TMDB and OMDb for one Cartoon entry, of any airing type
    (_autofill_season_entry): TV takes the TV path, Movie the movie path, and
    a Special - or any other airing type, or none - is routed by what TMDB's
    Find returns for its IMDb id. Does not commit — caller is responsible.
    """
    if cartoon.imdb_id is None:
        return
    path = {"TV": "tv", "Movie": "movie"}.get(cartoon.airing_type)
    try:
        _autofill_season_entry(
            cartoon, "cartoon", path, force_replace_ratings, always_fetch,
            db=db, additive_tags=additive_tags,
        )
    except Exception as e:
        logger.error(
            "IMDb Autofill failed for Cartoon ID %s (IMDb %s): %s",
            cartoon.system_id,
            cartoon.imdb_id,
            e,
        )
        fetch_failed("IMDb", str(e))



def _credit_names(
    db: Session, source: str, media_type: str, entry, role: str, names: list[str]
) -> None:
    """
    Credit names a source returned, through fill_credits_by_name: a name
    several rows answer to is skipped and the rest still land, and both that
    and a person given the role for the first time are reported as warnings.
    """
    result = fill_credits_by_name(db, media_type, entry.system_id, role, names)
    kind = "people" if CREDIT_ROLES[role].target == "person" else "publishers"
    for name in result.ambiguous:
        logger.warning(
            "%s %s %r skipped for %s ID %s: several %s match",
            source, role, name, media_type, entry.system_id, kind,
        )
        fetch_warning(source, f"'{name}' matches several {kind}; not credited")
    for name in result.given_role:
        fetch_warning(source, f"'{name}' was given the {role} role")


def autofill_comic_from_comicvine(comic: Comic, db: Session) -> None:
    """
    Enriches a single Comic entry with Comic Vine volume data. Does not commit —
    caller is responsible.

    Fill-only throughout: nothing already set by the admin is replaced. That
    includes comic_name_en, which is the entry's identity and often a deliberate
    shorthand, so it is never touched at all.

    A volume that comes back with nothing is reported as a failure; a credit
    name several rows answer to is skipped with a warning (_credit_names).
    """
    comicvine_id = comic.comicvine_id
    if not comicvine_id:
        return

    try:
        raw_data = fetch_comicvine_volume(comicvine_id)
        if not raw_data:
            fetch_failed("Comic Vine", "unavailable")
            return

        cv_data = map_comicvine_to_comic_data(raw_data)

        fill_date(comic, "release_date", cv_data.get("release_date"))
        for field in ("issue_total", "volume_label"):
            if getattr(comic, field, None) is None:
                setattr(comic, field, cv_data.get(field))

        for role, key in (
            ("author", "writer"),
            ("illustrator", "artist"),
            ("publisher", "publisher"),
        ):
            if not credit_names(db, comic.system_id, role):
                _credit_names(
                    db, "Comic Vine", "comic", comic, role, split_names(cv_data.get(key))
                )

        if (

            cover_needs_download(comic.cover_image_file, "comic", str(comic.system_id))

            and cv_data.get("cover_image_url")

        ):
            key = _download_cover(comic, "comic", cv_data.get("cover_image_url"))
            if key:
                comic.cover_image_file = key

    except ComicVineLimitUsedUp:
        # Never waited out: the hour's requests are spent, so the volume is
        # skipped and the media entry left as it was.
        fetch_warning("Comic Vine", COMICVINE_USED_UP)
    except ComicVineNotFound:
        logger.warning(
            "Comic Vine has no volume %s for Comic ID %s", comicvine_id, comic.system_id
        )
        fetch_failed("Comic Vine", "no such record")
    except RetryError as e:
        logger.error(
            "Comic Vine Autofill failed for Comic ID %s (Volume %s): %s",
            comic.system_id,
            comicvine_id,
            e,
        )
        fetch_failed("Comic Vine", "unavailable")
    except Exception as e:
        logger.error(
            "Comic Vine Autofill failed for Comic ID %s (Volume %s): %s",
            comic.system_id,
            comicvine_id,
            e,
        )
        fetch_failed("Comic Vine", str(e))


def autofill_studio_from_mal(studio: Studio) -> None:
    """
    Enriches one Studio from MAL's producer record, via Tenrai.

    Strictly fill-only - every column is written only when it is empty, so
    running this over a studio you have already curated is a no-op. Unlike the
    media autofills there is nothing to force-replace: a producer carries no
    score or rank, only facts that do not drift.

    Failures are logged and swallowed because this runs inside the studio
    write request: a flaky external API must never turn a save into a 500.
    """
    mal_id = studio.mal_id
    if not mal_id:
        return

    try:
        raw_data = _fetch_mal(fetch_tenrai_producer_data, mal_id)
        if raw_data is None:
            return

        j_data = map_tenrai_to_studio_data(raw_data)

        for column in ("mal_link", "founded_date", "name_jp", "website_url"):
            if not getattr(studio, column, None) and j_data.get(column):
                setattr(studio, column, j_data[column])

        # Last, so a download failure cannot cost us the cheap columns above.
        if (
            cover_needs_download(studio.logo_file, "studio", str(studio.system_id))
            and j_data.get("logo_url")
        ):
            key = _download_cover(studio, "studio", j_data.get("logo_url"))
            if key:
                studio.logo_file = key

    except Exception as e:
        logger.error(
            "MAL Autofill failed for Studio ID %s (MAL %s): %s",
            studio.system_id,
            mal_id,
            e,
        )
        fetch_failed("MAL", str(e))


def autofill_company_igdb_id_from_link(company) -> None:
    """
    The igdb_id of a studio or publisher whose IGDB link is a public page
    (`www.igdb.com/companies/<slug>`) and which has no id, looked up by the
    slug in one request - as autofill_igdb_id_from_link does for a game.
    Does not commit. An unknown slug is reported as "no such record", an
    IGDB that could not be asked as "unavailable".
    """
    if company.igdb_id is not None:
        return
    slug = igdb_company_slug(company.igdb_link)
    if not slug:
        return
    try:
        igdb_id = fetch_igdb_company_id_by_slug(slug)
    except IGDBNotFound:
        logger.warning("IGDB has no company with the slug %r (%s)", slug, company.system_id)
        fetch_failed("IGDB", "no such record")
        return
    except Exception as e:
        logger.error("IGDB company slug lookup failed for %r (%s): %s", slug, company.system_id, e)
        fetch_failed("IGDB", "unavailable")
        return
    if igdb_id is None:
        fetch_failed("IGDB", "unavailable")
        return
    company.igdb_id = igdb_id


def autofill_company_from_igdb(company, owner_type: str) -> None:
    """
    Fills a studio's or publisher's blank columns from its IGDB company
    record: the IGDB link, the founding date, the official website, the
    country - a studio's `countries` as a one-name list, and only while it
    holds none - and, last, the logo. Never overwrites. `owner_type` is
    "studio" or "publisher", the logo's folder. Does not commit; a failure
    is logged and reported (fetch_failed), never raised.
    """
    igdb_id = company.igdb_id
    if not igdb_id:
        return
    try:
        raw_data = fetch_igdb_company(igdb_id)
        if not raw_data:
            fetch_failed("IGDB", "unavailable")
            return
        c_data = map_igdb_to_company_data(raw_data)

        for column in ("igdb_link", "founded_date", "website_url"):
            if _is_blank(getattr(company, column, None)) and c_data.get(column):
                setattr(company, column, c_data[column])
        country = c_data.get("country")
        if country:
            if owner_type == "studio":
                if not company.countries:
                    company.countries = [country]
            elif _is_blank(company.country):
                company.country = country

        # Last, so a download failure cannot cost us the cheap columns above.
        if c_data.get("logo_url") and cover_needs_download(
            company.logo_file, owner_type, str(company.system_id)
        ):
            key = _download_cover(company, owner_type, c_data["logo_url"])
            if key:
                company.logo_file = key
    except IGDBNotFound:
        logger.warning("IGDB has no company %s (%s %s)", igdb_id, owner_type, company.system_id)
        fetch_failed("IGDB", "no such record")
    except RetryError as e:
        logger.error("IGDB company fill gave up for %s %s: %s", owner_type, company.system_id, e)
        fetch_failed("IGDB", "unavailable")
    except Exception as e:
        logger.error(
            "IGDB Autofill failed for %s ID %s (IGDB %s): %s",
            owner_type,
            company.system_id,
            igdb_id,
            e,
        )
        fetch_failed("IGDB", str(e))


def autofill_studio_from_sources(studio: Studio) -> None:
    """A studio's Autofill and Fill: MAL first, then IGDB, each when its id
    is present (an IGDB page's slug looked up first), blank columns only -
    so IGDB fills only what MAL left blank."""
    autofill_studio_from_mal(studio)
    autofill_company_igdb_id_from_link(studio)
    autofill_company_from_igdb(studio, "studio")


def autofill_publisher_from_igdb(publisher) -> None:
    """A publisher's Autofill and Fill: IGDB, blank columns only."""
    autofill_company_igdb_id_from_link(publisher)
    autofill_company_from_igdb(publisher, "publisher")


_PERSON_NAME_COLUMNS = ("name_en", "name_cn", "name_jp", "name_alt")


def _fill_person_names(person: Person, incoming: dict) -> None:
    """
    Fills the person's blank name columns from `incoming`. Names are not
    unique, so a filled set equal to another person's is written all the
    same; Find Duplicates lists the pair.
    """
    for column in _PERSON_NAME_COLUMNS:
        if not getattr(person, column) and incoming.get(column):
            setattr(person, column, incoming[column])


def _fill_person_photo(person: Person, photo_url: Optional[str]) -> None:
    """Downloads the photo when the person has none. Done last by each
    autofill, so a download failure cannot cost the cheap columns."""
    if cover_needs_download(person.photo_file, "staff", str(person.system_id)) and photo_url:
        key = _download_cover(person, "staff", photo_url)
        if key:
            person.photo_file = key


def autofill_person_from_mal(person: Person, db: Session) -> None:
    """
    Enriches one person - seiyuu, director, author or anyone else MAL lists -
    from MAL's people record, via Tenrai.

    Strictly fill-only, like the studio autofill: a column is written only
    when it is empty, so a curated person is a no-op (_fill_person_names for
    the names).

    Who is filled is the caller's decision (the person-mal spec's
    fill_eligible, the person router); this only needs a mal_id. Failures are
    logged and swallowed because it runs inside the person write request.
    """
    mal_id = person.mal_id
    if not mal_id:
        return

    try:
        raw_data = _fetch_mal(fetch_tenrai_person_data, mal_id)
        if raw_data is None:
            return

        j_data = map_tenrai_to_person_data(raw_data)

        if not person.mal_link and j_data.get("mal_link"):
            person.mal_link = j_data["mal_link"]

        _fill_person_names(person, j_data)
        _fill_person_photo(person, j_data.get("photo_url"))

    except Exception as e:
        logger.error(
            "MAL Autofill failed for Person ID %s (MAL %s): %s",
            person.system_id,
            mal_id,
            e,
        )
        fetch_failed("MAL", str(e))


def autofill_person_from_tmdb(person: Person, db: Session) -> None:
    """
    Enriches one person from TMDB's person record, found through the
    person's IMDb name id (fetch_tmdb_person_data: /find, then /person).

    Fill-only, like the MAL fill, and meant to run after it: it writes the
    English name (fill-only, _fill_person_names), the profile photo, and the
    gender - the last only
    when TMDB says male or female (map_tmdb_to_person_data); an unknown or
    non-binary gender leaves the column NULL.

    Who is filled is the caller's decision (the person-tmdb spec's
    fill_eligible, the person router); this only needs an imdb_id. Failures
    are logged and swallowed because it runs inside the person write request.
    """
    imdb_id = person.imdb_id
    if not imdb_id:
        return

    try:
        raw_data = fetch_tmdb_person_data(imdb_id)
        if not raw_data:
            return

        t_data = map_tmdb_to_person_data(raw_data)

        if not person.gender and t_data.get("gender"):
            person.gender = t_data["gender"]

        _fill_person_names(person, {"name_en": t_data.get("name_en")})
        _fill_person_photo(person, t_data.get("photo_url"))

    except Exception as e:
        logger.error(
            "TMDB Autofill failed for Person ID %s (IMDb %s): %s",
            person.system_id,
            imdb_id,
            e,
        )
        fetch_failed("TMDB", str(e))


_CHARACTER_NAME_COLUMNS = ("name_en", "name_jp", "name_alt")


def autofill_character_from_mal(character: Character) -> None:
    """
    Enriches one character from MAL's character record, via Tenrai: the
    English (western-order) and kanji names, the nicknames as name_alt, and
    the portrait.

    Fill-only, like the person autofill: a column is written only when it is
    empty, so a curated character is a no-op. Unlike a person there is no
    name constraint to collide with (Decision G). The character must already
    have a system_id - the portrait is stored under it. Failures are logged
    and swallowed because it runs inside the character write request.
    """
    mal_id = character.mal_id
    if not mal_id:
        return

    try:
        raw_data = _fetch_mal(fetch_tenrai_character_data, mal_id)
        if raw_data is None:
            return

        c_data = map_tenrai_to_character_data(raw_data)

        if not character.mal_link and c_data.get("mal_link"):
            character.mal_link = c_data["mal_link"]
        for column in _CHARACTER_NAME_COLUMNS:
            if not getattr(character, column) and c_data.get(column):
                setattr(character, column, c_data[column])

        # Last, so a download failure cannot cost us the cheap columns above.
        if (
            cover_needs_download(
                character.photo_file, "character", str(character.system_id)
            )
            and c_data.get("photo_url")
        ):
            key = _download_cover(character, "character", c_data["photo_url"])
            if key:
                character.photo_file = key

    except Exception as e:
        logger.error(
            "MAL Autofill failed for Character ID %s (MAL %s): %s",
            character.system_id,
            mal_id,
            e,
        )
        fetch_failed("MAL", str(e))


def _game_owner_type(entry) -> str:
    """The media-type key of a Game or HGame row - whose credits, tags and
    cover folder the shared game autofills write."""
    from app.models.media_sync import MEDIA_TYPE_FOR_MODEL

    return MEDIA_TYPE_FOR_MODEL[type(entry)]


def _has_column(entry, column: str) -> bool:
    """Whether the entry's own table has this column. h_game lacks several of
    Game's, and a setattr would otherwise leave a stray, unsaved attribute."""
    return column in type(entry).__table__.columns


def _fill_game_cover(game, image_url) -> None:
    """Downloads `image_url` as the entry's cover when it has none - the
    if-empty rule every game-cover source shares."""
    if not image_url:
        return
    owner_type = _game_owner_type(game)
    if not cover_needs_download(game.cover_image_file, owner_type, str(game.system_id)):
        return
    key = _download_cover(game, owner_type, image_url)
    if key:
        game.cover_image_file = key


def autofill_game_from_igdb(
    game, db: Session, *, cover: bool = True, additive_tags: bool = True
) -> None:
    """
    Enriches a single Game or HGame entry with IGDB data. Does not commit —
    the caller is responsible.

    One function for both tables: the credits, tags and cover are written
    under the entry's own media type, a tag or credit whose scope does not
    include that type is skipped (an h-game takes the studio and no tag - no
    publisher, and no genre, theme, mode or platform: game_genre and
    game_theme serve game alone, and h-game's own h_game_genre and
    h_game_theme are gated vocabularies with no aliases, hand-entered), and
    the DLC parent is looked up in the entry's own table.

    Nothing already set by the admin is replaced: the columns, credits and
    cover are fill-only, and the tags (below) are only ever added. That
    includes game_name_en, which is the entry's identity and often a deliberate
    shorthand, so it is never touched at all. IGDB writes no completion time:
    the three `hltb_*` columns are HowLongToBeat's (autofill_hltb_source).

    A fetch that fails is reported (fetch_failed): "no such record" when IGDB
    answers that no game has the id, "unavailable" when IGDB could not be
    asked. A developer or publisher IGDB names that cannot be credited - a
    name several companies answer to, an IGDB id two of them hold - is
    skipped with a warning (fetch_warning).

    IGDB's `summary` is mapped but not stored: the games table has no summary
    column by design — a synopsis lives in the entry's notes, written by hand.

    IGDB's genres, themes, modes and platforms are recorded against a game
    and tagged through the alias layer (record_source_values): into blank
    fields only in Fill (`additive_tags` False), added beside what is there
    in Replace. A value no alias resolves is pending review, never stored
    raw. An h-game records and tags none of them.

    `cover=False` leaves the cover alone. The h-game fill passes it because
    IGDB is its last cover source, not its first: IGDB runs early for the
    appid Steam keys off, and its cover waits for autofill_game_cover_from_igdb
    once DLsite and Steam have had their turn.
    """
    from app.utils.credit_roles import CREDIT_ROLES

    igdb_id = game.igdb_id
    if not igdb_id:
        return
    owner_type = _game_owner_type(game)
    model = type(game)

    try:
        raw_data = fetch_igdb_game(igdb_id)
        if not raw_data:
            fetch_failed("IGDB", "unavailable")
            return

        g_data = map_igdb_to_game_data(raw_data)

        fill_date(game, "release_date", g_data.get("release_date"))
        if not game.igdb_link and g_data.get("igdb_link"):
            game.igdb_link = g_data["igdb_link"]

        # The appid and the link are one identity, not two columns: adopt
        # IGDB's Steam pair only when the entry carries neither. A hand-typed
        # link whose appid is still blank must not be paired with IGDB's
        # appid, which can name a different app entirely - a different
        # edition, or a bundle.
        if not game.steam_appid and not game.steam_link and g_data.get("steam_appid"):
            game.steam_appid = g_data["steam_appid"]
            game.steam_link = g_data["steam_link"]

        # A game's developer IS its studio; the publisher is the third entity
        # target. Each role is written only while the media entry has no
        # credit in it; otherwise IGDB's ids are only added to the companies
        # already credited. A company is found by IGDB id, then by name, and
        # created when new (fill_igdb_company_credits); what cannot be
        # credited is reported as a warning on the result. H-game has no
        # publisher role, so IGDB's publishers are not used there.
        for role, companies in (
            ("studio", g_data.get("developers")),
            ("publisher", g_data.get("publishers")),
        ):
            if owner_type not in CREDIT_ROLES[role].media_types:
                continue
            for problem in fill_igdb_company_credits(
                db, owner_type, game.system_id, role, companies or []
            ):
                logger.warning(
                    "IGDB %s for %s %s: %s", role, owner_type, game.system_id, problem
                )
                fetch_warning("IGDB", problem)

        # IGDB speaks English; the vocabulary is Chinese. Every value is
        # recorded against the entry, and one no alias resolves is pending
        # review - never stored raw, never dropped silently. One IGDB name may
        # resolve to several values ("PlayStation 4" is both the PlayStation
        # family and the PS4 console) and several names to one.
        record_source_values(
            db,
            game,
            owner_type,
            "igdb",
            {
                "genre": g_data.get("genres"),
                "theme": g_data.get("themes"),
                "mode": g_data.get("game_modes"),
                "platform": g_data.get("platforms"),
            },
            additive=additive_tags,
        )

        # parent_game is why IGDB was chosen over RAWG: it resolves the DLC
        # link automatically. A parent not yet in the database leaves the
        # column null - the user can fill it in later, which is exactly why
        # base_game_id is nullable for a DLC.
        #
        # IGDB also sets parent_game on a remaster or an edition, which is
        # entered as a Base Game - and a Base Game with a parent violates
        # ck_games_base_no_parent. Adopting it anyway fails the flush, and the
        # runner rolls back the whole fill, cover included, on every run.
        parent_igdb_id = g_data.get("parent_igdb_id")
        if (
            game.base_game_id is None
            and parent_igdb_id
            and game.game_type != "Base Game"
        ):
            parent = (
                db.query(model)
                .filter(
                    model.igdb_id == parent_igdb_id, model.system_id != game.system_id
                )
                .first()
            )
            if parent is not None:
                game.base_game_id = parent.system_id

        # Last, so a download failure cannot cost us the cheap columns above.
        if cover:
            _fill_game_cover(game, g_data.get("cover_image_url"))

    except IGDBNotFound:
        logger.warning(
            "IGDB has no game %s for %s ID %s", igdb_id, owner_type, game.system_id
        )
        fetch_failed("IGDB", "no such record")
    except RetryError as e:
        logger.error(
            "IGDB Autofill failed for %s ID %s (IGDB %s): %s",
            owner_type,
            game.system_id,
            igdb_id,
            e,
        )
        fetch_failed("IGDB", "unavailable")
    except Exception as e:
        logger.error(
            "IGDB Autofill failed for %s ID %s (IGDB %s): %s",
            owner_type,
            game.system_id,
            igdb_id,
            e,
        )
        fetch_failed("IGDB", str(e))


def autofill_igdb_id_from_link(game) -> None:
    """
    The igdb_id of a Game or HGame that has an IGDB link and no id, looked up
    by the link's slug (`www.igdb.com/games/<slug>`) in one IGDB request.
    Does not commit.

    The public link carries only a slug, so apply_extract_igdb_id - which
    stays pure and reads an id only out of an API URL - cannot supply one;
    without this an entry whose link was pasted by hand would never be
    fetched. Runs before autofill_game_from_igdb wherever that runs: the
    single Replace (the Add page's save, Save & Replace, the Autofill button)
    and Fill. An entry with an id, or a link with no slug, costs nothing. A
    slug IGDB does not know is reported as "no such record", an IGDB that
    could not be asked as "unavailable"; either way the id stays empty.
    """
    if game.igdb_id is not None:
        return
    slug = igdb_slug(game.igdb_link)
    if not slug:
        return
    try:
        igdb_id = fetch_igdb_id_by_slug(slug)
    except IGDBNotFound:
        logger.warning("IGDB has no game with the slug %r (%s)", slug, game.system_id)
        fetch_failed("IGDB", "no such record")
        return
    except Exception as e:
        logger.error("IGDB slug lookup failed for %r (%s): %s", slug, game.system_id, e)
        fetch_failed("IGDB", "unavailable")
        return
    if igdb_id is None:
        fetch_failed("IGDB", "unavailable")
        return
    game.igdb_id = igdb_id


def autofill_game_cover_from_igdb(game) -> None:
    """
    IGDB's cover alone, for an entry that still has none - the h-game fill's
    last cover source. Costs one IGDB request, and none at all when the entry
    already has a cover or no igdb_id. Does not commit. An unknown id or an
    unavailable IGDB is not reported again here: autofill_game_from_igdb ran
    on the same id first and reported it.
    """
    igdb_id = game.igdb_id
    if not igdb_id:
        return
    owner_type = _game_owner_type(game)
    if not cover_needs_download(game.cover_image_file, owner_type, str(game.system_id)):
        return

    try:
        raw_data = fetch_igdb_game(igdb_id)
        if not raw_data:
            return
        _fill_game_cover(game, map_igdb_to_game_data(raw_data).get("cover_image_url"))
    except (IGDBNotFound, RetryError):
        # autofill_game_from_igdb, which runs first on the same id, has
        # already reported this; a second line for one fault adds nothing.
        return
    except Exception as e:
        logger.error(
            "IGDB cover fill failed for %s ID %s (IGDB %s): %s",
            owner_type,
            game.system_id,
            igdb_id,
            e,
        )
        fetch_failed("IGDB", str(e))


def autofill_cover_from_steam(game) -> None:
    """
    Steam's portrait library capsule as the entry's cover, when it has none.
    Does not commit.

    autofill_game_from_steam writes no cover, on either table; this and
    autofill_cover_from_steam_header are the Steam cover sources. A game calls
    it after IGDB, as the fallback; an h-game calls it before IGDB, after
    DLsite.
    """
    appid = game.steam_appid
    if not appid:
        return
    owner_type = _game_owner_type(game)
    if not cover_needs_download(game.cover_image_file, owner_type, str(game.system_id)):
        return

    try:
        _fill_game_cover(game, fetch_steam_library_capsule_url(appid))
    except Exception as e:
        logger.error("Steam cover fill failed for app %s: %s", appid, e)
        fetch_failed("Steam", str(e))


def autofill_cover_from_steam_header(game) -> None:
    """
    Steam's landscape header image as the entry's cover, when it still has
    none - every game-cover chain's last resort. Does not commit.

    The portrait capsule is preferred but lives at an unhashed CDN path that
    newer apps no longer serve; the storefront's `header_image` names the
    hashed path, so it is the one Steam artwork every app has. It is
    landscape, which is why it comes after every portrait source, IGDB's
    included. Costs one storefront request, and none at all when the entry
    already has a cover or no appid. An app the storefront has no record of,
    or a storefront that could not be asked, is not reported again here:
    autofill_game_from_steam ran first and reported it.
    """
    appid = game.steam_appid
    if not appid:
        return
    owner_type = _game_owner_type(game)
    if not cover_needs_download(game.cover_image_file, owner_type, str(game.system_id)):
        return

    try:
        _fill_game_cover(game, steam_header_image_url(fetch_steam_appdetails(appid, cc="us")))
    except (SteamNotFound, RetryError, SteamLimitUsedUp):
        # autofill_game_from_steam asked the storefront for the same app
        # first and has already reported what it answered - a used-up
        # window included.
        return
    except Exception as e:
        logger.error("Steam header cover fill failed for app %s: %s", appid, e)
        fetch_failed("Steam", str(e))


def autofill_h_game_from_dlsite(h_game, db: Session) -> None:
    """
    Enriches a single HGame entry from its DLsite product record. Does not
    commit - the caller is responsible.

    Keyed by the product id in dlsite_link_jp, else dlsite_link_tw - both
    name the same product. Fill-only throughout, and three things only: the
    release date, the circle or brand as the studio credit, and the cover.
    DLsite is the h-game fill's first cover source, ahead of Steam and IGDB.

    The studio credit is written through replace_credits under the entry's
    own media type, which resolves the name to its company record or creates
    one - by name alone, DLsite giving no company id - and only when the
    entry has no studio credit yet.

    A failed fetch is reported (fetch_failed): "no such record" when DLsite
    has no product under the id, "unavailable" when it could not be asked.
    """
    product_id = dlsite_product_id_for(h_game)
    if not product_id:
        return
    owner_type = _game_owner_type(h_game)

    try:
        raw_data = fetch_dlsite_product(product_id)
        if not raw_data:
            fetch_failed("DLsite", "unavailable")
            return

        d_data = map_dlsite_to_h_game_data(raw_data)

        fill_date(h_game, "release_date", d_data.get("release_date"))

        maker = d_data.get("maker_name")
        if maker and not credit_names(db, h_game.system_id, "studio"):
            replace_credits(db, owner_type, h_game.system_id, "studio", [maker])

        # Last, so a download failure cannot cost us the cheap columns above.
        _fill_game_cover(h_game, d_data.get("cover_image_url"))

    except DLsiteNotFound:
        logger.warning(
            "DLsite has no product %s for %s ID %s", product_id, owner_type, h_game.system_id
        )
        fetch_failed("DLsite", "no such record")
    except RetryError as e:
        logger.error(
            "DLsite Autofill failed for %s ID %s (DLsite %s): %s",
            owner_type,
            h_game.system_id,
            product_id,
            e,
        )
        fetch_failed("DLsite", "unavailable")
    except Exception as e:
        logger.error(
            "DLsite Autofill failed for %s ID %s (DLsite %s): %s",
            owner_type,
            h_game.system_id,
            product_id,
            e,
        )
        fetch_failed("DLsite", str(e))


# Written only when the column is empty. The list price is Steam's `initial`,
# which a sale does not move; the sale price itself is not kept anywhere.
STEAM_FILL_ONLY_COLUMNS = (
    "price_original_us",
    "price_original_jp",
    "price_original_tw",
    "achievements_total",
)

# Overwritten by Replace, written only when empty by Fill. With the two
# progress columns below, this is what the game Replace exists for.
STEAM_OVERWRITE_COLUMNS = ("metacritic_score",)


def _steam_write(game, column: str, value, overwrite: bool) -> None:
    """One Steam value: overwrites when `overwrite` (Replace), else only into
    an empty column (Fill). A value of None never writes."""
    if value is None or not _has_column(game, column):
        return
    if overwrite or getattr(game, column, None) is None:
        setattr(game, column, value)


def autofill_game_from_steam(game, db: Session, *, overwrite: bool = True) -> None:
    """
    Enriches a single Game or HGame entry with Steam data. Does not commit —
    the caller is responsible. A column the entry's table lacks is never
    written: an h-game has no hours_played and no Metacritic score.

    Columns and the Metacritic reference row only: no tag, no credit and no
    cover, so this never touches the alias layer and cannot produce an
    untranslated term. Both fills take a
    Steam cover separately, through autofill_cover_from_steam. `metacritic_user_score` is
    deliberately absent — Steam does not publish it.

    The prices and the achievement total are written only where empty, by
    every caller. The Metacritic score and the two progress columns follow
    `overwrite`: Replace (bulk, the Autofill button, Save & Replace) passes
    True and rewrites them, which is what makes a bulk Replace worth having
    for games; Fill passes False and writes them only where empty. The
    Metacritic page link that rides on the same answer is a reference row,
    written only when the entry has none (_write_metacritic_source).

    The two progress columns pass two guards first. `steam_progress_sync` is
    False for a game owned here but played elsewhere, and stops them outright.
    A zero or unknown value is then skipped even when the lock is open: a game
    owned but never launched on Steam reports 0 minutes, and writing that over
    a hand-typed figure would destroy the only record of it.

    STEAM_ENABLED=false is Steam switched off: nothing is asked and nothing
    is reported. Otherwise a failure is reported (fetch_failed): "no such
    record" when no region has a storefront record of the app, "unavailable"
    when the storefront could not be asked; "Web API credentials not set"
    when the progress would be read (the lock is open and Replace overwrites,
    or a progress column is empty) but STEAM_API_KEY / STEAM_ID are missing;
    "library unavailable" when they are set and the owned-games list cannot
    be read. A region without a record while another has one is ordinary,
    and so is an app the library does not list.
    """
    appid = game.steam_appid
    if not appid or not settings.steam_enabled:
        return

    try:
        payloads = {}
        not_found = 0
        for cc in REGIONS:
            try:
                data = fetch_steam_appdetails(appid, cc=cc)
            except SteamNotFound:
                not_found += 1
                continue
            if data:
                payloads[cc] = data

        if not payloads:
            fetch_failed(
                "Steam", "no such record" if not_found == len(REGIONS) else "unavailable"
            )
            return

        s_data = map_steam_to_game_data(payloads)

        for column in STEAM_FILL_ONLY_COLUMNS:
            _steam_write(game, column, s_data.get(column), overwrite=False)

        for column in STEAM_OVERWRITE_COLUMNS:
            _steam_write(game, column, s_data.get(column), overwrite)

        _write_metacritic_source(game, db, s_data.get("metacritic_url"))

        # is_free is not written to any column (there is no such column to
        # write); it exists only to make a free game's null prices legible in
        # the logs rather than looking like a fetch that silently came back
        # empty. Debug, not info/warning: a normal library has enough free
        # games that one line per game per run would drown out everything
        # else, and a null price here is never itself an error to flag.
        if s_data.get("is_free"):
            logger.debug(
                "Steam app %s is free; its null prices are expected, not missing data.",
                appid,
            )

        # Guard one: an entry marked "played elsewhere" keeps its hand-typed
        # progress untouched. None (never asked) is not the same as False and
        # is treated as permission.
        if game.steam_progress_sync is False:
            return

        progress_columns = [
            c for c in ("hours_played", "achievements_earned") if _has_column(game, c)
        ]
        if not overwrite and all(getattr(game, c) is not None for c in progress_columns):
            return
        if not web_api_configured():
            fetch_failed("Steam", "Web API credentials not set")
            return

        # Guard two: even with the lock open, a zero or unknown value must
        # not overwrite a real one already on the entry. The library is one
        # cached request per run; fetch_player_achievements reads it too.
        owned = fetch_owned_games()
        if owned is None:
            fetch_failed("Steam", "library unavailable")
        if _has_column(game, "hours_played"):
            minutes = (owned or {}).get(appid)
            if minutes:
                _steam_write(game, "hours_played", round(minutes / 60, 1), overwrite)

        earned = fetch_player_achievements(appid)
        if earned:
            _steam_write(game, "achievements_earned", earned, overwrite)

    except SteamLimitUsedUp:
        # Never waited out: the storefront window is spent, so Steam is
        # skipped for this media entry and what it holds is kept.
        fetch_warning("Steam", STEAM_USED_UP)
    except RetryError as e:
        logger.error("Steam autofill failed for app %s: %s", appid, e)
        fetch_failed("Steam", "unavailable")
    except Exception as e:
        logger.error("Steam autofill failed for app %s: %s", appid, e)
        fetch_failed("Steam", str(e))


def _write_metacritic_source(game, db: Session, url: Optional[str]) -> None:
    """
    The game's Metacritic reference row, from the url Steam's appdetails
    answered (already normalised by map_steam_to_game_data). Fill-only,
    through upsert_main_source, so a hand-entered row wins; no url, no row.
    """
    if db is None or not url:
        return
    from app.services.domain.sources import upsert_main_source
    from app.utils.source_fields import METACRITIC_VALUE

    upsert_main_source(db, game.system_id, "reference", METACRITIC_VALUE, url)


# The three completion-time columns HowLongToBeat fills, on games and h_game.
HLTB_TIME_COLUMNS = ("hltb_main", "hltb_main_extra", "hltb_completionist")


def _release_year(entry) -> Optional[int]:
    """The year of an ISO-shaped release_date ("2022", "2022-02", ...)."""
    value = getattr(entry, "release_date", None) or ""
    return int(value[:4]) if value[:4].isdigit() else None


def hltb_search_names(entry) -> tuple[list[str], list[str]]:
    """
    (Latin names, every name) a game is searched and matched by: the search
    term is the first Latin name - English, then romanised, then each alt
    fragment - because the site's search is English; the Japanese name joins
    the match only. An entry with no Latin name is never searched.
    """
    names = entry.names_dict
    latin = names_of(names, ("en", "roman", "alt"))
    return latin, latin + names_of(names, ("jp",))


def autofill_hltb_source(game, db: Session, *, overwrite: bool = True) -> bool:
    """
    HowLongToBeat for one Game or HGame: the game page reference row and the
    three completion times, all off the one search result that is this
    game. Works on either table - both carry en / roman / alt / jp names, a
    release_date and the hltb_* columns. Does not commit, and never raises.

    Which result is this game:

    - An entry with no HowLongToBeat row is searched by name and matched by
      hltb_utils.pick_hltb_game - exactly one confident candidate or none.
    - An entry that already has the row - fetched, or typed by hand - is
      searched by name too, and the result whose game id is the stored
      link's is taken. No such result keeps everything stored: not a
      failure, and not a miss. A row whose url carries no game id is not
      searched at all.

    What is written: the row only when the entry has none (fill-only, so a
    hand-entered row wins); the three times from comp_main, comp_plus and
    comp_100 (hltb_utils.hltb_times), seconds to hours, a 0 never written.
    `overwrite` is True for Replace (bulk, the Autofill button, Save &
    Replace), which rewrites the times, and False for Fill, which writes
    them only where empty.

    Misses are stored on the entry: `hltb_missed_at` is stamped when the
    search finds no match and cleared when one is found. Fill
    (overwrite=False) skips a stamped entry, and an entry whose row and three
    times are all present; Replace always asks and so retries a miss.

    A search that could not be made (the endpoint, the token, a 429, an
    unreadable answer) is reported - fetch_failed("HowLongToBeat", reason) -
    and is not a miss. HLTB_ENABLED=false asks nothing and stamps nothing.
    Returns True when the row was added.
    """
    from app.services.domain.sources import find_main_source, upsert_main_source
    from app.utils.source_fields import HOWLONGTOBEAT_VALUE

    if not settings.hltb_enabled:
        return False
    if not overwrite and game.hltb_missed_at is not None:
        return False

    latin, every_name = hltb_search_names(game)
    if not latin:
        return False

    row = find_main_source(db, game.system_id, "reference", HOWLONGTOBEAT_VALUE)
    stored_id = None
    if row is not None:
        stored_id = hltb_game_id_from_link(row.url)
        if stored_id is None:
            return False
        if not overwrite and all(getattr(game, c) is not None for c in HLTB_TIME_COLUMNS):
            return False

    try:
        record = find_hltb_game(latin[0], every_name, _release_year(game), game_id=stored_id)
    except HLTBUnavailable as e:
        fetch_failed("HowLongToBeat", str(e))
        return False

    if record is None:
        if row is None:
            game.hltb_missed_at = get_taipei_now()
        return False

    game.hltb_missed_at = None
    for column, hours in hltb_times(record).items():
        if hours is not None and (overwrite or getattr(game, column) is None):
            setattr(game, column, hours)

    if row is not None:
        return False
    return upsert_main_source(
        db,
        game.system_id,
        "reference",
        HOWLONGTOBEAT_VALUE,
        hltb_link_for(int(record["game_id"])),
    )
