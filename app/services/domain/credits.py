"""
Resolve names to entities and replace an entry's link rows.

Every writer goes through here: the data migration, the credits API, Fill/Pull
and the Sheets restore. That is the point - an entity name arriving from Tenrai
must land on the same row as the one typed into the Add form, and matching on
the normalized key is what makes that true.

replace_* is a whole-set replace rather than an add: the entry forms submit
every value for a field at once, so a diff against what is stored is the only
way "the user removed one name" can be expressed.
"""

import logging
from dataclasses import dataclass
from dataclasses import field as dataclass_field
from typing import Optional, Sequence
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy import text
from sqlalchemy.orm import Session, selectinload

from app import models
from app.schemas.link_fields import PersonRef, PublisherRef, StudioRef
from app.services.domain.person_roles import grant_role
from app.services.rbac.own_hiding import OwnHiding
from app.utils.credit_roles import (
    CREDIT_ROLES,
    TAG_FIELDS,
    credit_label,
    credit_roles_for,
    sheet_column_for,
    tag_fields_for,
)
from app.utils.game_vocabulary import (
    GAME_PLATFORM_FIELD,
    with_platform_families,
)
from app.utils.name_normalize import (
    name_slot_for,
    named_items_from_cell,
    names_from_cell,
    names_of,
    normalize_name,
    sheet_list_cell,
    split_names,
)
from app.utils.tenrai_utils import _western_order

logger = logging.getLogger(__name__)


class AmbiguousNameError(Exception):
    """
    One name matched more than one stored entity.

    Raised rather than resolved. _find_by_name used to return the first row an
    unordered scan happened to hit, which is arbitrary on a collision - and
    resolve_person/resolve_studio are find-or-create, reached by the credits
    API, Fill/Pull and the Sheets restore. A wrong match there silently
    attaches one entity's credits to another and leaves no signal; a raise
    becomes a per-row failure those pipelines already report, which an admin
    can act on from the duplicate entity check.
    """

    def __init__(self, model_name: str, name: str, matches: list):
        self.model_name = model_name
        self.name = name
        self.matches = matches
        super().__init__(
            f"{name!r} matches {len(matches)} {model_name} rows "
            f"({', '.join(str(m.system_id) for m in matches)}). "
            "Resolve the duplicate before this name can be credited."
        )

    @property
    def detail(self) -> str:
        """
        The refusal an editor reads: the typed name and every record it
        matched, by name and public id, so the clash can be found and merged.
        Every route that resolves a typed name answers it as a 422 (the
        exception handler in app/main.py).
        """
        kind = self.model_name.lower()
        clash = ", ".join(
            f"{getattr(m, 'display_name', None) or m.system_id} (#{m.public_id})"
            for m in self.matches
        )
        return (
            f'Not saved: "{self.name}" matches {len(self.matches)} {kind} '
            f"records ({clash}). Merge the duplicates, or type a name only one "
            "of them has."
        )


def _find_by_name(db: Session, model, name: str):
    """
    Find THE entity whose stored name normalizes to the same key.

    Fields come from the model's _name_fields, so an entity matches on any of
    its names - a Japanese name from Tenrai and an English one typed into the
    Add form must land on the same row, or its credits split in two. name_alt
    is a comma-separated list, and each of its fragments is one of those names
    (names_of); the column's whole value is not.

    Linear scan over the whole table in Python rather than a SQL filter -
    normalize_name folds width/case/whitespace in ways SQL can't express
    portably, and these tables are small enough that this stays cheap.

    Returns None when nothing matches, the row when exactly one does, and
    raises AmbiguousNameError when several do. Two DIFFERENT people can hold
    the same string in different columns - A's name_cn and B's name_jp - and
    Japanese personal names collide often, so picking one silently would
    misattribute credits.

    De-duplicating by primary key is load-bearing, not tidiness: normalize_name
    strips whitespace and casefolds by design, so ONE row with
    name_en="KyoAni" and name_alt="KyoAni " matches the key through two of its
    own fields. Counting that as two would raise on every lookup and make the
    row permanently unresolvable.
    """
    key = normalize_name(name)
    if not key:
        return None

    fields = getattr(model, "_name_fields", None) or ["name_en"]
    matches = {}
    for row in db.query(model).all():
        if any(normalize_name(n) == key for n in names_of(row, fields)):
            matches[row.system_id] = row

    if not matches:
        return None
    if len(matches) > 1:
        raise AmbiguousNameError(model.__name__, name, list(matches.values()))
    return next(iter(matches.values()))


def find_person(db: Session, name: str):
    """The existing person whose stored name normalizes to `name`, or None."""
    return _find_by_name(db, models.Person, name)


def find_studio(db: Session, name: str):
    """The existing studio whose stored name normalizes to `name`, or None."""
    return _find_by_name(db, models.Studio, name)


def find_publisher(db: Session, name: str):
    """The existing publisher whose stored name normalizes to `name`, or None."""
    return _find_by_name(db, models.Publisher, name)


def _new_person(
    db: Session,
    name: str,
    *,
    role: str,
    scope: Optional[str],
    book_type: Optional[str] = None,
    **columns,
):
    """A new person under `name`, in the column name_slot_for picks.
    `book_type` is the type of the book being credited, for a book author."""
    stripped = name.strip()
    slot = name_slot_for(stripped, role=role, scope=scope or "", book_type=book_type)
    person = models.Person(**{f"name_{slot}": stripped}, **columns)
    db.add(person)
    db.flush()
    return person


def _ensure_person_role(
    db: Session, person: models.Person, role: str, scope: Optional[str]
) -> None:
    """Additive: give the person the role on this scope if they lack it."""
    grant_role(db, person, role, scope)


def resolve_person(
    db: Session,
    name: str,
    *,
    role: str,
    scope: Optional[str] = None,
    book_type: Optional[str] = None,
) -> models.Person:
    """Find or create the person, and make sure they hold the given role.
    `book_type` places a new book author's name (name_slot_for)."""
    person = _find_by_name(db, models.Person, name)
    if person is None:
        person = _new_person(db, name, role=role, scope=scope, book_type=book_type)
    _ensure_person_role(db, person, role, scope)
    return person


def resolve_studio(db: Session, name: str) -> models.Studio:
    """Find or create the studio. A new one is created under its English name."""
    studio = _find_by_name(db, models.Studio, name)
    if studio is None:
        studio = models.Studio(name_en=name.strip())
        db.add(studio)
        db.flush()
    return studio


# ---------------------------------------------------------------------------
# MAL-aware matching: a studio or author named by a MyAnimeList record.
#
# The MAL id decides first - it is the one key that cannot collide - and only
# then the name, through _find_by_name like every other credit. A person is
# also tried in western order, because MAL writes "Oda, Eiichiro" and this
# collection writes "Eiichiro Oda". The find_* half never writes and serves
# the Add page's prefill; match_mal_item serves the MAL autofills, and never
# creates a row - what it cannot match is held for review (mal_unmatched).
# ---------------------------------------------------------------------------


def _by_mal_id(db: Session, model, mal_id: Optional[int]):
    """The one row holding this MAL id; several are reported as ambiguous."""
    if not mal_id:
        return None
    rows = (
        db.query(model)
        .filter(model.mal_id == mal_id)
        .order_by(model.public_id)
        .all()
    )
    if len(rows) > 1:
        raise AmbiguousNameError(model.__name__, f"MAL id {mal_id}", rows)
    return rows[0] if rows else None


def _mal_person_names(name: str) -> list[str]:
    """MAL's name in western order first, then as MAL writes it."""
    western = _western_order(name)
    return [n for n in dict.fromkeys([western, (name or "").strip()]) if n]


def find_studio_for_mal(
    db: Session, mal_id: Optional[int], name: str
) -> Optional[models.Studio]:
    """
    The studio a MAL producer names: by MAL id, else by name, else None.
    Raises AmbiguousNameError when the name matches several studios.
    """
    return _by_mal_id(db, models.Studio, mal_id) or _find_by_name(
        db, models.Studio, name
    )


def find_person_for_mal(
    db: Session, mal_id: Optional[int], name: str
) -> Optional[models.Person]:
    """
    The person a MAL people record names: by MAL id, else by `name` (as MAL
    writes it, "Family, Given") in western order, else as written, else None.
    Raises AmbiguousNameError when a name matches several people.
    """
    person = _by_mal_id(db, models.Person, mal_id)
    if person is not None:
        return person
    for candidate in _mal_person_names(name):
        person = _find_by_name(db, models.Person, candidate)
        if person is not None:
            return person
    return None


