"""
What varies per media type in the Fill / Replace pipelines - and nothing else.

Read alongside runner.py: the runner owns the loop, the SSE messages, the
commit/rollback per entry, disconnect handling and audit logging; each spec
below only says which model to walk, how to tell an entry needs filling, which
external autofill to call, what to derive afterwards, and how long to pause
between external calls (Tenrai's public rate limit wants a second; TMDB/OMDb
do not).
"""

from sqlalchemy import or_

from app.models import (
    Anime,
    AnimeMovies,
    Book,
    Cartoon,
    Character,
    Comic,
    Game,
    HComic,
    Hentai,
    HGame,
    Manga,
    Movies,
    Person,
    Publisher,
    Studio,
    TVShows,
)
from app.services.calculation import (
    run_sync_anime,
    run_sync_anime_movie,
    run_sync_book,
    run_sync_cartoon,
    run_sync_comic,
    run_sync_game,
    run_sync_gated_labels,
    run_sync_h_comic,
    run_sync_hentai,
    run_sync_manga,
    run_sync_tv_show,
)
from app.services.domain import (
    anime_movie_post_processing,
    anime_post_processing,
    apply_extract_book_ids,
    apply_extract_comicvine_id,
    apply_extract_game_ids,
    apply_extract_hentai_ids,
    apply_extract_igdb_id_company,
    apply_extract_imdb_id,
    apply_extract_imdb_id_person,
    apply_extract_mal_id_anime,
    apply_extract_mal_id_character,
    apply_extract_mal_id_manga_book,
    apply_extract_mal_id_person,
    apply_extract_studio_ids,
    apply_single_replace_anime,
    apply_single_replace_anime_movie,
    apply_single_replace_book,
    apply_single_replace_cartoon,
    apply_single_replace_game,
    apply_single_replace_h_comic,
    apply_single_replace_h_game,
    apply_single_replace_hentai,
    apply_single_replace_manga,
    apply_single_replace_movie,
    apply_single_replace_tv_show,
    autofill_anime_from_mal,
    autofill_anime_movie_from_mal,
    autofill_book_from_mal,
    autofill_book_from_openlibrary,
    autofill_cartoon_from_imdb,
    autofill_character_from_mal,
    autofill_comic_from_comicvine,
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
    autofill_person_from_mal,
    autofill_person_from_tmdb,
    autofill_publisher_from_igdb,
    autofill_studio_from_sources,
    autofill_tv_show_from_imdb,
    cartoon_post_processing,
    derive_ep_previous_all_anime,
    game_post_processing,
    has_igdb_source,
    has_missing_credits,
    has_missing_values_anilist,
    has_missing_values_anime,
    has_missing_values_anime_movie,
    has_missing_values_book,
    has_missing_values_book_openlibrary,
    has_missing_values_cartoon,
    has_missing_values_character,
    has_missing_values_comic,
    has_missing_values_company_igdb,
    has_missing_values_game,
    has_missing_values_game_steam,
    has_missing_values_h_comic,
    has_missing_values_h_game_dlsite,
    has_missing_values_hentai,
    has_missing_values_hltb,
    has_missing_values_manga,
    has_missing_values_movie,
    has_missing_values_person,
    has_missing_values_person_tmdb,
    has_missing_values_studio,
    has_missing_values_tv_show,
    has_unlinked_igdb_companies,
    manga_post_processing,
    needs_igdb_id_lookup,
    tv_show_post_processing,
)
from app.services.domain.aliases import needs_source_values
from app.services.fetch_report import fetch_warning
from app.services.integrations.anilist import (
    ANIME,
    MANGA,
    prime_anilist_cache,
    reset_anilist_cache,
)
from app.services.integrations.api_usage import is_spent
from app.services.integrations.comicvine import comicvine_rate_limiter
from app.services.integrations.omdb import OMDB_DAILY_LIMIT, OMDB_SOURCE
from app.services.integrations.steam import (
    reset_owned_games_cache,
    steam_store_rate_limiter,
)
from app.services.pipelines.runner import PipelineSpec

# Tenrai (MAL) asks for ~1 request/second from unauthenticated clients.
MAL_PAUSE = 1
COMICVINE_PAUSE = 1
IGDB_PAUSE = 0.25
STEAM_PAUSE = 0.5


