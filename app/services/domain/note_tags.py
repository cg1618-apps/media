"""
Note fields whose values are tags of a vocabulary category
(`NoteField.tag_category` in app/utils/note_sections.py) - the H-Comic
highlight Label.

Two halves. `resolve_tag_fields` runs inside a note save: every value is
matched to a value of the category (width, case and interior whitespace
folded, as `resolve_option` matches a tag) and stored as the category spells
it, and a value the category does not hold is created there, in the same
transaction, so a save that fails creates none. `tag_values` is the picker:
the category's values ordered by appearances - how many rows of the field
carry each, every account's rows counted, most first.
"""

from collections import Counter
from typing import Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app import models
from app.services.domain.credits import resolve_option
from app.services.rbac.shared_visibility import apply_shared_visibility
from app.utils.name_normalize import normalize_name
from app.utils.note_sections import NoteField, section_by_key


def _tag_fields(section_key: Optional[str]) -> list[NoteField]:
    section = section_by_key(section_key or "")
    if section is None:
        return []
    return [f for f in section.fields if f.tag_category]


def resolve_tag_fields(db: Session, section_key: Optional[str], fields: Optional[dict]):
    """
    `fields` with every tag field's values resolved to values of its
    category, creating the missing ones; duplicates after matching dropped.
    """
    tag_fields = _tag_fields(section_key)
    if not tag_fields or not fields:
        return fields
    out = dict(fields)
    for field in tag_fields:
        values = out.get(field.key)
        if not values:
            continue
        resolved = [resolve_option(db, field.tag_category, v).value for v in values]
        out[field.key] = list(dict.fromkeys(resolved))
    return out


def tag_values(db: Session, viewer, section_key: str, field: NoteField) -> list[dict]:
    """
    [{value, count}] - every value of the field's category this viewer may
    see, with how many rows of the field name it (every account's rows),
    most first, then by value.
    """
    counted = Counter()
    rows = db.execute(
        text(
            "SELECT label, count(*) FROM note, "
            "jsonb_array_elements_text(note.fields -> :key) AS label "
            "WHERE note.section = :section "
            "AND jsonb_typeof(note.fields -> :key) = 'array' "
            "GROUP BY label"
        ),
        {"key": field.key, "section": section_key},
    ).all()
    for value, count in rows:
        counted[normalize_name(value)] += count
    options = apply_shared_visibility(
        db.query(models.SystemOption).filter(
            models.SystemOption.category == field.tag_category
        ),
        models.SystemOption,
        db,
        viewer,
    ).all()
    out = [
        {"value": o.value, "count": counted.get(normalize_name(o.value), 0)}
        for o in options
    ]
    out.sort(key=lambda row: (-row["count"], row["value"].casefold()))
    return out
