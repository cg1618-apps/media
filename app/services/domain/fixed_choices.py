"""
Every fixed-choice field, and the one check a save runs over them.

A fixed-choice field holds a value from a list fixed in code: an airing
status, a region, a game copy's storefront. FIXED_CHOICES says, per media
type and per record, which field reads which list - the list that type's own
form offers, so Watch When Airs is off the list on a movie and serialization
status reads H-Comic's list on an h-comic and Book's on a manga or a book.
The SPA's selects offer the same lists (frontend/src/config/fieldOptions.js
and config/formFields/fieldMeta.js); frontend/src/config/fixedChoices.json is
this registry written out, and a test on each side pins the two together.

The check is "only what the save changes":

* Add checks every field it sends.
* Modify checks a field only when its new value differs from the stored one,
  so a value already stored and left as it is - restored by a Pull, older
  data - never blocks a save. On a multi-choice field each value the save
  adds is checked and each one it keeps is not; on franchise_type each type
  token the same way.

A refusal names the field, the value and the list:
"Airing status 'Airng' is not on its list (Not Yet Aired, Airing, Finished
Airing, Canceled)." The Control Center check "Values not on their list"
(off_list_values.py) lists every stored value no list offers.

Tags (genres, labels, the game tag fields) are not fixed choices: their
values are system options. Suggestion-style categories (Song Type,
Character Group, ...) stay free text.
"""

from dataclasses import dataclass
from typing import Any, Callable, Mapping, Optional

from fastapi import HTTPException

from app.services.domain.order import ITEM_IMPORTANCE
from app.services.domain.user_list import DEFAULT_STATUS, LIST_FIELDS, STATUS_FIELD
from app.utils import constants as c
from app.utils.character_roles import CHARACTER_ROLES

SHAPE_ONE = "one"
SHAPE_MANY = "many"  # a JSON list of values
SHAPE_TOKENS = "tokens"  # a comma-joined string of values


@dataclass(frozen=True)
class FixedList:
    """One field's list: what the refusal calls the field, and its values."""

    label: str
    values: tuple[str, ...]
    shape: str = SHAPE_ONE
    # Never empty: a save may not blank it.
    required: bool = False


class FixedChoiceError(ValueError):
    """A value a save changed to is not on its field's list."""


def _values(enum_cls) -> tuple[str, ...]:
    return tuple(member.value for member in enum_cls)


# --- the lists, named once ---------------------------------------------------

_WATCHING = _values(c.WatchStatus)
AIRING_WATCHING_STATUSES = tuple(
    s for s in _WATCHING if s != c.WatchStatus.WATCH_WHEN_RELEASED.value
)
FILM_WATCHING_STATUSES = tuple(
    s for s in _WATCHING if s != c.WatchStatus.WATCH_WHEN_AIRS.value
)

_MY_RATING = FixedList("My rating", c.MY_RATINGS)
_AIRING_STATUS = FixedList("Airing status", _values(c.AiringStatus))
_IS_MAIN = FixedList("Main / spinoff", c.IS_MAIN)
_GAME_IS_MAIN = FixedList("Main / remake", c.GAME_IS_MAIN)
_FILM_RELEASE_STATUS = FixedList("Release status", c.FILM_RELEASE_STATUSES)
_GAME_RELEASE_STATUS = FixedList("Release status", c.GAME_RELEASE_STATUSES)
_GAME_TYPE = FixedList("Game type", c.GAME_TYPES)
_COMPLETION_LEVEL = FixedList("Completion level", c.COMPLETION_LEVELS)
_USEFULNESS = FixedList("Usefulness", c.H_COMIC_USEFULNESS)
_ORIGINALITY = FixedList("Originality", c.H_COMIC_ORIGINALITY)


def _watching(film: bool = False) -> FixedList:
    return FixedList(
        "Watching status", FILM_WATCHING_STATUSES if film else AIRING_WATCHING_STATUSES
    )


_READING = FixedList("Reading status", _values(c.ReadStatus))
_PLAYING = FixedList("Playing status", _values(c.PlayStatus))


def _flag(label: str) -> FixedList:
    return FixedList(label, c.GAME_COMPLETION_FLAGS)


def _many(label: str, values: tuple[str, ...]) -> FixedList:
    return FixedList(label, values, SHAPE_MANY)


