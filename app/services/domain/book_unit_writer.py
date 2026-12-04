"""
Nested write for a book's units.

The media-router factory builds an entry with spec.model(**payload) and
assigns updates with a blind setattr loop, so a nested list has to come out
of the payload first — the same escape hatch pop_plan_flag uses. This
module owns what happens to that list.
"""

import uuid
from typing import Optional

from fastapi import HTTPException

from app.database import get_taipei_now
from app.models import BookUnit, UserBookUnitRating
from app.utils import release_date
from app.utils.constants import BOOK_UNIT_KINDS, BOOK_UNIT_KINDS_BY_TYPE

# The unit's release-date fields. A PUT/POST item has been through
# BookUnitWrite's validator already; a PATCH item is a raw dict, so
# _release_date checks it here rather than letting the ISO CHECK
# constraint answer with a 500.
UNIT_DATE_FIELDS = ("release_date_jp", "release_date_tw")


def _release_date(value) -> Optional[str]:
    """One unit date in canonical form, None for blank, or a 422."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    canonical = release_date.normalize(value)
    if canonical is None or not release_date.is_valid(canonical):
        raise HTTPException(
            status_code=422,
            detail=f"{value!r} is not a release date. Use YYYY, YYYY-MM, or YYYY-MM-DD.",
        )
    return canonical


def unit_kinds_for_type(book_type) -> tuple[str, ...]:
    """The unit kinds a book of this type may hold. A type with no entry in
    BOOK_UNIT_KINDS_BY_TYPE - none, or one off its list - holds volumes, as
    kindsForType in frontend/src/lib/bookUnits.js reads it."""
    return BOOK_UNIT_KINDS_BY_TYPE.get(book_type, ("volume",))


def _unit_id(value):
    if isinstance(value, str):
        try:
            return uuid.UUID(value)
        except ValueError:
            return None
    return value


def check_book_unit_kinds(db, entry, payload: dict) -> Optional[str]:
    """
    Why a book save cannot keep its units, or None - book's save_check
    (app/registry.py), run on the payload before anything is applied.

    Every unit the save leaves - the payload's `units` when it carries them,
    else the stored rows - must be of a kind the book's type allows
    (unit_kinds_for_type) and of one of BOOK_UNIT_KINDS. Only what the save
    changes is checked: a stored unit whose kind the save leaves as it is,
    under a type it leaves as it is, never blocks it. A type change checks
    every unit, so a book is retyped only once its units fit the new type.
    """
    stored_type = entry.type if entry is not None else None
    new_type = payload["type"] if "type" in payload else stored_type
    type_changed = entry is None or new_type != stored_type

    stored_units = {}
    if entry is not None and entry.system_id is not None:
        stored_units = {
            u.system_id: u.unit_kind
            for u in db.query(BookUnit).filter(BookUnit.book_id == entry.system_id)
        }
    if payload.get("units") is not None:
        units = []
        for item in payload["units"]:
            data = item if isinstance(item, dict) else item.model_dump()
            units.append((_unit_id(data.get("system_id")), data.get("unit_kind")))
    else:
        units = list(stored_units.items())

    allowed = unit_kinds_for_type(new_type)
    for unit_id, kind in units:
        unchanged = unit_id in stored_units and stored_units[unit_id] == kind
        if unchanged and not type_changed:
            continue
        if kind not in BOOK_UNIT_KINDS:
            return (
                f"Unit kind '{kind}' is not on its list "
                f"({', '.join(BOOK_UNIT_KINDS)})."
            )
        if kind not in allowed:
            what = f"A {new_type}" if new_type else "A book with no type"
            return (
                f"{what} holds {', '.join(allowed)} units, not {kind}; "
                "change or remove those units first."
            )
    return None


def write_book_units(db, entry, units, viewer=None) -> None:
    """
    Reconcile entry.units with the payload, in the caller's transaction.

    Rows carrying a system_id are updated, rows without one are inserted, and
    rows the payload omits are deleted. Passing None means "not supplied" and
    leaves the existing rows alone; passing [] clears them.

    Only the unit's own columns are written. A reader's rating of and remark
    on a unit are theirs, not the catalogue's, and are written only through
    PUT /api/me/book-units/{unit_id} (write_unit_rating below); a units item
    naming either key has it ignored here, so a catalogue save neither files
    the editor's opinion nor clears anybody's. The cover is not written here
    either: `cover_image_file` is the image library's mirror column, written on
    attach and clear (app/routers/images.py), and a units save from a form
    loaded before the cover changed must not put the old one back. `viewer`
    is unused: it is the signature every MediaTypeSpec.nested_collections
    writer shares.
    """
    if units is None:
        return

    existing = {
        u.system_id: u
        for u in db.query(BookUnit).filter(BookUnit.book_id == entry.system_id).all()
    }
    seen = set()

    for item in units:
        data = item if isinstance(item, dict) else item.model_dump()
        unit_id = data.get("system_id")
        # PUT/POST go through a pydantic schema, which parses this into a
        # UUID before it reaches us. PATCH's payload is a raw dict (see
        # apply_column_patch), so a JSON string survives untouched — coerce
        # it here rather than letting it fail the identity match below and
        # silently duplicate the row as an insert.
        if isinstance(unit_id, str):
            try:
                unit_id = uuid.UUID(unit_id)
            except ValueError:
                unit_id = None
        fields = {
            "unit_kind": data.get("unit_kind"),
            "position": data.get("position"),
            "unit_key": data.get("unit_key"),
            "name_cn": data.get("name_cn"),
            "name_en": data.get("name_en"),
            # Guarded by ck_book_unit_ch_count_arc_only; normalise here so a
            # client that leaves a stale count on a re-kinded row cannot trip
            # the constraint.
            "ch_count": data.get("ch_count") if data.get("unit_kind") == "arc" else None,
            **{name: _release_date(data.get(name)) for name in UNIT_DATE_FIELDS},
        }

        row = existing.get(unit_id) if unit_id else None
        if row is None:
            row = BookUnit(system_id=uuid.uuid4(), book_id=entry.system_id, **fields)
            db.add(row)
        else:
            for key, value in fields.items():
                setattr(row, key, value)
        seen.add(row.system_id)

    for unit_id, row in existing.items():
        if unit_id not in seen:
            # The rating rows cascade with the unit (ondelete=CASCADE), so
            # nothing here has to chase them.
            db.delete(row)

    db.flush()
    db.refresh(entry)


def _blank_to_none(value) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    return value


def write_unit_rating(
    db, user_id, unit_id, changes: dict
) -> Optional[UserBookUnitRating]:
    """
    Apply `my_rating` and/or `remark` - only the keys present - to one
    reader's row for one unit. "" counts as clearing.

    A row left holding neither is deleted rather than kept holding None, so
    "never touched" and "cleared" do not become two different states in the
    table. Returns the row, or None when there is none afterwards. Not
    committed: the caller owns the transaction.
    """
    existing = (
        db.query(UserBookUnitRating)
        .filter(
            UserBookUnitRating.user_id == user_id,
            UserBookUnitRating.unit_id == unit_id,
        )
        .first()
    )
    rating = _blank_to_none(
        changes["my_rating"] if "my_rating" in changes
        else (existing.my_rating if existing else None)
    )
    remark = _blank_to_none(
        changes["remark"] if "remark" in changes
        else (existing.remark if existing else None)
    )
    if rating is None and remark is None:
        if existing is not None:
            db.delete(existing)
            db.flush()
        return None
    if existing is None:
        existing = UserBookUnitRating(
            system_id=uuid.uuid4(), user_id=user_id, unit_id=unit_id
        )
        db.add(existing)
    existing.my_rating = rating
    existing.remark = remark
    existing.updated_at = get_taipei_now()
    db.flush()
    return existing
