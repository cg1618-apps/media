"""
The Game and H-Game tabs carry the Not needed note-section marks as a
`note_section_marks` column, and Pull must read back what Backup wrote.

The parse_*_from_sheet dicts are hand-typed and Pull keeps only the keys a
parser emits, so a parser that forgot the column would drop every mark on the
next Pull All without any other test noticing.
"""

import pytest

from app.services.pipelines.tabs import SHEET_TABS

GAME_TABS = [t for t in SHEET_TABS if t.media_type in ("game", "h-game")]


def test_both_game_types_have_a_tab():
    assert {t.media_type for t in GAME_TABS} == {"game", "h-game"}


@pytest.mark.parametrize("tab", GAME_TABS, ids=lambda t: t.media_type)
def test_the_column_backup_writes_is_read_back(tab):
    assert "note_section_marks" in {c.name for c in tab.model.__table__.columns}
    parsed = tab.parser({"note_section_marks": '{"lore": "not_needed"}'})
    assert parsed["note_section_marks"] == {"lore": "not_needed"}


@pytest.mark.parametrize("tab", GAME_TABS, ids=lambda t: t.media_type)
@pytest.mark.parametrize("cell", ["", "not json", '["lore"]', '{"lore": "maybe"}'])
def test_a_blank_or_malformed_cell_restores_as_no_marks(tab, cell):
    assert tab.parser({"note_section_marks": cell})["note_section_marks"] is None


def test_only_the_not_needed_pairs_are_kept():
    parsed = GAME_TABS[0].parser(
        {"note_section_marks": '{"lore": "not_needed", "remark": "x"}'}
    )
    assert parsed["note_section_marks"] == {"lore": "not_needed"}