# Per media type, keyed by the payload key the entry routes take - the
# personal keys (status, my rating, my watch day, usefulness) included, which
# live on the acting user's list row (user_list.LIST_FIELDS).
ENTRY_CHOICES: dict[str, dict[str, FixedList]] = {
    "anime": {
        "watching_status": _watching(),
        "my_rating": _MY_RATING,
        "my_watch_day": FixedList("My watch day", c.WEEKDAYS),
        "airing_type": FixedList("Airing type", c.ANIME_AIRING_TYPES),
        "airing_status": _AIRING_STATUS,
        "is_main": _IS_MAIN,
        "original_or_remake": FixedList(
            "Original / remake", c.ANIME_ORIGINAL_OR_REMAKE, required=True
        ),
        "broadcast_day": FixedList("Broadcast day", c.WEEKDAYS),
    },
    "anime-movie": {
        "watching_status": _watching(film=True),
        "my_rating": _MY_RATING,
        "release_status": _FILM_RELEASE_STATUS,
        "release_type": FixedList(
            "Release type", c.ANIME_MOVIE_RELEASE_TYPES, required=True
        ),
    },
    "movie": {
        "watching_status": _watching(film=True),
        "my_rating": _MY_RATING,
        "release_status": _FILM_RELEASE_STATUS,
        "movie_type": FixedList("Movie type", c.MOVIE_TYPES),
        "is_main": _IS_MAIN,
    },
    "tv-show": {
        "watching_status": _watching(),
        "my_rating": _MY_RATING,
        "region": FixedList("Region", c.TV_REGIONS),
        "airing_type": FixedList("Airing type", c.TV_SHOW_AIRING_TYPES),
        "airing_status": _AIRING_STATUS,
        "is_main": _IS_MAIN,
    },
    "cartoon": {
        "watching_status": _watching(),
        "my_rating": _MY_RATING,
        "airing_type": FixedList("Airing type", c.CARTOON_AIRING_TYPES),
        "airing_status": _AIRING_STATUS,
        "is_main": _IS_MAIN,
    },
    "manga": {
        "reading_status": _READING,
        "my_rating": _MY_RATING,
        "region": FixedList("Region", c.MANGA_REGIONS),
        "is_main": _IS_MAIN,
        "serialization_status": FixedList(
            "Serialization status", c.BOOK_SERIALIZATION_STATUSES
        ),
    },
    "book": {
        "reading_status": _READING,
        "my_rating": _MY_RATING,
        "region": FixedList("Region", c.BOOK_REGIONS),
        "type": FixedList("Book type", c.BOOK_TYPES),
        "is_main": _IS_MAIN,
        "serialization_status": FixedList(
            "Serialization status", c.BOOK_SERIALIZATION_STATUSES
        ),
    },
    "comic": {
        "reading_status": _READING,
        "my_rating": _MY_RATING,
        "comic_type": FixedList("Comic type", c.COMIC_TYPES),
        "serialization_status": FixedList(
            "Serialization status", c.MANGA_SERIALIZATION_STATUSES
        ),
    },
    "game": {
        "playing_status": _PLAYING,
        "my_rating": _MY_RATING,
        "game_type": _GAME_TYPE,
        "is_main": _GAME_IS_MAIN,
        "completion_level": _COMPLETION_LEVEL,
        "all_endings": _flag("All endings"),
        "all_achievements": FixedList("All achievements", c.GAME_ACHIEVEMENT_FLAGS),
        "all_collected": _flag("All collected"),
        "release_status": _GAME_RELEASE_STATUS,
    },
    "h-comic": {
        "reading_status": _READING,
        "my_rating": _MY_RATING,
        "usefulness": _USEFULNESS,
        "region": FixedList("Region", c.H_COMIC_REGIONS, required=True),
        "originality": _ORIGINALITY,
        "animation_status": FixedList("Animation status", c.H_COMIC_ANIMATION_STATUSES),
        "serialization_status": FixedList(
            "Serialization status", c.H_COMIC_SERIALIZATION_STATUSES
        ),
    },
    "hentai": {
        "watching_status": _watching(),
        "my_rating": _MY_RATING,
        "usefulness": _USEFULNESS,
        "source_material": FixedList("Source material", c.HENTAI_SOURCE_MATERIALS),
        "originality": _ORIGINALITY,
        "airing_status": _AIRING_STATUS,
    },
    "h-game": {
        "playing_status": _PLAYING,
        "my_rating": _MY_RATING,
        "usefulness": _USEFULNESS,
        "playstyle": FixedList("Playstyle", c.H_GAME_PLAYSTYLES),
        "game_type": _GAME_TYPE,
        "is_main": _GAME_IS_MAIN,
        "release_status": _GAME_RELEASE_STATUS,
        "completion_level": _COMPLETION_LEVEL,
        "all_endings": _flag("All endings"),
        "all_cg": _flag("All CG"),
        "language_availability": FixedList(
            "Language availability", c.H_GAME_LANGUAGE_AVAILABILITY
        ),
        "dialogue_audio": _many("Dialogue audio", c.H_GAME_AUDIO_AVAILABILITY),
        "sound_effect": _many("Sound effect", c.H_GAME_AUDIO_AVAILABILITY),
        "h_presentation": _many("H presentation", c.H_GAME_H_PRESENTATIONS),
        "art_style": _many("Art style", c.H_GAME_ART_STYLES),
        "h_art_style": _many("H art style", c.H_GAME_H_ART_STYLES),
        "platform": _many("Platform", c.H_GAME_PLATFORMS),
    },
}

_CURRENCY = FixedList("Currency", c.PRICE_CURRENCIES)
_IMPORTANCE = FixedList("Importance", ITEM_IMPORTANCE)

