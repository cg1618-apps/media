"""
Note sections marked Not needed, on a game or an h-game.

A game's notes run to some fifty sections, and most games need a handful of
them. A catalogue editor marks the rest Not needed, and the detail page leaves
a marked section out - for every viewer, since the mark is the game's, not
anyone's own. The Modify page still shows a marked section, with its mark, so
it can be unmarked.

The marks are one JSONB value per game, `note_section_marks` on `games` and
`h_game`, holding only the marked sections: {"lore": "not_needed"}. NULL is
none, never {}, so the sheet cell stays blank. It sits on the type's own table,
as `field_marks` does, so Backup and Pull carry it as one more column of the
Game and H-Game tabs.

A section may be marked whether or not it holds rows: marking hides, it never
deletes. "Mark empty sections" marks only those that hold no rows, and the
Control Center's check lists each marked section that does - counted over
every row, every account's personal rows included, which is why both are
decided here rather than in the browser, which sees only its viewer's own.

The marks are written by the media entry's own save (`marks_writer`).
"""

from typing import Iterable, Optional
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models import Meme, Note, Quote
from app.services.rbac.gated_types import unseeable_gated_types
from app.utils.media_resolver import MEDIA_TABLES
from app.utils.note_sections import (
    SHAPE_EXTERNAL,
    NoteSection,
    label_for,
    sections_for,
)

NOT_NEEDED = "not_needed"

# The media types a section can be marked on: game, and h-game, which reuses
# game's notes.
MARKABLE_TYPES: tuple[str, ...] = ("game", "h-game")

# The external sections, each backed by a table of its own, and the model
# whose rows count as that section's.
_EXTERNAL_MODELS = {"quotes": Quote, "memes": Meme}


class UnknownNoteSection(ValueError):
    """A section key the media type's detail page does not show."""


def markable_sections(media_type: str) -> list[NoteSection]:
    """
    The sections that can be marked on this type, in display order: every
    section the detail page would show. A `hidden` section (music_status) is
    never a card, so it has nothing to hide.
    """
    return [s for s in sections_for(media_type) if not s.hidden]


def checked_sections(media_type: str, keys: Iterable[str]) -> dict[str, str]:
    """A marks value for `keys`, refusing any key the type cannot mark."""
    known = {s.key for s in markable_sections(media_type)}
    keys = list(dict.fromkeys(keys))
    unknown = [k for k in keys if k not in known]
    if unknown:
        label = MEDIA_TABLES[media_type].label
        raise UnknownNoteSection(f"No such note section on {label}: {', '.join(unknown)}")
    return {k: NOT_NEEDED for k in keys}


def marked_sections(marks: Optional[dict]) -> frozenset[str]:
    """The section keys `marks` holds as Not needed."""
    return frozenset(k for k, v in (marks or {}).items() if v == NOT_NEEDED)


def _stored(marks: dict[str, str]) -> Optional[dict[str, str]]:
    """NULL rather than {} for a game with no marks, so the sheet cell is blank."""
    return dict(sorted(marks.items())) or None


def section_row_counts(db: Session, entry_ids: Iterable[UUID]) -> dict[UUID, dict[str, int]]:
    """
    {entry id: {section key: rows}} for each of `entry_ids`, counting every
    row the entry holds in a section: catalogue rows and every account's
    personal rows alike, and the entry's quotes and memes for the two
    external sections. A section holding nothing is absent.
    """
    ids = list(entry_ids)
    counts: dict[UUID, dict[str, int]] = {i: {} for i in ids}
    if not ids:
        return counts
    for media_id, section, n in (
        db.query(Note.media_id, Note.section, func.count())
        .filter(Note.media_id.in_(ids))
        .group_by(Note.media_id, Note.section)
    ):
        counts[media_id][section] = n
    for key, model in _EXTERNAL_MODELS.items():
        for media_id, n in (
            db.query(model.media_id, func.count())
            .filter(model.media_id.in_(ids))
            .group_by(model.media_id)
        ):
            counts[media_id][key] = n
    return counts


