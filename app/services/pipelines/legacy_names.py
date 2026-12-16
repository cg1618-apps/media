"""
Names a sheet written before a rename still carries, and what they became.

Backup writes only the current names, and deletes every tab it does not
write, so the sheet's tabs carry the current titles. A sheet in Google Drive
is still as old as its last Backup, though, so Pull reads an older header
under its old name (pull.RENAMED_COLUMNS) and an older cell value in its old
spelling (legacy_cell_values below), mapping both onto the new ones before
anything parses a row.

The rename here is Novel becoming Book: the media-type key `novel`, the
franchise type `Novel`, the cover folder `novel/`, the two per-type
system_configs keys and the fields inside them, and the old `type`
vocabulary.

A game's and an h-game's Guides and Notes rows changed shape too: one of the
`main` bucket cited a Guide Source value, and is now an `other` row holding
that value as its name - on the Media Source tab and in the two types' stored
form defaults.
"""

import json
from typing import Any, Optional

OLD_MEDIA_TYPE = "novel"
MEDIA_TYPE = "book"
OLD_FRANCHISE_TYPE = "Novel"
FRANCHISE_TYPE = "Book"

# A book's `type`, old spelling -> new. 短篇集 and 指南/設定集 have no old
# spelling: they are new choices an admin moves entries into by hand.
BOOK_TYPE_RENAMES: dict[str, str] = {
    "Light Novel": "輕小說",
    "Novel": "小說",
    "Web": "網路小說",
    "Other": "其他",
}

# Book fields an older sheet or config names differently.
BOOK_FIELD_RENAMES: dict[str, str] = {
    **{f"novel_name_{s}": f"book_name_{s}" for s in ("en", "cn", "roman", "jp", "alt")},
    "release_date": "release_date_jp",
}

# The system_configs keys that name the type.
CONFIG_KEY_RENAMES: dict[str, str] = {
    "form_defaults:novel": "form_defaults:book",
    "random_picker_defaults:novel": "random_picker_defaults:book",
}

# tab -> the columns holding a media-type key (or an owner/scope that is one).
_MEDIA_TYPE_COLUMNS: dict[str, tuple[str, ...]] = {
    "Media": ("media_type",),
    "User Media List": ("media_type",),
    "User Highlight Group Order": ("media_type",),
    "Plan Next": ("media_type",),
    "Character Casting": ("media_type",),
    "Character Casting Voice": ("media_type",),
    "Media Relation": ("from_type", "to_type"),
    "Person Role": ("scope",),
    "Publisher Scope": ("scope",),
    "System Option Scope": ("scope",),
    # A sheet from before notes and memes carried their owner as foreign keys.
    "Note": ("owner_type",),
    "Meme": ("owner_type",),
}

# tabs whose cover_image_file is a stored path `<owner>/<file>`.
_COVER_PATH_TABS = frozenset({"Media", "Book"})
_OLD_COVER_PREFIX = f"{OLD_MEDIA_TYPE}/"
_COVER_PREFIX = f"{MEDIA_TYPE}/"


# A book's `region`, old English code -> its Chinese name (b1o2okregion3).
BOOK_REGION_RENAMES: dict[str, str] = {
    "Western": "歐美",
    "JP": "日本",
    "CN": "中國",
    "KR": "韓國",
    "TW": "台灣",
}


def book_region(value: Any) -> Any:
    """One book `region` value in the current vocabulary."""
    if isinstance(value, str):
        return BOOK_REGION_RENAMES.get(value.strip(), value)
    return value


def book_type(value: Any) -> Any:
    """One `type` value in the current vocabulary."""
    if isinstance(value, str):
        return BOOK_TYPE_RENAMES.get(value.strip(), value)
    return value


def franchise_type(value: Any) -> Any:
    """
    A comma-separated franchise_type with its `Novel` token as `Book`. The
    other tokens keep their order and spacing, and a value that already names
    Book does not list it twice.
    """
    if not isinstance(value, str):
        return value
    pieces = value.split(",")
    tokens = [p.strip() for p in pieces]
    if OLD_FRANCHISE_TYPE not in tokens:
        return value
    has_book = FRANCHISE_TYPE in tokens
    out: list[str] = []
    for piece, token in zip(pieces, tokens):
        if token == OLD_FRANCHISE_TYPE:
            if has_book:
                continue
            has_book = True
            piece = piece.replace(OLD_FRANCHISE_TYPE, FRANCHISE_TYPE)
        out.append(piece)
    if out:
        out[0] = out[0].lstrip()
    return ",".join(out)


