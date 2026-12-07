"""
Which shared records a viewer may see.

A shared record is one that entries point at rather than one that belongs to
an entry: a person, a character, a studio, a publisher, a vocabulary value
(`system_option`). Every one of them is hidden by what it is connected to:

    A shared record is hidden when it has at least one connection and every
    connection it has is hidden. A record with no connections at all stays
    visible.

A connection is one of three things:

  appearance   a row placing the record on an entry - a `media_credit`, a
               `character_casting`, a `media_tag`, a `media_source` naming a
               vocabulary value (Bahamut as a main source). Hidden when the
               ENTRY is label-hidden, by its own label or its franchise's. A media-type
               permission gap does NOT hide an appearance: a guest lacking
               `media_type.game` still sees a person credited only on games.
  scope        a row declaring which media types the record belongs to - a
               `person_role`, a `publisher_scope`, a `system_option_scope`.
               Only a scope naming a GATED type (`gated_types.py`) is a
               connection, and it is hidden when the viewer cannot see that
               type. For people and publishers a scope naming an ordinary
               type is not a connection at all: it would otherwise keep
               visible every person whose only credits are hidden, since
               every credit writes a matching role. A vocabulary value's
               ordinary scope IS one, and always visible (`Scope.ordinary`):
               an admin offered that value on that type, and Bahamut, scoped
               to anime and hentai, must stay in the anime picker of a
               session that cannot see hentai before any anime uses it.

  declared     a vocabulary value's own category, when every tag field using
               that category serves gated types only (the h-comic genres).
               The code declares it, so no row is needed: a value created
               with no scope is still connected to - and hidden with - the
               type. See DeclaredScope.

So crediting somebody on a visible entry reveals them, and removing that
credit hides them again; nothing is stored, and nothing needs remembering.

A person, a studio and a publisher also carry a CONTENT RATING of their own
(app/utils/content_rating.py), and the full rule for them is:

    A record is hidden when its content rating is above the viewer's active
    access mode, OR when the connection rule above hides it.

None of them carries content labels: a rating and the connection rule
already hide them.

The rating only ever hides; it never reveals what the connections hide, and
it does not cascade to the entries the record is credited on. No role is
exempt, as no role is exempt from a content label: an admin in a narrow mode
is narrowed. A viewer with no resolved mode is treated as `safe`, so it sees
only `normal` records. A character and a vocabulary value carry no rating. Because a person credited on a
visible entry is no longer visible by construction, every reader that names
people, studios or publishers on something else's page - an entry's credits
and cast, a character's seiyuu - leaves out the ones `own_hiding` hides, and
every writer that replaces such a list wholesale keeps them
(credits.replace_credit_targets' `keep`, casting.replace_casting's `keep`).

Everything is one SQL condition, built by `_hidden_condition`, applied as a
filter on list and search queries and as a one-row probe on detail routes -
the same reason `enforcement.py` works in SQL: filtering after a LIMIT would
shrink pages.

The connection tables are ALIASED inside the condition. A caller's query may
already join one of them (the person list joins `person_role` to filter by
role), and an unaliased EXISTS over the same table would silently correlate
to the caller's row instead of scanning its own.
"""

from dataclasses import dataclass
from typing import Iterable, Optional, Union
from uuid import UUID

import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy.orm import Query, Session, aliased

from app import models
from app.services.rbac.enforcement import _hidden_by_label, hidden_label_ids
from app.services.rbac.gated_types import (
    gated_tag_categories,
    gated_types,
    hidden_gated_types,
)
from app.services.rbac.own_hiding import OwnHiding
from app.services.rbac.seed_modes import MODE_SAFE, mode_rank
from app.utils.content_rating import CONTENT_RATINGS, RATING_LOWEST_MODE


@dataclass(frozen=True)
class Appearance:
    """A row placing the record on an entry."""

    table: type
    record_column: str  # the column naming the shared record
    entry_column: str  # the column naming the entry (a media.system_id)


@dataclass(frozen=True)
class Scope:
    """
    A row naming a media type the record belongs to. `ordinary` makes a scope
    naming an ordinary type a visible connection; without it only gated
    scopes count (see the module docstring).
    """

    table: type
    record_column: str
    scope_column: str
    ordinary: bool = False


@dataclass(frozen=True)
class DeclaredScope:
    """
    A column on the record itself whose value the CODE declares as serving
    some media types - a vocabulary value's `category`, whose tag fields name
    them. Only a value serving gated types alone is a connection
    (gated_types.gated_tag_categories), so the shared Official Source
    vocabulary is untouched while every H Genre value is connected to h-comic
    whatever scope rows it has, or has not, been given.
    """

    record_column: str


Connection = Union[Appearance, Scope, DeclaredScope]

