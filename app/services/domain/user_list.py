"""
Reading and writing one user's list row.

Step 1 moved the personal columns off the detail tables into
user_media_list. The response schemas did not change - AnimeResponse still
declares watching_status, my_rating and ep_fin - so something has to put those
values back on the ORM instance before it is serialized, and take them back off
a write payload before it is applied to the detail model. That is this module.

The three status columns collapse into one `status`, so every function here is
keyed by the hyphenated media type: STATUS_FIELD says which payload key means
`status` for this type, LIST_FIELDS says which keys live on the list row at
all. Nothing else in the codebase may hard-code that mapping.
"""

import uuid
from typing import Iterable, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app import models
from app.database import get_taipei_now
from app.models.system import USER_STATUS_ACTIVE
from app.schemas.completed_at_field import resolve_completed_at
from app.services.domain.completion import (
    apply_list_completion_timestamp,
    reached_any_total,
)
from app.services.domain.count_limits import (
    CountRefused,
    below_zero_problem,
    check_list_write,
)
from app.services.rbac.permissions import (
    ADMIN_ROLE_NAME,
    GUEST_ROLE_NAME,
    SHARED_ROLE_NAME,
)
from app.utils.constants import COMPLETED_WATCH_STATUSES

# Roles whose accounts are never the installation owner by fallback: the admin
# keeps no personal data, a shared login is several people's, and a guest-role
# account is nobody's.
NEVER_OWNER_ROLE_NAMES: frozenset[str] = frozenset(
    {ADMIN_ROLE_NAME, SHARED_ROLE_NAME, GUEST_ROLE_NAME}
)

# Which payload key carries the status, per hyphenated media type.
STATUS_FIELD: dict[str, str] = {
    "anime": "watching_status",
    "anime-movie": "watching_status",
    "movie": "watching_status",
    "tv-show": "watching_status",
    "cartoon": "watching_status",
    "manga": "reading_status",
    "book": "reading_status",
    "comic": "reading_status",
    "game": "playing_status",
    "h-comic": "reading_status",
    "hentai": "watching_status",
    "h-game": "playing_status",
}

# The NOT NULL default each detail column carried before it moved. Copied from
# the models and from pull.py's insert defaults; a new list row starts here.
DEFAULT_STATUS: dict[str, str] = {
    "anime": "Might Watch",
    "anime-movie": "Might Watch",
    "movie": "Might Watch",
    "tv-show": "Might Watch",
    "cartoon": "Might Watch",
    "manga": "Might Read",
    "book": "Might Read",
    "comic": "Might Read",
    "game": "Might Play",
    "h-comic": "Might Read",
    "hentai": "Might Watch",
    "h-game": "Might Play",
}

# The counters that were NOT NULL DEFAULT 0 on their detail table. On
# user_media_list every field is nullable, so an entry the viewer has no row
# for - or a row holding NULL, which is what a blank count on the Add or
# Modify form saves - would otherwise read back None where the column always
# said 0. The schemas accept None on the way in (`Optional[...] = 0`), and
# every read serves it as 0: "read zero chapters" and "never recorded" read
# the same, and inventing a distinction here would be a data change dressed
# up as a move.
#
# `ep_fin` is deliberately absent: it was nullable on the anime, tv_shows and
# cartoons tables, so None is a value it always could have had - and hentai
# reads it the same way.
LIST_FIELD_DEFAULTS: dict[str, int | bool] = {
    # NOT NULL on the row; an entry the viewer has no row for is unpinned.
    "is_pinged": False,
    "vol_fin": 0,
    "vol_fin_page": 0,
    "ch_fin": 0,
    "arc_fin": 0,
    "ch_fin_in_arc": 0,
    "issue_fin": 0,
    "page_fin": 0,
}