def _link_mal(db: Session, row, mal_id: Optional[int], mal_link: Optional[str]) -> None:
    """
    Give a row with no MAL id the one MAL names, and its link when it has
    none. Fill-only: a different MAL id is never overwritten, and an id
    another row already holds is not copied, so the id stays a unique key.
    """
    if not mal_id or row.mal_id:
        return
    model = type(row)
    if db.query(model.system_id).filter(model.mal_id == mal_id).first():
        return
    row.mal_id = mal_id
    if not row.mal_link and mal_link:
        row.mal_link = mal_link
    db.flush()


@dataclass
class MalMatch:
    """What a MAL studio or author item found: the one row (`row`), or
    nothing - `kind` "none" when no row answers to it, "several" when
    several do by name (or two rows hold its MAL id), with `candidates`."""

    row: Optional[object] = None
    kind: Optional[str] = None
    candidates: list = dataclass_field(default_factory=list)


def mal_item_spelling(item: dict) -> str:
    """MAL's spelling of a studio or author item, as MAL writes it."""
    return (item.get("name_mal") or item.get("name") or "").strip()


def _add_alt_spelling(row, spelling: str) -> None:
    """Add `spelling` to the row's Alt name when it is none of its names."""
    key = normalize_name(spelling or "")
    if not key or any(normalize_name(n) == key for n in names_of(row, row._name_fields)):
        return
    row.name_alt = ", ".join(split_names(row.name_alt) + [spelling.strip()])


def match_mal_item(db: Session, target: str, item: dict) -> MalMatch:
    """
    The studio or person (`target`) a MAL studio or author item names (R11):
    by MAL id first, then by name - every name and each Alt piece, a
    person's in both orders. Found by MAL id, MAL's spelling is added to its
    Alt name when it is none of its names; found by name, it is given MAL's
    id and link (_link_mal). Nothing is ever created here.
    """
    model = models.Studio if target == "studio" else models.Person
    try:
        row = _by_mal_id(db, model, item.get("mal_id"))
    except AmbiguousNameError as e:
        return MalMatch(kind="several", candidates=e.matches)
    if row is not None:
        spellings = (
            [item.get("name")] if target == "studio" else _mal_person_names(mal_item_spelling(item))
        )
        if not any(
            normalize_name(n or "") == normalize_name(s or "")
            for s in spellings
            for n in names_of(row, row._name_fields)
        ):
            _add_alt_spelling(row, spellings[0])
        return MalMatch(row=row)

    names = [item.get("name")] if target == "studio" else _mal_person_names(mal_item_spelling(item))
    found: dict = {}
    for name in names:
        if not (name or "").strip():
            continue
        try:
            row = _find_by_name(db, model, name)
        except AmbiguousNameError as e:
            found.update({m.system_id: m for m in e.matches})
            continue
        if row is not None:
            found[row.system_id] = row
    if not found:
        return MalMatch(kind="none")
    if len(found) > 1:
        return MalMatch(kind="several", candidates=list(found.values()))
    row = next(iter(found.values()))
    _link_mal(db, row, item.get("mal_id"), item.get("url"))
    return MalMatch(row=row)


def resolve_publisher(
    db: Session, name: str, *, scope: Optional[str] = None
) -> models.Publisher:
    """
    Find or create the publisher, under its English name when new, and make
    sure it is offered on this media type.

    The scope half mirrors resolve_person: additive, never subtractive, so
    crediting a publisher on a manga can only widen where it is offered. Safe
    precisely because zero scope rows means "offered nowhere" - see
    PublisherScope's docstring.
    """
    publisher = _find_by_name(db, models.Publisher, name)
    if publisher is None:
        publisher = models.Publisher(name_en=name.strip())
        db.add(publisher)
        db.flush()
    _ensure_publisher_scope(db, publisher, scope)
    return publisher


def _ensure_publisher_scope(
    db: Session, publisher: models.Publisher, scope: Optional[str]
) -> None:
    """Additive: offer the publisher on this media type if it is not yet."""
    if scope and scope not in {s.scope for s in publisher.scopes}:
        db.add(
            models.PublisherScope(publisher_id=publisher.system_id, scope=scope)
        )
        db.flush()
        db.refresh(publisher)


def resolve_option(
    db: Session, category: str, value: str, *, scope: Optional[str] = None
) -> models.SystemOption:
    """
    Find or create the vocabulary value.

    `scope` is DELIBERATE, never derived from the caller's media type: see
    `replace_tags`. It is passed only by the one-time backfill seeding and by
    an admin editing an option, so a scope row is always something someone
    chose.
    """
    key = normalize_name(value)
    option = next(
        (
            o
            for o in db.query(models.SystemOption).filter_by(category=category).all()
            if normalize_name(o.value) == key
        ),
        None,
    )
    if option is None:
        option = models.SystemOption(category=category, value=value.strip())
        db.add(option)
        db.flush()

    if scope and scope not in {s.scope for s in option.scopes}:
        db.add(
            models.SystemOptionScope(option_id=option.system_id, scope=scope)
        )
        db.flush()
        db.refresh(option)
    return option


# Target -> how a name becomes an entity, and which FK holds it. Tables
# rather than an if/else chain: the old code read `if target == "studio" ...
# else <person>`, so `else` MEANT person and a third target reaching it would
# silently mint a Person row. A fourth target is now one line in each dict.
_RESOLVERS = {
    "person": resolve_person,
    "studio": resolve_studio,
    "publisher": resolve_publisher,
}
_TARGET_COLUMNS = {
    "person": "person_id",
    "studio": "studio_id",
    "publisher": "publisher_id",
}


def book_type_of(db: Session, media_type: str, media_id: UUID) -> Optional[str]:
    """
    The stored type of the book `media_id` names, for placing a new author's
    name (name_slot_for); None for any other media type. Every credit writer
    runs after the book itself is saved, so this is the type being saved.
    """
    if media_type != "book":
        return None
    book = db.get(models.Book, media_id)
    return book.type if book is not None else None


def replace_credits(
    db: Session,
    media_type: str,
    media_id: UUID,
    role: str,
    names: list[str],
    keep: OwnHiding = OwnHiding(),
    remarks: Optional[Sequence[Optional[str]]] = None,
) -> None:
    """
    Make the entry's credits for one role exactly `names`, in that order.

    `remarks`, when given, is each name's credit remark, aligned with `names`
    (Pull restores them from the sheet); otherwise every credit is written
    without one.

    media_type is still a parameter after the move to media_id, and is not
    redundant: it is the SCOPE a resolved person or publisher is registered
    under. The row itself is keyed only by media_id.

    `keep` is the writer's shared_visibility.own_hiding: credits naming an
    entity it hides were never shown to the writer, so their absence from
    `names` is not a removal (replace_credit_targets).
    """
    spec = CREDIT_ROLES[role]
    book_type = book_type_of(db, media_type, media_id) if spec.target == "person" else None

    targets = []
    for name in names:
        if spec.target == "person":
            # The scope is the media type - nothing left to derive.
            targets.append(
                resolve_person(
                    db, name, role=role, scope=media_type, book_type=book_type
                )
            )
        elif spec.target == "publisher":
            # Same rule, same reason: a publisher is offered where it is used.
            targets.append(resolve_publisher(db, name, scope=media_type))
        else:
            targets.append(_RESOLVERS[spec.target](db, name))
    remark_of = (
        {target.system_id: remark for target, remark in zip(targets, remarks)}
        if remarks is not None
        else None
    )
    replace_credit_targets(db, media_id, role, targets, keep, remark_of=remark_of)


def _with_kept(db: Session, media_id: UUID, role: str, targets: list, keep: OwnHiding) -> list:
    """
    `targets` with the stored credits `keep` hides put back at
    their stored positions, in stored order - so a writer saving the list it
    was shown leaves the ones it was not shown where they were. A kept entity
    the writer named itself is not repeated.
    """
    named = {target.system_id for target in targets}
    out = list(targets)
    stored = _credited_entities(db, media_id, role)
    hidden = keep.hidden_ids(db, stored)
    for position, entity in enumerate(stored):
        if entity.system_id in hidden and entity.system_id not in named:
            out.insert(min(position, len(out)), entity)
    return out


