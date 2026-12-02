"""
Parent-hierarchy resolution: turn whatever a form or a sheet row carries in
its franchise_id / series_id cells into real UUIDs - one rule for every media
type, on Add, Modify and Pull.

Franchise
  * a UUID passes through;
  * a non-empty string names the franchise itself and is looked up
    case-insensitively across every franchise name column, where
    franchise_name_alt is a comma-separated list and each of its fragments
    is a name of its own (find_all_by_names);
  * a blank cell falls back to the entry's own titles, looked up the same
    way - the entry's own alt column is split into its names too;
  * nothing found -> a franchise is created, typed for the media
    (see FRANCHISE_TYPE_FOR), carrying whatever names were available.
  * two or more found: a write route refuses it (HierarchyError, 422 - the
    form picks one from the list); a Pull (which passes a PullLinks) takes
    none, leaves the link empty and reports the name.

Families
  * FRANCHISE_FAMILY_FOR_TYPE (app/utils/constants.py) sorts franchise types
    into families; an unlisted type is mainstream. Name matching runs only
    within the entry's own family, and a franchise named by id is checked by
    check_entry_franchise_family - both directions, so an h-comic never lands
    in a mainstream franchise and a mainstream entry never lands under one
    whose label hides it. H-Comic, Hentai and H-Game are one family
    (`restricted`), so a name written for any of the three matches a
    franchise of any of them: an h-game named like an existing H-Comic or
    Hentai franchise attaches to it rather than creating an H-Game one.

Series - always within the entry's franchise, resolved after it
  * a UUID names the series, which must exist and belong to the entry's
    franchise (HierarchyError otherwise: 422 on a write route);
  * a non-empty string is looked up within the entry's franchise only, by
    EN, CN and each fragment of series_name_alt, ignoring case;
  * not found -> a series is created under the franchise, every name field
    filled from the entry's own names the way a new franchise is (the text
    alone when a Pull row carries none); series_name_clash still applies.
    The text itself is not stored unless it is one of those names, so the
    same text matches the new series next time only then;
  * blank -> no series.

A series itself always names its franchise by id (the series routes); there
is no lookup of a franchise by a series' own names.
"""

import logging
import uuid
from typing import Any, Dict, Optional, Tuple

from sqlalchemy import and_, func, or_, true
from sqlalchemy.orm import Session

from app.database import get_taipei_now
from app.models import Franchise, Media, Series
from app.utils.constants import (
    FRANCHISE_FAMILY_FOR_TYPE,
    MAINSTREAM_FAMILY,
    FranchiseType,
)
from app.utils.name_normalize import names_of

logger = logging.getLogger(__name__)

NAME_KEYS = ("en", "cn", "roman", "jp", "alt")
FRANCHISE_NAME_COLUMNS = (
    Franchise.franchise_name_en,
    Franchise.franchise_name_cn,
    Franchise.franchise_name_roman,
    Franchise.franchise_name_jp,
    Franchise.franchise_name_alt,
)
SERIES_NAME_COLUMNS = (Series.series_name_en, Series.series_name_cn, Series.series_name_alt)

# Type stamped on an auto-created franchise, per media type: one type each.
FRANCHISE_TYPE_FOR = {
    "anime": FranchiseType.ANIME,
    "anime-movie": FranchiseType.ANIME_MOVIE,
    "movie": FranchiseType.MOVIE,
    "tv-show": FranchiseType.TV,
    "cartoon": FranchiseType.CARTOON,
    "manga": FranchiseType.MANGA,
    "book": FranchiseType.BOOK,
    "comic": FranchiseType.COMIC,
    "game": FranchiseType.GAME,
    "h-comic": FranchiseType.H_COMIC,
    "hentai": FranchiseType.HENTAI,
    "h-game": FranchiseType.H_GAME,
}


def franchise_type_tokens(value) -> list[str]:
    """A franchise's comma-separated franchise_type, as tokens."""
    raw = value.strip() if isinstance(value, str) else ""
    return [t.strip() for t in raw.split(",") if t.strip()]