# Records that are not media entries, keyed by column name.
RECORD_CHOICES: dict[str, dict[str, FixedList]] = {
    "game-copy": {
        "storefront": FixedList("Storefront", c.GAME_STOREFRONTS),
        "ownership": FixedList("Ownership", c.GAME_OWNERSHIP_KINDS),
        "copy_format": FixedList("Format", c.GAME_COPY_FORMATS),
        "acquisition": FixedList("Acquisition", c.GAME_ACQUISITION_KINDS),
        "price_currency": _CURRENCY,
        "sell_currency": FixedList("Sell currency", c.PRICE_CURRENCIES),
    },
    "book-unit": {
        "unit_kind": FixedList("Unit kind", c.BOOK_UNIT_KINDS),
    },
    "franchise": {
        "franchise_type": FixedList("Franchise type", c.FRANCHISE_TYPES, SHAPE_TOKENS),
    },
    "character": {
        "gender": FixedList("Gender", c.GENDERS),
        "role": FixedList("Role", CHARACTER_ROLES),
    },
    "character-identity": {
        "gender": FixedList("Gender", c.GENDERS),
    },
    "order-item": {"importance": _IMPORTANCE},
    "order-follow": {"importance": _IMPORTANCE},
}


# --- the check ----------------------------------------------------------------


def is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    if isinstance(value, (list, tuple)):
        return not value
    return False


def items_of(fixed: FixedList, value: Any) -> list:
    """The values a stored or sent field holds, in order: one for a single
    choice, each of a list, each comma-joined token. Blank holds none."""
    if is_blank(value):
        return []
    if fixed.shape == SHAPE_TOKENS:
        return [t.strip() for t in str(value).split(",") if t.strip()]
    if fixed.shape == SHAPE_MANY:
        if isinstance(value, (list, tuple)):
            return [v for v in value if not is_blank(v)]
        return [value]
    return [value]


def off_list_items(fixed: FixedList, value: Any) -> list:
    """Each value the field holds that its list does not offer."""
    return [v for v in items_of(fixed, value) if v not in fixed.values]


def off_list_message(fixed: FixedList, value: Any) -> str:
    return (
        f"{fixed.label} '{value}' is not on its list "
        f"({', '.join(fixed.values)})."
    )


def required_message(fixed: FixedList) -> str:
    return f"{fixed.label} is required ({', '.join(fixed.values)})."


def check_changed(
    lists: Mapping[str, FixedList],
    payload: Mapping[str, Any],
    stored: Optional[Callable[[str], Any]] = None,
) -> None:
    """
    FixedChoiceError for the first value a save changes to that is off its
    field's list.

    `payload` is what the save sends; only its keys are looked at. `stored`
    answers the stored value of a key, or is None on Add, where every value
    sent is checked. On Modify a value that equals the stored one is left
    alone; a multi-choice field or franchise_type checks only the values it
    adds.
    """
    for key, value in payload.items():
        fixed = lists.get(key)
        if fixed is None:
            continue
        kept = items_of(fixed, stored(key)) if stored is not None else []
        if fixed.shape == SHAPE_ONE:
            if stored is not None and value == stored(key):
                continue
            if is_blank(value):
                if fixed.required:
                    raise FixedChoiceError(required_message(fixed))
                continue
            if value in fixed.values:
                continue
            raise FixedChoiceError(off_list_message(fixed, value))
        for item in items_of(fixed, value):
            if item in kept or item in fixed.values:
                continue
            raise FixedChoiceError(off_list_message(fixed, item))


def check_changed_or_422(
    lists: Mapping[str, FixedList],
    payload: Mapping[str, Any],
    stored: Optional[Callable[[str], Any]] = None,
) -> None:
    """check_changed, as the 422 a route answers."""
    try:
        check_changed(lists, payload, stored)
    except FixedChoiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def stored_on(record) -> Callable[[str], Any]:
    """The stored-value reader for a row: its attribute, None when it has
    none."""
    return lambda key: getattr(record, key, None)


def stored_list_values(row, media_type: str) -> Callable[[str], Any]:
    """
    The stored-value reader for one account's list row, by the type's own
    payload keys: the status key reads `status`. No row reads as an untouched
    entry does - the type's default status, nothing else.
    """
    status_field = STATUS_FIELD[media_type]

    def read(key: str):
        if key == status_field:
            return row.status if row is not None else DEFAULT_STATUS[media_type]
        if row is None or key not in LIST_FIELDS[media_type]:
            return None
        return getattr(row, key, None)

    return read


def registry_payload() -> dict:
    """The registry as plain lists - what fixedChoices.json holds."""
    def lists(group: dict[str, dict[str, FixedList]]) -> dict:
        return {
            owner: {field: list(fixed.values) for field, fixed in fields.items()}
            for owner, fields in group.items()
        }

    return {"entries": lists(ENTRY_CHOICES), "records": lists(RECORD_CHOICES)}


REGISTRY_JSON = "frontend/src/config/fixedChoices.json"


def write_registry_json(path: str = REGISTRY_JSON) -> None:
    """Write registry_payload() where the SPA's agreement test reads it."""
    import json
    from pathlib import Path

    text = json.dumps(registry_payload(), ensure_ascii=False, indent=2) + "\n"
    Path(path).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    write_registry_json()
