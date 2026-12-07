"""Field derivation: ep_previous, season, id/season extraction.

Neither order nor prequel/sequel is derived any more, for the same
reason: chaining a franchise by release order cannot tell a sequel from a side
story, and guessed wrong often enough to be worth losing. Relations moved to
the `media_relation` table and ordering to order_list / order_item,
where both are curated by hand.
"""

import logging
from typing import Any, Union

from sqlalchemy.orm import Session

from app.models import (
    Anime,
    Book,
    Cartoon,
    Character,
    Comic,
    Manga,
    Media,
    Movies,
    Person,
    Studio,
    TVShows,
)
from app.utils import release_date
from app.utils.comicvine_utils import extract_comicvine_id
from app.utils.igdb_utils import extract_igdb_company_id, extract_igdb_id
from app.utils.openlibrary_utils import extract_openlibrary_id
from app.utils.steam_utils import extract_steam_appid, steamdb_link_for
from app.utils.utils import (
    PART_PATTERN,
    SEASON_PATTERN,
    calculate_seasonal_from_month,
    extract_anidb_aid,
    extract_imdb_id,
    extract_imdb_id_person,
    extract_mal_id_anime,
    extract_mal_id_character,
    extract_mal_id_manga_book,
    extract_mal_id_person,
    extract_mal_id_producer,
    extract_season_from_chinese_title,
    extract_season_from_title,
)

logger = logging.getLogger(__name__)


def apply_extract_mal_id_anime(anime: Anime) -> bool:
    mal_id = extract_mal_id_anime(anime.mal_link)
    if mal_id:
        anime.mal_id = mal_id
        return True
    return False


def apply_extract_anidb_id(entry) -> bool:
    """Extracts the AniDB anime id from anidb_link onto anidb_id. True if set."""
    aid = extract_anidb_aid(entry.anidb_link)
    if aid:
        entry.anidb_id = aid
        return True
    return False


def apply_extract_hentai_ids(entry) -> bool:
    """Both of a hentai's external ids. An entry can carry a MAL link, an
    AniDB link, or both, so this returns True when either extractor did,
    rather than short-circuiting on the first - as apply_extract_game_ids."""
    mal = apply_extract_mal_id_anime(entry)
    anidb = apply_extract_anidb_id(entry)
    return mal or anidb


def apply_extract_mal_id_studio(studio: Studio) -> bool:
    """Extracts the MAL producer ID from mal_link onto mal_id. True if set."""
    mal_id = extract_mal_id_producer(studio.mal_link)
    if mal_id:
        studio.mal_id = mal_id
        return True
    return False


def apply_extract_igdb_id_company(company) -> bool:
    """Extracts the IGDB company id from a studio's or publisher's igdb_link
    (an API URL) onto igdb_id. True if set. A public page carries only a
    slug, which Autofill and Fill look up (autofill_company_igdb_id_from_link);
    an existing id is left untouched."""
    igdb_id = extract_igdb_company_id(company.igdb_link)
    if igdb_id:
        company.igdb_id = igdb_id
        return True
    return False


def keep_igdb_id_across_write(company, old_link, old_id, id_sent: bool) -> None:
    """
    A write that does not send igdb_id keeps the one the company holds while
    its igdb_link is unchanged - an id looked up from a page link's slug is
    not in the link, so re-deriving alone would lose it - and clears it when
    the link changed, so a new link is never paired with the old company's
    id. A write that sends igdb_id keeps what it sent. Then the id is derived
    from the link (apply_extract_igdb_id_company).
    """
    if not id_sent:
        company.igdb_id = old_id if company.igdb_link == old_link else None
    apply_extract_igdb_id_company(company)


def apply_extract_studio_ids(studio: Studio) -> bool:
    """Both of a studio's external ids, MAL and IGDB. Each extractor runs,
    rather than short-circuiting on the first (as apply_extract_game_ids)."""
    mal = apply_extract_mal_id_studio(studio)
    igdb = apply_extract_igdb_id_company(studio)
    return mal or igdb


def apply_extract_mal_id_person(person: Person) -> bool:
    """Extracts the MAL people ID from mal_link onto mal_id. True if set."""
    mal_id = extract_mal_id_person(person.mal_link)
    if mal_id:
        person.mal_id = mal_id
        return True
    return False


