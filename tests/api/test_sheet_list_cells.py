"""
Credit and tag cells travel as JSON lists, and a credit carries its remark.

Backup writes every credit/tag column of an entry tab, and the Character tab's
appearance / trait cells, as a JSON list: a credit as {"name", "remark"}, a tag
as its name. Pull reads a cell that parses as a JSON list that way, and any
other cell as the comma-joined names an older sheet holds - so a name with a
comma in it survives the trip, and an old sheet still pulls.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import json

from app import models
from app.services.domain.character_tags import (
    character_tag_values,
    replace_character_tags,
)
from app.services.domain.credits import (
    credit_names,
    replace_credits,
    replace_tags,
    sheet_link_headers,
    tag_values,
)
from app.services.pipelines import backup, pull


def _backup(db_session, monkeypatch) -> dict:
    written = {}
    monkeypatch.setattr(
        backup, "bulk_overwrite_sheet",
        lambda tab, matrix: written.__setitem__(tab, matrix),
    )
    backup.execute_backup(db_session)
    return written


def _row(matrix, column, value):
    headers = matrix[0]
    for row in matrix[1:]:
        cells = dict(zip(headers, row))
        if cells.get(column) == value:
            return cells
    raise AssertionError(f"no row with {column}={value!r}")


def _credit_remarks(db, media_id, role):
    rows = (
        db.query(models.MediaCredit)
        .filter_by(media_id=media_id, role=role)
        .order_by(models.MediaCredit.position)
        .all()
    )
    return [row.remark for row in rows]


def test_backup_writes_credits_as_json_objects_with_their_remark(
    db_session, monkeypatch
):
    a = models.Anime(anime_name_cn="測試")
    db_session.add(a)
    db_session.commit()
    replace_credits(db_session, "anime", a.system_id, "studio", ["MAPPA", "WIT"])
    db_session.query(models.MediaCredit).filter_by(
        media_id=a.system_id, role="studio", position=1
    ).update({"remark": "co-production"})
    replace_tags(db_session, a.system_id, "genre_main", ["Action"])
    db_session.commit()

    row = _row(_backup(db_session, monkeypatch)["Anime"], "system_id", str(a.system_id))

    assert json.loads(row["studio"]) == [
        {"name": "MAPPA", "remark": None},
        {"name": "WIT", "remark": "co-production"},
    ]
    assert json.loads(row["genre_main"]) == ["Action"]
    # An uncredited role is an empty list, not a blank cell.
    assert json.loads(row["director"]) == []


def test_every_link_column_on_every_entry_tab_is_a_json_list(
    db_session, monkeypatch, sample_anime, sample_manga
):
    written = _backup(db_session, monkeypatch)
    for tab, media_type in (("Anime", "anime"), ("Manga", "manga")):
        matrix = written[tab]
        assert len(matrix) > 1
        for column in sheet_link_headers(media_type):
            for row in matrix[1:]:
                cell = dict(zip(matrix[0], row))[column]
                assert isinstance(json.loads(cell), list), (tab, column, cell)


def test_pull_restores_a_credits_remark(db_session, monkeypatch):
    a = models.Anime(anime_name_cn="測試")
    db_session.add(a)
    db_session.commit()
    replace_credits(db_session, "anime", a.system_id, "studio", ["MAPPA"])
    db_session.commit()

    cell = json.dumps(
        [{"name": "MAPPA", "remark": "main"}, {"name": "WIT", "remark": None}]
    )
    monkeypatch.setattr(
        pull, "get_all_raw_rows",
        lambda tab: [["system_id", "anime_name_cn", "studio"],
                     [str(a.system_id), "測試", cell]],
    )

    result = pull.execute_pull_specific(db_session, "Anime", log_action=False)

    assert result["status"] == "success"
    assert credit_names(db_session, a.system_id, "studio") == ["MAPPA", "WIT"]
    assert _credit_remarks(db_session, a.system_id, "studio") == ["main", None]


def test_backup_then_pull_keeps_a_credits_remark(db_session, monkeypatch):
    a = models.Anime(anime_name_cn="測試")
    db_session.add(a)
    db_session.commit()
    replace_credits(db_session, "anime", a.system_id, "director", ["Someone"])
    db_session.query(models.MediaCredit).filter_by(
        media_id=a.system_id, role="director"
    ).update({"remark": "episodes 1-6"})
    db_session.commit()

    matrix = _backup(db_session, monkeypatch)["Anime"]
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: matrix)
    pull.execute_pull_specific(db_session, "Anime", log_action=False)

    assert _credit_remarks(db_session, a.system_id, "director") == ["episodes 1-6"]


def test_a_name_with_a_comma_does_not_split(db_session, monkeypatch):
    monkeypatch.setattr(
        pull, "get_all_raw_rows",
        lambda tab: [
            ["anime_name_cn", "studio", "genre_main"],
            ["新番",
             json.dumps([{"name": "Studio, Inc.", "remark": None}]),
             json.dumps(["Slice of Life, Comedy"])],
        ],
    )

    pull.execute_pull_specific(db_session, "Anime", log_action=False)

    fresh = db_session.query(models.Anime).filter_by(anime_name_cn="新番").one()
    assert credit_names(db_session, fresh.system_id, "studio") == ["Studio, Inc."]
    assert tag_values(db_session, fresh.system_id, "genre_main") == [
        "Slice of Life, Comedy"
    ]


def test_an_old_comma_joined_cell_still_pulls(db_session, monkeypatch):
    monkeypatch.setattr(
        pull, "get_all_raw_rows",
        lambda tab: [["anime_name_cn", "studio"], ["新番", "MAPPA, WIT"]],
    )

    pull.execute_pull_specific(db_session, "Anime", log_action=False)

    fresh = db_session.query(models.Anime).filter_by(anime_name_cn="新番").one()
    assert credit_names(db_session, fresh.system_id, "studio") == ["MAPPA", "WIT"]


def test_a_bracketed_cell_that_is_not_json_is_read_as_comma_joined(
    db_session, monkeypatch
):
    monkeypatch.setattr(
        pull, "get_all_raw_rows",
        lambda tab: [["anime_name_cn", "studio"], ["新番", "[K], WIT"]],
    )

    pull.execute_pull_specific(db_session, "Anime", log_action=False)

    fresh = db_session.query(models.Anime).filter_by(anime_name_cn="新番").one()
    assert credit_names(db_session, fresh.system_id, "studio") == ["[K]", "WIT"]


def test_character_tags_travel_as_json_lists(db_session, monkeypatch, character, anime):
    replace_character_tags(
        db_session, character.system_id, "appearance", ["Glasses", "Red, long hair"]
    )
    db_session.commit()

    matrix = _backup(db_session, monkeypatch)["Character"]
    row = _row(matrix, "system_id", str(character.system_id))
    assert json.loads(row["appearance"]) == ["Glasses", "Red, long hair"]
    assert json.loads(row["trait"]) == []

    replace_character_tags(db_session, character.system_id, "appearance", [])
    db_session.commit()
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: matrix)
    pull.execute_pull_specific(db_session, "Character", log_action=False)

    values = character_tag_values(db_session, [character.system_id])
    assert values[character.system_id]["appearance"] == ["Glasses", "Red, long hair"]