# Every payload key that lives on the list row, per type. The status key is
# included and is translated to `status` on the way in and back on the way out.
#
# time_fin ("Paused at") belongs to the six watching types and to nothing else:
# a playback position means nothing for a page count or a save file.
#
# is_pinged belongs to the nine ordinary types: it puts the entry in the
# dashboard's Pinged division, and the dashboard draws no gated type.
LIST_FIELDS: dict[str, tuple[str, ...]] = {
    "anime": (
        "watching_status", "my_rating", "ep_fin", "time_fin", "my_watch_day",
        "completed_at", "is_pinged",
    ),
    "anime-movie": (
        "watching_status", "my_rating", "time_fin", "completed_at", "is_pinged",
    ),
    "movie": ("watching_status", "my_rating", "time_fin", "completed_at", "is_pinged"),
    "tv-show": (
        "watching_status", "my_rating", "ep_fin", "time_fin", "completed_at",
        "is_pinged",
    ),
    "cartoon": (
        "watching_status", "my_rating", "ep_fin", "time_fin", "completed_at",
        "is_pinged",
    ),
    "manga": (
        "reading_status", "my_rating", "vol_fin", "vol_fin_page", "ch_fin",
        "completed_at", "is_pinged",
    ),
    "book": (
        "reading_status", "my_rating", "vol_fin", "arc_fin", "ch_fin",
        "ch_fin_in_arc", "progress_display", "completed_at", "is_pinged",
    ),
    "comic": ("reading_status", "my_rating", "issue_fin", "completed_at", "is_pinged"),
    "game": ("playing_status", "my_rating", "completed_at", "is_pinged"),
    # page_fin is JP's counter and ch_fin KR's; the other is cleared on every
    # write (app/services/domain/h_comic.py). usefulness is personal, like
    # my_rating.
    "h-comic": (
        "reading_status", "my_rating", "page_fin", "ch_fin", "usefulness",
        "completed_at",
    ),
    # Cartoon's episode counter. usefulness is h-comic's column and
    # vocabulary.
    "hentai": (
        "watching_status", "my_rating", "ep_fin", "time_fin", "usefulness",
        "completed_at",
    ),
    # Game's, plus the usefulness h-comic introduced. No progress counter.
    "h-game": ("playing_status", "my_rating", "completed_at", "usefulness"),
}


def acting_user_id(db: Session, viewer) -> Optional[UUID]:
    """
    Whose list the request reads and writes. None when nobody is asking.

    There is deliberately **no fallback**. Steps 1 and 2 kept one - an
    unresolved viewer became the lowest-username admin - so that the list
    columns stayed visible on the public pages while the data model went
    multi-user underneath. That made a stranger read one person's statuses,
    ratings and progress as though they were facts about the work, and picked
    *which* person by an accident of username sort. A status is a claim about
    somebody; with nobody asking there is no one to make it about, so the
    fields come back empty.

    `db` is now unused and kept in the signature on purpose: eight call sites
    pass it, and the answer to "whose list is this?" is the sort of thing that
    acquires a query again later.

    Not to be confused with installation_owner_id() below, which answers a
    different question and does still name somebody.
    """
    if viewer is not None and getattr(viewer, "user_id", None) is not None:
        return viewer.user_id
    return None


def installation_owner_id(db: Session) -> Optional[UUID]:
    """
    Whose rows a restore or a pipeline writes. NOT a visibility rule.

    A Sheets restore and the Calculate pipeline both have to file their rows
    under an account: the sheet holds one person's collection and carries no
    owner column, and `user_media_list.user_id` is NOT NULL. That is a
    data-ownership question, and it survives the removal of the visibility
    fallback because it was never the same question - it just happened to
    share an implementation, which is how a stranger came to be shown somebody
    else's ratings.

    The answer is DATA: `users.is_installation_owner`, a partial-unique flag
    so at most one account holds it. Its holder is the owner whatever its
    status - the flag is a deliberate choice, and a disabled owner's rows are
    still theirs - unless its role is `admin`: no admin account is ever the
    owner, and an admin flag holder is passed over for the fallback.

    With nobody holding the flag - a fresh install, or a restore from a sheet
    backed up before the column existed - the owner is the first `active`
    account, by username, whose role is not `admin`, `guest` or `shared`
    (NEVER_OWNER_ROLE_NAMES, by role name). The admin keeps no personal data;
    a shared account is several people's, and the seed creates two on every
    boot; a pending registrant is a stranger until approved, and a disabled
    account cannot sign in to see what was filed under it.

    Otherwise None - never the admin. Every caller treats None as "nobody to
    file under" and skips: Pull counts the owner-dependent rows it could not
    restore and says so in its report, and Calculate derives nothing.

    Nothing on a request path may call this. If a route needs to know who is
    asking, the answer is acting_user_id() and it is allowed to be None.
    """
    # An admin-role flag holder is passed over: no admin account may be the
    # owner. Pull and boot never leave the flag on one (pull.py's Users tab,
    # seed.ensure_no_admin_installation_owner), so this only matters for a
    # hand-edited database - whose rows then go to the fallback below rather
    # than to an account that keeps no personal data.
    owner = (
        db.query(models.User)
        .join(models.Role, models.User.role_id == models.Role.system_id)
        .filter(
            models.User.is_installation_owner,
            models.Role.name != ADMIN_ROLE_NAME,
        )
        .first()
    )
    if owner is not None:
        return owner.id

    owner = (
        db.query(models.User)
        .join(models.Role, models.User.role_id == models.Role.system_id)
        .filter(
            models.Role.name.notin_(NEVER_OWNER_ROLE_NAMES),
            models.User.status == USER_STATUS_ACTIVE,
        )
        .order_by(models.User.username)
        .first()
    )
    return owner.id if owner is not None else None


