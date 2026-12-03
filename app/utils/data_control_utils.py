"""
data_control_utils.py
Contains utility functions for the Data Control Logs.
"""

import logging
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models import (
    Character,
    DataControlLog,
    DeletedRecord,
    Franchise,
    Series,
)

logger = logging.getLogger(__name__)

# The Data History label of each entity table, by its image owner type - the
# key merge and Remove Uncast already hold.
ENTITY_LABELS: dict[str, str] = {
    "staff": "Person",
    "character": "Character",
    "character-identity": "Character Identity",
    "studio": "Studio",
    "publisher": "Publisher",
}


# ==========================================
# CENTRALIZED AUDIT LOGGING
# ==========================================


def log_data_control(
    db: Session,
    action_main: str,
    action_specific: str,
    action_type: str,
    status: str,
    rows_added: int = 0,
    rows_updated: int = 0,
    rows_deleted: int = 0,
    error_message: str = None,
    details_json: str = None,
    parent_id: int | None = None,
    rows_failed: int = 0,
    started_at: datetime | None = None,
) -> int | None:
    """
    Safely commits an audit trail entry for Data Control Pipelines.

    Returns the new row's id, or None when the row could not be written.
    `parent_id` names the batch run (Fill All, Pull All, ...) the operation
    ran under; see adopt_logs for a run that writes its own row last.
    `started_at` is when the operation began (get_taipei_now() at its
    start); the row's own timestamp is when it ended.
    """
    try:
        log_entry = DataControlLog(
            parent_id=parent_id,
            action_main=action_main,
            action_specific=action_specific,
            type=action_type,
            status=status,
            rows_added=rows_added,
            rows_updated=rows_updated,
            rows_deleted=rows_deleted,
            rows_failed=rows_failed,
            error_message=error_message,
            details_json=details_json,
            started_at=started_at,
        )
        db.add(log_entry)
        db.commit()
        return log_entry.id
    except Exception as e:
        logger.error("Failed to save DataControlLog: %s", e)
        db.rollback()
        return None


def adopt_logs(db: Session, parent_id: int | None, child_ids: list[int | None]) -> None:
    """
    Links the operations a batch run already logged to the run's own row.

    A run writes its row last, once its outcome is known, so the operations'
    rows exist before it does and are linked afterwards. An operation whose
    row could not be written (None) is skipped, and so is everything when the
    run's own row could not be.
    """
    ids = [i for i in child_ids if i is not None]
    if parent_id is None or not ids:
        return
    try:
        db.query(DataControlLog).filter(DataControlLog.id.in_(ids)).update(
            {DataControlLog.parent_id: parent_id}, synchronize_session=False
        )
        db.commit()
    except Exception as e:
        logger.error("Failed to link DataControlLog rows to run %s: %s", parent_id, e)
        db.rollback()


def outcome_status(processed: int, failed: int) -> str:
    """
    The status of an operation that ran to its end: Success when nothing
    failed, Partial when some entries failed and some did not, Failed when
    every entry it tried failed.
    """
    if not failed:
        return "Success"
    return "Partial" if processed else "Failed"


def log_run(db: Session, child_ids: list[int | None], *args, **kwargs) -> int | None:
    """log_data_control for a batch run's own row, then adopt_logs its operations."""
    parent_id = log_data_control(db, *args, **kwargs)
    adopt_logs(db, parent_id, child_ids)
    return parent_id


