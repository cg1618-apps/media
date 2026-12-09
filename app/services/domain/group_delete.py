"""
Deleting a media entry, and a franchise or series with what it holds.

`delete_media_entry` is what every path deleting one media entry from the
Delete page runs: its images released (files staged until the commit), its
Data History row staged, its row deleted. The rows that hang off it go by
their foreign keys (docs/data-model.md).

`cascade_delete_group` is Cascade Delete: every media entry of the franchise
or series that the editor can see, then a franchise's series the editor can
see, then the group itself - staged in the caller's transaction, so one
commit lands all of it and any failure lands none. A media entry or series
hidden from the editor is not theirs to delete; it stays, with no franchise
or series (ON DELETE SET NULL).
"""

import logging
from typing import Any, List, Tuple

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app import models
from app.services.domain.image_release import (
    ReleasedFiles,
    release_media_entry_images,
)
from app.services.rbac.enforcement import filter_visible_pairs, series_visible
from app.utils.data_control_utils import log_deleted_record

logger = logging.getLogger(__name__)

GROUP_LABELS = {"franchise": "Franchise", "series": "Series"}


def _specs_by_type() -> dict:
    # Imported here: the registry imports the routers' schemas, which import
    # services - a module-level import would be circular.
    from app.registry import MEDIA_REGISTRY

    return {spec.owner_type: spec for spec in MEDIA_REGISTRY.values()}


def delete_media_entry(
    db: Session, media_type: str, entry: Any, label: str
) -> ReleasedFiles:
    """
    Stage one media entry's delete. The caller commits, then calls
    `.delete()` on the result to remove the files only it used.
    """
    # The resolved row's own UUID: a storage key built from anything else
    # matches no file and would orphan the cover silently.
    released = release_media_entry_images(
        db, media_type, entry.system_id, entry.cover_image_file
    )
    log_deleted_record(db, entry, label)
    db.delete(entry)
    return released


def cascade_delete_group(
    db: Session, viewer, tier: str, group: Any
) -> Tuple[List[ReleasedFiles], int, int]:
    """
    Stage Cascade Delete of `group` (a franchise or a series) for `viewer`.

    Returns the staged file releases, and how many media entries and series
    were deleted. Nothing is committed here.
    """
    column = (
        models.Media.franchise_id if tier == "franchise" else models.Media.series_id
    )
    pairs = (
        db.query(models.Media.media_type, models.Media.system_id)
        .filter(column == group.system_id)
        .order_by(models.Media.media_type, models.Media.system_id)
        .all()
    )
    visible = filter_visible_pairs(db, viewer, pairs)
    specs = _specs_by_type()

    released: List[ReleasedFiles] = []
    entries_deleted = 0
    for media_type, system_id in pairs:
        if (media_type, system_id) not in visible:
            continue
        spec = specs[media_type]
        entry = db.get(spec.model, system_id)
        released.append(delete_media_entry(db, media_type, entry, spec.label))
        entries_deleted += 1

    series_deleted = 0
    if tier == "franchise":
        for series in (
            db.query(models.Series)
            .filter(models.Series.franchise_id == group.system_id)
            .all()
        ):
            if not series_visible(db, viewer, series.system_id):
                continue
            log_deleted_record(db, series, GROUP_LABELS["series"])
            db.delete(series)
            series_deleted += 1

    log_deleted_record(db, group, GROUP_LABELS[tier])
    db.delete(group)
    return released, entries_deleted, series_deleted


def delete_group_request(
    db: Session, viewer, tier: str, group: Any, cascade: bool
) -> dict:
    """
    The DELETE of a franchise or series: the group alone, or with Cascade
    Delete what it holds as well, in one commit. A failure part-way
    rolls the whole request back and answers 500.
    """
    label = GROUP_LABELS[tier]
    if not cascade:
        log_deleted_record(db, group, label)
        db.delete(group)
        db.commit()
        return {"status": "success", "message": f"{label} deleted successfully."}

    try:
        released, entries_deleted, series_deleted = cascade_delete_group(
            db, viewer, tier, group
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error("Cascade delete of %s failed: %s", tier, exc, exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Cascade delete failed; nothing was deleted. ({exc})",
        )
    for files in released:
        files.delete()
    return {
        "status": "success",
        "message": f"{label} deleted with {entries_deleted} media entries"
        + (f" and {series_deleted} series." if tier == "franchise" else "."),
        "entries_deleted": entries_deleted,
        "series_deleted": series_deleted,
    }
