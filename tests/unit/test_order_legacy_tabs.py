"""A tab under a pre-rename title is never read.

The four order tabs were titled `Watch Order …` once. Backup deletes every tab
it does not write, so such a tab in the sheet is a leftover, and Pull reads
each tab under its current title only. The fixture sheet holds rows ONLY under
the old title, so a pass means nothing fell back to it.
"""

import pytest

from app.services.pipelines import legacy_names, pull

RENAMED = {
    "Order List": "Watch Order List",
    "Order Section": "Watch Order Section",
    "Order Item": "Watch Order Item",
    "Order Follow": "Watch Order Follow",
}

OLD_ROWS = [["system_id", "list_name"], ["11111111-1111-1111-1111-111111111111", "old"]]


@pytest.mark.parametrize("tab, legacy", RENAMED.items())
def test_an_old_title_is_never_read(monkeypatch, tab, legacy):
    read: list[str] = []
    sheet = {legacy: OLD_ROWS}

    def rows(name):
        read.append(name)
        return sheet.get(name, [])

    monkeypatch.setattr(pull, "get_all_raw_rows", rows)

    # An empty tab returns before the database is touched.
    result = pull.execute_pull_specific(None, tab, log_action=False)

    assert result["processed"] == 0
    assert read == [tab]


def test_no_tab_title_mapping_is_left():
    assert not hasattr(legacy_names, "LEGACY_TAB_NAMES")