# Not a franchise type: the one type anime and manga franchises shared before
# it split into Anime and Manga. A franchise_type restored from a Franchise tab
# that still carries it is split by split_acg_franchise_types.
RETIRED_ACG_TYPE = "ACG"

# The media types whose entries decide which half of ACG a franchise gets.
_ANIME_MEDIA_TYPES = ("anime", "anime-movie")
_MANGA_MEDIA_TYPES = ("manga",)


def acg_replacement(has_anime: bool, has_manga: bool) -> list[str]:
    """
    The franchise types an ACG token becomes: Anime for a franchise holding
    any anime or anime movie, Manga for one holding any manga, both for one
    holding both, and Anime for one holding neither - ACG was what anime and
    series creation stamped.
    """
    out = []
    if has_anime or not has_manga:
        out.append(FranchiseType.ANIME.value)
    if has_manga:
        out.append(FranchiseType.MANGA.value)
    return out


def split_acg_franchise_type(value, has_anime: bool, has_manga: bool):
    """
    One franchise_type value with its ACG token split (acg_replacement).

    Token-wise inside the comma list: the other tokens keep their order and
    the separators their spacing, the replacement takes the ACG token's place,
    and a type the value already names is not listed twice. "Anime Movie" is
    its own type and is left alone. Anything that is not a string passes
    through.
    """
    if not isinstance(value, str):
        return value
    pieces = value.split(",")
    if RETIRED_ACG_TYPE not in (p.strip() for p in pieces):
        return value
    # Two tokens written for one: spaced like the value's own separators.
    sep = "," if len(pieces) > 1 and not any(
        p[:1].isspace() for p in pieces[1:]
    ) else ", "
    present = {p.strip() for p in pieces}
    replacement = [
        t for t in acg_replacement(has_anime, has_manga) if t not in present
    ]
    out: list[str] = []
    replaced = False
    for piece in pieces:
        if piece.strip() != RETIRED_ACG_TYPE:
            out.append(piece)
            continue
        if replaced or not replacement:
            continue
        replaced = True
        lead = piece[: len(piece) - len(piece.lstrip())]
        out.append(lead + sep.join(replacement))
    if out:
        out[0] = out[0].lstrip()
    return ",".join(out)


def split_acg_franchise_types(db: Session) -> Dict[str, int]:
    """
    Retypes every franchise still carrying the retired ACG type, by the
    entries it holds (split_acg_franchise_type). A type_covers choice filed
    under ACG moves to the type of the entry it names - Anime for an anime or
    an anime movie, Manga for a manga, otherwise the first type ACG became -
    and never overwrites a choice already made for that type.

    The same rule as the revision that split the type (a1n2imanga4); this is
    the copy a Pull runs, since a sheet backed up before the split still says
    ACG. It must run after the entries have restored, or every franchise
    comes out Anime. Idempotent. Commits nothing; the caller does. Returns
    franchises_split and how many became anime, manga and both.
    """
    counts = {"franchises_split": 0, "anime": 0, "manga": 0, "both": 0}
    rows = (
        db.query(Franchise)
        .filter(
            or_(
                Franchise.franchise_type.like(f"%{RETIRED_ACG_TYPE}%"),
                Franchise.type_covers.has_key(RETIRED_ACG_TYPE),
            )
        )
        .all()
    )
    rows = [
        f
        for f in rows
        if RETIRED_ACG_TYPE in franchise_type_tokens(f.franchise_type)
        or RETIRED_ACG_TYPE in (f.type_covers or {})
    ]
    if not rows:
        return counts

    held: Dict[Any, set] = {}
    for franchise_id, media_type in (
        db.query(Media.franchise_id, Media.media_type)
        .filter(Media.franchise_id.in_([f.system_id for f in rows]))
        .distinct()
        .all()
    ):
        held.setdefault(franchise_id, set()).add(media_type)

    for franchise in rows:
        types = held.get(franchise.system_id, set())
        has_anime = bool(types.intersection(_ANIME_MEDIA_TYPES))
        has_manga = bool(types.intersection(_MANGA_MEDIA_TYPES))
        if RETIRED_ACG_TYPE in franchise_type_tokens(franchise.franchise_type):
            franchise.franchise_type = split_acg_franchise_type(
                franchise.franchise_type, has_anime, has_manga
            )
            counts["franchises_split"] += 1
            if has_anime and has_manga:
                counts["both"] += 1
            elif has_manga:
                counts["manga"] += 1
            else:
                counts["anime"] += 1
        covers = dict(franchise.type_covers or {})
        if RETIRED_ACG_TYPE in covers:
            chosen = covers.pop(RETIRED_ACG_TYPE)
            target = _cover_type(db, chosen) or acg_replacement(has_anime, has_manga)[0]
            covers.setdefault(target, chosen)
            franchise.type_covers = covers or None
    db.flush()
    logger.info("Split the ACG franchise type: %s", counts)
    return counts


