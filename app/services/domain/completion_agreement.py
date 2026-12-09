"""
The last two post-processing parts: Status default, then Completion
agreement. Both read and write every list row of one media entry, every
account's - the personal side of post-processing.

Status default: a row whose status is empty takes the type's default (Might
Watch, Might Read, Might Play) - what a Pull of an empty cell leaves.

Completion agreement makes a row's status and its progress counters agree,
the way Mark completed would leave them:

- Status Completed, a counter below its known total: the counters are set to
  the totals (the type's mark_completed_list). Completed (解說) keeps its
  counters - the work was finished through a summary.
- A counter at or above its known total, status not completed: the row
  becomes Completed.
- Completed rows lose their Paused at.
- A completed row of an account that may edit the catalogue finishes the
  work as Mark completed does (Finished Airing, Released, 完結; 腰斬 kept).
  A member's row never changes the work.

A type with a counter whose media entry has no known total is skipped, but
for the Paused at; Movie, Anime Movie, Game and H-Game have no counter and
take only the release status part. The completed date is never written
here: a row completed by agreement keeps an empty one.
"""

from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator, Optional

from sqlalchemy.orm import Session

from app import models
from app.services.domain.user_list import DEFAULT_STATUS

COMPLETED = "Completed"
COMPLETED_STATUSES = frozenset({"Completed", "Completed (解說)"})


def catalogue_editor_ids(db: Session) -> frozenset:
    """Every account whose role may edit the catalogue (manage.catalog)."""
    from app.services.rbac.permissions import PERM_MANAGE_CATALOG

    return frozenset(
        user_id
        for (user_id,) in db.query(models.User.id)
        .join(models.RolePermission, models.RolePermission.role_id == models.User.role_id)
        .filter(models.RolePermission.permission == PERM_MANAGE_CATALOG)
    )


def _spec_for(media_type: str):
    # The registry imports the domain package, so it is read per call.
    from app.registry import MEDIA_REGISTRY

    for spec in MEDIA_REGISTRY.values():
        if spec.owner_type == media_type:
            return spec
    raise KeyError(media_type)


def list_rows_of(db: Session, entry) -> list:
    """Every account's list row of one media entry."""
    return (
        db.query(models.UserMediaList)
        .filter(models.UserMediaList.media_id == entry.system_id)
        .all()
    )


def apply_status_default(db: Session, media_type: str, entry, rows=None) -> int:
    """Every list row of the media entry with an empty status takes the
    type's default. Returns how many changed."""
    changed = 0
    for row in rows if rows is not None else list_rows_of(db, entry):
        if row.status is None or not str(row.status).strip():
            row.status = DEFAULT_STATUS[media_type]
            changed += 1
    return changed


def _known(total) -> bool:
    return total is not None and total > 0


_status_sent: ContextVar[frozenset] = ContextVar("status_sent", default=frozenset())


@contextmanager
def keeping_sent_status(row_ids) -> Iterator[None]:
    """Within it, Completion agreement leaves the status of these list rows
    to the save that sent it (agree_completion's `status_sent`)."""
    token = _status_sent.set(frozenset(i for i in row_ids if i is not None))
    try:
        yield
    finally:
        _status_sent.reset(token)


def agree_completion(
    db: Session,
    media_type: str,
    entry,
    rows=None,
    editors: Optional[frozenset] = None,
    status_sent=None,
) -> None:
    """Completion agreement over every list row of one media entry. `rows`
    and `editors` may be handed in by a caller that already holds them.

    `status_sent` holds the ids of rows whose status the same save sent: the
    status sent wins (R12), so such a row is not moved into Completed by its
    count; the other parts still run on it. Unset, it is what an enclosing
    `keeping_sent_status` names - how a save reaches this through its
    post-processing."""
    if status_sent is None:
        status_sent = _status_sent.get()
    spec = _spec_for(media_type)
    rows = rows if rows is not None else list_rows_of(db, entry)
    if not rows:
        return
    if editors is None:
        editors = catalogue_editor_ids(db)
    counter = spec.progress_counter
    for row in rows:
        skipped = False
        if counter is not None:
            pairs = counter(row, entry)
            if not any(_known(total) for _, total in pairs):
                skipped = True
            elif row.status == COMPLETED:
                if any(_known(total) and (fin or 0) < total for fin, total in pairs):
                    spec.mark_completed_list(row, entry)
            elif row.status not in COMPLETED_STATUSES and row.system_id not in status_sent:
                if any(_known(total) and (fin or 0) >= total for fin, total in pairs):
                    row.status = COMPLETED
        if row.status in COMPLETED_STATUSES:
            if hasattr(row, "time_fin"):
                row.time_fin = None
            if not skipped and row.user_id in editors:
                spec.mark_completed(entry)