def _omdb_open() -> bool:
    """The IMDb-keyed types' `budget`: False once today's OMDb quota is
    spent, so a Fill or bulk Replace stops there and names the media entries
    it skipped, rather than fetching on without ratings. Never waited out."""
    return not is_spent(OMDB_SOURCE, OMDB_DAILY_LIMIT)


def _linked(model, *columns):
    """Bulk Replace only re-fetches entries that already carry an external id/link."""
    return lambda db: db.query(model).filter(or_(*[c.isnot(None) for c in columns])).all()


def _imdb_linked(model):
    """
    The bulk Replace of an IMDb-keyed type (Movie, TV Show, Cartoon): every
    entry with an IMDb id or link, whose ratings OMDb refreshed longest ago
    first and never-refreshed ones before all. OMDb's daily quota can end a
    run's rating refreshes part way; this order makes the next run start
    where the stalest ratings are, instead of re-refreshing the same head.
    """
    return lambda db: (
        db.query(model)
        .filter(or_(model.imdb_id.isnot(None), model.imdb_link.isnot(None)))
        .order_by(model.ratings_refreshed_at.asc().nullsfirst(), model.system_id)
        .all()
    )


# Fill is fill-only for the scores too: a MAL, AniList or IMDb rating or rank
# is written only where the entry has none. Overwriting them is Replace's job
# (bulk, the Autofill button, Save & Replace - apply_single_replace_*).


def _fill_anime(db, entry) -> None:
    """Tenrai first, then AniList: two sources, one pass, like _fill_game."""
    autofill_anime_from_mal(
        entry, force_replace_ratings=False, db=db, additive_tags=False
    )
    autofill_from_anilist(entry, ANIME, db, overwrite=False)


def _fill_anime_movie(db, entry) -> None:
    autofill_anime_movie_from_mal(
        entry, force_replace_ratings=False, db=db, additive_tags=False
    )
    autofill_from_anilist(entry, ANIME, db, overwrite=False)


def _fill_manga(db, entry) -> None:
    autofill_manga_from_mal(
        entry, force_replace_ratings=False, db=db, additive_tags=False
    )
    autofill_from_anilist(entry, MANGA, db, overwrite=False)


def _fill_book(db, entry) -> None:
    # Book keeps its two-source routing: a mal_link means Tenrai, otherwise
    # Open Library. AniList applies to the Tenrai branch only - an entry with
    # no mal_id has nothing for AniList to key on either.
    if entry.mal_link:
        autofill_book_from_mal(
            entry, force_replace_ratings=False, db=db, additive_tags=False
        )
        autofill_from_anilist(entry, MANGA, db, overwrite=False)
    else:
        autofill_book_from_openlibrary(entry, db)


def _fill_game(db, entry) -> None:
    """Every game source, in order. An IGDB link with no id has the id looked
    up by its slug first; IGDB then supplies the appid that Steam keys off, so
    a brand-new entry is complete after one pass. The cover is IGDB's, then
    Steam's portrait library capsule, then Steam's landscape header image -
    each only while the cover is still empty.

    Fill-only throughout: Steam's Metacritic score and progress and
    HowLongToBeat's three times, which Replace overwrites, are written here
    only where empty (overwrite=False).

    The SteamDB row is NOT derived here: it is `game_post_processing`, which
    runs for every entry in the run - a pure derivation off the appid must not
    sit behind `fill_eligible`, which gates network fetches.

    The Metacritic row rides on Steam's answer, inside
    autofill_game_from_steam. The HowLongToBeat search is its own fetch:
    Fill asks for a queued entry whose row or a time is empty, and not for
    one whose search already missed (hltb_missed_at) - a bulk Replace and the
    Autofill button retry those. See autofill_hltb_source."""
    autofill_igdb_id_from_link(entry)
    autofill_game_from_igdb(entry, db, additive_tags=False)
    autofill_game_from_steam(entry, db, overwrite=False)
    autofill_hltb_source(entry, db, overwrite=False)
    autofill_cover_from_steam(entry)
    autofill_cover_from_steam_header(entry)


