"""Per-entry post-processing, single-entry replace, and franchise-wide derive-related orchestration."""

import logging

from sqlalchemy.orm import Session

from app.models import (
    Anime,
    AnimeMovies,
    Book,
    Cartoon,
    Comic,
    Game,
    HComic,
    Hentai,
    HGame,
    Manga,
    Media,
    Movies,
    TVShows,
)
from app.services.domain.anime_movie import align_ona_dates
from app.services.domain.autofill import (
    autofill_anime_from_mal,
    autofill_anime_movie_from_mal,
    autofill_book_from_mal,
    autofill_book_from_openlibrary,
    autofill_cartoon_from_imdb,
    autofill_cover_from_steam,
    autofill_cover_from_steam_header,
    autofill_from_anilist,
    autofill_game_cover_from_igdb,
    autofill_game_from_igdb,
    autofill_game_from_steam,
    autofill_h_comic_from_mal,
    autofill_h_game_from_dlsite,
    autofill_hentai_from_mal,
    autofill_hltb_source,
    autofill_igdb_id_from_link,
    autofill_manga_from_mal,
    autofill_movie_from_imdb,
    autofill_tv_show_from_imdb,
)
from app.services.domain.checking import apply_check_baha
from app.services.domain.completion_agreement import (
    agree_completion,
    apply_status_default,
    list_rows_of,
)
from app.services.domain.count_cleanup import clean_counts
from app.services.domain.derivation import (
    apply_calculate_seasonal_from_month,
    apply_extract_book_ids,
    apply_extract_game_ids,
    apply_extract_hentai_ids,
    apply_extract_imdb_id,
    apply_extract_mal_id_anime,
    apply_extract_mal_id_manga_book,
    apply_extract_season_from_title,
    derive_ep_previous_anime,
    derive_season_1_anime,
    derive_season_1_cartoon,
    derive_season_1_tv_show,
    derive_steamdb_source,
)
from app.services.fetch_report import fetch_warning
from app.services.integrations.anilist import ANIME, MANGA
from app.services.integrations.steam import steam_store_rate_limiter
from app.utils.steam_utils import REGIONS

logger = logging.getLogger(__name__)


def apply_single_replace_anime(
    db: Session, anime: Anime, bulk: bool = False, force_replace_ratings: bool = True
) -> None:
    """
    Core 'Replace' logic for a single anime entry.
    When bulk=False (single-entry update), also derives ep_previous across every
    franchise holding an anime. When bulk=True (batch replace), the caller does that once
    after the loop instead of per entry.
    """
    apply_extract_mal_id_anime(anime)
    autofill_anime_from_mal(
        anime, force_replace_ratings=force_replace_ratings, db=db
    )
    autofill_from_anilist(anime, ANIME, db)
    anime_post_processing(anime, db)

    if not bulk:
        derive_ep_previous_all_anime(db)


def apply_single_replace_anime_movie(
    db: Session,
    anime_movie: AnimeMovies,
    bulk: bool = False,
    force_replace_ratings: bool = True,
) -> None:
    """
    Core 'Replace' logic for a single AnimeMovies entry.
    Used by both single-entry and bulk replace paths; only the single one
    (the Autofill button, the Add save, Save & Replace) may turn a Cinema
    release type into MAL's.
    """
    apply_extract_mal_id_anime(anime_movie)
    autofill_anime_movie_from_mal(
        anime_movie,
        force_replace_ratings=force_replace_ratings,
        db=db,
        write_release_type=not bulk,
    )
    autofill_from_anilist(anime_movie, ANIME, db)
    anime_movie_post_processing(anime_movie, db)


def apply_single_replace_h_comic(db: Session, h_comic, bulk: bool = False) -> None:
    """
    Core 'Replace' logic for a single h-comic entry: manga's Tenrai fields,
    fill-only, then its post-processing. No AniList; the region rule and the
    label are its Sync's. `bulk` is kept for signature parity with the other
    media types.
    """
    apply_extract_mal_id_manga_book(h_comic)
    autofill_h_comic_from_mal(h_comic, db=db)
    h_comic_post_processing(h_comic, db)


