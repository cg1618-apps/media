"""
The Backup Info tab: when the sheet's last Backup started, whether it
completed, and how many tabs it skipped.

Backup writes it twice - "started at" before the first tab, "completed at"
after the last - so a Backup that died halfway leaves a marker that says so.
Pull reads it before restoring anything (check_marker): a started-but-not-
completed Backup is refused, because the sheet is part new and part old, and
a sheet with no marker at all, written before the tab existed, is pulled with
a warning.

The tab is two columns, key and value, one row per key.
"""

from dataclasses import dataclass
from typing import Optional

from app.services.integrations.sheets import BACKUP_INFO_TAB

STARTED_AT = "started_at"
COMPLETED_AT = "completed_at"
SKIPPED_TABS = "skipped_tabs"
SKIPPED = "skipped"


@dataclass(frozen=True)
class BackupMarker:
    started_at: Optional[str]
    completed_at: Optional[str]
    skipped_tabs: int


def marker_matrix(
    started_at: str,
    completed_at: Optional[str] = None,
    skipped: tuple[str, ...] | list[str] = (),
) -> list[list[str]]:
    """The Backup Info tab's cells."""
    return [
        ["key", "value"],
        [STARTED_AT, started_at],
        [COMPLETED_AT, completed_at or ""],
        [SKIPPED_TABS, str(len(skipped))],
        [SKIPPED, ", ".join(skipped)],
    ]


def read_marker(matrix: list[list[str]]) -> BackupMarker:
    """The marker a Backup Info tab holds; a missing key reads as blank."""
    values = {
        str(row[0]).strip(): str(row[1]).strip() if len(row) > 1 else ""
        for row in matrix[1:]
        if row and str(row[0]).strip()
    }
    try:
        skipped = int(values.get(SKIPPED_TABS) or 0)
    except ValueError:
        skipped = 0
    return BackupMarker(
        started_at=values.get(STARTED_AT) or None,
        completed_at=values.get(COMPLETED_AT) or None,
        skipped_tabs=skipped,
    )


class IncompleteBackup(RuntimeError):
    """The sheet's last Backup started and did not complete; Pull refuses it."""


def check_marker(matrix: Optional[list[list[str]]]) -> Optional[str]:
    """
    None when the sheet's last Backup completed, or a warning for Pull to
    report. Raises IncompleteBackup when it started and did not complete.
    """
    if matrix is None:
        return (
            f"The sheet has no '{BACKUP_INFO_TAB}' tab, so whether its last "
            "Backup completed is unknown."
        )
    marker = read_marker(matrix)
    if marker.started_at and not marker.completed_at:
        raise IncompleteBackup(
            f"Refusing to pull: the sheet's last Backup started at "
            f"{marker.started_at} and did not complete, so its tabs are part "
            "new and part old. Run Backup again on the machine it came from, "
            "then pull."
        )
    if not marker.started_at:
        return (
            f"The sheet's '{BACKUP_INFO_TAB}' tab names no Backup start, so "
            "whether its last Backup completed is unknown."
        )
    if marker.skipped_tabs:
        return (
            f"The sheet's last Backup skipped {marker.skipped_tabs} tab(s), "
            "which hold an older copy than the rest."
        )
    return None
