"""
The two whole-sheet calls Backup and Pull make besides reading and writing a
tab: deleting the tabs Backup does not write, and reading the Backup Info
marker of the sheet Pull reads - which must never create the tab, and must
never touch the backup sheet when Pull reads another one.
"""

import pytest
from gspread.exceptions import WorksheetNotFound

from app.services.integrations import sheets


class FakeWorksheet:
    def __init__(self, title, values=None):
        self.title = title
        self.values = values or []

    def get_all_values(self):
        return self.values


class FakeSpreadsheet:
    def __init__(self, sheet_id, tabs):
        self.sheet_id = sheet_id
        self.tabs = {tab.title: tab for tab in tabs}
        self.deleted: list[str] = []
        self.created: list[str] = []

    def worksheets(self):
        return list(self.tabs.values())

    def worksheet(self, title):
        if title not in self.tabs:
            raise WorksheetNotFound(title)
        return self.tabs[title]

    def del_worksheet(self, worksheet):
        self.deleted.append(worksheet.title)
        del self.tabs[worksheet.title]

    def add_worksheet(self, title, rows, cols):
        self.created.append(title)


@pytest.fixture
def spreadsheets(monkeypatch):
    """{sheet id: FakeSpreadsheet}; opening any other id fails the test."""
    opened: dict[str, FakeSpreadsheet] = {}

    def _open(sheet_id):
        return opened[sheet_id]

    monkeypatch.setattr(sheets, "_get_google_spreadsheet", _open)
    monkeypatch.setattr(sheets.settings, "google_sheet_id", "backup-sheet")
    monkeypatch.setattr(sheets.settings, "google_pull_sheet_id", None)
    return opened


def test_delete_unlisted_tabs_keeps_only_the_named_ones(spreadsheets):
    sheet = FakeSpreadsheet("backup-sheet", [
        FakeWorksheet("Anime"), FakeWorksheet("Novel"),
        FakeWorksheet(sheets.BACKUP_INFO_TAB), FakeWorksheet("Watch Order List"),
    ])
    spreadsheets["backup-sheet"] = sheet

    deleted = sheets.delete_unlisted_tabs({"Anime", sheets.BACKUP_INFO_TAB})

    assert deleted == ["Novel", "Watch Order List"]
    assert set(sheet.tabs) == {"Anime", sheets.BACKUP_INFO_TAB}


def test_delete_unlisted_tabs_works_on_the_backup_sheet_even_with_a_pull_sheet(
    spreadsheets, monkeypatch
):
    monkeypatch.setattr(sheets.settings, "google_pull_sheet_id", "production-sheet")
    spreadsheets["production-sheet"] = FakeSpreadsheet(
        "production-sheet", [FakeWorksheet("Novel")]
    )
    backup_sheet = FakeSpreadsheet("backup-sheet", [FakeWorksheet("Novel")])
    spreadsheets["backup-sheet"] = backup_sheet

    sheets.delete_unlisted_tabs({"Anime"})

    assert backup_sheet.deleted == ["Novel"]
    assert spreadsheets["production-sheet"].deleted == []


def test_read_backup_info_returns_none_without_creating_the_tab(spreadsheets):
    sheet = FakeSpreadsheet("backup-sheet", [FakeWorksheet("Anime")])
    spreadsheets["backup-sheet"] = sheet

    assert sheets.read_backup_info() is None
    assert sheet.created == []


def test_read_backup_info_reads_the_pull_sheet_when_one_is_set(
    spreadsheets, monkeypatch
):
    monkeypatch.setattr(sheets.settings, "google_pull_sheet_id", "production-sheet")
    marker = [["key", "value"], ["started_at", "x"]]
    spreadsheets["production-sheet"] = FakeSpreadsheet(
        "production-sheet", [FakeWorksheet(sheets.BACKUP_INFO_TAB, marker)]
    )

    assert sheets.read_backup_info() == marker
    assert "backup-sheet" not in spreadsheets


def test_read_backup_info_reports_an_outage_as_unavailable(spreadsheets, monkeypatch):
    def _down(sheet_id):
        raise RuntimeError("503")

    monkeypatch.setattr(sheets, "_get_google_spreadsheet", _down)

    with pytest.raises(sheets.SheetsUnavailableError):
        sheets.read_backup_info()