def apply_single_replace_hentai(db: Session, hentai, bulk: bool = False) -> None:
    """
    Core 'Replace' logic for a single hentai entry: Tenrai's fields,
    fill-only like anime's, then its post-processing. Both ids
    are extracted from their links; only the MAL one is fetched. No AniList.
    `bulk` is kept for signature parity with the other media types.
    """
    apply_extract_hentai_ids(hentai)
    autofill_hentai_from_mal(hentai, db=db)
    hentai_post_processing(hentai, db)


def apply_single_replace_movie(db: Session, movie: Movies, bulk: bool = False) -> None:
    """
    Core 'Replace' logic for a single Movies entry. The bulk Replace asks
    TMDB and OMDb every time (`always_fetch`); the single one - the Autofill
    button, the Add save, Save & Replace - asks each only while it has an
    empty field to fill. Either way the IMDb rating is overwritten when
    OMDb answers with one.
    """
    apply_extract_imdb_id(movie)
    autofill_movie_from_imdb(movie, db, always_fetch=bulk)
    movie_post_processing(movie, db)


def apply_single_replace_tv_show(
    db: Session, tv_show: TVShows, bulk: bool = False
) -> None:
    """
    Core 'Replace' logic for a single TVShows entry. `bulk` decides whether
    TMDB and OMDb are asked every time or only while they have an empty
    field to fill, as for a movie (apply_single_replace_movie).
    """
    apply_extract_imdb_id(tv_show)
    autofill_tv_show_from_imdb(tv_show, db, always_fetch=bulk)
    tv_show_post_processing(tv_show, db)


def apply_single_replace_cartoon(
    db: Session, cartoon: Cartoon, bulk: bool = False
) -> None:
    """
    Core 'Replace' logic for a single Cartoon entry, of any airing type.
    `bulk` decides whether TMDB and OMDb are asked every time or only while
    they have an empty field to fill, as for a movie
    (apply_single_replace_movie).
    """
    apply_extract_imdb_id(cartoon)
    autofill_cartoon_from_imdb(cartoon, db, always_fetch=bulk)
    cartoon_post_processing(cartoon, db)


def apply_single_replace_manga(db: Session, manga: Manga, bulk: bool = False) -> None:
    """
    Core 'Replace' logic for a single Manga entry, then its post-processing.
    `bulk` is accepted for signature parity with the other media types.
    """
    apply_extract_mal_id_manga_book(manga)
    autofill_manga_from_mal(manga, force_replace_ratings=True, db=db)
    autofill_from_anilist(manga, MANGA, db)
    manga_post_processing(manga, db)



def apply_single_replace_book(db: Session, book: Book, bulk: bool = False) -> None:
    """
    Core 'Replace' logic for a single Book entry, then its post-processing.

    Both ids are derived from their links first, then routed as Fill routes
    them (specs._fill_book): a book with no MAL link and an Open Library id is
    filled from Open Library, fill-only; every other book is refetched from
    MAL and AniList, and never from Open Library.
    """
    apply_extract_book_ids(book)
    if not book.mal_link and book.openlibrary_id:
        autofill_book_from_openlibrary(book, db)
    else:
        autofill_book_from_mal(book, force_replace_ratings=True, db=db)
        autofill_from_anilist(book, MANGA, db)
    book_post_processing(book, db)


def _steam_store_open(game, bulk: bool) -> bool:
    """
    Whether a game's Steam fetch may go ahead. A bulk Replace always may: its
    `budget` (steam_store_rate_limiter.has_capacity) stops the run between
    entries once the storefront's window is spent. A single action - the
    Autofill button, the Add page's save, Save & Replace - asks whether a
    whole game's storefront requests (one per region, plus the header-image
    fallback) fit now; when they do
    not, the Steam fetch is skipped with a warning and the entry is saved as
    it is, rather than the request sleeping on the window for minutes.
    """
    if bulk or not game.steam_appid:
        return True
    if steam_store_rate_limiter.has_capacity(len(REGIONS) + 1):
        return True
    fetch_warning("Steam", "storefront limit reached; try again later")
    return False


