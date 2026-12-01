"""External-source enrichment (MAL / IMDb / Comic Vine) for single entries.

Every autofill swallows its source's failure, so the other sources still run
and what they wrote is kept, and records it with `fetch_failed` for the
runner (app/services/fetch_report.py)."""

import logging
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session
from tenacity import RetryError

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
from app.services.domain.anime_movie import sync_ona_release_date
from app.services.domain.credits import (
    AmbiguousNameError,
    credit_existing,
    credit_names,
    fill_credits_by_name,
    fill_mal_credits,
    find_person,
    match_existing_credits,
    replace_credits,
    replace_tags,
    tag_values,
)
from app.services.fetch_report import fetch_failed, fetch_warning
from app.services.integrations.anidb import fetch_anidb_anime
from app.services.integrations.anilist import anilist_record
from app.services.integrations.comicvine import RecordNotFound as ComicVineNotFound
from app.services.integrations.comicvine import fetch_comicvine_volume
from app.services.integrations.dlsite import fetch_dlsite_product
from app.services.integrations.ehentai import fetch_ehentai_gallery
from app.services.integrations.hltb import find_hltb_game_id
from app.services.integrations.igdb import fetch_igdb_game, fetch_igdb_time_to_beat
from app.services.integrations.image_manager import (
    cover_needs_download,
    download_cover_image,
)
from app.services.integrations.imdb import fetch_imdb_data
from app.services.integrations.omdb import fetch_omdb_season_data
from app.services.integrations.openlibrary import RecordNotFound as OpenLibraryNotFound
from app.services.integrations.openlibrary import fetch_openlibrary_work
from app.services.integrations.steam import (
    fetch_owned_games,
    fetch_player_achievements,
    fetch_steam_appdetails,
    fetch_steam_library_capsule_url,
)
from app.services.integrations.tenrai import (
    fetch_tenrai_anime_data,
    fetch_tenrai_character_data,
    fetch_tenrai_manga_novel_data,
    fetch_tenrai_person_data,
    fetch_tenrai_producer_data,
)
from app.services.integrations.tmdb import (
    fetch_tmdb_person_data,
    fetch_tmdb_tv_season_data,
)
from app.utils.anidb_utils import map_anidb_to_hentai_data
from app.utils.anilist_utils import map_anilist_record
from app.utils.comicvine_utils import map_comicvine_to_comic_data
from app.utils.constants import H_COMIC_REGION_KR
from app.utils.credit_roles import CREDIT_ROLES
from app.utils.dlsite_utils import dlsite_product_id_for, map_dlsite_to_h_game_data
from app.utils.ehentai_utils import ehentai_gallery_key_for, map_ehentai_to_h_comic_data
from app.utils.hltb_utils import hltb_link_for
from app.utils.igdb_utils import map_igdb_to_game_data
from app.utils.imdb_utils import (
    _derive_tv_season_airing_status,
    _parse_season_number,
    map_imdb_to_cartoon_data,
    map_imdb_to_movie_data,
    map_imdb_to_tv_show_data,
)
from app.utils.name_normalize import names_of, split_names
from app.utils.openlibrary_utils import map_openlibrary_to_book_data
from app.utils.steam_utils import (
    REGIONS,
    map_steam_to_game_data,
    steam_header_image_url,
)
from app.utils.tenrai_utils import (
    anime_release_date_tw,
    anime_runtime_min,
    map_tenrai_credits,
    map_tenrai_to_anime_data,
    map_tenrai_to_anime_movie_data,
    map_tenrai_to_book_data,
    map_tenrai_to_character_data,
    map_tenrai_to_manga_data,
    map_tenrai_to_person_data,
    map_tenrai_to_studio_data,
)
from app.utils.tmdb_utils import map_tmdb_to_person_data

logger = logging.getLogger(__name__)


