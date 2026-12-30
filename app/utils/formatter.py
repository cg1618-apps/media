"""
formatter.py
Contains utility functions for formatting data between
SQLAlchemy models and Google Sheets.
"""

import json
from datetime import datetime, time
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, List, Optional
from uuid import UUID

# The image focal-point rule, so a restored focus is judged exactly as a form
# value is.
from app.models.system import USER_FEATURE_COLUMNS
from app.schemas.image_focus import coerce_image_focus

# The h-game vocabularies, and the lenient list rule a restore uses, imported
# for the same reason as GAME_COMPLETION_FLAGS below.
from app.services.domain.h_game import CHOICE_LISTS, SINGLE_CHOICES, lenient_choice_list

# Imported rather than duplicated so the Sheets tab and the API agree on what
# the three rungs are.
from app.services.domain.order import normalize_importance
from app.utils import release_date

# character.role, kept only when it is one of CHARACTER_ROLES.
from app.utils.character_roles import normalize_character_role

# The vocabularies the game completion axes carry. Imported so the sheet
# parser and the API cannot disagree about what a valid value is.
from app.utils.constants import (
    FILM_MEDIA_TYPES,
    GAME_ACHIEVEMENT_FLAGS,
    GAME_COMPLETION_FLAGS,
    WatchStatus,
)
from app.utils.content_rating import normalize_content_rating
from app.utils.countries import clean_countries

# Character and person gender / my_rating, folded the way the revision that
# closed those vocabularies folded the stored rows.
from app.utils.entity_vocab import (
    normalize_gender,
    normalize_my_rating,
    normalize_person_gender,
)
from app.utils.ep_special import normalize_ep_special
from app.utils.note_sections import (
    SHAPE_STRUCTURED,
    as_link_pairs,
    section_by_key,
)

# The scope -> owner column map. plan_next_kinds imports only media_resolver,
# so there is no cycle.
from app.utils.plan_next_kinds import OWNER_COLUMN

# ==========================================
# FORMATTERS (DB -> Google Sheets)
# ==========================================

# Free-text columns whose values Sheets would otherwise reinterpret under
# USER_ENTERED - a paused position "14:35" or "1:10:00" reads as a time of
# day. Written with the same forcing apostrophe as the release dates below.
TEXT_CELL_COLUMNS: Dict[str, tuple] = {
    "user_media_list": ("time_fin",),
}


def format_for_sheet(val: Any, expected_type: type = str) -> str:
    """
    Formats Python/SQLAlchemy data types into Google Sheets compatible strings.
    Converts UUIDs to strings, Booleans to TRUE/FALSE, and datetimes to ISO strings.
    """
    if val is None:
        return ""
    if expected_type == bool or isinstance(val, bool):
        return "TRUE" if val else "FALSE"
    if isinstance(val, datetime):
        return val.isoformat() + "Z"
    if isinstance(val, (dict, list)):
        return json.dumps(val, ensure_ascii=False)
    return str(val)


def format_model_for_sheet(instance: Any, columns: Optional[List[str]] = None) -> list:
    """
    Dynamically extracts and formats all fields from a SQLAlchemy model instance.
    This guarantees the Google Sheet order is 100% identical to the Postgres Database order forever,
    preventing column-shifting bugs.

    `columns`, when given, is the exact set (and order) of column names to
    emit - everything else is skipped. This is what keeps a tab's header row
    and its value rows aligned when a column is database-local and must not
    reach the sheet (Media Source's option_id): backup.py computes ONE
    filtered column-name list and passes it both to the header row and here,
    so there is exactly one place that decides "is this column in the sheet"
    and the two can never drift apart. Omitted (None), every column is
    emitted, unchanged from before this parameter existed.

    Release date columns are prefixed with an apostrophe. The backup writes with
    value_input_option="USER_ENTERED", under which Sheets parses "2024-05-17"
    into a date cell and returns the spreadsheet's locale rendering on the next
    read — corrupting the value on the first backup-then-pull cycle. The
    apostrophe forces a text cell and is not part of the value on read.
    TEXT_CELL_COLUMNS get the same treatment for the same reason.
    """
    if not instance:
        return []

    table = instance.__class__.__tablename__
    text_columns = release_date.DATE_COLUMNS.get(table, ()) + TEXT_CELL_COLUMNS.get(
        table, ()
    )

    row_data = []
    # Loop through the exact columns in the exact order they appear in the database schema
    for column in instance.__class__.__table__.columns:
        if columns is not None and column.name not in columns:
            continue
        val = getattr(instance, column.name, None)
        cell = format_for_sheet(val)
        if column.name in text_columns and cell:
            cell = f"'{cell}"
        row_data.append(cell)

    return row_data


# ==========================================
# PARSERS (Google Sheets -> Python Types)
# ==========================================


def parse_row_to_dict(headers: List[str], row: List[Any]) -> Dict[str, Any]:
    """
    Maps a sheet row list to a dictionary based on the header list.
    Handles rows that are shorter than the headers array.
    """
    data = {}
    for i, header in enumerate(headers):
        # Sheet rows often drop trailing empty columns. This safeguards against IndexError.
        val = row[i] if i < len(row) else ""
        data[header] = val
    return data


def _safe_json(val: Any) -> Any:
    if not val or not str(val).strip():
        return None
    try:
        return json.loads(val)
    except (json.JSONDecodeError, ValueError):
        return None


def _field_marks_from_sheet(val: Any) -> Optional[dict]:
    """
    A media entry's Does not exist marks: the JSON object Backup wrote, kept
    to its {field: "does_not_exist"} pairs. Anything else - a blank cell, a
    hand edit that is not an object - restores as no marks rather than
    aborting the tab.
    """
    parsed = _safe_json(val)
    if not isinstance(parsed, dict):
        return None
    marks = {
        str(k): v for k, v in parsed.items() if v == "does_not_exist"
    }
    return marks or None


# A section that became several, for a mark in a sheet backed up before the
# split: each of them is Not needed, as the migration marked the local games.
_SPLIT_NOTE_SECTIONS = {
    "weapons_and_gear": ("equipment", "weapons", "accessories"),
}


def _note_section_marks_from_sheet(val: Any) -> Optional[dict]:
    """
    A game's or h-game's Not needed note-section marks: the JSON object Backup
    wrote, kept to its {section: "not_needed"} pairs. Anything else - a blank
    cell, a hand edit that is not an object - restores as no marks rather
    than aborting the tab.
    """
    parsed = _safe_json(val)
    if not isinstance(parsed, dict):
        return None
    marks = {
        key: v
        for k, v in parsed.items()
        if v == "not_needed"
        for key in _SPLIT_NOTE_SECTIONS.get(str(k), (str(k),))
    }
    return marks or None


def _uuid_or_none(val: Any) -> Any:
    """
    Strict UUID parse for columns that have no name-resolution fallback.

    parse_from_sheet(..., UUID) deliberately returns the raw string when a cell is
    not a valid UUID, so the service layer can resolve names like "Tokyo Ghoul".
    For plain UUID pointer columns that string would reach the database and raise,
    so coerce anything unparseable to None instead.
    """
    parsed = parse_from_sheet(val, UUID)
    return parsed if isinstance(parsed, UUID) else None


def _focus_from_sheet(val: Any) -> Optional[str]:
    """
    An image focus ("X% Y%", optionally zoomed or "fit") kept when
    well-formed, None otherwise.

    Folded rather than refused, like gender and my_rating: a malformed cell -
    a hand edit in the sheet - restores as centred instead of aborting the
    tab, and never reaches a response schema that would refuse to serve it.
    """
    try:
        return coerce_image_focus(parse_from_sheet(val, str))
    except ValueError:
        return None


def parse_completion_flag(
    val_str: Any, vocabulary: tuple[str, ...] = GAME_COMPLETION_FLAGS
) -> Optional[str]:
    """
    Parses one of games.all_endings / all_collected, h_game.all_endings /
    all_cg, or - with GAME_ACHIEVEMENT_FLAGS as the vocabulary -
    games.all_achievements.

    These are a vocabulary, not booleans, because
    "Inapplicable" - the game has no endings at all - is a different answer
    from "No", and both differ from the blank "not recorded yet" (None).

    Sheets written before the columns became a vocabulary hold TRUE and FALSE,
    and a backup is the only copy of the data that crosses between the two dev
    machines, so Pull has to keep reading them: anything parse_from_sheet would
    have called a boolean maps to "Yes" / "No". A value that is neither the
    vocabulary nor a boolean is dropped to None rather than stored, because no
    code branch would recognise it.
    """
    if val_str is None or str(val_str).strip() == "":
        return None

    raw = str(val_str).strip()
    for flag in vocabulary:
        if raw.casefold() == flag.casefold():
            return flag

    legacy = parse_from_sheet(raw, bool)
    if legacy is True:
        return "Yes"
    if legacy is False:
        return "No"
    return None


def parse_from_sheet(val_str: str, expected_type: Any) -> Any:
    """
    Converts a string from Google Sheets to the expected Python type based on SQLAlchemy column type.
    It’s a helper function for parsers.
    """
    if val_str is None or str(val_str).strip() == "":
        return None

    val_str = str(val_str).strip()

    if expected_type == int:
        try:
            return int(float(val_str))  # Handle cases where sheet exports "1.0"
        except ValueError:
            return None
    elif expected_type == float:
        try:
            return float(val_str)
        except ValueError:
            return None
    elif expected_type == Decimal:
        # Money columns (games.price_*, game_copy.price_paid) are Numeric, so
        # they are parsed exactly rather than through float.
        try:
            return Decimal(val_str)
        except InvalidOperation:
            return None
    elif expected_type == bool:
        lower_val = val_str.lower()
        if lower_val in ["true", "1", "yes", "y", "t"]:
            return True
        if lower_val in ["false", "0", "no", "n", "f"]:
            return False
        return None
    elif expected_type == datetime:
        try:
            # Handle standard ISO formatting and common sheet formats
            val_str_clean = val_str.replace("Z", "+00:00")
            return datetime.fromisoformat(val_str_clean)
        except ValueError:
            return None
    elif expected_type == time:
        try:
            # Sheets may render a time cell as "23:00", "23:00:00" or "23:00:00.000"
            return time.fromisoformat(val_str)
        except ValueError:
            return None
    elif expected_type == UUID:
        try:
            return UUID(val_str)
        except ValueError:
            # IMPORTANT FIX: Return the string instead of None
            # This allows the service layer to intercept string names (like "Tokyo Ghoul")
            # and look up their actual UUID in the database.
            return val_str
    else:
        return val_str


def _public_id_from_sheet(raw: dict) -> dict:
    """
    Emitted only when a usable integer comes back.

    A sheet written before public_id existed has no such column at all, and a
    row added to the sheet by hand has the column but an empty cell - either
    way parse_from_sheet returns None. Restoring must not fail in that case:
    emitting the key anyway would set public_id = None and hit the NOT NULL
    constraint, aborting the whole Pull over one row. Omitting it instead lets
    the table's sequence supply a value, renumbering just that row.
    """
    if "public_id" not in raw:
        return {}
    value = parse_from_sheet(raw.get("public_id"), int)
    return {"public_id": value} if value is not None else {}