def _fill_h_game(db, entry) -> None:
    """Game's sources with DLsite in front, and the cover taken in
    priority order: DLsite, then Steam's library capsule, then IGDB, then
    Steam's landscape header image.

    Every write is fill-only, so the order IS the priority. DLsite goes first.
    IGDB goes second (its id looked up by the link's slug when missing),
    cover held back, because it may supply the appid Steam keys off. Steam
    then writes its columns and offers its capsule, IGDB's cover is fetched
    for an entry that still has none, and Steam's header image is the last
    resort. The Metacritic and HowLongToBeat writes are made as _fill_game
    makes them."""
    autofill_h_game_from_dlsite(entry, db)
    autofill_igdb_id_from_link(entry)
    autofill_game_from_igdb(entry, db, cover=False, additive_tags=False)
    autofill_game_from_steam(entry, db, overwrite=False)
    autofill_hltb_source(entry, db, overwrite=False)
    autofill_cover_from_steam(entry)
    autofill_game_cover_from_igdb(entry)
    autofill_cover_from_steam_header(entry)


def _replace_comic(db, entry, bulk) -> None:
    """
    The comic detail page's Autofill & update: the Fill Comic fetch for one
    entry, blank columns only. Skipped with a warning when the hourly budget
    is spent - a single click must not block on the limiter for the hour -
    so the entry is left as it was saved.
    """
    if not comicvine_rate_limiter.has_capacity():
        fetch_warning("Comic Vine", "hourly budget spent; try again later")
        return
    autofill_comic_from_comicvine(entry, db)


def _start_game_run(db) -> None:
    """
    Drops the cached Steam library so a run reads today's playtime.

    The cache exists so one run costs one library request instead of one per
    game. In a long-lived uvicorn process it would otherwise outlive the run
    that filled it, and a Replace started tomorrow would write yesterday's
    hours. Wired as `pre_run` on the game spec so it fires exactly once, at
    the start of a Fill or a Replace, before any entry is queued - never
    once per entry, and never for the single-entry Replace, which touches
    one already-fetched entry and does not walk the library at all.
    """
    reset_owned_games_cache()


