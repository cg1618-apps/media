"""
data_control_utils.py
Contains utility functions for the Data Control Logs.
"""

import logging
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models import (
    Collection,
    DataControlLog,
    DeletedRecord,
    Franchise,
    GameChoiceNode,
    Series,
)

logger = logging.getLogger(__name__)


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
    Intercepts an entry right before deletion and stages its metadata in the deleted_record table.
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

        if entry_type == "System Options":
            name_cn = getattr(entry, "value", None)
            category = getattr(entry, "category", None)

        elif entry_type == "Collection":
            name_cn = _cn(entry, "collection")
            if _has_cn(entry, "collection"):
                name_en = _en(entry, "collection")

        elif entry_type == "Order":
            # An order has one plain name, and belongs to either a
            # franchise or a collection - never both.
            name_cn = getattr(entry, "list_name", None)
            category = getattr(entry, "list_type", None)
            if getattr(entry, "franchise_id", None):
                f = (
                    db.query(Franchise)
                    .filter(Franchise.system_id == entry.franchise_id)
                    .first()
                )
                franchise_cn = _cn(f, "franchise")
                franchise_type = getattr(f, "franchise_type", None)
            elif getattr(entry, "collection_id", None):
                c = (
                    db.query(Collection)
                    .filter(Collection.system_id == entry.collection_id)
                    .first()
                )
                franchise_cn = _cn(c, "collection")

        elif entry_type == "Quote":
            # A quote has no name of its own, so the text stands in for one.
            # The entry it came from is resolved through media_resolver by the
            # quote's media_type and entry_id, both derived from its media_id
            # (app/models/__init__.py).
            from app.utils.media_resolver import MEDIA_TABLES

            text = (getattr(entry, "text", None) or "").strip()
            name_cn = (text[:80] + "...") if len(text) > 80 else (text or None)
            name_en = getattr(entry, "speaker", None)
            ref = MEDIA_TABLES.get(getattr(entry, "media_type", None) or "")
            if ref and getattr(entry, "entry_id", None):
                src = (
                    db.query(ref.model)
                    .filter(ref.model.system_id == entry.entry_id)
                    .first()
                )
                if src:
                    franchise_cn = src.display_name

        elif entry_type == "Meme":
            # A meme has no name of its own, so its text stands in for one -
            # or the image filename when it is image-only.
            from app.utils.media_resolver import OWNER_TABLES

            body = (getattr(entry, "text", None) or "").strip()
            name_cn = (body[:80] + "...") if len(body) > 80 else (body or None)
            if not name_cn and getattr(entry, "image_file", None):
                name_cn = f"(image: {entry.image_file})"
            # The owner may be an entry or a whole tier, so resolve through
            # OWNER_TABLES rather than the entry-only map.
            ref = OWNER_TABLES.get(getattr(entry, "owner_type", None) or "")
            if ref and getattr(entry, "owner_id", None):
                src = (
                    db.query(ref.model)
                    .filter(ref.model.system_id == entry.owner_id)
                    .first()
                )
                if src:
                    franchise_cn = src.display_name

        elif entry_type == "Resource":
            # A group is named by its title; an item by its heading, or by the
            # start of its body when it has none.
            body = (
                getattr(entry, "title", None) or getattr(entry, "content", None) or ""
            ).strip()
            name_cn = (body[:80] + "...") if len(body) > 80 else (body or None)
            category = getattr(entry, "kind", None)

        elif entry_type == "Game Choice Node":
            # A block of a game's choice graph is named by its title.
            name_cn = getattr(entry, "title", None)
            category = getattr(entry, "kind", None)

        elif entry_type == "Game Choice Edge":
            # A branch is named by its title. A link has none, so the two
            # blocks it joins stand in for one.
            category = getattr(entry, "kind", None)
            name_cn = (getattr(entry, "title", None) or "").strip() or None
            if name_cn is None and entry.to_node_id is not None:
                ends = [
                    db.get(GameChoiceNode, node_id)
                    for node_id in (entry.from_node_id, entry.to_node_id)
                ]
                if all(ends):
                    name_cn = f"{ends[0].title} → {ends[1].title}"

        elif entry_type == "Note":
            # A note has no name of its own, so its content stands in for one.
            from app.utils.media_resolver import OWNER_TABLES

            body = (
                getattr(entry, "content", None)
                or getattr(entry, "title", None)
                or getattr(entry, "section", None)
                or ""
            ).strip()
            name_cn = (body[:80] + "...") if len(body) > 80 else (body or None)
            # The owner may be an entry or a whole tier, so resolve through
            # OWNER_TABLES rather than the entry-only map.
            ref = OWNER_TABLES.get(getattr(entry, "owner_type", None) or "")
            if ref and getattr(entry, "owner_id", None):
                src = (
                    db.query(ref.model)
                    .filter(ref.model.system_id == entry.owner_id)
                    .first()
                )
                if src:
                    franchise_cn = src.display_name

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