def replace_credit_targets(
    db: Session,
    media_id: UUID,
    role: str,
    targets: Sequence,
    keep: OwnHiding = OwnHiding(),
    remark_of: Optional[dict] = None,
) -> None:
    """
    Make the entry's credits for one role exactly `targets`, in that order -
    rows already resolved to their entity (a Person, Studio or Publisher, as
    the role's target says). replace_credits resolves names and lands here;
    the MAL autofills resolve by MAL id first and land here too.

    Credits naming an entity `keep` hides are kept in place (_with_kept);
    empty, the default, keeps nothing.

    `remark_of` maps an entity's system_id to the remark its credit carries;
    without it every credit is written without one.
    """
    column = _TARGET_COLUMNS[CREDIT_ROLES[role].target]
    if keep:
        targets = _with_kept(db, media_id, role, list(targets), keep)

    db.query(models.MediaCredit).filter_by(
        media_id=media_id, role=role
    ).delete(synchronize_session=False)

    for position, target in enumerate(targets):
        db.add(
            models.MediaCredit(
                media_id=media_id,
                role=role,
                position=position,
                remark=(remark_of or {}).get(target.system_id),
                **{column: target.system_id},
            )
        )
    db.flush()


# ---------------------------------------------------------------------------
# IGDB-aware matching: a game's developers and publishers as IGDB names them.
#
# The IGDB company id decides first, then the name, as the MAL id does for a
# studio. A company found by name is given the id, so the next fill finds it
# by id however IGDB spells it; none found creates one carrying the id. What
# cannot be credited - a name several companies answer to, an id two rows
# hold, a name-match already linked to another IGDB company - is skipped and
# reported, never guessed.
# ---------------------------------------------------------------------------

_COMPANY_MODELS = {"studio": models.Studio, "publisher": models.Publisher}


def _company_label(row) -> str:
    return f"{row.display_name} (#{row.public_id})"


def _link_igdb(db: Session, row, igdb_id: Optional[int], url: Optional[str]) -> Optional[str]:
    """
    Give a company with no IGDB id the one IGDB names, and its link when it
    has none. Never overwrites a different id, and never copies an id another
    row holds - the id stays a key. Returns the reason when it would have to.
    """
    if not igdb_id:
        return None
    if row.igdb_id is not None and row.igdb_id != igdb_id:
        return f"{_company_label(row)} holds another IGDB id"
    model = type(row)
    if row.igdb_id is None:
        holder = (
            db.query(model)
            .filter(model.igdb_id == igdb_id, model.system_id != row.system_id)
            .first()
        )
        if holder is not None:
            return f"IGDB id {igdb_id} is held by {_company_label(holder)}"
        row.igdb_id = igdb_id
    if not row.igdb_link and url:
        row.igdb_link = url
    db.flush()
    return None


def resolve_company_for_igdb(
    db: Session, target: str, company: dict, *, scope: Optional[str]
) -> tuple[Optional[object], Optional[str]]:
    """
    Find or create the studio or publisher (`target`) an IGDB company names
    (`company`: {"igdb_id", "name", "url"}). By IGDB id, then by name; a
    name match is given the id; none found creates one under the name in
    name_en, with the id and link. A publisher is offered on `scope`.

    Returns (row, None), or (None, reason) when it is skipped.
    """
    model = _COMPANY_MODELS[target]
    igdb_id = company.get("igdb_id")
    name = (company.get("name") or "").strip()
    rows = (
        db.query(model).filter(model.igdb_id == igdb_id).order_by(model.public_id).all()
        if igdb_id
        else []
    )
    if len(rows) > 1:
        held = ", ".join(_company_label(r) for r in rows)
        return None, f"'{name}': IGDB id {igdb_id} is held by several {target}s ({held})"
    row = rows[0] if rows else None
    if row is None:
        try:
            row = _find_by_name(db, model, name)
        except AmbiguousNameError as e:
            clash = ", ".join(_company_label(m) for m in e.matches)
            return None, f"'{name}' matches several {target}s ({clash})"
        if row is None:
            row = model(name_en=name, igdb_id=igdb_id, igdb_link=company.get("url"))
            db.add(row)
            db.flush()
        else:
            problem = _link_igdb(db, row, igdb_id, company.get("url"))
            if problem:
                return None, f"'{name}': {problem}"
    if target == "publisher":
        _ensure_publisher_scope(db, row, scope)
    return row, None


def fill_igdb_company_credits(
    db: Session, media_type: str, media_id: UUID, role: str, companies: list[dict]
) -> list[str]:
    """
    Credit IGDB's developers (role studio) or publishers (role publisher) on
    a game, and return what was skipped, one reason each.

    Only a role with no credits is written, each company resolved by
    resolve_company_for_igdb. A role that already has credits keeps them
    exactly; a credited company IGDB names - matched by IGDB id, then by name
    among the credited ones - is only given IGDB's id (_link_igdb).
    """
    if not companies:
        return []
    target = CREDIT_ROLES[role].target
    existing = _credited_entities(db, media_id, role)
    problems: list[str] = []

    if not existing:
        resolved = {}
        for company in companies:
            row, problem = resolve_company_for_igdb(db, target, company, scope=media_type)
            if problem:
                problems.append(f"{problem}; not credited")
            elif row is not None:
                resolved.setdefault(row.system_id, row)
        if resolved:
            replace_credit_targets(db, media_id, role, list(resolved.values()))
        return problems

    for company in companies:
        igdb_id = company.get("igdb_id")
        key = normalize_name(company.get("name") or "")
        by_id = [r for r in existing if igdb_id and r.igdb_id == igdb_id]
        matches = by_id or [
            r for r in existing
            if key and any(normalize_name(n) == key for n in names_of(r, r._name_fields))
        ]
        if len(matches) != 1:
            continue
        problem = _link_igdb(db, matches[0], igdb_id, company.get("url"))
        if problem:
            problems.append(f"'{company.get('name')}': {problem}; not linked")
    return problems


def _credited_entities(db: Session, media_id: UUID, role: str) -> list:
    """The entities credited on the entry for one role, in stored order."""
    rows = (
        db.query(models.MediaCredit)
        .filter_by(media_id=media_id, role=role)
        .order_by(models.MediaCredit.position)
        .all()
    )
    out = []
    for row in rows:
        if row.person_id:
            entity = db.get(models.Person, row.person_id)
        elif row.studio_id:
            entity = db.get(models.Studio, row.studio_id)
        else:
            entity = db.get(models.Publisher, row.publisher_id)
        if entity is not None:
            out.append(entity)
    return out


def _mal_item_names(item: dict) -> list[str]:
    """Every spelling a MAL studio or author item carries."""
    return [n for n in (item.get("name"), item.get("name_mal")) if n]


def fill_mal_credits(
    db: Session, media_type: str, media_id: UUID, role: str, items: list[dict]
) -> None:
    """
    Credit MAL's studios or authors (tenrai_utils.map_tenrai_credits items)
    on a media entry, for one role (R11).

    Only a role with no credits is written: each item is matched by MAL id,
    then by name (match_mal_item), and the ones found are credited. An item
    that matches nothing, or several rows by name, creates nothing and is
    not credited: it is held for MAL names not matched (mal_unmatched). A
    role that already has credits keeps them exactly - but a credited row
    MAL names by name, and which has no MAL id, is given MAL's.

    Either way, an item found now releases what an earlier fetch held for
    this media entry and role.
    """
    from app.services.domain import mal_unmatched

    if not items:
        return
    target = CREDIT_ROLES[role].target
    existing = _credited_entities(db, media_id, role)

    if existing:
        for item in items:
            keys = {normalize_name(n) for n in _mal_item_names(item)}
            if target == "person":
                keys |= {normalize_name(n) for n in _mal_person_names(item.get("name_mal") or "")}
            matches = [
                row
                for row in existing
                if any(normalize_name(n) in keys for n in names_of(row, row._name_fields))
            ]
            if len(matches) == 1:
                _link_mal(db, matches[0], item.get("mal_id"), item.get("url"))
            if match_mal_item(db, target, item).row is not None:
                mal_unmatched.release(db, media_id, role, item)
        return

    resolved = {}
    for item in items:
        match = match_mal_item(db, target, item)
        if match.row is None:
            mal_unmatched.hold(db, media_id, role, item, match)
            continue
        mal_unmatched.release(db, media_id, role, item)
        if target == "person":
            _ensure_person_role(db, match.row, role, media_type)
        resolved.setdefault(match.row.system_id, match.row)
    if resolved:
        replace_credit_targets(db, media_id, role, list(resolved.values()))


@dataclass
class NameCredits:
    """What a source's names did when credited: the names skipped because
    several rows answer to them, and the people a name found who were given
    the role for the first time."""

    ambiguous: list[str] = dataclass_field(default_factory=list)
    given_role: list[str] = dataclass_field(default_factory=list)


def _holds_role(person: models.Person, role: str) -> bool:
    return any(r.role == role for r in person.roles)


