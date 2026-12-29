"""
API integration tests for 天賦 Talents: a nestable list whose groups nest too.

A group is a path stored on the top-level row ("攻擊系 > 蓄力系"), so what is
new beside 地理 Geography is that the path is stored one way however it was
typed, and that renaming a group carries every group inside it. The row that
only LOOKS nested ("攻擊系列") is present in the rename test, so a green says
the rename follows the path and not the text.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import pytest

from app import models

SECTION = "talents"


@pytest.fixture
def game(db_session):
    g = models.Game(game_name_en="Lies of P")
    db_session.add(g)
    db_session.flush()
    return g


def _entry(client, game, **payload):
    return client.post(
        "/api/notes",
        json={
            "owner_type": "game",
            "owner_id": str(game.system_id),
            "section": SECTION,
            **payload,
        },
    )


def _groups(client, game):
    rows = client.get(
        "/api/notes", params={"owner_type": "game", "owner_id": str(game.system_id)}
    ).json()
    return {r["title"]: r["kind"] for r in rows if r["section"] == SECTION}


def test_a_group_path_is_stored_one_way_on_post_and_patch(owner_client, game):
    row = _entry(owner_client, game, title="蓄力強化", kind="攻擊系>蓄力系")
    assert row.status_code == 201, row.text
    assert row.json()["kind"] == "攻擊系 > 蓄力系"
    patched = owner_client.patch(
        f"/api/notes/{row.json()['system_id']}", json={"kind": "生存系＞ 回血 >"}
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["kind"] == "生存系 > 回血"


def test_another_section_keeps_its_type_as_typed(owner_client, game):
    row = _entry(owner_client, game, section="skills", title="Parry", kind="a>b")
    assert row.json()["kind"] == "a>b"


def test_a_talent_nests_and_a_nested_one_takes_no_group(owner_client, game):
    root = _entry(owner_client, game, title="蓄力強化", kind="攻擊系").json()
    child = _entry(
        owner_client, game, title="蓄力連段", content="先點", parent_id=root["system_id"]
    )
    assert child.status_code == 201, child.text
    refused = _entry(
        owner_client, game, title="X", kind="攻擊系", parent_id=root["system_id"]
    )
    assert refused.status_code == 422


def test_renaming_a_group_renames_the_groups_inside_it(owner_client, game):
    for title, kind in {
        "own": "攻擊系",
        "inner": "攻擊系 > 蓄力系",
        "deep": "攻擊系 > 蓄力系 > 重擊",
        "lookalike": "攻擊系列",
        "other": "生存系 > 攻擊系",
    }.items():
        assert _entry(owner_client, game, title=title, kind=kind).status_code == 201

    def rename(old, new):
        r = owner_client.post(
            "/api/notes/rename-group",
            json={
                "owner_type": "game",
                "owner_id": str(game.system_id),
                "section": SECTION,
                "from": old,
                "to": new,
            },
        )
        return r

    assert rename("攻擊系", "進攻").json() == {"renamed": 3}
    assert _groups(owner_client, game) == {
        "own": "進攻",
        "inner": "進攻 > 蓄力系",
        "deep": "進攻 > 蓄力系 > 重擊",
        "lookalike": "攻擊系列",
        "other": "生存系 > 攻擊系",
    }
    assert rename("進攻 > 蓄力系", "進攻>蓄力").json() == {"renamed": 2}
    assert _groups(owner_client, game)["deep"] == "進攻 > 蓄力 > 重擊"
    assert rename("進攻", " > ").status_code == 422