def _write_tenrai_reference_rows(db, media_type: str, entry, j_data) -> None:
    """
    Tenrai's Official site and Twitter links, as media_source reference rows.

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


def autofill_from_anilist(entry, anilist_type: str, db: Session = None) -> None:
    """
    AniList's score and two all-time ranks for one entry, plus its own link.

    One function for all four media types: they carry the same three columns
    and differ only in which AniList type they query, so four copies would be
    four places to fix one bug.

    Reads through the run-scoped cache, so a bulk run has already fetched this
    entry in a block of 50. The single-entry Replace hook gets no pre_run, and
    anilist_record falls back to a one-id fetch there.

    All three columns are overwrite fields - a score and a rank drift, which
    is what Replace is for - but a None NEVER overwrites a real value. An
    idMal can resolve to a stub record carrying nulls, and without the
    per-value guard a Replace would blank a good score with it.
    """
    mal_id = entry.mal_id
    if not mal_id:
        return

    try:
        mapped = map_anilist_record(anilist_record(mal_id, anilist_type))

        for column in _ANILIST_COLUMNS:
            value = mapped.get(column)
            if value is not None:
                setattr(entry, column, value)

        if db is not None and mapped.get("anilist_link"):
            from app.services.domain.sources import upsert_main_source
            from app.utils.source_fields import ANILIST_VALUE

            upsert_main_source(
                db, entry.system_id, "reference", ANILIST_VALUE,
                mapped["anilist_link"],
            )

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
    anime: Anime, force_replace_ratings: bool = True, db: Session = None
) -> None:
    """
    Dedicated logic to fetch MAL data via Tenrai and enrich a single Anime entry.
    Fills empty fields and overwrites ratings/rankings if instructed.
    """
    mal_id = anime.mal_id
    if not mal_id:
        return

    anime.mal_id = mal_id

    try:
        # MAL Fetch Anime and Anime Movies
        raw_data = fetch_tenrai_anime_data(mal_id)
        if not raw_data:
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
        if anime.release_date_jp is None:
            anime.release_date_jp = j_data.get("release_date_jp")
        # TW takes MAL's date too, except on an entry typed Movie: the entry's
        # own airing type decides (just filled above when it was empty).
        if anime.release_date_tw is None:
            anime.release_date_tw = anime_release_date_tw(
                j_data.get("release_date_jp"), anime.airing_type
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
            key = download_cover_image(
                j_data.get("cover_image_url"), "anime", str(anime.system_id)
            )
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
        raw_data = fetch_tenrai_anime_data(mal_id)
        if not raw_data:
            return

        j_data = map_tenrai_to_anime_data(raw_data)

        if hentai.airing_status is None:
            hentai.airing_status = j_data.get("airing_status")
        # The anime mapper's JP date: a hentai has the one release date.
        if hentai.release_date is None:
            hentai.release_date = j_data.get("release_date_jp")
        if hentai.ep_total is None:
            hentai.ep_total = j_data.get("ep_total")
        _write_tenrai_reference_rows(db, "hentai", hentai, j_data)

        if (
            cover_needs_download(hentai.cover_image_file, "hentai", str(hentai.system_id))
            and j_data.get("cover_image_url")
        ):
            key = download_cover_image(
                j_data.get("cover_image_url"), "hentai", str(hentai.system_id)
            )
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


def autofill_hentai_from_anidb(hentai, db: Session = None) -> None:
    """
    Fills what MAL left blank on a hentai entry from its AniDB anime record.
    Does not commit - caller is responsible.

    Runs after autofill_hentai_from_mal and is fill-only throughout, so MAL's
    values - its cover above all - win whenever both have one. Writes the
    release date (`startdate`), the airing status (derived from the dates),
    the episode count (`episodecount`), the cover (`picture`) and the
    Official site reference row (`url`). Never the names: they are the
    entry's identity.

    Spends no request when the four columns are already filled, and none
    when AniDB is disabled or halted (app/services/integrations/anidb.py).
    """
    anidb_id = hentai.anidb_id
    if not anidb_id:
        return
    needs_cover = cover_needs_download(
        hentai.cover_image_file, "hentai", str(hentai.system_id)
    )
    if (
        hentai.airing_status
        and hentai.release_date
        and hentai.ep_total is not None
        and not needs_cover
    ):
        return

    try:
        record = fetch_anidb_anime(anidb_id)
        if record is None:
            return

        a_data = map_anidb_to_hentai_data(record)

        if not hentai.airing_status and a_data.get("airing_status"):
            hentai.airing_status = a_data["airing_status"]
        if not hentai.release_date and a_data.get("release_date"):
            hentai.release_date = a_data["release_date"]
        if hentai.ep_total is None and a_data.get("ep_total"):
            hentai.ep_total = a_data["ep_total"]
        if db is not None:
            from app.services.domain.sources import upsert_main_source
            from app.utils.source_fields import OFFICIAL_SITE_VALUE

            upsert_main_source(
                db, hentai.system_id, "reference", OFFICIAL_SITE_VALUE,
                a_data.get("official_link"),
            )

        # Last, so a download failure cannot cost us the cheap columns above.
        if a_data.get("cover_image_url") and cover_needs_download(
            hentai.cover_image_file, "hentai", str(hentai.system_id)
        ):
            key = download_cover_image(
                a_data["cover_image_url"], "hentai", str(hentai.system_id)
            )
            if key:
                hentai.cover_image_file = key

    except Exception as e:
        logger.error(
            "AniDB Autofill failed for Hentai ID %s (AniDB %s): %s",
            hentai.system_id,
            anidb_id,
            e,
        )
        fetch_failed("AniDB", str(e))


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
        raw_data = fetch_tenrai_manga_novel_data(mal_id)
        if not raw_data:
            return

        j_data = map_tenrai_to_manga_data(raw_data)

        if h_comic.serialization_status is None:
            h_comic.serialization_status = j_data.get("serialization_status")
        if h_comic.release_date is None:
            h_comic.release_date = j_data.get("release_date")
        if h_comic.end_date is None:
            h_comic.end_date = j_data.get("end_date")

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
            key = download_cover_image(
                j_data.get("cover_image_url"), "h-comic", str(h_comic.system_id)
            )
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


def autofill_h_comic_from_ehentai(h_comic, db: Session) -> None:
    """
    Enriches a single h-comic entry from its E-Hentai gallery. Does not
    commit - the caller is responsible.

    The h-comic fill's second source, run after MAL and fill-only, so it
    supplies only what MAL left empty. Keyed by the gallery id and token in
    ehentai_link. Two things only: the cover, which is what MAL most often
    lacks for a doujinshi, and the `artist:` tags as the illustrator (繪師)
    credit, written only when the entry has no illustrator yet.

    Nothing else is read: the gallery's `posted` is its upload date, not the
    work's release, and its title is an uploader's, not the entry's name.
    """
    key = ehentai_gallery_key_for(h_comic)
    if not key:
        return
    gid, token = key

    try:
        record = fetch_ehentai_gallery(gid, token)
        if not record:
            return

        e_data = map_ehentai_to_h_comic_data(record)

        artists = e_data.get("artists")
        if artists and not credit_names(db, h_comic.system_id, "illustrator"):
            try:
                # Every name is checked before anything is written, so an
                # ambiguous second artist cannot leave the first credited.
                for name in artists:
                    find_person(db, name)
                replace_credits(db, "h-comic", h_comic.system_id, "illustrator", artists)
            except AmbiguousNameError as e:
                # Two people already answer to a name. Leave the credit for
                # the owner to pick, and still take the cover below.
                logger.warning(
                    "E-Hentai illustrator skipped for H-Comic ID %s: %s",
                    h_comic.system_id,
                    e,
                )

        # Last, so a download failure cannot cost us the credit above.
        if (
            cover_needs_download(h_comic.cover_image_file, "h-comic", str(h_comic.system_id))
            and e_data.get("cover_image_url")
        ):
            cover = download_cover_image(
                e_data.get("cover_image_url"), "h-comic", str(h_comic.system_id)
            )
            if cover:
                h_comic.cover_image_file = cover

    except Exception as e:
        logger.error(
            "E-Hentai Autofill failed for H-Comic ID %s (gallery %s): %s",
            h_comic.system_id,
            gid,
            e,
        )
        fetch_failed("E-Hentai", str(e))


def autofill_anime_movie_from_mal(
    anime_movie: AnimeMovies,
    force_replace_ratings: bool = True,
    db: Session = None,
) -> None:
    """
    Fetches Tenrai data for a single AnimeMovies entry and fills/overwrites fields.
    Does not commit — caller is responsible.
    """
    mal_id = anime_movie.mal_id
    if not mal_id:
        return

    try:
        raw_data = fetch_tenrai_anime_data(mal_id)
        if not raw_data:
            return

        j_data = map_tenrai_to_anime_movie_data(raw_data)

        # Fill-only, with Not Released - the status a new anime movie starts
        # at - counting as unfilled: MAL may only ever move it forward.
        if anime_movie.release_status in (None, "Not Released") and j_data.get(
            "release_status"
        ):
            anime_movie.release_status = j_data["release_status"]
        if anime_movie.release_date_jp is None:
            anime_movie.release_date_jp = j_data.get("release_date_jp")
            sync_ona_release_date(db, anime_movie)
        _write_tenrai_reference_rows(db, "anime-movie", anime_movie, j_data)
        _write_mal_credits(db, "anime-movie", anime_movie, raw_data)

        if force_replace_ratings or anime_movie.mal_rating is None:
            anime_movie.mal_rating = j_data.get("mal_rating") or anime_movie.mal_rating
        if force_replace_ratings or anime_movie.mal_rank is None:
            raw_rank = j_data.get("mal_rank")
            anime_movie.mal_rank = str(raw_rank) if raw_rank else anime_movie.mal_rank

        if (

            cover_needs_download(anime_movie.cover_image_file, "anime-movie", str(anime_movie.system_id))

            and j_data.get("cover_image_url")

        ):
            key = download_cover_image(
                j_data.get("cover_image_url"), "anime-movie", str(anime_movie.system_id)
            )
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
    manga: Manga, force_replace_ratings: bool = True, db: Session = None
) -> None:
    """
    Enriches a single Manga entry with Tenrai API data. Does not commit — caller is responsible.
    Fill-only: serialization_status, release_date, end_date.
    vol_total and ch_total are filled only when serialization_status == "完結".
    Ratings always replaced when force_replace_ratings=True.
    With a session, MAL's authors are credited into an empty author or
    illustrator role (_write_mal_credits).
    """
    mal_id = manga.mal_id
    if not mal_id:
        return

    try:
        raw_data = fetch_tenrai_manga_novel_data(mal_id)
        if not raw_data:
            return

        j_data = map_tenrai_to_manga_data(raw_data)

        if manga.serialization_status is None:
            manga.serialization_status = j_data.get("serialization_status")
        if manga.release_date is None:
            manga.release_date = j_data.get("release_date")
        if manga.end_date is None:
            manga.end_date = j_data.get("end_date")
        _write_mal_credits(db, "manga", manga, raw_data)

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
            key = download_cover_image(
                j_data.get("cover_image_url"), "manga", str(manga.system_id)
            )
            if key:
                manga.cover_image_file = key

    except Exception as e:
        logger.error("MAL Autofill failed for Manga ID %s (MAL %s): %s", manga.system_id, mal_id, e)
        fetch_failed("MAL", str(e))


def autofill_book_from_mal(
    book: Book, force_replace_ratings: bool = True, db: Session = None
) -> None:
    """
    Enriches a single Book entry with Tenrai API data. Does not commit — caller is responsible.
    Fill-only: serialization_status, release_date_jp, end_date.
    vol_total_original and ch_total are filled only when serialization_status == "完結".
    Ratings always replaced when force_replace_ratings=True.
    With a session, MAL's authors are credited into an empty author or
    illustrator role (_write_mal_credits).
    """
    mal_id = book.mal_id
    if not mal_id:
        return

    try:
        raw_data = fetch_tenrai_manga_novel_data(mal_id)
        if not raw_data:
            return

        j_data = map_tenrai_to_book_data(raw_data)

        if book.serialization_status is None:
            book.serialization_status = j_data.get("serialization_status")
        if book.release_date_jp is None:
            book.release_date_jp = j_data.get("release_date_jp")
        if book.end_date is None:
            book.end_date = j_data.get("end_date")
        _write_mal_credits(db, "book", book, raw_data)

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
            key = download_cover_image(
                j_data.get("cover_image_url"), "book", str(book.system_id)
            )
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
    status belong to the set, and are never touched. The first-publication date
    fills release_date_jp where blank; then a blank release_date_tw copies
    whatever release_date_jp holds, typed or just filled.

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

        if want_editions and ol_data.get("release_date_jp"):
            book.release_date_jp = ol_data.get("release_date_jp")
        if not book.release_date_tw and book.release_date_jp:
            book.release_date_tw = book.release_date_jp

        if want_authors and ol_data.get("author"):
            _credit_names(
                db, "Open Library", "book", book, "author", split_names(ol_data.get("author"))
            )

        if (

            cover_needs_download(book.cover_image_file, "book", str(book.system_id))

            and ol_data.get("cover_image_url")

        ):
            key = download_cover_image(
                ol_data.get("cover_image_url"), "book", str(book.system_id)
            )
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


def autofill_movie_from_imdb(movie: Movies, db: Session) -> None:
    """
    Fetches TMDB + OMDb data for a single Movies entry and fills/overwrites fields.
    Does not commit — caller is responsible.
    """
    if movie.imdb_id is None:
        return

    try:

        result = fetch_imdb_data(movie.imdb_id)
        tmdb_raw = result.get("tmdb_raw")
        omdb_raw = result.get("omdb_raw")

        mapped = map_imdb_to_movie_data(tmdb_raw, omdb_raw)

        # Fill-only fields
        if movie.length_min is None:
            movie.length_min = mapped.get("length_min")
        if not credit_names(db, movie.system_id, "director"):
            replace_credits(
                db, "movie", movie.system_id, "director", split_names(mapped.get("director"))
            )
        if movie.release_date_usa is None:
            movie.release_date_usa = mapped.get("release_date_usa")

        # Always overwrite imdb_rating if fetched
        fetched_rating = mapped.get("imdb_rating")
        if fetched_rating is not None:
            movie.imdb_rating = fetched_rating

        # Derive release_status from raw release_date. Fill-only, with Not
        # Released - the status a new movie starts at - counting as unfilled.
        if movie.release_status in (None, "Not Released") and tmdb_raw is not None:
            raw_date = tmdb_raw.get("release_date")
            if raw_date:
                try:
                    release_date = date.fromisoformat(raw_date)
                    movie.release_status = (
                        "Released"
                        if release_date <= date.today()
                        else "Not Released"
                    )
                except (ValueError, TypeError):
                    pass

        # Download cover image if missing
        if (
            cover_needs_download(movie.cover_image_file, "movie", str(movie.system_id))
            and mapped.get("cover_image_url")
        ):
            key = download_cover_image(
                mapped["cover_image_url"], "movie", str(movie.system_id)
            )
            if key:
                movie.cover_image_file = key

    except Exception as e:
        logger.error(
            "IMDb Autofill failed for Movie ID %s (IMDb %s): %s",
            movie.system_id,
            movie.imdb_id,
            e,
        )
        fetch_failed("IMDb", str(e))


def _fetch_omdb_season(imdb_id: str, season_part: Optional[str], omdb_raw) -> Optional[dict]:
    """
    The OMDb season listing for the season this entry is, which a season's
    own rating is computed from. Skipped when OMDb did not find the title;
    a failure leaves the season unrated rather than failing the autofill.
    """
    if omdb_raw is None:
        return None
    try:
        return fetch_omdb_season_data(imdb_id, _parse_season_number(season_part))
    except Exception as e:
        logger.error("OMDb season fetch failed for IMDb ID %s: %s", imdb_id, e)
        fetch_failed("OMDb", str(e))
        return None


def _write_imdb_ratings(entry, mapped: dict) -> None:
    """Overwrites the season's and the show's IMDb rating with whichever was fetched."""
    for field in ("imdb_rating", "imdb_series_rating"):
        fetched = mapped.get(field)
        if fetched is not None:
            setattr(entry, field, fetched)


def autofill_tv_show_from_imdb(tv_show: TVShows, db: Session) -> None:
    """
    Fetches TMDB + OMDb season data for a single TVShows entry and fills/overwrites fields.
    Does not commit — caller is responsible.
    """
    if tv_show.imdb_id is None:
        return

    try:
        result = fetch_imdb_data(tv_show.imdb_id)
        tmdb_raw = result.get("tmdb_raw")
        omdb_raw = result.get("omdb_raw")

        tmdb_season_raw = None
        if tmdb_raw is not None:
            tmdb_id = tmdb_raw.get("id")
            if tmdb_id:
                season_number = _parse_season_number(tv_show.season_part)
                tmdb_season_raw = fetch_tmdb_tv_season_data(tmdb_id, season_number)

        omdb_season_raw = _fetch_omdb_season(tv_show.imdb_id, tv_show.season_part, omdb_raw)

        mapped = map_imdb_to_tv_show_data(
            tmdb_raw, tmdb_season_raw, omdb_raw, omdb_season_raw
        )

        # Fill-only fields
        if tv_show.release_date is None:
            tv_show.release_date = mapped.get("release_date")
        if tv_show.ep_total is None:
            fetched_ep_total = mapped.get("ep_total")
            if fetched_ep_total:
                tv_show.ep_total = fetched_ep_total
        if tv_show.runtime_min is None:
            tv_show.runtime_min = mapped.get("runtime_min")

        _write_imdb_ratings(tv_show, mapped)

        # Derive airing_status (fill-only)
        if tv_show.airing_status is None:
            derived_status = _derive_tv_season_airing_status(
                mapped.get("_season_air_date"), mapped.get("_episodes")
            )
            if derived_status is not None:
                tv_show.airing_status = derived_status

        # Download cover image if missing
        if (
            cover_needs_download(tv_show.cover_image_file, "tv-show", str(tv_show.system_id))
            and mapped.get("cover_image_url")
        ):
            key = download_cover_image(
                mapped["cover_image_url"], "tv-show", str(tv_show.system_id)
            )
            if key:
                tv_show.cover_image_file = key

    except Exception as e:
        logger.error(
            "IMDb Autofill failed for TV Show ID %s (IMDb %s): %s",
            tv_show.system_id,
            tv_show.imdb_id,
            e,
        )
        fetch_failed("IMDb", str(e))


def autofill_cartoon_from_imdb(cartoon: Cartoon, db: Session) -> None:
    """
    Fetches TMDB + OMDb data for a single Cartoon entry and fills/overwrites fields.
    Routes to movie path (airing_type == "Movie") or TV path (airing_type == "TV").
    All other airing_type values skip autofill entirely.
    Does not commit — caller is responsible.
    """
    if cartoon.imdb_id is None:
        return
    if cartoon.airing_type not in {"Movie", "TV"}:
        return

    try:
        result = fetch_imdb_data(cartoon.imdb_id)
        tmdb_raw = result.get("tmdb_raw")
        omdb_raw = result.get("omdb_raw")

        if cartoon.airing_type == "Movie":
            mapped = map_imdb_to_movie_data(tmdb_raw, omdb_raw)

            if cartoon.release_date is None:
                cartoon.release_date = mapped.get("release_date_usa")

            fetched_rating = mapped.get("imdb_rating")
            if fetched_rating is not None:
                cartoon.imdb_rating = fetched_rating

            if cartoon.airing_status is None and tmdb_raw is not None:
                raw_date = tmdb_raw.get("release_date")
                if raw_date:
                    try:
                        release_date = date.fromisoformat(raw_date)
                        cartoon.airing_status = (
                            "Finished Airing"
                            if release_date <= date.today()
                            else "Not Yet Aired"
                        )
                    except (ValueError, TypeError):
                        pass

            if (

                cover_needs_download(cartoon.cover_image_file, "cartoon", str(cartoon.system_id))

                and mapped.get("cover_image_url")

            ):
                key = download_cover_image(
                    mapped["cover_image_url"], "cartoon", str(cartoon.system_id)
                )
                if key:
                    cartoon.cover_image_file = key

        else:  # airing_type == "TV"
            tmdb_season_raw = None
            if tmdb_raw is not None:
                tmdb_id = tmdb_raw.get("id")
                if tmdb_id:
                    season_number = _parse_season_number(cartoon.season_part)
                    tmdb_season_raw = fetch_tmdb_tv_season_data(tmdb_id, season_number)

            omdb_season_raw = _fetch_omdb_season(
                cartoon.imdb_id, cartoon.season_part, omdb_raw
            )

            mapped = map_imdb_to_cartoon_data(
                tmdb_raw, tmdb_season_raw, omdb_raw, omdb_season_raw
            )

            if cartoon.release_date is None:
                cartoon.release_date = mapped.get("release_date")
            if cartoon.ep_total is None:
                fetched_ep_total = mapped.get("ep_total")
                if fetched_ep_total:
                    cartoon.ep_total = fetched_ep_total

            _write_imdb_ratings(cartoon, mapped)

            if cartoon.airing_status is None:
                derived_status = _derive_tv_season_airing_status(
                    mapped.get("_season_air_date"), mapped.get("_episodes")
                )
                if derived_status is not None:
                    cartoon.airing_status = derived_status

            if (

                cover_needs_download(cartoon.cover_image_file, "cartoon", str(cartoon.system_id))

                and mapped.get("cover_image_url")

            ):
                key = download_cover_image(
                    mapped["cover_image_url"], "cartoon", str(cartoon.system_id)
                )
                if key:
                    cartoon.cover_image_file = key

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

        for field in ("release_date", "issue_total", "volume_label"):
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
            key = download_cover_image(
                cv_data.get("cover_image_url"), "comic", str(comic.system_id)
            )
            if key:
                comic.cover_image_file = key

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
        raw_data = fetch_tenrai_producer_data(mal_id)
        if not raw_data:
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
            key = download_cover_image(
                j_data.get("logo_url"), "studio", str(studio.system_id)
            )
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


_PERSON_NAME_COLUMNS = ("name_en", "name_cn", "name_jp", "name_alt")


def _person_name_taken(db: Session, person: Person, names: dict) -> bool:
    """
    Whether another person already holds exactly this name tuple.

    uq_person_name is NULLS NOT DISTINCT over the four columns, so the check
    compares with IS NOT DISTINCT FROM - a plain `=` would never match the
    NULLs a typical row carries. no_autoflush so asking the question does not
    write the person's own pending changes first.
    """
    with db.no_autoflush:
        query = db.query(Person.system_id).filter(
            *(
                getattr(Person, column).is_not_distinct_from(names[column])
                for column in _PERSON_NAME_COLUMNS
            )
        )
        if person.system_id is not None:
            query = query.filter(Person.system_id != person.system_id)
        return query.first() is not None


def _fill_person_names(
    db: Session, person: Person, incoming: dict, source: str, external_id
) -> None:
    """
    Fills the person's blank name columns from `incoming`, together or not at
    all: if the filled tuple would equal another person's (uq_person_name),
    none is written and a warning names the source. Checked with a query
    first, because an IntegrityError at commit would cost the whole save.
    """
    current = {column: getattr(person, column) for column in _PERSON_NAME_COLUMNS}
    filled = {
        column: current[column] or incoming.get(column)
        for column in _PERSON_NAME_COLUMNS
    }
    if filled == current:
        return
    if _person_name_taken(db, person, filled):
        logger.warning(
            "%s Autofill skipped the names of Person ID %s (%s %s): "
            "they would collide with another person's.",
            source,
            person.system_id,
            source,
            external_id,
        )
        return
    for column, value in filled.items():
        setattr(person, column, value)


def _fill_person_photo(person: Person, photo_url: Optional[str]) -> None:
    """Downloads the photo when the person has none. Done last by each
    autofill, so a download failure cannot cost the cheap columns."""
    if cover_needs_download(person.photo_file, "staff", str(person.system_id)) and photo_url:
        key = download_cover_image(photo_url, "staff", str(person.system_id))
        if key:
            person.photo_file = key


def autofill_person_from_mal(person: Person, db: Session) -> None:
    """
    Enriches one person - seiyuu, director, author or anyone else MAL lists -
    from MAL's people record, via Tenrai.

    Strictly fill-only, like the studio autofill: a column is written only
    when it is empty, so a curated person is a no-op. The names are written
    together or not at all (_fill_person_names): if the filled tuple would
    equal another person's, they are skipped with a warning and the photo and
    link still land.

    Who is filled is the caller's decision (the person-mal spec's
    fill_eligible, the person router); this only needs a mal_id. Failures are
    logged and swallowed because it runs inside the person write request.
    """
    mal_id = person.mal_id
    if not mal_id:
        return

    try:
        raw_data = fetch_tenrai_person_data(mal_id)
        if not raw_data:
            return

        j_data = map_tenrai_to_person_data(raw_data)

        if not person.mal_link and j_data.get("mal_link"):
            person.mal_link = j_data["mal_link"]

        _fill_person_names(db, person, j_data, "MAL", mal_id)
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
    English name (under the same together-or-not-at-all collision rule,
    _fill_person_names), the profile photo, and the gender - the last only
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

        _fill_person_names(db, person, {"name_en": t_data.get("name_en")}, "TMDB", imdb_id)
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
        raw_data = fetch_tenrai_character_data(mal_id)
        if not raw_data:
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
            key = download_cover_image(
                c_data["photo_url"], "character", str(character.system_id)
            )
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
    key = download_cover_image(image_url, owner_type, str(game.system_id))
    if key:
        game.cover_image_file = key


def autofill_game_from_igdb(game, db: Session, *, cover: bool = True) -> None:
    """
    Enriches a single Game or HGame entry with IGDB data. Does not commit —
    the caller is responsible.

    One function for both tables: the credits, tags and cover are written
    under the entry's own media type, a tag or credit whose scope does not
    include that type is skipped (an h-game takes studio, genre and theme -
    no publisher, mode or platform), and the DLC parent is looked up in the
    entry's own table.

    Fill-only throughout: nothing already set by the admin is replaced. That
    includes game_name_en, which is the entry's identity and often a deliberate
    shorthand, so it is never touched at all.

    IGDB's `summary` is mapped but not stored: the games table has no summary
    column by design — a synopsis lives in the entry's notes, written by hand.

    `cover=False` leaves the cover alone. The h-game fill passes it because
    IGDB is its last cover source, not its first: IGDB runs early for the
    appid Steam keys off, and its cover waits for autofill_game_cover_from_igdb
    once DLsite and Steam have had their turn.
    """
    # Imported here rather than at module scope: app.routers.options imports
    # app.schemas, which imports this module back.
    from app.routers.options import resolve_option_aliases
    from app.utils.credit_roles import CREDIT_ROLES, TAG_FIELDS

    igdb_id = game.igdb_id
    if not igdb_id:
        return
    owner_type = _game_owner_type(game)
    model = type(game)

    try:
        raw_data = fetch_igdb_game(igdb_id)
        if not raw_data:
            return

        g_data = map_igdb_to_game_data(raw_data)

        for column in ("release_date", "igdb_link"):
            if not getattr(game, column, None) and g_data.get(column):
                setattr(game, column, g_data[column])

        # The appid and the link are one identity, not two columns: adopt
        # IGDB's Steam pair only when the entry carries neither. A hand-typed
        # link whose appid is still blank must not be paired with IGDB's
        # appid, which can name a different app entirely - a different
        # edition, or a bundle.
        if not game.steam_appid and not game.steam_link and g_data.get("steam_appid"):
            game.steam_appid = g_data["steam_appid"]
            game.steam_link = g_data["steam_link"]

        # A separate resource, and most games have none — a missing record is
        # ordinary, not a failure.
        times = fetch_igdb_time_to_beat(igdb_id) or {}
        for column in ("hltb_main", "hltb_main_extra", "hltb_completionist"):
            if getattr(game, column, None) is None and times.get(column) is not None:
                setattr(game, column, times[column])

        # A game's developer IS its studio; the publisher is the third entity
        # target, which is why the publisher credit role exists. Both are
        # credited only when the company already exists - IGDB never creates
        # one - and an unmatched or ambiguous name is LOGGED, the way an
        # unmatched genre is below, so it surfaces as a company to add.
        for role, values in (
            ("studio", g_data.get("developers")),
            ("publisher", g_data.get("publishers")),
        ):
            if owner_type not in CREDIT_ROLES[role].media_types:
                continue
            if credit_names(db, game.system_id, role):
                continue
            match = match_existing_credits(db, role, values or [])
            for name in match.unknown:
                logger.warning(
                    "IGDB %s '%s' matches no existing %s; skipped for %s %s",
                    role,
                    name,
                    CREDIT_ROLES[role].target,
                    owner_type,
                    game.system_id,
                )
            for error in match.ambiguous:
                logger.warning(
                    "IGDB %s skipped for %s %s: %s",
                    role,
                    owner_type,
                    game.system_id,
                    error,
                )
            if match.found:
                credit_existing(db, owner_type, game.system_id, role, match)

        # IGDB speaks English; the vocabulary is Chinese. An unmatched value is
        # LOGGED, never stored raw and never dropped silently - a new IGDB
        # genre should surface as a gap to fill in the Options admin page.
        for field, category, values in (
            ("game_genre", "Game Genre", g_data.get("genres")),
            ("game_theme", "Game Theme", g_data.get("themes")),
            ("game_mode", "Game Mode", g_data.get("game_modes")),
            ("game_platform", "Game Platform", g_data.get("platforms")),
        ):
            if owner_type not in TAG_FIELDS[field].media_types:
                continue
            if tag_values(db, game.system_id, field):
                continue
            resolved = []
            for english in values or []:
                options = resolve_option_aliases(db, category, "igdb", english)
                if not options:
                    logger.warning(
                        "IGDB %s '%s' has no alias row; skipped for game %s",
                        category,
                        english,
                        game.system_id,
                    )
                    continue
                # One IGDB name may resolve to several values - "PlayStation
                # 4" is both the PlayStation family and the PS4 console - and
                # several names to one: "PlayStation 4" and "PlayStation 5"
                # both reach PlayStation. replace_tags does not dedupe.
                for option in options:
                    if option.value not in resolved:
                        resolved.append(option.value)
            if resolved:
                replace_tags(db, game.system_id, field, resolved)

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

    except Exception as e:
        logger.error(
            "IGDB Autofill failed for %s ID %s (IGDB %s): %s",
            owner_type,
            game.system_id,
            igdb_id,
            e,
        )
        fetch_failed("IGDB", str(e))


def autofill_game_cover_from_igdb(game) -> None:
    """
    IGDB's cover alone, for an entry that still has none - the h-game fill's
    last cover source. Costs one IGDB request, and none at all when the entry
    already has a cover or no igdb_id. Does not commit.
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
    already has a cover or no appid.
    """
    appid = game.steam_appid
    if not appid:
        return
    owner_type = _game_owner_type(game)
    if not cover_needs_download(game.cover_image_file, owner_type, str(game.system_id)):
        return

    try:
        _fill_game_cover(game, steam_header_image_url(fetch_steam_appdetails(appid, cc="us")))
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
    one - unlike IGDB's, which credits existing companies only - and only
    when the entry has no studio credit yet.
    """
    product_id = dlsite_product_id_for(h_game)
    if not product_id:
        return
    owner_type = _game_owner_type(h_game)

    try:
        raw_data = fetch_dlsite_product(product_id)
        if not raw_data:
            return

        d_data = map_dlsite_to_h_game_data(raw_data)

        if not h_game.release_date and d_data.get("release_date"):
            h_game.release_date = d_data["release_date"]

        maker = d_data.get("maker_name")
        if maker and not credit_names(db, h_game.system_id, "studio"):
            replace_credits(db, owner_type, h_game.system_id, "studio", [maker])

        # Last, so a download failure cannot cost us the cheap columns above.
        _fill_game_cover(h_game, d_data.get("cover_image_url"))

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

