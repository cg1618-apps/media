"""
Every media entry tab carries the Does not exist marks as a `field_marks`
column, and Pull must read back what Backup wrote.

The parse_*_from_sheet dicts are hand-typed and Pull keeps only the keys a
parser emits, so a parser that forgot the column would drop every mark on the
next Pull All without any other test noticing.
"""

import pytest

from app.services.pipelines.tabs import SHEET_TABS
from app.utils.media_resolver import MEDIA_TABLES

ENTRY_TABS = [t for t in SHEET_TABS if t.media_type in MEDIA_TABLES]


def test_every_media_type_has_an_entry_tab():
    assert {t.media_type for t in ENTRY_TABS} == set(MEDIA_TABLES)


@pytest.mark.parametrize("tab", ENTRY_TABS, ids=lambda t: t.media_type)
def test_the_column_backup_writes_is_read_back(tab):
    assert "field_marks" in {c.name for c in tab.model.__table__.columns}
    parsed = tab.parser({"field_marks": '{"mal_link": "does_not_exist"}'})
    assert parsed["field_marks"] == {"mal_link": "does_not_exist"}


@pytest.mark.parametrize(
    "cell", ["", "not json", '["mal_link"]', '{"mal_link": "maybe"}']
)
def test_a_blank_or_malformed_cell_restores_as_no_marks(cell):
    parsed = ENTRY_TABS[0].parser({"field_marks": cell})
    assert parsed["field_marks"] is None


def test_only_the_does_not_exist_pairs_are_kept():
    parsed = ENTRY_TABS[0].parser(
        {"field_marks": '{"mal_link": "does_not_exist", "studio": "x"}'}
    )
    assert parsed["field_marks"] == {"mal_link": "does_not_exist"}
