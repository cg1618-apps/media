"""
The Control Center check "Values not on their list", and the count
Calculate All reports from it.

Every fixed-choice value stored that its list does not offer
(fixed_choices.py): on media entries, on every account's list rows, on game
copies and book units, on franchises (each franchise_type token), on
characters and identities, on order steps and follows, on Plan rows (kind,
and a scope the kind and media type do not take), on notes (a kind or
status of a section with a fixed list) and on note marks (a personal value
with options). Tags are left out: their values are system options, which a
Sync widens.

Each row names the media entry or record, the field, the value and the list
it belongs to, and carries where to open it (`link_type`, `link_id` - the
Modify page's type and id; the owning media entry for a record with no page
of its own). Every list is fixed in code, so the fix is the data: a Modify
save that changes the value to one on its list.

Read-only and logs nothing. A record tied to a media entry the viewer cannot
see (enforcement.apply_media_visibility), or a franchise carrying a label
the viewer's mode hides, is left out and not counted. A None viewer - not a
request - sees everything.
"""

from typing import Optional

from sqlalchemy.orm import Session

from app import models
from app.registry import MEDIA_REGISTRY
from app.services.domain.book_unit_writer import unit_kinds_for_type
from app.services.domain.fixed_choices import (
    ENTRY_CHOICES,
    RECORD_CHOICES,
    FixedList,
    off_list_items,
)
from app.services.domain.user_list import LIST_FIELDS, STATUS_FIELD
from app.services.rbac.enforcement import (
    apply_franchise_visibility,
    apply_media_visibility,
)
from app.utils.note_sections import kinds_for, personal_values, section_by_key
from app.utils.plan_next_kinds import ALLOWED_SCOPES, KINDS, SCOPES


def _row(record, name, link_type, link_id, fixed: FixedList, value) -> dict:
    return {
        "record": record,
        "name": name,
        "link_type": link_type,
        "link_id": str(link_id) if link_id is not None else None,
        "field": fixed.label,
        "value": str(value),
        "list": list(fixed.values),
    }


def _report(out: list, record, name, link_type, link_id, fixed, stored) -> None:
    for value in off_list_items(fixed, stored):
        out.append(_row(record, name, link_type, link_id, fixed, value))


def _visible_media(db: Session, viewer) -> dict:
    """{media system_id: Media} for every media entry the viewer can see."""
    query = apply_media_visibility(db.query(models.Media), db, viewer)
    return {m.system_id: m for m in query}


def _media_entries(db: Session, media: dict, out: list) -> None:
    for spec in MEDIA_REGISTRY.values():
        columns = spec.model.__table__.columns
        fields = {
            key: fixed
            for key, fixed in ENTRY_CHOICES[spec.owner_type].items()
            if key in columns
        }
        if not fields:
            continue
        selected = [spec.model.system_id] + [columns[key] for key in fields]
        for row in db.query(*selected):
            entry = media.get(row[0])
            if entry is None:
                continue
            for index, fixed in enumerate(fields.values(), start=1):
                _report(
                    out, "Media entry", entry.display_name,
                    entry.media_type, entry.system_id, fixed, row[index],
                )


def _list_rows(db: Session, media: dict, out: list) -> None:
    rows = (
        db.query(models.UserMediaList, models.User.username)
        .join(models.User, models.User.id == models.UserMediaList.user_id)
        .all()
    )
    for row, username in rows:
        entry = media.get(row.media_id)
        if entry is None:
            continue
        media_type = entry.media_type
        choices = ENTRY_CHOICES[media_type]
        for key in LIST_FIELDS[media_type]:
            fixed = choices.get(key)
            if fixed is None:
                continue
            column = "status" if key == STATUS_FIELD[media_type] else key
            _report(
                out, f"List row ({username})", entry.display_name,
                media_type, entry.system_id, fixed, getattr(row, column),
            )


def _game_copies(db: Session, media: dict, out: list) -> None:
    fields = RECORD_CHOICES["game-copy"]
    for copy in db.query(models.GameCopy):
        entry = media.get(copy.game_id)
        if entry is None:
            continue
        for key, fixed in fields.items():
            _report(
                out, "Game copy", entry.display_name,
                entry.media_type, entry.system_id, fixed, getattr(copy, key),
            )


def _book_units(db: Session, media: dict, out: list) -> None:
    rows = db.query(models.BookUnit, models.Book.type).join(
        models.Book, models.Book.system_id == models.BookUnit.book_id
    )
    for unit, book_type in rows:
        entry = media.get(unit.book_id)
        if entry is None:
            continue
        allowed = FixedList(
            f"Unit kind ({book_type or 'no type'})", unit_kinds_for_type(book_type)
        )
        record = f"Book unit {unit.unit_key}" if unit.unit_key else "Book unit"
        _report(
            out, record, entry.display_name,
            "book", entry.system_id, allowed, unit.unit_kind,
        )


def _franchises(db: Session, viewer, out: list) -> None:
    fixed = RECORD_CHOICES["franchise"]["franchise_type"]
    query = apply_franchise_visibility(db.query(models.Franchise), db, viewer)
    for franchise in query:
        _report(
            out, "Franchise", franchise.display_name,
            "franchise", franchise.system_id, fixed, franchise.franchise_type,
        )