def fill_credits_by_name(
    db: Session, media_type: str, media_id: UUID, role: str, names: list[str]
) -> NameCredits:
    """
    Credit a source's names on an entry, for one role - replace_credits for
    an autofill, which must not lose the rest of the entry to one name.

    Each name is found or created as replace_credits does it. A name several
    people (or publishers) answer to is skipped rather than raised, and the
    other names still land; a person found who held the role in no scope is
    given it, as resolve_person does, and named in the result so the caller
    can say so. The form's credit save keeps replace_credits, which refuses
    an ambiguous name outright.
    """
    target = CREDIT_ROLES[role].target
    book_type = book_type_of(db, media_type, media_id) if target == "person" else None
    result = NameCredits()
    resolved = {}
    for name in names:
        if not (name or "").strip():
            continue
        try:
            if target == "person":
                person = _find_by_name(db, models.Person, name)
                if person is not None and not _holds_role(person, role):
                    result.given_role.append(name)
                row = resolve_person(
                    db, name, role=role, scope=media_type, book_type=book_type
                )
            elif target == "publisher":
                row = resolve_publisher(db, name, scope=media_type)
            else:
                row = _RESOLVERS[target](db, name)
        except AmbiguousNameError:
            result.ambiguous.append(name)
            continue
        resolved.setdefault(row.system_id, row)
    if resolved:
        replace_credit_targets(db, media_id, role, list(resolved.values()))
    return result


def replace_tags(
    db: Session,
    media_id: UUID,
    field: str,
    values: list[str],
    alias_ids: Optional[dict[UUID, int]] = None,
) -> None:
    """
    Make the entry's tags for one field exactly `values`, in that order.

    No media_type parameter, unlike replace_credits: the row is keyed by
    media_id, and the Tag scopes rule reads the type from it. A written value
    that is scoped at all gains the entry's media type; an unscoped value is
    never given its first scope (Ruling R27, below) - see
    options_extraction.add_tag_scopes.

    The one write path for tags, so the one place a Game Platform console
    brings its family along (with_platform_families): the API, Fill and Pull
    all store Nintendo beside Switch, whatever they were handed.

    A tag's provenance survives the rewrite. A value the field already held
    keeps the alias_id it had - so saving the form, or a Pull, does not turn
    a tag an alias gave into one that reads as set by hand, which a block's
    cleanup would then never remove. `alias_ids` ({option id: alias id})
    gives a newly added value its alias; the alias tagger
    (app/services/domain/aliases.py) is the only caller that passes it.
    """
    spec = TAG_FIELDS[field]
    if field == GAME_PLATFORM_FIELD:
        values = with_platform_families(list(values))

    kept_alias_ids = {
        option_id: alias_id
        for option_id, alias_id in db.query(
            models.MediaTag.option_id, models.MediaTag.alias_id
        ).filter_by(media_id=media_id, field=field)
        if alias_id is not None
    }
    given_alias_ids = alias_ids or {}

    db.query(models.MediaTag).filter_by(
        media_id=media_id, field=field
    ).delete(synchronize_session=False)

    option_ids: list[UUID] = []
    for position, value in enumerate(values):
        # No scope=media_type on the value itself (Ruling R27): giving an
        # UNSCOPED value its first scope would narrow it to that entry's
        # media type everywhere else - add "Disney+" under Official Source,
        # use it on one TV show, and it vanishes from the Cartoon dropdown.
        # add_tag_scopes, below, only widens a value that is scoped already.
        option = resolve_option(db, spec.category, value)
        option_ids.append(option.system_id)
        db.add(
            models.MediaTag(
                media_id=media_id,
                field=field,
                option_id=option.system_id,
                position=position,
                alias_id=kept_alias_ids.get(
                    option.system_id, given_alias_ids.get(option.system_id)
                ),
            )
        )
    db.flush()
    from app.services.domain.options_extraction import add_tag_scopes

    add_tag_scopes(db, media_id, option_ids)


def credit_names(
    db: Session, media_id: UUID, role: str, hidden: OwnHiding = OwnHiding()
) -> list[str]:
    """
    The entry's credited names for one role, in stored order, leaving out an
    entity `hidden` hides (a viewer's shared_visibility.own_hiding; empty for
    the internal readers).
    """
    # People and studios both choose their own shown name. This value reaches
    # the anime payload, the admin form and the Sheets column - all three
    # read the same string.
    entities = _credited_entities(db, media_id, role)
    unseen = hidden.hidden_ids(db, entities) if hidden else set()
    return [
        entity.display_name
        for entity in entities
        if entity.system_id not in unseen
    ]


def tag_values(db: Session, media_id: UUID, field: str) -> list[str]:
    """The entry's vocabulary values for one field, in stored order."""
    rows = (
        db.query(models.MediaTag)
        .filter_by(media_id=media_id, field=field)
        .order_by(models.MediaTag.position)
        .all()
    )
    out = []
    for row in rows:
        option = db.get(models.SystemOption, row.option_id)
        if option is not None:
            out.append(option.value)
    return out


def sheet_link_rows(db: Session, media_type: str, entries) -> list[list[str]]:
    """
    Every credit and tag cell for many entries, aligned with
    `sheet_link_headers`, in a fixed number of queries.

    Each cell is a JSON list (name_normalize.sheet_list_cell): a credit as
    {"name", "remark"}, so the remark travels and a name holding a comma
    stays one name, and a tag as its value.
    """
    entries = list(entries)
    entry_ids = [e.system_id for e in entries]
    (
        credit_rows, tag_rows, people, studios, publishers, options,
    ) = _link_rows_and_lookups(db, media_type, entry_ids)
    cells: dict[UUID, dict[str, list]] = {eid: {} for eid in entry_ids}
    for row in credit_rows:
        entity = (
            people.get(row.person_id) if row.person_id
            else studios.get(row.studio_id) if row.studio_id
            else publishers.get(row.publisher_id)
        )
        if entity is None or row.media_id not in cells:
            continue
        cells[row.media_id].setdefault(row.role, []).append(
            {"name": entity.display_name, "remark": row.remark}
        )
    for row in tag_rows:
        value = options.get(row.option_id)
        if value is None or row.media_id not in cells:
            continue
        cells[row.media_id].setdefault(row.field, []).append(value)

    keys = [role.key for role in credit_roles_for(media_type)] + [
        field.key for field in tag_fields_for(media_type)
    ]
    return [
        [sheet_list_cell(cells[e.system_id].get(key, [])) for key in keys]
        for e in entries
    ]


def credits_from_sheet_value(raw: Optional[str]) -> list[tuple[str, Optional[str]]]:
    """(name, remark) pairs from one credit cell, JSON list or comma-joined."""
    return named_items_from_cell(raw)


def names_from_sheet_value(raw: Optional[str]) -> list[str]:
    """The names in one credit or tag cell, JSON list or comma-joined."""
    return names_from_cell(raw)


def sheet_link_headers(media_type: str) -> list[str]:
    """
    The legacy sheet headers for every credit role and tag field this media
    type carries, in the same order `sheet_link_values` fills them.

    These land at the END of the entry tab, after the plain columns
    `format_model_for_sheet` already emits. That is fine: restore matches a
    sheet column by header NAME (`parse_row_to_dict`), never by position.
    """
    headers = [sheet_column_for(media_type, role.key) for role in credit_roles_for(media_type)]
    headers += [sheet_column_for(media_type, field.key) for field in tag_fields_for(media_type)]
    return headers


def sheet_link_values(db: Session, media_type: str, entry) -> list[str]:
    """One entry's credit and tag cells, aligned with `sheet_link_headers`."""
    return sheet_link_rows(db, media_type, [entry])[0]


# ---------------------------------------------------------------------------
# One-time backfill from the comma-joined string columns.
#
# Lives here rather than inside the Alembic revision so it can be tested with
# the normal fixtures and re-run by hand if a restore brings old data back. It
# is idempotent: replace_* is a whole-set replace, so a second run rewrites the
# same rows.
# ---------------------------------------------------------------------------

