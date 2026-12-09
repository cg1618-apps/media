"""
Duplicate detection across all tables (R2's duplicate key), and the looser
name check the Add and Modify pages warn with.

Every finder is the same rule with different parameters: rows that agree
exactly on a grouping key (same franchise, same season...) and share at least
one name (case-insensitive, via `get_all_names`) are duplicates, transitively.
A blank franchise or series is a value like any other in the key, so two
records with no franchise are compared with each other and never with one
that has a franchise. `app.utils.clustering.cluster` does the grouping; each
finder below only says which rows, which key, and which columns to report.

Every cluster row carries the record's `system_id`, so a cluster names the
records a merge would take.
"""

import logging
from typing import Callable, Optional

from sqlalchemy.orm import Session

from app.models import (
    Anime,
    AnimeMovies,
    Book,
    Cartoon,
    Character,
    CharacterCasting,
    Collection,
    Comic,
    Franchise,
    Game,
    HComic,
    Hentai,
    HGame,
    Manga,
    Media,
    Movies,
    Series,
    SystemOption,
    TVShows,
)
from app.services.domain.checking import find_duplicate_entities
from app.services.rbac.enforcement import (
    apply_collection_visibility,
    apply_entry_visibility,
    apply_franchise_visibility,
    apply_series_visibility,
)
from app.services.rbac.gated_types import hidden_franchise_types, unseeable_gated_types
from app.utils.clustering import cluster
from app.utils.name_normalize import loose_name_key, names_of

logger = logging.getLogger(__name__)


def _ref(value) -> Optional[str]:
    return str(value) if value else None


def _season(value) -> Optional[str]:
    return (value or "").strip().lower() or None


def _share_a_name(a, b) -> bool:
    return bool(a.get_all_names() & b.get_all_names())


def _report(clusters: list[list], fields: tuple[str, ...]) -> list[list[dict]]:
    """Serialize clusters: system_id/franchise_id/series_id as str-or-None,
    every other column as stored."""
    def row(entry) -> dict:
        out = {"system_id": str(entry.system_id)}
        for name in fields:
            value = getattr(entry, name)
            out[name] = _ref(value) if name in ("franchise_id", "series_id") else value
        return out

    return [[row(entry) for entry in members] for members in clusters]


def _find(
    rows: list,
    key: Callable,
    fields: tuple[str, ...],
    match: Callable = _share_a_name,
) -> list[list[dict]]:
    return _report(cluster(rows, match=match, key=key), fields)


def _franchises_match(a: tuple, b: tuple) -> bool:
    """A shared name, and a type in common - or either franchise untyped,
    which is compared by name against every franchise."""
    (a_types, a_names, _), (b_types, b_names, _) = a, b
    if not a_names & b_names:
        return False
    return not a_types or not b_types or bool(a_types & b_types)


def find_duplicate_franchises(
    db: Session, hidden_types: frozenset[str] = frozenset()
) -> list[list[dict]]:
    """A shared name + a franchise_type in common. A comma-separated type list
    counts each of its types; an untyped franchise is compared by name against
    every franchise, so it can join two typed franchises of different types
    into one group. A type in `hidden_types` (a gated franchise type the
    session cannot see) counts for nothing, and a franchise whose every type
    is hidden is left out."""
    rows = []
    for f in db.query(Franchise).all():
        raw = (f.franchise_type or "").strip()
        tokens = {t.strip() for t in raw.split(",") if t.strip()}
        visible = tokens - set(hidden_types)
        if tokens and not visible:
            continue
        rows.append((frozenset(visible), f.get_all_names(), f))

    clusters = cluster(rows, match=_franchises_match)
    return _report([[f for _, _, f in members] for members in clusters], (
        "franchise_type", "franchise_name_en", "franchise_name_cn",
        "franchise_name_roman", "franchise_name_jp", "franchise_name_alt",
    ))


def find_duplicate_series(db: Session) -> list[list[dict]]:
    """Same franchise (or none) + a shared name."""
    return _find(
        db.query(Series).all(),
        key=lambda s: _ref(s.franchise_id),
        fields=("franchise_id", "series_name_en", "series_name_cn", "series_name_alt"),
    )


def find_duplicate_collections(db: Session) -> list[list[dict]]:
    """A shared name; nothing else is compared."""
    return _find(
        db.query(Collection).all(),
        key=None,
        fields=("collection_name_en", "collection_name_cn", "collection_name_alt"),
    )


def _character_franchises(db: Session, hidden: frozenset[str]) -> dict:
    """{character_id: the franchises of the entries it is cast in}, leaving
    out the casts in a media type the session cannot see."""
    query = (
        db.query(CharacterCasting.character_id, Media.franchise_id)
        .join(Media, Media.system_id == CharacterCasting.entry_id)
        .filter(Media.franchise_id.isnot(None))
    )
    if hidden:
        query = query.filter(CharacterCasting.media_type.notin_(sorted(hidden)))
    franchises: dict = {}
    for character_id, franchise_id in query.all():
        franchises.setdefault(character_id, set()).add(franchise_id)
    return franchises