def apply_single_replace_game(db: Session, game, bulk: bool = False) -> None:
    """
    Core 'Replace' logic for a single Game entry: IGDB, then Steam, then
    HowLongToBeat, then Steam's library capsule and header image if the
    cover is still empty.

    Both sources, in the Fill's order, so the detail page's Autofill button
    finishes an entry in one press - IGDB can supply the appid Steam then keys
    off. An entry with an IGDB link and no id has the id looked up by the
    link's slug first (autofill_igdb_id_from_link). IGDB's columns stay
    fill-only here as they are in Fill: nothing it carries drifts, so Replace
    keeps what is already set, the same bargain the MAL Replace makes with
    everything but its scores. Its alias-resolved tags are added beside what
    each field holds, the alias layer's Replace rule. Steam's Metacritic score and the two progress columns, and
    HowLongToBeat's three times, are what Replace overwrites.

    `bulk` is False for a single action and True inside a bulk Replace; it
    decides how the Steam storefront's window is respected
    (_steam_store_open). When a single action finds the window spent, the
    Steam fetch and Steam's header image are skipped with a warning; the
    library capsule is on Steam's image CDN, not the storefront, and is
    still tried.

    The SteamDB row is derived before the Steam fetch, not after it: it needs
    only the appid, so a storefront that is down or rate-limited must not cost
    the entry its link. The Metacritic row rides on the Steam answer; the
    HowLongToBeat search runs for any game with a Latin name, retrying a
    search that missed before.
    """
    apply_extract_game_ids(game)
    autofill_igdb_id_from_link(game)
    autofill_game_from_igdb(game, db)
    derive_steamdb_source(game, db)
    steam_open = _steam_store_open(game, bulk)
    if steam_open:
        autofill_game_from_steam(game, db)
    autofill_hltb_source(game, db)
    autofill_cover_from_steam(game)
    if steam_open:
        autofill_cover_from_steam_header(game)
    game_post_processing(game, db)


def apply_single_replace_h_game(db: Session, h_game, bulk: bool = False) -> None:
    """
    Core 'Replace' logic for a single HGame entry: game's Replace with DLsite
    in front and the cover taken in priority order - DLsite, then Steam's
    library capsule, then IGDB, then Steam's landscape header image.

    DLsite runs first and is fill-only, as it is in Fill. IGDB runs next with
    its cover held back, because it may supply the appid Steam keys off; its
    cover is fetched last, and only when neither DLsite nor Steam supplied
    one. The IGDB id is looked up by the link's slug, the Steam window is
    respected, and the Metacritic and HowLongToBeat writes are made, as game's
    Replace does them.
    """
    apply_extract_game_ids(h_game)
    autofill_h_game_from_dlsite(h_game, db)
    autofill_igdb_id_from_link(h_game)
    autofill_game_from_igdb(h_game, db, cover=False)
    derive_steamdb_source(h_game, db)
    steam_open = _steam_store_open(h_game, bulk)
    if steam_open:
        autofill_game_from_steam(h_game, db)
    autofill_hltb_source(h_game, db)
    autofill_cover_from_steam(h_game)
    autofill_game_cover_from_igdb(h_game)
    if steam_open:
        autofill_cover_from_steam_header(h_game)
    h_game_post_processing(h_game, db)


# ---------------------------------------------------------------------------
# Post-processing: the local derivations every save, Fill, Replace, Autofill
# and Calculate run on a media entry, in the D3 order. Each type runs the
# parts its table row marks; every type ends with the two personal parts,
# Status default and Completion agreement (completion_agreement.py).
# `editors` is catalogue_editor_ids, handed in by a bulk caller so it is read
# once per run rather than once per media entry.
# ---------------------------------------------------------------------------


def _personal_parts(db: Session, media_type: str, entry, editors=None) -> None:
    rows = list_rows_of(db, entry)
    apply_status_default(db, media_type, entry, rows)
    agree_completion(db, media_type, entry, rows, editors)


def anime_post_processing(anime: Anime, db: Session, editors=None) -> None:
    clean_counts("anime", anime)
    apply_check_baha(db, anime, "anime")
    if (
        anime.release_season is None
        and anime.release_date_jp is not None
        and anime.airing_type == "TV"
    ):
        apply_calculate_seasonal_from_month(anime)
    if anime.season_part is None:
        apply_extract_season_from_title(anime)
        derive_season_1_anime(anime, db)
    _personal_parts(db, "anime", anime, editors)