# (media_type, column, kind, key) - kind is "credit" or "tag".
# manga.anime_studio is deliberately absent: it points at the adaptation's
# studio, not at a credit of the manga. See the spec's Out of Scope section.
BACKFILL_MAP: tuple[tuple[str, str, str, str], ...] = (
    ("anime", "studio", "credit", "studio"),
    ("anime", "director", "credit", "director"),
    ("anime", "producer", "credit", "producer"),
    ("anime", "music", "credit", "composer"),
    ("anime", "distributor_tw", "tag", "publisher_tw"),
    ("anime", "genre_main", "tag", "genre_main"),
    ("anime", "genre_sub", "tag", "genre_sub"),
    ("anime-movie", "studio", "credit", "studio"),
    ("anime-movie", "director", "credit", "director"),
    ("movie", "director", "credit", "director"),
    ("tv-show", "source_official", "tag", "original_source"),
    ("cartoon", "source_official", "tag", "original_source"),
    ("manga", "author_plot", "credit", "author"),
    ("manga", "author_draw", "credit", "illustrator"),
    ("manga", "publisher_tw", "tag", "publisher_tw"),
    ("book", "author", "credit", "author"),
    ("book", "illustrator", "credit", "illustrator"),
    ("book", "publisher_tw", "tag", "publisher_tw"),
    ("comic", "writer", "credit", "author"),
    ("comic", "artist", "credit", "illustrator"),
    ("comic", "publisher", "tag", "comic_publisher"),
    ("comic", "imprint", "tag", "comic_imprint"),
    ("comic", "continuity", "tag", "comic_continuity"),
    ("comic", "era", "tag", "comic_era"),
    ("comic", "events", "tag", "comic_event"),
    ("comic", "publisher_tw", "tag", "publisher_tw"),
)


def backfill_credits(db: Session) -> dict:
    """
    Fill media_credit and media_tag from the legacy string columns.

    Returns counts plus an `unplaced` list. Nothing is guessed: a fragment that
    is empty after trimming, or a value that survives normalization as an empty
    key, is reported with its owner id and original column so it can be placed
    by hand.
    """
    from app.utils.media_resolver import MEDIA_TABLES

    unplaced: list[dict] = []
    credits_written = tags_written = 0

    for media_type, column, kind, key in BACKFILL_MAP:
        table_name = MEDIA_TABLES[media_type].model.__tablename__
        # Read the legacy value from the database, never through the ORM: by
        # the time this module is importable the model classes no longer
        # define these columns (see `_legacy_column_exists`), so an attribute
        # read would make the whole backfill a silent no-op and leave the next
        # migration's drop gate with nothing to verify against.
        if not _legacy_column_exists(db, table_name, column):
            continue

        rows = db.execute(
            text(f'SELECT system_id, "{column}" AS raw FROM {table_name} '
                 f'WHERE "{column}" IS NOT NULL')
        ).fetchall()

        for row in rows:
            raw = row.raw
            if not raw:
                continue

            names = split_names(raw)
            dropped = [f for f in str(raw).split(",") if f.strip() == ""]
            if dropped:
                unplaced.append(
                    {
                        "media_type": media_type,
                        "entry_id": str(row.system_id),
                        "column": column,
                        "raw": raw,
                        "reason": "empty fragment",
                    }
                )
            if not names:
                continue

            if kind == "credit":
                replace_credits(db, media_type, row.system_id, key, names)
                credits_written += len(names)
            else:
                replace_tags(db, row.system_id, key, names)
                tags_written += len(names)

    db.commit()

    # Seed the initial option scopes from what the migrated data actually
    # uses. This is the one place a scope is derived from usage, and it is a
    # deliberate one-time pass rather than something a save does - see
    # replace_tags. Additive, so re-running it can only widen.
    from app.services.domain.options_extraction import extract_system_options

    extract_system_options(db)
    db.commit()

    report = {
        "credits": credits_written,
        "tags": tags_written,
        "people": db.query(models.Person).count(),
        "studios": db.query(models.Studio).count(),
        "options": db.query(models.SystemOption).count(),
        "unplaced": unplaced,
    }
    logger.info(
        "backfill_credits: %s credits, %s tags, %s unplaced",
        credits_written,
        tags_written,
        len(unplaced),
    )
    return report


# The 31 vocabulary values this migration turns into entities: the 30
# "Publisher / Distributor TW" options plus the single "Comic Publisher" one.
#
# Data, not a heuristic. A script-boundary split guesses, and guesses wrong on
# "bilibili (GoodShow)"; name_normalize.py's rule for this codebase is that
# nothing is guessed, which is also why name_slot_for never returns "alt".
# Here a human asserts it - this table is the owner's own final version,
# transcribed verbatim from the spec. See the spec's Decision D and E.
#
# Round-trip note (Decision E): find_publisher matches on ANY of the four
# names, so a value whose pre-migration spelling survives in some column still
# resolves when an older sheet is pulled. "Muse木棉花" keeps that spelling in
# name_cn and is safe. "Proware普威爾" and "曼迪 Mightymedia" do NOT keep
# theirs anywhere, so a Pull from a sheet backed up before this migration will
# create a second row for those two; re-Backup right after migrating, and see
# the Risks section of the spec.
#
# A value absent from this map falls back to name_slot_for.
PUBLISHER_NAME_MAP: dict[str, dict[str, str]] = {
    "Aniplex": {"en": "Aniplex", "display": "en"},
    "ANIPLUS": {"en": "ANIPLUS", "display": "en"},
    # bilibili and Crunchyroll are tagged on no entry at all, so the conversion
    # below - which walks tag rows - would create neither. Both are wanted
    # anyway, so _SEEDED_WITHOUT_CREDITS mints them; "bilibili (GoodShow)" was
    # the third such value and is deliberately NOT here, so it retires with the
    # vocabulary. See the spec's Decision G.
    "bilibili": {"en": "bilibili", "display": "en"},
    "Crunchyroll": {"en": "Crunchyroll", "display": "en"},
    "Disney": {"en": "Disney", "display": "en"},
    "Muse木棉花": {"en": "Muse", "cn": "Muse木棉花", "display": "cn"},
    "NETFLIX": {"en": "NETFLIX", "display": "en"},
    "Proware普威爾": {"en": "Proware", "cn": "普威爾", "display": "cn"},
    "三貝多": {"cn": "三貝多", "display": "cn"},
    "六六喜喜": {"cn": "六六喜喜", "display": "cn"},
    "台灣角川": {"cn": "台灣角川", "display": "cn"},
    "回歸線娛樂": {"cn": "回歸線娛樂", "display": "cn"},
    "天光": {"cn": "天光", "display": "cn"},
    "奇幻基地": {"cn": "奇幻基地", "display": "cn"},
    "尖端": {"cn": "尖端", "display": "cn"},
    "提恩傳媒": {"cn": "提恩傳媒", "display": "cn"},
    "曼迪 Mightymedia": {"en": "Mightymedia", "cn": "曼迪", "display": "cn"},
    "杰外": {"cn": "杰外", "display": "cn"},
    "東方出版社": {"cn": "東方出版社", "display": "cn"},
    # Toei, recorded here in kanji. Placed in cn to match the TW-facing
    # vocabulary it came from; no English name is invented for it.
    "東映": {"cn": "東映", "display": "cn"},
    "東立": {"cn": "東立", "display": "cn"},
    "東販": {"cn": "東販", "display": "cn"},
    "皇冠文化": {"cn": "皇冠文化", "display": "cn"},
    "羚邦 Ani-One": {
        "en": "Ani-One", "cn": "羚邦", "alt": "羚邦", "display": "cn",
    },
    # Kadokawa and its Taiwanese arm stay two rows, as they are two options
    # today. Merging them is a judgement this migration will not make.
    "角川": {"cn": "角川", "display": "cn"},
    "車庫娛樂": {"cn": "車庫娛樂", "display": "cn"},
    "遠流": {"cn": "遠流", "display": "cn"},
    "青文": {"cn": "青文", "display": "cn"},
    "飛燕文創": {"cn": "飛燕文創", "display": "cn"},
    "Marvel Comics": {"en": "Marvel Comics", "display": "en"},
}

# The two vocabularies this migration retires, and the tag fields they backed.
_RETIRED_TAG_FIELDS = ("publisher_tw", "comic_publisher")
_RETIRED_CATEGORIES = ("Publisher / Distributor TW", "Comic Publisher")

# Values the owner wants as entities even though no entry is tagged with them.
# backfill_publishers walks TAG ROWS, so a vocabulary value with none behind it
# creates nothing - it converts data, not vocabulary. These two are the
# exception, named one by one rather than derived, because "keep every unused
# option" is exactly the judgement the owner made differently for the third
# such value ("bilibili (GoodShow)", dropped).
#
# The scope is not derivable either: with no credits there is no media type to
# read one from, and zero scope rows would mean "offered nowhere" (see
# PublisherScope), which would hide them in every picker and defeat the point
# of seeding them. Both are anime streaming distributors, so anime it is - an
# inference, and one an admin can change with the scope pills.
_SEEDED_WITHOUT_CREDITS: tuple[tuple[str, str], ...] = (
    ("bilibili", "anime"),
    ("Crunchyroll", "anime"),
)


