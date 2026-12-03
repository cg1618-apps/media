"""
The catalogue-structure checks of the Control Center, and the counts
Calculate All reports from them:

* Media entries and series without a franchise. Every media entry and every
  series belongs to a franchise, and every write route refuses one without
  (hierarchy.py, routers/series.py). One is left without a franchise only by
  a franchise deleted with Cascade Delete unticked - media.franchise_id and
  series.franchise_id are ON DELETE SET NULL - or by a Pull whose franchise
  cell named none, or several (pipelines/pull.py).
* Franchises without a type. Every write route requires a type
  (hierarchy.check_franchise_types); only a Pull restores a franchise with a
  blank type cell.
* Empty franchises and series: those holding no media entry. A media entry
  that leaves a franchise or series leaves it in place, and nothing deletes
  it automatically.

Each check is read-only and logs nothing; each row carries what the SPA needs
to name the record and to link to its Modify page. A gated record is left
out, and not counted, for a viewer that cannot see it: a media entry of a
gated type the viewer's mode cannot see (gated_types.unseeable_gated_types),
a franchise or series carrying a label the mode hides
(enforcement.apply_franchise_visibility / apply_series_visibility). A None
viewer - not a request - sees everything.

franchise_id and series_id live on `media`, so one query over the supertable
covers all twelve media types.
"""

from typing import Optional

from sqlalchemy import exists, or_
from sqlalchemy.orm import Session

from app import models
from app.services.domain.display_name import media_sort_names, title_sort_key
from app.services.rbac.enforcement import (
    apply_franchise_visibility,
    apply_series_visibility,
)
from app.services.rbac.gated_types import unseeable_gated_types


def _group_rows(rows) -> list[dict]:
    rows = sorted(rows, key=lambda g: title_sort_key(g.sort_name))
    return [
        {
            "system_id": str(g.system_id),
            "public_id": g.public_id,
            "name": g.display_name,
        }
        for g in rows
    ]


def _visible_series(db: Session, viewer, *criteria) -> list:
    query = db.query(models.Series).filter(*criteria)
    return apply_series_visibility(query, db, viewer).all()


def _visible_franchises(db: Session, viewer, *criteria) -> list:
    query = db.query(models.Franchise).filter(*criteria)
    return apply_franchise_visibility(query, db, viewer).all()


def find_without_franchise(db: Session, viewer: Optional[object]) -> dict:
    """
    Every media entry and every series whose franchise_id is NULL: media
    entries sorted by media type and then by name, series by name.

    `{entry_count, series_count, entries: [{system_id, public_id,
    media_type, name}], series: [{system_id, public_id, name}]}` -
    media_type the hyphenated owner type, name the display name.
    """
    query = db.query(models.Media).filter(models.Media.franchise_id.is_(None))
    hidden = unseeable_gated_types(db, viewer)
    if hidden:
        query = query.filter(models.Media.media_type.notin_(sorted(hidden)))
    rows = query.all()
    sort_names = media_sort_names(db, rows)
    rows.sort(key=lambda m: (m.media_type, title_sort_key(sort_names.get(m.system_id))))
    entries = [
        {
            "system_id": str(m.system_id),
            "public_id": m.public_id,
            "media_type": m.media_type,
            "name": m.display_name,
        }
        for m in rows
    ]
    series = _group_rows(
        _visible_series(db, viewer, models.Series.franchise_id.is_(None))
    )
    return {
        "entry_count": len(entries),
        "series_count": len(series),
        "entries": entries,
        "series": series,
    }


def find_franchises_without_type(db: Session, viewer: Optional[object]) -> dict:
    """
    Every franchise whose franchise_type names no type - NULL, or nothing
    but spaces and commas - sorted by name: `{count, franchises:
    [{system_id, public_id, name}]}`.
    """
    franchise_type = models.Franchise.franchise_type
    untyped = or_(franchise_type.is_(None), franchise_type.op("~")(r"^[\s,]*$"))
    franchises = _group_rows(_visible_franchises(db, viewer, untyped))
    return {"count": len(franchises), "franchises": franchises}


def find_empty_groups(db: Session, viewer: Optional[object]) -> dict:
    """
    Every franchise and every series holding no media entry, each sorted by
    name: `{franchise_count, series_count, franchises: [...], series:
    [...]}`, rows as find_franchises_without_type's. Counted over every
    media entry, whoever may see it: a franchise whose media entries the
    viewer cannot see is not empty.
    """
    franchises = _group_rows(
        _visible_franchises(
            db,
            viewer,
            ~exists().where(models.Media.franchise_id == models.Franchise.system_id),
        )
    )
    series = _group_rows(
        _visible_series(
            db,
            viewer,
            ~exists().where(models.Media.series_id == models.Series.system_id),
        )
    )
    return {
        "franchise_count": len(franchises),
        "series_count": len(series),
        "franchises": franchises,
        "series": series,
    }


def structure_counts(db: Session, viewer: Optional[object]) -> dict:
    """The five counts Calculate All reports, scoped as the checks are."""
    without = find_without_franchise(db, viewer)
    empty = find_empty_groups(db, viewer)
    return {
        "entries_without_franchise": without["entry_count"],
        "series_without_franchise": without["series_count"],
        "franchises_without_type": find_franchises_without_type(db, viewer)["count"],
        "empty_franchises": empty["franchise_count"],
        "empty_series": empty["series_count"],
    }
