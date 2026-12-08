"""
The rule a person's `person_role` rows keep: per role, either one unscoped row
or only scoped ones.

An unscoped row (scope NULL) says the person holds the role in no media type
yet - they are listed under it, and no dropdown offers them. Once the same
role gains a scope that row says nothing the scoped one does not, so it is
dropped. Every writer of person_role goes through one of the two helpers
below, so the rule holds whichever path wrote the row.
"""

from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app import models


def normalized_pairs(
    pairs: Iterable[tuple[str, Optional[str]]],
) -> list[tuple[str, Optional[str]]]:
    """
    `pairs` deduplicated, in order, without an unscoped pair for any role
    that also has a scoped one.
    """
    pairs = list(dict.fromkeys(pairs))
    scoped_roles = {role for role, scope in pairs if scope is not None}
    return [
        (role, scope)
        for role, scope in pairs
        if scope is not None or role not in scoped_roles
    ]


def grant_role(
    db: Session, person: models.Person, role: str, scope: Optional[str]
) -> None:
    """
    Additive: give the person the role on this scope if they lack it, and
    drop the role's unscoped row once it has a scope. An unscoped grant to a
    role the person already holds in some scope changes nothing.
    """
    held = {(r.role, r.scope) for r in person.roles}
    if (role, scope) in held:
        return
    if scope is None:
        if any(held_role == role for held_role, _ in held):
            return
    else:
        for row in list(person.roles):
            if row.role == role and row.scope is None:
                person.roles.remove(row)
                db.delete(row)
    db.add(models.PersonRole(person_id=person.system_id, role=role, scope=scope))
    db.flush()
    db.refresh(person)


def grant_credited_roles(db: Session) -> int:
    """
    Sync Cast's third part: every credit's role, for its media type, added to
    the credited person's roles - media_credit rows by their role, cast
    voices as `seiyuu`. Additive: a role is never removed, and the role's
    unscoped row goes once it gains a scope, as grant_role does. Returns how
    many roles it added; flushes, never commits.
    """
    credited = {
        (person_id, role, media_type)
        for person_id, role, media_type in db.query(
            models.MediaCredit.person_id,
            models.MediaCredit.role,
            models.Media.media_type,
        )
        .join(models.Media, models.Media.system_id == models.MediaCredit.media_id)
        .filter(models.MediaCredit.person_id.isnot(None))
        .distinct()
    }
    credited |= {
        (person_id, "seiyuu", media_type)
        for person_id, media_type in db.query(
            models.CharacterCastingVoice.person_id,
            models.CharacterCastingVoice.media_type,
        ).distinct()
    }
    held = {
        (row.person_id, row.role, row.scope): row
        for row in db.query(models.PersonRole)
    }
    added = 0
    for person_id, role, scope in sorted(credited, key=str):
        if (person_id, role, scope) in held:
            continue
        unscoped = held.pop((person_id, role, None), None)
        if unscoped is not None:
            db.delete(unscoped)
        row = models.PersonRole(person_id=person_id, role=role, scope=scope)
        db.add(row)
        held[(person_id, role, scope)] = row
        added += 1
    if added:
        db.flush()
    return added
