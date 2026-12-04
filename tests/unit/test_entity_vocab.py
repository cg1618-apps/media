"""
Character and person gender / my_rating: what a write accepts, and what a
Sheets Pull restores. A character's gender has five values; a person's
(seiyuu included) has two, 男 and 女.

The two strictnesses are deliberate (app/utils/entity_vocab.py): a write
refuses anything outside the vocabulary, a Pull folds what it can and drops
the rest, because a backup taken before the vocabulary existed still carries
free text.
"""

import uuid

import pytest
from pydantic import ValidationError

from app import schemas
from app.services.domain.fixed_choices import (
    RECORD_CHOICES,
    FixedChoiceError,
    check_changed,
)
from app.utils import formatter as f
from app.utils.entity_vocab import (
    check_gender,
    check_my_rating,
    check_person_gender,
    normalize_gender,
    normalize_my_rating,
    normalize_person_gender,
)

CHARACTER_WRITE_SCHEMAS = [schemas.CharacterCreate, schemas.CharacterUpdate]
PERSON_WRITE_SCHEMAS = [schemas.PersonCreate, schemas.PersonUpdate]
WRITE_SCHEMAS = CHARACTER_WRITE_SCHEMAS + PERSON_WRITE_SCHEMAS


# ---------------------------------------------------------------------------
# Writes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("schema", CHARACTER_WRITE_SCHEMAS)
@pytest.mark.parametrize("gender", ["男", "女", "中性/無性", "雙性混和", "其他"])
def test_every_character_gender_is_accepted(schema, gender):
    assert schema(name_en="A", gender=gender).gender == gender


@pytest.mark.parametrize("schema", PERSON_WRITE_SCHEMAS)
@pytest.mark.parametrize("gender", ["男", "女"])
def test_every_person_gender_is_accepted(schema, gender):
    assert schema(name_en="A", gender=gender).gender == gender


@pytest.mark.parametrize("schema", PERSON_WRITE_SCHEMAS)
@pytest.mark.parametrize("gender", ["中性/無性", "雙性混和", "其他"])
def test_a_character_only_gender_is_refused_for_a_person(schema, gender):
    # The mirror of test_every_character_gender_is_accepted: the same values
    # pass the character schemas, so the refusal here is the person rule's.
    with pytest.raises(ValidationError):
        schema(name_en="A", gender=gender)


@pytest.mark.parametrize("schema", PERSON_WRITE_SCHEMAS)
@pytest.mark.parametrize("gender", ["Male", "female", "F", "男性"])
def test_a_gender_outside_the_vocabulary_is_refused(schema, gender):
    with pytest.raises(ValidationError):
        schema(name_en="A", gender=gender)


@pytest.mark.parametrize("gender", ["Male", "female", "F", "男性"])
def test_a_character_gender_outside_the_vocabulary_is_refused_on_change(gender):
    # A character's gender is a fixed choice: the router refuses a change to
    # an off-list value (fixed_choices.py), and a stored one left as it is
    # passes - so the schema carries it through.
    assert schemas.CharacterUpdate(name_en="A", gender=gender).gender == gender
    lists = RECORD_CHOICES["character"]
    with pytest.raises(FixedChoiceError):
        check_changed(lists, {"gender": gender})
    check_changed(lists, {"gender": gender}, stored=lambda _key: gender)


@pytest.mark.parametrize("schema", WRITE_SCHEMAS)
def test_a_write_does_not_carry_a_rating(schema):
    """The rating is the writer's own (user_rating), written through
    PUT /api/me/ratings, which applies check_my_rating. A catalogue write
    ignores the key, whatever it holds."""
    body = schema(name_en="A", my_rating="Great")
    assert "my_rating" not in body.model_dump()


@pytest.mark.parametrize("schema", WRITE_SCHEMAS)
def test_an_empty_string_is_null(schema):
    body = schema(name_en="A", gender="")
    assert body.gender is None


def test_the_response_schemas_do_not_refuse_what_is_stored():
    """A response reports the row; refusing it would 500 the read."""
    row = {
        "system_id": uuid.uuid4(),
        "public_id": 1,
        "name_en": "A",
        "gender": "legacy",
        "my_rating": "legacy",
    }
    assert schemas.CharacterResponse(**row).gender == "legacy"
    assert schemas.PersonResponse(**row).my_rating == "legacy"


def test_check_helpers_raise_value_error():
    with pytest.raises(ValueError):
        check_gender("Male")
    with pytest.raises(ValueError):
        check_my_rating("a")
    with pytest.raises(ValueError):
        check_person_gender("其他")
    assert check_gender(None) is None
    assert check_person_gender(None) is None
    assert check_person_gender("男") == "男"
    assert check_my_rating(None) is None