# Every shared record, and every way it can be connected. A person's castings
# count as appearances because a seiyuu is credited through
# character_casting_voice rather than media_credit (credit_roles.CreditRole.credited_via) - the same
# two stores credit_count and /entries already read.
CONNECTIONS: dict[type, tuple[Connection, ...]] = {
    models.Person: (
        Appearance(models.MediaCredit, "person_id", "media_id"),
        Appearance(models.CharacterCastingVoice, "person_id", "entry_id"),
        Scope(models.PersonRole, "person_id", "scope"),
    ),
    models.Character: (
        Appearance(models.CharacterCasting, "character_id", "entry_id"),
    ),
    models.Studio: (Appearance(models.MediaCredit, "studio_id", "media_id"),),
    models.Publisher: (
        Appearance(models.MediaCredit, "publisher_id", "media_id"),
        Scope(models.PublisherScope, "publisher_id", "scope"),
    ),
    models.SystemOption: (
        Appearance(models.MediaTag, "option_id", "media_id"),
        Appearance(models.MediaSource, "option_id", "media_id"),
        Scope(models.SystemOptionScope, "option_id", "scope", ordinary=True),
        DeclaredScope("category"),
    ),
}

# The cover owners that are shared records, keyed as image_manager.COVER_OWNERS
# and images.ATTACHABLE_OWNERS spell them. `staff` is Person.
ENTITY_OWNER_MODELS: dict[str, type] = {
    "staff": models.Person,
    "character": models.Character,
    "publisher": models.Publisher,
    "studio": models.Studio,
}

# The shared records that carry a content_rating column of their own.
RATED_MODELS: frozenset[type] = frozenset(
    {models.Person, models.Studio, models.Publisher}
)

# A character identity is not a shared record of its own: it is seen exactly
# when its character is. Kept out of ENTITY_OWNER_MODELS on purpose - that
# map's contract is "the model whose own appearances decide visibility".
IDENTITY_OWNER = "character-identity"


def hidden_ratings(viewer) -> frozenset[str]:
    """
    The content ratings `viewer` may not see: those whose lowest mode ranks
    above its active mode. Read off the viewer alone, so cover_viewer's
    cached viewer answers it as a fresh one does.

    None - an internal call - hides nothing, as everywhere in this module. A
    viewer whose mode did not resolve (GUEST_FALLBACK, an unknown key) is
    `safe`: fail-closed, it sees `normal` alone.
    """
    if viewer is None:
        return frozenset()
    rank = mode_rank(getattr(viewer, "mode_key", None) or "")
    if rank is None:
        rank = mode_rank(MODE_SAFE)
    return frozenset(
        rating
        for rating in CONTENT_RATINGS
        if mode_rank(RATING_LOWEST_MODE[rating]) > rank
    )


def own_hiding(db: Session, viewer) -> OwnHiding:
    """
    The viewer's OwnHiding: hidden_ratings. None - an internal call - hides
    nothing. `db` is unused; it keeps the signature every caller passes.
    """
    if viewer is None:
        return OwnHiding()
    return OwnHiding(hidden_ratings(viewer))


@dataclass(frozen=True)
class _Hiding:
    """What one viewer cannot see, resolved once per request."""

    hidden_labels: list[UUID]
    hidden_types: frozenset[str]
    hidden_ratings: frozenset[str] = frozenset()

    def __bool__(self) -> bool:
        return bool(self.hidden_labels or self.hidden_types or self.hidden_ratings)


def _hiding(db: Session, viewer) -> _Hiding:
    if viewer is None:
        return _Hiding([], frozenset())
    hidden = hidden_label_ids(db, viewer)
    ratings = hidden_ratings(viewer)
    # Precomputed alongside hidden_labels by cover_viewer.py.
    precomputed = getattr(viewer, "hidden_gated", None)
    if precomputed is not None:
        return _Hiding(hidden, precomputed, ratings)
    return _Hiding(hidden, hidden_gated_types(db, hidden), ratings)


def _hidden_condition(model, hiding: _Hiding):
    """
    "This record is rated above the viewer's mode, or it has a connection
    and none of its connections is visible", correlated on `model.system_id`.
    """
    condition = _hidden_by_connections(model, hiding)
    if model in RATED_MODELS and hiding.hidden_ratings:
        rated_out = model.content_rating.in_(sorted(hiding.hidden_ratings))
        condition = sa.or_(rated_out, condition)
    return condition