def no_owner_message(skipped: int) -> str:
    """
    The report line for rows a pipeline could not file because
    installation_owner_id() answered None. Pull and Calculate both use it, so
    the "nobody to file under" case reads the same wherever it surfaces and is
    never folded into a generic skip count.
    """
    return f"no installation owner: {skipped} row(s) skipped"


def list_row(db: Session, user_id: Optional[UUID], media_id: UUID):
    """One user's row for one entry, or None. Never creates."""
    if user_id is None:
        return None
    return (
        db.query(models.UserMediaList)
        .filter(
            models.UserMediaList.user_id == user_id,
            models.UserMediaList.media_id == media_id,
        )
        .first()
    )


def ensure_list_row(db: Session, user_id: UUID, media_id: UUID, media_type: str):
    """
    The user's row for this entry, created at the type's default status if it
    does not exist. Added to the session but not committed - the caller owns
    the transaction.
    """
    row = list_row(db, user_id, media_id)
    if row is not None:
        return row
    row = models.UserMediaList(
        system_id=uuid.uuid4(),
        user_id=user_id,
        media_id=media_id,
        status=DEFAULT_STATUS[media_type],
    )
    db.add(row)
    db.flush()
    return row


def _rows_by_media(db: Session, user_id: Optional[UUID], media_ids: list[UUID]) -> dict:
    """One query for a whole page of entries, never one per entry."""
    if user_id is None or not media_ids:
        return {}
    rows = (
        db.query(models.UserMediaList)
        .filter(
            models.UserMediaList.user_id == user_id,
            models.UserMediaList.media_id.in_(media_ids),
        )
        .all()
    )
    return {row.media_id: row for row in rows}


def attach_list_fields(db: Session, media_type: str, entries, user_id) -> None:
    """
    Put the viewer's personal values back on the ORM instances before they are
    serialized.

    The response schema reads from attributes and the columns are gone, so the
    values have to be set on the object - the same trick attach_plan_flag uses
    for its virtual flags. A plain instance attribute is enough; SQLAlchemy
    does not manage it.

    An entry the viewer has no list row for gets the type's default status and
    None for everything else, which is exactly what the detail row used to
    hold for an untouched entry.

    A `user_id` of None means **nobody is asking**, and that is not the same
    thing as "asked, and has not touched this". The default status is a claim
    about a person - "Might Watch" says somebody might - so with no person it
    is not made: every personal field is left unset, and the response schemas
    render them null. Setting the default here instead would print
    "Might Watch" against every entry in the library to a logged-out visitor,
    which reads as a statement rather than an absence.
    """
    if user_id is None:
        return

    if isinstance(entries, Iterable) and not hasattr(entries, "system_id"):
        items = list(entries)
    else:
        items = [entries]
    if not items:
        return
    rows = _rows_by_media(db, user_id, [e.system_id for e in items])
    status_field = STATUS_FIELD[media_type]
    fields = LIST_FIELDS[media_type]
    for entry in items:
        row = rows.get(entry.system_id)
        for field in fields:
            if field == status_field:
                value = row.status if row is not None else DEFAULT_STATUS[media_type]
            else:
                value = getattr(row, field) if row is not None else None
                if value is None and field in LIST_FIELD_DEFAULTS:
                    value = LIST_FIELD_DEFAULTS[field]
            setattr(entry, field, value)