# ---------------------------------------------------------------------------
# Pull
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Male", "男"),
        (" male ", "男"),
        ("FEMALE", "女"),
        ("女", "女"),
        (" 雙性混和 ", "雙性混和"),
        ("F", None),
        ("unknown", None),
        ("", None),
        (None, None),
    ],
)
def test_normalize_gender(raw, expected):
    assert normalize_gender(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Male", "男"),
        ("FEMALE", "女"),
        (" 男 ", "男"),
        ("女", "女"),
        ("其他", None),
        ("雙性混和", None),
        ("中性/無性", None),
        ("", None),
        (None, None),
    ],
)
def test_normalize_person_gender(raw, expected):
    assert normalize_person_gender(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [("a+", "A+"), (" s ", "S"), ("F", "F"), ("A++", None), ("", None), (None, None)],
)
def test_normalize_my_rating(raw, expected):
    assert normalize_my_rating(raw) == expected


def _sheet_row(**cells):
    row = {
        "system_id": str(uuid.uuid4()),
        "name_en": "Ichika",
        "gender": "",
        "my_rating": "",
        "photo_file": "",
        "remark": "",
        "created_at": "",
        "updated_at": "",
    }
    row.update(cells)
    return row


@pytest.mark.parametrize(
    "parse", [f.parse_character_from_sheet, f.parse_person_from_sheet]
)
def test_a_pull_folds_old_free_text_onto_the_vocabularies(parse):
    parsed = parse(_sheet_row(gender="Female", my_rating="a+"))
    assert parsed["gender"] == "女"
    assert parsed["my_rating"] == "A+"


@pytest.mark.parametrize(
    "parse", [f.parse_character_from_sheet, f.parse_person_from_sheet]
)
def test_a_pull_drops_what_it_cannot_fold(parse):
    parsed = parse(_sheet_row(gender="F", my_rating="Great"))
    assert parsed["gender"] is None
    assert parsed["my_rating"] is None


def test_a_pull_keeps_a_character_only_gender_on_a_character_only():
    row = _sheet_row(gender="其他")
    assert f.parse_character_from_sheet(row)["gender"] == "其他"
    assert f.parse_person_from_sheet(row)["gender"] is None


@pytest.mark.parametrize(
    "parse", [f.parse_character_from_sheet, f.parse_person_from_sheet]
)
def test_a_pull_restores_the_photo_fallback(parse):
    entry_id = uuid.uuid4()
    assert parse(_sheet_row(photo_fallback_entry_id=str(entry_id)))[
        "photo_fallback_entry_id"
    ] == entry_id
    # An empty or garbled cell restores as NULL, not as a bad UUID.
    assert parse(_sheet_row(photo_fallback_entry_id=""))["photo_fallback_entry_id"] is None
    assert parse(_sheet_row(photo_fallback_entry_id="x"))["photo_fallback_entry_id"] is None


# ---------------------------------------------------------------------------
# character.role
# ---------------------------------------------------------------------------


def test_character_roles_are_in_dropdown_order():
    from app.utils.character_roles import CHARACTER_ROLES

    assert CHARACTER_ROLES == ("Main", "Core", "Important Supporting", "Supporting", "Other")


@pytest.mark.parametrize("schema", [schemas.CharacterCreate, schemas.CharacterUpdate])
@pytest.mark.parametrize("role", ["Main", "Core", "Important Supporting", "Supporting", "Other"])
def test_every_character_role_is_accepted(schema, role):
    assert schema(name_en="A", role=role).role == role


@pytest.mark.parametrize("schema", [schemas.CharacterCreate, schemas.CharacterUpdate])
@pytest.mark.parametrize("role", ["main", "Protagonist", "Nonsense"])
def test_a_character_role_outside_the_vocabulary_is_refused(schema, role):
    # Refused on change by the shared fixed-choice check, not the schema.
    assert schema(name_en="A", role=role).role == role
    lists = RECORD_CHOICES["character"]
    with pytest.raises(FixedChoiceError):
        check_changed(lists, {"role": role})
    check_changed(lists, {"role": role}, stored=lambda _key: role)


@pytest.mark.parametrize("schema", [schemas.CharacterCreate, schemas.CharacterUpdate])
@pytest.mark.parametrize("blank", ["", "   ", None])
def test_a_blank_character_role_is_null(schema, blank):
    assert schema(name_en="A", role=blank).role is None


@pytest.mark.parametrize(
    "cell, expected", [("Core", "Core"), (" Other ", "Other"), ("", None), ("Hero", None)]
)
def test_a_pull_restores_the_character_role(cell, expected):
    assert f.parse_character_from_sheet(_sheet_row(role=cell))["role"] == expected


def test_the_person_parser_has_no_role_column():
    """person holds roles in person_role; a `role` cell is not a person column."""
    assert "role" not in f.parse_person_from_sheet(_sheet_row(role="Core"))
