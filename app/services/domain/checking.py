"""
Missing-value checks and episode/volume/chapter math validation.

A media entry's column counts as missing when it is blank or holds a date
short of a day (release_date.is_unfilled), the test the completeness tier
uses too - so Fill selects a media entry whose date lacks a day, and may
complete it (release_date.fuller). Comic Vine and Open Library are the
exception: both give a year and never a day, so for them only a blank date
is missing, or every year-only media entry would be fetched on every run for
nothing.

A field carrying the Does not exist mark (completeness.py) is never missing:
no value exists for Fill to fetch. A marked partial date is "No day", and so
is not missing either.
"""

import logging
from typing import Union

from sqlalchemy.orm import Session

from app.models import (
    Anime,
    AnimeMovies,
    Book,
    Cartoon,
    Character,
    Comic,
    Hentai,
    Manga,
    Person,
    Publisher,
    Studio,
    TVShows,
)
from app.services.domain.completeness import mark_key, marked_fields
from app.utils.constants import H_COMIC_REGION_KR
from app.utils.release_date import is_unfilled
from app.utils.utils import (
    ANIME_FIELDS_TO_FILL,
    ANIME_MOVIE_FIELDS_TO_FILL,
    BOOK_FIELDS_TO_FILL,
    BOOK_OPENLIBRARY_FIELDS_TO_FILL,
    BOOK_OPENLIBRARY_LINK_FIELDS_TO_FILL,
    CARTOON_MOVIE_FIELDS_TO_FILL,
    CARTOON_TV_FIELDS_TO_FILL,
    CHARACTER_FIELDS_TO_FILL,
    COMIC_FIELDS_TO_FILL,
    COMIC_LINK_FIELDS_TO_FILL,
    GAME_FIELDS_TO_FILL,
    H_COMIC_FIELDS_TO_FILL,
    H_GAME_DLSITE_FIELDS_TO_FILL,
    H_GAME_DLSITE_LINK_FIELDS_TO_FILL,
    HENTAI_FIELDS_TO_FILL,
    MANGA_FIELDS_TO_FILL,
    MOVIE_FIELDS_TO_FILL,
    MOVIE_LINK_FIELDS_TO_FILL,
    PERSON_FIELDS_TO_FILL,
    PERSON_TMDB_FIELDS_TO_FILL,
    SPECIAL_FIELDS_TO_FILL,
    STUDIO_FIELDS_TO_FILL,
    TV_SHOW_FIELDS_TO_FILL,
    validate_ch_math,
    validate_episode_math,
    validate_vol_math,
)

logger = logging.getLogger(__name__)


def _marked(entry) -> frozenset[str]:
    """The field keys the media entry marks Does not exist; none for a record
    with no marks (a studio, person or character has no field_marks)."""
    return marked_fields(getattr(entry, "field_marks", None))


def _unfilled(entry, field: str) -> bool:
    """A column Fill counts as missing: blank or short of a day
    (release_date.is_unfilled), and not marked Does not exist."""
    return field not in _marked(entry) and is_unfilled(field, getattr(entry, field, None))


def _blank(entry, field: str) -> bool:
    """A column missing for a source that gives a year and never a day
    (Comic Vine, Open Library): only a blank one, and not a marked one."""
    if field in _marked(entry):
        return False
    val = getattr(entry, field, None)
    return val is None or str(val).strip() == ""


def _absent(entry, field: str) -> bool:
    """None and not marked Does not exist - the test for a number or a total."""
    return field not in _marked(entry) and getattr(entry, field, None) is None


# The credits Fill picks a media entry for while the role is empty (D4):
# MAL's studio, author and illustrator, and IGDB's studio and 發行商 (the
# publisher role). Each is read only where the type's source writes it.
FILL_CREDIT_ROLES: dict[str, tuple[str, ...]] = {
    "anime": ("studio",),
    "anime-movie": ("studio",),
    "manga": ("author", "illustrator"),
    "book": ("author", "illustrator"),
    "game": ("studio", "publisher"),
    "h-game": ("studio",),
}