def anime_movie_post_processing(
    anime_movie: AnimeMovies, db: Session, editors=None
) -> None:
    apply_check_baha(db, anime_movie, "anime-movie")
    align_ona_dates(anime_movie)
    _personal_parts(db, "anime-movie", anime_movie, editors)


def movie_post_processing(movie: Movies, db: Session, editors=None) -> None:
    _personal_parts(db, "movie", movie, editors)


def tv_show_post_processing(tv_show: TVShows, db: Session, editors=None) -> None:
    clean_counts("tv-show", tv_show)
    if tv_show.season_part is None:
        apply_extract_season_from_title(tv_show)
        derive_season_1_tv_show(tv_show, db)
    _personal_parts(db, "tv-show", tv_show, editors)


def cartoon_post_processing(cartoon: Cartoon, db: Session, editors=None) -> None:
    clean_counts("cartoon", cartoon)
    if cartoon.season_part is None:
        apply_extract_season_from_title(cartoon)
        derive_season_1_cartoon(cartoon, db)
    _personal_parts(db, "cartoon", cartoon, editors)


def manga_post_processing(manga: Manga, db: Session, editors=None) -> None:
    clean_counts("manga", manga)
    _personal_parts(db, "manga", manga, editors)


def book_post_processing(book: Book, db: Session, editors=None) -> None:
    clean_counts("book", book)
    _personal_parts(db, "book", book, editors)


def comic_post_processing(comic: Comic, db: Session, editors=None) -> None:
    clean_counts("comic", comic)
    _personal_parts(db, "comic", comic, editors)


def game_post_processing(game: Game, db: Session, editors=None) -> None:
    """
    Count cleanup, then the SteamDB row, for every game in the run rather
    than every game Fill queued.

    Post-processing is the right home for the SteamDB row because it needs no
    fetch: the appid is the whole of a SteamDB URL, so there is no external
    call to gate and no reason to make the row wait on one. A hand-entered
    row wins (derive_steamdb_source is fill-only).
    """
    clean_counts("game", game)
    derive_steamdb_source(game, db)
    _personal_parts(db, "game", game, editors)


def h_comic_post_processing(h_comic: HComic, db: Session, editors=None) -> None:
    clean_counts("h-comic", h_comic)
    _personal_parts(db, "h-comic", h_comic, editors)


def hentai_post_processing(hentai: Hentai, db: Session, editors=None) -> None:
    clean_counts("hentai", hentai)
    _personal_parts(db, "hentai", hentai, editors)


def h_game_post_processing(h_game: HGame, db: Session, editors=None) -> None:
    clean_counts("h-game", h_game)
    derive_steamdb_source(h_game, db)
    _personal_parts(db, "h-game", h_game, editors)


# Each media type's post-processing, by its hyphenated key.
POST_PROCESSORS = {
    "anime": anime_post_processing,
    "anime-movie": anime_movie_post_processing,
    "movie": movie_post_processing,
    "tv-show": tv_show_post_processing,
    "cartoon": cartoon_post_processing,
    "manga": manga_post_processing,
    "book": book_post_processing,
    "comic": comic_post_processing,
    "game": game_post_processing,
    "h-comic": h_comic_post_processing,
    "hentai": hentai_post_processing,
    "h-game": h_game_post_processing,
}


def post_process_entry(db: Session, media_type: str, entry, editors=None) -> None:
    """One media entry's post-processing. Flushes nothing, commits nothing."""
    POST_PROCESSORS[media_type](entry, db, editors)


def derive_ep_previous_all_anime(db: Session) -> None:
    """Derives ep_previous for every franchise holding an anime.

    Was derive_related_anime, which also assigned watch_order. Ordering moved
    to order_list / order_item, where it is curated rather than
    guessed, so ep_previous is all that is still derived franchise-wide.
    """
    rows = (
        db.query(Media.franchise_id)
        .filter(Media.media_type == "anime", Media.franchise_id.isnot(None))
        .distinct()
        .all()
    )
    franchise_ids = [r[0] for r in rows]
    for fid in franchise_ids:
        derive_ep_previous_anime(db, fid)
    db.flush()


