"""
The parts of a record's save that are not its own columns: the editor's
rating (and a group's expectation), the image picked before the record
existed, the 待補充 mark, and a media entry's credits and tags.

Every Add and Modify save - media entry, entity, group - is one request and
one commit (D5): the router writes the record, then calls these, then writes
the content labels last and commits once. Nothing here commits, so a refusal
raised by any of them (a 422 with a plain message, or a 401 for a part the
editor may not write) leaves nothing saved.
"""

from typing import Dict, List, Optional
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app import models
from app.schemas.record_save import NeedsWorkSave, RatingWrite
from app.services.domain import credits as credits_service
from app.services.domain import needs_work as needs_work_service
from app.services.domain.image_attachments import attach_image_row
from app.services.domain.label_tags import LABEL_FIELD, apply_tag_write
from app.services.domain.sources import (
    EXCLUSIVE_SOURCE_FIELD,
    EXCLUSIVE_SOURCE_TYPES,
    exclusive_source_problem,
)
from app.services.domain.user_rating import EXPECTATION_FIELDS, write_rating
from app.services.rbac.permissions import (
    PERM_MANAGE_IMAGES,
    PERM_MANAGE_REQUESTS,
    PERM_SELF_LIST,
)
from app.services.rbac.shared_visibility import own_hiding
from app.utils.credit_roles import (
    COMMON_OPTION_SCOPES,
    TAG_FIELDS,
    credit_roles_for,
    tag_fields_for,
)
from app.utils.source_fields import PLATFORM_CATEGORY, SERIALIZATION_CATEGORY

# Tag fields that take one value at most.
SINGLE_VALUED_TAGS = frozenset({"exclusive_source"})

# Vocabularies whose new values a save creates with no scope, as Fill and
# Pull do: the platform lists are shared by every type that shows a source,
# and the exclusive platform is a fixed family list.
UNSCOPED_NEW_VALUE_CATEGORIES = frozenset(
    {PLATFORM_CATEGORY, SERIALIZATION_CATEGORY, "Exclusive Platform"}
)


def _require(viewer, permission: str) -> None:
    """401, the one refusal shape the SPA knows, for a part of the save the
    editor may not write on its own route either."""
    if viewer is None or not viewer.has(permission):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials or insufficient permissions",
            headers={"WWW-Authenticate": "Bearer"},
        )


def write_record_rating(
    db: Session, viewer, owner_type: str, owner_id: UUID, rating: Optional[RatingWrite]
) -> None:
    """The editor's own rating - and a group's expectation - of the record
    being saved. Only the keys sent are written; nothing sent writes nothing."""
    if rating is None:
        return
    changes = rating.model_dump(exclude_unset=True)
    if not changes:
        return
    _require(viewer, PERM_SELF_LIST)
    if "expectation" in changes and owner_type not in EXPECTATION_FIELDS:
        raise HTTPException(
            status_code=422,
            detail=f"A {owner_type} has no expectation; only a collection, "
            "franchise or series does.",
        )
    write_rating(db, viewer.user_id, owner_type, owner_id, changes)


def attach_saved_image(
    db: Session,
    viewer,
    image_id: Optional[UUID],
    owner_type: str,
    owner_id: UUID,
    role: str = "cover",
) -> None:
    """An image picked on an Add form before its record existed, attached
    now that the record has an id."""
    if image_id is None:
        return
    _require(viewer, PERM_MANAGE_IMAGES)
    image = db.get(models.Image, image_id)
    if image is None:
        raise HTTPException(status_code=422, detail="The picked image no longer exists.")
    attach_image_row(db, image, owner_type, owner_id, role)


def write_needs_work_mark(
    db: Session, viewer, owner_type: str, owner_id: UUID, mark: Optional[NeedsWorkSave]
) -> None:
    """The 待補充 mark the form holds: set with its note, or cleared. Not
    sent, nothing changes."""
    if mark is None:
        return
    _require(viewer, PERM_MANAGE_REQUESTS)
    if mark.flagged:
        needs_work_service.set_mark(db, owner_type, owner_id, mark.note, commit=False)
    else:
        needs_work_service.clear_mark(db, owner_type, owner_id, commit=False)