def _publisher_from_map(db: Session, value: str) -> models.Publisher:
    """The entity for one vocabulary value, reusing an existing row on a match."""
    entry = PUBLISHER_NAME_MAP.get(value)
    names = [entry[k] for k in ("en", "cn", "jp", "alt") if entry and entry.get(k)]
    for candidate in names or [value]:
        existing = find_publisher(db, candidate)
        if existing is not None:
            return existing

    if entry is None:
        # Not in the reviewed map: fall back to the shared slot rule rather
        # than guessing a split. resolve_publisher would put it in name_en
        # unconditionally, which is wrong for a CJK name.
        slot = name_slot_for(value.strip(), role="publisher", scope="")
        publisher = models.Publisher(**{f"name_{slot}": value.strip()})
    else:
        publisher = models.Publisher(
            name_en=entry.get("en"),
            name_cn=entry.get("cn"),
            name_jp=entry.get("jp"),
            name_alt=entry.get("alt"),
            display_name_field=entry.get("display"),
        )
    db.add(publisher)
    db.flush()
    return publisher


def backfill_publishers(db: Session) -> dict:
    """
    Turn every publisher_tw / comic_publisher tag row into a publisher credit.

    Lives here rather than in the Alembic revision for the same reason
    backfill_credits does: it can be tested with the normal fixtures and re-run
    by hand when a restore brings old data back.

    Idempotent. A second run finds every entity by name, writes the same
    credits under uq_media_credit_row, and finds no tag rows left to convert.

    Nothing is guessed and nothing is silently dropped: a comic publisher_tw
    row - which does not exist in the live data, see the spec's Decision C -
    is reported in `skipped` and left where it is.
    """
    credits_written = 0
    skipped: list[dict] = []
    scoped: set[tuple] = set()
    kept_options: set[UUID] = set()

    # media_type comes from the joined media row: the link tables no longer
    # carry their own copy.
    rows = (
        db.query(models.MediaTag, models.SystemOption, models.Media.media_type)
        .join(
            models.SystemOption,
            models.MediaTag.option_id == models.SystemOption.system_id,
        )
        .join(models.Media, models.MediaTag.media_id == models.Media.system_id)
        .filter(models.MediaTag.field.in_(_RETIRED_TAG_FIELDS))
        .order_by(models.MediaTag.position)
        .all()
    )

    for tag, option, media_type in rows:
        if media_type == "comic" and tag.field == "publisher_tw":
            # Decision C: expected to be unreachable. Report, never drop.
            skipped.append(
                {
                    "media_type": media_type,
                    "entry_id": str(tag.media_id),
                    "field": tag.field,
                    "value": option.value,
                    "reason": "comic publisher_tw is retired, not migrated",
                }
            )
            # media_tag.option_id cascades on delete, so retiring the category
            # would take this row with it - the one thing "left where it is"
            # rules out. Its option survives so the tag can.
            kept_options.add(option.system_id)
            continue

        publisher = _publisher_from_map(db, option.value)
        exists = (
            db.query(models.MediaCredit)
            .filter_by(
                media_id=tag.media_id,
                role="publisher",
                publisher_id=publisher.system_id,
            )
            .first()
        )
        if exists is None:
            db.add(
                models.MediaCredit(
                    media_id=tag.media_id,
                    role="publisher",
                    publisher_id=publisher.system_id,
                    position=tag.position,
                )
            )
            credits_written += 1

        scoped.add((publisher.system_id, media_type))
        db.delete(tag)

    db.flush()

    # Seed scope from what the data actually uses - the same one-time,
    # derived-from-usage pass backfill_credits ends with for option scopes.
    # Also covers the game publishers that predate this table.
    for publisher_id, media_type in scoped | {
        (publisher_id, media_type)
        for publisher_id, media_type in db.query(
            models.MediaCredit.publisher_id, models.Media.media_type
        )
        .join(models.Media, models.MediaCredit.media_id == models.Media.system_id)
        .filter(models.MediaCredit.role == "publisher")
        .all()
    }:
        held = {
            s.scope
            for s in db.query(models.PublisherScope)
            .filter_by(publisher_id=publisher_id)
            .all()
        }
        if media_type not in held:
            db.add(
                models.PublisherScope(
                    publisher_id=publisher_id, scope=media_type
                )
            )

    # Seed the entities that no tag row would have created. Runs before the
    # retire delete only because it reads nothing from system_option; it is
    # independent of everything above.
    for value, scope in _SEEDED_WITHOUT_CREDITS:
        publisher = _publisher_from_map(db, value)
        if scope not in {s.scope for s in publisher.scopes}:
            db.add(
                models.PublisherScope(
                    publisher_id=publisher.system_id, scope=scope
                )
            )

    db.flush()
    retire = db.query(models.SystemOption).filter(
        models.SystemOption.category.in_(_RETIRED_CATEGORIES)
    )
    if kept_options:
        retire = retire.filter(
            models.SystemOption.system_id.notin_(kept_options)
        )
    retire.delete(synchronize_session=False)
    db.commit()

    report = {
        "credits": credits_written,
        "entities": db.query(models.Publisher).count(),
        "scopes": db.query(models.PublisherScope).count(),
        "skipped": skipped,
    }
    logger.info(
        "backfill_publishers: %s credits, %s entities, %s skipped",
        credits_written,
        report["entities"],
        len(skipped),
    )
    return report


def _legacy_column_exists(db: Session, table_name: str, column: str) -> bool:
    """
    Whether a legacy string column is still physically present.

    Checked via information_schema rather than the ORM model, because Task 10
    deletes the Column(...) definitions in the same commit that adds this
    check - by the time this module is imported, the model classes no longer
    expose these attributes even when the database still carries the column
    (true for every real run of the drop migration, which checks before it
    drops). A missing column is treated as nothing to verify, not a failure.
    """
    row = db.execute(
        text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = :t AND column_name = :c"
        ),
        {"t": table_name, "c": column},
    ).first()
    return row is not None


def verify_backfill_lossless(db: Session) -> dict:
    """
    Prove the link tables already hold every name a legacy column has, before
    Task 10's migration drops that column for good.

    For each (media_type, column) in BACKFILL_MAP: read the legacy column's
    raw values straight from the database (not through the ORM - see
    `_legacy_column_exists`), rebuild what the link tables say for that
    role/field via `credit_names`/`tag_values`, and compare the two as sets of
    normalized names. Extra names on the link side are fine - a rerun or a
    manual addition can legitimately produce them. Only a name the legacy
    column had that the link tables are missing counts as a mismatch, because
    that is the one case where dropping the column would actually lose data.

    Returns {"checked": <rows with a non-empty legacy value>, "mismatches": [...]}.
    An empty `mismatches` list means the drop is provably lossless.
    """
    from app.utils.media_resolver import MEDIA_TABLES

    checked = 0
    mismatches: list[dict] = []

    for media_type, column, kind, key in BACKFILL_MAP:
        table_name = MEDIA_TABLES[media_type].model.__tablename__
        if not _legacy_column_exists(db, table_name, column):
            continue

        rows = db.execute(
            text(f'SELECT system_id, "{column}" AS raw FROM {table_name} '
                 f'WHERE "{column}" IS NOT NULL')
        ).fetchall()

        for row in rows:
            legacy_names = split_names(row.raw)
            if not legacy_names:
                continue
            checked += 1
            legacy_keys = {normalize_name(n) for n in legacy_names}

            if kind == "credit":
                current = credit_names(db, row.system_id, key)
            else:
                current = tag_values(db, row.system_id, key)
            current_keys = {normalize_name(n) for n in current}

            missing = legacy_keys - current_keys
            if missing:
                mismatches.append(
                    {
                        "media_type": media_type,
                        "entry_id": str(row.system_id),
                        "column": column,
                        "missing": sorted(missing),
                    }
                )

    logger.info(
        "verify_backfill_lossless: %s rows checked, %s mismatches",
        checked,
        len(mismatches),
    )
    return {"checked": checked, "mismatches": mismatches}


# ---------------------------------------------------------------------------
# Read path: legacy-named, comma-joined link values on the entry payload.
#
# The public pages (detail, library, statistics, cards) render an entry from
# ONE list or detail response. Before this redesign they read plain columns -
# `anime.studio`, `comic.era`. Dropping those columns silently blanked every
# one of those reads, because a missing attribute is not an error in JS.
#
# Rather than teach seventeen public pages to issue a second request per entry
# (an N+1 on a library page listing hundreds of rows), the entry payload keeps
# carrying those keys, now DERIVED from media_credit/media_tag instead of
# stored. The names are the legacy ones on purpose - `sheet_column_for` already
# owns that mapping for the Sheets export, the Add/Modify form state already
# uses them, and reusing it keeps one vocabulary at the API edge instead of two.
#
# These are READ-ONLY: they live on the *Response schemas only, never on the
# Create/Update bases, so a write that names them is still rejected rather
# than silently stored. Writes go through PUT /api/credits.
# ---------------------------------------------------------------------------


