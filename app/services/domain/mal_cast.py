"""
Build an entry's cast from MyAnimeList, via Tenrai, for the cast editor.

`mal_cast_rows` answers the editor's "Import from MAL" and "Import main from
MAL" (MAL's Main characters only): it reads the MAL
entry's characters, finds the local character and seiyuu each one names, and
returns cast rows in the shape GET /api/casting returns - which the editor
appends to its form exactly as it appends a franchise sibling's cast. Nothing
is written: a character or seiyuu not found comes back marked new, and is
created by the save that writes the cast (cast_save), after the admin has
reviewed it.

Matching:
- a character by `character.mal_id`, never by name across the database
  (Decision G: names recur across unrelated works, so a name match could
  fuse two characters). The one exception is the cast being imported into:
  a character its form already holds that has no mal_id is matched by name
  (normalize_name, any name column), so a character added by hand is not
  made a second time. Exactly one such match is reused; two or more are left
  alone with a warning;
- a seiyuu by `person.mal_id`, then by name, as every other person field
  finds one - a human's name is nearly
  unique, and splitting one voice actor across two rows would split their
  whole body of work.
Only MAL's Japanese voice actors are taken: a casting records the original
cast.
"""

import logging

from sqlalchemy.orm import Session

from app import models
from app.services.domain.casting import CASTING_MEDIA_TYPES, VOICED_MEDIA_TYPES
from app.services.domain.credits import (
    AmbiguousNameError,
    find_person,
)
from app.services.integrations.tenrai import fetch_tenrai_cast
from app.services.rbac.shared_visibility import (
    apply_shared_visibility,
    own_hiding,
)
from app.utils.name_normalize import normalize_name, split_names
from app.utils.tenrai_utils import map_tenrai_cast
from app.utils.utils import extract_mal_id_anime, extract_mal_id_manga_book

logger = logging.getLogger(__name__)


class MalCastError(ValueError):
    """The request is wrong: an unknown media type or not a MAL link."""


class MalCastUnavailable(RuntimeError):
    """MAL, through Tenrai, answered with no cast for the entry."""


# Cast types MAL has no record for: a game is voiced, but MAL lists no games.
_NO_MAL_CAST = ("game",)


def _mal_resource(media_type: str, mal_link: str) -> tuple[str, int]:
    """("anime" | "manga", mal_id) for this media type's MAL link."""
    if media_type not in CASTING_MEDIA_TYPES:
        raise MalCastError(f"Unknown casting media type: {media_type}")
    if media_type in _NO_MAL_CAST:
        raise MalCastError(f"A {media_type} cast cannot be imported from MyAnimeList.")
    if media_type in VOICED_MEDIA_TYPES:
        resource, mal_id = "anime", extract_mal_id_anime(mal_link)
    else:
        resource, mal_id = "manga", extract_mal_id_manga_book(mal_link)
    if not mal_id:
        raise MalCastError(f"Not a MyAnimeList {resource} link: {mal_link!r}")
    return resource, mal_id


def _name_keys(row: dict) -> set[str]:
    """
    The comparison keys a MAL cast row's name answers to: the western-order
    name, MAL's own "Last, First", and that order without the comma - a
    hand-typed name may be in any of the three.
    """
    names = [row["name_en"]]
    if row.get("name_mal"):
        names += [row["name_mal"], row["name_mal"].replace(",", " ")]
    return {key for key in (normalize_name(n) for n in names if n) if key}


def _character_keys(character: models.Character) -> set[str]:
    """Every name `character` answers to; name_alt is a comma-joined list."""
    names = [character.name_en, character.name_cn, character.name_jp]
    names += split_names(character.name_alt)
    return {normalize_name(n) for n in names if n}


def _held_without_mal_id(db: Session, viewer, held_ids: list) -> list:
    """
    The characters this cast's form holds that have no mal_id, and that the
    viewer can see - the only characters a MAL row may match by name.
    """
    if not held_ids:
        return []
    query = apply_shared_visibility(
        db.query(models.Character).filter(
            models.Character.system_id.in_(held_ids),
            models.Character.mal_id.is_(None),
        ),
        models.Character,
        db,
        viewer,
    )
    return query.order_by(models.Character.public_id).all()


def _characters_for(
    db: Session,
    viewer,
    rows: list[dict],
    held_ids: list,
    warnings: list[str],
) -> dict:
    """
    {mal_id: Character} for the MAL characters in `rows` this database
    already holds - by mal_id, then by name among the characters the cast's
    form holds (`held_ids`) that have no mal_id. Nothing is written: a
    character not found is left out of the answer, for the caller to mark
    new, and a name match is not given the MAL id here.

    A character the viewer cannot see is not matched - reusing it would put
    a hidden record's name in the viewer's form. Two or more held characters
    matching one row by name are not guessed between: the row is dropped
    with a warning. Nothing outside the held set is ever matched by name.
    """
    wanted = {row["mal_id"] for row in rows}
    found: dict[int, models.Character] = {}
    query = apply_shared_visibility(
        db.query(models.Character).filter(models.Character.mal_id.in_(wanted)),
        models.Character,
        db,
        viewer,
    )
    for character in query.order_by(models.Character.public_id):
        found.setdefault(character.mal_id, character)

    held = [(c, _character_keys(c)) for c in _held_without_mal_id(db, viewer, held_ids)]
    for row in rows:
        if row["mal_id"] in found or not row["name_en"]:
            continue
        keys = _name_keys(row)
        matches = [c for c, names in held if names & keys]
        if len(matches) > 1:
            warnings.append(
                f"{row['name_en']} matches more than one character in this "
                "cast; pick the right one by hand."
            )
            row["ambiguous"] = True
            continue
        if matches:
            character = matches[0]
            held = [(c, names) for c, names in held if c is not character]
            found[row["mal_id"]] = character
    return found