def attach_unit_ratings(db: Session, media_type: str, entries, user_id) -> None:
    """Put the reader's per-unit rating and remark back on a book's units.

    Both live on user_book_unit_rating, one row per reader, but
    BookUnitResponse still declares my_rating and remark and reads them off
    the ORM object - so without this every unit serialises them as None. The
    same trick attach_list_fields uses, one level down. A guest (user_id
    None) reads None for both.

    Book-only, and one query for every unit of every entry passed, not one
    per unit.
    """
    if media_type != "book":
        return
    if isinstance(entries, Iterable) and not hasattr(entries, "system_id"):
        items = list(entries)
    else:
        items = [entries]
    units = [u for e in items for u in (getattr(e, "units", None) or [])]
    if not units:
        return

    rows = {}
    if user_id is not None:
        rows = {
            r.unit_id: r
            for r in db.query(models.UserBookUnitRating)
            .filter(
                models.UserBookUnitRating.user_id == user_id,
                models.UserBookUnitRating.unit_id.in_([u.system_id for u in units]),
            )
            .all()
        }
    for unit in units:
        row = rows.get(unit.system_id)
        unit.my_rating = row.my_rating if row is not None else None
        unit.remark = row.remark if row is not None else None


def split_list_payload(media_type: str, payload: dict) -> tuple[dict, dict]:
    """
    Split a write payload into (catalogue keys, personal keys).

    A key this type does not own stays in the catalogue half deliberately: it
    then hits the model the way it always did and raises the usual unknown-
    column error, instead of being silently dropped into a list row that has
    no meaning for it.
    """
    fields = set(LIST_FIELDS[media_type])
    catalog = {k: v for k, v in payload.items() if k not in fields}
    personal = {k: v for k, v in payload.items() if k in fields}
    return catalog, personal


def clean_time_fin(value) -> Optional[str]:
    """
    A paused position as stored: the text stripped, a blank as NULL.

    Nothing else. It is free text on purpose - "1:10:00", "14:35", "after the
    OP" - so it is never parsed or checked against a format.
    """
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def clear_stale_time_fin(
    row, personal: dict, status_before, ep_fin_before, time_fin_before
) -> None:
    """
    Drop a paused position the write just made stale. Runs after the payload
    has been applied, with what the row held before it.

    Two rules:

    1. **Becoming Completed** - the status moving from outside
       COMPLETED_WATCH_STATUSES into it - clears time_fin, whatever else the
       write carried: a finished work has nothing paused part-way. A write
       that re-sends Completed on a row that already was Completed is not
       becoming anything, so a rewatch can record where it paused.
    2. **ep_fin changing**, up or down or to blank, clears time_fin: the
       position belonged to the episode after the old count, and a new count
       points at another episode - unless the same write sets a NEW non-empty
       time_fin, one that differs from what the row held, in which case the
       writer has said where the episode is paused and that value stands.
       Re-sending the stored value is not new: the Modify form sends every
       field back as it loaded them, and changing the episode there must
       still clear it.

    Mark completed (and a PATCH that carries ep_fin to its total) finishes
    through mark_tv_list / mark_movie_list, which clear time_fin themselves.
    """
    if (
        status_before not in COMPLETED_WATCH_STATUSES
        and row.status in COMPLETED_WATCH_STATUSES
    ):
        row.time_fin = None
        return

    # A blank count reads as 0, so a form sending a blank back over 0 (or 0
    # over a blank) has not moved anything.
    moved = "ep_fin" in personal and (row.ep_fin or 0) != (ep_fin_before or 0)
    if not moved:
        return
    sent_new = (
        "time_fin" in personal
        and row.time_fin is not None
        and row.time_fin != time_fin_before
    )
    if not sent_new:
        row.time_fin = None


def finish_list_row(row, entry, spec) -> None:
    """
    The personal half of finishing an entry: the type's mark_completed_list,
    and the completed_at stamp when the row was not completed before
    (apply_list_completion_timestamp). The catalogue half (spec.mark_completed)
    is the caller's to run, and only a catalogue write runs it.
    """
    status_before = row.status
    spec.mark_completed_list(row, entry)
    apply_list_completion_timestamp(row, row.status, status_before)
    row.updated_at = get_taipei_now()