def _cover_type(db: Session, entry_id) -> Optional[str]:
    """The half of ACG a type_covers entry id belongs to, or None."""
    try:
        media_id = uuid.UUID(str(entry_id))
    except (TypeError, ValueError):
        return None
    media_type = (
        db.query(Media.media_type).filter(Media.system_id == media_id).scalar()
    )
    if media_type in _ANIME_MEDIA_TYPES:
        return FranchiseType.ANIME.value
    if media_type in _MANGA_MEDIA_TYPES:
        return FranchiseType.MANGA.value
    return None


def family_of_type(franchise_type: str) -> str:
    """The family one franchise type belongs to; unlisted is mainstream."""
    return FRANCHISE_FAMILY_FOR_TYPE.get(franchise_type, MAINSTREAM_FAMILY)


def franchise_families(franchise_type) -> frozenset[str]:
    """The families a franchise_type value spans. Untyped is mainstream."""
    tokens = franchise_type_tokens(franchise_type)
    if not tokens:
        return frozenset({MAINSTREAM_FAMILY})
    return frozenset(family_of_type(t) for t in tokens)


def entry_family(media_type: str) -> str:
    """The family of the franchise type this media type stamps."""
    return family_of_type(str(FRANCHISE_TYPE_FOR[media_type].value))


def check_franchise_type_family(franchise_type) -> None:
    """ValueError when a franchise_type value spans two families."""
    families = franchise_families(franchise_type)
    if len(families) > 1:
        raise ValueError(
            "A franchise's types must all belong to one family; "
            f"'{franchise_type}' mixes {', '.join(sorted(families))}."
        )


# The twelve franchise types: one per media type.
FRANCHISE_TYPE_VALUES = frozenset(t.value for t in FranchiseType)


def check_franchise_types(
    franchise_type, required: bool = True, allowed=FRANCHISE_TYPE_VALUES
) -> None:
    """
    ValueError unless every type in a franchise_type value is one of the
    twelve franchise types (`allowed`), the types belong to one family, and -
    when `required` - there is at least one. Every write route requires one;
    a Pull may restore an untyped franchise, and also allows the retired ACG
    type, which it splits once the entries are in.
    """
    tokens = franchise_type_tokens(franchise_type)
    unknown = [t for t in tokens if t not in allowed]
    if unknown:
        raise ValueError(
            f"'{unknown[0]}' is not a franchise type; a franchise type is one of "
            f"{', '.join(t.value for t in FranchiseType)}."
        )
    if required and not tokens:
        raise ValueError("A franchise needs at least one type.")
    check_franchise_type_family(franchise_type)


def check_franchise_entries_family(db: Session, franchise_id: Any, franchise_type) -> None:
    """
    ValueError when retyping a franchise would put it in another family than
    an entry it already holds - the franchise-side way of landing a mainstream
    entry under a gated franchise.
    """
    wanted = franchise_families(franchise_type)
    held = {
        media_type
        for (media_type,) in db.query(Media.media_type)
        .filter(Media.franchise_id == franchise_id)
        .distinct()
    }
    foreign = sorted(t for t in held if {entry_family(t)} != wanted)
    if foreign:
        raise ValueError(
            f"'{franchise_type}' is another family than the entries this "
            f"franchise holds ({', '.join(foreign)})."
        )