# Rewritten on every run. With the two progress columns below, this is what
# the game Replace exists for.
STEAM_OVERWRITE_COLUMNS = ("metacritic_score",)


def autofill_game_from_steam(game, db: Session) -> None:
    """
    Enriches a single Game or HGame entry with Steam data. Does not commit —
    the caller is responsible. A column the entry's table lacks is never
    written: an h-game has no hours_played and no Metacritic score.

    Columns and the Metacritic reference row only: no tag, no credit and no
    cover, so this never touches the alias layer and cannot produce an
    untranslated term. Both fills take a
    Steam cover separately, through autofill_cover_from_steam. `metacritic_user_score` is
    deliberately absent — Steam does not publish it.

    Unlike the IGDB half this is not fill-only. The Metacritic score and the
    two progress columns are rewritten on every run, which is what makes a
    bulk Replace worth having for games. The Metacritic page link that rides on
    the same answer is the exception: it is a reference row, written only
    when the entry has none (_write_metacritic_source).

    The two progress columns pass two guards first. `steam_progress_sync` is
    False for a game owned here but played elsewhere, and stops them outright.
    A zero or unknown value is then skipped even when the lock is open: a game
    owned but never launched on Steam reports 0 minutes, and writing that over
    a hand-typed figure would destroy the only record of it.
    """
    appid = game.steam_appid
    if not appid:
        return

    try:
        payloads = {}
        for cc in REGIONS:
            data = fetch_steam_appdetails(appid, cc=cc)
            if data:
                payloads[cc] = data

        if not payloads:
            return

        s_data = map_steam_to_game_data(payloads)

        for column in STEAM_FILL_ONLY_COLUMNS:
            if not _has_column(game, column):
                continue
            if getattr(game, column, None) is None and s_data.get(column) is not None:
                setattr(game, column, s_data[column])

        for column in STEAM_OVERWRITE_COLUMNS:
            if _has_column(game, column) and s_data.get(column) is not None:
                setattr(game, column, s_data[column])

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

        # Guard two: even with the lock open, a zero or unknown value must
        # not overwrite a real one already on the entry.
        if _has_column(game, "hours_played"):
            minutes = (fetch_owned_games() or {}).get(appid)
            if minutes:
                game.hours_played = round(minutes / 60, 1)

        earned = fetch_player_achievements(appid)
        if earned:
            game.achievements_earned = earned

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