def type_covers(value: Any) -> Any:
    """A type_covers mapping with its `Novel` key as `Book`, never over a
    choice already made under Book."""
    if not isinstance(value, dict) or OLD_FRANCHISE_TYPE not in value:
        return value
    out = dict(value)
    chosen = out.pop(OLD_FRANCHISE_TYPE)
    out.setdefault(FRANCHISE_TYPE, chosen)
    return out


def config_value(value: Any) -> Any:
    """
    One per-type system_configs value with its fields and type values renamed.

    A form default's `defaults` keys and `autofill` names are field names; a
    random picker default's `filters.type` holds `type` values. Walked rather
    than addressed, so a value whose shape has grown still converts.
    """
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            new_key = BOOK_FIELD_RENAMES.get(key, key)
            if key == "type":
                item = [book_type(v) for v in item] if isinstance(item, list) else book_type(item)
            else:
                item = config_value(item)
            out[new_key] = item
        return out
    if isinstance(value, list):
        return [BOOK_FIELD_RENAMES.get(v, v) if isinstance(v, str) else config_value(v) for v in value]
    return value


# The stored form defaults whose `sources` may hold guide rows.
GUIDE_CONFIG_KEYS: frozenset[str] = frozenset({"form_defaults:game", "form_defaults:h-game"})


def guide_defaults(value: Any) -> Any:
    """A form default whose `main` guide rows are `other` ones. The name is
    already in the row: a form's source row never cites a value by id."""
    defaults = value.get("defaults") if isinstance(value, dict) else None
    rows = defaults.get("sources") if isinstance(defaults, dict) else None
    if not isinstance(rows, list):
        return value
    moved = [
        {**row, "bucket": "other"}
        if isinstance(row, dict) and row.get("kind") == "guide" and row.get("bucket") == "main"
        else row
        for row in rows
    ]
    return {**value, "defaults": {**defaults, "sources": moved}}


def _json_cell(cell: Any, convert) -> Any:
    """Apply `convert` to a cell holding JSON, leaving anything unparseable as is."""
    if not isinstance(cell, str) or not cell.strip():
        return cell
    try:
        parsed = json.loads(cell)
    except ValueError:
        return cell
    converted = convert(parsed)
    if converted == parsed:
        return cell
    return json.dumps(converted, ensure_ascii=False)


def _cell_is(raw: dict, column: str, value: str) -> bool:
    cell = raw.get(column)
    return isinstance(cell, str) and cell.strip() == value


def _cover_path(cell: Any) -> Any:
    if isinstance(cell, str) and cell.startswith(_OLD_COVER_PREFIX):
        return _COVER_PREFIX + cell[len(_OLD_COVER_PREFIX):]
    return cell


def legacy_cell_values(tab_name: str, raw: dict) -> dict:
    """
    One sheet row (header -> cell) with every pre-rename value in its current
    spelling. A row already in the current spelling comes back unchanged.
    """
    out: Optional[dict] = None

    def put(column: str, value: Any) -> None:
        nonlocal out
        if value != raw.get(column):
            if out is None:
                out = dict(raw)
            out[column] = value

    for column in _MEDIA_TYPE_COLUMNS.get(tab_name, ()):
        if column in raw and isinstance(raw[column], str) and raw[column].strip() == OLD_MEDIA_TYPE:
            put(column, MEDIA_TYPE)
    if tab_name in _COVER_PATH_TABS and "cover_image_file" in raw:
        put("cover_image_file", _cover_path(raw["cover_image_file"]))
    if tab_name == "Book" and "type" in raw:
        put("type", book_type(raw["type"]))
    if tab_name == "Book" and "region" in raw:
        put("region", book_region(raw["region"]))
    if tab_name == "Franchise":
        if "franchise_type" in raw:
            put("franchise_type", franchise_type(raw["franchise_type"]))
        if "type_covers" in raw:
            put("type_covers", _json_cell(raw["type_covers"], type_covers))
    if tab_name == "System Configs":
        key = raw.get("config_key")
        new_key = CONFIG_KEY_RENAMES.get(key.strip(), key) if isinstance(key, str) else key
        # Only an old key's value is in the old spelling: a current one is
        # left exactly as written.
        if new_key != key:
            put("config_key", new_key)
            if "config_value" in raw:
                put("config_value", _json_cell(raw["config_value"], config_value))
        elif isinstance(key, str) and key.strip() in GUIDE_CONFIG_KEYS and "config_value" in raw:
            put("config_value", _json_cell(raw["config_value"], guide_defaults))
    if (
        tab_name == "Media Source"
        and _cell_is(raw, "kind", "guide")
        and _cell_is(raw, "bucket", "main")
    ):
        put("bucket", "other")
        put("name", raw.get("option_value"))
        put("option_category", "")
        put("option_value", "")
    return raw if out is None else out
