"""
API integration tests for 專屬系統 Unique Systems: the note sections one game
defines for itself.

A definition is data, so what is tested here is that its rows obey it exactly
as a registry section's rows obey the registry - an unknown field or choice is
refused, Mine is each account's own, groups rename - and what only a definition
does: change under rows that already exist without losing what they hold.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.pipelines import backup, pull
from app.services.pipelines.tabs import TAB_NAMES

URL = "/api/game-note-sections"
TAB = "Game Note Section"

FORGE = [
    {"label": "Tier", "type": "choice", "options": ["Low", "High"], "group": True},
    {"label": "Cost", "type": "number"},
    {"label": "Rank", "type": "number", "personal": True},
    {"label": "Remark", "type": "textarea"},
    {"label": "Links", "type": "links"},
]


@pytest.fixture
def game(db_session):
    g = models.Game(system_id=uuid.uuid4(), game_name_en="GG1")
    db_session.add(g)
    db_session.flush()
    return g


@pytest.fixture
def other_game(db_session):
    g = models.Game(system_id=uuid.uuid4(), game_name_en="GG2")
    db_session.add(g)
    db_session.flush()
    return g


def _define(client, game, title="Ember Forging", fields=FORGE):
    r = client.post(
        URL, json={"game_id": str(game.system_id), "title": title, "fields": fields}
    )
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture
def forge(owner_client, game):
    return _define(owner_client, game)


def _keys(section):
    return {f["label"]: f["key"] for f in section["fields"]}


def _row(client, game, section, **payload):
    return client.post(
        "/api/notes",
        json={
            "owner_type": "game",
            "owner_id": str(game.system_id),
            "section": f"custom:{section['id']}",
            **payload,
        },
    )


@pytest.fixture
def blade(owner_client, game, forge):
    k = _keys(forge)
    r = _row(
        owner_client, game, forge, title="Blade",
        fields={k["Tier"]: "Low", k["Cost"]: "30", k["Remark"]: "early"},
        links=[{"text": "wiki", "url": "https://e.x/a"}],
    )
    assert r.status_code == 201, r.text
    return r.json()


def _notes(client, game):
    r = client.get(
        "/api/notes", params={"owner_type": "game", "owner_id": str(game.system_id)}
    )
    assert r.status_code == 200, r.text
    return r.json()


def _sections(client, game=None):
    params = {"owner_type": "game"}
    if game is not None:
        params["owner_id"] = str(game.system_id)
    r = client.get("/api/notes/sections", params=params)
    assert r.status_code == 200, r.text
    return r.json()


# --- The listing ------------------------------------------------------------


def test_the_section_is_listed_for_its_game_alone_after_the_gear_card(
    owner_client, game, other_game, forge
):
    listed = _sections(owner_client, game)
    at = next(i for i, s in enumerate(listed) if s["custom"])
    own = listed[at]
    assert own["key"] == f"custom:{forge['id']}"
    assert (own["label"], own["group"]) == ("Ember Forging", "unique_systems")
    assert [f["label"] for f in own["fields"]] == [
        "Name", "Tier", "Cost", "Rank", "Remark", "Links",
    ]
    assert listed[at - 1]["group"] == "gear"
    assert listed[at + 1]["group"] == "compendium"
    assert not [s for s in _sections(owner_client, other_game) if s["custom"]]
    assert not [s for s in _sections(owner_client) if s["custom"]]


def test_a_hidden_games_sections_are_404(mode_client, game, db_session, nsfw_label):
    """One client, denied the label, on one game before and after it carries it."""
    client = mode_client("normal", denials=("nsfw",))
    section = _define(client, game)
    params = {"owner_type": "game", "owner_id": str(game.system_id)}
    assert len([s for s in _sections(client, game) if s["custom"]]) == 1

    db_session.add(
        models.MediaContentLabel(
            system_id=uuid.uuid4(), media_id=game.system_id, label_id=nsfw_label.system_id
        )
    )
    db_session.flush()
    assert client.get("/api/notes/sections", params=params).status_code == 404
    assert client.get(URL, params={"game_id": str(game.system_id)}).status_code == 404
    assert _patch(client, section, title="T").status_code == 404
    assert client.delete(f"{URL}/{section['id']}").status_code == 404


# --- Rows obey the definition -----------------------------------------------


def test_a_row_is_stored_and_read_back(owner_client, game, forge, blade):
    k = _keys(forge)
    [row] = _notes(owner_client, game)
    assert row["title"] == "Blade"
    assert row["fields"] == {k["Tier"]: "Low", k["Cost"]: "30", k["Remark"]: "early"}
    assert row["links"][0]["url"] == "https://e.x/a"


def test_what_the_section_does_not_hold_is_refused(
    owner_client, game, other_game, forge
):
    k = _keys(forge)
    # The same call that succeeds in `blade`, so each refusal is its own.
    assert _row(owner_client, game, forge, title="Ok").status_code == 201
    assert _row(owner_client, game, forge, title="X", fields={"nope": "1"}).status_code == 422
    assert (
        _row(owner_client, game, forge, title="X", fields={k["Tier"]: "Mid"}).status_code
        == 422
    )
    assert _row(owner_client, game, forge).status_code == 422
    assert _row(owner_client, other_game, forge, title="X").status_code == 422
    ghost = {"id": str(uuid.uuid4())}
    assert _row(owner_client, game, ghost, title="X").status_code == 400


def test_mine_is_each_accounts_own(owner_client, game, forge, blade, db_session):
    k = _keys(forge)
    marked = owner_client.put(
        f"/api/notes/{blade['system_id']}/mark", json={"values": {k["Rank"]: "5"}}
    )
    assert marked.status_code == 200, marked.text
    assert marked.json()["fields"][k["Rank"]] == "5"
    refused = owner_client.put(
        f"/api/notes/{blade['system_id']}/mark", json={"values": {k["Cost"]: "5"}}
    )
    assert refused.status_code == 422
    stored = db_session.get(models.Note, uuid.UUID(blade["system_id"]))
    assert k["Rank"] not in stored.fields


def test_a_group_renames_and_rows_reorder(owner_client, game):
    section = _define(
        owner_client, game, "Bonds", [{"label": "Side", "type": "text", "group": True}]
    )
    side = _keys(section)["Side"]
    ids = [
        _row(owner_client, game, section, title=t, fields={side: g}).json()["system_id"]
        for t, g in (("A", "North"), ("B", "South"), ("C", "North"))
    ]
    body = {
        "owner_type": "game",
        "owner_id": str(game.system_id),
        "section": f"custom:{section['id']}",
    }
    r = owner_client.post(
        "/api/notes/rename-group", json={**body, "from": "North", "to": "Upper"}
    )
    assert r.json() == {"renamed": 2}
    r = owner_client.patch(
        "/api/notes/reorder", json={**body, "ordered_ids": ids[::-1]}
    )
    assert r.status_code == 200, r.text
    rows = _notes(owner_client, game)
    assert [(n["title"], n["fields"][side]) for n in rows] == [
        ("C", "Upper"), ("B", "South"), ("A", "Upper"),
    ]


# --- Changing a definition under its rows -----------------------------------


def _patch(client, section, fields=None, **body):
    if fields is not None:
        body["fields"] = fields
    return client.patch(f"{URL}/{section['id']}", json=body)


def test_a_renamed_field_keeps_its_values(owner_client, game, forge, blade):
    fields = [{**f, "label": "Price"} if f["label"] == "Cost" else f for f in forge["fields"]]
    assert _patch(owner_client, forge, fields).status_code == 200
    [row] = _notes(owner_client, game)
    assert row["fields"][_keys(forge)["Cost"]] == "30"


@pytest.mark.parametrize("left_out", [True, False])
def test_a_removed_field_hides_and_comes_back_after_an_edit(
    owner_client, game, forge, blade, left_out
):
    """Removed by flag or by leaving it out, then the row is edited while the
    field is gone - the edit must neither fail nor drop what it cannot see."""
    k = _keys(forge)
    gone = {"Cost", "Links"}
    fields = [
        {**f, "removed": f["label"] in gone}
        for f in forge["fields"]
        if not (left_out and f["label"] in gone)
    ]
    assert _patch(owner_client, forge, fields).status_code == 200
    [row] = _notes(owner_client, game)
    assert k["Cost"] not in row["fields"] and row["links"] is None
    own = next(s for s in _sections(owner_client, game) if s["custom"])
    assert not gone & {f["label"] for f in own["fields"]}

    edited = owner_client.patch(
        f"/api/notes/{blade['system_id']}",
        json={"title": "Blade II", "fields": {k["Tier"]: "High"}, "links": None},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["fields"] == {k["Tier"]: "High"}

    assert _patch(owner_client, forge, forge["fields"]).status_code == 200
    [row] = _notes(owner_client, game)
    assert row["fields"] == {k["Tier"]: "High", k["Cost"]: "30"}
    assert row["links"][0]["url"] == "https://e.x/a"


def test_a_choice_taken_off_the_list_does_not_block_the_row(
    owner_client, game, forge, blade
):
    k = _keys(forge)
    fields = [
        {**f, "options": ["High"]} if f["label"] == "Tier" else f for f in forge["fields"]
    ]
    assert _patch(owner_client, forge, fields).status_code == 200
    url = f"/api/notes/{blade['system_id']}"
    kept = owner_client.patch(url, json={"title": "B", "fields": {k["Tier"]: "Low"}})
    assert kept.status_code == 200, kept.text
    changed = owner_client.patch(url, json={"fields": {k["Tier"]: "Mid"}})
    assert changed.status_code == 422


@pytest.mark.parametrize(
    "fields",
    [
        [{"label": " "}],
        [{"label": "Name"}],
        [{"label": "A"}, {"label": "a"}],
        [{"label": "A", "type": "date"}],
        [{"label": "A", "type": "choice", "options": [" "]}],
        [{"label": "A", "type": "links"}, {"label": "B", "type": "links"}],
        [{"label": "A", "type": "links", "personal": True}],
        [{"label": "A", "group": True, "personal": True}],
        [{"label": "A", "type": "number", "group": True}],
        [{"label": "A", "group": True}, {"label": "B", "group": True}],
        [{"key": "f_unknown", "label": "A"}],
    ],
)
def test_a_bad_definition_is_refused(owner_client, game, fields):
    r = owner_client.post(
        URL, json={"game_id": str(game.system_id), "title": "T", "fields": fields}
    )
    assert r.status_code == 422, r.text


def test_mine_and_links_are_fixed_once_made(owner_client, forge):
    for label, change in (
        ("Rank", {"personal": False}),
        ("Links", {"type": "text"}),
        ("Cost", {"type": "links"}),
    ):
        fields = [{**f, **change} if f["label"] == label else f for f in forge["fields"]]
        assert _patch(owner_client, forge, fields).status_code == 422
    # The same field may change between the types that all store text.
    fields = [{**f, "type": "text"} if f["label"] == "Cost" else f for f in forge["fields"]]
    assert _patch(owner_client, forge, fields).status_code == 200


# --- Sections as a set ------------------------------------------------------


def test_sections_reorder_and_a_delete_takes_only_its_own_rows(
    owner_client, game, forge, blade, db_session
):
    bonds = _define(owner_client, game, "Bonds", [])
    assert _row(owner_client, game, bonds, title="Ally").status_code == 201
    mark = {"values": {_keys(forge)["Rank"]: "2"}}
    owner_client.put(f"/api/notes/{blade['system_id']}/mark", json=mark)

    order = {"game_id": str(game.system_id), "ordered_ids": [bonds["id"], forge["id"]]}
    assert owner_client.patch(f"{URL}/reorder", json=order).status_code == 200
    listed = owner_client.get(URL, params={"game_id": str(game.system_id)}).json()
    assert [(s["title"], s["row_count"]) for s in listed] == [
        ("Bonds", 1), ("Ember Forging", 1),
    ]
    order["ordered_ids"] = [forge["id"], forge["id"]]
    assert owner_client.patch(f"{URL}/reorder", json=order).status_code == 400

    assert owner_client.delete(f"{URL}/{forge['id']}").status_code == 204
    assert [n["title"] for n in _notes(owner_client, game)] == ["Ally"]
    assert db_session.query(models.NoteMark).count() == 0


def test_only_a_game_has_them(owner_client, sample_anime):
    r = owner_client.post(
        URL, json={"game_id": str(sample_anime.system_id), "title": "T"}
    )
    assert r.status_code == 422


def test_without_manage_catalog_a_viewer_reads_and_marks_but_never_defines(
    owner_client, user_client, game, forge, blade
):
    own = [s for s in _sections(user_client, game) if s["custom"]]
    assert len(own) == 1 and len(_notes(user_client, game)) == 1
    rank = {"values": {_keys(forge)["Rank"]: "9"}}
    assert (
        user_client.put(f"/api/notes/{blade['system_id']}/mark", json=rank).status_code
        == 200
    )
    params = {"game_id": str(game.system_id)}
    assert user_client.get(URL, params=params).status_code == 401
    assert user_client.post(URL, json={**params, "title": "T"}).status_code == 401
    assert _patch(user_client, forge, title="T").status_code == 401
    assert user_client.delete(f"{URL}/{forge['id']}").status_code == 401
    assert _row(user_client, game, forge, title="X").status_code == 401


# --- Elsewhere --------------------------------------------------------------


def test_merging_games_moves_the_section_with_its_rows(
    owner_client, game, other_game, forge, blade, db_session
):
    kept = _define(owner_client, other_game, "Bonds", [])
    r = owner_client.post(
        f"/api/game/{other_game.system_id}/merge", json={"source_id": str(game.system_id)}
    )
    assert r.status_code == 200, r.text
    db_session.expire_all()
    listed = owner_client.get(URL, params={"game_id": str(other_game.system_id)}).json()
    assert [s["id"] for s in listed] == [kept["id"], forge["id"]]
    assert [n["title"] for n in _notes(owner_client, other_game)] == ["Blade"]


def test_it_travels_by_the_sheet(owner_client, game, forge, blade, db_session, monkeypatch):
    assert TAB_NAMES.index("Media") < TAB_NAMES.index(TAB) < TAB_NAMES.index("Note")
    written = {}
    monkeypatch.setattr(
        backup, "bulk_overwrite_sheet", lambda tab, m: written.update({tab: m}) or True
    )
    backup.execute_backup(db_session)
    monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: written[tab])
    assert owner_client.delete(f"{URL}/{forge['id']}").status_code == 204
    assert _notes(owner_client, game) == []

    pull.execute_pull_specific(db_session, TAB)
    pull.execute_pull_specific(db_session, "Note")
    db_session.expire_all()
    listed = owner_client.get(URL, params={"game_id": str(game.system_id)}).json()
    assert [(s["id"], s["fields"]) for s in listed] == [(forge["id"], forge["fields"])]
    [row] = _notes(owner_client, game)
    assert row["fields"] == blade["fields"]