def apply_extract_imdb_id_person(person: Person) -> bool:
    """Extracts the IMDb name id (nm...) from imdb_link onto imdb_id. True if
    set. A link with no name id leaves an existing imdb_id untouched."""
    imdb_id = extract_imdb_id_person(person.imdb_link)
    if imdb_id:
        person.imdb_id = imdb_id
        return True
    return False


def apply_extract_person_ids(person: Person) -> bool:
    """Both of a person's external ids, as every person write derives them.
    Each extractor runs, rather than short-circuiting on the first - a person
    can carry a MAL link, an IMDb link, or both (as apply_extract_game_ids)."""
    mal = apply_extract_mal_id_person(person)
    imdb = apply_extract_imdb_id_person(person)
    return mal or imdb


def apply_extract_mal_id_character(character: Character) -> bool:
    """Extracts the MAL character ID from mal_link onto mal_id. True if set."""
    mal_id = extract_mal_id_character(character.mal_link)
    if mal_id:
        character.mal_id = mal_id
        return True
    return False


def apply_extract_mal_id_manga_book(entry: Union[Manga, Book]) -> bool:
    """Extracts MAL manga ID from mal_link and writes it to mal_id. Returns True if set."""
    mal_id = extract_mal_id_manga_book(entry.mal_link)
    if mal_id:
        entry.mal_id = mal_id
        return True
    return False


def apply_extract_openlibrary_id(entry: Book) -> bool:
    """Extracts the Open Library work ID from openlibrary_link and writes it to
    openlibrary_id. Returns True if set. An unparseable link leaves any existing
    ID untouched — the ID is the fill pipeline's only handle on the entry."""
    work_id = extract_openlibrary_id(entry.openlibrary_link)
    if work_id:
        entry.openlibrary_id = work_id
        return True
    return False


def apply_extract_book_ids(entry: Book) -> bool:
    """Book is the one media type with two possible sources, so both extractors
    run on every entry. Both are called before the `or`, deliberately: a book
    can carry a MAL link and an Open Library link at once, and short-circuiting
    would silently skip the second."""
    mal_found = apply_extract_mal_id_manga_book(entry)
    openlibrary_found = apply_extract_openlibrary_id(entry)
    return mal_found or openlibrary_found


def apply_extract_comicvine_id(entry: Comic) -> bool:
    """Extracts the Comic Vine volume ID from comicvine_link and writes it to
    comicvine_id. Returns True if set. An unparseable link leaves any existing
    ID untouched — the ID is the fill pipeline's only handle on the entry."""
    comicvine_id = extract_comicvine_id(entry.comicvine_link)
    if comicvine_id:
        entry.comicvine_id = comicvine_id
        return True
    return False


def apply_extract_igdb_id(entry) -> bool:
    """Extracts the numeric IGDB game ID from igdb_link and writes it to
    igdb_id. Returns True if set. An unparseable link leaves any existing ID
    untouched - the ID is the fill pipeline's only handle on the entry, and a
    www.igdb.com slug URL legitimately carries no id at all."""
    igdb_id = extract_igdb_id(entry.igdb_link)
    if igdb_id:
        entry.igdb_id = igdb_id
        return True
    return False


def apply_extract_steam_appid(entry) -> bool:
    """Extracts the numeric Steam appid from steam_link and writes it to
    steam_appid. Returns True if set. An unparseable link leaves any existing
    id untouched - the appid is the Steam pipeline's only handle on the entry,
    and a community or slug URL legitimately carries none."""
    steam_appid = extract_steam_appid(entry.steam_link)
    if steam_appid:
        entry.steam_appid = steam_appid
        return True
    return False


