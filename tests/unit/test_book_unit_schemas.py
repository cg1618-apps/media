"""Book unit schemas — write shape, response shape, display_key."""

import uuid

import pytest
from pydantic import ValidationError

from app.schemas.book import BookBase, BookUnitResponse, BookUnitWrite
from app.utils.constants import BOOK_UNIT_KINDS, BOOK_UNIT_KINDS_BY_TYPE


def test_write_accepts_a_new_unit_without_system_id():
    unit = BookUnitWrite(unit_kind="volume", position=1, name_cn="第一卷")
    assert unit.system_id is None
    assert unit.ch_count is None


def test_write_accepts_an_existing_unit_with_system_id():
    sid = uuid.uuid4()
    unit = BookUnitWrite(system_id=sid, unit_kind="arc", position=2, ch_count=112)
    assert unit.system_id == sid
    assert unit.ch_count == 112


def test_write_carries_a_kind_off_its_list_for_the_save_check():
    # The schema takes any kind, so a stored one a save leaves as it is can
    # travel back; book's save_check refuses one the save changes to
    # (check_book_unit_kinds, tests/api/test_book_units_api.py).
    assert BookUnitWrite(unit_kind="tankobon", position=1).unit_kind == "tankobon"
    with pytest.raises(ValidationError):
        BookUnitWrite(position=1)


def test_response_generates_the_display_key():
    resp = BookUnitResponse(
        system_id=uuid.uuid4(),
        unit_kind="arc",
        position=2,
        unit_key=None,
        name_cn=None,
        name_en=None,
        remark=None,
        ch_count=112,
    )
    assert resp.display_key == "Arc 2"


def test_response_prefers_an_explicit_key():
    resp = BookUnitResponse(
        system_id=uuid.uuid4(),
        unit_kind="volume",
        position=1,
        unit_key="第一卷",
        name_cn=None,
        name_en=None,
        remark=None,
        ch_count=None,
    )
    assert resp.display_key == "第一卷"


def test_book_base_carries_units_and_the_in_arc_cursor():
    book = BookBase(
        book_name_cn="測試",
        ch_fin_in_arc=101,
        units=[{"unit_kind": "arc", "position": 1, "ch_count": 100}],
    )
    assert book.ch_fin_in_arc == 101
    assert book.units[0].ch_count == 100


def test_the_old_json_lists_are_gone():
    assert "book_name_each_cn" not in BookBase.model_fields
    assert "book_name_each_en" not in BookBase.model_fields


def test_every_type_allows_only_kinds_on_the_list():
    for kinds in BOOK_UNIT_KINDS_BY_TYPE.values():
        assert set(kinds) <= set(BOOK_UNIT_KINDS)
    assert {k for kinds in BOOK_UNIT_KINDS_BY_TYPE.values() for k in kinds} == set(
        BOOK_UNIT_KINDS
    )


# --- my_rating and remark ---------------------------------------------------
# They are the reader's, not the unit's: the write schema does not carry them
# (PUT /api/me/book-units/{unit_id} does), and a client still sending either
# has the key ignored, like every catalogue write's personal field. The
# response carries the viewer's own.


@pytest.mark.parametrize("field", ["my_rating", "remark"])
def test_write_does_not_carry_a_personal_field(field):
    assert field not in BookUnitWrite.model_fields


def test_write_ignores_a_personal_field_an_old_client_sends():
    unit = BookUnitWrite(unit_kind="volume", position=1, my_rating="A+", remark="x")
    dumped = unit.model_dump()
    assert "my_rating" not in dumped
    assert "remark" not in dumped


def test_response_carries_the_rating():
    resp = BookUnitResponse(
        system_id=uuid.uuid4(),
        unit_kind="volume",
        position=1,
        unit_key=None,
        name_cn=None,
        name_en=None,
        remark=None,
        ch_count=None,
        my_rating="S",
    )
    assert resp.my_rating == "S"


def test_response_rating_is_optional():
    resp = BookUnitResponse(
        system_id=uuid.uuid4(),
        unit_kind="volume",
        position=1,
        unit_key=None,
        name_cn=None,
        name_en=None,
        remark=None,
        ch_count=None,
    )
    assert resp.my_rating is None