def check_entry_franchise_family(db: Session, franchise_id: Any, media_type: str) -> None:
    """
    ValueError when a franchise named by id belongs to another family than
    the entry. The name resolver never matches one; this is the other way in.
    A string that is not a UUID is a name, and so the resolver's business.
    """
    if not franchise_id:
        return
    if isinstance(franchise_id, str):
        try:
            franchise_id = uuid.UUID(franchise_id)
        except ValueError:
            return
    franchise = db.get(Franchise, franchise_id)
    if franchise is None:
        return
    wanted = entry_family(media_type)
    if franchise_families(franchise.franchise_type) != {wanted}:
        raise ValueError(
            f"A {media_type} can only sit in a franchise of the '{wanted}' family."
        )


def _clean_names(names: Dict[str, Any]) -> Dict[str, Optional[str]]:
    out = {}
    for key in NAME_KEYS:
        value = names.get(key)
        out[key] = str(value).strip() if value and str(value).strip() else None
    return out


def find_all_by_names(db: Session, model, columns, values, *criteria) -> list:
    """
    Every `model` row passing `criteria` that holds one of `values` as a name
    in one of `columns`, compared case-insensitively and exactly - a name is
    never a pattern, so `%` and `_` in it are literal.

    An `*_alt` column is a comma-separated list, and a name matches when it
    is any one of its fragments (names_of); the column's whole value is not
    one of its names. The SQL only narrows to rows where some column
    CONTAINS a wanted name - a superset, so a Pull resolving a franchise per
    row does not load every franchise into Python each time; names_of
    decides.
    """
    wanted = {str(v).strip().lower() for v in values if v and str(v).strip()}
    if not wanted:
        return []
    fields = [column.key for column in columns]
    contains = or_(*[c.icontains(v, autoescape=True) for c in columns for v in wanted])
    return [
        row
        for row in db.query(model).filter(contains, *criteria)
        if any(name.lower() in wanted for name in names_of(row, fields))
    ]


def find_by_names(db: Session, model, columns, values, *criteria) -> Optional[Any]:
    """The first row find_all_by_names finds, or None."""
    rows = find_all_by_names(db, model, columns, values, *criteria)
    return rows[0] if rows else None


class HierarchyError(ValueError):
    """
    A parent link a write cannot have: a series of another franchise, a
    series name with no franchise to look it up in, a series name two series
    share. A write route answers it with a 422; a Pull leaves the link empty
    and reports it.
    """


class PullLinks:
    """
    What a Pull's franchise and series lookups did to one tab, for its
    report: each group created from a name that matched none, and each link
    left empty (a name matching two or more records, a series the entry's
    franchise cannot hold). Lines carry the tab name, as the Pull's other
    report lines do.
    """

    def __init__(self, tab: str):
        self.tab = tab
        self.created: list[str] = []
        self.empty: list[str] = []

    def add_created(self, line: str) -> None:
        self.created.append(f"{self.tab}: {line}")

    def add_empty(self, line: str) -> None:
        self.empty.append(f"{self.tab}: {line}")


def _has_type(franchise_type: str):
    """
    franchise_type contains this one type, as a whole token. franchise_type
    is a comma-separated list, so the test is on the padded token rather
    than a substring: "H-Comic" must not match inside some longer type name.
    """
    padded = func.concat(
        ",", func.replace(func.coalesce(Franchise.franchise_type, ""), " ", ""), ","
    )
    return padded.like(f"%,{franchise_type.replace(' ', '')},%")


def _segregation(media_type: str):
    """The franchise-type condition name matching runs under for this type:
    a franchise of the entry's own family and of no other."""
    family = entry_family(media_type)
    foreign = [_has_type(t) for t, f in FRANCHISE_FAMILY_FOR_TYPE.items() if f != family]
    not_foreign = ~or_(*foreign) if foreign else true()
    if family == MAINSTREAM_FAMILY:
        return not_foreign
    own = [_has_type(t) for t, f in FRANCHISE_FAMILY_FOR_TYPE.items() if f == family]
    return and_(or_(*own), not_foreign)