def _hidden_by_connections(model, hiding: _Hiding):
    """The connection rule alone - see the module docstring."""
    record_id = model.system_id
    gated = gated_types()
    visible_types = gated - hiding.hidden_types
    any_connection = []
    visible_connection = []
    for connection in CONNECTIONS[model]:
        if isinstance(connection, DeclaredScope):
            served = gated_tag_categories()
            if not served:
                continue
            column = getattr(model, connection.record_column)
            any_connection.append(column.in_(list(served)))
            seen = [value for value, types in served.items() if types & visible_types]
            if seen:
                visible_connection.append(column.in_(seen))
            continue
        table = aliased(connection.table)
        owns = getattr(table, connection.record_column) == record_id
        if isinstance(connection, Appearance):
            entry_id = getattr(table, connection.entry_column)
            any_connection.append(sa.exists().where(owns))
            if hiding.hidden_labels:
                visible_connection.append(
                    sa.exists().where(
                        owns, ~_hidden_by_label(entry_id, hiding.hidden_labels)
                    )
                )
            else:
                visible_connection.append(sa.exists().where(owns))
            continue
        if not gated:
            continue
        scope = getattr(table, connection.scope_column)
        any_connection.append(sa.exists().where(owns, scope.in_(gated)))
        if visible_types:
            visible_connection.append(
                sa.exists().where(owns, scope.in_(visible_types))
            )
        if connection.ordinary:
            visible_connection.append(sa.exists().where(owns, scope.notin_(gated)))
    condition = sa.or_(*any_connection)
    if visible_connection:
        condition = sa.and_(condition, ~sa.or_(*visible_connection))
    return condition


def apply_shared_visibility(query: Query, model, db: Session, viewer) -> Query:
    """Narrow a query over one shared-record model to what `viewer` may see."""
    hiding = _hiding(db, viewer)
    if not hiding:
        return query
    return query.filter(~_hidden_condition(model, hiding))


def shared_record_visible(db: Session, viewer, model, record_id) -> bool:
    """
    Whether one shared record may be seen. Callers 404 in the words they
    already use for missing, so a hidden record answers exactly as an absent
    one.
    """
    if record_id is None:
        return True
    hiding = _hiding(db, viewer)
    if not hiding:
        return True
    return (
        db.query(model.system_id)
        .filter(model.system_id == record_id, _hidden_condition(model, hiding))
        .first()
        is None
    )


def hidden_record_ids(db: Session, viewer, model, record_ids: Iterable) -> set:
    """The ids among `record_ids` of one shared-record model hidden from
    `viewer`, in one query. An id naming no row is not hidden."""
    ids = {record_id for record_id in record_ids if record_id is not None}
    if not ids:
        return set()
    hiding = _hiding(db, viewer)
    if not hiding:
        return set()
    return {
        system_id
        for (system_id,) in db.query(model.system_id).filter(
            model.system_id.in_(ids), _hidden_condition(model, hiding)
        )
    }


def identity_visible(db: Session, viewer, identity_id) -> bool:
    """Whether `viewer` may see this identity - i.e. its character."""
    character_id = (
        db.query(models.CharacterIdentity.character_id)
        .filter(models.CharacterIdentity.system_id == identity_id)
        .scalar()
    )
    if character_id is None:
        return False
    return shared_record_visible(db, viewer, models.Character, character_id)


# The view gate an entity answers to, as its own page does: one per entity
# kind (the keys of media_resolver.ENTITY_TABLES), an identity reading as its
# character.
ENTITY_VIEW_KEY: dict[str, str] = {
    "studio": "studio",
    "publisher": "publisher",
    "person": "person",
    "character": "character",
    "identity": "character",
}


def entity_visible(db: Session, viewer, entity_type: str, entity_id) -> bool:
    """
    Whether one entity (studio, publisher, person, character, identity) may
    be seen, as its own page answers: it exists, the viewer holds its view
    gate, and the record is visible. An entity that does not exist is not.

    An identity is not a shared record of its own - it has no connections for
    shared_record_visible to read - so it is seen exactly when its character
    is (identity_visible), as its own page and its photo are.
    """
    from app.services.rbac.permissions import view_perm
    from app.utils.media_resolver import ENTITY_TABLES

    ref = ENTITY_TABLES[entity_type]
    if db.get(ref.model, entity_id) is None:
        return False
    if viewer is not None and not viewer.has(view_perm(ENTITY_VIEW_KEY[entity_type])):
        return False
    if entity_type == "identity":
        return identity_visible(db, viewer, entity_id)
    return shared_record_visible(db, viewer, ref.model, entity_id)


def require_visible_shared(
    db: Session, viewer, model, record_id, detail: str
) -> None:
    """shared_record_visible, raising the caller's own 404 on False."""
    if not shared_record_visible(db, viewer, model, record_id):
        raise HTTPException(status_code=404, detail=detail)


def hidden_scopes(db: Session, viewer) -> frozenset[str]:
    """
    The scope values a viewer may not see: the gated types it cannot see.

    A visible record omits its hidden connections, and for a scope row that
    means leaving the value out of the record's `roles` / `scopes` list - the
    list would otherwise name the very type being hidden. The writers that
    replace those lists wholesale keep these rows, so a narrowed editor
    saving a form it could only partly see does not delete what it was never
    shown.
    """
    if viewer is None or not gated_types():
        return frozenset()
    return _hiding(db, viewer).hidden_types


def without_hidden_scopes(values: Iterable, hidden: frozenset[str], attr: Optional[str] = None):
    """`values` minus those naming a hidden scope. `attr` reads the scope off a row."""
    if not hidden:
        return list(values)
    return [
        value
        for value in values
        if (getattr(value, attr) if attr else value) not in hidden
    ]