def derive_steamdb_source(game, db: Session) -> bool:
    """
    The game's SteamDB reference row, derived from steam_appid.

    SteamDB is a display-only link, so it is a media_source reference row
    rather than a column - the same rule GAME_REFERENCE_SOURCES states. It is
    derived rather than fetched: the appid already in hand is the whole of a
    SteamDB URL, which is why this sits here and not in
    autofill_game_from_steam, whose row would otherwise depend on a storefront
    request succeeding.

    Fill-only, through upsert_main_source: an existing SteamDB row is left
    alone, url and all, so a hand-entered one wins. Returns True when a row
    was added. Does not commit.
    """
    # Imported here rather than at module scope: sources imports credits,
    # which must not pull this module back in - the same reason autofill
    # defers its own import of it.
    from app.services.domain.sources import upsert_main_source
    from app.utils.source_fields import STEAMDB_VALUE

    if not game.steam_appid:
        return False

    return upsert_main_source(
        db,
        game.system_id,
        "reference",
        STEAMDB_VALUE,
        steamdb_link_for(game.steam_appid),
    )


def apply_extract_game_ids(entry) -> bool:
    """Both of a game's external ids. A game can carry an IGDB link, a Steam
    link, or both, and the two sources are independent - so this returns True
    when either extractor did, rather than short-circuiting on the first."""
    igdb = apply_extract_igdb_id(entry)
    steam = apply_extract_steam_appid(entry)
    return igdb or steam


def apply_extract_imdb_id(entry: Union[Movies, TVShows, Cartoon]) -> bool:
    """Extracts IMDb ID from imdb_link and writes it to imdb_id. Returns True if set."""
    imdb_id = extract_imdb_id(entry.imdb_link)
    if imdb_id:
        entry.imdb_id = imdb_id
        return True
    return False


def apply_extract_season_from_title(entry: Union[Anime, TVShows, Cartoon]) -> bool:
    """
    Fills season_part from the entry's names. Returns True when it wrote one.

    TV and ONA anime, and TV Shows and Cartoons of type TV, only. The names
    are read in order - EN, then Roman (anime only), then CN - and the first
    that states a season or part is used; the Alt name is never read. The
    caller decides whether season_part may be written (post-processing only
    calls this while it is empty).
    """
    if isinstance(entry, Cartoon):
        if entry.airing_type != "TV":
            return False
        names = [
            (extract_season_from_title, entry.cartoon_name_en),
            (extract_season_from_chinese_title, entry.cartoon_name_cn),
        ]
    elif isinstance(entry, TVShows):
        if entry.airing_type != "TV":
            return False
        names = [
            (extract_season_from_title, entry.tv_name_en),
            (extract_season_from_chinese_title, entry.tv_name_cn),
        ]
    else:
        if entry.airing_type not in ("TV", "ONA"):
            return False
        names = [
            (extract_season_from_title, entry.anime_name_en),
            (extract_season_from_title, entry.anime_name_roman),
            (extract_season_from_chinese_title, entry.anime_name_cn),
        ]
    for extract, name in names:
        extracted = extract(name)
        if extracted:
            entry.season_part = extracted
            return True
    return False


def apply_calculate_seasonal_from_month(anime: Anime) -> bool:
    """
    Fills release_season from the month component of release_date_jp - the
    season is the Japanese airing's.

    Only fires when release_date_jp carries month-or-better precision and no
    season is already set. A year-only date leaves the season exactly as it
    is: autofill writes release_season straight from the Tenrai response,
    independently of any month, so an anime can legitimately carry a season
    it never had a month for. Clearing that would destroy real data.

    Returns True only when it actually wrote a value.
    """
    if anime.release_season is not None:
        return False
    if not anime.release_date_jp or len(str(anime.release_date_jp)) < 7:
        return False

    key = release_date.sort_key(anime.release_date_jp)
    if key is None:
        return False

    season = calculate_seasonal_from_month(f"{key[1]:02d}")
    if season is None:
        return False

    anime.release_season = season
    return True


def season_part_sort_key(season_part: Any) -> tuple[int, int]:
    """
    Where a season_part sits in its series: (season, part).

    A missing number counts as 1, so "Season 3" is (3, 1), "Part 2" and
    "Cour 2" are (1, 2) and an unset value is (1, 1). Shared by derive_ep_previous_anime and
    seed_sequel_relations (app/services/domain/media_relation.py), which order
    the same sibling group and must agree on what comes first.
    """
    s_part = str(season_part or "")
    s_match = SEASON_PATTERN.search(s_part)
    p_match = PART_PATTERN.search(s_part)
    s_num = int(s_match.group(1)) if s_match else 1
    p_num = int(p_match.group(1)) if p_match else 1
    return (s_num, p_num)


