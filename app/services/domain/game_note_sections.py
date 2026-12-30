"""
專屬系統 Unique Systems: the note sections one game defines for itself.

A definition (`game_note_section`) is turned into the same NoteSection the
registry is made of, so validation, marks, grouping, reordering and the page
treat its rows as any structured section's. What tells the two apart is the
key: a row's `note.section` is `custom:<definition id>`.

`resolve_section` is `section_by_key` for a caller holding a session: the
registry first, then the definitions. A caller that only asks about registry
rules (pull's one-per-kind, the off-list check) keeps `section_by_key`, to
which a custom key is an unknown section.
"""

import uuid
from dataclasses import replace
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app.models import GameNoteSection, Note
from app.utils.note_sections import (
    CUSTOM_SECTION_PREFIX,
    FIELD_LINKS,
    FIELD_SELECT,
    FIELD_TEXT,
    FIELD_TEXTAREA,
    SCOPE_CATALOG,
    SHAPE_STRUCTURED,
    UNIQUE_SYSTEMS_GROUP,
    NoteField,
    NoteSection,
    section_by_key,
)

# The media types that define sections of their own.
CUSTOM_SECTION_OWNERS: tuple[str, ...] = ("game",)

# What the editor offers. `number` is stored as text, as every stat value is
# ("40/60" is one), and differs only in having - and + when it is personal.
TYPE_NUMBER = "number"
TYPE_CHOICE = "choice"
FIELD_TYPES: tuple[str, ...] = (
    FIELD_TEXT,
    FIELD_TEXTAREA,
    TYPE_NUMBER,
    TYPE_CHOICE,
    FIELD_LINKS,
)
GROUPABLE_TYPES = (FIELD_TEXT, TYPE_CHOICE)
NAME_LABEL = "Name"


class SectionRefused(ValueError):
    """A definition that cannot be stored. The router answers 422."""


# --- Definition to section --------------------------------------------------


def key_of(row: GameNoteSection) -> str:
    return f"{CUSTOM_SECTION_PREFIX}{row.system_id}"


def _note_field(field: dict, section_key: str) -> NoteField:
    kind = field["type"]
    common = {
        "key": field["key"],
        "label": field["label"],
        "personal": bool(field.get("personal")),
        "view_named": True,
    }
    if kind == FIELD_LINKS:
        return NoteField(
            key=field["key"], label=field["label"], type=FIELD_LINKS, column="links"
        )
    if kind == TYPE_CHOICE:
        return NoteField(
            type=FIELD_SELECT, options=tuple(field.get("options") or ()), **common
        )
    if field.get("group"):
        # Free text a section groups by is a select with no closed list, and
        # suggests the groups the section already has.
        return NoteField(type=FIELD_SELECT, suggest_kind_from=section_key, **common)
    if kind == FIELD_TEXTAREA:
        return NoteField(type=FIELD_TEXTAREA, **common)
    return NoteField(
        type=FIELD_TEXT,
        quick_edit=kind == TYPE_NUMBER and common["personal"],
        **common,
    )


def as_note_section(row: GameNoteSection) -> NoteSection:
    """The definition as a registry entry would state it, removed fields out."""
    key = key_of(row)
    live = [f for f in row.fields or [] if not f.get("removed")]
    return NoteSection(
        key=key,
        shape=SHAPE_STRUCTURED,
        label=row.title,
        owners=CUSTOM_SECTION_OWNERS,
        scope=SCOPE_CATALOG,
        group=UNIQUE_SYSTEMS_GROUP,
        fields=(
            NoteField(key="name", label=NAME_LABEL, column="title"),
            *(_note_field(f, key) for f in live),
        ),
        groupable_by=next((f["key"] for f in live if f.get("group")), None),
    )


def definition_of(db: Session, key: Optional[str]) -> Optional[GameNoteSection]:
    """The definition a `note.section` value names, or None."""
    if not (key or "").startswith(CUSTOM_SECTION_PREFIX):
        return None
    try:
        system_id = uuid.UUID(key[len(CUSTOM_SECTION_PREFIX) :])
    except ValueError:
        return None
    return db.get(GameNoteSection, system_id)


def resolve_section(db: Session, key: Optional[str]) -> Optional[NoteSection]:
    """`section_by_key`, the games' own sections included."""
    section = section_by_key(key or "")
    if section is not None:
        return section
    row = definition_of(db, key)
    return as_note_section(row) if row is not None else None


def sections_of_game(db: Session, game_id) -> list[GameNoteSection]:
    return (
        db.query(GameNoteSection)
        .filter(GameNoteSection.game_id == game_id)
        .order_by(
            GameNoteSection.sort_index,
            GameNoteSection.created_at,
            GameNoteSection.system_id,
        )
        .all()
    )