def resolve_franchise(
    db: Session,
    franchise_id: Any,
    names: Dict[str, Any],
    media_type: str,
    links: Optional[PullLinks] = None,
) -> Any:
    """See the module docstring. Returns a franchise system_id, or None.

    `links` is a Pull's report: given, a name matching two or more
    franchises leaves the link empty (None) and is reported, and a created
    franchise is reported too. Without it - a write route - such a name
    raises HierarchyError, so the form picks one from the list."""
    if franchise_id and not isinstance(franchise_id, str):
        return franchise_id

    label = media_type.replace("-", " ").title()
    cell = franchise_id.strip() if isinstance(franchise_id, str) else ""
    names = {"en": cell} if cell else _clean_names(names)
    wanted = names_of(names, NAME_KEYS)

    matches = find_all_by_names(
        db, Franchise, FRANCHISE_NAME_COLUMNS, wanted, _segregation(media_type)
    )
    if len(matches) > 1:
        if links is None:
            raise HierarchyError(
                f"The name {', '.join(wanted)!r} matches {len(matches)} "
                "franchises; pick one from the list."
            )
        links.add_empty(
            f"franchise name {', '.join(wanted)!r} matches {len(matches)} "
            "franchises; franchise left empty"
        )
        return None
    if matches:
        logger.info("Auto-resolved existing Franchise for %s: %s", label, matches[0].system_id)
        return matches[0].system_id

    if not any(names.values()):
        return None

    created = Franchise(
        system_id=str(uuid.uuid4()),
        franchise_type=FRANCHISE_TYPE_FOR[media_type],
        franchise_name_en=names.get("en"),
        franchise_name_cn=names.get("cn"),
        franchise_name_roman=names.get("roman"),
        franchise_name_jp=names.get("jp"),
        franchise_name_alt=names.get("alt"),
        created_at=get_taipei_now(),
        updated_at=get_taipei_now(),
    )
    db.add(created)
    db.flush()
    # A gated type's franchise carries its label from birth; a no-op for
    # every other type. Imported here: this module is loaded while
    # app.services.domain is still initialising.
    from app.services.domain.gated_labels import ensure_franchise_labels

    ensure_franchise_labels(db, created)
    if links is not None:
        links.add_created(
            f"franchise {wanted[0]!r} created "
            f"({FRANCHISE_TYPE_FOR[media_type].value})"
        )
    logger.info("Auto-created missing Franchise for %s: %s", label, created.system_id)
    return created.system_id


def resolve_series(
    db: Session,
    series_id: Any,
    franchise_id: Any,
    links: Optional[PullLinks] = None,
    names: Optional[Dict[str, Any]] = None,
) -> Any:
    """
    The series an entry of franchise `franchise_id` is saved into - see the
    module docstring. Returns a series system_id or None; raises
    HierarchyError for a series the franchise cannot hold. A series created
    from a name takes the entry's `names` ({en, cn, roman, jp, alt}).
    `links`, a Pull's report, is told about a series created from a name.
    """
    if series_id is None:
        return None
    if isinstance(series_id, str):
        text = series_id.strip()
        if not text:
            return None
        try:
            series_id = uuid.UUID(text)
        except ValueError:
            return _series_by_name(db, text, franchise_id, links, names)
    series = db.get(Series, series_id)
    if series is None:
        raise HierarchyError("Series not found.")
    if franchise_id is None or str(series.franchise_id) != str(franchise_id):
        raise HierarchyError("That series belongs to another franchise.")
    return series.system_id