_SERIES_UNSET = object()


def derive_ep_previous_anime(
    db: Session, franchise_id: Any, series_id: Any = _SERIES_UNSET
) -> None:
    """
    Derives ep_previous for eligible anime entries within one franchise.
    Eligible: same franchise+series, airing_type TV/ONA, ep_special null, season_part set.
    Each series forms its own sibling group; no-series entries form their own group.
    When series_id is provided (including None for no-series), only that group is processed.
    When series_id is omitted, all groups in the franchise are processed.
    Only fills entries where ep_previous is currently None.

    The Season 1 Part 1 entry - (1, 1) by season_part_sort_key, whatever its
    spelling - gets 0; any other gets the previous entry's count plus its
    episode total. A group stops at the first entry whose total or count is
    unknown, or whose total is 0. A group holding two entries of the same
    season and part cannot be ordered and is skipped, as seed_sequel_relations
    skips it.
    """
    if not franchise_id:
        return

    def get_sort_key(a: Anime):
        return season_part_sort_key(a.season_part)

    def process_group(siblings: list) -> None:
        if not siblings:
            return
        sorted_siblings = sorted(siblings, key=get_sort_key)
        keys = [get_sort_key(a) for a in sorted_siblings]
        if len(set(keys)) != len(keys):
            return
        for i, entry in enumerate(sorted_siblings):
            if entry.ep_previous is not None:
                continue
            if keys[i] == (1, 1):
                entry.ep_previous = 0
                continue
            if i == 0:
                break
            prev = sorted_siblings[i - 1]
            if not prev.ep_total:
                break
            if prev.ep_previous is None:
                break
            entry.ep_previous = prev.ep_previous + prev.ep_total

    # Joined to media: the parent links live there now, so a filter on them
    # cannot go through the association proxy.
    base_query = db.query(Anime).join(Anime.media_row).filter(
        Media.franchise_id == franchise_id,
        Anime.airing_type.in_(["TV", "ONA"]),
        Anime.ep_special.is_(None),
        Anime.season_part.isnot(None),
    )

    if series_id is not _SERIES_UNSET:
        # Specific group: series UUID or None (no-series)
        if series_id is None:
            base_query = base_query.filter(Media.series_id.is_(None))
        else:
            base_query = base_query.filter(Media.series_id == series_id)
        process_group(base_query.all())
    else:
        # All groups: partition by series_id and process each independently
        all_eligible = base_query.all()
        groups: dict = {}
        for anime in all_eligible:
            groups.setdefault(anime.series_id, []).append(anime)
        for group in groups.values():
            process_group(group)


def derive_season_1_anime(anime: Anime, db: Session) -> None:
    if anime.season_part is not None:
        return
    if not anime.franchise_id or anime.airing_type != "TV":
        return
    tv_count = (
        db.query(Anime)
        .join(Anime.media_row)
        .filter(Media.franchise_id == anime.franchise_id, Anime.airing_type == "TV")
        .count()
    )
    if tv_count == 1:
        anime.season_part = "Season 1"


def derive_season_1_tv_show(tv_show: TVShows, db: Session) -> None:
    if tv_show.season_part is not None:
        return
    if not tv_show.franchise_id:
        return
    count = (
        db.query(TVShows)
        .join(TVShows.media_row)
        .filter(Media.franchise_id == tv_show.franchise_id)
        .count()
    )
    if count == 1:
        tv_show.season_part = "Season 1"


def derive_season_1_cartoon(cartoon: Cartoon, db: Session) -> None:
    if cartoon.season_part is not None:
        return
    if not cartoon.franchise_id:
        return
    if cartoon.airing_type != "TV":
        return
    count = (
        db.query(Cartoon)
        .join(Cartoon.media_row)
        .filter(
            Media.franchise_id == cartoon.franchise_id,
            Cartoon.airing_type == "TV",
        )
        .count()
    )
    if count == 1:
        cartoon.season_part = "Season 1"