def with_stored_choices(section: NoteSection, fields: Optional[dict]) -> NoteSection:
    """
    `section` with each choice field also taking the value the row already
    holds, so an option taken off the list does not block a save that leaves
    it alone (fixed_choices.py's rule).
    """
    stored = fields or {}

    def widened(field: NoteField) -> NoteField:
        value = stored.get(field.key)
        if not field.options or not isinstance(value, str) or value in field.options:
            return field
        return replace(field, options=(*field.options, value))

    return replace(section, fields=tuple(widened(f) for f in section.fields))


# --- Removed fields ---------------------------------------------------------


def removed_fields(row: Optional[GameNoteSection]) -> tuple[set[str], bool]:
    """(the keys under `note.fields`, whether `note.links`) that hold values
    of fields the definition has removed."""
    gone = [f for f in (row.fields if row else None) or [] if f.get("removed")]
    return (
        {f["key"] for f in gone if f["type"] != FIELD_LINKS},
        any(f["type"] == FIELD_LINKS for f in gone),
    )


def hide_removed(row: Optional[GameNoteSection], note) -> None:
    """Take a removed field's value off a note payload or response, in place:
    nothing shows it, and the section's fields do not name it."""
    keys, links = removed_fields(row)
    if keys and note.fields:
        note.fields = {k: v for k, v in note.fields.items() if k not in keys} or None
    if links:
        note.links = None


# --- Checking a definition --------------------------------------------------


def checked_title(title: Optional[str]) -> str:
    cleaned = (title or "").strip()
    if not cleaned:
        raise SectionRefused("A section needs a title.")
    return cleaned


def _checked_options(label: str, options: Iterable[str]) -> list[str]:
    kept = list(dict.fromkeys(o.strip() for o in options if o.strip()))
    if not kept:
        raise SectionRefused(f"'{label}' needs at least one choice.")
    return kept


def checked_fields(fields: Iterable, stored: Optional[list[dict]] = None) -> list[dict]:
    """
    The field list to store, or SectionRefused.

    `stored` is the definition's current list. A stored field the new list
    leaves out is kept as removed, never dropped, since rows may hold its
    values. A stored field keeps its key, whether it is Mine and whether it is
    links: each decides where its values live. The other types all store text,
    so a field may change between them.
    """
    before = {f["key"]: f for f in stored or []}
    out: list[dict] = []
    seen: set[str] = set()
    for field in fields:
        label = (field.label or "").strip()
        if not label:
            raise SectionRefused("Every field needs a name.")
        if field.type not in FIELD_TYPES:
            raise SectionRefused(
                f"Unknown field type '{field.type}'; expected one of "
                f"{', '.join(FIELD_TYPES)}."
            )
        old = None
        if field.key is not None:
            old = before.get(field.key)
            if old is None or field.key in seen:
                raise SectionRefused(f"'{label}' is not a field of this section.")
            seen.add(field.key)
        is_links = field.type == FIELD_LINKS
        if old is not None:
            if bool(old.get("personal")) != field.personal:
                raise SectionRefused(f"Mine cannot be changed on '{label}'.")
            if (old["type"] == FIELD_LINKS) != is_links:
                raise SectionRefused(f"'{label}' cannot change to or from links.")
        if is_links and field.personal:
            raise SectionRefused(f"'{label}' holds links, which cannot be Mine.")
        group = field.group and not field.removed
        if group and (field.personal or field.type not in GROUPABLE_TYPES):
            raise SectionRefused(
                f"'{label}' cannot group rows: only a shared text or choice field can."
            )
        out.append(
            {
                "key": field.key or f"f_{uuid.uuid4().hex[:12]}",
                "label": label,
                "type": field.type,
                "options": (
                    _checked_options(label, field.options)
                    if field.type == TYPE_CHOICE
                    else []
                ),
                "personal": field.personal,
                "group": group,
                "removed": field.removed,
            }
        )
    out.extend(
        {**f, "removed": True, "group": False}
        for key, f in before.items()
        if key not in seen
    )

    live = [f for f in out if not f["removed"]]
    names = [NAME_LABEL.casefold(), *(f["label"].casefold() for f in live)]
    repeated = next((f for f in live if names.count(f["label"].casefold()) > 1), None)
    if repeated:
        raise SectionRefused(f"Two fields are named '{repeated['label']}'.")
    if sum(f["group"] for f in live) > 1:
        raise SectionRefused("A section groups by one field only.")
    # One column holds a row's links, a removed links field's included.
    if sum(f["type"] == FIELD_LINKS for f in out) > 1:
        raise SectionRefused(
            "A section has one links field. Restore the removed one instead."
        )
    return out


# --- Deleting ---------------------------------------------------------------


def rows_of(db: Session, row: GameNoteSection):
    return db.query(Note).filter(
        Note.media_id == row.game_id, Note.section == key_of(row)
    )


def delete_section(db: Session, row: GameNoteSection) -> None:
    """The section and its rows, whose marks cascade. Does not commit."""
    rows_of(db, row).delete(synchronize_session=False)
    db.delete(row)