def has_missing_credits(db, media_type: str, entry) -> bool:
    """
    True when a role Fill's source credits (FILL_CREDIT_ROLES) has no credit
    on the media entry and is not marked Does not exist. Book's MAL row and
    Game's IGDB row gate this on their own source; the caller decides.
    """
    from app.services.domain.credits import credit_names

    marks = _marked(entry)
    return any(
        mark_key(media_type, "credit", role) not in marks
        and not credit_names(db, entry.system_id, role)
        for role in FILL_CREDIT_ROLES.get(media_type, ())
    )


def apply_validate_episode_math(entry: Union[Anime, TVShows, Cartoon, Hentai]) -> bool:
    """
    Clamps ep_total to a sane value. Returns True if it changed.

    The episode count a viewer has reached used to be clamped alongside it,
    back when both lived on this row. It is on user_media_list now and belongs
    to whoever is watching, so this function - which runs inside Fill and
    Replace - may not touch it. A None second argument is what
    validate_episode_math already reads as "no progress".
    """
    ep_total = getattr(entry, "ep_total", None)
    if ep_total is None:
        return False
    safe_total, _ = validate_episode_math(ep_total, None)
    if ep_total != safe_total:
        entry.ep_total = safe_total
        return True
    return False


def apply_validate_vol_math(manga: Manga) -> bool:
    """
    Clamps vol_total to a sane value. Returns True if it changed.

    vol_fin used to be clamped alongside it, back when both lived on this row.
    It is now on user_media_list and belongs to whoever is reading, so this
    function - which runs inside Fill and Replace - may not touch it. A None
    second argument is what validate_vol_math already treats as "no progress".
    """
    safe_total, _ = validate_vol_math(manga.vol_total, None)
    if manga.vol_total != safe_total:
        manga.vol_total = safe_total
        return True
    return False


def apply_validate_ch_math(manga: Manga) -> bool:
    """Clamps ch_total. See apply_validate_vol_math for why ch_fin is gone."""
    safe_total, _ = validate_ch_math(manga.ch_total, None)
    if manga.ch_total != safe_total:
        manga.ch_total = safe_total
        return True
    return False


def has_missing_values_anime(anime: Anime) -> bool:
    """
    Evaluates an anime entry against the ANIME_FIELDS_TO_FILL list.
    Returns True if any required fields are missing, False if fully populated.

    Business Rules:
    1. If 'Not Yet Aired', ignores missing mal_rating and mal_rank.
    2. Detects missing 'ep_previous' ONLY if it meets specific Execution Conditions.
    """
    missing_fields = []

    for field in ANIME_FIELDS_TO_FILL:
        if _unfilled(anime, field):
            missing_fields.append(field)

    # The TW release date is MAL's JP date, except on an anime typed Movie,
    # which MAL never writes it for (anime_release_date_tw).
    if anime.airing_type != "Movie" and _unfilled(anime, "release_date_tw"):
        missing_fields.append("release_date_tw")

    # Exception Rule: "Not Yet Aired" entries don't have ratings/ranks yet
    if anime.airing_status == "Not Yet Aired":
        missing_fields = [
            f for f in missing_fields if f not in ("mal_rating", "mal_rank")
        ]

    # Clean out ep_previous if it was caught by the general loop
    if "ep_previous" in missing_fields:
        missing_fields.remove("ep_previous")

    # Custom Execution Condition for ep_previous
    if _absent(anime, "ep_previous"):
        is_tv_or_ona = anime.airing_type in ["TV", "ONA"]
        no_ep_special = anime.ep_special is None
        has_season = bool(anime.season_part and str(anime.season_part).strip())

        if is_tv_or_ona and no_ep_special and has_season:
            missing_fields.append("ep_previous")

    return len(missing_fields) > 0


def has_missing_values_hentai(hentai) -> bool:
    """True if any of the columns Tenrai fills is blank."""
    return any(
        _unfilled(hentai, field)
        for field in HENTAI_FIELDS_TO_FILL
    )


def has_missing_values_h_comic(h_comic) -> bool:
    """
    True if any column Tenrai fills on an h-comic is blank. Manga's special
    case, on KR alone: ch_total is required only once the serialization is
    完結. A JP entry counts pages, which MAL does not report.
    """
    for field in H_COMIC_FIELDS_TO_FILL:
        if _unfilled(h_comic, field):
            return True
    return (
        h_comic.region == H_COMIC_REGION_KR
        and h_comic.serialization_status == "完結"
        and _absent(h_comic, "ch_total")
    )