def find_duplicate_characters(
    db: Session, hidden: frozenset[str] = frozenset()
) -> list[list[dict]]:
    """A shared name + a franchise in common through the entries each is cast
    in. A character cast nowhere has no franchise, so it is never flagged."""
    franchises = _character_franchises(db, hidden)
    rows = [c for c in db.query(Character).all() if franchises.get(c.system_id)]
    return _find(
        rows,
        key=None,
        fields=("name_en", "name_cn", "name_jp", "name_alt"),
        match=lambda a, b: bool(franchises[a.system_id] & franchises[b.system_id])
        and _share_a_name(a, b),
    )


def _anime_duplicate_key(a: Anime) -> tuple:
    return (_ref(a.franchise_id), _ref(a.series_id), a.airing_type,
            _season(a.season_part), a.is_main, a.original_or_remake, a.ep_special)


def find_duplicate_anime(db: Session) -> list[list[dict]]:
    """Same franchise, series, airing type, season, main flag, original or
    remake, special flag + a shared name. A remake usually shares its
    original's name exactly, so the two never collide."""
    return _find(
        db.query(Anime).all(),
        key=_anime_duplicate_key,
        fields=("franchise_id", "series_id", "airing_type", "season_part", "is_main",
                "original_or_remake", "ep_special",
                "anime_name_en", "anime_name_cn", "anime_name_roman", "anime_name_jp", "anime_name_alt"),
    )


def find_duplicate_anime_movie(db: Session) -> list[list[dict]]:
    """Same franchise, release type + a shared name. An anime movie has no
    series."""
    return _find(
        db.query(AnimeMovies).all(),
        key=lambda m: (_ref(m.franchise_id), m.release_type),
        fields=("franchise_id", "release_type", "anime_movie_name_en", "anime_movie_name_cn",
                "anime_movie_name_roman", "anime_movie_name_jp", "anime_movie_name_alt"),
    )


def find_duplicate_movie(db: Session) -> list[list[dict]]:
    """Same franchise, series, main flag, movie type + a shared name."""
    return _find(
        db.query(Movies).all(),
        key=lambda m: (_ref(m.franchise_id), _ref(m.series_id), m.is_main, m.movie_type),
        fields=("franchise_id", "series_id", "is_main", "movie_type",
                "movie_name_en", "movie_name_cn", "movie_name_alt"),
    )


def find_duplicate_tv_show(db: Session) -> list[list[dict]]:
    """Same franchise, series, season, main flag, airing type, region + a
    shared name."""
    return _find(
        db.query(TVShows).all(),
        key=lambda t: (_ref(t.franchise_id), _ref(t.series_id), _season(t.season_part),
                       t.is_main, t.airing_type, t.region),
        fields=("franchise_id", "series_id", "season_part", "is_main", "airing_type", "region",
                "tv_name_en", "tv_name_cn", "tv_name_alt"),
    )


def find_duplicate_cartoon(db: Session) -> list[list[dict]]:
    """Same franchise, series, season, main flag, airing type + a shared name."""
    return _find(
        db.query(Cartoon).all(),
        key=lambda c: (_ref(c.franchise_id), _ref(c.series_id), _season(c.season_part),
                       c.is_main, c.airing_type),
        fields=("franchise_id", "series_id", "season_part", "is_main", "airing_type",
                "cartoon_name_en", "cartoon_name_cn", "cartoon_name_alt"),
    )


def find_duplicate_manga(db: Session) -> list[list[dict]]:
    """Same franchise, series, main flag, region + a shared name."""
    return _find(
        db.query(Manga).all(),
        key=lambda m: (_ref(m.franchise_id), _ref(m.series_id), m.is_main, m.region),
        fields=("franchise_id", "series_id", "is_main", "region", "manga_name_cn", "manga_name_en",
                "manga_name_roman", "manga_name_jp", "manga_name_alt"),
    )


def find_duplicate_book(db: Session) -> list[list[dict]]:
    """Same franchise, series, main flag, region, type, version + a shared
    name."""
    return _find(
        db.query(Book).all(),
        key=lambda n: (_ref(n.franchise_id), _ref(n.series_id), n.is_main,
                       n.region, n.type, n.version),
        fields=("franchise_id", "series_id", "is_main", "region", "type", "version",
                "book_name_cn", "book_name_en",
                "book_name_roman", "book_name_jp", "book_name_alt"),
    )