def set_marks(media_type: str, entry, keys: Iterable[str]) -> Optional[dict]:
    """
    Replace the game's marks with `keys`, whatever the sections hold. A mark
    already stored on a section the registry no longer has is dropped rather
    than refused: the form only sends back what it read, and a Save must not
    be blocked by it.
    """
    known = {s.key for s in markable_sections(media_type)}
    stale = marked_sections(entry.note_section_marks) - known
    entry.note_section_marks = _stored(
        checked_sections(media_type, [k for k in keys if k not in stale])
    )
    return entry.note_section_marks


def marks_writer(media_type: str):
    """
    The `nested_collections` adapter for an entry payload's
    `not_needed_sections`: the whole set of marked section keys, written with
    the rest of the save. An unknown section is a 422, rolled back first so a
    refused save leaves nothing behind.
    """

    def write(db: Session, entry, value, viewer=None) -> None:
        if value is None:
            return
        try:
            set_marks(media_type, entry, value)
        except UnknownNoteSection as exc:
            db.rollback()
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    return write


def empty_sections(db: Session, media_type: str, entry) -> list[str]:
    """The sections of the game that hold no rows, in display order."""
    held = section_row_counts(db, [entry.system_id])[entry.system_id]
    return [s.key for s in markable_sections(media_type) if not held.get(s.key)]


def _visible_types(db: Session, viewer) -> tuple[str, ...]:
    hidden = unseeable_gated_types(db, viewer)
    return tuple(t for t in MARKABLE_TYPES if t not in hidden)


def find_marked_sections_with_rows(db: Session, viewer=None) -> dict:
    """
    Every section of a game or h-game that is marked Not needed and still
    holds rows: one row per (media entry, section), sorted by name, then by
    the section's place on the page. Read-only. H-Game is left out for a
    viewer whose mode cannot see it.
    """
    rows = []
    order_of = {s.key: i for i, s in enumerate(markable_sections("game"))}
    order_of.update(
        (s.key, len(order_of) + i)
        for i, s in enumerate(markable_sections("h-game"))
        if s.key not in order_of
    )
    for media_type in _visible_types(db, viewer):
        model = MEDIA_TABLES[media_type].model
        entries = db.query(model).filter(model.note_section_marks.isnot(None)).all()
        counts = section_row_counts(db, [e.system_id for e in entries])
        sections = {s.key: s for s in markable_sections(media_type)}
        for entry in entries:
            held = counts[entry.system_id]
            for key in marked_sections(entry.note_section_marks):
                section = sections.get(key)
                if section is None or not held.get(key):
                    continue
                rows.append(
                    {
                        "system_id": str(entry.system_id),
                        "public_id": entry.public_id,
                        "media_type": media_type,
                        "name": entry.display_name,
                        "section": key,
                        "section_label": label_for(section, media_type),
                        "external": section.shape == SHAPE_EXTERNAL,
                        "row_count": held[key],
                    }
                )
    rows.sort(key=lambda r: (r["name"].casefold(), r["media_type"], order_of[r["section"]]))
    return {"status": "success", "rows": rows, "count": len(rows)}


def clear_marks(db: Session, items: Iterable[tuple[UUID, str]], viewer=None) -> dict:
    """
    Clear the Not needed mark on each (media entry, section) that still
    qualifies: a game or h-game the viewer may see, the section still marked,
    and still holding rows. One that no longer does is skipped and counted.
    """
    wanted = list(dict.fromkeys(items))
    types = _visible_types(db, viewer)
    cleared = 0
    for system_id, key in wanted:
        entry = None
        for media_type in types:
            entry = db.get(MEDIA_TABLES[media_type].model, system_id)
            if entry is not None:
                break
        if entry is None or key not in marked_sections(entry.note_section_marks):
            continue
        if not section_row_counts(db, [system_id])[system_id].get(key):
            continue
        entry.note_section_marks = _stored(
            {k: NOT_NEEDED for k in marked_sections(entry.note_section_marks) if k != key}
        )
        cleared += 1
    db.commit()

    skipped = len(wanted) - cleared
    message = f"Cleared {cleared} Not needed mark{'s' if cleared != 1 else ''}."
    if skipped:
        message += f" Skipped {skipped} no longer marked or empty, or already gone."
    return {
        "status": "success",
        "message": message,
        "cleared_count": cleared,
        "skipped_count": skipped,
    }