def _new_value_scopes(category: str, media_type: str) -> list[str]:
    if category in COMMON_OPTION_SCOPES:
        return list(COMMON_OPTION_SCOPES[category])
    if category in UNSCOPED_NEW_VALUE_CATEGORIES:
        return []
    return [media_type]


def add_new_tag_values(
    db: Session, media_type: str, tags: Dict[str, List[str]]
) -> None:
    """
    A tag value typed on the form that its vocabulary does not hold yet is
    added to it before the tags are written: offered on this media type
    (a common option on its category's types; a platform value everywhere),
    as the Add and Modify pages offer what they create. A value held but
    scoped to other types only is widened to this one - additive, never
    narrowing an unscoped option, which is offered everywhere already.
    """
    for field, values in tags.items():
        category = TAG_FIELDS[field].category
        held = {
            credits_service.normalize_name(o.value): o
            for o in db.query(models.SystemOption).filter_by(category=category).all()
        }
        wanted = _new_value_scopes(category, media_type)
        for value in values:
            key = credits_service.normalize_name(value)
            if not key:
                continue
            option = held.get(key)
            if option is None:
                option = models.SystemOption(category=category, value=value.strip())
                option.scopes = [models.SystemOptionScope(scope=s) for s in wanted]
                db.add(option)
                held[key] = option
            elif option.scopes:
                scoped = {s.scope for s in option.scopes}
                option.scopes.extend(
                    models.SystemOptionScope(scope=s) for s in wanted if s not in scoped
                )
    db.flush()


def write_credits_and_tags(
    db: Session,
    viewer,
    media_type: str,
    entry_id: UUID,
    credits: Optional[Dict[str, List[str]]],
    tags: Optional[Dict[str, List[str]]],
) -> None:
    """
    Replace the roles and fields named, and only those: a role absent is left
    alone, one present with an empty list is cleared.

    A typed person, studio or publisher name no record answers to is created
    (resolve_person / resolve_studio / resolve_publisher); one several
    answer to raises AmbiguousNameError, a 422. A tag value the vocabulary
    lacks is added first (add_new_tag_values). A credit naming a record the
    editor's mode hides is kept where it is: the form never showed it.
    """
    credits = dict(credits or {})
    tags = dict(tags or {})
    if not credits and not tags:
        return
    allowed_roles = {r.key for r in credit_roles_for(media_type)}
    allowed_fields = {f.key for f in tag_fields_for(media_type)}
    for role in credits:
        if role not in allowed_roles:
            raise HTTPException(
                status_code=422,
                detail=f"'{role}' is not a valid credit role for {media_type}.",
            )
    for field, values in tags.items():
        if field not in allowed_fields:
            raise HTTPException(
                status_code=422,
                detail=f"'{field}' is not a valid tag field for {media_type}.",
            )
        if field in SINGLE_VALUED_TAGS and len(values) > 1:
            raise HTTPException(
                status_code=422,
                detail=f"{field} takes at most one value, got {len(values)}",
            )

    # The Label tags carry through to the entry's content labels (and the
    # nsfw rule back), so a tag edit changes who can see it. Resolved before
    # any write: a refused NSFW removal leaves everything as it was.
    if LABEL_FIELD in tags:
        tags[LABEL_FIELD] = apply_tag_write(
            db, media_type, entry_id, list(tags[LABEL_FIELD])
        )

    kept = own_hiding(db, viewer)
    add_new_tag_values(db, media_type, tags)
    for role, names in credits.items():
        credits_service.replace_credits(db, media_type, entry_id, role, names, kept)
    for field, values in tags.items():
        credits_service.replace_tags(db, entry_id, field, values)
    db.flush()

    # The exclusive source is checked against the sources the save stored.
    # Only a write that names the field is checked, so a row stored before
    # the rule does not block an edit of its genres.
    if media_type in EXCLUSIVE_SOURCE_TYPES and EXCLUSIVE_SOURCE_FIELD in tags:
        problem = exclusive_source_problem(db, entry_id)
        if problem:
            # Rolled back before raising: the whole save goes, even on a
            # session that outlives the request.
            db.rollback()
            raise HTTPException(status_code=422, detail=problem)
