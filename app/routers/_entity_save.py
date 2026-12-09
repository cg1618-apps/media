"""
What a studio's, publisher's, person's or character's Add and Modify save
shares (D5): the request body - the record's write schema plus the editor's
rating and the logo or photo picked before the record existed - the writing
of those extras inside the record's one commit, and, for a studio, publisher
or person, the refusal of a name already known.

A typed name in a media entry's credit field is find-or-create (R11); the
record's own Add is not: a studio, publisher or person whose first name is
already known is refused, naming the existing record, and the page links to
it.
"""

from typing import Optional

from fastapi import HTTPException
from pydantic import create_model
from sqlalchemy.orm import Session

from app.schemas.record_save import EntitySaveExtras
from app.services.domain.peer_relation import write_related
from app.services.domain.record_save import attach_saved_image, write_record_rating
from app.services.rbac.shared_visibility import apply_shared_visibility
from app.utils.name_normalize import names_of, normalize_name

NAME_FIELDS = ("name_en", "name_cn", "name_jp", "name_alt")

# The image library's owner type for each entity's rating owner type.
IMAGE_OWNERS = {
    "studio": "studio",
    "publisher": "publisher",
    "person": "staff",
    "character": "character",
}


def entity_save_body(schema):
    """The Add or Modify request of an entity: `schema` plus EntitySaveExtras."""
    return create_model(f"{schema.__name__}Save", __base__=(schema, EntitySaveExtras))


def first_name(names) -> str:
    """The record's first name - EN, CN, JP, then the first Alt piece -
    from a payload model or a {column: value} dict."""
    return next(iter(names_of(names, NAME_FIELDS)), "")


def known_records(db: Session, model, name: str, viewer=None) -> list:
    """
    The records of `model` answering to `name`, ignoring case, width and
    spacing (normalize_name), on any of their names - each Alt piece on its
    own. With a viewer, only the records it may see.
    """
    key = normalize_name(name or "")
    if not key:
        return []
    query = db.query(model)
    if viewer is not None:
        query = apply_shared_visibility(query, model, db, viewer)
    fields = getattr(model, "_name_fields", None) or list(NAME_FIELDS)
    return [
        row
        for row in query.all()
        if any(normalize_name(n) == key for n in names_of(row, fields))
    ]


def refuse_known_name(db: Session, model, payload, noun: str) -> None:
    """422 when the record's first name is already known, naming the record
    it belongs to. Nothing has been written."""
    name = first_name(payload)
    found = known_records(db, model, name)
    if found:
        clash = ", ".join(
            f"{row.display_name or name} (#{row.public_id})" for row in found
        )
        raise HTTPException(
            status_code=422,
            detail=f'Not saved: a {noun} named "{name}" already exists: {clash}.',
        )


def name_matches(db: Session, model, names: dict, viewer) -> list[dict]:
    """The Add page's check: the visible records the form's first name
    already belongs to, for the page to link to."""
    return [
        {"system_id": row.system_id, "public_id": row.public_id, "name": row.display_name}
        for row in known_records(db, model, first_name(names), viewer)
    ]


def write_entity_extras(
    db: Session,
    viewer,
    owner_type: str,
    record_id,
    extras: Optional[EntitySaveExtras],
) -> None:
    """The editor's rating of the record, the image picked before it
    existed and (studio, publisher) the related list, inside the record's
    save. Nothing is committed."""
    if extras is None:
        return
    write_record_rating(db, viewer, owner_type, record_id, extras.rating)
    write_related(db, viewer, owner_type, record_id, extras.related)
    attach_saved_image(db, viewer, extras.image_id, IMAGE_OWNERS[owner_type], record_id)
