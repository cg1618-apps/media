"""
Which of a record's names it shows, and which it sorts by.

A media entry, a collection, a franchise and a series each carry several
names - `<prefix>_name_cn`, `_en`, `_roman`, `_alt`, `_jp`, `_kr`, whichever
of them the type has. One of them is shown and one is sorted by, and both are
the first filled name in a fixed order:

- DISPLAY_ORDER - the detail page title, the stored search name
  (media.display_name), the group pages, a series on a card or in a picker,
  the library's franchise column.
- SORT_ORDER - every title sort and every series sort. Latin names lead, so a
  list sorts the same whatever the reader's language.

A Comic displays in SORT_ORDER too: Western comics are known by their English
titles.

A name the type lacks is skipped; a name is a string that is not blank once
trimmed, and it is shown trimmed. An Alt name is a comma-separated list and is
shown whole.

The browser holds a copy of these orders in frontend/src/config/nameOrder.js;
tests/unit/test_name_order.py keeps the two in step.
"""

from typing import Iterable, Sequence

DISPLAY_ORDER: tuple[str, ...] = ("cn", "en", "roman", "alt", "jp", "kr")
SORT_ORDER: tuple[str, ...] = ("en", "roman", "cn", "alt", "jp", "kr")

# Media types (the hyphenated keys) that display in SORT_ORDER.
SORT_ORDER_DISPLAY_TYPES: frozenset[str] = frozenset({"comic"})


def display_order_for(type_key: str) -> tuple[str, ...]:
    """The display order of a media type or group ("comic", "franchise", ...)."""
    return SORT_ORDER if type_key in SORT_ORDER_DISPLAY_TYPES else DISPLAY_ORDER


def name_key(field: str) -> str:
    """The language key of a name column: "anime_name_roman" -> "roman"."""
    return field.rsplit("_", 1)[1]


def _value(record, field: str):
    if isinstance(record, dict):
        return record.get(field)
    return getattr(record, field, None)


def first_name(record, fields: Iterable[str], order: Sequence[str]) -> str:
    """
    The first of `record`'s `fields` that holds a name, taken in `order` by
    each field's language key, trimmed; "" when none does. `record` is a
    model, a schema or a mapping. The order of `fields` does not matter.
    """
    by_key = {name_key(field): field for field in fields}
    for key in order:
        field = by_key.get(key)
        if field is None:
            continue
        value = _value(record, field)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def sort_name_expression(model):
    """
    SQL for `model`'s sort name - the first of its `_name_fields` that is not
    blank once trimmed, in SORT_ORDER - for a query's ORDER BY.
    """
    from sqlalchemy import func

    by_key = {name_key(field): getattr(model, field) for field in model._name_fields}
    return func.coalesce(
        *[func.nullif(func.btrim(by_key[key]), "") for key in SORT_ORDER if key in by_key]
    )