def _characters(db: Session, out: list) -> None:
    for model, record, link_type, owner in (
        (models.Character, "Character", "character", "character"),
        (models.CharacterIdentity, "Identity", "character", "character-identity"),
    ):
        fields = RECORD_CHOICES[owner]
        for row in db.query(model):
            link_id = getattr(row, "character_id", None) or row.system_id
            for key, fixed in fields.items():
                _report(
                    out, record, row.display_name,
                    link_type, link_id, fixed, getattr(row, key),
                )


def _orders(db: Session, media: dict, out: list) -> None:
    item_fixed = RECORD_CHOICES["order-item"]["importance"]
    rows = db.query(models.OrderItem, models.OrderList).join(
        models.OrderList, models.OrderList.system_id == models.OrderItem.list_id
    )
    for item, order in rows:
        entry = media.get(item.media_id)
        if item.media_id is not None and entry is None:
            continue
        name = (
            f"{order.display_name} - {entry.display_name}"
            if entry
            else order.display_name
        )
        _report(
            out, "Order step", name,
            entry.media_type if entry else None,
            entry.system_id if entry else None,
            item_fixed, item.importance,
        )
    follow_fixed = RECORD_CHOICES["order-follow"]["importance"]
    rows = (
        db.query(models.OrderFollow, models.OrderList, models.User.username)
        .join(models.OrderList, models.OrderList.system_id == models.OrderFollow.list_id)
        .join(models.User, models.User.id == models.OrderFollow.user_id)
    )
    for follow, order, username in rows:
        _report(
            out, f"Order follow ({username})", order.display_name,
            None, None, follow_fixed, follow.importance,
        )


def _plans(db: Session, media: dict, out: list) -> None:
    kind_fixed = FixedList("Plan kind", KINDS)
    rows = db.query(models.PlanNext, models.User.username).join(
        models.User, models.User.id == models.PlanNext.user_id
    )
    for plan, username in rows:
        if plan.media_id is not None and plan.media_id not in media:
            continue
        entry = media.get(plan.media_id)
        record = f"Plan ({username}, {plan.media_type})"
        name = entry.display_name if entry else plan.scope
        link_type = entry.media_type if entry else None
        link_id = entry.system_id if entry else None
        _report(out, record, name, link_type, link_id, kind_fixed, plan.kind)
        allowed = ALLOWED_SCOPES.get(plan.kind, {}).get(plan.media_type)
        if allowed is not None:
            scope_fixed = FixedList(
                "Plan scope", tuple(s for s in SCOPES if s in allowed)
            )
            _report(out, record, name, link_type, link_id, scope_fixed, plan.scope)


def _note_owner(note, media: dict):
    """(name, link_type, link_id) of a note's owner, or None when it is a
    media entry the viewer cannot see."""
    if note.media_id is not None:
        entry = media.get(note.media_id)
        if entry is None:
            return None
        return entry.display_name, entry.media_type, entry.system_id
    return None, note.owner_type, note.owner_id


def _notes(db: Session, media: dict, out: list) -> None:
    for note in db.query(models.Note):
        section = section_by_key(note.section or "")
        if section is None or section.fields:
            # A structured section's kind and status are its fields', which
            # its own validation owns.
            continue
        owner = _note_owner(note, media)
        if owner is None:
            continue
        name, link_type, link_id = owner
        record = f"Note ({section.key})"
        if note.kind and not (section.kind_category or section.kind_is_group):
            kinds = kinds_for(section, note.owner_type)
            if kinds:
                _report(
                    out, record, name, link_type, link_id,
                    FixedList("Note kind", kinds), note.kind,
                )
        if note.status and section.statuses and not section.personal_status:
            _report(
                out, record, name, link_type, link_id,
                FixedList("Note status", section.statuses), note.status,
            )


def _note_marks(db: Session, media: dict, out: list) -> None:
    rows = (
        db.query(models.NoteMark, models.Note, models.User.username)
        .join(models.Note, models.Note.system_id == models.NoteMark.note_id)
        .join(models.User, models.User.id == models.NoteMark.user_id)
    )
    for mark, note, username in rows:
        section = section_by_key(note.section or "")
        if section is None:
            continue
        owner = _note_owner(note, media)
        if owner is None:
            continue
        name, link_type, link_id = owner
        for value in personal_values(section):
            if not value.options:
                continue
            _report(
                out, f"Note mark ({username}, {section.key})", name,
                link_type, link_id,
                FixedList(value.key.replace("_", " ").capitalize(), value.options),
                (mark.values or {}).get(value.key),
            )


def find_values_not_on_list(db: Session, viewer: Optional[object]) -> dict:
    """`{count, rows: [{record, name, link_type, link_id, field, value,
    list}]}`, in the order the sources are listed above."""
    media = _visible_media(db, viewer)
    out: list[dict] = []
    _media_entries(db, media, out)
    _list_rows(db, media, out)
    _game_copies(db, media, out)
    _book_units(db, media, out)
    _franchises(db, viewer, out)
    _characters(db, out)
    _orders(db, media, out)
    _plans(db, media, out)
    _notes(db, media, out)
    _note_marks(db, media, out)
    return {"count": len(out), "rows": out}