def write_list_payload(
    row,
    entry,
    personal: dict,
    spec,
    *,
    complete_on_total: bool,
    stamp_status: bool,
    catalog_keys: Iterable[str] = (),
) -> bool:
    """
    Apply a personal payload to one account's row with the tracker's rules,
    for every path that writes a list row: the entry endpoints and
    PUT /api/me/list.

    The payload goes through apply_list_payload, a Completed status stamps
    completed_at when `stamp_status` asks for it, and the type's
    progress_hook_list runs after the payload, never before, because the
    derivation folds the cursor the writer just sent. With
    `complete_on_total`, a write that carries any of the type's progress
    counters up to its total finishes the row, exactly as Mark completed would; a payload naming
    a status of its own is left alone - the writer said what the status is.

    `stamp_status` is False for the catalogue entry endpoints, which are the
    admin edit form's save: completed_at dates a finish, and saving a form is
    not one, so the status is written and the stamp is left exactly as it
    was, null or set. A finish by count still stamps - finish_list_row
    always does.

    Two limits refuse the write with CountRefused, before anything is
    applied or after everything is (R7, app/services/domain/count_limits.py):
    a negative count in the payload, and a row left above the total it
    displays. The second is checked against the row as the write leaves it -
    after the cursor is derived and a finish by count has run - and only when
    the write carried the value, its total or what picks the total:
    `catalog_keys` are the catalogue keys a catalogue write carried, so
    lowering a total below the writer's own progress is refused too. Another
    account's row never blocks a write; a Pull, which does not come through
    here, keeps whatever the sheet held.

    Returns True when this write finished the row, so a catalogue write can
    run the work's catalogue half as well. `spec` is the type's MediaSpec.
    """
    problem = below_zero_problem(personal)
    if problem:
        raise CountRefused(problem)
    media_type = spec.owner_type
    status_field = STATUS_FIELD[media_type]
    counter = spec.progress_counter if complete_on_total else None
    counts_before = counter(row, entry) if counter else None
    status_before = row.status
    apply_list_payload(row, personal, media_type)
    if stamp_status:
        apply_list_completion_timestamp(row, personal.get(status_field), status_before)
    if spec.progress_hook_list is not None:
        spec.progress_hook_list(row, entry)
    check_list_write(media_type, row, entry, set(personal) | set(catalog_keys))
    if counter and status_field not in personal:
        if reached_any_total(counts_before, counter(row, entry)):
            finish_list_row(row, entry, spec)
            return True
    return False


def apply_list_payload(row, personal: dict, media_type: str) -> None:
    """
    Apply a personal payload to a list row, translating the status key.

    Every request path that writes a list row comes through here - the entry
    endpoints' create, PUT and PATCH, and the caller's own PUT /api/me/list -
    so the time_fin rules live here rather than in each of them.
    """
    status_field = STATUS_FIELD[media_type]
    status_before = row.status
    ep_fin_before = row.ep_fin
    time_fin_before = row.time_fin
    for key, value in personal.items():
        if key == status_field:
            # A status is NOT NULL; a payload explicitly clearing it falls
            # back to the type's default rather than failing at COMMIT.
            row.status = value if value is not None else DEFAULT_STATUS[media_type]
        elif key == "time_fin":
            row.time_fin = clean_time_fin(value)
        elif key == "is_pinged":
            # NOT NULL: a null from an untyped payload reads as unpinned.
            row.is_pinged = bool(value)
        elif key == "completed_at":
            # A date alone keeps the stored time on the stored day.
            row.completed_at = resolve_completed_at(row.completed_at, value)
        else:
            setattr(row, key, value)
    if "time_fin" in LIST_FIELDS[media_type]:
        clear_stale_time_fin(
            row, personal, status_before, ep_fin_before, time_fin_before
        )
    row.updated_at = get_taipei_now()


def join_list(query, model, user_id: Optional[UUID]):
    """
    Outer-join the viewer's list rows onto a media query so a filter or an
    order_by can name a personal column.

    OUTER, not inner: an entry the viewer has never touched has no row and
    must still appear in the catalogue listing. Filters that compare against a
    status therefore have to allow for NULL - see _factory's list_entries.
    """
    if user_id is None:
        return query
    return query.outerjoin(
        models.UserMediaList,
        (models.UserMediaList.media_id == model.system_id)
        & (models.UserMediaList.user_id == user_id),
    )
