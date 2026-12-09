"""Backup pipeline: dump the database to Google Sheets."""

import json
import logging
import threading
from typing import Callable, Optional

from sqlalchemy.orm import Session

from app.database import get_taipei_now
from app.models import Media
from app.services.domain.character_tags import (
    character_tag_sheet_headers,
    character_tag_sheet_rows,
)
from app.services.domain.credits import sheet_link_headers, sheet_link_rows
from app.services.integrations.sheets import (
    BACKUP_INFO_TAB,
    WouldBlankTab,
    bulk_overwrite_sheet,
    delete_unlisted_tabs,
)
from app.services.pipelines.marker import marker_matrix
from app.services.pipelines.tabs import SHEET_TABS, TAB_NAMES
from app.services.pipelines.worker import (
    BACKUP_LOCK_KEY,
    PIPELINE_LOCK_KEY,
    PULL_LOCK_KEY,
    AlreadyRunning,
    Claim,
    Progress,
    claim,
    start_worker,
)
from app.utils.data_control_utils import log_data_control
from app.utils.formatter import (
    format_for_sheet,
    format_model_for_sheet,
)

logger = logging.getLogger(__name__)

# One Backup at a time, across every process on the database: the web app and
# the nightly `deploy/backup/sheets.sh`, which runs execute_backup in a
# process of its own. Two writers on one sheet each trim what the other wrote
# and share one per-minute Sheets quota, so a second run only makes the first
# slower. Nor while a Pull runs: the database is half restored, and writing it
# over the sheet the Pull is reading from would lose the rest. Nor while a
# Fill, Replace or Calculate runs: the sheet would get half-filled or
# half-derived values - except the Backup ending Fill All / Replace All, which
# is part of that run (part_of_run). See worker.py.


class BackupAlreadyRunning(AlreadyRunning):
    """Another Backup, a Pull, or a Fill, Replace or Calculate is running; this
    one was refused before writing."""


class EmptyDatabase(RuntimeError):
    """The Media table is empty: this is not the database the sheet backs up."""


def claim_backup(part_of_run: bool = False) -> Claim:
    """
    `part_of_run`: this Backup ends a Fill All or Replace All, which holds the
    pipeline lock through it, so that lock does not refuse it.
    """
    excludes = [(PULL_LOCK_KEY, "A pull is running. Back up once it has finished.")]
    if not part_of_run:
        excludes.append((
            PIPELINE_LOCK_KEY,
            "A fill, replace or calculation is running. Back up once it has finished.",
        ))
    return claim(
        BACKUP_LOCK_KEY,
        BackupAlreadyRunning,
        "A backup is already running. Its result will appear in the Data Control log.",
        excludes=excludes,
    )


def execute_backup(
    db: Session,
    action_type: str = "Manual",
    on_progress: Optional[Progress] = None,
    log_ids: Optional[list] = None,
    part_of_run: bool = False,
) -> dict:
    """
    Writes every table to its tab of the backup sheet, deletes every tab that
    is not on the list, and brackets the run with the Backup Info marker:
    "started at" first, "completed at" last.

    A tab whose table is empty here while the sheet's tab holds data is
    skipped and reported (status "warning"); the rest are still written. An
    empty Media table refuses the whole Backup (EmptyDatabase) before
    anything is written.

    `log_ids`, when given, receives the id of the row this Backup logs, so a
    batch run that ends in a Backup (Fill All, Replace All) can link it.

    Raises BackupAlreadyRunning, and writes and logs nothing, while another
    Backup, a Pull, or a Fill, Replace or Calculate is in flight - the last
    not when `part_of_run`: the Backup ending Fill All / Replace All, which
    hold the pipeline lock through it.
    """
    held = claim_backup(part_of_run)
    try:
        return _write_backup(db, action_type, on_progress, log_ids)
    finally:
        held.release()


def start_backup(
    session_factory: Callable[[], Session],
    emit: Callable[[dict], None],
    action_type: str = "Manual",
) -> threading.Thread:
    """
    Claim the Backup, then run it on a thread of its own, reporting through
    `emit` as SSE-shaped events (`processing` per tab, then `success` or
    `error`).

    The claim is taken HERE, synchronously, so a refusal reaches the caller as
    BackupAlreadyRunning before anything starts. The thread opens its own
    session and never waits on its listener: a reloaded page or a dropped
    connection must not stop a Backup halfway, because a sheet with some tabs
    new and some old is a worse restore point than either.
    """
    held = claim_backup()

    def progress(tab_name: str, done: int, total: int) -> None:
        emit({"status": "processing", "current_entry": tab_name,
              "processed": done, "total": total})

    def run() -> None:
        db = session_factory()
        try:
            result = _write_backup(db, action_type, progress)
            emit({**result, "processed": len(SHEET_TABS), "total": len(SHEET_TABS)})
        except Exception as e:  # already logged and recorded by _write_backup
            emit({"status": "error", "message": str(e)})
        finally:
            db.close()

    return start_worker("backup", held, run)