def _series_by_name(db: Session, text: str, franchise_id: Any, links, names) -> Any:
    if franchise_id is None:
        raise HierarchyError(
            f"Series {text!r} cannot be looked up: the media entry has no franchise."
        )
    matches = find_all_by_names(
        db, Series, SERIES_NAME_COLUMNS, [text], Series.franchise_id == franchise_id
    )
    if len(matches) > 1:
        raise HierarchyError(
            f"Series {text!r} matches {len(matches)} series in the franchise."
        )
    if matches:
        return matches[0].system_id
    # Named from the entry, the way a new franchise is; the text alone when
    # the entry's names are not to hand (a narrow Pull tab).
    own = _clean_names(names or {})
    if not any(own.values()):
        own = {"en": text}
    created = Series(
        system_id=uuid.uuid4(),
        franchise_id=franchise_id,
        series_name_en=own.get("en"),
        series_name_cn=own.get("cn"),
        series_name_roman=own.get("roman"),
        series_name_jp=own.get("jp"),
        series_name_alt=own.get("alt"),
        created_at=get_taipei_now(),
        updated_at=get_taipei_now(),
    )
    clash = series_name_clash(db, created)
    if clash:
        raise HierarchyError(clash)
    db.add(created)
    db.flush()
    named = names_of(own, NAME_KEYS)[0]
    if links is not None:
        links.add_created(
            f"series {text!r} created"
            if named == text
            else f"series {named!r} created for {text!r}"
        )
    logger.info("Auto-created Series %r under franchise %s", named, franchise_id)
    return created.system_id


# ---------------------------------------------------------------------------
# A series' names are unique within its franchise
# ---------------------------------------------------------------------------

SERIES_ALL_NAME_FIELDS = (
    "series_name_en",
    "series_name_cn",
    "series_name_roman",
    "series_name_jp",
    "series_name_alt",
)


def series_name_clash(db: Session, series) -> Optional[str]:
    """
    The refusal message when `series` shares a name with another series of
    its franchise, else None. Every name counts - EN, CN, Roman, JP and each
    fragment of Alt - compared ignoring case. A series without a franchise
    has nothing to clash with. `series` is the row as it will be stored (a
    model instance or a mapping); its own stored row is not "another".
    """
    if isinstance(series, dict):
        get = series.get
    else:
        def get(key):
            return getattr(series, key, None)

    franchise_id = get("franchise_id")
    if franchise_id is None:
        return None
    own = {name.lower(): name for name in names_of(series, SERIES_ALL_NAME_FIELDS)}
    if not own:
        return None
    criteria = [Series.franchise_id == franchise_id]
    if get("system_id") is not None:
        criteria.append(Series.system_id != get("system_id"))
    columns = [getattr(Series, f) for f in SERIES_ALL_NAME_FIELDS]
    for other in find_all_by_names(db, Series, columns, list(own), *criteria):
        for name in names_of(other, SERIES_ALL_NAME_FIELDS):
            if name.lower() in own:
                return (
                    "Another series in this franchise is already named "
                    f"{own[name.lower()]!r}."
                )
    return None


def _entry_resolver(media_type: str):
    def resolve(
        db: Session,
        franchise_id: Any,
        series_id: Any,
        names: Dict[str, Any],
        links: Optional[PullLinks] = None,
    ) -> Tuple[Any, Any]:
        resolved = resolve_franchise(db, franchise_id, names, media_type, links)
        return resolved, resolve_series(db, series_id, resolved, links, names)

    resolve.__name__ = f"resolve_{media_type.replace('-', '_')}_parent_hierarchy"
    resolve.__doc__ = f"(franchise_id, series_id) for a {media_type} entry - see module docstring."
    return resolve


resolve_anime_parent_hierarchy = _entry_resolver("anime")
resolve_movie_parent_hierarchy = _entry_resolver("movie")
resolve_tv_show_parent_hierarchy = _entry_resolver("tv-show")
resolve_cartoon_parent_hierarchy = _entry_resolver("cartoon")
resolve_manga_parent_hierarchy = _entry_resolver("manga")
resolve_book_parent_hierarchy = _entry_resolver("book")
resolve_comic_parent_hierarchy = _entry_resolver("comic")
resolve_game_parent_hierarchy = _entry_resolver("game")
resolve_h_comic_parent_hierarchy = _entry_resolver("h-comic")
resolve_hentai_parent_hierarchy = _entry_resolver("hentai")
resolve_h_game_parent_hierarchy = _entry_resolver("h-game")


def resolve_anime_movie_parent_hierarchy(
    db: Session,
    franchise_id: Any,
    names: Dict[str, Any],
    links: Optional[PullLinks] = None,
) -> Any:
    """Franchise only: anime_movies has no series_id column."""
    return resolve_franchise(db, franchise_id, names, "anime-movie", links)