def _seiyuu_for(db: Session, media_type: str, rows: list[dict], warnings: list[str]) -> dict:
    """
    {mal_id: Person} for every Japanese voice in `rows` this database holds
    already, by mal_id and then by name - the person who already holds the
    seiyuu role on this type. Nothing is written: a voice not found, or
    found without the role, is marked new for the save to find or create
    and give the role (cast_save).
    """
    voices = {v["mal_id"]: v for row in rows for v in row["voices"]}
    if not voices:
        return {}
    found = {
        p.mal_id: p
        for p in db.query(models.Person).filter(models.Person.mal_id.in_(voices))
    }
    for mal_id, voice in voices.items():
        if mal_id in found or not voice["name_en"]:
            continue
        try:
            person = find_person(db, voice["name_en"])
        except AmbiguousNameError:
            warnings.append(
                f"{voice['name_en']} matches more than one person; "
                "pick the right one by hand."
            )
            voice["ambiguous"] = True
            continue
        if person is not None:
            found[mal_id] = person
    return {
        mal_id: person
        for mal_id, person in found.items()
        if _holds_seiyuu(person, media_type)
    }


def _holds_seiyuu(person: models.Person, media_type: str) -> bool:
    return any(
        r.role == "seiyuu" and r.scope == media_type for r in person.roles
    )


def mal_cast_rows(
    db: Session,
    viewer,
    media_type: str,
    mal_link: str,
    held_ids=None,
    main_only: bool = False,
) -> dict:
    """
    {cast, new_characters, new_people, warnings} for one MAL entry, the cast
    in MAL's order. `held_ids` are the character ids the editor's form
    holds, the only characters a MAL row may match by name. `main_only`
    keeps only MAL's Main characters. Raises MalCastError for a bad link and
    MalCastUnavailable when MAL answers with no cast.

    Writes nothing (P2): a character or seiyuu this database lacks comes
    back as a row marked new - `new_character` / `new_person`, holding MAL's
    names and id - and is created only when the cast is saved. Skipping
    characters the form already holds is the editor's business, as it is
    for a franchise import.
    """
    resource, mal_id = _mal_resource(media_type, mal_link)
    items = fetch_tenrai_cast(resource, mal_id)
    if not items:
        raise MalCastUnavailable("MyAnimeList returned no cast for this entry.")
    rows = map_tenrai_cast(items)
    if main_only:
        rows = [row for row in rows if row["role"] == "Main"]
    if media_type not in VOICED_MEDIA_TYPES:
        for row in rows:
            row["voices"] = []

    warnings: list[str] = []
    characters = _characters_for(db, viewer, rows, held_ids or [], warnings)
    people = _seiyuu_for(db, media_type, rows, warnings)
    # A seiyuu rated above the viewer's mode is matched like any other - a
    # second row for the same human would split their work - but is not put
    # in the viewer's form, as a hidden character is not.
    unseen = own_hiding(db, viewer).hidden_ids(db, people.values())

    cast = []
    seen: set = set()
    new_people: set = set()
    for row in rows:
        if row.get("ambiguous") or not row["name_en"]:
            continue
        character = characters.get(row["mal_id"])
        key = character.system_id if character is not None else f"mal:{row['mal_id']}"
        if key in seen:
            continue
        seen.add(key)
        voices = []
        voice_keys: set = set()
        for voice in row["voices"]:
            if voice.get("ambiguous") or voice["mal_id"] in voice_keys:
                continue
            person = people.get(voice["mal_id"])
            if person is not None:
                if person.system_id in unseen:
                    continue
                voices.append({
                    "person_id": str(person.system_id),
                    "person_public_id": person.public_id,
                    "person_name": person.display_name,
                    "remark": None,
                })
            elif voice["name_en"]:
                new_people.add(voice["mal_id"])
                voices.append({
                    "person_id": None,
                    "person_name": voice["name_en"],
                    "new_person": {
                        "name": voice["name_en"],
                        "mal_id": voice["mal_id"],
                        "mal_link": voice["mal_link"],
                    },
                    "remark": None,
                })
            else:
                continue
            voice_keys.add(voice["mal_id"])
        out = {
            "role": row["role"],
            "position": len(cast),
            "photo_file": None,
            "photo_focus": None,
            "remark": None,
            "voices": voices,
        }
        if character is not None:
            out.update(
                character_id=str(character.system_id),
                character_public_id=character.public_id,
                character_name=character.display_name,
            )
        else:
            out.update(
                character_id=None,
                character_name=row["name_en"],
                new_character={
                    "key": f"mal:{row['mal_id']}",
                    "name_en": row["name_en"],
                    "mal_id": row["mal_id"],
                    "mal_link": row["mal_link"],
                    "photo_url": row["photo_url"],
                },
            )
        cast.append(out)
    return {
        "cast": cast,
        "new_characters": sum(1 for row in cast if row.get("new_character")),
        "new_people": len(new_people),
        "warnings": warnings,
    }
