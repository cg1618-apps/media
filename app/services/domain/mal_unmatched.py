"""
MAL names not matched (D2): the studios, authors and illustrators a MAL fetch
named that matched no studio or person, or several by name (R11).

A MAL fetch never creates a studio or a person: fill_mal_credits matches each
name by MAL id, then by name, and what it cannot match is held here
(`hold`), one row per media entry, role and MAL spelling. The Control Center
review lists them grouped None found / Several found, and settles each one:

- **Link to existing** - the chosen studio or person gets MAL's id and link,
  and MAL's spelling in its Alt name when it is none of its names;
- **Create** - a new studio or person named as R11 names one created from a
  credit, carrying MAL's id and link.

Either way the studio or person is added to the media entry's role unless it
is already credited there, beside the credits the role holds (never removed),
and the row goes. A later fetch that finds the studio or
person releases the row too (`release`). Nothing here is logged.

The table (`mal_unmatched_name`) is local to the machine: it is not a sheet
tab, and the next Fill holds the names again wherever they are still
unmatched.
"""

from __future__ import annotations

from typing import Optional
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models
from app.services.domain.credits import (
    _TARGET_COLUMNS,
    MalMatch,
    _add_alt_spelling,
    _credited_entities,
    _ensure_person_role,
    _mal_person_names,
    _new_person,
    book_type_of,
    mal_item_spelling,
)
from app.services.domain.display_name import title_sort_key
from app.services.rbac.gated_types import unseeable_gated_types
from app.utils.credit_roles import CREDIT_ROLES, credit_label

NONE_FOUND = "none"
SEVERAL_FOUND = "several"


class UnmatchedNameNotFound(LookupError):
    """No held row with this id, or one the viewer may not see."""


class UnmatchedNameConflict(ValueError):
    """The link or create cannot be made as asked; the message says why."""


def _model(role: str):
    return models.Studio if CREDIT_ROLES[role].target == "studio" else models.Person


# ---------------------------------------------------------------------------
# Held by the fetch
# ---------------------------------------------------------------------------


def hold(db: Session, media_id: UUID, role: str, item: dict, match: MalMatch) -> None:
    """Hold one MAL item the fetch could not match: a new row, or the
    existing one for the same media entry, role and spelling brought up to
    date (its kind and candidates may have changed since)."""
    spelling = mal_item_spelling(item)
    if not spelling:
        return
    row = (
        db.query(models.MalUnmatchedName)
        .filter_by(media_id=media_id, role=role, mal_name=spelling)
        .first()
    )
    if row is None:
        row = models.MalUnmatchedName(media_id=media_id, role=role, mal_name=spelling)
        db.add(row)
    row.kind = match.kind
    row.mal_id = item.get("mal_id")
    row.mal_link = item.get("url")
    row.candidate_ids = (
        [str(c.system_id) for c in match.candidates] if match.kind == SEVERAL_FOUND else None
    )
    db.flush()


def release(db: Session, media_id: UUID, role: str, item: dict) -> None:
    """A later fetch found the studio or person: the row held for it goes."""
    query = db.query(models.MalUnmatchedName).filter_by(media_id=media_id, role=role)
    spelling = mal_item_spelling(item)
    held = [
        row for row in query
        if row.mal_name == spelling or (item.get("mal_id") and row.mal_id == item.get("mal_id"))
    ]
    for row in held:
        db.delete(row)
    if held:
        db.flush()


# ---------------------------------------------------------------------------
# The review
# ---------------------------------------------------------------------------


def _visible_rows(db: Session, viewer: Optional[object]):
    """Every held row with its media entry, leaving out a gated type's rows
    for a viewer whose mode cannot see the type."""
    hidden = unseeable_gated_types(db, viewer)
    query = db.query(models.MalUnmatchedName, models.Media).join(
        models.Media, models.Media.system_id == models.MalUnmatchedName.media_id
    )
    if hidden:
        query = query.filter(models.Media.media_type.notin_(list(hidden)))
    return query.all()


def _entity(row) -> dict:
    return {"system_id": str(row.system_id), "public_id": row.public_id, "name": row.display_name}


def _as_dict(db: Session, row: models.MalUnmatchedName, media: models.Media) -> dict:
    target = CREDIT_ROLES[row.role].target
    candidates = []
    if row.candidate_ids:
        model = _model(row.role)
        found = {
            str(c.system_id): c
            for c in db.query(model).filter(
                model.system_id.in_([UUID(i) for i in row.candidate_ids])
            )
        }
        candidates = [_entity(found[i]) for i in row.candidate_ids if i in found]
    return {
        "id": str(row.system_id),
        "mal_name": row.mal_name,
        "mal_id": row.mal_id,
        "mal_link": row.mal_link,
        "role": row.role,
        "role_label": credit_label(row.role, media.media_type),
        "target": target,
        "media": {
            "system_id": str(media.system_id),
            "public_id": media.public_id,
            "media_type": media.media_type,
            "name": media.display_name,
        },
        "candidates": candidates,
    }


