"""
One place that answers "what is this entry called?".

media.display_name is denormalized: it is derived from the detail table's
*_name_* columns and stored on media so that a search across all twelve types
is one indexed query instead of a twelve-way UNION. Denormalized state needs one
producer, and this is it - the backfills and the write hook both call this, so
they cannot disagree.

This is not a new pattern: person, studio, publisher and character already each
carry a stored display_name_field derived the same way.
"""


def is_a_name(value) -> bool:
    """A name is a string that is not blank once trimmed."""
    return isinstance(value, str) and bool(value.strip())


def names_after_write(model, payload: dict, entry=None) -> list:
    """
    The values `model`'s name columns would hold once `payload` is written:
    the payload's value where it carries the column, the stored one where it
    does not (`entry`, on an update or a patch), nothing on a create.
    """
    return [
        payload[field] if field in payload else getattr(entry, field, None)
        for field in model._name_fields
    ]


def nameless_message(label: str) -> str:
    """The refusal for an entry with no name: "A Movie entry needs at least
    one name.", "An H-Comic entry ..." - the same shape the character,
    person, studio and publisher routes answer with."""
    article = "An" if label[:1] in "AEIOU" or label.startswith("H-") else "A"
    return f"{article} {label} entry needs at least one name."


def compute_display_name(entry) -> str:
    """
    CN-first fallback across `entry._name_fields`, in declaration order.

    Raises ValueError when every name column is empty - media.display_name is
    NOT NULL, and an entry with no name at all is a data error worth failing on
    rather than storing an empty string that no search will ever match.
    """
    fields = getattr(entry, "_name_fields", None)
    if not fields:
        raise ValueError(f"{type(entry).__name__} declares no _name_fields")

    cn = [f for f in fields if f.endswith("_cn")]
    ordered = cn + [f for f in fields if f not in cn]

    for field in ordered:
        value = getattr(entry, field, None)
        if value and str(value).strip():
            return str(value).strip()

    raise ValueError(f"{type(entry).__name__} has no name in any of {fields}")
