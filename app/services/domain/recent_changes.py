"""
Data History's recent adds and edits: one list across every media type, group
(collection, franchise, series) and entity (studio, publisher, person,
character), newest first.

A record is Added at its `created_at`, and Edited at its `updated_at` when that
is later than a save's own write (a new row's two stamps are taken a moment
apart). Not filtered by the viewer's mode: it is an admin's audit view, read
by the admin account too, which holds no mode.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app import models
from app.registry import MEDIA_REGISTRY

# A new row's created_at and updated_at are two calls to the clock; a gap
# shorter than this is the insert, not an edit.
_SAME_WRITE = timedelta(seconds=1)


@dataclass(frozen=True)
class _Source:
    model: type
    type: str        # the label shown: "Anime", "Franchise", "Person"
    route: str       # the detail page's URL segment: "tv-show", "person"
    name_cn: str
    name_en: str
    is_media: bool = False


def _sources() -> list[_Source]:
    media = [
        _Source(spec.model, spec.label, spec.owner_type,
                spec.hierarchy_names["cn"], spec.hierarchy_names["en"], is_media=True)
        for spec in MEDIA_REGISTRY.values()
    ]
    groups = [
        _Source(model, kind.capitalize(), kind, f"{kind}_name_cn", f"{kind}_name_en")
        for model, kind in (
            (models.Collection, "collection"),
            (models.Franchise, "franchise"),
            (models.Series, "series"),
        )
    ]
    entities = [
        _Source(model, label, route, "name_cn", "name_en")
        for model, label, route in (
            (models.Studio, "Studio", "studio"),
            (models.Publisher, "Publisher", "publisher"),
            (models.Person, "Person", "person"),
            (models.Character, "Character", "character"),
        )
    ]
    return media + groups + entities


def _rows(db: Session, source: _Source, column, limit: int):
    """The `limit` newest records of one source by `column`, with their
    public_id - a media entry's lives on its `media` row."""
    model = source.model
    if source.is_media:
        query = db.query(model, models.Media.public_id).join(
            models.Media, models.Media.system_id == model.system_id
        )
    else:
        query = db.query(model, model.public_id)
    return query.filter(column.isnot(None)).order_by(column.desc()).limit(limit).all()


def _change(source: _Source, record, public_id, change: str, at: datetime) -> dict:
    return {
        "change": change,
        "type": source.type,
        "route": source.route,
        "public_id": public_id,
        "name_cn": getattr(record, source.name_cn, None),
        "name_en": getattr(record, source.name_en, None),
        "timestamp": at,
    }


def recent_changes(db: Session, limit: int = 50) -> list[dict]:
    """The `limit` newest adds and edits, newest first."""
    changes: list[dict] = []
    for source in _sources():
        model = source.model
        for record, public_id in _rows(db, source, model.created_at, limit):
            changes.append(_change(source, record, public_id, "Added", record.created_at))
        for record, public_id in _rows(db, source, model.updated_at, limit):
            if record.created_at is None or record.updated_at - record.created_at > _SAME_WRITE:
                changes.append(
                    _change(source, record, public_id, "Edited", record.updated_at)
                )
    changes.sort(key=lambda change: change["timestamp"], reverse=True)
    return changes[:limit]
