"""
Writing one owner's whole content-label set - a media entry's or a group's.

Shared by the label endpoints (PUT /api/content-labels/...) and by every
record save that carries its labels (D5: the labels are written last, inside
the save's one commit). Nothing here commits: the caller owns the
transaction, so a refusal raised here leaves the whole save unwritten.
"""

from typing import Iterable, List, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import models
from app.services.domain.content_labels import GROUP_LABEL_TABLES
from app.services.domain.gated_labels import (
    refuse_label_removal_on_entry,
    refuse_label_removal_on_franchise,
    refuse_misplaced_gated_labels,
)
from app.services.domain.label_rules import refuse_nsfw_removal, with_required_labels
from app.services.domain.label_tags import sync_tags_to_labels


def replace_labels(
    db: Session,
    join_model,
    owner_column,
    owner_kwargs: dict,
    owner_id: UUID,
    label_keys: Iterable[str],
    after_write=None,
) -> List[str]:
    """
    Replace one owner's whole label set, whichever join table holds it, and
    answer the keys stored.

    Whole-set replace rather than add/remove, because that is how the forms
    submit - the same shape as a credits replace. An unknown key, and a
    write dropping `nsfw` while a label that brings it stays, are each a 422
    BEFORE anything is deleted, so a bad request cannot clear a set and then
    fail to refill it.
    """
    label_keys = list(label_keys)
    current = {
        key
        for (key,) in db.query(models.ContentLabel.key)
        .join(join_model, join_model.label_id == models.ContentLabel.system_id)
        .filter(owner_column == owner_id)
    }
    # A label that brings nsfw is stored with it: dropping nsfw while one
    # stays is refused, and a first one brings it (label_rules).
    refuse_nsfw_removal(current, label_keys)
    wanted = sorted(with_required_labels(label_keys))
    rows = (
        db.query(models.ContentLabel)
        .filter(models.ContentLabel.key.in_(wanted))
        .all()
        if wanted
        else []
    )
    found = {row.key: row.system_id for row in rows}
    unknown = [key for key in wanted if key not in found]
    if unknown:
        raise HTTPException(
            status_code=422, detail=f"Unknown label(s): {', '.join(unknown)}"
        )

    db.query(join_model).filter(owner_column == owner_id).delete(
        synchronize_session=False
    )
    for position, key in enumerate(wanted):
        db.add(join_model(label_id=found[key], position=position, **owner_kwargs))
    # In the same transaction: an entry's Label tags follow its labels.
    if after_write is not None:
        after_write(wanted)
    db.flush()
    return wanted


def write_entry_labels(
    db: Session, media_type: str, entry_id: UUID, label_keys: Iterable[str]
) -> List[str]:
    """
    A media entry's whole label set. Before anything is deleted: a gated
    entry keeps its required label, and no entry takes a gated label of
    another type. The Label tags of nsfw, ecchi and erotica follow the set
    (label_tags), on the types with that field.
    """
    label_keys = list(label_keys)
    refuse_label_removal_on_entry(db, media_type, entry_id, label_keys)
    refuse_misplaced_gated_labels(media_type, label_keys)
    return replace_labels(
        db,
        models.MediaContentLabel,
        models.MediaContentLabel.media_id,
        {"media_id": entry_id},
        entry_id,
        label_keys,
        after_write=lambda keys: sync_tags_to_labels(db, media_type, entry_id, keys),
    )


def write_group_labels(
    db: Session, tier: str, group_id: UUID, label_keys: Iterable[str]
) -> List[str]:
    """
    A collection's, franchise's or series' whole label set. A franchise of
    a gated type keeps that type's label (H-Comic keeps h-comic, Hentai keeps
    hentai). Nothing is written onto the entries under the group: the
    cascade is read-time.
    """
    label_keys = list(label_keys)
    if tier == "franchise":
        refuse_label_removal_on_franchise(db, group_id, label_keys)
    join_model, owner_column = GROUP_LABEL_TABLES[tier]
    return replace_labels(
        db,
        join_model,
        owner_column,
        {owner_column.key: group_id},
        group_id,
        label_keys,
    )


def write_owner_labels(
    db: Session, owner_type: str, owner_id: UUID, label_keys: Optional[Iterable[str]]
) -> Optional[List[str]]:
    """A save's labels: None (the save carried none) writes nothing."""
    if label_keys is None:
        return None
    if owner_type in GROUP_LABEL_TABLES:
        return write_group_labels(db, owner_type, owner_id, label_keys)
    return write_entry_labels(db, owner_type, owner_id, label_keys)