# system_ids whose HowLongToBeat lookup found no confident match, for the
# life of the process. Fill reads it and does not ask
# again; a bulk Replace and the Autofill button ignore it and retry. A restart
# forgets it.
_hltb_misses: set = set()


def reset_hltb_misses() -> None:
    """Forget every remembered miss. Used by the tests."""
    _hltb_misses.clear()


def _release_year(entry) -> Optional[int]:
    """The year of an ISO-shaped release_date ("2022", "2022-02", ...)."""
    value = getattr(entry, "release_date", None) or ""
    return int(value[:4]) if value[:4].isdigit() else None


def autofill_hltb_source(game, db: Session, *, retry_misses: bool = True) -> bool:
    """
    The game's HowLongToBeat reference row: the game page of the one search
    result that confidently is this game (hltb_utils.pick_hltb_game_id), or
    nothing. Works on a Game or an HGame - both carry en / roman / alt / jp
    names and a release_date.

    The search term is the first Latin name - English, then romanised, then
    the first alt fragment - since the site's search is English; every name,
    Japanese included, takes part in the match. A game with no Latin name is
    not looked up.

    A game that already has the row - fetched, or typed by hand - costs no
    request at all, which is also what makes the row fill-only. A miss is
    remembered (`_hltb_misses`) and, with `retry_misses=False`, not asked
    again; Fill passes False, a bulk Replace and the
    Autofill button leave it True. A failed or ambiguous
    search writes nothing. Returns True when a row was added. Does not
    commit, and never raises: the client answers every failure as None.
    """
    from app.services.domain.sources import find_main_source, upsert_main_source
    from app.utils.source_fields import HOWLONGTOBEAT_VALUE

    if find_main_source(db, game.system_id, "reference", HOWLONGTOBEAT_VALUE) is not None:
        return False
    if not retry_misses and game.system_id in _hltb_misses:
        return False

    names = game.names_dict
    latin = names_of(names, ("en", "roman", "alt"))
    if not latin:
        return False

    game_id = find_hltb_game_id(latin[0], latin + names_of(names, ("jp",)), _release_year(game))
    if game_id is None:
        _hltb_misses.add(game.system_id)
        return False

    _hltb_misses.discard(game.system_id)
    return upsert_main_source(
        db, game.system_id, "reference", HOWLONGTOBEAT_VALUE, hltb_link_for(game_id)
    )