def has_missing_values_anime_movie(anime_movie: AnimeMovies) -> bool:
    """
    Returns True if any required field is blank.
    Skips mal_rating and mal_rank for 'Not Released' entries.
    """
    missing = []
    for field in ANIME_MOVIE_FIELDS_TO_FILL:
        if _unfilled(anime_movie, field):
            missing.append(field)

    if anime_movie.release_status == "Not Released":
        missing = [f for f in missing if f not in ("mal_rating", "mal_rank")]

    return len(missing) > 0


def _link_missing(db, media_type, entry, link_fields) -> bool:
    """True if any (kind, key) link pair has no rows for this entry and is
    not marked Does not exist."""
    from app.services.domain.credits import credit_names, tag_values

    marks = _marked(entry)
    for kind, key in link_fields:
        if mark_key(media_type, kind, key) in marks:
            continue
        values = (
            credit_names(db, entry.system_id, key)
            if kind == "credit"
            else tag_values(db, entry.system_id, key)
        )
        if not values:
            return True
    return False


def has_missing_values_movie(db, movie) -> bool:
    """Returns True if any required Movies column or link (director) is missing."""
    for field in MOVIE_FIELDS_TO_FILL:
        if _unfilled(movie, field):
            return True
    return _link_missing(db, "movie", movie, MOVIE_LINK_FIELDS_TO_FILL)


def has_missing_values_tv_show(tv_show: TVShows) -> bool:
    """
    Returns True if any required TVShows field is missing: TV_SHOW_FIELDS_TO_FILL
    for an entry on TV (or with no airing type), SPECIAL_FIELDS_TO_FILL for a
    Special, which the autofill routes by TMDB's Find.
    """
    fields = (
        TV_SHOW_FIELDS_TO_FILL
        if tv_show.airing_type in (None, "TV")
        else SPECIAL_FIELDS_TO_FILL
    )
    for field in fields:
        if _unfilled(tv_show, field):
            return True
    return False


def has_missing_values_cartoon(cartoon: Cartoon) -> bool:
    """
    Returns True if any required Cartoon field is missing: the Movie list,
    the TV list, or - for a Special and any other airing type, routed by
    TMDB's Find - SPECIAL_FIELDS_TO_FILL.
    """
    fields = {
        "Movie": CARTOON_MOVIE_FIELDS_TO_FILL,
        "TV": CARTOON_TV_FIELDS_TO_FILL,
    }.get(cartoon.airing_type, SPECIAL_FIELDS_TO_FILL)
    for field in fields:
        if _unfilled(cartoon, field):
            return True
    return False


# A serialization that has not started has no MAL score or rank yet, as an
# anime that has not aired has none.
UNRELEASED_SERIALIZATION = "未出"


def _missing_serialized(entry, fields, vol_column: str) -> bool:
    """
    Manga's and book's shared rule: any fill field blank, except the MAL
    rating and rank on an unreleased (未出) entry; and on a finished (完結)
    one, either total - volumes or chapters - blank.
    """
    skip = (
        ("mal_rating", "mal_rank")
        if entry.serialization_status == UNRELEASED_SERIALIZATION
        else ()
    )
    for field in fields:
        if field in skip:
            continue
        if _unfilled(entry, field):
            return True

    if entry.serialization_status == "完結":
        if _absent(entry, vol_column) or _absent(entry, "ch_total"):
            return True

    return False


def has_missing_values_manga(manga: Manga) -> bool:
    """
    Returns True if any required fill field is blank (_missing_serialized):
    vol_total and ch_total are required only once the serialization is 完結,
    and the MAL rating and rank not while it is 未出.
    """
    return _missing_serialized(manga, MANGA_FIELDS_TO_FILL, "vol_total")


def has_missing_values_book(book: Book) -> bool:
    """
    Returns True if any required fill field is blank (_missing_serialized):
    vol_total_original and ch_total are required only once the serialization
    is 完結, and the MAL rating and rank not while it is 未出.
    Gate: if mal_link is null, returns False (skip entirely — no MAL data source available).
    """
    if book.mal_link is None:
        return False
    return _missing_serialized(book, BOOK_FIELDS_TO_FILL, "vol_total_original")