def log_deleted_record(db: Session, entry: Any, entry_type: str):
    """
    Intercepts a record right before deletion and stages its metadata in the
    deleted_record table - the Data History page's Recently Deleted Records.

    Called only for a group (Collection, Franchise, Series), a media entry
    (its type's label) or an entity (ENTITY_LABELS): whatever path deletes
    one, a merge's loser, Remove Uncast and Clean Orphans included. Nothing
    else is recorded.
    NOTE: This does NOT call db.commit(). The parent router must commit the transaction
    so the log and the actual deletion succeed or fail together atomically.
    """
    try:

        def _cn(item, prefix):
            """CN fallback: CN → EN → Alt → roman → JP"""
            if not item:
                return None
            return (
                getattr(item, f"{prefix}_name_cn", None)
                or getattr(item, f"{prefix}_name_en", None)
                or getattr(item, f"{prefix}_name_alt", None)
                or getattr(item, f"{prefix}_name_roman", None)
                or getattr(item, f"{prefix}_name_jp", None)
            )

        def _en(item, prefix):
            """EN fallback: EN → roman → Alt → JP (never CN)"""
            if not item:
                return None
            return (
                getattr(item, f"{prefix}_name_en", None)
                or getattr(item, f"{prefix}_name_roman", None)
                or getattr(item, f"{prefix}_name_alt", None)
                or getattr(item, f"{prefix}_name_jp", None)
            )

        def _has_cn(item, prefix):
            return bool(getattr(item, f"{prefix}_name_cn", None))

        name_cn = None
        name_en = None
        franchise_cn = None
        franchise_type = None
        series_cn = None
        category = None

        if entry_type == "Collection":
            name_cn = _cn(entry, "collection")
            if _has_cn(entry, "collection"):
                name_en = _en(entry, "collection")

        elif entry_type in ENTITY_LABELS.values():
            # The five entity tables share one name shape: name_en, name_cn,
            # name_jp, name_alt. CN leads, as for every other record; EN is
            # kept beside it only when there is a CN name to lead.
            name_cn = (
                entry.name_cn or entry.name_en or entry.name_alt or entry.name_jp
            ) or None
            if entry.name_cn:
                name_en = entry.name_en or entry.name_alt or entry.name_jp
            if entry_type == "Character Identity":
                # An identity is known by its character, so the character's
                # name rides along where a media entry keeps its franchise.
                character = db.get(Character, entry.character_id)
                category = character.display_name if character else None

        elif entry_type == "Franchise":
            name_cn = _cn(entry, "franchise")
            if _has_cn(entry, "franchise"):
                name_en = _en(entry, "franchise")
            franchise_type = getattr(entry, "franchise_type", None)

        elif entry_type == "Series":
            name_cn = _cn(entry, "series")
            if _has_cn(entry, "series"):
                name_en = _en(entry, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")

        elif entry_type == "Anime":
            name_cn = _cn(entry, "anime")
            if _has_cn(entry, "anime"):
                name_en = _en(entry, "anime")
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")

        elif entry_type == "TV Show":
            name_cn = (
                getattr(entry, "tv_name_cn", None)
                or getattr(entry, "tv_name_en", None)
                or getattr(entry, "tv_name_alt", None)
            )
            name_en = getattr(entry, "tv_name_en", None) or getattr(
                entry, "tv_name_alt", None
            )
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")
                franchise_type = getattr(f, "franchise_type", None)

        elif entry_type == "Movie":
            name_cn = (
                getattr(entry, "movie_name_cn", None)
                or getattr(entry, "movie_name_en", None)
                or getattr(entry, "movie_name_alt", None)
            )
            name_en = getattr(entry, "movie_name_en", None) or getattr(
                entry, "movie_name_alt", None
            )
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")
                franchise_type = getattr(f, "franchise_type", None)

        elif entry_type == "Anime Movie":
            name_cn = _cn(entry, "anime_movie")
            if _has_cn(entry, "anime_movie"):
                name_en = _en(entry, "anime_movie")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")

        elif entry_type == "Cartoon":
            name_cn = _cn(entry, "cartoon")
            if _has_cn(entry, "cartoon"):
                name_en = _en(entry, "cartoon")
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")

        elif entry_type == "Manga":
            name_cn = _cn(entry, "manga")
            if _has_cn(entry, "manga"):
                name_en = _en(entry, "manga")
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")

        elif entry_type == "Book":
            name_cn = _cn(entry, "book")
            if _has_cn(entry, "book"):
                name_en = _en(entry, "book")
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")

        elif entry_type == "Comic":
            # Spelled out the way the TV Show branch is, rather than through
            # the _cn/_en helpers: comic leads with EN, so the helper-based
            # "only set name_en when a CN name exists" guard would blank the
            # primary title on an EN-only run, and _en's Alt fallback would put
            # an alternate title in the EN column. Comic has no roman/JP names.
            name_cn = (
                getattr(entry, "comic_name_cn", None)
                or getattr(entry, "comic_name_en", None)
                or getattr(entry, "comic_name_alt", None)
            )
            name_en = getattr(entry, "comic_name_en", None)
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")

        elif entry_type == "Game":
            name_cn = _cn(entry, "game")
            if _has_cn(entry, "game"):
                name_en = _en(entry, "game")
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")

        elif entry_type == "H-Comic":
            # Named through display_name, which already carries the type's
            # CN -> EN -> Alt -> JP/KR chain; the _cn helper knows no KR name.
            name_cn = entry.display_name or None
            name_en = getattr(entry, "h_comic_name_en", None)
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")
                franchise_type = getattr(f, "franchise_type", None)

        elif entry_type == "Hentai":
            # Anime's five names, so the _cn/_en helpers apply as for anime.
            name_cn = _cn(entry, "hentai")
            if _has_cn(entry, "hentai"):
                name_en = _en(entry, "hentai")
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")
                franchise_type = getattr(f, "franchise_type", None)

        elif entry_type == "H-Game":
            # Named through display_name, as H-Comic is: it already carries
            # the type's CN -> EN -> Alt -> Roman -> JP chain.
            name_cn = entry.display_name or None
            name_en = getattr(entry, "h_game_name_en", None)
            if getattr(entry, "series_id", None):
                s = db.query(Series).filter(Series.system_id == entry.series_id).first()
                series_cn = _cn(s, "series")
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")
                franchise_type = getattr(f, "franchise_type", None)

        deleted_log = DeletedRecord(
            type=entry_type,
            name_cn=name_cn,
            name_en=name_en,
            franchise_cn=franchise_cn,
            franchise_type=franchise_type,
            series_cn=series_cn,
            category=category,
        )

        db.add(deleted_log)
        logger.info("Staged deleted record log for %s: %s", entry_type, name_cn)

    except Exception as e:
        logger.error("Failed to stage deleted record log: %s", e)