def _same_run(a: Comic, b: Comic) -> bool:
    # A shared Comic Vine volume is conclusive whatever the titles say: Marvel
    # volume titles collide constantly ("Avengers" names dozens of runs), so a
    # shared name is weak evidence while a shared comicvine_id is not. Two
    # unfilled rows share a NULL id, and that is absence of evidence.
    same_volume = a.comicvine_id is not None and a.comicvine_id == b.comicvine_id
    return same_volume or _share_a_name(a, b)


def find_duplicate_comic(db: Session) -> list[list[dict]]:
    """Same franchise and series + (a shared name OR the same Comic Vine volume)."""
    return _find(
        db.query(Comic).all(),
        key=lambda c: (_ref(c.franchise_id), _ref(c.series_id)),
        fields=("franchise_id", "series_id", "comicvine_id",
                "comic_name_en", "comic_name_cn", "comic_name_alt"),
        match=_same_run,
    )


def find_duplicate_game(db: Session) -> list[list[dict]]:
    """Same franchise, series, game type, is_main + a shared name.

    game_type is part of the key because a DLC or expansion shares its base
    game's franchise and usually its name stem ("Elden Ring" / "Elden Ring:
    Shadow of the Erdtree"), and the two are separate entries by design.
    is_main is in it for the same reason: a remake or remaster usually shares
    its original's name exactly.
    """
    return _find(
        db.query(Game).all(),
        key=lambda g: (_ref(g.franchise_id), _ref(g.series_id), g.game_type, g.is_main),
        fields=("franchise_id", "series_id", "game_type", "is_main", "game_name_en",
                "game_name_cn", "game_name_roman", "game_name_jp", "game_name_alt"),
    )


def find_duplicate_h_comic(db: Session) -> list[list[dict]]:
    """Same franchise, series, region, series number + a shared name.

    region is in the key because a JP work and its KR namesake are different
    works; series_number because a numbered run shares its series' name.
    """
    return _find(
        db.query(HComic).all(),
        key=lambda h: (_ref(h.franchise_id), _ref(h.series_id), h.region, h.series_number),
        fields=("franchise_id", "series_id", "region", "series_number",
                "h_comic_name_cn", "h_comic_name_en", "h_comic_name_alt",
                "h_comic_name_jp", "h_comic_name_kr"),
    )


def find_duplicate_hentai(db: Session) -> list[list[dict]]:
    """Same franchise, series, series number + a shared name.

    series_number is in the key because the numbered entries of a series
    share its name.
    """
    return _find(
        db.query(Hentai).all(),
        key=lambda h: (_ref(h.franchise_id), _ref(h.series_id), h.series_number),
        fields=("franchise_id", "series_id", "series_number",
                "hentai_name_cn", "hentai_name_en", "hentai_name_roman",
                "hentai_name_jp", "hentai_name_alt"),
    )


def find_duplicate_h_game(db: Session) -> list[list[dict]]:
    """Game's rule - same franchise, series, game type, is_main + a shared
    name - with the series number in the key too, because a numbered run
    shares its series' name."""
    return _find(
        db.query(HGame).all(),
        key=lambda h: (
            _ref(h.franchise_id), _ref(h.series_id), h.game_type, h.is_main,
            h.series_number,
        ),
        fields=("franchise_id", "series_id", "game_type", "is_main", "series_number",
                "h_game_name_cn", "h_game_name_en", "h_game_name_roman",
                "h_game_name_jp", "h_game_name_alt"),
    )


def find_duplicate_system_options(db: Session) -> list[list[dict]]:
    """Same category and value, case-insensitively ("Netflix" vs "netflix").
    uq_system_option_value_normalised refuses such a pair on every write, so
    this lists one only where Python's strip() reaches whitespace btrim()
    keeps (a tab, a full-width space)."""
    groups = cluster(
        db.query(SystemOption).all(),
        key=lambda o: ((o.category or "").strip().lower(), (o.value or "").strip().lower()),
        match=lambda a, b: True,
    )
    return [
        [{"id": str(o.system_id), "category": o.category, "option_value": o.value} for o in members]
        for members in groups
    ]


# The report keys of the gated media types' finders, by owner type.
_GATED_REPORT_KEYS = {"h-comic": "h_comic", "hentai": "hentai", "h-game": "h_game"}