def _write_backup(
    db: Session,
    action_type: str,
    on_progress: Optional[Progress],
    log_ids: Optional[list] = None,
) -> dict:
    sink = log_ids if log_ids is not None else []
    logger.info("Starting Google Sheets Backup Pipeline (%s)...", action_type)
    started_at = get_taipei_now()

    try:
        # The wrong-database guard. An empty Media table is never this
        # installation's catalogue - it is an empty worktree database or the
        # wrong DATABASE_URL - and backing it up would leave the sheet's
        # catalogue tabs as they are but rewrite every other one around them.
        if db.query(Media.system_id).first() is None:
            raise EmptyDatabase(
                "Refusing to back up: the Media table is empty, so this "
                "database is not the one the sheet backs up (an empty worktree "
                "database, or the wrong DATABASE_URL). Nothing was written."
            )

        started = started_at.isoformat()
        bulk_overwrite_sheet(BACKUP_INFO_TAB, marker_matrix(started))

        # One block per tab, driven by the registry Pull restores from, so the
        # two can never disagree about a tab's name, columns or order. Entry
        # tabs append their credit/tag columns AFTER the plain model columns
        # (Pull matches by header NAME, never position - see
        # credit_roles.LEGACY_SHEET_COLUMN for why the headers never change).
        skipped: list[str] = []
        total = len(SHEET_TABS)
        for index, tab in enumerate(SHEET_TABS, start=1):
            if on_progress:
                on_progress(tab.name, index, total)
            try:
                bulk_overwrite_sheet(tab.name, _tab_matrix(db, tab))
            except WouldBlankTab as e:
                # An empty table over a tab that holds data: that tab keeps
                # its older copy, and the rest are still backed up.
                logger.warning("Backup skipped '%s': %s", tab.name, e)
                skipped.append(tab.name)

        deleted = delete_unlisted_tabs(set(TAB_NAMES) | {BACKUP_INFO_TAB})
        if deleted:
            logger.info("Backup deleted tabs it does not write: %s", ", ".join(deleted))

        bulk_overwrite_sheet(
            BACKUP_INFO_TAB,
            marker_matrix(started, get_taipei_now().isoformat(), skipped),
        )
    except Exception as e:
        logger.error("Backup failed: %s", e)
        sink.append(
            log_data_control(
                db, "Backup", "Backup", action_type, "Failed", error_message=str(e),
                started_at=started_at,
            )
        )
        raise e

    details = json.dumps({"skipped_tabs": skipped, "deleted_tabs": deleted})
    if skipped:
        message = (
            f"Backup completed with warnings: {len(skipped)} tab(s) skipped, "
            "because the table is empty here and the sheet's tab is not: "
            + ", ".join(skipped)
        )
        logger.warning(message)
        sink.append(log_data_control(
            db, "Backup", "Backup", action_type, "Partial",
            error_message=message, details_json=details, started_at=started_at,
        ))
        return {
            "status": "warning",
            "message": message,
            "skipped_tabs": skipped,
            "deleted_tabs": deleted,
        }

    logger.info("Backup Pipeline completed successfully.")
    sink.append(log_data_control(
        db, "Backup", "Backup", action_type, "Success",
        details_json=details, started_at=started_at,
    ))
    return {
        "status": "success",
        "message": "All tabs backed up to Google Sheets",
        "skipped_tabs": [],
        "deleted_tabs": deleted,
    }


def _tab_matrix(db: Session, tab) -> list[list]:
    """One tab's header row and value rows, as Backup writes them."""
    rows = tab.rows(db)
    # ONE filtered column-name list drives both the header row and every
    # value row (format_model_for_sheet's `columns` argument), so a column
    # dropped here (Media Source's option_id) can never go missing from only
    # one of the two and misalign every row.
    kept_columns = [
        c.name for c in tab.model.__table__.columns if c.name not in tab.drop_columns
    ]
    headers = kept_columns + [name for name, _fn in tab.extra_columns]
    matrix = []
    for r in rows:
        row_values = format_model_for_sheet(r, columns=kept_columns)
        row_values += [format_for_sheet(fn(r, db)) for _name, fn in tab.extra_columns]
        matrix.append(row_values)
    if tab.media_type:
        headers += sheet_link_headers(tab.media_type)
        for row, links in zip(matrix, sheet_link_rows(db, tab.media_type, rows)):
            row.extend(links)
    if tab.character_tags:
        headers += character_tag_sheet_headers()
        for row, tags in zip(matrix, character_tag_sheet_rows(db, rows)):
            row.extend(tags)
    return [headers] + matrix