# The AniList values Fill asks for, on anime, anime movie, manga and book.
ANILIST_FIELDS_TO_FILL = ("anilist_rating", "anilist_rank", "anilist_popularity_rank")


def _is_unreleased(entry) -> bool:
    """Not Yet Aired (anime), Not Released (anime movie) or 未出 (manga,
    book): an entry with no score or rank anywhere yet."""
    return (
        getattr(entry, "airing_status", None) == "Not Yet Aired"
        or getattr(entry, "release_status", None) == "Not Released"
        or getattr(entry, "serialization_status", None) == UNRELEASED_SERIALIZATION
    )


def has_missing_values_anilist(db, entry) -> bool:
    """
    True when something AniList supplies is blank: the rating, the two
    ranks, or the AniList reference link. An unreleased entry is exempt
    from all four, as from the MAL rating and rank: a title not out yet
    often has no AniList record, and would be picked by every Fill.

    Paired by the four specs' fill_eligible with the entry's own column
    check and a mal_id, which is what AniList keys on.
    """
    if _is_unreleased(entry):
        return False
    for field in ANILIST_FIELDS_TO_FILL:
        if _absent(entry, field):
            return True
    if "reference_sources" in _marked(entry):
        return False

    from app.services.domain.sources import find_main_source
    from app.utils.source_fields import ANILIST_VALUE

    return find_main_source(db, entry.system_id, "reference", ANILIST_VALUE) is None


def has_missing_values_book_openlibrary(db, book: Book) -> bool:
    """
    Returns True if anything Open Library can supply is still blank: the
    release dates (JP and TW), the cover, or the author credit.

    Narrower than has_missing_values_book on purpose — see
    BOOK_OPENLIBRARY_FIELDS_TO_FILL. There is no mal_link gate here: the
    caller decides which source an entry belongs to. A date is missing only
    when blank: Open Library gives a year, never a day.
    """
    for field in BOOK_OPENLIBRARY_FIELDS_TO_FILL:
        if _blank(book, field):
            return True

    return _link_missing(db, "book", book, BOOK_OPENLIBRARY_LINK_FIELDS_TO_FILL)


def has_missing_values_comic(db, comic: Comic) -> bool:
    """
    Returns True if any Comic Vine-fillable column or link is blank.
    Columns come from COMIC_FIELDS_TO_FILL; writer/artist and publisher
    credits from COMIC_LINK_FIELDS_TO_FILL. Imprint, continuity, era, events
    and end_date are manual classifications Comic Vine does not model and are
    never required. The release date is missing only when blank: Comic Vine
    gives a start year, never a day.
    """
    for field in COMIC_FIELDS_TO_FILL:
        if _blank(comic, field):
            return True
    return _link_missing(db, "comic", comic, COMIC_LINK_FIELDS_TO_FILL)


def has_missing_values_game(game) -> bool:
    """
    Returns True if any IGDB-fillable Game column is blank.

    Columns only, and no `db` argument: the genre/theme/mode tags are excluded
    on purpose. IGDB English only lands as a tag when `system_option_alias`
    already knows the term, so a game whose genre has no alias yet would stay
    permanently "needs filling" and be re-requested on every single run.
    """
    for field in GAME_FIELDS_TO_FILL:
        if _unfilled(game, field):
            return True
    return False


def has_missing_values_game_steam(entry) -> bool:
    """
    True when Steam has an appid to work with and has written nothing to this
    entry yet.

    Deliberately not folded into GAME_FIELDS_TO_FILL. A free game has no
    price, an obscure one no Metacritic score, and many have no achievements,
    so testing those columns individually would leave such entries eligible
    for ever. Testing whether Steam has landed *anything* bounds that to the
    genuinely empty case; refreshing what is already there is Replace's job.

    Shared with h-game, which has no Metacritic column: a column the model
    lacks counts as empty.
    """
    return (
        entry.steam_appid is not None
        and _absent(entry, "metacritic_score")
        and _absent(entry, "price_original_us")
        and _absent(entry, "achievements_total")
    )


def needs_igdb_id_lookup(entry) -> bool:
    """
    True when a game or h-game has an IGDB link carrying a slug and no
    igdb_id: Fill selects it so autofill_igdb_id_from_link can look the id
    up. Its own gate rather than a clause of has_missing_values_game, which
    reads the columns IGDB fills and so needs the id first.
    """
    from app.utils.igdb_utils import igdb_slug

    return entry.igdb_id is None and igdb_slug(entry.igdb_link) is not None


