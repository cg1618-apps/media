"""
Reconcile the option vocabulary with what entries actually reference.

Before the options redesign this was six near-identical functions, one per
media type, each with its own hand-maintained category map. Two of those maps
disagreed with the frontend about a category name ("TV Official Source" vs
"TV Show Official Source"), so extracted values landed in a category no
dropdown read. There is now one map - credit_roles.TAG_FIELDS - and one pass
over it, so that class of drift cannot recur.

Since media_tag holds a foreign key, a tag row cannot name a value that does
not exist. What this pass still does is make sure every referenced value that
is scoped at all carries a scope row for the media type referencing it, so
scoped dropdowns offer it. An unscoped value is offered everywhere already.

The same rule runs on every tag write (add_tag_scopes) and as the Tag scopes
part of every type's Sync (sync_tag_scopes) - once per run when a run syncs
several types (deferring_tag_scopes).
"""

import logging
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterable
from uuid import UUID

from sqlalchemy.orm import Session

from app import models
from app.utils.credit_roles import TAG_FIELDS

logger = logging.getLogger(__name__)

# True while a run of several types' Syncs is under way (Calculate, Fill All,
# Replace All): each type's Sync then leaves its Tag scopes part to the run,
# which adds them once, after the last type's Sync.
_deferred: ContextVar[bool] = ContextVar("tag_scopes_deferred", default=False)


@contextmanager
def deferring_tag_scopes(defer: bool = True):
    """Within this block a type's Sync skips its Tag scopes part; the caller
    runs extract_system_options once when the block ends."""
    token = _deferred.set(defer)
    try:
        yield
    finally:
        _deferred.reset(token)


def sync_tag_scopes(db: Session) -> None:
    """A type's Sync's Tag scopes part: every type's tags, unless a
    multi-type run has taken the part over (deferring_tag_scopes)."""
    if not _deferred.get():
        extract_system_options(db)


def add_tag_scopes(db: Session, media_id: UUID, option_ids: Iterable[UUID]) -> int:
    """
    The Tag scopes rule for one media entry's tags as they are written: each
    value that is scoped at all gains the entry's media type; an unscoped one
    stays unscoped. Called by every tag write (credits.replace_tags), so a
    save, Fill, Replace, Autofill and Pull all scope as they write. Returns
    how many scope rows it added; flushes.
    """
    option_ids = {i for i in option_ids if i is not None}
    if not option_ids:
        return 0
    media_type = (
        db.query(models.Media.media_type)
        .filter(models.Media.system_id == media_id)
        .scalar()
    )
    if media_type is None:
        return 0
    scopes: dict[UUID, set[str]] = {}
    for option_id, scope in db.query(
        models.SystemOptionScope.option_id, models.SystemOptionScope.scope
    ).filter(models.SystemOptionScope.option_id.in_(option_ids)):
        scopes.setdefault(option_id, set()).add(scope)
    added = 0
    for option_id, held in scopes.items():
        if media_type not in held:
            db.add(models.SystemOptionScope(option_id=option_id, scope=media_type))
            added += 1
    if added:
        db.flush()
    return added


def extract_system_options(db: Session) -> dict:
    """
    Ensure every referenced option carries a scope row for its media type.

    Purely ADDITIVE, and deliberately so (Ruling R27): a value's scopes are
    admin-managed data, so a reconcile pass may widen what a value is offered
    in but must never narrow it. Nothing here removes a scope row, and nothing
    here gives an UNSCOPED option its first one: no rows means offered on every
    media type, so a first row narrows it to one. Stamping `tv-show` onto an
    unscoped Netflix, because TV shows name it as their original source, is
    what took Netflix out of the anime Main Sources picker.

    The already-present pairs are read ONCE into a local set rather than
    re-read from `option.scopes` per tag. That relationship is loaded on first
    access and no autoflush fires between two `db.add()` calls, so a second tag
    naming the same (option, media type) - two anime sharing the genre
    "Action", the common case on any real database - would see a stale empty
    collection, add a duplicate, and blow up on uq_system_option_scope at
    commit. Calculate calls this seven times, so that was a 500 on the first
    Calculate after any restore.
    """
    existing = {
        (row.option_id, row.scope)
        for row in db.query(models.SystemOptionScope).all()
    }
    known_options = {
        option_id for (option_id,) in db.query(models.SystemOption.system_id).all()
    }
    scoped_options = {option_id for option_id, _ in existing}

    added = 0
    # The scope is the tagged entry's media type, which lives on the joined
    # media row: media_tag carries only media_id.
    tagged = (
        db.query(models.MediaTag, models.Media.media_type)
        .join(models.Media, models.MediaTag.media_id == models.Media.system_id)
        .all()
    )
    for tag, media_type in tagged:
        if TAG_FIELDS.get(tag.field) is None:
            continue
        if tag.option_id not in known_options:
            continue
        if tag.option_id not in scoped_options:
            continue
        pair = (tag.option_id, media_type)
        if pair in existing:
            continue
        db.add(
            models.SystemOptionScope(option_id=tag.option_id, scope=media_type)
        )
        existing.add(pair)
        added += 1

    if added:
        db.flush()

    logger.info("extract_system_options: added %s scope rows.", added)
    return {
        "status": "success",
        "message": f"Added {added} missing option scope rows.",
    }