def legacy_link_fields(media_type: str) -> tuple[tuple[str, str, str], ...]:
    """
    (payload attribute, kind, role/field key) for one media type.

    kind is "credit" or "tag" - the two link tables are read separately.
    """
    out = [
        (sheet_column_for(media_type, role.key), "credit", role.key)
        for role in credit_roles_for(media_type)
    ]
    out += [
        (sheet_column_for(media_type, field.key), "tag", field.key)
        for field in tag_fields_for(media_type)
    ]
    return tuple(out)


def _link_rows_and_lookups(
    db: Session,
    media_type: str,
    entry_ids: list[UUID],
    hidden: OwnHiding = OwnHiding(),
):
    """
    One query each for the credit rows, tag rows, and the entities they
    reference (people, studios, publishers, options) for a batch of entries.

    Shared by `link_values_for_entries` and `attach_link_fields`'s
    `studio_refs` build, so having both read from the same batch costs no
    extra queries - five total regardless of how many entries are passed.

    A person, studio or publisher `hidden` hides is not loaded, so every
    reader of the lookups drops its credits as it drops a missing row.
    """
    if not entry_ids:
        return [], [], {}, {}, {}, {}

    credit_rows = (
        db.query(models.MediaCredit)
        .filter(
            models.MediaCredit.media_id.in_(entry_ids),
        )
        .order_by(models.MediaCredit.position)
        .all()
    )
    tag_rows = (
        db.query(models.MediaTag)
        .filter(
            models.MediaTag.media_id.in_(entry_ids),
        )
        .order_by(models.MediaTag.position)
        .all()
    )

    person_ids = {r.person_id for r in credit_rows if r.person_id}
    studio_ids = {r.studio_id for r in credit_rows if r.studio_id}
    publisher_ids = {r.publisher_id for r in credit_rows if r.publisher_id}
    option_ids = {r.option_id for r in tag_rows}

    # The row rather than just its display name: credit_refs need public_id
    # too, and this is the only query that loads these people.
    people = (
        {
            p.system_id: p
            for p in db.query(models.Person)
            # display_name reads the roles: a seiyuu's default differs.
            .options(selectinload(models.Person.roles))
            .filter(
                models.Person.system_id.in_(person_ids),
                ~hidden.condition(models.Person),
            )
            .all()
        }
        if person_ids
        else {}
    )
    studios = (
        {
            s.system_id: s
            for s in db.query(models.Studio)
            .filter(
                models.Studio.system_id.in_(studio_ids),
                ~hidden.condition(models.Studio),
            )
            .all()
        }
        if studio_ids
        else {}
    )
    publishers = (
        {
            p.system_id: p
            for p in db.query(models.Publisher)
            .filter(
                models.Publisher.system_id.in_(publisher_ids),
                ~hidden.condition(models.Publisher),
            )
            .all()
        }
        if publisher_ids
        else {}
    )
    options = (
        {
            o.system_id: o.value
            for o in db.query(models.SystemOption)
            .filter(models.SystemOption.system_id.in_(option_ids))
            .all()
        }
        if option_ids
        else {}
    )
    return credit_rows, tag_rows, people, studios, publishers, options


def _values_from_rows(
    entry_ids: list[UUID], credit_rows, tag_rows, people, studios, publishers,
    options,
) -> dict[UUID, dict[str, list[str]]]:
    out: dict[UUID, dict[str, list[str]]] = {eid: {} for eid in entry_ids}

    for row in credit_rows:
        if row.person_id:
            person = people.get(row.person_id)
            name = person.display_name if person else None
        elif row.studio_id:
            studio = studios.get(row.studio_id)
            name = studio.display_name if studio else None
        else:
            publisher = publishers.get(row.publisher_id)
            name = publisher.display_name if publisher else None
        if name is None or row.media_id not in out:
            continue
        out[row.media_id].setdefault(row.role, []).append(name)

    for row in tag_rows:
        value = options.get(row.option_id)
        if value is None or row.media_id not in out:
            continue
        out[row.media_id].setdefault(row.field, []).append(value)

    return out


def link_values_for_entries(
    db: Session, media_type: str, entry_ids: list[UUID]
) -> dict[UUID, dict[str, list[str]]]:
    """
    Every credit and tag for a batch of entries, in a fixed number of queries.

    Returns {entry_id: {role_or_field_key: [name, ...]}}. Five queries total
    regardless of how many entries are passed - `credit_names`/`tag_values`
    issue one query each and are fine for a single entry, but a list endpoint
    calling them per row is the N+1 this function exists to avoid.
    """
    if not entry_ids:
        return {}
    (
        credit_rows,
        tag_rows,
        people,
        studios,
        publishers,
        options,
    ) = _link_rows_and_lookups(db, media_type, entry_ids)
    return _values_from_rows(
        entry_ids, credit_rows, tag_rows, people, studios, publishers, options
    )


def attach_link_fields(db: Session, media_type: str, entries, viewer=None) -> None:
    """
    Set the legacy-named, comma-joined link attributes on ORM entries in place.

    Mirrors how `attach_plan_flag` decorates an entry with a value that is not
    a column of its own table; the response schema then reads it like any other
    attribute. Accepts one entry or a sequence.

    Every type also gets `credit_refs`: the same PERSON credit rows keyed by
    role, shaped as {system_id, display_name, label} so a detail page can link
    to the person - the legacy strings beside them carry no ids. Every type
    with a studio role (anime, anime-movie, game, h-game, hentai) additionally
    gets `studio_refs`, the studio half of the same idea; studio is a single
    role, so those need no role key.

    Both are built from the same batched `_link_rows_and_lookups` fetch as the
    rest of this function, so adding them costs no extra query - still five
    total, regardless of how many entries are passed.

    A person, studio or publisher rated above `viewer`'s access mode is left
    out of every one of these, names and refs alike: the entry stays visible
    and simply does not name them (shared_visibility.own_hiding). None, an internal caller, leaves
    nobody out.
    """
    # Imported here: shared_visibility reaches enforcement, which imports
    # this module.
    from app.services.rbac.shared_visibility import own_hiding

    if entries is None:
        return
    rows = list(entries) if isinstance(entries, (list, tuple)) else [entries]
    if not rows:
        return

    # Deliberately not `if not spec: return` any more: a media type with no
    # legacy link field of its own still has person credits to link to.
    spec = legacy_link_fields(media_type)

    entry_ids = [e.system_id for e in rows]
    (
        credit_rows,
        tag_rows,
        people,
        studios,
        publishers,
        options,
    ) = _link_rows_and_lookups(db, media_type, entry_ids, own_hiding(db, viewer))
    values = _values_from_rows(
        entry_ids, credit_rows, tag_rows, people, studios, publishers, options
    )

    credit_refs_by_entry: dict[UUID, dict[str, list[PersonRef]]] = {}
    for row in credit_rows:
        if not row.person_id:
            continue
        person = people.get(row.person_id)
        if person is None or not person.display_name:
            continue
        credit_refs_by_entry.setdefault(row.media_id, {}).setdefault(
            row.role, []
        ).append(
            PersonRef(
                system_id=row.person_id,
                public_id=person.public_id,
                display_name=person.display_name,
                label=credit_label(row.role, media_type),
            )
        )

    # Offered to every media type whose roles include studio - a game's
    # developer, a hentai's studio - the way publisher_refs is below, so a new
    # type gains it by declaring the role.
    wants_studio_refs = any(r.key == "studio" for r in credit_roles_for(media_type))
    studio_refs_by_entry: dict[UUID, list[StudioRef]] = {}
    if wants_studio_refs:
        for row in credit_rows:
            if row.role != "studio" or not row.studio_id:
                continue
            studio = studios.get(row.studio_id)
            if studio is None:
                continue
            studio_refs_by_entry.setdefault(row.media_id, []).append(
                StudioRef(
                    system_id=studio.system_id,
                    public_id=studio.public_id,
                    display_name=studio.display_name,
                )
            )

    # Same idea as studio_refs, for the third entity target. Offered to any
    # media type whose roles include a publisher, rather than to a hand-listed
    # pair, so a new type gains it by declaring the role.
    wants_publisher_refs = any(
        r.key == "publisher" for r in credit_roles_for(media_type)
    )
    publisher_refs_by_entry: dict[UUID, list[PublisherRef]] = {}
    if wants_publisher_refs:
        for row in credit_rows:
            if row.role != "publisher" or not row.publisher_id:
                continue
            publisher = publishers.get(row.publisher_id)
            if publisher is None:
                continue
            publisher_refs_by_entry.setdefault(row.media_id, []).append(
                PublisherRef(
                    system_id=publisher.system_id,
                    public_id=publisher.public_id,
                    display_name=publisher.display_name,
                    label=credit_label(row.role, media_type),
                )
            )

    for entry in rows:
        per_entry = values.get(entry.system_id, {})
        for attr, _kind, key in spec:
            names = per_entry.get(key) or []
            setattr(entry, attr, ", ".join(names) if names else None)
        entry.credit_refs = credit_refs_by_entry.get(entry.system_id, {})
        if wants_studio_refs:
            entry.studio_refs = studio_refs_by_entry.get(entry.system_id, [])
        if wants_publisher_refs:
            entry.publisher_refs = publisher_refs_by_entry.get(entry.system_id, [])