def has_missing_values_hltb(db, entry) -> bool:
    """
    True when Fill should search HowLongToBeat for a game or h-game: its
    HowLongToBeat reference row or any of the three times is empty, it has
    a Latin name to search by, and no search has missed for it
    (hltb_missed_at). The same conditions autofill_hltb_source checks with
    overwrite=False, so an entry this admits is one the search is asked for.
    A zero HowLongToBeat time is never written, so a game HowLongToBeat
    holds no completionist time for stays admitted and is searched on every
    Fill.
    """
    from app.services.domain.autofill import HLTB_TIME_COLUMNS, hltb_search_names
    from app.services.domain.sources import find_main_source
    from app.utils.source_fields import HOWLONGTOBEAT_VALUE

    if entry.hltb_missed_at is not None:
        return False
    latin, _ = hltb_search_names(entry)
    if not latin:
        return False
    if any(_absent(entry, c) for c in HLTB_TIME_COLUMNS):
        return True
    if "reference_sources" in _marked(entry):
        return False
    return find_main_source(db, entry.system_id, "reference", HOWLONGTOBEAT_VALUE) is None


def has_missing_values_h_game_dlsite(db, entry) -> bool:
    """
    True when an h-game's DLsite link carries a product id and something
    DLsite supplies is still blank: the release date, the cover, or the
    studio credit.

    Its own gate rather than a clause of has_missing_values_game, so an entry
    with only a DLsite link - no igdb_id, no appid - is picked up by Fill.
    """
    from app.utils.dlsite_utils import dlsite_product_id_for

    if not dlsite_product_id_for(entry):
        return False
    for field in H_GAME_DLSITE_FIELDS_TO_FILL:
        if _unfilled(entry, field):
            return True
    return _link_missing(db, "h-game", entry, H_GAME_DLSITE_LINK_FIELDS_TO_FILL)


def apply_check_baha(
    db: Session, entry: Union[Anime, AnimeMovies], media_type: str
) -> None:
    """
    A Bahamut link means the entry is available on Bahamut.

    The rule is unchanged; only its storage moved. The verdict used to be the
    `source_baha` tristate beside a `baha_link` column, and is now `available`
    on the entry's Bahamut `main` access row, which carries the url itself. An
    existing verdict is never overwritten - someone said it deliberately.
    """
    from app.services.domain.sources import find_main_source
    from app.utils.source_fields import BAHAMUT_VALUE

    row = find_main_source(db, entry.system_id, "access", BAHAMUT_VALUE)
    if row is not None and row.url and row.available is None:
        row.available = True


def find_duplicate_entities(db: Session) -> list[dict]:
    """
    Entities whose names collapse to one normalization key.

    The backfill created these deliberately rather than guessing that two
    spellings meant one person. Deleting one would cascade its credits away, so
    the fix is POST /api/person/{id}/merge - this check is what makes the pairs
    findable in the first place.

    Groups on EVERY field _find_by_name (app/services/domain/credits.py)
    would check for that model - all four of name_en/name_cn/name_jp/name_alt,
    for a person as for a studio - not on one field alone:
    resolve_person/resolve_studio look a new credit up by whichever of those
    fields matches, so two rows that collide on any one of them are
    just as ambiguous to future credit resolution as two that collide on the
    "primary" field. name_alt is a comma-separated list, so two rows sharing
    one of its fragments collide just as they would for _find_by_name.
    Union-find gives the transitive closure across all of a
    model's fields (A's name_en == B's name_jp, B's name_jp == C's name_alt,
    etc. all collapse into one cluster). A person and a studio sharing a name
    are never grouped together - each table is scanned independently.

    Each result's "key" is a representative label (the first member's
    normalized display_name), not a normalization key every member is
    guaranteed to share - a cluster formed through transitivity can have no single key common to all
    of its rows.
    """
    from app.utils.clustering import cluster
    from app.utils.name_normalize import names_of, normalize_name

    def keys(row) -> set[str]:
        fields = getattr(row, "_name_fields", None) or ["name_en"]
        return {normalize_name(name) for name in names_of(row, fields)}

    def label(row) -> str:
        return row.display_name

    found: list[dict] = []
    for kind, model in (
        ("person", Person),
        ("studio", Studio),
        ("publisher", Publisher),
    ):
        rows = db.query(model).all()
        for members in cluster(rows, match=lambda a, b: bool(keys(a) & keys(b))):
            found.append(
                {
                    "kind": kind,
                    "key": normalize_name(label(members[0])),
                    "ids": [str(r.system_id) for r in members],
                    "names": [label(r) for r in members],
                }
            )

    return found