def find_all_duplicates(db: Session, viewer: Optional[object] = None) -> dict:
    """
    Runs all duplicate checks and returns a combined report.

    A gated type `viewer` cannot see is left out whole - its key is absent,
    not empty - and so are the franchise types stamped only for it and its
    casts, which the character check would otherwise read. A None viewer
    (not a request) sees everything.
    """
    hidden = unseeable_gated_types(db, viewer)
    report = {
        "franchise": find_duplicate_franchises(db, hidden_franchise_types(hidden)),
        "series": find_duplicate_series(db),
        "collection": find_duplicate_collections(db),
        "character": find_duplicate_characters(db, hidden),
        "anime": find_duplicate_anime(db),
        "anime_movie": find_duplicate_anime_movie(db),
        "cartoon": find_duplicate_cartoon(db),
        "movie": find_duplicate_movie(db),
        "tv_show": find_duplicate_tv_show(db),
        "manga": find_duplicate_manga(db),
        "book": find_duplicate_book(db),
        "comic": find_duplicate_comic(db),
        "game": find_duplicate_game(db),
        "h_comic": find_duplicate_h_comic(db),
        "hentai": find_duplicate_hentai(db),
        "h_game": find_duplicate_h_game(db),
        "system_options": find_duplicate_system_options(db),
        "entities": find_duplicate_entities(db),
    }
    for media_type in hidden:
        report.pop(_GATED_REPORT_KEYS.get(media_type, ""), None)
    return report


# ---------------------------------------------------------------------------
# The duplicate warning on Add and Modify
# ---------------------------------------------------------------------------


def find_name_matches(
    db: Session,
    model,
    owner_type: str,
    names: dict,
    viewer,
    exclude_id: Optional[str] = None,
) -> list[dict]:
    """
    The media entries of `model`'s type sharing a name with `names`.

    `names` is a form's name columns ({column: value}); every one of the
    type's name columns counts, each piece of an Alt list on its own, on both
    sides. Two names match when they are equal ignoring case, width, spaces
    and punctuation (loose_name_key). Nothing else is compared - franchise,
    season and the rest of the duplicate key stay with Find Duplicates.
    `exclude_id` (the system_id of the media entry being modified) is left
    out. Only the media entries `viewer` may see are compared, so a gated
    type answers nothing to a session that cannot see it.
    """
    wanted = {loose_name_key(name) for name in names_of(names, model._name_fields)}
    wanted.discard("")
    if not wanted:
        return []

    query = apply_entry_visibility(db.query(model), model, owner_type, db, viewer)
    excluded = str(exclude_id or "")
    matches = [
        row
        for row in query.all()
        if str(row.system_id) != excluded
        and wanted & {loose_name_key(n) for n in names_of(row, model._name_fields)}
    ]
    franchise_ids = {row.franchise_id for row in matches if row.franchise_id}
    franchises = (
        {
            f.system_id: f.display_name
            for f in db.query(Franchise).filter(Franchise.system_id.in_(franchise_ids))
        }
        if franchise_ids
        else {}
    )
    return [
        {
            "system_id": str(row.system_id),
            "public_id": row.public_id,
            "name": row.display_name,
            "franchise": franchises.get(row.franchise_id),
            "season": getattr(row, "season_part", None),
        }
        for row in sorted(matches, key=lambda r: r.display_name.casefold())
    ]


# A collection's, franchise's or series' model and the query filter that
# keeps only what the viewer may see, for the group duplicate warning.
_GROUP_TIERS = {
    "collection": (Collection, apply_collection_visibility),
    "franchise": (Franchise, apply_franchise_visibility),
    "series": (Series, apply_series_visibility),
}


def find_group_name_matches(
    db: Session,
    tier: str,
    names: dict,
    viewer,
    exclude_id: Optional[str] = None,
) -> list[dict]:
    """
    The collection, franchise or series duplicate warning (P1): the groups of
    `tier` sharing a name with `names`, as find_name_matches answers for a
    media entry - every name column, each Alt piece on its own, ignoring
    case, width, spaces and punctuation; nothing else compared; `exclude_id`
    (the group being modified) left out; only the groups `viewer` may see.
    A series names its franchise.
    """
    model, apply_visibility = _GROUP_TIERS[tier]
    wanted = {loose_name_key(name) for name in names_of(names, model._name_fields)}
    wanted.discard("")
    if not wanted:
        return []
    excluded = str(exclude_id or "")
    matches = [
        row
        for row in apply_visibility(db.query(model), db, viewer).all()
        if str(row.system_id) != excluded
        and wanted & {loose_name_key(n) for n in names_of(row, model._name_fields)}
    ]
    franchise_ids = {getattr(row, "franchise_id", None) for row in matches} - {None}
    franchises = (
        {
            f.system_id: f.display_name
            for f in db.query(Franchise).filter(Franchise.system_id.in_(franchise_ids))
        }
        if franchise_ids
        else {}
    )
    return [
        {
            "system_id": str(row.system_id),
            "public_id": row.public_id,
            "name": row.display_name,
            "franchise": franchises.get(getattr(row, "franchise_id", None)),
            "season": None,
            "franchise_id": getattr(row, "franchise_id", None),
            "franchise_type": getattr(row, "franchise_type", None),
        }
        for row in sorted(matches, key=lambda r: r.display_name.casefold())
    ]
