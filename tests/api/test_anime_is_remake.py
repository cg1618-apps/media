"""
`is_remake` on anime: Remake when true, Not remake when false.

A yes / no of its own, beside `is_main`, which answers 本傳 / 外傳 / ...
It is never empty: a row that says nothing is not a remake. Never worded
"Original" - an original anime is one with no adaptation source.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain.duplicates import find_duplicate_anime
from app.services.pipelines import pull
from app.utils import constants as c
from app.utils.formatter import parse_anime_from_sheet


def test_constants_serves_no_vocabulary_for_it(client):
    body = client.get("/api/constants").json()
    assert "anime_original_or_remake" not in body
    assert not hasattr(c, "ANIME_ORIGINAL_OR_REMAKE")
    # The shared vocabulary anime's is_main reads is untouched.
    assert body["is_main"] == list(c.IS_MAIN)


# ---------------------------------------------------------------------------
# Writes through the API
# ---------------------------------------------------------------------------


def _body(franchise_for, **fields):
    return {
        "anime_name_cn": "動畫",
        "franchise_id": str(franchise_for("anime").system_id),
        **fields,
    }


@pytest.mark.parametrize("value", [True, False])
def test_each_value_round_trips(owner_client, value, franchise_for):
    created = owner_client.post(
        "/api/anime/", json=_body(franchise_for, is_remake=value)
    )
    assert created.status_code == 201, created.text
    assert created.json()["is_remake"] is value

    fetched = owner_client.get(f"/api/anime/{created.json()['public_id']}").json()
    assert fetched["is_remake"] is value
    assert "original_or_remake" not in fetched


def test_an_anime_that_says_nothing_is_not_a_remake(owner_client, franchise_for):
    created = owner_client.post("/api/anime/", json=_body(franchise_for))
    assert created.status_code == 201, created.text
    assert created.json()["is_remake"] is False


@pytest.mark.parametrize("value", [None, "Remake", "maybe"])
def test_a_non_boolean_is_refused_on_create(owner_client, value, franchise_for):
    # None is refused too - the column is never empty.
    response = owner_client.post(
        "/api/anime/", json=_body(franchise_for, is_remake=value)
    )
    assert response.status_code == 422


def test_null_is_refused_on_update(owner_client, franchise_for):
    created = owner_client.post(
        "/api/anime/", json=_body(franchise_for, is_remake=False)
    )
    assert created.status_code == 201, created.text
    entry_id = created.json()["system_id"]
    refused = owner_client.put(f"/api/anime/{entry_id}", json={"is_remake": None, "franchise_id": created.json()["franchise_id"]})
    assert refused.status_code == 422
    # The mirror: a boolean is accepted on the same route.
    ok = owner_client.put(f"/api/anime/{entry_id}", json={"is_remake": True, "franchise_id": created.json()["franchise_id"]})
    assert ok.status_code == 200, ok.text
    assert ok.json()["is_remake"] is True


def test_an_update_that_omits_it_keeps_it(owner_client, franchise_for):
    created = owner_client.post(
        "/api/anime/", json=_body(franchise_for, is_remake=True)
    ).json()
    ok = owner_client.put(f"/api/anime/{created['system_id']}", json={"anime_name_en": "Anime", "franchise_id": created["franchise_id"]})
    assert ok.status_code == 200, ok.text
    assert ok.json()["is_remake"] is True


# ---------------------------------------------------------------------------
# Sheets
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("cell, expected", [("TRUE", True), ("FALSE", False)])
def test_the_sheet_parser_reads_the_boolean_cell(cell, expected):
    assert parse_anime_from_sheet({"is_remake": cell})["is_remake"] is expected


@pytest.mark.parametrize("cell", ["", "maybe", None])
def test_a_blank_or_unknown_cell_reads_as_not_a_remake(cell):
    # A restore must not abort a whole tab over one hand-typed cell, and the
    # column cannot hold NULL.
    assert parse_anime_from_sheet({"is_remake": cell})["is_remake"] is False


@pytest.mark.parametrize(
    "cell, expected", [("Remake", True), ("Original", False), ("", False), ("本傳", False)]
)
def test_an_older_sheets_original_or_remake_cell_is_read(cell, expected):
    assert parse_anime_from_sheet({"original_or_remake": cell})["is_remake"] is expected


def test_the_new_header_wins_over_the_old_one():
    parsed = parse_anime_from_sheet({"is_remake": "FALSE", "original_or_remake": "Remake"})
    assert parsed["is_remake"] is False


def _pull(db, monkeypatch, headers, rows):
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda name: [headers] + rows)
    return pull.execute_pull_specific(db, "Anime", log_action=False)


def test_a_tab_without_the_header_restores_as_not_a_remake(db_session, monkeypatch):
    result = _pull(db_session, monkeypatch, ["anime_name_cn"], [["舊表"]])

    assert result["status"] == "success"
    anime = db_session.query(models.Anime).filter_by(anime_name_cn="舊表").one()
    assert anime.is_remake is False


def test_a_tab_with_the_header_restores_a_remake(db_session, monkeypatch):
    result = _pull(db_session, monkeypatch, ["anime_name_cn", "is_remake"], [["新表", "TRUE"]])

    assert result["status"] == "success"
    anime = db_session.query(models.Anime).filter_by(anime_name_cn="新表").one()
    assert anime.is_remake is True


def test_an_older_tab_restores_a_remake_from_original_or_remake(db_session, monkeypatch):
    result = _pull(
        db_session,
        monkeypatch,
        ["anime_name_cn", "original_or_remake"],
        [["舊重製", "Remake"], ["舊原作", "Original"]],
    )

    assert result["status"] == "success"
    remake = db_session.query(models.Anime).filter_by(anime_name_cn="舊重製").one()
    assert remake.is_remake is True
    # The mirror, in the same tab: the other value restores as not a remake.
    other = db_session.query(models.Anime).filter_by(anime_name_cn="舊原作").one()
    assert other.is_remake is False


def test_neither_header_is_a_stale_one():
    assert pull.unexpected_headers("Anime", ["is_remake", "original_or_remake"]) == []


# ---------------------------------------------------------------------------
# Duplicates
# ---------------------------------------------------------------------------


class _StubSession:
    def __init__(self, rows):
        self._rows = rows

    def query(self, _model):
        return self

    def all(self):
        return self._rows


def test_a_remake_never_collides_with_the_anime_it_remakes():
    # A remake usually shares the earlier anime's name exactly.
    franchise = uuid.uuid4()
    rows = [
        models.Anime(system_id=uuid.uuid4(), franchise_id=franchise, airing_type="TV",
                     anime_name_en="Fruits Basket", is_remake=False),
        models.Anime(system_id=uuid.uuid4(), franchise_id=franchise, airing_type="TV",
                     anime_name_en="Fruits Basket", is_remake=True),
    ]
    assert find_duplicate_anime(_StubSession(rows)) == []
    # The mirror: the same two with one answer ARE a duplicate.
    rows[1].is_remake = False
    assert len(find_duplicate_anime(_StubSession(rows))) == 1
