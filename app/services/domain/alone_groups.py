"""
Single-Entry Groups, a Calculate & Fix run: groups holding exactly one
member.

* A franchise holding exactly one media entry, that media entry a Movie or
  an Anime Movie - a franchise that is one film is the case worth a look.
* A series holding exactly one media entry, of any type.
* A collection holding exactly one franchise.

A group with one member is often a group that should not exist - the member
belongs in a neighbour, or its siblings were never added. Often is not
always, so a group can be marked reviewed: `alone_reviewed_media_id` (a
collection's `alone_reviewed_franchise_id`) records WHICH lone member was
reviewed, and the group stays off the list only while that same member is
still its only one. Replace the member and the question is open again, with
nothing to reset by hand.

Media entries are counted on the `media` supertable, so all twelve types
count and one query answers each tier. A group is left out for a viewer who
cannot see it, or cannot see its lone member (a gated type's media entry, a
franchise carrying a label the mode hides).
"""

from typing import Optional
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Collection, Franchise, Media, Series
from app.services.domain.display_name import title_sort_key
from app.services.rbac.enforcement import (
    apply_collection_visibility,
    apply_franchise_visibility,
    apply_series_visibility,
)
from app.services.rbac.gated_types import unseeable_gated_types

# kind -> (group model, the member column pointing at it, the member model,
# the group's column recording the reviewed member)
_TIERS = {
    "franchise": (Franchise, Media.franchise_id, Media, "alone_reviewed_media_id"),
    "series": (Series, Media.series_id, Media, "alone_reviewed_media_id"),
    "collection": (Collection, Franchise.collection_id, Franchise, "alone_reviewed_franchise_id"),
}

# A franchise is listed only when its lone media entry is one of these.
FRANCHISE_LONE_TYPES = ("movie", "anime-movie")

_VISIBILITY = {
    "franchise": apply_franchise_visibility,
    "series": apply_series_visibility,
    "collection": apply_collection_visibility,
}


class GroupNotFound(Exception):
    pass


class NotAlone(Exception):
    """The group does not hold exactly one member (any more)."""


def _lone_members(db: Session, kind: str, group_ids=None) -> dict:
    """{group id: its one member row}, for every group with exactly one."""
    _, column, member, _ = _TIERS[kind]
    single = (
        db.query(column)
        .filter(column.isnot(None))
        .group_by(column)
        .having(func.count(member.system_id) == 1)
    )
    if group_ids is not None:
        single = single.filter(column.in_(group_ids))
    ids = single.subquery()
    rows = db.query(member).filter(column.in_(select(*ids.c))).all()
    return {getattr(row, column.key): row for row in rows}


def _entry(media: Media) -> dict:
    return {
        "system_id": media.system_id,
        "media_type": media.media_type,
        "public_id": media.public_id,
        "display_name": media.display_name,
    }


def _franchise(franchise: Franchise) -> dict:
    return {
        "system_id": franchise.system_id,
        "public_id": franchise.public_id,
        "display_name": franchise.display_name,
    }


def _shown(db: Session, kind: str, viewer, lone: dict) -> dict:
    """`lone` less the groups whose lone member the viewer cannot see."""
    if not lone:
        return lone
    if kind == "collection":
        query = db.query(Franchise.system_id).filter(
            Franchise.system_id.in_([m.system_id for m in lone.values()])
        )
        visible = {row[0] for row in apply_franchise_visibility(query, db, viewer)}
        return {gid: m for gid, m in lone.items() if m.system_id in visible}
    hidden = unseeable_gated_types(db, viewer)
    return {gid: m for gid, m in lone.items() if m.media_type not in hidden}


def find_alone_groups(db: Session, viewer: Optional[object] = None) -> dict:
    """
    {"franchise": [...], "series": [...], "collection": [...]}: every group
    with exactly one member whose lone member is not the one recorded as
    reviewed, by sort name. A franchise only when its lone media entry is a
    Movie or Anime Movie. A franchise or series row carries its lone media
    entry under "entry", a collection row its lone franchise under
    "franchise". A None viewer - not a request - sees everything.
    """
    report = {}
    for kind, (model, _, _, reviewed_column) in _TIERS.items():
        lone = _lone_members(db, kind)
        if kind == "franchise":
            lone = {
                gid: m for gid, m in lone.items() if m.media_type in FRANCHISE_LONE_TYPES
            }
        lone = _shown(db, kind, viewer, lone)
        groups = (
            _VISIBILITY[kind](
                db.query(model).filter(model.system_id.in_(list(lone))), db, viewer
            ).all()
            if lone
            else []
        )
        member_key, member_row = (
            ("franchise", _franchise) if kind == "collection" else ("entry", _entry)
        )
        rows = [
            {
                "system_id": group.system_id,
                "public_id": group.public_id,
                "display_name": group.display_name,
                "sort_name": group.sort_name,
                member_key: member_row(lone[group.system_id]),
            }
            for group in groups
            if getattr(group, reviewed_column) != lone[group.system_id].system_id
        ]
        rows.sort(key=lambda r: title_sort_key(r["sort_name"]))
        report[kind] = rows
    return report


def mark_alone_group_reviewed(db: Session, kind: str, system_id: UUID) -> dict:
    """
    Record the group's current lone member as reviewed; returns
    {system_id, reviewed_id}.

    Raises GroupNotFound for an unknown group, NotAlone when it does not hold
    exactly one member - reviewing "the lone member" of a group that has two
    is a decision about a member nobody was shown.
    """
    model, _, _, reviewed_column = _TIERS[kind]
    group = db.get(model, system_id)
    if group is None:
        raise GroupNotFound(kind)
    lone = _lone_members(db, kind, group_ids=[system_id]).get(system_id)
    if lone is None:
        raise NotAlone(kind)
    setattr(group, reviewed_column, lone.system_id)
    db.commit()
    return {"system_id": group.system_id, "reviewed_id": lone.system_id}
