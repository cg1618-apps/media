"""
Comparison keys for entity names.

Two spellings of one studio or one director must collapse to one row. The data
that exists today was typed by hand over years, so it differs by trailing
spaces, by an interior space that is sometimes there and sometimes not, and by
full-width Latin characters pasted from Japanese sources.

normalize_name produces a key used ONLY for comparison. The original spelling is
always what gets stored - the key never reaches the database.
"""

import json
import re
import unicodedata
from collections.abc import Iterable, Mapping
from typing import Any, Optional

_WHITESPACE = re.compile(r"\s+")


def normalize_name(raw: str) -> str:
    """Fold a name to a key that ignores width, case and interior whitespace."""
    # NFKC maps full-width Latin/digits onto their half-width forms.
    folded = unicodedata.normalize("NFKC", raw)
    return _WHITESPACE.sub("", folded).casefold()


def loose_name_key(raw: str) -> str:
    """
    normalize_name, with punctuation and symbols dropped too: only letters
    and digits are kept, so "Breaking-Bad!" and "breaking bad" fold to one key.

    The duplicate warning on Add and Modify compares names this loosely,
    because it only asks; nothing it matches is refused or merged. A name of
    punctuation alone folds to "", which matches nothing.
    """
    folded = unicodedata.normalize("NFKC", raw).casefold()
    return "".join(ch for ch in folded if unicodedata.category(ch)[0] in ("L", "N"))


# Kana, the CJK unified ideographs and their extension/compatibility blocks.
# A name containing any of these is not an English name, so the "en" slot is
# out even for a mostly Latin string like "Studio五組".
_CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿豈-﫿]")

# Book types whose authors this collection records in Japanese rather than in
# Chinese-rendered kanji. Values are app/models/book.py's `type` column.
_JP_BOOK_TYPES = frozenset({"輕小說", "網路小說"})

# (role, scope) pairs whose CJK names this collection records in
# Chinese-rendered kanji.
_CN_ROLE_SCOPES = frozenset(
    {
        ("director", "anime"),
        ("director", "anime-movie"),
        ("producer", "anime"),
        ("composer", "anime"),
    }
)


def name_slot_for(
    name: str,
    *,
    role: str,
    scope: str,
    book_type: Optional[str] = None,
) -> str:
    """
    Which of person's name columns a name belongs in: "en", "cn" or "jp".

    Anime staff and translated literary novelists are recorded in this
    collection as Chinese-rendered kanji; manga, comic and light-novel creators
    are recorded in Japanese. Latin names are English. Measured on the live data
    2026-09-04: 218 Latin, 167 in the cn bucket, 169 in the jp bucket.

    The rule is shared by the reshape migration and by resolve_person so that a
    name cannot land in one column during the migration and another the next
    day - the migration is not the only writer of a new person.

    `book_type` is only knowable where a join to `book` exists: the migration
    passes it, resolve_person cannot and passes None. None therefore means
    "assume light novel", which is the majority of this collection's books
    (55 輕小說/網路小說 against 43 that are not).

    Never returns "alt". That slot means "a name that is none of these three",
    which only a human can assert; a writer guessing its way in would make the
    meaning useless.
    """
    if not _CJK.search(name or ""):
        return "en"
    if (role, scope) in _CN_ROLE_SCOPES:
        return "cn"
    if role == "author" and scope == "book":
        return "jp" if book_type is None or book_type in _JP_BOOK_TYPES else "cn"
    return "jp"


def split_names(raw: Optional[str]) -> list[str]:
    """
    Split a comma-joined name column into individual names.

    Empty fragments are dropped and duplicates are removed on the normalized
    key, keeping the first spelling seen so the stored value stays the one the
    column already had.
    """
    if not raw:
        return []

    out: list[str] = []
    seen: set[str] = set()
    for fragment in str(raw).split(","):
        name = fragment.strip()
        if not name:
            continue
        key = normalize_name(name)
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(name)
    return out


# ---------------------------------------------------------------------------
# Sheet list cells. Backup writes a credit or tag cell as a JSON list, so a
# name holding a comma stays one name; a cell an older Backup wrote is the
# comma-joined form split_names reads.
# ---------------------------------------------------------------------------


def sheet_list_cell(items: list) -> str:
    """One credit or tag cell: the items as a JSON list."""
    return json.dumps(items, ensure_ascii=False)


def json_list_from_cell(raw: Any) -> Optional[list]:
    """The cell's JSON list, or None when the cell is not one (a comma-joined
    cell, a blank, or text that merely starts with a bracket)."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text.startswith("["):
        return None
    try:
        value = json.loads(text)
    except ValueError:
        return None
    return value if isinstance(value, list) else None


def _item_name(item: Any) -> str:
    if isinstance(item, Mapping):
        item = item.get("name")
    return "" if item is None else str(item).strip()


def named_items_from_cell(raw: Any) -> list[tuple[str, Optional[str]]]:
    """
    (name, remark) pairs from one sheet cell, in order.

    A JSON list holds names or {"name", "remark"} objects; anything else is a
    comma-joined cell and carries no remarks. Blank names are dropped and
    duplicates folded on normalize_name, as split_names folds them.
    """
    items = json_list_from_cell(raw)
    if items is None:
        return [(name, None) for name in split_names(raw)]
    out: list[tuple[str, Optional[str]]] = []
    seen: set[str] = set()
    for item in items:
        name = _item_name(item)
        key = normalize_name(name)
        if not name or not key or key in seen:
            continue
        seen.add(key)
        remark = item.get("remark") if isinstance(item, Mapping) else None
        out.append((name, str(remark) if remark not in (None, "") else None))
    return out


def names_from_cell(raw: Any) -> list[str]:
    """The names in one sheet cell, JSON list or comma-joined."""
    return [name for name, _remark in named_items_from_cell(raw)]


def is_alt_field(field: str) -> bool:
    """Whether a name field holds a comma-separated LIST of names.

    Every `*_alt` column does - `name_alt`, `anime_name_alt`,
    `franchise_name_alt` - and so does the bare `alt` key of a names dict
    (app/services/domain/hierarchy.py). Every other name column holds one.
    """
    return field == "alt" or field.endswith("_alt")


def names_of(row: Any, fields: Iterable[str]) -> list[str]:
    """
    The individual names `row` holds in `fields`, in field order.

    An alt field (see is_alt_field) contributes each of its comma-separated
    fragments through split_names; any other field contributes its stripped
    value as one name, commas and all. Blank and missing fields contribute
    nothing. `row` is a model instance, a pydantic payload or a mapping.

    This is the one place the rule lives: anything that matches a name
    against stored names - credit resolution, the duplicate finders, the
    duplicate-entity check, franchise and series lookup - reads names
    through here, so one fragment of an alt list matches on its own.
    """
    if isinstance(row, Mapping):
        get = row.get
    else:
        def get(field):
            return getattr(row, field, None)

    out: list[str] = []
    for field in fields:
        value = get(field)
        if not value:
            continue
        if is_alt_field(field):
            out.extend(split_names(value))
        else:
            name = str(value).strip()
            if name:
                out.append(name)
    return out