PIPELINES: dict[str, PipelineSpec] = {
    "anime": PipelineSpec(
        key="anime", label="Anime", model=Anime,
        extract_id=apply_extract_mal_id_anime,
        fill_eligible=lambda db, e: e.mal_id is not None and (
            has_missing_values_anime(e)
            or has_missing_credits(db, "anime", e)
            or has_missing_values_anilist(db, e)
            or needs_source_values(db, e.system_id, "anime", "mal")
        ),
        fill=_fill_anime,
        prime=lambda db, entries: prime_anilist_cache(entries, ANIME),
        post_run=lambda db: reset_anilist_cache(),
        fill_sleep=MAL_PAUSE,
        post_process=anime_post_processing,
        fill_after=(
            ("Deriving episode counts...", derive_ep_previous_all_anime),
            ("Syncing seasonal data...", run_sync_anime),
        ),
        replace_select=_linked(Anime, Anime.mal_id, Anime.mal_link),
        replace=lambda db, e, bulk: apply_single_replace_anime(db, e, bulk=bulk),
        replace_sleep=MAL_PAUSE,
        replace_after=(
            ("Deriving episode counts...", derive_ep_previous_all_anime),
            ("Syncing seasonal data...", run_sync_anime),
        ),
        single_after=(run_sync_anime,),
    ),
    "anime-movie": PipelineSpec(
        key="anime-movie", label="Anime Movie", model=AnimeMovies,
        extract_id=apply_extract_mal_id_anime,
        fill_eligible=lambda db, e: e.mal_id is not None and (
            has_missing_values_anime_movie(e)
            or has_missing_credits(db, "anime-movie", e)
            or has_missing_values_anilist(db, e)
            or needs_source_values(db, e.system_id, "anime-movie", "mal")
        ),
        fill=_fill_anime_movie,
        prime=lambda db, entries: prime_anilist_cache(entries, ANIME),
        post_run=lambda db: reset_anilist_cache(),
        fill_sleep=MAL_PAUSE,
        post_process=anime_movie_post_processing,
        fill_after=(("Syncing system options...", run_sync_anime_movie),),
        replace_select=_linked(AnimeMovies, AnimeMovies.mal_id, AnimeMovies.mal_link),
        replace=lambda db, e, bulk: apply_single_replace_anime_movie(db, e, bulk=bulk),
        replace_sleep=MAL_PAUSE,
        replace_after=(("Syncing system options...", run_sync_anime_movie),),
        single_after=(run_sync_anime_movie,),
    ),
    # The IMDb-keyed types. Fill selects an entry with an IMDb id (extract_id
    # has read it from the link first) and an empty field, and asks TMDB and
    # OMDb only for what is empty; its ratings are fill-only. The bulk
    # Replace takes the stalest ratings first (_imdb_linked) and asks both
    # sources every time. No fill_sleep: TMDB is throttled by
    # tmdb_rate_limiter, OMDb by the database counter. Once OMDb's day is
    # spent the run stops (_omdb_open), the rest named as skipped.
    "movie": PipelineSpec(
        key="movie", label="Movie", model=Movies,
        extract_id=apply_extract_imdb_id,
        fill_eligible=lambda db, e: e.imdb_id is not None and (
            has_missing_values_movie(db, e)
            or needs_source_values(db, e.system_id, "movie", "tmdb")
        ),
        fill=lambda db, e: autofill_movie_from_imdb(
            e, db, force_replace_ratings=False, additive_tags=False
        ),
        budget=_omdb_open,
        replace_select=_imdb_linked(Movies),
        replace=lambda db, e, bulk: apply_single_replace_movie(db, e, bulk=bulk),
    ),
    "tv-show": PipelineSpec(
        key="tv-show", label="TV Show", model=TVShows,
        extract_id=apply_extract_imdb_id,
        fill_eligible=lambda db, e: e.imdb_id is not None and (
            has_missing_values_tv_show(e)
            or needs_source_values(db, e.system_id, "tv-show", "tmdb")
        ),
        fill=lambda db, e: autofill_tv_show_from_imdb(
            e, db, force_replace_ratings=False, additive_tags=False
        ),
        post_process=tv_show_post_processing,
        fill_after=(("Syncing system options...", run_sync_tv_show),),
        budget=_omdb_open,
        replace_select=_imdb_linked(TVShows),
        replace=lambda db, e, bulk: apply_single_replace_tv_show(db, e, bulk=bulk),
        replace_after=(("Syncing system options...", run_sync_tv_show),),
    ),
    "cartoon": PipelineSpec(
        key="cartoon", label="Cartoon", model=Cartoon,
        extract_id=apply_extract_imdb_id,
        # Every airing type: TV and Movie by their own path, a Special (or
        # anything else) routed by what TMDB's Find returns.
        fill_eligible=lambda db, e: e.imdb_id is not None and (
            has_missing_values_cartoon(e)
            or needs_source_values(db, e.system_id, "cartoon", "tmdb")
        ),
        fill=lambda db, e: autofill_cartoon_from_imdb(
            e, db, force_replace_ratings=False, additive_tags=False
        ),
        post_process=cartoon_post_processing,
        fill_after=(("Syncing system options...", run_sync_cartoon),),
        budget=_omdb_open,
        replace_select=_imdb_linked(Cartoon),
        replace=lambda db, e, bulk: apply_single_replace_cartoon(db, e, bulk=bulk),
        replace_after=(("Syncing system options...", run_sync_cartoon),),
        single_after=(run_sync_cartoon,),
    ),
    "manga": PipelineSpec(
        key="manga", label="Manga", model=Manga,
        extract_id=apply_extract_mal_id_manga_book,
        fill_eligible=lambda db, e: e.mal_id is not None and (
            has_missing_values_manga(e)
            or has_missing_credits(db, "manga", e)
            or has_missing_values_anilist(db, e)
            or needs_source_values(db, e.system_id, "manga", "mal")
        ),
        fill=_fill_manga,
        prime=lambda db, entries: prime_anilist_cache(entries, MANGA),
        post_run=lambda db: reset_anilist_cache(),
        fill_sleep=MAL_PAUSE,
        post_process=manga_post_processing,
        fill_after=(("Syncing system options...", run_sync_manga),),
        replace_select=_linked(Manga, Manga.mal_id, Manga.mal_link),
        replace=lambda db, e, bulk: apply_single_replace_manga(db, e, bulk=bulk),
        replace_sleep=MAL_PAUSE,
        replace_after=(("Syncing system options...", run_sync_manga),),
        single_after=(run_sync_manga,),
    ),
    "book": PipelineSpec(
        key="book", label="Book", model=Book,
        # Book is the one type with two sources, so both extractors run.
        extract_id=apply_extract_book_ids,
        # A mal_link means Tenrai, which returns strictly more. Open Library
        # covers only the books MAL does not have. The `not e.mal_link`
        # guard on the second branch keeps eligibility identical to the
        # routing below: without it, a MAL-complete book with no author
        # credit would be eligible forever and never progress. Both branches
        # test mal_link (and openlibrary_id) truthily, matching `fill`'s
        # routing and the autofill's own guard, so an empty string can't
        # disagree between them the way it would under an `is not None`
        # check.
        fill_eligible=lambda db, e: bool(
            (
                e.mal_link
                and (
                    has_missing_values_book(e)
                    or has_missing_credits(db, "book", e)
                    or (e.mal_id is not None and has_missing_values_anilist(db, e))
                    or (
                        e.mal_id is not None
                        and needs_source_values(db, e.system_id, "book", "mal")
                    )
                )
            )
            or (
                not e.mal_link
                and e.openlibrary_id
                and has_missing_values_book_openlibrary(db, e)
            )
        ),
        fill=_fill_book,
        prime=lambda db, entries: prime_anilist_cache(entries, MANGA),
        post_run=lambda db: reset_anilist_cache(),
        fill_sleep=MAL_PAUSE,
        fill_after=(("Syncing system options...", run_sync_book),),
        # Either source: a MAL-linked book refetches from MAL and AniList,
        # one linked only to Open Library from Open Library (the same
        # routing as `fill`, in apply_single_replace_book).
        replace_select=_linked(
            Book, Book.mal_id, Book.mal_link, Book.openlibrary_id, Book.openlibrary_link
        ),
        replace=lambda db, e, bulk: apply_single_replace_book(db, e, bulk=bulk),
        replace_sleep=MAL_PAUSE,
        replace_after=(("Syncing system options...", run_sync_book),),
        single_after=(run_sync_book,),
    ),
    "comic": PipelineSpec(
        key="comic", label="Comic", model=Comic,
        extract_id=apply_extract_comicvine_id,
        fill_eligible=lambda db, e: e.comicvine_id is not None and has_missing_values_comic(db, e),
        fill=lambda db, e: autofill_comic_from_comicvine(e, db),
        fill_sleep=COMICVINE_PAUSE,
        fill_after=(("Syncing system options...", run_sync_comic),),
        # ~200 requests/hour: stop when the budget is gone rather than block.
        budget=comicvine_rate_limiter.has_capacity,
        # Fill Comic is run on its own, never inside Fill All (quota), and there
        # is no bulk Replace. The single Replace - the Autofill button - fetches
        # one volume, fill-only.
        in_fill_all=False,
        replace_select=None,
        replace=_replace_comic,
        single_after=(run_sync_comic,),
        in_replace_all=False,
    ),
    "game": PipelineSpec(
        key="game", label="Game", model=Game,
        extract_id=apply_extract_game_ids,
        # Four clauses, one per reason to fetch: IGDB's columns are not
        # full; an IGDB link has no id yet (looked up by its slug); Steam has
        # written nothing at all; HowLongToBeat's row or a time is empty and
        # no search has missed. The clauses are not independent in practice:
        # `_fill_game` always calls every autofill, and
        # autofill_game_from_igdb only skips on a missing igdb_id - not on
        # already-complete columns - so an entry admitted by another clause
        # still spends its IGDB request. That is accepted rather than gated:
        # has_missing_values_game reads columns only, and gating IGDB on it
        # would also skip the credit/tag/Steam-pair writes that legitimately
        # still run once the columns are full. A fifth reason: its four
        # IGDB tag fields are empty and no IGDB value is recorded for it
        # (needs_source_values), so a game without genres is asked once.
        fill_eligible=lambda db, e: (
            (
                e.igdb_id is not None
                and (
                    has_missing_values_game(e)
                    or has_missing_credits(db, "game", e)
                    or needs_source_values(db, e.system_id, "game", "igdb")
                )
            )
            or needs_igdb_id_lookup(e)
            or has_missing_values_game_steam(e)
            or has_missing_values_hltb(db, e)
            # A credited studio or 發行商 with no IGDB id, which the IGDB
            # fill would give one.
            or has_unlinked_igdb_companies(db, e)
        ),
        fill=_fill_game,
        # Every entry, not just the queue: the SteamDB row is a pure
        # derivation off the appid and must not be gated on a column check
        # meant for network fetches.
        post_process=game_post_processing,
        pre_run=_start_game_run,
        # IGDB paces at 4/second; the Steam storefront's window is far
        # tighter, so it sets the pace of a game run.
        fill_sleep=STEAM_PAUSE,
        fill_after=(("Syncing system options...", run_sync_game),),
        # ~200 requests/5 minutes: stop when the window is gone rather than
        # block, the same bargain Comic Vine makes with its hourly quota.
        budget=steam_store_rate_limiter.has_capacity,
        # Every source, as Fill: IGDB fill-only, then Steam, whose Metacritic
        # score and playtime / achievement progress, and HowLongToBeat, whose
        # three times, are what Replace overwrites. An entry linked to IGDB
        # or Steam is selected; the Steam budget gates every entry, since
        # IGDB can hand Steam an appid mid-run.
        replace_select=_linked(
            Game, Game.steam_appid, Game.steam_link, Game.igdb_id, Game.igdb_link
        ),
        replace=lambda db, e, bulk: apply_single_replace_game(db, e, bulk=bulk),
        replace_sleep=STEAM_PAUSE,
        replace_after=(("Syncing system options...", run_sync_game),),
        single_after=(run_sync_game,),
    ),
    # Tenrai's manga record, like manga minus AniList and the ratings:
    # serialization status, the two dates, the cover, and a finished KR
    # entry's chapter total (autofill_h_comic_from_mal), all fill-only. Every
    # run and the single-entry Replace end in the h-comic sync, which keeps the
    # region rule, and the gated label sync, which keeps the label on.
    "h-comic": PipelineSpec(
        key="h-comic", label="H-Comic", model=HComic,
        extract_id=apply_extract_mal_id_manga_book,
        fill_eligible=lambda db, e: (
            e.mal_id is not None and has_missing_values_h_comic(e)
        ),
        fill=lambda db, e: autofill_h_comic_from_mal(e, db=db),
        fill_sleep=MAL_PAUSE,
        fill_after=(
            ("Syncing h-comic invariants...", run_sync_h_comic),
            ("Syncing gated labels...", run_sync_gated_labels),
        ),
        replace_select=_linked(HComic, HComic.mal_id, HComic.mal_link),
        replace=lambda db, e, bulk: apply_single_replace_h_comic(db, e, bulk=bulk),
        replace_sleep=MAL_PAUSE,
        replace_after=(
            ("Syncing h-comic invariants...", run_sync_h_comic),
            ("Syncing gated labels...", run_sync_gated_labels),
        ),
        single_after=(run_sync_h_comic, run_sync_gated_labels),
    ),
    # Tenrai, like anime minus AniList, for four things only: airing status,
    # release date, episode count and the cover - all fill-only. Every run and
    # the single-entry Replace end in the hentai sync and the gated label sync,
    # which keeps the label on. The AniDB id is still extracted from its link,
    # but nothing fetches from AniDB.
    "hentai": PipelineSpec(
        key="hentai", label="Hentai", model=Hentai,
        extract_id=apply_extract_hentai_ids,
        fill_eligible=lambda db, e: (
            e.mal_id is not None and has_missing_values_hentai(e)
        ),
        fill=lambda db, e: autofill_hentai_from_mal(e, db=db),
        fill_sleep=MAL_PAUSE,
        fill_after=(
            ("Syncing system options...", run_sync_hentai),
            ("Syncing gated labels...", run_sync_gated_labels),
        ),
        replace_select=_linked(Hentai, Hentai.mal_id, Hentai.mal_link),
        replace=lambda db, e, bulk: apply_single_replace_hentai(db, e, bulk=bulk),
        replace_sleep=MAL_PAUSE,
        replace_after=(
            ("Syncing system options...", run_sync_hentai),
            ("Syncing gated labels...", run_sync_gated_labels),
        ),
        single_after=(run_sync_hentai, run_sync_gated_labels),
    ),
    # Game's spec on the h-game table plus DLsite: game's two sources, gates
    # and pacing, with DLsite in front and the cover taken DLsite, then
    # Steam's capsule, then IGDB, then Steam's header (_fill_h_game). The autofills write only the columns
    # and tags the table has (autofill.py). In Fill All and Replace All, as
    # Game is.
    "h-game": PipelineSpec(
        key="h-game", label="H-Game", model=HGame,
        extract_id=apply_extract_game_ids,
        fill_eligible=lambda db, e: (
            (
                e.igdb_id is not None
                and (has_missing_values_game(e) or has_missing_credits(db, "h-game", e))
            )
            or needs_igdb_id_lookup(e)
            or has_missing_values_game_steam(e)
            or has_missing_values_h_game_dlsite(db, e)
            or has_missing_values_hltb(db, e)
            or has_unlinked_igdb_companies(db, e)
        ),
        fill=_fill_h_game,
        post_process=game_post_processing,
        pre_run=_start_game_run,
        fill_sleep=STEAM_PAUSE,
        fill_after=(
            ("Syncing system options...", run_sync_game),
            ("Syncing gated labels...", run_sync_gated_labels),
        ),
        budget=steam_store_rate_limiter.has_capacity,
        replace_select=_linked(
            HGame,
            HGame.steam_appid,
            HGame.steam_link,
            HGame.igdb_id,
            HGame.igdb_link,
            HGame.dlsite_link_jp,
            HGame.dlsite_link_tw,
        ),
        replace=lambda db, e, bulk: apply_single_replace_h_game(db, e, bulk=bulk),
        replace_sleep=STEAM_PAUSE,
        replace_after=(
            ("Syncing system options...", run_sync_game),
            ("Syncing gated labels...", run_sync_gated_labels),
        ),
        single_after=(run_sync_game, run_sync_gated_labels),
    ),
    "studio": PipelineSpec(
        key="studio", label="Studio", model=Studio,
        # Not a media entry: nothing to post-process and nothing to sync
        # afterwards. Two sources, MAL then IGDB, each for a studio with its
        # id and a blank column it fills; an IGDB page link with no id has
        # the id looked up by its slug first (autofill_studio_from_sources).
        extract_id=apply_extract_studio_ids,
        fill_eligible=lambda db, e: (
            (e.mal_id is not None and has_missing_values_studio(e))
            or (has_igdb_source(e) and has_missing_values_company_igdb(e, "studio"))
        ),
        fill=lambda db, e: autofill_studio_from_sources(e),
        fill_sleep=MAL_PAUSE,
        fill_only=True,
        in_replace_all=False,
    ),
    "publisher": PipelineSpec(
        key="publisher", label="Publisher", model=Publisher,
        # IGDB's company record, for a publisher with an IGDB id (or a page
        # link whose slug gives one) and a blank column it fills. After
        # Studio, so Fill All runs the two companies together. No Replace.
        extract_id=apply_extract_igdb_id_company,
        fill_eligible=lambda db, e: (
            has_igdb_source(e) and has_missing_values_company_igdb(e, "publisher")
        ),
        fill=lambda db, e: autofill_publisher_from_igdb(e),
        fill_sleep=IGDB_PAUSE,
        fill_only=True,
        in_replace_all=False,
    ),
    "person-mal": PipelineSpec(
        key="person-mal", label="Person (MAL)", model=Person,
        # Not a media entry either. Every person with a MAL id is filled,
        # whatever role they hold: MAL serves seiyuu, directors and authors
        # from one people endpoint. Before person-tmdb, so MAL's values win.
        extract_id=apply_extract_mal_id_person,
        fill_eligible=lambda db, e: e.mal_id is not None and has_missing_values_person(e),
        fill=lambda db, e: autofill_person_from_mal(e, db),
        fill_sleep=MAL_PAUSE,
        fill_only=True,
        in_replace_all=False,
    ),
    "person-tmdb": PipelineSpec(
        key="person-tmdb", label="Person (TMDB)", model=Person,
        # TMDB's person record, found through the IMDb name id. It fills only
        # what person-mal left blank - both are fill-only, and Fill All runs
        # this one second. No fill_sleep: every TMDB call is throttled by
        # tmdb_rate_limiter, as the movie, tv-show and cartoon fills are.
        extract_id=apply_extract_imdb_id_person,
        fill_eligible=lambda db, e: (
            e.imdb_id is not None and has_missing_values_person_tmdb(e)
        ),
        fill=lambda db, e: autofill_person_from_tmdb(e, db),
        fill_only=True,
        in_replace_all=False,
    ),
    "character": PipelineSpec(
        key="character", label="Character", model=Character,
        # Not a media entry, like the two above. Only the character row is
        # walked: an identity has no MAL record of its own, so there is
        # nothing to fill it from.
        extract_id=apply_extract_mal_id_character,
        fill_eligible=lambda db, e: e.mal_id is not None and has_missing_values_character(e),
        fill=lambda db, e: autofill_character_from_mal(e),
        fill_sleep=MAL_PAUSE,
        fill_only=True,
        in_replace_all=False,
    ),
}

FILL_ALL = [s for s in PIPELINES.values() if s.in_fill_all]
REPLACE_ALL = [s for s in PIPELINES.values() if s.in_replace_all]