@dataclass(frozen=True)
class CreditSummary:
    """What a studio or publisher card shows beyond its own columns."""

    count: int = 0
    # Hyphenated media types of the visible credited entries, sorted and
    # distinct.
    media_types: list[str] = dataclass_field(default_factory=list)
    # True when one of media_types is a gated type.
    restricted: bool = False
    # The cover, and the focal point stored beside it, of the newest visible
    # credited entry that has one - the picture a company without a logo
    # shows. See display_logo.
    fallback_file: Optional[str] = None
    fallback_focus: Optional[str] = None

    def display_logo(
        self, logo_file: Optional[str], logo_focus: Optional[str]
    ) -> tuple[Optional[str], Optional[str]]:
        """(file, focus) to show: the company's own logo, else the fallback."""
        if logo_file:
            return logo_file, logo_focus
        return self.fallback_file, self.fallback_focus


def credit_summaries(
    db: Session,
    viewer,
    entity_ids: Sequence[UUID],
    fk_column,
) -> dict[UUID, CreditSummary]:
    """
    How many visible entries each of `entity_ids` is credited on, and in which
    media types, in one pass.

    `fk_column` is the media_credit column naming the entity - studio_id or
    publisher_id. People are summarised by entity_photos.person_media, which
    also walks character_casting and resolves a picture.

    Counting is per entity but VISIBILITY is resolved once for every pair in
    the page, because filter_visible_pairs is already a batch call - asking it
    per row is an N+1. Each entity's pairs are a set, so an entry crediting
    one studio under two roles counts once. The count and the media types come
    from the same visible pairs, so a card can never name a type its count
    leaves out.

    The fallback picture comes from the same visible pairs too, on the person
    rule (entity_photos.newest_covers): the cover of the newest visible
    credited entry that has one, ties in credit position order - so a hidden
    entry's cover is never shown.
    """
    # Imported here rather than at module scope: enforcement imports this
    # module for credit resolution, and a top-level import would close the
    # cycle (entity_photos imports enforcement).
    from app.services.domain.entity_photos import newest_covers
    from app.services.rbac.enforcement import filter_visible_pairs
    from app.services.rbac.gated_types import gated_types

    ids = list(entity_ids)
    if not ids:
        return {}

    rows = (
        db.query(fk_column, models.Media.media_type, models.MediaCredit.media_id)
        .join(models.Media, models.MediaCredit.media_id == models.Media.system_id)
        .filter(fk_column.in_(ids))
        .order_by(models.MediaCredit.position)
        .all()
    )

    # A dict as an ordered set: distinct pairs, in credit position order.
    by_entity: dict[UUID, dict] = {entity_id: {} for entity_id in ids}
    every_pair: set = set()
    for entity_id, media_type, entry_id in rows:
        if not media_type or not entry_id or entity_id not in by_entity:
            continue
        by_entity[entity_id][(media_type, entry_id)] = None
        every_pair.add((media_type, entry_id))

    visible = filter_visible_pairs(db, viewer, every_pair)
    gated = gated_types()
    shown_by_entity = {
        entity_id: [pair for pair in pairs if pair in visible]
        for entity_id, pairs in by_entity.items()
    }
    covers = newest_covers(db, shown_by_entity)
    out: dict[UUID, CreditSummary] = {}
    for entity_id, shown in shown_by_entity.items():
        media_types = sorted({media_type for media_type, _ in shown})
        fallback_file, fallback_focus = covers.get(entity_id, (None, None))
        out[entity_id] = CreditSummary(
            count=len(shown),
            media_types=media_types,
            restricted=bool(set(media_types) & gated),
            fallback_file=fallback_file,
            fallback_focus=fallback_focus,
        )
    return out


def credit_usage(db: Session, viewer) -> dict[str, dict]:
    """
    How many visible entries of each media type use each studio, publisher,
    person (per role) and vocabulary value - what the Add and Modify forms
    order their suggestions by, and the studio scope they filter on.

        {media_type: {"studio": {id: n}, "publisher": {id: n},
                      "person": {role: {id: n}}, "option": {id: n}}}

    A count is of ENTRIES, not rows: a studio credited twice on one entry
    counts once, and so does a vocabulary value two fields of one entry use.
    A person is counted per role, because a person picker is per role. A
    value no visible entry of a type uses is absent from that type rather
    than present as 0, so "in scope for this type" is "has a key here".

    Visibility is the credit_count rule (credit_summaries): an entry hidden by
    a content label is not counted, and a media type the viewer lacks the
    permission for is left out. Both are applied in SQL, so the answer is two
    GROUP BY queries - one over media_credit, one over media_tag - however
    many values there are. A person, studio or publisher rated above the
    viewer's access mode is absent,
    as it is from every suggestion list.
    """
    # Imported here for the cycle credit_summaries avoids.
    from app.services.rbac.enforcement import _hidden_by_label, hidden_label_ids
    from app.services.rbac.permissions import media_type_perm
    from app.services.rbac.shared_visibility import own_hiding
    from app.utils.media_resolver import MEDIA_TABLES

    allowed = [
        media_type
        for media_type in MEDIA_TABLES
        if viewer is None or viewer.has(media_type_perm(media_type))
    ]
    if not allowed:
        return {}
    hidden = hidden_label_ids(db, viewer) if viewer is not None else []

    def visible(query, entry_column):
        query = query.join(models.Media, entry_column == models.Media.system_id)
        query = query.filter(models.Media.media_type.in_(allowed))
        if hidden:
            query = query.filter(~_hidden_by_label(models.Media.system_id, hidden))
        return query

    # The role is a grouping key for people only: a company row groups under
    # NULL, so the same studio under two role keys is still one distinct
    # count of entries.
    credit = models.MediaCredit
    person_role = sa.case((credit.person_id.isnot(None), credit.role), else_=None)
    credit_keys = (
        models.Media.media_type,
        person_role,
        credit.person_id,
        credit.studio_id,
        credit.publisher_id,
    )
    credit_rows = (
        visible(
            db.query(*credit_keys, sa.func.count(sa.distinct(credit.media_id))),
            credit.media_id,
        )
        .group_by(*credit_keys)
        .all()
    )
    tag = models.MediaTag
    tag_rows = (
        visible(
            db.query(
                models.Media.media_type,
                tag.option_id,
                sa.func.count(sa.distinct(tag.media_id)),
            ),
            tag.media_id,
        )
        .group_by(models.Media.media_type, tag.option_id)
        .all()
    )

    out: dict[str, dict] = {}

    def bucket(media_type: str) -> dict:
        return out.setdefault(
            media_type, {"studio": {}, "publisher": {}, "person": {}, "option": {}}
        )

    unseen = own_hiding(db, viewer)
    rated_out: set = set()
    if unseen:
        for model in (models.Person, models.Studio, models.Publisher):
            rated_out |= {
                system_id
                for (system_id,) in db.query(model.system_id).filter(
                    unseen.condition(model)
                )
            }

    for media_type, role, person_id, studio_id, publisher_id, count in credit_rows:
        if {person_id, studio_id, publisher_id} & rated_out:
            continue
        if person_id is not None:
            bucket(media_type)["person"].setdefault(role, {})[str(person_id)] = count
        elif studio_id is not None:
            bucket(media_type)["studio"][str(studio_id)] = count
        elif publisher_id is not None:
            bucket(media_type)["publisher"][str(publisher_id)] = count
    for media_type, option_id, count in tag_rows:
        bucket(media_type)["option"][str(option_id)] = count
    return out