def has_missing_values_studio(studio: Studio) -> bool:
    """
    Returns True if any Tenrai-fillable Studio column is blank.

    The Fill pipeline pairs this with a mal_id check: a studio with no MAL id
    has no source to fill from, however empty it is.
    """
    for field in STUDIO_FIELDS_TO_FILL:
        val = getattr(studio, field, None)
        if val is None or str(val).strip() == "":
            return True
    return False


# The columns an IGDB company record fills, per company table.
COMPANY_IGDB_FIELDS_TO_FILL = {
    "studio": ("igdb_link", "logo_file", "founded_date", "website_url", "countries"),
    "publisher": ("igdb_link", "logo_file", "founded_date", "website_url", "country"),
}


def has_missing_values_company_igdb(company, owner_type: str) -> bool:
    """
    True when a studio's or publisher's IGDB-fillable column is blank (a
    studio's countries: an empty list). Paired by Fill with an IGDB id, or
    a link whose slug can be looked up (needs_company_igdb_id_lookup).
    """
    return any(
        not getattr(company, field, None)
        or (isinstance(getattr(company, field), str) and not getattr(company, field).strip())
        for field in COMPANY_IGDB_FIELDS_TO_FILL[owner_type]
    )


def needs_company_igdb_id_lookup(company) -> bool:
    """True when a studio or publisher has an IGDB page link (a slug) and no
    igdb_id: Fill and Autofill look the id up from it first."""
    from app.utils.igdb_utils import igdb_company_slug

    return company.igdb_id is None and igdb_company_slug(company.igdb_link) is not None


def has_igdb_source(company) -> bool:
    """Whether IGDB can be asked about a studio or publisher: an id, or a
    page link whose slug gives one."""
    return company.igdb_id is not None or needs_company_igdb_id_lookup(company)


def has_unlinked_igdb_companies(db, entry) -> bool:
    """
    True when a Game or H-Game with an IGDB id credits a studio or publisher
    that has no igdb_id: the IGDB fill would give it one, so Fill picks the
    media entry.
    """
    if entry.igdb_id is None:
        return False
    from app.models import MediaCredit, Publisher, Studio

    for column, model in (
        (MediaCredit.studio_id, Studio),
        (MediaCredit.publisher_id, Publisher),
    ):
        found = (
            db.query(model.system_id)
            .join(MediaCredit, column == model.system_id)
            .filter(MediaCredit.media_id == entry.system_id, model.igdb_id.is_(None))
            .first()
        )
        if found is not None:
            return True
    return False


def has_missing_values_character(character: Character) -> bool:
    """
    Returns True if any Tenrai-fillable Character column is blank.

    The Character Fill pairs this with a mal_id check: a character with no
    MAL id has no source to fill from, however empty it is.
    """
    for field in CHARACTER_FIELDS_TO_FILL:
        val = getattr(character, field, None)
        if val is None or str(val).strip() == "":
            return True
    return False


def has_missing_values_person(person: Person) -> bool:
    """
    Returns True if any Tenrai-fillable Person column is blank.

    The Person (MAL) Fill pairs this with a mal_id check: a person with no
    MAL id has no source to fill from, however empty it is.
    """
    for field in PERSON_FIELDS_TO_FILL:
        val = getattr(person, field, None)
        if val is None or str(val).strip() == "":
            return True
    return False


def has_missing_values_person_tmdb(person: Person) -> bool:
    """
    Returns True if any TMDB-fillable Person column is blank.

    The Person (TMDB) Fill pairs this with an imdb_id check, as the MAL one
    pairs has_missing_values_person with mal_id.
    """
    for field in PERSON_TMDB_FIELDS_TO_FILL:
        val = getattr(person, field, None)
        if val is None or str(val).strip() == "":
            return True
    return False