def parse_order_list_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Order List sheet into typed data
    ready for the Database.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        # Owner columns are strict UUIDs: unlike the media tabs there is no
        # name-resolution step for them in the Pull pipeline, so a junk cell
        # would otherwise reach the DB and violate the single-owner check.
        "franchise_id": _uuid_or_none(raw.get("franchise_id")),
        "collection_id": _uuid_or_none(raw.get("collection_id")),
        "series_id": _uuid_or_none(raw.get("series_id")),
        "list_name": parse_from_sheet(raw.get("list_name"), str),
        "list_type": parse_from_sheet(raw.get("list_type"), str),
        "is_default": parse_from_sheet(raw.get("is_default"), bool),
        "is_most_recommended": parse_from_sheet(
            raw.get("is_most_recommended"), bool
        ),
        "auto_source": parse_from_sheet(raw.get("auto_source"), str),
        "sort_index": parse_from_sheet(raw.get("sort_index"), float),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_order_section_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Order Section sheet into typed data
    ready for the Database.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "list_id": _uuid_or_none(raw.get("list_id")),
        "position": parse_from_sheet(raw.get("position"), float),
        "section_name": parse_from_sheet(raw.get("section_name"), str),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_order_item_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Order Item sheet into typed data
    ready for the Database.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "list_id": _uuid_or_none(raw.get("list_id")),
        "position": parse_from_sheet(raw.get("position"), float),
        # media_id is a real FK now; an unparseable cell becomes None and the
        # row shows up in the guide as a missing step.
        "media_id": _media_id_or_none(raw),
        # Real FK, unlike entry_id: an unparseable cell becomes None and the
        # step restores ungrouped rather than pointing at nothing.
        "section_id": _uuid_or_none(raw.get("section_id")),
        "ep_start": parse_from_sheet(raw.get("ep_start"), float),
        "ep_end": parse_from_sheet(raw.get("ep_end"), float),
        # Coerced, not validated: a blank cell, or a row backed up before the
        # column existed, restores as "Normal" rather than failing the Pull.
        "importance": normalize_importance(
            parse_from_sheet(raw.get("importance"), str)
        ),
        "note": parse_from_sheet(raw.get("note"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_order_follow_from_sheet(raw: dict) -> dict:
    """
    One user's follow of one order. user_id is not in the sheet -
    pull.py resolves the row's `username` - and every other id is a real FK
    whose uuid travels unchanged, so an unparseable cell becomes None and the
    database refuses the row rather than the tab.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "list_id": _uuid_or_none(raw.get("list_id")),
        "franchise_id": _uuid_or_none(raw.get("franchise_id")),
        "series_id": _uuid_or_none(raw.get("series_id")),
        "collection_id": _uuid_or_none(raw.get("collection_id")),
        # Coerced like a step's: a blank or unknown cell restores as "Normal".
        # A sheet written before the column existed has no header for it, so
        # Pull leaves the column alone and a new row takes the default.
        "importance": normalize_importance(
            parse_from_sheet(raw.get("importance"), str)
        ),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_order_follow_skip_from_sheet(raw: dict) -> dict:
    """
    One skipped step of one follow. follow_id is not in the sheet: the row
    names its follow by `username` and `list_id`, which pull.py resolves to
    the local follow - a follow's uuid may differ between databases, since
    Order Follow is matched by its natural key. item_id and media_id are real
    FKs whose uuids travel unchanged.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "list_id": _uuid_or_none(raw.get("list_id")),
        "item_id": _uuid_or_none(raw.get("item_id")),
        "media_id": _uuid_or_none(raw.get("media_id")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_user_rating_from_sheet(raw: dict) -> dict:
    """
    One account's rating and expectation of one catalogue row. user_id is not
    in the sheet - pull.py resolves the row's `username` - and each owner
    column is a uuid: the tiers', characters' and identities' travel
    unchanged, and a
    person's, studio's or publisher's is translated through its own tab.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "collection_id": _uuid_or_none(raw.get("collection_id")),
        "franchise_id": _uuid_or_none(raw.get("franchise_id")),
        "series_id": _uuid_or_none(raw.get("series_id")),
        "character_id": _uuid_or_none(raw.get("character_id")),
        "person_id": _uuid_or_none(raw.get("person_id")),
        "studio_id": _uuid_or_none(raw.get("studio_id")),
        "publisher_id": _uuid_or_none(raw.get("publisher_id")),
        "identity_id": _uuid_or_none(raw.get("identity_id")),
        "my_rating": parse_from_sheet(raw.get("my_rating"), str),
        "expectation": parse_from_sheet(raw.get("expectation"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_user_favorite_from_sheet(raw: dict) -> dict:
    """
    One account's favourite quote or meme. user_id is not in the sheet -
    pull.py resolves the row's `username` - and quote_id / meme_id are the
    uuids the Quote and Meme tabs carry, so they travel unchanged. Exactly one
    is set; an unparseable cell becomes None and the CHECK refuses the row.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "quote_id": _uuid_or_none(raw.get("quote_id")),
        "meme_id": _uuid_or_none(raw.get("meme_id")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_user_book_unit_rating_from_sheet(raw: dict) -> dict:
    """One reader's rating of and remark on one book unit; user_id as above."""
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "unit_id": _uuid_or_none(raw.get("unit_id")),
        "my_rating": parse_from_sheet(raw.get("my_rating"), str),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_note_mark_from_sheet(raw: dict) -> dict:
    """
    One account's personal values on one catalogue note row. user_id is not
    in the sheet - pull.py resolves the row's `username` - and note_id is the
    note's uuid, which travels on the Note tab; one the other database minted
    under its own uuid is translated through that tab.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "note_id": _uuid_or_none(raw.get("note_id")),
        "values": _safe_json(raw.get("values")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_user_highlight_group_order_from_sheet(raw: dict) -> dict:
    """
    One account's highlight group order on one h-comic or h-game, keyed
    naturally like User Media List: media_type + public_id for the entry and
    username for the account. Pull resolves both and normalises the order.
    """
    media_type = parse_from_sheet(raw.get("media_type"), str)
    public_id = parse_from_sheet(raw.get("public_id"), int)
    username = parse_from_sheet(raw.get("username"), str)
    if not media_type or public_id is None or not username:
        raise ValueError(
            "User Highlight Group Order row needs media_type, public_id and "
            f"username; got {media_type!r}, {public_id!r}, {username!r}"
        )
    return {
        "media_type": media_type,
        "public_id": public_id,
        "username": username,
        "group_order": _safe_json(raw.get("group_order")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


# The airing vocabulary a sheet older than r1l2status34 may still carry, mapped
# onto the one that is current. Rumored left AiringStatus.
_RETIRED_AIRING_STATUSES = {"Rumored": "Not Yet Aired"}

# A film's release status from any value a Movies or Anime Movie tab has held:
# the current FILM_RELEASE_STATUSES, and the airing vocabulary an older tab
# wrote under the `airing_status` header.
_FILM_RELEASE_FROM_SHEET = {
    "Not Released": "Not Released",
    "Released": "Released",
    "Canceled": "Canceled",
    "Not Yet Aired": "Not Released",
    "Rumored": "Not Released",
    "Airing": "Released",
    "Finished Airing": "Released",
}


def _airing_status_from_sheet(val: Any) -> Optional[str]:
    status = parse_from_sheet(val, str)
    return _RETIRED_AIRING_STATUSES.get(status, status)


def _film_release_status_from_sheet(raw: dict) -> Optional[str]:
    """
    A film's release_status, read from an older tab's `airing_status` column
    when the tab has no `release_status` one. pull.py puts it back after the
    header filter, which would otherwise drop it as a column the sheet never
    carried (RENAMED_HEADERS).
    """
    key = "release_status" if "release_status" in raw else "airing_status"
    status = parse_from_sheet(raw.get(key), str)
    return _FILM_RELEASE_FROM_SHEET.get(status, status)


def _list_status_from_sheet(media_type: str, val: Any) -> Optional[str]:
    """A film's Watch When Airs, from a sheet older than Watch When Released."""
    status = parse_from_sheet(val, str)
    if media_type in FILM_MEDIA_TYPES and status == WatchStatus.WATCH_WHEN_AIRS.value:
        return WatchStatus.WATCH_WHEN_RELEASED.value
    return status


def parse_user_media_list_from_sheet(raw: dict) -> dict:
    """
    One user's list row, keyed naturally rather than by uuid.

    media_type + public_id identifies the entry and username identifies the
    person, because the sheet's uuids belong to whichever database last ran a
    Backup while public_id is stable and is already in the URLs. Pull resolves
    both to real ids before writing; a row whose key is incomplete is refused
    rather than guessed at.
    """
    media_type = parse_from_sheet(raw.get("media_type"), str)
    public_id = parse_from_sheet(raw.get("public_id"), int)
    username = parse_from_sheet(raw.get("username"), str)
    if not media_type or public_id is None or not username:
        raise ValueError(
            "User Media List row needs media_type, public_id and username; "
            f"got {media_type!r}, {public_id!r}, {username!r}"
        )
    return {
        "media_type": media_type,
        "public_id": public_id,
        "username": username,
        "status": _list_status_from_sheet(media_type, raw.get("status")),
        "my_rating": parse_from_sheet(raw.get("my_rating"), str),
        "completed_at": parse_from_sheet(raw.get("completed_at"), datetime),
        "my_watch_day": parse_from_sheet(raw.get("my_watch_day"), str),
        "ep_fin": parse_from_sheet(raw.get("ep_fin"), float),
        "vol_fin": parse_from_sheet(raw.get("vol_fin"), float),
        "vol_fin_page": parse_from_sheet(raw.get("vol_fin_page"), int),
        "ch_fin": parse_from_sheet(raw.get("ch_fin"), float),
        "arc_fin": parse_from_sheet(raw.get("arc_fin"), float),
        "ch_fin_in_arc": parse_from_sheet(raw.get("ch_fin_in_arc"), float),
        "progress_display": parse_from_sheet(raw.get("progress_display"), str),
        "issue_fin": parse_from_sheet(raw.get("issue_fin"), float),
        "page_fin": parse_from_sheet(raw.get("page_fin"), float),
        "usefulness": parse_from_sheet(raw.get("usefulness"), str),
        "time_fin": _text_cell_from_sheet(raw.get("time_fin")),
        # NOT NULL; a sheet backed up before the column existed reads unpinned.
        "is_pinged": bool(parse_from_sheet(raw.get("is_pinged"), bool)),
        # Only a stamp the cell holds: a blank one leaves the column's default.
        **{
            column: stamp
            for column in ("created_at", "updated_at")
            if (stamp := parse_from_sheet(raw.get(column), datetime)) is not None
        },
    }


def _text_cell_from_sheet(val: Any) -> Optional[str]:
    """
    A TEXT_CELL_COLUMNS value as the viewer typed it.

    Sheets strips the forcing apostrophe on read, but a copy of the matrix
    that never went through Sheets - or a hand edit that typed one - still
    carries it, so one leading apostrophe is dropped here too.
    """
    text = parse_from_sheet(val, str)
    if text is not None and text.startswith("'"):
        text = text[1:].strip() or None
    return text


def parse_media_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Media sheet into typed data.

    `media` is the supertable every entry has a row in. Its system_id IS the
    detail row's system_id, so it is a real identity and travels in the sheet
    (no DERIVED_IDENTITY_KEYS entry). display_name is derived from the detail
    row's name columns by compute_display_name; it is restored here so a Media
    tab pulled before its entry tab satisfies the NOT NULL, and the entry tab
    then overwrites it with the freshly computed value.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "media_type": parse_from_sheet(raw.get("media_type"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    # public_id and display_name are both NOT NULL. A blank cell - a row a
    # human added to the sheet by hand - must omit the key rather than emit
    # None, which would abort the whole tab on the constraint. Omitted, an
    # UPDATE keeps the stored value and an INSERT fails on that one row.
    parsed.update(_public_id_from_sheet(raw))
    display_name = parse_from_sheet(raw.get("display_name"), str)
    if display_name is not None:
        parsed["display_name"] = display_name
    return parsed


def parse_media_relation_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Media Relation sheet into typed data
    ready for the Database.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "from_type": parse_from_sheet(raw.get("from_type"), str),
        # An unparseable cell becomes None rather than raising here. Both ends
        # are foreign keys onto media, so Pull then skips and reports the row
        # (_missing_relation_endpoint) rather than failing the whole tab.
        "from_id": _uuid_or_none(raw.get("from_id")),
        # Preserved as written, not coerced: a kind added in a newer version
        # must survive a round trip through an older one.
        "relation_type": parse_from_sheet(raw.get("relation_type"), str),
        "to_type": parse_from_sheet(raw.get("to_type"), str),
        "to_id": _uuid_or_none(raw.get("to_id")),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_plan_next_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Plan Next sheet into typed data ready for
    the Database.

    The SHEET still carries the (scope, target_id) pair a human can read; the
    TABLE carries three mutually exclusive foreign keys. The translation is
    here, so a sheet written before Step 3 restores unchanged. user_id is not
    in the sheet at all - pull.py stamps the restore owner, the `admin`
    account (Step 4 of the programme replaces that with a username column).
    """
    scope = parse_from_sheet(raw.get("scope"), str)
    # No foreign key in the sheet - the target is whichever table scope and
    # media_type name - so an unparseable cell becomes None and the row is
    # rejected by pull.py rather than failing the whole tab.
    target_id = _uuid_or_none(raw.get("target_id"))
    owners = {"media_id": None, "franchise_id": None, "series_id": None}
    column = OWNER_COLUMN.get(scope or "")
    if column and target_id is not None:
        owners[column] = target_id

    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        # Preserved as written, not coerced: a media type added in a newer
        # version must survive a round trip through an older one.
        "media_type": parse_from_sheet(raw.get("media_type"), str),
        **owners,
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
        # Defaults to "next": a Plan Next tab backed up before rewatch existed
        # has no such column, and every row in it was a queue entry.
        "kind": parse_from_sheet(raw.get("kind"), str) or "next",
        # A sheet backed up before the column existed carries no header, and
        # pull.py drops the key, so those rows restore ungrouped.
        "platform_group": parse_from_sheet(raw.get("platform_group"), str),
    }


def _alone_reviewed_from_sheet(raw: dict, column: str = "alone_reviewed_media_id") -> dict:
    """
    franchise/series `alone_reviewed_media_id`, or collection
    `alone_reviewed_franchise_id`, only when the sheet has the column.

    A backup taken before the column existed has no such header; restoring it
    must leave a review made since alone rather than clear it, the way
    collection_id is handled. A cell that is not a uuid restores as blank.
    """
    if column not in raw:
        return {}
    return {column: _uuid_or_none(raw.get(column))}


def parse_franchise_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Franchise sheet into typed data ready for the Database.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        # A tab backed up before the type split may still say ACG; Pull
        # splits it once the entries are in (split_acg_franchise_types).
        "franchise_type": parse_from_sheet(raw.get("franchise_type"), str),
        "franchise_name_en": parse_from_sheet(raw.get("franchise_name_en"), str),
        "franchise_name_cn": parse_from_sheet(raw.get("franchise_name_cn"), str),
        "franchise_name_roman": parse_from_sheet(raw.get("franchise_name_roman"), str),
        "franchise_name_jp": parse_from_sheet(raw.get("franchise_name_jp"), str),
        "franchise_name_alt": parse_from_sheet(raw.get("franchise_name_alt"), str),
        # Not a column any more: a backup taken before revision u1r2atings3
        # carries it, and Pull files it under the installation owner
        # (legacy_personal.LEGACY_PERSONAL_COLUMNS).
        "my_rating": parse_from_sheet(raw.get("my_rating"), str),
        "franchise_expectation": parse_from_sheet(
            raw.get("franchise_expectation"), str
        ),
        # These six were previously omitted (or, for the size-group maps, added
        # later without being wired up here), so every Pull of the Franchise
        # tab silently wiped them from the database. Four of the six are
        # JSONB fields and go through _safe_json.
        "cover_entry_id": _uuid_or_none(raw.get("cover_entry_id")),
        "type_covers": _safe_json(raw.get("type_covers")),
        "type_slots": _safe_json(raw.get("type_slots")),
        "size_group_derived": _safe_json(raw.get("size_group_derived")),
        "size_group_manual": _safe_json(raw.get("size_group_manual")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }

    parsed.update(_alone_reviewed_from_sheet(raw))

    # Only surface collection_id when the sheet actually has that column.
    # Including it unconditionally would set collection_id=None on every franchise
    # whenever a Franchise tab predating the Collection tier is pulled.
    # Note: this may be a UUID *or* a raw string name, which pull.py resolves.
    if "collection_id" in raw:
        parsed["collection_id"] = parse_from_sheet(raw.get("collection_id"), UUID)

    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_collection_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Collection sheet into typed data ready for the Database.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "collection_name_en": parse_from_sheet(raw.get("collection_name_en"), str),
        "collection_name_cn": parse_from_sheet(raw.get("collection_name_cn"), str),
        "collection_name_roman": parse_from_sheet(
            raw.get("collection_name_roman"), str
        ),
        "collection_name_jp": parse_from_sheet(raw.get("collection_name_jp"), str),
        "collection_name_alt": parse_from_sheet(raw.get("collection_name_alt"), str),
        # Not a column any more: a backup taken before revision u1r2atings3
        # carries it, and Pull files it under the installation owner
        # (legacy_personal.LEGACY_PERSONAL_COLUMNS).
        "my_rating": parse_from_sheet(raw.get("my_rating"), str),
        "collection_expectation": parse_from_sheet(
            raw.get("collection_expectation"), str
        ),
        # Must be a real UUID: unlike franchise_id/series_id there is no
        # name-resolution step for this column, so a junk cell would hit the DB.
        "cover_franchise_id": _uuid_or_none(raw.get("cover_franchise_id")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }

    # Emitted only when the sheet actually has the column. Emitting it always
    # would set no_built_in_orders = None on every collection whenever a
    # Collection tab predating the flag is pulled - the same silent wipe the
    # franchise collection_id safeguard exists to prevent.
    if "no_built_in_orders" in raw:
        parsed["no_built_in_orders"] = parse_from_sheet(
            raw.get("no_built_in_orders"), bool
        )
    parsed.update(_alone_reviewed_from_sheet(raw, "alone_reviewed_franchise_id"))
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_series_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Series sheet into typed data ready for the Database.
    Note: franchise_id could be a UUID or a raw String name.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(
            raw.get("franchise_id"), UUID
        ),  # Might be string, handled in the pull pipeline
        "series_name_en": parse_from_sheet(raw.get("series_name_en"), str),
        "series_name_cn": parse_from_sheet(raw.get("series_name_cn"), str),
        "series_name_roman": parse_from_sheet(raw.get("series_name_roman"), str),
        "series_name_jp": parse_from_sheet(raw.get("series_name_jp"), str),
        "series_name_alt": parse_from_sheet(raw.get("series_name_alt"), str),
        # Not a column any more: a backup taken before revision u1r2atings3
        # carries it, and Pull files it under the installation owner
        # (legacy_personal.LEGACY_PERSONAL_COLUMNS).
        "my_rating": parse_from_sheet(raw.get("my_rating"), str),
        "series_expectation": parse_from_sheet(raw.get("series_expectation"), str),
        # Must be a real UUID: unlike franchise_id there is no name-resolution
        # step for this column, so a junk cell would hit the DB.
        "cover_entry_id": _uuid_or_none(raw.get("cover_entry_id")),
        "type_slots": _safe_json(raw.get("type_slots")),
        "size_group_derived": _safe_json(raw.get("size_group_derived")),
        "size_group_manual": _safe_json(raw.get("size_group_manual")),
        # Previously omitted, so every Pull of the Series tab silently wiped it.
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_alone_reviewed_from_sheet(raw))
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def _renamed(raw: dict, column: str, legacy: str) -> Any:
    """
    The cell under `column`, or under its pre-rename header `legacy` when the
    sheet predates the rename and carries only that. pull.py's RENAMED_COLUMNS
    keeps the value past the header filter in that case.
    """
    return raw.get(column) if column in raw else raw.get(legacy)


def _is_remake_from_sheet(raw: dict) -> bool:
    """
    One anime is_remake cell, or a sheet older than the column's `original_or_remake`
    cell, where only `Remake` was a remake (pull.RENAMED_COLUMNS). The column is
    never NULL, so a blank or unknown cell reads as not a remake rather than
    aborting the tab. A tab with neither header never reaches the row: Pull
    drops the key, and the column's default fills it on insert.
    """
    if "is_remake" in raw:
        return bool(parse_from_sheet(raw.get("is_remake"), bool))
    return parse_from_sheet(raw.get("original_or_remake"), str) == "Remake"


def parse_anime_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Anime sheet into typed data ready for the Database.
    Note: franchise_id and series_id could be a UUID or a raw String name.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "anime_name_en": parse_from_sheet(raw.get("anime_name_en"), str),
        "anime_name_cn": parse_from_sheet(raw.get("anime_name_cn"), str),
        "anime_name_roman": parse_from_sheet(raw.get("anime_name_roman"), str),
        "anime_name_jp": parse_from_sheet(raw.get("anime_name_jp"), str),
        "anime_name_alt": parse_from_sheet(raw.get("anime_name_alt"), str),
        "season_part": parse_from_sheet(raw.get("season_part"), str),
        "airing_type": parse_from_sheet(raw.get("airing_type"), str),
        "airing_status": _airing_status_from_sheet(raw.get("airing_status")),
        "ep_previous": parse_from_sheet(raw.get("ep_previous"), float),
        "ep_total": parse_from_sheet(raw.get("ep_total"), float),
        # Text; a cell from a Backup taken while it was a float reads 17.0,
        # which comes back as "17".
        "ep_special": normalize_ep_special(parse_from_sheet(raw.get("ep_special"), str)),
        "runtime_min": parse_from_sheet(raw.get("runtime_min"), int),
        "is_main": parse_from_sheet(raw.get("is_main"), str),
        "is_remake": _is_remake_from_sheet(raw),
        "release_season": parse_from_sheet(raw.get("release_season"), str),
        # A tab from before the JP/TW split carries one `release_date`, which
        # stood for both.
        "release_date_jp": release_date.normalize(
            parse_from_sheet(_renamed(raw, "release_date_jp", "release_date"), str)
        ),
        "release_date_tw": release_date.normalize(
            parse_from_sheet(_renamed(raw, "release_date_tw", "release_date"), str)
        ),
        "broadcast_day": parse_from_sheet(raw.get("broadcast_day"), str),
        "broadcast_time": parse_from_sheet(raw.get("broadcast_time"), time),
        "studio": parse_from_sheet(raw.get("studio"), str),
        "director": parse_from_sheet(raw.get("director"), str),
        "producer": parse_from_sheet(raw.get("producer"), str),
        "music": parse_from_sheet(raw.get("music"), str),
        "distributor_tw": parse_from_sheet(raw.get("distributor_tw"), str),
        "genre_main": parse_from_sheet(raw.get("genre_main"), str),
        "genre_sub": parse_from_sheet(raw.get("genre_sub"), str),
        "label": parse_from_sheet(raw.get("label"), str),
        "mal_id": parse_from_sheet(raw.get("mal_id"), int),
        "mal_link": parse_from_sheet(raw.get("mal_link"), str),
        "mal_rating": parse_from_sheet(raw.get("mal_rating"), float),
        "mal_rank": parse_from_sheet(raw.get("mal_rank"), str),
        "anilist_rating": parse_from_sheet(raw.get("anilist_rating"), int),
        "anilist_rank": parse_from_sheet(raw.get("anilist_rank"), int),
        "anilist_popularity_rank": parse_from_sheet(
            raw.get("anilist_popularity_rank"), int
        ),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_anime_movie_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Anime Movies sheet into typed data ready for the Database.
    franchise_id may be a UUID or a raw string name — handled in the pull pipeline.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "anime_movie_name_en": parse_from_sheet(raw.get("anime_movie_name_en"), str),
        "anime_movie_name_cn": parse_from_sheet(raw.get("anime_movie_name_cn"), str),
        "anime_movie_name_roman": parse_from_sheet(
            raw.get("anime_movie_name_roman"), str
        ),
        "anime_movie_name_jp": parse_from_sheet(raw.get("anime_movie_name_jp"), str),
        "anime_movie_name_alt": parse_from_sheet(raw.get("anime_movie_name_alt"), str),
        "release_status": _film_release_status_from_sheet(raw),
        # Blank or unknown reads as Cinema, the type every anime movie had
        # before the column existed.
        "release_type": parse_from_sheet(raw.get("release_type"), str) or "Cinema",
        "mal_rating": parse_from_sheet(raw.get("mal_rating"), float),
        "mal_rank": parse_from_sheet(raw.get("mal_rank"), str),
        "anilist_rating": parse_from_sheet(raw.get("anilist_rating"), int),
        "anilist_rank": parse_from_sheet(raw.get("anilist_rank"), int),
        "anilist_popularity_rank": parse_from_sheet(
            raw.get("anilist_popularity_rank"), int
        ),
        "length_min": parse_from_sheet(raw.get("length_min"), int),
        "release_date_jp": release_date.normalize(parse_from_sheet(raw.get("release_date_jp"), str)),
        "release_date_tw": release_date.normalize(parse_from_sheet(raw.get("release_date_tw"), str)),
        "studio": parse_from_sheet(raw.get("studio"), str),
        "director": parse_from_sheet(raw.get("director"), str),
        # The publisher credit, under anime's header - see
        # sheet_column_for("anime-movie", "publisher").
        "distributor_tw": parse_from_sheet(raw.get("distributor_tw"), str),
        "mal_id": parse_from_sheet(raw.get("mal_id"), int),
        "mal_link": parse_from_sheet(raw.get("mal_link"), str),
        "genre_main": parse_from_sheet(raw.get("genre_main"), str),
        "genre_sub": parse_from_sheet(raw.get("genre_sub"), str),
        "label": parse_from_sheet(raw.get("label"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_movie_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Movies sheet into typed data ready for the Database.
    franchise_id and series_id may be a UUID or a raw string name — handled in the pull pipeline.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "movie_name_en": parse_from_sheet(raw.get("movie_name_en"), str),
        "movie_name_cn": parse_from_sheet(raw.get("movie_name_cn"), str),
        "movie_name_alt": parse_from_sheet(raw.get("movie_name_alt"), str),
        "release_status": _film_release_status_from_sheet(raw),
        "imdb_rating": parse_from_sheet(raw.get("imdb_rating"), float),
        "ratings_refreshed_at": parse_from_sheet(raw.get("ratings_refreshed_at"), datetime),
        "movie_type": parse_from_sheet(raw.get("movie_type"), str),
        "is_main": parse_from_sheet(raw.get("is_main"), str),
        # No legacy column - movie/original_source is a tag field the credits
        # redesign added, so it only ever shows up at the end of the tab under
        # its own key (renamed from source_official alongside the field key -
        # tv-show and cartoon keep the old header instead, since they DO have
        # a legacy column to stay compatible with). Popped out in pull.py
        # before the setattr loop, exactly like the anime/manga/book/comic
        # credit columns.
        "original_source": parse_from_sheet(raw.get("original_source"), str),
        "length_min": parse_from_sheet(raw.get("length_min"), int),
        "release_date_usa": release_date.normalize(parse_from_sheet(raw.get("release_date_usa"), str)),
        "release_date_tw": release_date.normalize(parse_from_sheet(raw.get("release_date_tw"), str)),
        "director": parse_from_sheet(raw.get("director"), str),
        "imdb_id": parse_from_sheet(raw.get("imdb_id"), str),
        "imdb_link": parse_from_sheet(raw.get("imdb_link"), str),
        "type_slots": _safe_json(raw.get("type_slots")),
        "genre_main": parse_from_sheet(raw.get("genre_main"), str),
        "genre_sub": parse_from_sheet(raw.get("genre_sub"), str),
        "label": parse_from_sheet(raw.get("label"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_tv_show_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the TV Shows sheet into typed data ready for the Database.
    franchise_id and series_id may be a UUID or a raw string name — handled in the pull pipeline.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "tv_name_en": parse_from_sheet(raw.get("tv_name_en"), str),
        "tv_name_cn": parse_from_sheet(raw.get("tv_name_cn"), str),
        "tv_name_alt": parse_from_sheet(raw.get("tv_name_alt"), str),
        "region": parse_from_sheet(raw.get("region"), str),
        "season_part": parse_from_sheet(raw.get("season_part"), str),
        "source_official": parse_from_sheet(raw.get("source_official"), str),
        "airing_type": parse_from_sheet(raw.get("airing_type"), str),
        "airing_status": _airing_status_from_sheet(raw.get("airing_status")),
        "is_main": parse_from_sheet(raw.get("is_main"), str),
        "ep_total": parse_from_sheet(raw.get("ep_total"), float),
        "runtime_min": parse_from_sheet(raw.get("runtime_min"), int),
        "imdb_rating": parse_from_sheet(raw.get("imdb_rating"), float),
        "imdb_series_rating": parse_from_sheet(raw.get("imdb_series_rating"), float),
        "ratings_refreshed_at": parse_from_sheet(raw.get("ratings_refreshed_at"), datetime),
        "release_date": release_date.normalize(parse_from_sheet(raw.get("release_date"), str)),
        "imdb_id": parse_from_sheet(raw.get("imdb_id"), str),
        "imdb_link": parse_from_sheet(raw.get("imdb_link"), str),
        "genre_main": parse_from_sheet(raw.get("genre_main"), str),
        "genre_sub": parse_from_sheet(raw.get("genre_sub"), str),
        "label": parse_from_sheet(raw.get("label"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_cartoon_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Cartoon sheet into typed data ready for the Database.
    franchise_id and series_id may be a UUID or a raw string name — handled in the pull pipeline.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "cartoon_name_en": parse_from_sheet(raw.get("cartoon_name_en"), str),
        "cartoon_name_cn": parse_from_sheet(raw.get("cartoon_name_cn"), str),
        "cartoon_name_alt": parse_from_sheet(raw.get("cartoon_name_alt"), str),
        "season_part": parse_from_sheet(raw.get("season_part"), str),
        "source_official": parse_from_sheet(raw.get("source_official"), str),
        "airing_type": parse_from_sheet(raw.get("airing_type"), str),
        "airing_status": _airing_status_from_sheet(raw.get("airing_status")),
        "is_main": parse_from_sheet(raw.get("is_main"), str),
        "ep_total": parse_from_sheet(raw.get("ep_total"), float),
        "runtime_min": parse_from_sheet(
            _renamed(raw, "runtime_min", "length_ep_min"), int
        ),
        "imdb_rating": parse_from_sheet(raw.get("imdb_rating"), float),
        "imdb_series_rating": parse_from_sheet(raw.get("imdb_series_rating"), float),
        "ratings_refreshed_at": parse_from_sheet(raw.get("ratings_refreshed_at"), datetime),
        "release_date": release_date.normalize(parse_from_sheet(raw.get("release_date"), str)),
        "imdb_id": parse_from_sheet(raw.get("imdb_id"), str),
        "imdb_link": parse_from_sheet(raw.get("imdb_link"), str),
        "genre_main": parse_from_sheet(raw.get("genre_main"), str),
        "genre_sub": parse_from_sheet(raw.get("genre_sub"), str),
        "label": parse_from_sheet(raw.get("label"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_manga_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Manga sheet into typed data ready for the Database.
    franchise_id and series_id may be a UUID or a raw string name.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "manga_name_en": parse_from_sheet(raw.get("manga_name_en"), str),
        "manga_name_cn": parse_from_sheet(raw.get("manga_name_cn"), str),
        "manga_name_roman": parse_from_sheet(raw.get("manga_name_roman"), str),
        "manga_name_jp": parse_from_sheet(raw.get("manga_name_jp"), str),
        "manga_name_alt": parse_from_sheet(raw.get("manga_name_alt"), str),
        "region": parse_from_sheet(raw.get("region"), str),
        "is_main": parse_from_sheet(raw.get("is_main"), str),
        "serialization_status": parse_from_sheet(raw.get("serialization_status"), str),
        "vol_total": parse_from_sheet(raw.get("vol_total"), float),
        "ch_total": parse_from_sheet(raw.get("ch_total"), float),
        "mal_rating": parse_from_sheet(raw.get("mal_rating"), float),
        "mal_rank": parse_from_sheet(raw.get("mal_rank"), str),
        "anilist_rating": parse_from_sheet(raw.get("anilist_rating"), int),
        "anilist_rank": parse_from_sheet(raw.get("anilist_rank"), int),
        "anilist_popularity_rank": parse_from_sheet(
            raw.get("anilist_popularity_rank"), int
        ),
        "author_plot": parse_from_sheet(raw.get("author_plot"), str),
        "author_draw": parse_from_sheet(raw.get("author_draw"), str),
        "release_date": release_date.normalize(parse_from_sheet(raw.get("release_date"), str)),
        "end_date": release_date.normalize(parse_from_sheet(raw.get("end_date"), str)),
        # Absent from a tab backed up before the columns existed: None.
        "next_vol_release_date_jp": release_date.normalize(
            parse_from_sheet(raw.get("next_vol_release_date_jp"), str)
        ),
        "next_vol_release_date_tw": release_date.normalize(
            parse_from_sheet(raw.get("next_vol_release_date_tw"), str)
        ),
        "anime_studio": parse_from_sheet(raw.get("anime_studio"), str),
        "publisher_tw": parse_from_sheet(raw.get("publisher_tw"), str),
        "mal_id": parse_from_sheet(raw.get("mal_id"), int),
        "mal_link": parse_from_sheet(raw.get("mal_link"), str),
        "genre_main": parse_from_sheet(raw.get("genre_main"), str),
        "genre_sub": parse_from_sheet(raw.get("genre_sub"), str),
        "label": parse_from_sheet(raw.get("label"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_book_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Book sheet into typed data ready for the Database.
    franchise_id and series_id may be a UUID or a raw string name. A tab
    written before Novel became Book names its columns novel_name_* and
    release_date (pull.RENAMED_COLUMNS).
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "book_name_en": parse_from_sheet(_renamed(raw, "book_name_en", "novel_name_en"), str),
        "book_name_cn": parse_from_sheet(_renamed(raw, "book_name_cn", "novel_name_cn"), str),
        "book_name_roman": parse_from_sheet(_renamed(raw, "book_name_roman", "novel_name_roman"), str),
        "book_name_jp": parse_from_sheet(_renamed(raw, "book_name_jp", "novel_name_jp"), str),
        "book_name_alt": parse_from_sheet(_renamed(raw, "book_name_alt", "novel_name_alt"), str),
        "region": parse_from_sheet(raw.get("region"), str),
        "type": parse_from_sheet(raw.get("type"), str),
        "version": parse_from_sheet(raw.get("version"), str),
        "is_main": parse_from_sheet(raw.get("is_main"), str),
        # Absent from a tab backed up before the column existed: None.
        "anime_studio": parse_from_sheet(raw.get("anime_studio"), str),
        "serialization_status": parse_from_sheet(raw.get("serialization_status"), str),
        "vol_total_original": parse_from_sheet(raw.get("vol_total_original"), float),
        "vol_total_tw": parse_from_sheet(raw.get("vol_total_tw"), float),
        "arc_total": parse_from_sheet(raw.get("arc_total"), float),
        "ch_total": parse_from_sheet(raw.get("ch_total"), float),
        "mal_rating": parse_from_sheet(raw.get("mal_rating"), float),
        "mal_rank": parse_from_sheet(raw.get("mal_rank"), str),
        "anilist_rating": parse_from_sheet(raw.get("anilist_rating"), int),
        "anilist_rank": parse_from_sheet(raw.get("anilist_rank"), int),
        "anilist_popularity_rank": parse_from_sheet(
            raw.get("anilist_popularity_rank"), int
        ),
        "author": parse_from_sheet(raw.get("author"), str),
        "illustrator": parse_from_sheet(raw.get("illustrator"), str),
        # A tab from before Novel became Book carries one `release_date`, the
        # original's; pull.RENAMED_COLUMNS keeps it as the JP one.
        "release_date_jp": release_date.normalize(
            parse_from_sheet(_renamed(raw, "release_date_jp", "release_date"), str)
        ),
        "release_date_tw": release_date.normalize(parse_from_sheet(raw.get("release_date_tw"), str)),
        "end_date": release_date.normalize(parse_from_sheet(raw.get("end_date"), str)),
        "publisher_tw": parse_from_sheet(raw.get("publisher_tw"), str),
        "mal_id": parse_from_sheet(raw.get("mal_id"), int),
        "mal_link": parse_from_sheet(raw.get("mal_link"), str),
        "openlibrary_link": parse_from_sheet(raw.get("openlibrary_link"), str),
        "openlibrary_id": parse_from_sheet(raw.get("openlibrary_id"), str),
        "genre_main": parse_from_sheet(raw.get("genre_main"), str),
        "genre_sub": parse_from_sheet(raw.get("genre_sub"), str),
        "label": parse_from_sheet(raw.get("label"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_book_unit_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Book Unit sheet into typed data ready
    for the Database.

    book_id goes through _uuid_or_none: unlike the entry tabs there is no
    name to resolve a bad cell against, so anything unparseable must become
    NULL rather than reach Postgres as a string.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "book_id": _uuid_or_none(_renamed(raw, "book_id", "novel_id")),
        "unit_kind": parse_from_sheet(raw.get("unit_kind"), str),
        "position": parse_from_sheet(raw.get("position"), float),
        "unit_key": parse_from_sheet(raw.get("unit_key"), str),
        "name_cn": parse_from_sheet(raw.get("name_cn"), str),
        "name_en": parse_from_sheet(raw.get("name_en"), str),
        # Not a column any more: a backup taken before revision u1r2atings3
        # carries it, and Pull files it under the installation owner
        # (legacy_personal.LEGACY_PERSONAL_COLUMNS).
        "remark": parse_from_sheet(raw.get("remark"), str),
        "ch_count": parse_from_sheet(raw.get("ch_count"), float),
        # Absent from a tab backed up before the columns existed: None.
        "release_date_jp": release_date.normalize(
            parse_from_sheet(raw.get("release_date_jp"), str)
        ),
        "release_date_tw": release_date.normalize(
            parse_from_sheet(raw.get("release_date_tw"), str)
        ),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "my_rating": parse_from_sheet(raw.get("my_rating"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_comic_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Comic sheet into typed data ready for the Database.
    franchise_id and series_id may be a UUID or a raw string name.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "comic_name_en": parse_from_sheet(raw.get("comic_name_en"), str),
        "comic_name_cn": parse_from_sheet(raw.get("comic_name_cn"), str),
        "comic_name_alt": parse_from_sheet(raw.get("comic_name_alt"), str),
        "volume_label": parse_from_sheet(raw.get("volume_label"), str),
        "comic_type": parse_from_sheet(raw.get("comic_type"), str),
        "publisher": parse_from_sheet(raw.get("publisher"), str),
        "imprint": parse_from_sheet(raw.get("imprint"), str),
        "continuity": parse_from_sheet(raw.get("continuity"), str),
        "era": parse_from_sheet(raw.get("era"), str),
        "events": parse_from_sheet(raw.get("events"), str),
        "writer": parse_from_sheet(raw.get("writer"), str),
        "artist": parse_from_sheet(raw.get("artist"), str),
        "release_date": release_date.normalize(parse_from_sheet(raw.get("release_date"), str)),
        "end_date": release_date.normalize(parse_from_sheet(raw.get("end_date"), str)),
        # No publisher_tw: comic's copy of that vocabulary was defined and
        # never used, and left the Comic tab with the migration. A stale sheet
        # still carrying the column is ignored rather than restored - the
        # comic publisher is the `publisher` column above.
        "issue_total": parse_from_sheet(raw.get("issue_total"), float),
        "serialization_status": parse_from_sheet(raw.get("serialization_status"), str),
        "read_order": parse_from_sheet(raw.get("read_order"), float),
        "comicvine_id": parse_from_sheet(raw.get("comicvine_id"), int),
        "comicvine_link": parse_from_sheet(raw.get("comicvine_link"), str),
        "genre_main": parse_from_sheet(raw.get("genre_main"), str),
        "genre_sub": parse_from_sheet(raw.get("genre_sub"), str),
        "label": parse_from_sheet(raw.get("label"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


# A release status that left GAME_RELEASE_STATUSES, read as the status its
# rows were moved to, so a backup taken before the change restores cleanly.
_LEGACY_GAME_RELEASE_STATUSES = {"Rumored": "Unreleased"}


def _game_release_status_from_sheet(val: Any) -> Optional[str]:
    """games / h_game release_status, with a retired value read as its successor."""
    status = parse_from_sheet(val, str)
    return _LEGACY_GAME_RELEASE_STATUSES.get(status, status)


def parse_game_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Game sheet into typed data ready for the
    Database.

    franchise_id, series_id and base_game_id may each be a UUID or a raw string
    name: the first two are resolved by the hierarchy resolver on Pull, and a
    base game entered by title is left for a later edit rather than dropped.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "game_name_en": parse_from_sheet(raw.get("game_name_en"), str),
        "game_name_cn": parse_from_sheet(raw.get("game_name_cn"), str),
        "game_name_roman": parse_from_sheet(raw.get("game_name_roman"), str),
        "game_name_jp": parse_from_sheet(raw.get("game_name_jp"), str),
        "game_name_alt": parse_from_sheet(raw.get("game_name_alt"), str),
        "game_type": parse_from_sheet(raw.get("game_type"), str),
        "is_main": _single_choice_from_sheet(raw.get("is_main"), "is_main"),
        "base_game_id": parse_from_sheet(raw.get("base_game_id"), UUID),
        "completion_level": parse_from_sheet(raw.get("completion_level"), str),
        "all_endings": parse_completion_flag(raw.get("all_endings")),
        "all_achievements": parse_completion_flag(
            raw.get("all_achievements"), GAME_ACHIEVEMENT_FLAGS
        ),
        "all_collected": parse_completion_flag(raw.get("all_collected")),
        "steam_progress_sync": parse_from_sheet(raw.get("steam_progress_sync"), bool),
        "achievements_earned": parse_from_sheet(raw.get("achievements_earned"), int),
        "achievements_total": parse_from_sheet(raw.get("achievements_total"), int),
        "release_status": _game_release_status_from_sheet(raw.get("release_status")),
        "release_date": release_date.normalize(
            parse_from_sheet(raw.get("release_date"), str)
        ),
        "current_patch": parse_from_sheet(raw.get("current_patch"), str),
        "hours_played": parse_from_sheet(raw.get("hours_played"), float),
        "hltb_main": parse_from_sheet(raw.get("hltb_main"), float),
        "hltb_main_extra": parse_from_sheet(raw.get("hltb_main_extra"), float),
        "hltb_completionist": parse_from_sheet(raw.get("hltb_completionist"), float),
        "price_original_us": parse_from_sheet(raw.get("price_original_us"), Decimal),
        "price_original_jp": parse_from_sheet(raw.get("price_original_jp"), Decimal),
        "price_original_tw": parse_from_sheet(raw.get("price_original_tw"), Decimal),
        "metacritic_score": parse_from_sheet(raw.get("metacritic_score"), int),
        "metacritic_user_score": parse_from_sheet(
            raw.get("metacritic_user_score"), float
        ),
        "label": parse_from_sheet(raw.get("label"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "igdb_id": parse_from_sheet(raw.get("igdb_id"), int),
        "igdb_link": parse_from_sheet(raw.get("igdb_link"), str),
        "steam_appid": parse_from_sheet(raw.get("steam_appid"), int),
        "steam_link": parse_from_sheet(raw.get("steam_link"), str),
        "type_slots": _safe_json(raw.get("type_slots")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "note_section_marks": _note_section_marks_from_sheet(raw.get("note_section_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


# An originality value a sheet backed up before its rename still holds. Shared
# by h-comic and hentai, which read one vocabulary (H_COMIC_ORIGINALITY).
_LEGACY_ORIGINALITY = {"原創": "原版"}


def _originality_from_sheet(val: Any) -> Optional[str]:
    """h_comic / hentai originality, with a renamed value read as its new name."""
    originality = parse_from_sheet(val, str)
    return _LEGACY_ORIGINALITY.get(originality, originality)


def parse_h_comic_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the H-Comic sheet into typed data ready for
    the Database.

    franchise_id and series_id may each be a UUID or a raw string name, like
    every entry tab. The credit and tag columns carry their own keys as
    headers - the type is new, so none has a legacy header - and Pull applies
    them through replace_credits / replace_tags once the row exists.

    The region's unused columns are NOT cleared here: a parser only types what
    the sheet says. Pull runs enforce_h_comic_invariants after the tab lands,
    which clears them, and enforce_gated_label_invariants, which re-attaches
    the h-comic label.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "h_comic_name_en": parse_from_sheet(raw.get("h_comic_name_en"), str),
        "h_comic_name_cn": parse_from_sheet(raw.get("h_comic_name_cn"), str),
        "h_comic_name_alt": parse_from_sheet(raw.get("h_comic_name_alt"), str),
        "h_comic_name_jp": parse_from_sheet(raw.get("h_comic_name_jp"), str),
        "h_comic_name_kr": parse_from_sheet(raw.get("h_comic_name_kr"), str),
        "region": parse_from_sheet(raw.get("region"), str),
        "originality": _originality_from_sheet(raw.get("originality")),
        "animation_status": parse_from_sheet(raw.get("animation_status"), str),
        "series_number": parse_from_sheet(raw.get("series_number"), int),
        "serialization_status": parse_from_sheet(
            raw.get("serialization_status"), str
        ),
        "page_total": parse_from_sheet(raw.get("page_total"), float),
        "ch_total": parse_from_sheet(raw.get("ch_total"), float),
        "ch_behind": parse_from_sheet(raw.get("ch_behind"), float),
        "release_date": release_date.normalize(
            parse_from_sheet(raw.get("release_date"), str)
        ),
        "end_date": release_date.normalize(parse_from_sheet(raw.get("end_date"), str)),
        "mal_id": parse_from_sheet(raw.get("mal_id"), int),
        "mal_link": parse_from_sheet(raw.get("mal_link"), str),
        # An old sheet's header: no column any more. Pull hands it to
        # legacy_personal, which files it as the installation owner's order.
        "highlight_group_order": _safe_json(raw.get("highlight_group_order")),
        "illustrator": parse_from_sheet(raw.get("illustrator"), str),
        "author": parse_from_sheet(raw.get("author"), str),
        "club": parse_from_sheet(raw.get("club"), str),
        "original_source": parse_from_sheet(raw.get("original_source"), str),
        "h_genre_plot": parse_from_sheet(raw.get("h_genre_plot"), str),
        "h_genre_appearance": parse_from_sheet(raw.get("h_genre_appearance"), str),
        "h_genre_relation": parse_from_sheet(raw.get("h_genre_relation"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_hentai_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Hentai sheet into typed data ready for
    the Database.

    franchise_id and series_id may each be a UUID or a raw string name, like
    every entry tab. The credit and tag columns carry their own keys as
    headers - the type is new, so none has a legacy header - and Pull applies
    them through replace_credits / replace_tags once the row exists. Pull runs
    enforce_gated_label_invariants after the tab lands, which re-attaches the
    hentai label.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "hentai_name_en": parse_from_sheet(raw.get("hentai_name_en"), str),
        "hentai_name_cn": parse_from_sheet(raw.get("hentai_name_cn"), str),
        "hentai_name_roman": parse_from_sheet(raw.get("hentai_name_roman"), str),
        "hentai_name_jp": parse_from_sheet(raw.get("hentai_name_jp"), str),
        "hentai_name_alt": parse_from_sheet(raw.get("hentai_name_alt"), str),
        "source_material": parse_from_sheet(raw.get("source_material"), str),
        "originality": _originality_from_sheet(raw.get("originality")),
        "series_number": parse_from_sheet(raw.get("series_number"), int),
        "airing_status": _airing_status_from_sheet(raw.get("airing_status")),
        "release_date": release_date.normalize(
            parse_from_sheet(raw.get("release_date"), str)
        ),
        "ep_total": parse_from_sheet(raw.get("ep_total"), float),
        "mal_id": parse_from_sheet(raw.get("mal_id"), int),
        "mal_link": parse_from_sheet(raw.get("mal_link"), str),
        "anidb_id": parse_from_sheet(raw.get("anidb_id"), int),
        "anidb_link": parse_from_sheet(raw.get("anidb_link"), str),
        "studio": parse_from_sheet(raw.get("studio"), str),
        "director": parse_from_sheet(raw.get("director"), str),
        "author": parse_from_sheet(raw.get("author"), str),
        "h_genre_plot": parse_from_sheet(raw.get("h_genre_plot"), str),
        "h_genre_appearance": parse_from_sheet(raw.get("h_genre_appearance"), str),
        "h_genre_relation": parse_from_sheet(raw.get("h_genre_relation"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def _choice_list_from_sheet(val: Any, column: str) -> Optional[list]:
    """
    One h-game multi-choice cell: a JSON list (what Backup writes) or a
    comma-separated string (what a hand edit writes). Values outside the
    vocabulary are dropped and logged, never stored and never fatal to the
    tab; the kept ones come back in vocabulary order.
    """
    if val is None or not str(val).strip():
        return None
    raw = str(val).strip()
    if raw.startswith("["):
        parsed = _safe_json(raw)
        if parsed is None:
            return None
        raw = parsed
    allowed, label = CHOICE_LISTS[column]
    return lenient_choice_list(raw, allowed, label)


def _single_choice_from_sheet(val: Any, column: str) -> Optional[str]:
    """One h-game single-choice cell - or a game's is_main, whose vocabulary
    h-game shares - where a value outside the vocabulary is None."""
    value = parse_from_sheet(val, str)
    allowed, _label = SINGLE_CHOICES[column]
    return value if value in allowed else None


def parse_h_game_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the H-Game sheet into typed data ready for
    the Database.

    franchise_id, series_id and base_game_id may each be a UUID or a raw
    string name, as on the Game tab. The credit and tag columns carry their
    own keys as headers - the type is new, so none has a legacy header - and
    Pull applies them through replace_credits / replace_tags once the row
    exists. The fixed-choice fields keep only values inside their
    vocabularies; Pull re-attaches the h-game label after the tab lands.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": parse_from_sheet(raw.get("franchise_id"), UUID),
        "series_id": parse_from_sheet(raw.get("series_id"), UUID),
        "h_game_name_en": parse_from_sheet(raw.get("h_game_name_en"), str),
        "h_game_name_cn": parse_from_sheet(raw.get("h_game_name_cn"), str),
        "h_game_name_jp": parse_from_sheet(raw.get("h_game_name_jp"), str),
        "h_game_name_roman": parse_from_sheet(raw.get("h_game_name_roman"), str),
        "h_game_name_alt": parse_from_sheet(raw.get("h_game_name_alt"), str),
        "series_number": parse_from_sheet(raw.get("series_number"), int),
        "playstyle": _single_choice_from_sheet(raw.get("playstyle"), "playstyle"),
        "game_type": parse_from_sheet(raw.get("game_type"), str),
        "is_main": _single_choice_from_sheet(raw.get("is_main"), "is_main"),
        "base_game_id": parse_from_sheet(raw.get("base_game_id"), UUID),
        "release_status": _game_release_status_from_sheet(raw.get("release_status")),
        "release_date": release_date.normalize(
            parse_from_sheet(raw.get("release_date"), str)
        ),
        "current_patch": parse_from_sheet(raw.get("current_patch"), str),
        "completion_level": parse_from_sheet(raw.get("completion_level"), str),
        "all_endings": parse_completion_flag(raw.get("all_endings")),
        "all_cg": parse_completion_flag(raw.get("all_cg")),
        "steam_progress_sync": parse_from_sheet(raw.get("steam_progress_sync"), bool),
        "achievements_earned": parse_from_sheet(raw.get("achievements_earned"), int),
        "achievements_total": parse_from_sheet(raw.get("achievements_total"), int),
        "hltb_main": parse_from_sheet(raw.get("hltb_main"), float),
        "hltb_main_extra": parse_from_sheet(raw.get("hltb_main_extra"), float),
        "hltb_completionist": parse_from_sheet(raw.get("hltb_completionist"), float),
        "price_original_us": parse_from_sheet(raw.get("price_original_us"), Decimal),
        "price_original_jp": parse_from_sheet(raw.get("price_original_jp"), Decimal),
        "price_original_tw": parse_from_sheet(raw.get("price_original_tw"), Decimal),
        "language_availability": _single_choice_from_sheet(
            raw.get("language_availability"), "language_availability"
        ),
        # A sheet last backed up before the column took this name still heads
        # it audio_availability; read that rather than lose the column.
        "dialogue_audio": _choice_list_from_sheet(
            raw.get("dialogue_audio", raw.get("audio_availability")),
            "dialogue_audio",
        ),
        "sound_effect": _choice_list_from_sheet(
            raw.get("sound_effect"), "sound_effect"
        ),
        "h_presentation": _choice_list_from_sheet(
            raw.get("h_presentation"), "h_presentation"
        ),
        "art_style": _choice_list_from_sheet(raw.get("art_style"), "art_style"),
        "h_art_style": _choice_list_from_sheet(
            raw.get("h_art_style"), "h_art_style"
        ),
        "platform": _choice_list_from_sheet(raw.get("platform"), "platform"),
        "igdb_id": parse_from_sheet(raw.get("igdb_id"), int),
        "igdb_link": parse_from_sheet(raw.get("igdb_link"), str),
        "steam_appid": parse_from_sheet(raw.get("steam_appid"), int),
        "steam_link": parse_from_sheet(raw.get("steam_link"), str),
        "dlsite_link_jp": parse_from_sheet(raw.get("dlsite_link_jp"), str),
        "dlsite_link_tw": parse_from_sheet(raw.get("dlsite_link_tw"), str),
        # An old sheet's header: no column any more. Pull hands it to
        # legacy_personal, which files it as the installation owner's order.
        "highlight_group_order": _safe_json(raw.get("highlight_group_order")),
        "type_slots": _safe_json(raw.get("type_slots")),
        "studio": parse_from_sheet(raw.get("studio"), str),
        "h_game_genre": parse_from_sheet(raw.get("h_game_genre"), str),
        "h_game_theme": parse_from_sheet(raw.get("h_game_theme"), str),
        "h_genre_plot": parse_from_sheet(raw.get("h_genre_plot"), str),
        "h_genre_appearance": parse_from_sheet(raw.get("h_genre_appearance"), str),
        "h_genre_relation": parse_from_sheet(raw.get("h_genre_relation"), str),
        "cover_image_file": parse_from_sheet(raw.get("cover_image_file"), str),
        "cover_image_focus": _focus_from_sheet(raw.get("cover_image_focus")),
        "field_marks": _field_marks_from_sheet(raw.get("field_marks")),
        "note_section_marks": _note_section_marks_from_sheet(raw.get("note_section_marks")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_person_membership_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Person Membership sheet.

    Both ends cite a person by uuid, and a person's uuid is minted per
    database - Pull translates each through the Person tab by natural key
    before the row is stored (DERIVED_IDENTITY_PARENTS in pull.py).
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "member_id": _uuid_or_none(raw.get("member_id")),
        "club_id": _uuid_or_none(raw.get("club_id")),
        "position": parse_from_sheet(raw.get("position"), int) or 0,
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
    }


def parse_company_relation_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Company Relation sheet: one side of a
    relation, with that side's remark. Each end is a studio or a publisher,
    so of each pair of id columns one is set and the other blank.

    Every end cites its company by uuid, and a company's uuid is minted per
    database - Pull translates each through the Studio or Publisher tab by
    natural key before the row is stored (DERIVED_IDENTITY_PARENTS in pull.py).
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "studio_id": _uuid_or_none(raw.get("studio_id")),
        "publisher_id": _uuid_or_none(raw.get("publisher_id")),
        "related_studio_id": _uuid_or_none(raw.get("related_studio_id")),
        "related_publisher_id": _uuid_or_none(raw.get("related_publisher_id")),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_person_affiliation_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Person Affiliation sheet: one person
    belonging to one studio. Both ends are translated through their own tab,
    as Company Relation's are.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "person_id": _uuid_or_none(raw.get("person_id")),
        "studio_id": _uuid_or_none(raw.get("studio_id")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
    }


def parse_franchise_relation_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Franchise Relation sheet: one side of a
    relation, with that side's remark. A franchise's uuid travels with the
    Franchise tab, so both ends are stored as written.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": _uuid_or_none(raw.get("franchise_id")),
        "related_franchise_id": _uuid_or_none(raw.get("related_franchise_id")),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_series_relation_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Series Relation sheet: one side of a
    relation, with that side's remark. A series' uuid travels with the Series
    tab, so both ends are stored as written, as Franchise Relation's are.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "series_id": _uuid_or_none(raw.get("series_id")),
        "related_series_id": _uuid_or_none(raw.get("related_series_id")),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


# A storefront value a sheet backed up before its rename still holds.
_LEGACY_STOREFRONTS = {"Physical": "Physical Store"}


def _storefront_from_sheet(val: Any) -> Optional[str]:
    """game_copy.storefront, with a renamed value read as its new name."""
    storefront = parse_from_sheet(val, str)
    return _LEGACY_STOREFRONTS.get(storefront, storefront)


def parse_game_copy_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Game Copy sheet into typed data ready for
    the Database.

    game_id is a real foreign key with no name-resolution step - the Game tab
    restores first, so an unparseable cell is an error, not a title to look up.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "game_id": _uuid_or_none(raw.get("game_id")),
        "storefront": _storefront_from_sheet(raw.get("storefront")),
        "ownership": parse_from_sheet(raw.get("ownership"), str),
        "copy_format": parse_from_sheet(raw.get("copy_format"), str),
        "acquisition": parse_from_sheet(raw.get("acquisition"), str),
        "price_paid": parse_from_sheet(raw.get("price_paid"), Decimal),
        "price_currency": parse_from_sheet(raw.get("price_currency"), str),
        "acquired_date": release_date.normalize(
            parse_from_sheet(raw.get("acquired_date"), str)
        ),
        # Absent from a sheet backed up before the columns existed, which
        # reads as None like any blank cell.
        "sell_price": parse_from_sheet(raw.get("sell_price"), Decimal),
        "sell_currency": parse_from_sheet(raw.get("sell_currency"), str),
        "hours_played": parse_from_sheet(raw.get("hours_played"), float),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "position": parse_from_sheet(raw.get("position"), int) or 0,
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
    }


# The block kinds g2c3hbranch4 folded into `part`.
_OLD_PART_KINDS = frozenset({"choice", "scene"})


def parse_game_note_section_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Game Note Section sheet into typed data
    ready for the Database. Plain uuid identity: a note's `section` names it.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "game_id": _uuid_or_none(raw.get("game_id")),
        "title": parse_from_sheet(raw.get("title"), str),
        "fields": json.loads(raw["fields"]) if raw.get("fields") else [],
        "sort_index": parse_from_sheet(raw.get("sort_index"), int) or 0,
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_game_choice_group_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Game Choice Group sheet into typed data
    ready for the Database. Plain uuid identity, as the items have.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "game_id": _uuid_or_none(raw.get("game_id")),
        "name": parse_from_sheet(raw.get("name"), str),
        "sort_index": parse_from_sheet(raw.get("sort_index"), int) or 0,
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_game_choice_node_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Game Choice Node sheet into typed data
    ready for the Database.

    Plain uuid identity: an item is created by hand on one machine and travels
    with its uuid, which is also what a save's `choice_node` names.

    A sheet written before items had a type carries blocks only, so a row
    without one is a block. One written before blocks were start, part and
    ending carries the old kinds `choice` and `scene`; both read as `part`,
    which is what that revision did to the stored rows.
    """
    item_type = parse_from_sheet(raw.get("type"), str) or "block"
    kind = parse_from_sheet(raw.get("kind"), str)
    if kind in _OLD_PART_KINDS:
        kind = "part"
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "game_id": _uuid_or_none(raw.get("game_id")),
        "group_id": _uuid_or_none(raw.get("group_id")),
        "type": item_type,
        "kind": kind if item_type == "block" else None,
        "title": parse_from_sheet(raw.get("title"), str),
        "content": parse_from_sheet(raw.get("content"), str),
        "sort_index": parse_from_sheet(raw.get("sort_index"), int) or 0,
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_game_choice_edge_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Game Choice Edge sheet into typed data
    ready for the Database. Both ends are real foreign keys onto the node tab,
    which restores first. A tab still shaped for branches is refused before
    it reaches this parser (pull.py, _refuse_stale_shape).
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "game_id": _uuid_or_none(raw.get("game_id")),
        "from_node_id": _uuid_or_none(raw.get("from_node_id")),
        "to_node_id": _uuid_or_none(raw.get("to_node_id")),
        "sort_index": parse_from_sheet(raw.get("sort_index"), int) or 0,
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_game_choice_mark_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Game Choice Mark sheet into typed data
    ready for the Database. user_id is parsed but not trusted: Pull replaces
    it with the installation owner, as it does for Game Copy.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "user_id": _uuid_or_none(raw.get("user_id")),
        "game_id": _uuid_or_none(raw.get("game_id")),
        # A sheet written while a branch was an edge names a mark on one by
        # edge_id; that branch is now the item carrying the same uuid.
        "node_id": _uuid_or_none(raw.get("node_id")) or _uuid_or_none(raw.get("edge_id")),
        "done": bool(parse_from_sheet(raw.get("done"), bool)),
        "note": parse_from_sheet(raw.get("note"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


# Option categories that were renamed, for a sheet backed up before it.
_RETIRED_OPTION_CATEGORIES = {"Weapon & Gear Type": "Weapon Type"}


def parse_system_option_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the System Options sheet into typed data ready for the Database.

    OPERATIONAL HAZARD: the live spreadsheet's System Options tab still carries
    the OLD headers (id | category | option_value) until a Backup is run
    against the reshaped table. pull.py filters parsed keys by whatever the
    sheet header actually carried, so pulling a stale tab silently imports
    rows keyed only by "category" (no system_id/value/sort_order/remark).
    Always run a Backup of this tab before a Pull.
    """
    category = parse_from_sheet(raw.get("category"), str)
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), str),
        "category": _RETIRED_OPTION_CATEGORIES.get(category, category),
        "value": parse_from_sheet(raw.get("value"), str),
        "sort_order": parse_from_sheet(raw.get("sort_order"), int),
        "remark": parse_from_sheet(raw.get("remark"), str),
    }


def _anilist_link_from_sheet(raw: dict) -> dict:
    """
    A studio's, person's or character's anilist_link, only when the sheet has
    the column: a backup from before it existed leaves the local value as it
    is rather than clearing it, as _firsts_from_sheet does.
    """
    if "anilist_link" not in raw:
        return {}
    return {"anilist_link": parse_from_sheet(raw.get("anilist_link"), str)}


def _igdb_company_from_sheet(raw: dict) -> dict:
    """
    A studio's or publisher's igdb_id and igdb_link, only when the sheet has
    the columns: a backup from before they existed leaves the local values as
    they are rather than clearing them, as _anilist_link_from_sheet does.
    """
    out = {}
    if "igdb_id" in raw:
        out["igdb_id"] = parse_from_sheet(raw.get("igdb_id"), int)
    if "igdb_link" in raw:
        out["igdb_link"] = parse_from_sheet(raw.get("igdb_link"), str)
    return out


def parse_person_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Person sheet into typed data ready for
    the Database.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "name_en": parse_from_sheet(raw.get("name_en"), str),
        "name_cn": parse_from_sheet(raw.get("name_cn"), str),
        "name_jp": parse_from_sheet(raw.get("name_jp"), str),
        "name_alt": parse_from_sheet(raw.get("name_alt"), str),
        "display_name_field": parse_from_sheet(raw.get("display_name_field"), str),
        # Folded onto the vocabularies, so a backup from before they existed
        # cannot bring "Male" or "a+" back - see app/utils/entity_vocab.py.
        # A person's vocabulary is 男 / 女 only; a character-only value is NULL.
        "gender": normalize_person_gender(parse_from_sheet(raw.get("gender"), str)),
        # Not a column any more: a backup taken before revision u1r2atings3
        # carries it, and Pull files it under the installation owner
        # (legacy_personal.LEGACY_PERSONAL_COLUMNS).
        "my_rating": normalize_my_rating(parse_from_sheet(raw.get("my_rating"), str)),
        "photo_file": parse_from_sheet(raw.get("photo_file"), str),
        "photo_focus": _focus_from_sheet(raw.get("photo_focus")),
        "photo_fallback_entry_id": _uuid_or_none(raw.get("photo_fallback_entry_id")),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "mal_id": parse_from_sheet(raw.get("mal_id"), int),
        "mal_link": parse_from_sheet(raw.get("mal_link"), str),
        **_anilist_link_from_sheet(raw),
        "imdb_id": parse_from_sheet(raw.get("imdb_id"), str),
        "imdb_link": parse_from_sheet(raw.get("imdb_link"), str),
        "twitter_link": parse_from_sheet(raw.get("twitter_link"), str),
        "ig_link": parse_from_sheet(raw.get("ig_link"), str),
        "pixiv_link": parse_from_sheet(raw.get("pixiv_link"), str),
        "type_slots": _safe_json(raw.get("type_slots")),
        # Folded onto the three ratings; a blank cell (a sheet with no such
        # column) is `normal`, an unknown one `unrestricted` - see
        # app/utils/content_rating.py.
        "content_rating": normalize_content_rating(raw.get("content_rating")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


# The three free-text "where they first turn up" columns a character and an
# identity both carry (app/models/character.py).
CHARACTER_FIRST_COLUMNS = ("first_mention", "first_appearance", "first_encounter")


def _firsts_from_sheet(raw: dict) -> dict:
    """
    A character's or identity's firsts, each only when the sheet has its
    column: a backup from before they existed leaves the local values as they
    are rather than clearing them, as _alone_reviewed_from_sheet does.
    """
    return {
        c: parse_from_sheet(raw.get(c), str) for c in CHARACTER_FIRST_COLUMNS if c in raw
    }


def parse_character_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Character sheet into typed data ready for
    the Database.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "name_en": parse_from_sheet(raw.get("name_en"), str),
        "name_cn": parse_from_sheet(raw.get("name_cn"), str),
        "name_jp": parse_from_sheet(raw.get("name_jp"), str),
        "name_alt": parse_from_sheet(raw.get("name_alt"), str),
        "display_name_field": parse_from_sheet(raw.get("display_name_field"), str),
        # Folded onto the vocabularies, so a backup from before they existed
        # cannot bring "Male" or "a+" back - see app/utils/entity_vocab.py.
        "gender": normalize_gender(parse_from_sheet(raw.get("gender"), str)),
        # Not a column any more: a backup taken before revision u1r2atings3
        # carries it, and Pull files it under the installation owner
        # (legacy_personal.LEGACY_PERSONAL_COLUMNS).
        "my_rating": normalize_my_rating(parse_from_sheet(raw.get("my_rating"), str)),
        "photo_file": parse_from_sheet(raw.get("photo_file"), str),
        "photo_focus": _focus_from_sheet(raw.get("photo_focus")),
        "photo_fallback_entry_id": _uuid_or_none(raw.get("photo_fallback_entry_id")),
        # Kept when it is one of CHARACTER_ROLES, blank otherwise.
        "role": normalize_character_role(parse_from_sheet(raw.get("role"), str)),
        "remark": parse_from_sheet(raw.get("remark"), str),
        **_firsts_from_sheet(raw),
        "mal_id": parse_from_sheet(raw.get("mal_id"), int),
        "mal_link": parse_from_sheet(raw.get("mal_link"), str),
        **_anilist_link_from_sheet(raw),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_character_identity_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Character Identity sheet into typed data
    ready for the Database. The Character tab restores first, so character_id
    round-trips as a plain UUID.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "character_id": _uuid_or_none(raw.get("character_id")),
        "name_en": parse_from_sheet(raw.get("name_en"), str),
        "name_cn": parse_from_sheet(raw.get("name_cn"), str),
        "name_jp": parse_from_sheet(raw.get("name_jp"), str),
        "name_alt": parse_from_sheet(raw.get("name_alt"), str),
        "display_name_field": parse_from_sheet(raw.get("display_name_field"), str),
        "gender": normalize_gender(parse_from_sheet(raw.get("gender"), str)),
        "remark": parse_from_sheet(raw.get("remark"), str),
        **_firsts_from_sheet(raw),
        "photo_file": parse_from_sheet(raw.get("photo_file"), str),
        "photo_focus": _focus_from_sheet(raw.get("photo_focus")),
        "position": parse_from_sheet(raw.get("position"), int) or 0,
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_character_casting_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Character Casting sheet into typed data
    ready for the Database. The Character and every media tab restore before
    this one (see SHEET_TABS), so character_id and entry_id both round-trip as
    plain UUIDs with no name-resolution step. The seiyuu are the Character
    Casting Voice tab's.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "character_id": _uuid_or_none(raw.get("character_id")),
        # Blank on a sheet from before identities existed: the main identity.
        "identity_id": _uuid_or_none(raw.get("identity_id")),
        "media_type": parse_from_sheet(raw.get("media_type"), str),
        "entry_id": _uuid_or_none(raw.get("entry_id")),
        "role": parse_from_sheet(raw.get("role"), str),
        "position": parse_from_sheet(raw.get("position"), int),
        "photo_file": parse_from_sheet(raw.get("photo_file"), str),
        "photo_focus": _focus_from_sheet(raw.get("photo_focus")),
        # Blank, or a sheet from before the column existed: no credited name.
        "credited_name": parse_from_sheet(raw.get("credited_name"), str),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
    }


def parse_character_casting_voice_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Character Casting Voice sheet into typed
    data ready for the Database. Character Casting and Person restore before
    this one, so casting_id and person_id round-trip as plain UUIDs.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "casting_id": _uuid_or_none(raw.get("casting_id")),
        "media_type": parse_from_sheet(raw.get("media_type"), str),
        "entry_id": _uuid_or_none(raw.get("entry_id")),
        "person_id": _uuid_or_none(raw.get("person_id")),
        "position": parse_from_sheet(raw.get("position"), int),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
    }


def parse_person_role_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Person Role sheet into typed data ready
    for the Database. The Person tab restores before this one (see
    tabs_in_order in pull.py), so person_id round-trips as a plain UUID with
    no name-resolution step - the same treatment other strict FK columns get.
    """
    return {
        "id": parse_from_sheet(raw.get("id"), int),
        "person_id": _uuid_or_none(raw.get("person_id")),
        "role": parse_from_sheet(raw.get("role"), str),
        "scope": parse_from_sheet(raw.get("scope"), str),
    }


def parse_studio_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Studio sheet into typed data ready for
    the Database.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "name_en": parse_from_sheet(raw.get("name_en"), str),
        "name_cn": parse_from_sheet(raw.get("name_cn"), str),
        "name_jp": parse_from_sheet(raw.get("name_jp"), str),
        "name_alt": parse_from_sheet(raw.get("name_alt"), str),
        "display_name_field": parse_from_sheet(raw.get("display_name_field"), str),
        # Not a column any more: a backup taken before revision u1r2atings3
        # carries it, and Pull files it under the installation owner
        # (legacy_personal.LEGACY_PERSONAL_COLUMNS).
        "my_rating": parse_from_sheet(raw.get("my_rating"), str),
        "logo_file": parse_from_sheet(raw.get("logo_file"), str),
        "logo_focus": _focus_from_sheet(raw.get("logo_focus")),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "founded_date": parse_from_sheet(raw.get("founded_date"), str),
        "defunct_date": parse_from_sheet(raw.get("defunct_date"), str),
        # A JSON list from Backup; a backup taken before a studio could hold
        # several carries one value under the old header, `country`.
        "countries": clean_countries(raw.get("countries", raw.get("country"))),
        "website_url": parse_from_sheet(raw.get("website_url"), str),
        "mal_id": parse_from_sheet(raw.get("mal_id"), int),
        "mal_link": parse_from_sheet(raw.get("mal_link"), str),
        **_anilist_link_from_sheet(raw),
        **_igdb_company_from_sheet(raw),
        "type_slots": _safe_json(raw.get("type_slots")),
        # Folded onto the three ratings; a blank cell (a sheet with no such
        # column) is `normal`, an unknown one `unrestricted` - see
        # app/utils/content_rating.py.
        "content_rating": normalize_content_rating(raw.get("content_rating")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_publisher_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Publisher sheet into typed data ready for
    the Database.

    Mirrors parse_studio_from_sheet minus mal_id/mal_link: the publisher table
    carries no MAL columns, because MAL has no record of a games publisher or
    a Taiwanese distributor. Its IGDB columns are the studio's.
    """
    parsed = {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "name_en": parse_from_sheet(raw.get("name_en"), str),
        "name_cn": parse_from_sheet(raw.get("name_cn"), str),
        "name_jp": parse_from_sheet(raw.get("name_jp"), str),
        "name_alt": parse_from_sheet(raw.get("name_alt"), str),
        "display_name_field": parse_from_sheet(raw.get("display_name_field"), str),
        # Not a column any more: a backup taken before revision u1r2atings3
        # carries it, and Pull files it under the installation owner
        # (legacy_personal.LEGACY_PERSONAL_COLUMNS).
        "my_rating": parse_from_sheet(raw.get("my_rating"), str),
        "logo_file": parse_from_sheet(raw.get("logo_file"), str),
        "logo_focus": _focus_from_sheet(raw.get("logo_focus")),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "founded_date": parse_from_sheet(raw.get("founded_date"), str),
        "defunct_date": parse_from_sheet(raw.get("defunct_date"), str),
        "country": parse_from_sheet(raw.get("country"), str),
        "website_url": parse_from_sheet(raw.get("website_url"), str),
        **_igdb_company_from_sheet(raw),
        # Folded onto the three ratings; a blank cell (a sheet with no such
        # column) is `normal`, an unknown one `unrestricted` - see
        # app/utils/content_rating.py.
        "content_rating": normalize_content_rating(raw.get("content_rating")),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }
    parsed.update(_public_id_from_sheet(raw))
    return parsed


def parse_publisher_scope_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Publisher Scope sheet into typed data
    ready for the Database. Shaped exactly like parse_person_role_from_sheet
    minus `role`: a publisher holds exactly one role, so publisher_scope has
    no role column. The Publisher tab restores before this one (see
    SHEET_TABS), so publisher_id round-trips as a plain UUID here - Pull
    remaps it to the local publisher when the two databases minted different
    uuids (DERIVED_IDENTITY_PARENTS in pull.py).
    """
    return {
        "id": parse_from_sheet(raw.get("id"), int),
        "publisher_id": _uuid_or_none(raw.get("publisher_id")),
        "scope": parse_from_sheet(raw.get("scope"), str),
    }


def parse_system_option_scope_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the System Option Scope sheet into typed
    data ready for the Database. The System Options tab restores before this
    one, so option_id round-trips as a plain UUID with no name-resolution
    step - the same treatment other strict FK columns get.
    """
    return {
        "id": parse_from_sheet(raw.get("id"), int),
        "option_id": _uuid_or_none(raw.get("option_id")),
        "scope": parse_from_sheet(raw.get("scope"), str),
    }


def parse_system_option_usage_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the System Option Usage sheet into typed
    data ready for the Database. The System Options tab restores first, so
    option_id round-trips as a plain UUID with no name-resolution step - the
    same treatment other strict FK columns get.
    """
    return {
        "id": parse_from_sheet(raw.get("id"), int),
        "option_id": _uuid_or_none(raw.get("option_id")),
        "usage": parse_from_sheet(raw.get("usage"), str),
    }


def parse_system_option_alias_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the System Option Alias sheet into typed data
    ready for the Database. The System Options tab restores before this one, so
    option_id round-trips as a plain UUID with no name-resolution step - the
    same treatment its two sibling tabs get. A blank option_id is a block.
    The media_types cell is read by pull.py from the raw row, since it backs
    a table of its own rather than a column.
    """
    return {
        "id": parse_from_sheet(raw.get("id"), int),
        "option_id": _uuid_or_none(raw.get("option_id")),
        "source": parse_from_sheet(raw.get("source"), str),
        "value": parse_from_sheet(raw.get("value"), str),
    }


def parse_source_value_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Source Value sheet into typed data ready
    for the Database. media_id is an entry id, the same in every database;
    `id` is minted per database and is dropped by pull.py, which matches the
    row by (media_id, source, kind, value ignoring case) instead.
    """
    return {
        "id": parse_from_sheet(raw.get("id"), int),
        "media_id": _uuid_or_none(raw.get("media_id")),
        "media_type": parse_from_sheet(raw.get("media_type"), str),
        "source": parse_from_sheet(raw.get("source"), str),
        "kind": parse_from_sheet(raw.get("kind"), str),
        "value": parse_from_sheet(raw.get("value"), str),
        "first_seen_at": parse_from_sheet(raw.get("first_seen_at"), datetime),
        "last_seen_at": parse_from_sheet(raw.get("last_seen_at"), datetime),
    }


def _media_id_or_none(raw: dict):
    """
    The media row a link table's sheet row points at.

    Reads `media_id`, falling back to `entry_id` for a sheet written before
    the link tables moved onto the media supertable. The fallback is exact,
    not a guess: media.system_id IS the old entry_id - the Phase A backfill
    reused each detail row's existing UUID - so an older sheet restores with
    no loss. Kept so a Backup taken before the move can still be pulled.
    """
    return _uuid_or_none(raw.get("media_id") or raw.get("entry_id"))


def parse_media_source_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Media Source sheet into typed data ready
    for the Database.

    option_id is deliberately absent. system_option mints a different uuid in
    every database, so the sheet carries the option's category and value
    instead and pull.py resolves them - the same treatment credits and tags
    get. media_id needs no such step: entry ids are identical everywhere.

    option_category/option_value themselves are also absent here: they are
    not Model columns, so parse_row_to_dict's raw dict (still available to
    pull.py at that point) is where pull.py reads them from directly, the
    same way it reads the header-named credit/tag columns before popping
    them - see pull.py's handling of tab_name == "Media Source".
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "media_id": _media_id_or_none(raw),
        # Preserved as written, not coerced: a kind or bucket added in a newer
        # version must survive a round trip through an older one.
        "kind": parse_from_sheet(raw.get("kind"), str),
        "bucket": parse_from_sheet(raw.get("bucket"), str),
        "name": parse_from_sheet(raw.get("name"), str),
        "available": parse_from_sheet(raw.get("available"), bool),
        "url": parse_from_sheet(raw.get("url"), str),
        "position": parse_from_sheet(raw.get("position"), int),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
    }


def parse_user_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Users sheet into typed data ready for the
    Database.

    Neither `hashed_password` nor `role_id` is emitted, because neither is in
    the sheet: the password is credential material that deliberately does not
    travel (pull.py stamps UNUSABLE_PASSWORD_HASH on a fresh account instead),
    and role_id is minted per database - the role NAME travels as an extra
    column and pull.py resolves it locally.

    `username` is the identity, not `id`: the admin account is minted by
    app/main.py's lifespan on every machine, so the same person holds a
    different uuid on each - see pull.py's DERIVED_IDENTITY_KEYS.

    is_installation_owner is coerced rather than left None: the column is
    NOT NULL, and a blank cell means false, not "unknown". A sheet written
    before the column existed has no header for it at all, which is the same
    case and the same answer. A sheet written while users.list_is_public
    existed still carries that header; it is not read (pull.py's
    RETIRED_HEADERS keeps it out of the run's unresolved references).

    `status` travels for `active` and `disabled`, so a Pull does not
    re-activate an account disabled on the other machine. Any other value -
    and a sheet written before the column existed - emits no `status` at all:
    an existing account keeps its own, and a new one starts at the column
    default, `active`. `pending` belongs to the approval flow on the machine
    the registration arrived on and does not travel. `session_version` is
    never read: it is this machine's revocation counter.

    THIS IS AN EXPLICIT PROJECTION, NOT A COLUMN SWEEP. A column added to the
    User model does not travel until it is named here, and the failure is
    silent on the machine doing the Backup - it shows up as the OTHER machine
    disagreeing after a Pull. `is_installation_owner` in particular must
    travel, or the two databases disagree about whose collection this is and
    each files restored rows under a different account.
    """
    is_owner = parse_from_sheet(raw.get("is_installation_owner"), bool)
    parsed = {
        "id": parse_from_sheet(raw.get("id"), UUID),
        "username": parse_from_sheet(raw.get("username"), str),
        "is_installation_owner": bool(is_owner),
        # NULL is no limit, so a blank cell is NULL, not 0. A sheet with no
        # header for it leaves the local value alone (pull drops the key).
        "open_request_limit": parse_from_sheet(raw.get("open_request_limit"), int),
        # Mode keys, not ids, so they mean the same thing on both machines.
        # Blank is NULL, which as a pair is "no mode". A sheet with neither
        # header leaves the local pair alone on an update, and an insert gets
        # the columns' `normal` default.
        "mode_ceiling": parse_from_sheet(raw.get("mode_ceiling"), str),
        "mode_default": parse_from_sheet(raw.get("mode_default"), str),
        # The feature switches: NOT NULL, so a blank cell is false, like
        # is_installation_owner. A sheet with no header for one leaves the
        # local value alone (pull drops the key), and an insert gets false.
        **{
            column: bool(parse_from_sheet(raw.get(column), bool))
            for column in USER_FEATURE_COLUMNS
        },
    }
    status = parse_from_sheet(raw.get("status"), str)
    if status in ("active", "disabled"):
        parsed["status"] = status
    return parsed


def parse_content_label_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Content Label sheet into typed data ready
    for the Database.

    `key` is the identity, not `system_id`: each database mints its own label
    uuids, so the uuid is translated by key - see pull.py's
    DERIVED_IDENTITY_KEYS. A row holds only its id and key; any other column
    an older sheet carries (name, description, order) is ignored, because the
    code defines those.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "key": parse_from_sheet(raw.get("key"), str),
    }


def parse_media_content_label_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Media Content Label sheet into typed data
    ready for the Database.

    label_id round-trips as a plain UUID: the Content Label tab restores first
    and pull.py translates the other database's label uuid into the local one
    before this row is stored. media_id needs no such step - entry ids are
    identical everywhere.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "media_id": _media_id_or_none(raw),
        "label_id": _uuid_or_none(raw.get("label_id")),
        "position": parse_from_sheet(raw.get("position"), int),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
    }


def parse_franchise_content_label_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Franchise Content Label sheet into typed
    data ready for the Database.

    Same shape as parse_media_content_label_from_sheet: label_id round-trips
    as a plain UUID because the Content Label tab restores first and pull.py
    translates the other database's label uuid into the local one before this
    row is stored. franchise_id needs no such step - franchise ids are
    identical in every database.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "franchise_id": _uuid_or_none(raw.get("franchise_id")),
        "label_id": _uuid_or_none(raw.get("label_id")),
        "position": parse_from_sheet(raw.get("position"), int),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
    }


def parse_collection_content_label_from_sheet(raw: dict) -> dict:
    """The Collection Content Label row; the same shape as
    parse_franchise_content_label_from_sheet, one tier up."""
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "collection_id": _uuid_or_none(raw.get("collection_id")),
        "label_id": _uuid_or_none(raw.get("label_id")),
        "position": parse_from_sheet(raw.get("position"), int),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
    }


def parse_series_content_label_from_sheet(raw: dict) -> dict:
    """The Series Content Label row; the same shape as
    parse_franchise_content_label_from_sheet, one tier down."""
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "series_id": _uuid_or_none(raw.get("series_id")),
        "label_id": _uuid_or_none(raw.get("label_id")),
        "position": parse_from_sheet(raw.get("position"), int),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
    }


def parse_system_config_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the System Configs sheet into typed data ready for the Database.
    """
    return {
        "id": parse_from_sheet(raw.get("id"), int),
        "config_key": parse_from_sheet(raw.get("config_key"), str),
        "config_value": parse_from_sheet(raw.get("config_value"), str),
    }


def parse_seasonal_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Seasonal sheet into typed data ready for the Database.
    """
    return {
        "seasonal": parse_from_sheet(raw.get("seasonal"), str),
        "my_rating": parse_from_sheet(raw.get("my_rating"), str),
        "entry_planned": parse_from_sheet(raw.get("entry_planned"), int),
        "entry_completed": parse_from_sheet(raw.get("entry_completed"), int),
        "entry_watching": parse_from_sheet(raw.get("entry_watching"), int),
        "entry_dropped": parse_from_sheet(raw.get("entry_dropped"), int),
    }


def parse_quote_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Quote sheet into typed data ready for the
    Database.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        # media_id is a real FK now, but there is no name-resolution step for
        # it in Pull, so an unparseable cell becomes None and the quote shows
        # up on the page as unlinked - the same state SET NULL leaves a quote
        # in when its entry is deleted.
        "media_id": _media_id_or_none(raw),
        # NOT NULL in the database; Pull falls back to the admin when the cell
        # is blank or names no known user.
        "author_id": _uuid_or_none(raw.get("author_id")),
        "text": parse_from_sheet(raw.get("text"), str),
        "translation": parse_from_sheet(raw.get("translation"), str),
        "language": parse_from_sheet(raw.get("language"), str),
        "speaker": parse_from_sheet(raw.get("speaker"), str),
        "original_source": parse_from_sheet(raw.get("original_source"), str),
        "episode": parse_from_sheet(raw.get("episode"), str),
        "link": parse_from_sheet(raw.get("link"), str),
        "image_file": parse_from_sheet(raw.get("image_file"), str),
        "tags": _safe_json(raw.get("tags")),
        "is_general": parse_from_sheet(raw.get("is_general"), bool),
        # Not a column any more: a backup taken before revision f1a2vourites3
        # carries it, and Pull files it under the installation owner
        # (legacy_personal.LEGACY_PERSONAL_COLUMNS).
        "is_favorite": parse_from_sheet(raw.get("is_favorite"), bool),
        "needs_review": parse_from_sheet(raw.get("needs_review"), bool),
        "sort_index": parse_from_sheet(raw.get("sort_index"), float),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_meme_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Meme sheet into typed data ready for the
    Database.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        # The four owner columns replaced the (owner_type, owner_id) pair, as
        # on Note. A sheet backed up before that change still carries the pair,
        # so it is read as a fallback and resolved by pull.py.
        "media_id": _uuid_or_none(raw.get("media_id")),
        "collection_id": _uuid_or_none(raw.get("collection_id")),
        "franchise_id": _uuid_or_none(raw.get("franchise_id")),
        "series_id": _uuid_or_none(raw.get("series_id")),
        # The entity owners. A person's, studio's or publisher's uuid is
        # minted per database and is translated through its own tab by pull.py
        # (DERIVED_IDENTITY_PARENTS); a character's and an identity's travel.
        "studio_id": _uuid_or_none(raw.get("studio_id")),
        "publisher_id": _uuid_or_none(raw.get("publisher_id")),
        "person_id": _uuid_or_none(raw.get("person_id")),
        "character_id": _uuid_or_none(raw.get("character_id")),
        "identity_id": _uuid_or_none(raw.get("identity_id")),
        "_legacy_owner_type": parse_from_sheet(raw.get("owner_type"), str),
        "_legacy_owner_id": _uuid_or_none(raw.get("owner_id")),
        # NOT NULL in the database; Pull falls back to the admin when the cell
        # is blank or names no known user.
        "author_id": _uuid_or_none(raw.get("author_id")),
        "text": parse_from_sheet(raw.get("text"), str),
        "image_file": parse_from_sheet(raw.get("image_file"), str),
        # A real foreign key with a UNIQUE constraint, so a junk cell must not
        # reach the database - coerce anything unparseable to None.
        "quote_id": _uuid_or_none(raw.get("quote_id")),
        "episode": parse_from_sheet(raw.get("episode"), str),
        "link": parse_from_sheet(raw.get("link"), str),
        # Not a column any more; an old backup's, filed as on Quote.
        "is_favorite": parse_from_sheet(raw.get("is_favorite"), bool),
        "sort_index": parse_from_sheet(raw.get("sort_index"), float),
        "remark": parse_from_sheet(raw.get("remark"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_needs_work_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Needs Work sheet into typed data ready
    for the Database. The four owner columns are strict, like every plain
    pointer: a junk cell becomes None, and the one-owner CHECK refuses the
    row rather than a foreign key receiving garbage.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        "media_id": _uuid_or_none(raw.get("media_id")),
        "collection_id": _uuid_or_none(raw.get("collection_id")),
        "franchise_id": _uuid_or_none(raw.get("franchise_id")),
        "series_id": _uuid_or_none(raw.get("series_id")),
        "note": parse_from_sheet(raw.get("note"), str),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def parse_resource_node_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Resources sheet into typed data ready for
    the Database.
    """
    return {
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        # The self-referential tree link. Strict, like every plain pointer: a
        # junk cell becomes None (top level) rather than reaching the FK.
        "parent_id": _uuid_or_none(raw.get("parent_id")),
        "kind": parse_from_sheet(raw.get("kind"), str),
        "title": parse_from_sheet(raw.get("title"), str),
        "content": parse_from_sheet(raw.get("content"), str),
        "sort_index": parse_from_sheet(raw.get("sort_index"), float),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    }


def _note_section(raw: dict):
    """The registry entry the Note tab's row belongs to, or None."""
    return section_by_key(parse_from_sheet(raw.get("section"), str) or "")


def _note_links(raw: dict):
    """
    The Note tab's `links` cell as titled pairs. A sheet backed up before
    every note link became a pair carries URL strings, and each reads as a
    pair with no title - what the local rows became.
    """
    links = json.loads(raw["links"]) if raw.get("links") else None
    return as_link_pairs(links)


# The reshaping revision n1l2inkpairs3 gave the local rows, applied to a row
# of a sheet backed up before it - otherwise Pull would restore values into
# columns their sections no longer draw, and the row would 422 on its next
# edit. Each step is a no-op on a row already in the new shape, so a newer
# sheet passes through untouched.
_NOTE_SECTIONS_WITHOUT_LINKS = ("controls", "classes", "geography", "episode_comments")
_NOTE_PLOT_SECTIONS = ("main_plot", "side_plot")
_NOTE_TEXT_SEPARATOR = " — "


def _blank_to_none(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def _link_line(link: dict) -> str:
    url = (link.get("url") or "").strip()
    title = (link.get("text") or "").strip()
    return f"{title}: {url}" if url and title else url or title


# A build's lists before they took one shape: {old list: (list, {old key: key,
# or None to drop it})}, as revision b1l2oadout3 converted the local rows.
_OLD_BUILD_LISTS = {
    "armor": ("armor", {"body_part": "type", "special": "remark"}),
    "weapons": ("weapons", {"range_type": None, "special": "remark"}),
    "items": ("consumables", {"amount": None}),
}


def _build_fields(fields: dict) -> dict:
    out = {}
    for key, value in fields.items():
        target, keys = _OLD_BUILD_LISTS.get(key, (key, None))
        if keys is None or not isinstance(value, list):
            out[target] = value
            continue
        rows = [
            {keys.get(k, k): v for k, v in item.items() if keys.get(k, k)}
            for item in value
        ]
        rows = [item for item in rows if any(item.values())]
        if rows:
            out[target] = rows
    return out


def _reshape_pulled_note(row: dict) -> dict:
    section = row.get("section")
    links = row.get("links")
    if section in _NOTE_SECTIONS_WITHOUT_LINKS and links:
        lines = [line for line in map(_link_line, links) if line]
        body = _blank_to_none(row.get("content"))
        row["content"] = "\n".join(([body] if body else []) + lines) or None
        row["links"] = None
    elif section in _NOTE_PLOT_SECTIONS and _blank_to_none(row.get("content")):
        description = _blank_to_none(row["content"])
        chapter = _blank_to_none(row.get("locator"))
        if links and not _blank_to_none(links[0].get("text")):
            row["links"] = [{**links[0], "text": chapter}, *links[1:]]
            row["locator"] = description
        else:
            row["locator"] = (
                f"{chapter}{_NOTE_TEXT_SEPARATOR}{description}" if chapter else description
            )
        row["content"] = None
    elif section == "character_arcs":
        text = _NOTE_TEXT_SEPARATOR.join(
            part
            for part in map(
                _blank_to_none, (row.get("title"), row.get("locator"), row.get("content"))
            )
            if part
        )
        if text:
            row["title"] = row["locator"] = row["content"] = None
        if text and links:
            existing = _blank_to_none(links[0].get("text"))
            title = f"{existing}{_NOTE_TEXT_SEPARATOR}{text}" if existing else text
            row["links"] = [{**links[0], "text": title}, *links[1:]]
        elif text:
            # Text with no link has nowhere to live in a row of titled links.
            row["section"] = "story_other"
            row["content"] = "【角色劇情】 " + text
    elif section == "h_comic_highlights" and _blank_to_none(row.get("kind")):
        # A sheet backed up while the Label was free text in `kind`: the text
        # becomes the row's one label tag, as the revision that made Label a
        # tag field moved the local rows. Pull stores the value as it arrives;
        # the category gains it on the row's next save.
        fields = dict(row.get("fields") or {})
        labels = list(fields.get("label") or [])
        label = row["kind"].strip()
        if label not in labels:
            labels.append(label)
        fields["label"] = labels
        row["fields"] = fields
        row["kind"] = None
    elif section == "builds_and_styles" and row.get("fields"):
        row["fields"] = _build_fields(row["fields"]) or None
    elif section == "trivia" and _blank_to_none(row.get("locator")):
        if not _blank_to_none(row.get("title")):
            row["title"] = row["locator"]
            row["locator"] = None
    return row


def _note_fields(raw: dict):
    """
    The Note tab's `fields` cell. Only a structured section reads the blob, and
    every other shape refuses one on its next edit, so a row whose section is
    no longer structured (彩蛋) arrives without it.
    """
    fields = json.loads(raw["fields"]) if raw.get("fields") else None
    section = _note_section(raw)
    if section is not None and section.shape != SHAPE_STRUCTURED:
        return None
    return fields


# Sections that left the registry or were renamed, and where their rows went.
# A sheet backed up before the move still names the old key, and Pull files
# each row where the migration filed the local ones.
_RETIRED_NOTE_SECTIONS = {
    # The gated types' one list of reviews became their 大眾評價.
    "reviews_and_comments": "public_reviews",
    # 備註列表 Remark List was renamed 個人筆記 Personal Notes.
    "remark_list": "personal_notes",
    # 武器&裝備 Weapons & Gear was split; its rows went to 武器 Weapons but for
    # the worn types below.
    "weapons_and_gear": "weapons",
}
_RETIRED_GEAR_KINDS = ("服裝", "面具", "鞋子", "手套", "頭飾", "護臂")


def _pulled_note_personal(raw: dict) -> bool:
    """The row's kind, as parse_note_from_sheet's comment explains."""
    section = section_by_key(_pulled_note_section(raw.get("section")) or "")
    if section is not None and section.kind_choice:
        return parse_from_sheet(raw.get("public"), bool) is not True
    return parse_from_sheet(raw.get("personal"), bool) is True


def note_public_cell(row: Any, db: Any) -> Optional[bool]:
    """
    The Note tab's `public` column: TRUE on a public row of a section whose
    writer picks the kind, blank on every other row. Pull reads those
    sections' kind from here (_pulled_note_personal).
    """
    section = section_by_key(row.section or "")
    if section is not None and section.kind_choice and not row.personal:
        return True
    return None


def _pulled_note_section(value, kind=None) -> str | None:
    section = parse_from_sheet(value, str)
    if section == "weapons_and_gear" and str(kind or "").strip() in _RETIRED_GEAR_KINDS:
        return "equipment"
    return _RETIRED_NOTE_SECTIONS.get(section, section)


def parse_note_from_sheet(raw: dict) -> dict:
    """
    Parses a raw dictionary from the Note sheet into typed data ready for the
    Database.
    """
    return _reshape_pulled_note({
        "system_id": parse_from_sheet(raw.get("system_id"), UUID),
        # The four owner columns replaced the (owner_type, owner_id) pair. A
        # sheet backed up before that change still carries the pair, so it is
        # read as a fallback and resolved by pull.py against media and the
        # three tier tables - otherwise every note in an old sheet loses its
        # owner on the round trip.
        "media_id": _uuid_or_none(raw.get("media_id")),
        "collection_id": _uuid_or_none(raw.get("collection_id")),
        "franchise_id": _uuid_or_none(raw.get("franchise_id")),
        "series_id": _uuid_or_none(raw.get("series_id")),
        # The entity owners. A person's, studio's or publisher's uuid is
        # minted per database and is translated through its own tab by pull.py
        # (DERIVED_IDENTITY_PARENTS); a character's and an identity's travel.
        "studio_id": _uuid_or_none(raw.get("studio_id")),
        "publisher_id": _uuid_or_none(raw.get("publisher_id")),
        "person_id": _uuid_or_none(raw.get("person_id")),
        "character_id": _uuid_or_none(raw.get("character_id")),
        "identity_id": _uuid_or_none(raw.get("identity_id")),
        "_legacy_owner_type": parse_from_sheet(raw.get("owner_type"), str),
        "_legacy_owner_id": _uuid_or_none(raw.get("owner_id")),
        # A real foreign key that is NOT NULL, so an unparseable or absent cell
        # cannot become None. Pull resolves it in a second pass against the
        # Users tab; `None` here means "fall back to the admin", which
        # app/services/pipelines/pull.py applies.
        "author_id": _uuid_or_none(raw.get("author_id")),
        "section": _pulled_note_section(raw.get("section"), raw.get("kind")),
        # A personal row of a mixed section. NOT NULL, so a blank cell reads
        # as catalogue; a sheet backed up before the column existed has no
        # header, so Pull leaves the key out and the column's default - also
        # catalogue - applies, which is all such a sheet can hold.
        #
        # A section whose writer picks the kind (`kind_choice`) reads it from
        # `public` instead: public only when that cell says so. Those sections
        # were personal-scope before, and an older sheet carries their rows
        # with `personal` FALSE and no `public` column, so reading `personal`
        # would publish every one of them.
        "personal": _pulled_note_personal(raw),
        # The tree link for the hierarchical sections. A plain UUID column, so
        # it needs no JSON handling - but it does need to be here, or Pull
        # flattens every nested Story List entry to a root.
        "parent_id": _uuid_or_none(raw.get("parent_id")),
        # `episode` is the column's pre-rename header. Sheets backed up before
        # the rename must still Pull, or every anchor in them is lost, so the
        # old name is accepted where the current one is absent.
        "locator": parse_from_sheet(
            raw.get("locator") if raw.get("locator") else raw.get("episode"), str
        ),
        "kind": parse_from_sheet(raw.get("kind"), str),
        "status": parse_from_sheet(raw.get("status"), str),
        "title": parse_from_sheet(raw.get("title"), str),
        "content": parse_from_sheet(raw.get("content"), str),
        # Titled pairs, whichever shape the backup wrote - see _note_links.
        "links": _note_links(raw),
        # The name_entries shape, parsed exactly like `links` beside it. Absent
        # here, Backup would still write the column and Pull would drop it -
        # every guides / builds_and_mods item lost on the round trip.
        "entries": json.loads(raw["entries"]) if raw.get("entries") else None,
        # The structured shape's non-column fields, parsed exactly like the two
        # JSONB columns above it and for the same reason: absent here, Backup
        # writes the column and Pull drops it, losing every variant, alias,
        # stat value and nested build list on the round trip.
        "fields": _note_fields(raw),
        "sort_index": parse_from_sheet(raw.get("sort_index"), float),
        "created_at": parse_from_sheet(raw.get("created_at"), datetime),
        "updated_at": parse_from_sheet(raw.get("updated_at"), datetime),
    })