def find_mal_names_not_matched(db: Session, viewer: Optional[object] = None) -> dict:
    """
    `{count, none_found: [...], several_found: [...]}`: every held name the
    viewer may see, grouped, each sorted by media entry and then MAL's name.
    A None viewer sees every row - what Calculate & Review counts with.
    """
    held = sorted(
        _visible_rows(db, viewer),
        key=lambda pair: (title_sort_key(pair[1].display_name), pair[0].mal_name.casefold()),
    )
    by_kind = {NONE_FOUND: [], SEVERAL_FOUND: []}
    for row, media in held:
        by_kind[row.kind].append(_as_dict(db, row, media))
    return {
        "count": len(held),
        "none_found": by_kind[NONE_FOUND],
        "several_found": by_kind[SEVERAL_FOUND],
    }


def mal_names_not_matched_counts(db: Session, viewer: Optional[object] = None) -> dict:
    """`{count, none_found, several_found}` as numbers only."""
    kinds = [row.kind for row, _ in _visible_rows(db, viewer)]
    return {
        "count": len(kinds),
        "none_found": kinds.count(NONE_FOUND),
        "several_found": kinds.count(SEVERAL_FOUND),
    }


def _held(db: Session, row_id: UUID, viewer: Optional[object]):
    for row, media in _visible_rows(db, viewer):
        if row.system_id == row_id:
            return row, media
    raise UnmatchedNameNotFound(f"No MAL name not matched with id {row_id}")


def _credit_and_settle(db: Session, row, media, entity) -> bool:
    """Add `entity` to the media entry's role unless it is already credited
    there - beside whatever the role holds, which is never removed - then
    drop the row. True when the credit was written."""
    credited = _credited_entities(db, row.media_id, row.role)
    written = all(c.system_id != entity.system_id for c in credited)
    if written:
        column = _TARGET_COLUMNS[CREDIT_ROLES[row.role].target]
        last = (
            db.query(func.max(models.MediaCredit.position))
            .filter_by(media_id=row.media_id, role=row.role)
            .scalar()
        )
        db.add(models.MediaCredit(
            media_id=row.media_id, role=row.role,
            position=0 if last is None else last + 1,
            **{column: entity.system_id},
        ))
    db.delete(row)
    db.flush()
    return written


def link_to_existing(
    db: Session, row_id: UUID, target_id: UUID, viewer: Optional[object] = None
) -> dict:
    """
    Link a held name to an existing studio or person: it gets MAL's id and
    link, and MAL's spelling in its Alt name when that is none of its names;
    a person also gets the role on the media type. Refused when it already
    carries a different MAL id, or when another row holds this one.
    """
    row, media = _held(db, row_id, viewer)
    model = _model(row.role)
    entity = db.get(model, target_id)
    if entity is None:
        raise UnmatchedNameNotFound(f"No {model.__name__.lower()} with id {target_id}")
    if row.mal_id:
        if entity.mal_id and entity.mal_id != row.mal_id:
            raise UnmatchedNameConflict(
                f"{entity.display_name} already carries MAL id {entity.mal_id}."
            )
        holder = (
            db.query(model)
            .filter(model.mal_id == row.mal_id, model.system_id != entity.system_id)
            .first()
        )
        if holder is not None:
            raise UnmatchedNameConflict(
                f"MAL id {row.mal_id} is already held by {holder.display_name}."
            )
        entity.mal_id = row.mal_id
    if row.mal_link:
        entity.mal_link = row.mal_link
    spelling = (
        _mal_person_names(row.mal_name)[0] if model is models.Person else row.mal_name
    )
    _add_alt_spelling(entity, spelling)
    if model is models.Person:
        _ensure_person_role(db, entity, row.role, media.media_type)
    credited = _credit_and_settle(db, row, media, entity)
    return {"status": "success", "entity": _entity(entity), "credited": credited}


def create_from(db: Session, row_id: UUID, viewer: Optional[object] = None) -> dict:
    """
    Create the studio or person a held name names, as R11 names one created
    from a credit - a studio under MAL's name in EN, a person under the
    western-order name in the column name_slot_for picks - with MAL's id and
    link. Refused when a row already holds the MAL id: link to it instead.
    """
    row, media = _held(db, row_id, viewer)
    model = _model(row.role)
    if row.mal_id:
        holder = db.query(model).filter(model.mal_id == row.mal_id).first()
        if holder is not None:
            raise UnmatchedNameConflict(
                f"MAL id {row.mal_id} is already held by {holder.display_name}; link to it."
            )
    if model is models.Studio:
        entity = models.Studio(name_en=row.mal_name, mal_id=row.mal_id, mal_link=row.mal_link)
        db.add(entity)
        db.flush()
    else:
        entity = _new_person(
            db, _mal_person_names(row.mal_name)[0], role=row.role, scope=media.media_type,
            book_type=book_type_of(db, media.media_type, row.media_id),
            mal_id=row.mal_id, mal_link=row.mal_link,
        )
        _ensure_person_role(db, entity, row.role, media.media_type)
    credited = _credit_and_settle(db, row, media, entity)
    return {"status": "success", "entity": _entity(entity), "credited": credited}
