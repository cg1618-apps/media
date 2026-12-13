"""
API integration tests for /api/game-choice - one shared choice graph per game.

A graph is ITEMS - a block (start, part or ending), a choice or a condition,
all one shape - joined by plain CONNECTIONS. Items sit in the main story or
in one named GROUP, and a connection never leaves its group. Each user holds
personal marks (done, and a note) on items.

Reads are gated on seeing the game, the way notes are; every write needs
manage.catalog, the way relations do. A save points into the graph through its
`choice_node` field, which the notes API validates against the save's own game.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.rbac.permissions import PERM_SELF_PERSONAL_NOTES
from app.services.rbac.seed import default_user_permissions
from tests.api.conftest import make_viewer

ROUTE = "/api/game-choice"


@pytest.fixture
def db(db_session):
    return db_session


@pytest.fixture
def a_game(db):
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Branching Game")
    db.add(game)
    db.flush()
    return game


@pytest.fixture
def other_game(db):
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Another Game")
    db.add(game)
    db.flush()
    return game


def _item(
    db, game, title="A point", type="block", kind="part", sort_index=0,
    content=None, group=None,
):
    node = models.GameChoiceNode(
        system_id=uuid.uuid4(),
        game_id=game.system_id,
        group_id=group.system_id if group is not None else None,
        type=type,
        kind=kind if type == "block" else None,
        title=title,
        content=content,
        sort_index=sort_index,
    )
    db.add(node)
    db.flush()
    return node


def _connect(db, game, from_node, to_node, sort_index=0):
    edge = models.GameChoiceEdge(
        system_id=uuid.uuid4(),
        game_id=game.system_id,
        from_node_id=from_node.system_id,
        to_node_id=to_node.system_id,
        sort_index=sort_index,
    )
    db.add(edge)
    db.flush()
    return edge


def _group(db, game, name="Side quest", sort_index=0):
    group = models.GameChoiceGroup(
        system_id=uuid.uuid4(), game_id=game.system_id, name=name,
        sort_index=sort_index,
    )
    db.add(group)
    db.flush()
    return group


def _arrows(db, game):
    """Every connection of the game as (from title, to title)."""
    db.expire_all()
    titles = {
        n.system_id: n.title
        for n in db.query(models.GameChoiceNode).filter_by(game_id=game.system_id)
    }
    return {
        (titles[e.from_node_id], titles[e.to_node_id])
        for e in db.query(models.GameChoiceEdge).filter_by(game_id=game.system_id)
    }


def _titles(db, game):
    db.expire_all()
    return {
        n.title
        for n in db.query(models.GameChoiceNode).filter_by(game_id=game.system_id)
    }


def _by_title(db, game, title):
    return (
        db.query(models.GameChoiceNode)
        .filter_by(game_id=game.system_id, title=title)
        .one()
    )


@pytest.fixture
def start_node(db, a_game):
    """The item every refusal test needs: a write with nothing to refuse
    would pass for the wrong reason."""
    return _item(db, a_game, "Prologue", kind="start")


@pytest.fixture
def ending_node(db, a_game):
    return _item(db, a_game, "Good End", kind="ending", sort_index=1)


@pytest.fixture
def a_choice(db, a_game):
    return _item(db, a_game, "Spare him", type="choice", sort_index=2)


@pytest.fixture
def a_story(db, a_game, start_node, a_choice, ending_node):
    """Prologue -> Spare him -> Good End: a block, a choice and a block."""
    into = _connect(db, a_game, start_node, a_choice)
    out = _connect(db, a_game, a_choice, ending_node)
    return into, out


@pytest.fixture
def a_group(db, a_game):
    return _group(db, a_game, "Side quest")


@pytest.fixture
def chain(db, a_game):
    """A(start) -> B -> C, the shape most rewiring tests act on."""
    a = _item(db, a_game, "A", kind="start", sort_index=0)
    b = _item(db, a_game, "B", sort_index=1)
    c = _item(db, a_game, "C", sort_index=2)
    _connect(db, a_game, a, b)
    _connect(db, a_game, b, c)
    return a, b, c


def _graph(http, game):
    return http.get(f"{ROUTE}/graph", params={"game_id": str(game.system_id)})


# ---------------------------------------------------------------------------
# Reading the graph
# ---------------------------------------------------------------------------


def test_the_graph_returns_groups_items_and_connections_in_order(
    client, db, a_game, start_node, a_choice, ending_node, a_story, a_group
):
    later = _group(db, a_game, "Later quest", sort_index=4)
    in_group = _item(db, a_game, "Side", type="condition", sort_index=9, group=a_group)
    res = _graph(client, a_game)
    assert res.status_code == 200, res.text
    body = res.json()
    assert [g["name"] for g in body["groups"]] == ["Side quest", "Later quest"]
    assert body["groups"][0] == {
        "id": str(a_group.system_id),
        "game_id": str(a_game.system_id),
        "name": "Side quest",
        "sort_index": 0,
    }
    assert [n["title"] for n in body["nodes"]] == [
        "Prologue", "Good End", "Spare him", "Side",
    ]
    assert body["nodes"][0] == {
        "id": str(start_node.system_id),
        "game_id": str(a_game.system_id),
        "group_id": None,
        "type": "block",
        "kind": "start",
        "title": "Prologue",
        "content": None,
        "sort_index": 0,
    }
    side = body["nodes"][3]
    assert (side["type"], side["kind"], side["group_id"]) == (
        "condition", None, str(a_group.system_id),
    )
    into, _ = a_story
    assert body["edges"][0] == {
        "id": str(into.system_id),
        "game_id": str(a_game.system_id),
        "from_node_id": str(start_node.system_id),
        "to_node_id": str(a_choice.system_id),
        "sort_index": 0,
    }
    assert len(body["edges"]) == 2
    assert later.system_id and in_group.system_id


def test_the_graph_holds_only_its_own_game(
    client, db, a_game, other_game, start_node
):
    _item(db, other_game, "Elsewhere")
    _group(db, other_game, "Their quest")
    body = _graph(client, a_game).json()
    assert [n["title"] for n in body["nodes"]] == ["Prologue"]
    assert body["groups"] == []


def test_an_empty_graph_is_four_empty_lists(client, a_game):
    res = _graph(client, a_game)
    assert res.status_code == 200
    assert res.json() == {"groups": [], "nodes": [], "edges": [], "marks": []}


def test_a_missing_game_is_404(client):
    res = client.get(f"{ROUTE}/graph", params={"game_id": str(uuid.uuid4())})
    assert res.status_code == 404


def _hide(db, game, label):
    db.add(
        models.MediaContentLabel(
            system_id=uuid.uuid4(), media_id=game.system_id, label_id=label.system_id
        )
    )
    db.flush()


def test_a_hidden_game_answers_as_a_missing_one(
    db, a_game, start_node, a_group, nsfw_label, catalog_writer
):
    _hide(db, a_game, nsfw_label)
    writer = catalog_writer()

    assert _graph(writer, a_game).status_code == 404
    assert writer.get(f"{ROUTE}/nodes/{start_node.system_id}/tree").status_code == 404
    # Writing to it answers the same way, even holding manage.catalog.
    res = writer.post(
        f"{ROUTE}/nodes", json={"game_id": str(a_game.system_id), "title": "X"}
    )
    assert res.status_code == 404
    res = writer.patch(f"{ROUTE}/nodes/{start_node.system_id}", json={"title": "Y"})
    assert res.status_code == 404
    res = writer.post(f"{ROUTE}/nodes/{start_node.system_id}/next", json={"title": "Z"})
    assert res.status_code == 404
    res = writer.post(
        f"{ROUTE}/groups", json={"game_id": str(a_game.system_id), "name": "G"}
    )
    assert res.status_code == 404
    res = writer.patch(f"{ROUTE}/groups/{a_group.system_id}", json={"name": "H"})
    assert res.status_code == 404
    db.expire_all()
    assert db.query(models.GameChoiceNode).count() == 1
    assert db.query(models.GameChoiceGroup).count() == 1
    assert db.get(models.GameChoiceNode, start_node.system_id).title == "Prologue"


def test_the_same_writer_reaches_an_unlabelled_game(
    a_game, start_node, a_group, catalog_writer
):
    """The mirror of the hidden case: the 404 above is the label's doing."""
    writer = catalog_writer()
    assert _graph(writer, a_game).status_code == 200
    assert writer.get(f"{ROUTE}/nodes/{start_node.system_id}/tree").status_code == 200
    res = writer.patch(f"{ROUTE}/nodes/{start_node.system_id}", json={"title": "Y"})
    assert res.status_code == 200, res.text
    res = writer.post(f"{ROUTE}/nodes/{start_node.system_id}/next", json={"title": "Z"})
    assert res.status_code == 201, res.text
    res = writer.patch(f"{ROUTE}/groups/{a_group.system_id}", json={"name": "H"})
    assert res.status_code == 200, res.text


def test_a_non_game_entry_has_no_graph(client, owner_client, sample_anime):
    res = client.get(f"{ROUTE}/graph", params={"game_id": str(sample_anime.system_id)})
    assert res.status_code == 422
    res = owner_client.post(
        f"{ROUTE}/nodes",
        json={"game_id": str(sample_anime.system_id), "kind": "start", "title": "X"},
    )
    assert res.status_code == 422
    res = owner_client.post(
        f"{ROUTE}/groups",
        json={"game_id": str(sample_anime.system_id), "name": "X"},
    )
    assert res.status_code == 422


def test_an_h_game_owns_a_graph(owner_client, db):
    entry = models.HGame(h_game_name_cn="分歧")
    db.add(entry)
    db.flush()
    res = owner_client.post(
        f"{ROUTE}/nodes",
        json={"game_id": str(entry.system_id), "kind": "start", "title": "開始"},
    )
    assert res.status_code == 201, res.text
    res = owner_client.post(
        f"{ROUTE}/groups", json={"game_id": str(entry.system_id), "name": "支線"}
    )
    assert res.status_code == 201, res.text


def test_a_plain_user_may_read_the_graph(user_client, a_game, start_node):
    res = _graph(user_client, a_game)
    assert res.status_code == 200
    assert len(res.json()["nodes"]) == 1


# ---------------------------------------------------------------------------
# The tree of an item
# ---------------------------------------------------------------------------


def test_the_tree_is_the_item_first_then_what_only_it_reaches(
    client, db, a_game, chain
):
    a, b, c = chain
    d = _item(db, a_game, "D", type="choice", sort_index=3)
    shared = _item(db, a_game, "Shared", sort_index=4)
    _connect(db, a_game, c, d)
    _connect(db, a_game, b, shared)
    _connect(db, a_game, a, shared)
    # A loop back to the start does not drag the ancestor in.
    _connect(db, a_game, d, a)

    res = client.get(f"{ROUTE}/nodes/{c.system_id}/tree")
    assert res.status_code == 200, res.text
    assert res.json() == {"node_ids": [str(c.system_id), str(d.system_id)]}

    res = client.get(f"{ROUTE}/nodes/{b.system_id}/tree")
    assert res.json()["node_ids"] == [
        str(b.system_id), str(c.system_id), str(d.system_id),
    ]


def test_the_tree_is_read_within_the_items_group(client, db, a_game, a_group):
    """The group's own start is its root - the main story's start is not."""
    _item(db, a_game, "Main start", kind="start")
    g_start = _item(db, a_game, "G start", kind="start", group=a_group)
    g_mid = _item(db, a_game, "G mid", sort_index=1, group=a_group)
    g_end = _item(db, a_game, "G end", kind="ending", sort_index=2, group=a_group)
    _connect(db, a_game, g_start, g_mid)
    _connect(db, a_game, g_mid, g_end)
    res = client.get(f"{ROUTE}/nodes/{g_mid.system_id}/tree")
    assert res.json()["node_ids"] == [str(g_mid.system_id), str(g_end.system_id)]


def test_the_tree_of_a_missing_item_is_404(client):
    assert client.get(f"{ROUTE}/nodes/{uuid.uuid4()}/tree").status_code == 404
    assert client.get(f"{ROUTE}/nodes/not-a-uuid/tree").status_code == 404


# ---------------------------------------------------------------------------
# Items: type, and kind only on a block
# ---------------------------------------------------------------------------


def _create(http, game, **body):
    payload = {"game_id": str(game.system_id)}
    for key, value in body.items():
        payload[key] = str(value) if isinstance(value, uuid.UUID) else value
    return http.post(f"{ROUTE}/nodes", json=payload)


def test_creating_an_item(owner_client, db, a_game):
    res = _create(
        owner_client, a_game, type="block", kind="start", title="  Prologue  ",
        content="Read the letter",
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["type"] == "block"
    assert body["kind"] == "start"
    assert body["title"] == "Prologue"
    assert body["content"] == "Read the letter"
    assert body["group_id"] is None
    row = db.get(models.GameChoiceNode, uuid.UUID(body["id"]))
    assert (row.game_id, row.type, row.kind) == (a_game.system_id, "block", "start")


@pytest.mark.parametrize("item_type", ["block", "choice", "condition"])
def test_every_item_type_is_accepted(owner_client, a_game, item_type):
    res = _create(owner_client, a_game, type=item_type, title="X")
    assert res.status_code == 201, res.text
    assert res.json()["type"] == item_type


def test_an_item_defaults_to_a_part_block(owner_client, a_game):
    res = _create(owner_client, a_game, title="X")
    assert res.status_code == 201, res.text
    assert (res.json()["type"], res.json()["kind"]) == ("block", "part")


@pytest.mark.parametrize("kind", ["start", "part", "ending"])
def test_every_block_kind_is_accepted(owner_client, a_game, kind):
    res = _create(owner_client, a_game, type="block", kind=kind, title="X")
    assert res.status_code == 201, res.text
    assert res.json()["kind"] == kind


@pytest.mark.parametrize("item_type", ["choice", "condition"])
def test_a_choice_or_condition_sent_with_a_kind_stores_none(
    owner_client, db, a_game, item_type
):
    res = _create(owner_client, a_game, type=item_type, kind="ending", title="X")
    assert res.status_code == 201, res.text
    assert res.json()["kind"] is None
    assert db.get(models.GameChoiceNode, uuid.UUID(res.json()["id"])).kind is None


@pytest.mark.parametrize("item_type", ["", "Block", "link", "scene", "option"])
def test_an_unknown_type_is_refused(owner_client, db, a_game, item_type):
    res = _create(owner_client, a_game, type=item_type, title="X")
    assert res.status_code == 422
    assert db.query(models.GameChoiceNode).count() == 0


@pytest.mark.parametrize("kind", ["route", "Start", "choice", "scene"])
def test_an_unknown_block_kind_is_refused(owner_client, db, a_game, kind):
    res = _create(owner_client, a_game, type="block", kind=kind, title="X")
    assert res.status_code == 422
    assert db.query(models.GameChoiceNode).count() == 0


@pytest.mark.parametrize("title", ["", "   ", None])
def test_an_item_needs_a_title(owner_client, db, a_game, title):
    res = _create(owner_client, a_game, title=title)
    assert res.status_code == 422
    assert db.query(models.GameChoiceNode).count() == 0


def test_a_new_item_goes_after_every_item_unless_given_an_order(
    owner_client, db, a_game, start_node, a_choice
):
    res = _create(owner_client, a_game, title="Next")
    assert res.json()["sort_index"] == a_choice.sort_index + 1
    res = _create(owner_client, a_game, title="Placed", sort_index=7)
    assert res.json()["sort_index"] == 7


def test_an_item_may_be_created_in_a_group_of_its_game(
    owner_client, a_game, a_group
):
    res = _create(owner_client, a_game, title="Side", group_id=a_group.system_id)
    assert res.status_code == 201, res.text
    assert res.json()["group_id"] == str(a_group.system_id)


def test_an_item_in_another_games_group_or_a_missing_one_is_refused(
    owner_client, db, a_game, other_game
):
    """The mirror is the test above: the same call with the game's own group."""
    theirs = _group(db, other_game, "Theirs")
    res = _create(owner_client, a_game, title="Side", group_id=theirs.system_id)
    assert res.status_code == 422
    res = _create(owner_client, a_game, title="Side", group_id=uuid.uuid4())
    assert res.status_code == 422
    assert db.query(models.GameChoiceNode).count() == 0


def test_patching_an_item_changes_only_what_it_names(owner_client, db, start_node):
    res = owner_client.patch(
        f"{ROUTE}/nodes/{start_node.system_id}",
        json={"content": "  The letter  ", "sort_index": 4},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert (body["title"], body["type"], body["kind"]) == ("Prologue", "block", "start")
    assert (body["content"], body["sort_index"]) == ("The letter", 4)


def test_turning_a_block_into_a_choice_drops_its_kind_and_back_gives_part(
    owner_client, db, start_node
):
    url = f"{ROUTE}/nodes/{start_node.system_id}"
    res = owner_client.patch(url, json={"type": "choice"})
    assert res.status_code == 200, res.text
    assert (res.json()["type"], res.json()["kind"]) == ("choice", None)

    # A kind sent to a choice is not stored either.
    res = owner_client.patch(url, json={"kind": "ending"})
    assert res.status_code == 200, res.text
    assert res.json()["kind"] is None

    res = owner_client.patch(url, json={"type": "block"})
    assert res.status_code == 200, res.text
    assert (res.json()["type"], res.json()["kind"]) == ("block", "part")

    res = owner_client.patch(url, json={"type": "condition"})
    res = owner_client.patch(url, json={"type": "block", "kind": "ending"})
    assert (res.json()["type"], res.json()["kind"]) == ("block", "ending")
    db.expire_all()
    row = db.get(models.GameChoiceNode, start_node.system_id)
    assert (row.type, row.kind) == ("block", "ending")


def test_a_blocks_kind_may_be_patched(owner_client, ending_node):
    res = owner_client.patch(
        f"{ROUTE}/nodes/{ending_node.system_id}", json={"kind": "start"}
    )
    assert res.status_code == 200, res.text
    assert res.json()["kind"] == "start"


@pytest.mark.parametrize(
    "body", [{"title": "  "}, {"kind": "choice"}, {"type": "link"}, {"title": None}]
)
def test_patching_an_item_to_a_bad_value_is_refused(owner_client, db, start_node, body):
    res = owner_client.patch(f"{ROUTE}/nodes/{start_node.system_id}", json=body)
    assert res.status_code == 422
    db.expire_all()
    row = db.get(models.GameChoiceNode, start_node.system_id)
    assert (row.title, row.type, row.kind) == ("Prologue", "block", "start")


def test_patching_never_moves_an_item_to_another_group(
    owner_client, db, start_node, a_group
):
    res = owner_client.patch(
        f"{ROUTE}/nodes/{start_node.system_id}",
        json={"group_id": str(a_group.system_id), "title": "Moved?"},
    )
    assert res.status_code == 200, res.text
    assert res.json()["group_id"] is None


def test_patching_a_missing_item_is_404(owner_client):
    res = owner_client.patch(f"{ROUTE}/nodes/{uuid.uuid4()}", json={"title": "X"})
    assert res.status_code == 404
    res = owner_client.patch(f"{ROUTE}/nodes/not-a-uuid", json={"title": "X"})
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# Groups
# ---------------------------------------------------------------------------


def test_creating_groups_puts_each_after_the_last(owner_client, db, a_game):
    first = owner_client.post(
        f"{ROUTE}/groups", json={"game_id": str(a_game.system_id), "name": "  One  "}
    )
    assert first.status_code == 201, first.text
    assert first.json()["name"] == "One"
    assert first.json()["sort_index"] == 0
    second = owner_client.post(
        f"{ROUTE}/groups", json={"game_id": str(a_game.system_id), "name": "Two"}
    )
    assert second.json()["sort_index"] == 1
    placed = owner_client.post(
        f"{ROUTE}/groups",
        json={"game_id": str(a_game.system_id), "name": "Three", "sort_index": 9},
    )
    assert placed.json()["sort_index"] == 9
    assert [g["name"] for g in _graph(owner_client, a_game).json()["groups"]] == [
        "One", "Two", "Three",
    ]


@pytest.mark.parametrize("name", ["", "   ", None])
def test_a_group_needs_a_name(owner_client, db, a_game, name):
    res = owner_client.post(
        f"{ROUTE}/groups", json={"game_id": str(a_game.system_id), "name": name}
    )
    assert res.status_code == 422
    assert db.query(models.GameChoiceGroup).count() == 0


def test_renaming_and_reordering_a_group(owner_client, db, a_group):
    url = f"{ROUTE}/groups/{a_group.system_id}"
    res = owner_client.patch(url, json={"name": "Renamed"})
    assert res.status_code == 200, res.text
    assert (res.json()["name"], res.json()["sort_index"]) == ("Renamed", 0)
    res = owner_client.patch(url, json={"sort_index": 3})
    assert (res.json()["name"], res.json()["sort_index"]) == ("Renamed", 3)
    res = owner_client.patch(url, json={"name": "  "})
    assert res.status_code == 422
    db.expire_all()
    assert db.get(models.GameChoiceGroup, a_group.system_id).name == "Renamed"


def test_a_missing_group_is_404(owner_client):
    for gid in (uuid.uuid4(), "not-a-uuid"):
        assert owner_client.patch(f"{ROUTE}/groups/{gid}", json={"name": "X"}).status_code == 404
        assert owner_client.delete(f"{ROUTE}/groups/{gid}").status_code == 404


def test_deleting_a_group_deletes_its_items_and_clears_saves_on_them(
    owner_client, db, a_game, owner_user, plain_user, start_node, a_group
):
    """The main story's item and another group's item, each with a save, are
    what make "only this group's" bite."""
    other_group = _group(db, a_game, "Other quest", sort_index=1)
    g1 = _item(db, a_game, "G1", kind="start", group=a_group)
    g2 = _item(db, a_game, "G2", type="choice", group=a_group)
    kept = _item(db, a_game, "Kept", group=other_group)
    _connect(db, a_game, g1, g2)
    mark = models.GameChoiceMark(
        user_id=plain_user.id, game_id=a_game.system_id, node_id=g2.system_id,
        done=True,
    )
    db.add(mark)
    saves = {}
    for locator, node in (("1", g2), ("2", start_node), ("3", kept)):
        saves[node.title] = models.Note(
            system_id=uuid.uuid4(), media_id=a_game.system_id,
            author_id=owner_user.id, section="saves", locator=locator,
            kind="regular", fields={"based_on": "x", "choice_node": str(node.system_id)},
        )
    db.add_all(saves.values())
    db.flush()
    mark_id = mark.system_id

    res = owner_client.delete(f"{ROUTE}/groups/{a_group.system_id}")
    assert res.status_code == 204, res.text

    db.expire_all()
    assert db.get(models.GameChoiceGroup, a_group.system_id) is None
    assert _titles(db, a_game) == {"Prologue", "Kept"}
    assert db.query(models.GameChoiceEdge).count() == 0
    assert db.get(models.GameChoiceMark, mark_id) is None
    assert db.get(models.Note, saves["G2"].system_id).fields == {"based_on": "x"}
    assert db.get(models.Note, saves["Prologue"].system_id).fields["choice_node"] == str(
        start_node.system_id
    )
    assert db.get(models.Note, saves["Kept"].system_id).fields["choice_node"] == str(
        kept.system_id
    )


# ---------------------------------------------------------------------------
# Add next, insert after / before
# ---------------------------------------------------------------------------


def test_adding_next_creates_a_connected_item_after_the_others(
    owner_client, db, a_game, chain
):
    a, b, c = chain
    side = _item(db, a_game, "Side", sort_index=3)
    _connect(db, a_game, b, side, sort_index=4)
    res = owner_client.post(
        f"{ROUTE}/nodes/{b.system_id}/next",
        json={"type": "choice", "kind": "ending", "title": "Spare him"},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert (body["type"], body["kind"], body["group_id"]) == ("choice", None, None)
    assert ("B", "Spare him") in _arrows(db, a_game)
    edge = (
        db.query(models.GameChoiceEdge)
        .filter_by(from_node_id=b.system_id, to_node_id=uuid.UUID(body["id"]))
        .one()
    )
    assert edge.sort_index == 5


def test_the_next_item_goes_in_its_parents_group(owner_client, db, a_game, a_group):
    parent = _item(db, a_game, "G1", group=a_group)
    res = owner_client.post(f"{ROUTE}/nodes/{parent.system_id}/next", json={"title": "G2"})
    assert res.status_code == 201, res.text
    assert res.json()["group_id"] == str(a_group.system_id)
    assert res.json()["kind"] == "part"


@pytest.mark.parametrize("body", [{"title": ""}, {"title": "X", "type": "scene"}, {"title": "X", "kind": "route"}])
def test_adding_next_validates_the_item(owner_client, db, a_game, chain, body):
    _, b, _ = chain
    res = owner_client.post(f"{ROUTE}/nodes/{b.system_id}/next", json=body)
    assert res.status_code == 422
    assert _titles(db, a_game) == {"A", "B", "C"}
    assert _arrows(db, a_game) == {("A", "B"), ("B", "C")}


def test_adding_next_to_a_missing_item_is_404(owner_client):
    res = owner_client.post(f"{ROUTE}/nodes/{uuid.uuid4()}/next", json={"title": "X"})
    assert res.status_code == 404


def _insert(http, node, **body):
    return http.post(f"{ROUTE}/nodes/{node.system_id}/insert", json=body)


def test_inserting_after_takes_over_every_connection_out(
    owner_client, db, a_game, chain
):
    """A -> B and A -> C becomes A -> D -> B and C."""
    a, b, c = chain
    _connect(db, a_game, a, c, sort_index=1)
    res = _insert(owner_client, a, position="after", type="condition", title="D")
    assert res.status_code == 201, res.text
    assert res.json()["type"] == "condition"
    assert _arrows(db, a_game) == {("A", "D"), ("D", "B"), ("D", "C"), ("B", "C")}
    d = uuid.UUID(res.json()["id"])
    order = [
        e.to_node_id
        for e in db.query(models.GameChoiceEdge)
        .filter_by(from_node_id=d)
        .order_by(models.GameChoiceEdge.sort_index)
    ]
    assert order == [b.system_id, c.system_id]


def test_inserting_after_an_item_with_nothing_after_it(owner_client, db, a_game, chain):
    _, _, c = chain
    res = _insert(owner_client, c, position="after", title="D")
    assert res.status_code == 201, res.text
    assert _arrows(db, a_game) == {("A", "B"), ("B", "C"), ("C", "D")}


def test_inserting_before_takes_every_connection_into_the_item(
    owner_client, db, a_game, chain
):
    a, b, c = chain
    x = _item(db, a_game, "X", sort_index=5)
    _connect(db, a_game, x, b)
    res = _insert(owner_client, b, position="before", type="choice", title="D")
    assert res.status_code == 201, res.text
    assert _arrows(db, a_game) == {("A", "D"), ("X", "D"), ("D", "B"), ("B", "C")}


def test_an_inserted_item_goes_in_the_items_group_after_every_item(
    owner_client, db, a_game, a_group
):
    g1 = _item(db, a_game, "G1", group=a_group, sort_index=3)
    res = _insert(owner_client, g1, position="before", title="G0")
    assert res.status_code == 201, res.text
    assert res.json()["group_id"] == str(a_group.system_id)
    assert res.json()["sort_index"] == 4


@pytest.mark.parametrize("position", [None, "", "next", "After"])
def test_inserting_needs_after_or_before(owner_client, db, a_game, chain, position):
    _, b, _ = chain
    res = _insert(owner_client, b, position=position, title="D")
    assert res.status_code == 422
    assert _titles(db, a_game) == {"A", "B", "C"}


def test_inserting_needs_a_title_and_a_known_type(owner_client, db, a_game, chain):
    _, b, _ = chain
    assert _insert(owner_client, b, position="after", title=" ").status_code == 422
    assert _insert(owner_client, b, position="after", title="D", type="x").status_code == 422
    assert _arrows(db, a_game) == {("A", "B"), ("B", "C")}


def test_inserting_beside_a_missing_item_is_404(owner_client):
    res = owner_client.post(
        f"{ROUTE}/nodes/{uuid.uuid4()}/insert", json={"position": "after", "title": "D"}
    )
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# Unlink
# ---------------------------------------------------------------------------


def _unlink(http, node, with_tree):
    return http.post(
        f"{ROUTE}/nodes/{node.system_id}/unlink", json={"with_tree": with_tree}
    )


def test_unlinking_alone_joins_the_neighbours(owner_client, db, a_game, chain):
    _, b, _ = chain
    res = _unlink(owner_client, b, with_tree=False)
    assert res.status_code == 204, res.text
    assert _arrows(db, a_game) == {("A", "C")}
    assert _titles(db, a_game) == {"A", "B", "C"}


def test_unlinking_alone_with_two_next_items_deletes_its_entrances(
    owner_client, db, a_game, chain
):
    _, b, _ = chain
    d = _item(db, a_game, "D", sort_index=3)
    _connect(db, a_game, b, d)
    res = _unlink(owner_client, b, with_tree=False)
    assert res.status_code == 204
    assert _arrows(db, a_game) == set()


def test_unlinking_alone_an_item_that_leads_nowhere_deletes_its_entrances(
    owner_client, db, a_game, chain
):
    _, _, c = chain
    assert _unlink(owner_client, c, with_tree=False).status_code == 204
    assert _arrows(db, a_game) == {("A", "B")}


def test_unlinking_alone_never_makes_a_self_loop(owner_client, db, a_game, chain):
    """C -> B -> C: joining would connect C to itself, so that one goes."""
    _, b, c = chain
    _connect(db, a_game, c, b)
    assert _unlink(owner_client, b, with_tree=False).status_code == 204
    assert _arrows(db, a_game) == {("A", "C")}


def test_unlinking_alone_never_duplicates_a_connection(owner_client, db, a_game, chain):
    a, _, c = chain
    _connect(db, a_game, a, c, sort_index=1)
    assert _unlink(owner_client, chain[1], with_tree=False).status_code == 204
    assert _arrows(db, a_game) == {("A", "C")}
    assert (
        db.query(models.GameChoiceEdge)
        .filter_by(from_node_id=a.system_id, to_node_id=c.system_id)
        .count()
        == 1
    )


@pytest.fixture
def looped(db, a_game, chain):
    """
    A -> B -> C -> B, Z(start) -> B, B -> S and A -> S. B's tree is {B, C}:
    the loop back into B is the tree's own, Z is a second way in from
    outside, and S is shared, so it is outside the tree though B leads to it.
    """
    a, b, c = chain
    z = _item(db, a_game, "Z", kind="start", sort_index=3)
    s = _item(db, a_game, "S", sort_index=4)
    _connect(db, a_game, c, b)
    _connect(db, a_game, z, b)
    _connect(db, a_game, b, s, sort_index=1)
    _connect(db, a_game, a, s, sort_index=1)
    return a, b, c, z, s


def test_unlinking_with_the_tree_cuts_only_the_ways_in_from_outside(
    owner_client, db, a_game, looped
):
    _, b, *_ = looped
    res = _unlink(owner_client, b, with_tree=True)
    assert res.status_code == 204, res.text
    assert _arrows(db, a_game) == {("B", "C"), ("C", "B"), ("B", "S"), ("A", "S")}
    assert _titles(db, a_game) == {"A", "B", "C", "Z", "S"}


def test_unlinking_defaults_to_the_tree(owner_client, db, a_game, looped):
    _, b, *_ = looped
    res = owner_client.post(f"{ROUTE}/nodes/{b.system_id}/unlink", json={})
    assert res.status_code == 204
    assert ("A", "B") not in _arrows(db, a_game)
    assert ("C", "B") in _arrows(db, a_game)


def test_unlinking_a_missing_item_is_404(owner_client):
    res = owner_client.post(f"{ROUTE}/nodes/{uuid.uuid4()}/unlink", json={})
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# Link
# ---------------------------------------------------------------------------


def _link(http, node, target, **body):
    return http.post(
        f"{ROUTE}/nodes/{node.system_id}/link",
        json={"to_node_id": str(target.system_id), **body},
    )


def test_linking_with_keep_adds_one_connection_and_changes_nothing_else(
    owner_client, db, a_game, chain
):
    a, _, c = chain
    res = _link(owner_client, c, a, keep=True)
    assert res.status_code == 204, res.text
    assert _arrows(db, a_game) == {("A", "B"), ("B", "C"), ("A", "C")}


def test_linking_with_keep_onto_an_existing_connection_is_409(
    owner_client, db, a_game, chain
):
    """The connection A -> B exists, so there is something to refuse; the
    mirror is the test above, on a pair not yet connected."""
    a, b, _ = chain
    res = _link(owner_client, b, a, keep=True)
    assert res.status_code == 409
    assert _arrows(db, a_game) == {("A", "B"), ("B", "C")}


def test_linking_with_keep_may_close_a_loop(owner_client, db, a_game, chain):
    _, b, c = chain
    assert _link(owner_client, b, c, keep=True).status_code == 204
    assert ("C", "B") in _arrows(db, a_game)


def test_linking_alone_moves_the_item_and_joins_its_old_neighbours(
    owner_client, db, a_game, chain
):
    _, b, _ = chain
    x = _item(db, a_game, "X", sort_index=3)
    res = _link(owner_client, b, x, with_tree=False)
    assert res.status_code == 204, res.text
    assert _arrows(db, a_game) == {("A", "C"), ("X", "B")}


def test_linking_with_the_tree_moves_it_and_what_follows(
    owner_client, db, a_game, chain
):
    _, b, _ = chain
    x = _item(db, a_game, "X", sort_index=3)
    res = _link(owner_client, b, x, with_tree=True)
    assert res.status_code == 204, res.text
    assert _arrows(db, a_game) == {("B", "C"), ("X", "B")}


def test_linking_defaults_to_the_tree(owner_client, db, a_game, chain):
    _, b, _ = chain
    x = _item(db, a_game, "X", sort_index=3)
    assert _link(owner_client, b, x).status_code == 204
    assert _arrows(db, a_game) == {("B", "C"), ("X", "B")}


def test_linking_with_the_tree_under_its_own_tree_is_refused(
    owner_client, db, a_game, chain
):
    _, b, c = chain
    res = _link(owner_client, b, c, with_tree=True)
    assert res.status_code == 422
    assert _arrows(db, a_game) == {("A", "B"), ("B", "C")}


def test_linking_alone_under_what_followed_it_is_allowed(
    owner_client, db, a_game, chain
):
    """The mirror of the refusal above, with the same target: alone, B is
    taken out first (A -> C), so C has a way in."""
    _, b, c = chain
    res = _link(owner_client, b, c, with_tree=False)
    assert res.status_code == 204, res.text
    assert _arrows(db, a_game) == {("A", "C"), ("C", "B")}


@pytest.mark.parametrize("keep", [False, True])
def test_linking_an_item_under_itself_is_refused(owner_client, db, a_game, chain, keep):
    _, b, _ = chain
    res = _link(owner_client, b, b, keep=keep, with_tree=False)
    assert res.status_code == 422
    assert _arrows(db, a_game) == {("A", "B"), ("B", "C")}


@pytest.mark.parametrize("keep", [False, True])
def test_linking_across_groups_is_refused(owner_client, db, a_game, chain, a_group, keep):
    """A target exists in the other group, so there is something to refuse;
    the mirror is a target in the same group, which links."""
    _, b, _ = chain
    g = _item(db, a_game, "G", group=a_group)
    g_next = _item(db, a_game, "G next", group=a_group)
    res = _link(owner_client, b, g, keep=keep)
    assert res.status_code == 422
    res = _link(owner_client, g, b, keep=keep)
    assert res.status_code == 422
    assert _arrows(db, a_game) == {("A", "B"), ("B", "C")}

    res = _link(owner_client, g_next, g, keep=keep)
    assert res.status_code == 204, res.text
    assert ("G", "G next") in _arrows(db, a_game)


def test_linking_under_another_games_item_or_a_missing_one_is_refused(
    owner_client, db, a_game, other_game, chain
):
    _, b, _ = chain
    foreign = _item(db, other_game, "Elsewhere")
    assert _link(owner_client, b, foreign).status_code == 422
    res = owner_client.post(
        f"{ROUTE}/nodes/{b.system_id}/link", json={"to_node_id": str(uuid.uuid4())}
    )
    assert res.status_code == 422
    assert _arrows(db, a_game) == {("A", "B"), ("B", "C")}


def test_linking_a_missing_item_is_404(owner_client, chain):
    a, _, _ = chain
    res = owner_client.post(
        f"{ROUTE}/nodes/{uuid.uuid4()}/link", json={"to_node_id": str(a.system_id)}
    )
    assert res.status_code == 404


# ---------------------------------------------------------------------------
# Connections
# ---------------------------------------------------------------------------


def _post_edge(http, game, from_node, to_node, **extra):
    return http.post(
        f"{ROUTE}/edges",
        json={
            "game_id": str(game.system_id),
            "from_node_id": str(from_node.system_id),
            "to_node_id": str(to_node.system_id),
            **extra,
        },
    )


def test_creating_a_connection(owner_client, db, a_game, chain):
    a, b, c = chain
    _connect(db, a_game, a, c, sort_index=3)
    x = _item(db, a_game, "X", type="condition", sort_index=3)
    res = _post_edge(owner_client, a_game, a, x)
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["from_node_id"] == str(a.system_id)
    assert body["to_node_id"] == str(x.system_id)
    assert body["game_id"] == str(a_game.system_id)
    assert body["sort_index"] == 4
    assert set(body) == {"id", "game_id", "from_node_id", "to_node_id", "sort_index"}


def test_connections_may_rejoin_and_cycle(owner_client, db, a_game, chain):
    a, b, c = chain
    assert _post_edge(owner_client, a_game, a, c).status_code == 201
    assert _post_edge(owner_client, a_game, c, a).status_code == 201
    assert _post_edge(owner_client, a_game, c, b, sort_index=8).json()["sort_index"] == 8


def test_a_duplicate_connection_is_409(owner_client, db, a_game, chain):
    """A -> B already exists; the reverse B -> A is new and allowed."""
    a, b, _ = chain
    assert _post_edge(owner_client, a_game, a, b).status_code == 409
    assert _post_edge(owner_client, a_game, b, a).status_code == 201
    assert db.query(models.GameChoiceEdge).count() == 3


def test_a_connection_to_itself_is_refused(owner_client, db, a_game, chain):
    _, b, _ = chain
    assert _post_edge(owner_client, a_game, b, b).status_code == 422
    assert db.query(models.GameChoiceEdge).count() == 2


def test_a_connection_across_groups_is_refused(owner_client, db, a_game, a_group, chain):
    """The mirror is the same call between two items of the group."""
    _, b, _ = chain
    g1 = _item(db, a_game, "G1", group=a_group)
    g2 = _item(db, a_game, "G2", group=a_group)
    other = _group(db, a_game, "Other")
    o1 = _item(db, a_game, "O1", group=other)
    assert _post_edge(owner_client, a_game, b, g1).status_code == 422
    assert _post_edge(owner_client, a_game, g1, b).status_code == 422
    assert _post_edge(owner_client, a_game, g1, o1).status_code == 422
    assert db.query(models.GameChoiceEdge).count() == 2
    assert _post_edge(owner_client, a_game, g1, g2).status_code == 201


def test_a_connection_to_another_games_item_is_refused(
    owner_client, db, a_game, other_game, chain
):
    a, _, _ = chain
    foreign = _item(db, other_game, "Elsewhere")
    foreign_2 = _item(db, other_game, "Elsewhere 2")
    assert _post_edge(owner_client, a_game, a, foreign).status_code == 422
    assert _post_edge(owner_client, a_game, foreign, a).status_code == 422
    # Both ends of another game, sent under this game's id.
    assert _post_edge(owner_client, a_game, foreign, foreign_2).status_code == 422
    assert db.query(models.GameChoiceEdge).count() == 2


def test_a_connection_to_a_missing_item_is_refused(owner_client, a_game, chain):
    a, _, _ = chain
    res = owner_client.post(
        f"{ROUTE}/edges",
        json={
            "game_id": str(a_game.system_id),
            "from_node_id": str(a.system_id),
            "to_node_id": str(uuid.uuid4()),
        },
    )
    assert res.status_code == 422


def test_disconnecting_keeps_the_items(owner_client, db, a_game, a_story):
    into, _ = a_story
    res = owner_client.delete(f"{ROUTE}/edges/{into.system_id}")
    assert res.status_code == 204
    assert _arrows(db, a_game) == {("Spare him", "Good End")}
    assert _titles(db, a_game) == {"Prologue", "Spare him", "Good End"}


def test_a_missing_connection_is_404(owner_client):
    assert owner_client.delete(f"{ROUTE}/edges/{uuid.uuid4()}").status_code == 404
    assert owner_client.delete(f"{ROUTE}/edges/not-a-uuid").status_code == 404


# ---------------------------------------------------------------------------
# Deleting an item
# ---------------------------------------------------------------------------


def test_deleting_alone_joins_the_neighbours(owner_client, db, a_game, chain):
    _, b, _ = chain
    res = owner_client.delete(f"{ROUTE}/nodes/{b.system_id}")
    assert res.status_code == 204
    assert _titles(db, a_game) == {"A", "C"}
    assert _arrows(db, a_game) == {("A", "C")}


def test_deleting_alone_with_two_next_items_joins_nothing(
    owner_client, db, a_game, chain
):
    _, b, _ = chain
    d = _item(db, a_game, "D", sort_index=3)
    _connect(db, a_game, b, d)
    assert owner_client.delete(f"{ROUTE}/nodes/{b.system_id}").status_code == 204
    assert _titles(db, a_game) == {"A", "C", "D"}
    assert _arrows(db, a_game) == set()


def test_deleting_with_the_tree_deletes_it_and_joins_nothing(
    owner_client, db, a_game, looped
):
    """B's tree is {B, C}; Z, the ancestor A and the shared S stay."""
    _, b, *_ = looped
    res = owner_client.delete(
        f"{ROUTE}/nodes/{b.system_id}", params={"with_tree": "true"}
    )
    assert res.status_code == 204, res.text
    assert _titles(db, a_game) == {"A", "Z", "S"}
    assert _arrows(db, a_game) == {("A", "S")}


def test_deleting_clears_the_saves_on_it_and_keeps_their_other_fields(
    owner_client, db, a_game, owner_user, chain
):
    a, b, c = chain

    def save(locator, node):
        note = models.Note(
            system_id=uuid.uuid4(), media_id=a_game.system_id,
            author_id=owner_user.id, section="saves", locator=locator,
            kind="regular",
            fields={"based_on": "2", "choice_node": str(node.system_id)},
        )
        db.add(note)
        return note

    on_b, on_c, on_a = save("1", b), save("2", c), save("3", a)
    db.flush()

    assert owner_client.delete(
        f"{ROUTE}/nodes/{b.system_id}", params={"with_tree": "true"}
    ).status_code == 204

    db.expire_all()
    assert db.get(models.Note, on_b.system_id).fields == {"based_on": "2"}
    assert db.get(models.Note, on_c.system_id).fields == {"based_on": "2"}
    assert db.get(models.Note, on_b.system_id).locator == "1"
    assert db.get(models.Note, on_a.system_id).fields == {
        "based_on": "2", "choice_node": str(a.system_id),
    }


def test_deleting_the_game_takes_its_whole_graph(
    owner_client, db, a_game, a_story, a_group, plain_user, a_choice
):
    g1 = _item(db, a_game, "G1", group=a_group)
    g2 = _item(db, a_game, "G2", group=a_group)
    _connect(db, a_game, g1, g2)
    _connect(db, a_game, g2, g1)
    db.add(models.GameChoiceMark(
        user_id=plain_user.id, game_id=a_game.system_id, node_id=a_choice.system_id,
        done=True,
    ))
    db.flush()
    game_id = a_game.system_id

    res = owner_client.delete(f"/api/game/{game_id}")
    assert res.status_code == 200, res.text

    db.expire_all()
    for model in (
        models.GameChoiceGroup, models.GameChoiceNode, models.GameChoiceEdge,
        models.GameChoiceMark,
    ):
        assert db.query(model).filter_by(game_id=game_id).count() == 0, model


def test_deleting_a_missing_item_is_404(owner_client):
    assert owner_client.delete(f"{ROUTE}/nodes/{uuid.uuid4()}").status_code == 404
    assert owner_client.delete(f"{ROUTE}/nodes/not-a-uuid").status_code == 404


def test_deleting_items_connections_and_groups_writes_no_data_history(
    owner_client, db, a_game, a_story, a_group, chain
):
    """Data History records groups, media entries and entities only: an
    item, a connection and a choice group deleted here write nothing."""
    into, _ = a_story
    _item(db, a_game, "G", group=a_group)
    assert owner_client.delete(f"{ROUTE}/edges/{into.system_id}").status_code == 204
    assert owner_client.delete(f"{ROUTE}/nodes/{chain[1].system_id}").status_code == 204
    assert owner_client.delete(
        f"{ROUTE}/nodes/{chain[0].system_id}", params={"with_tree": "true"}
    ).status_code == 204
    assert owner_client.delete(f"{ROUTE}/groups/{a_group.system_id}").status_code == 204
    assert db.query(models.DeletedRecord).count() == 0


# ---------------------------------------------------------------------------
# The write gate
# ---------------------------------------------------------------------------


def _every_write(game, start_node, a_choice, ending_node, a_story, group, group_item):
    """One call per write route, each naming rows that exist when it runs -
    in this order, since the allowed run applies each before the next."""
    into, _ = a_story
    return [
        ("post", f"{ROUTE}/groups", {"game_id": str(game.system_id), "name": "New"}),
        ("patch", f"{ROUTE}/groups/{group.system_id}", {"name": "Renamed"}),
        ("post", f"{ROUTE}/nodes", {"game_id": str(game.system_id), "title": "New"}),
        ("patch", f"{ROUTE}/nodes/{start_node.system_id}", {"title": "Renamed"}),
        ("post", f"{ROUTE}/nodes/{ending_node.system_id}/next", {"title": "Then"}),
        (
            "post",
            f"{ROUTE}/nodes/{start_node.system_id}/insert",
            {"position": "after", "title": "Between"},
        ),
        (
            "post",
            f"{ROUTE}/edges",
            {
                "game_id": str(game.system_id),
                "from_node_id": str(ending_node.system_id),
                "to_node_id": str(start_node.system_id),
            },
        ),
        (
            "post",
            f"{ROUTE}/nodes/{ending_node.system_id}/link",
            {"to_node_id": str(start_node.system_id), "keep": True},
        ),
        ("delete", f"{ROUTE}/edges/{into.system_id}", None),
        ("post", f"{ROUTE}/nodes/{a_choice.system_id}/unlink", {"with_tree": False}),
        ("delete", f"{ROUTE}/nodes/{group_item.system_id}", None),
        ("delete", f"{ROUTE}/nodes/{ending_node.system_id}?with_tree=true", None),
        ("delete", f"{ROUTE}/groups/{group.system_id}", None),
    ]


EXPECTED_ALLOWED = [201, 200, 201, 200, 201, 201, 201, 204, 204, 204, 204, 204, 204]


def _call(http, method, url, body):
    if body is None:
        return getattr(http, method)(url)
    return getattr(http, method)(url, json=body)


@pytest.fixture
def group_item(db, a_game, a_group):
    return _item(db, a_game, "In the group", group=a_group)


@pytest.mark.parametrize("who", ["user_client", "client"])
def test_every_write_is_refused_without_manage_catalog(
    request, db, who, a_game, start_node, a_choice, ending_node, a_story,
    a_group, group_item,
):
    """The graph already holds a group, four items and two connections, so
    every refusal has something to refuse - an empty graph would let a broken
    gate pass."""
    http = request.getfixturevalue(who)
    calls = _every_write(
        a_game, start_node, a_choice, ending_node, a_story, a_group, group_item
    )
    for method, url, body in calls:
        res = _call(http, method, url, body)
        assert res.status_code == 401, (method, url, res.status_code)

    assert _titles(db, a_game) == {"Prologue", "Spare him", "Good End", "In the group"}
    assert _arrows(db, a_game) == {("Prologue", "Spare him"), ("Spare him", "Good End")}
    assert [g.name for g in db.query(models.GameChoiceGroup)] == ["Side quest"]


def test_every_write_is_allowed_with_manage_catalog(
    owner_client, db, a_game, start_node, a_choice, ending_node, a_story,
    a_group, group_item,
):
    """The mirror of the refusal, with the same rows."""
    calls = _every_write(
        a_game, start_node, a_choice, ending_node, a_story, a_group, group_item
    )
    assert len(calls) == len(EXPECTED_ALLOWED)
    for (method, url, body), status in zip(calls, EXPECTED_ALLOWED):
        res = _call(owner_client, method, url, body)
        assert res.status_code == status, (method, url, res.text)


# ---------------------------------------------------------------------------
# A save sits on an item
# ---------------------------------------------------------------------------


def _save(game, **fields):
    return {
        "owner_type": "game",
        "owner_id": str(game.system_id),
        "section": "saves",
        "locator": "1",
        "kind": "regular",
        "fields": fields,
    }


@pytest.mark.parametrize("fixture", ["start_node", "a_choice", "group_item"])
def test_a_save_may_name_any_item_of_its_own_game(request, user_client, fixture, a_game):
    # A plain `user`: saves are personal.
    node = request.getfixturevalue(fixture)
    res = user_client.post(
        "/api/notes", json=_save(a_game, choice_node=str(node.system_id))
    )
    assert res.status_code == 201, res.text
    assert res.json()["fields"]["choice_node"] == str(node.system_id)


def test_a_save_naming_another_games_item_is_refused(
    user_client, db, a_game, other_game
):
    foreign = _item(db, other_game, "Elsewhere")
    res = user_client.post(
        "/api/notes", json=_save(a_game, choice_node=str(foreign.system_id))
    )
    assert res.status_code == 422
    assert db.query(models.Note).filter_by(section="saves").count() == 0


@pytest.mark.parametrize("value", ["not-a-uuid", "UUID"])
def test_a_save_naming_no_item_is_refused(user_client, db, a_game, value):
    bad = str(uuid.uuid4()) if value == "UUID" else value
    res = user_client.post("/api/notes", json=_save(a_game, choice_node=bad))
    assert res.status_code == 422


def test_a_save_can_move_off_an_item_and_onto_another(
    user_client, db, a_game, other_game, start_node, ending_node
):
    res = user_client.post(
        "/api/notes", json=_save(a_game, choice_node=str(start_node.system_id))
    )
    note_id = res.json()["system_id"]

    res = user_client.patch(
        f"/api/notes/{note_id}",
        json={"fields": {"choice_node": str(ending_node.system_id)}},
    )
    assert res.status_code == 200, res.text
    assert res.json()["fields"]["choice_node"] == str(ending_node.system_id)

    foreign = _item(db, other_game, "Elsewhere")
    res = user_client.patch(
        f"/api/notes/{note_id}",
        json={"fields": {"choice_node": str(foreign.system_id)}},
    )
    assert res.status_code == 422

    for blank in ("", None):
        res = user_client.patch(
            f"/api/notes/{note_id}", json={"fields": {"choice_node": blank}}
        )
        assert res.status_code == 200, res.text
        assert not res.json()["fields"].get("choice_node")


def test_the_saves_section_publishes_the_choice_node_field(client):
    res = client.get("/api/notes/sections", params={"owner_type": "game"})
    assert res.status_code == 200, res.text
    saves = next(s for s in res.json() if s["key"] == "saves")
    field = next(f for f in saves["fields"] if f["key"] == "choice_node")
    assert field["label"] == "At node"
    assert field["type"] == "choice_node"
    assert field["column"] is None


def test_a_choice_node_is_stored_canonical_and_cleared_with_its_item(
    user_client, owner_client, db, a_game, ending_node
):
    padded = f"  {str(ending_node.system_id).upper()} "
    res = user_client.post("/api/notes", json=_save(a_game, choice_node=padded))
    assert res.status_code == 201, res.text
    note_id = uuid.UUID(res.json()["system_id"])
    assert res.json()["fields"]["choice_node"] == str(ending_node.system_id)

    res = owner_client.delete(f"{ROUTE}/nodes/{ending_node.system_id}")
    assert res.status_code == 204
    db.expire_all()
    assert "choice_node" not in (db.get(models.Note, note_id).fields or {})


@pytest.mark.parametrize("blank", ["", "  ", None])
def test_a_blank_choice_node_removes_the_key(user_client, a_game, start_node, blank):
    res = user_client.post(
        "/api/notes",
        json=_save(a_game, based_on="2", choice_node=str(start_node.system_id)),
    )
    note_id = res.json()["system_id"]
    res = user_client.patch(
        f"/api/notes/{note_id}",
        json={"fields": {"based_on": "2", "choice_node": blank}},
    )
    assert res.status_code == 200, res.text
    assert res.json()["fields"] == {"based_on": "2"}


def test_an_unrelated_edit_of_a_save_with_a_dangling_link_succeeds(
    user_client, db, a_game, plain_user
):
    """The item it names is missing on this machine - a Pull that brought the
    save but not the graph. Renaming the save must not 422 over it."""
    dangling = str(uuid.uuid4())
    save = models.Note(
        system_id=uuid.uuid4(),
        media_id=a_game.system_id,
        author_id=plain_user.id,
        section="saves",
        locator="1",
        kind="regular",
        fields={"choice_node": dangling},
    )
    db.add(save)
    db.flush()

    res = user_client.patch(f"/api/notes/{save.system_id}", json={"title": "Renamed"})
    assert res.status_code == 200, res.text
    assert res.json()["title"] == "Renamed"
    assert res.json()["fields"]["choice_node"] == dangling

    # Sending the same stored value back is not a change either.
    res = user_client.patch(
        f"/api/notes/{save.system_id}", json={"fields": {"choice_node": dangling}}
    )
    assert res.status_code == 200, res.text

    # Setting a dangling link is still refused.
    res = user_client.patch(
        f"/api/notes/{save.system_id}",
        json={"fields": {"choice_node": str(uuid.uuid4())}},
    )
    assert res.status_code == 422


# ---------------------------------------------------------------------------
# Personal marks: done, and a note, per user per item
# ---------------------------------------------------------------------------


def _mark(db, user, game, node, done=True, note=None):
    row = models.GameChoiceMark(
        system_id=uuid.uuid4(),
        user_id=user.id,
        game_id=game.system_id,
        node_id=node.system_id,
        done=done,
        note=note,
    )
    db.add(row)
    db.flush()
    return row


def _put_mark(http, node, done=True, note=None):
    return http.put(
        f"{ROUTE}/nodes/{node.system_id}/mark", json={"done": done, "note": note}
    )


@pytest.fixture
def no_notes_client(db, client):
    """A signed-in account holding every default permission but
    self.personal_notes - the one the mark gate asks for."""
    return make_viewer(
        db,
        client,
        "nonotes",
        default_user_permissions() - {PERM_SELF_PERSONAL_NOTES},
    )


@pytest.mark.parametrize("item_type", ["block", "choice", "condition"])
def test_any_type_of_item_may_be_marked_done_with_a_note(
    user_client, db, a_game, plain_user, item_type
):
    node = _item(db, a_game, "Marked", type=item_type)
    res = _put_mark(user_client, node, note="  took the left door ")
    assert res.status_code == 200, res.text
    body = res.json()
    assert set(body) == {"id", "node_id", "done", "note"}
    assert body["node_id"] == str(node.system_id)
    assert body["done"] is True
    assert body["note"] == "took the left door"
    row = db.get(models.GameChoiceMark, uuid.UUID(body["id"]))
    assert (row.user_id, row.game_id) == (plain_user.id, a_game.system_id)


def test_marking_twice_updates_the_one_row(user_client, db, a_choice):
    first = _put_mark(user_client, a_choice, done=True)
    second = _put_mark(user_client, a_choice, done=False, note="maybe later")
    assert second.status_code == 200, second.text
    assert first.json()["id"] == second.json()["id"]
    assert second.json()["done"] is False
    assert second.json()["note"] == "maybe later"
    assert db.query(models.GameChoiceMark).count() == 1


@pytest.mark.parametrize("note", [None, "", "   "])
def test_an_empty_mark_removes_the_row(user_client, db, start_node, note):
    _put_mark(user_client, start_node, note="x")
    assert db.query(models.GameChoiceMark).count() == 1
    res = _put_mark(user_client, start_node, done=False, note=note)
    assert res.status_code == 200, res.text
    assert res.json() == {
        "id": None,
        "node_id": str(start_node.system_id),
        "done": False,
        "note": None,
    }
    assert db.query(models.GameChoiceMark).count() == 0


def test_an_empty_mark_on_an_unmarked_item_is_a_no_op(user_client, db, a_choice):
    res = _put_mark(user_client, a_choice, done=False)
    assert res.status_code == 200
    assert res.json()["id"] is None
    assert res.json()["node_id"] == str(a_choice.system_id)
    assert db.query(models.GameChoiceMark).count() == 0


def test_marking_a_missing_item_is_404(user_client):
    body = {"done": True, "note": None}
    assert user_client.put(f"{ROUTE}/nodes/{uuid.uuid4()}/mark", json=body).status_code == 404
    assert user_client.put(f"{ROUTE}/nodes/not-a-uuid/mark", json=body).status_code == 404


def test_marking_is_refused_for_a_guest(client, db, start_node, a_choice):
    assert _put_mark(client, start_node, note="x").status_code == 401
    assert _put_mark(client, a_choice, note="x").status_code == 401
    assert db.query(models.GameChoiceMark).count() == 0


def test_marking_is_refused_without_self_personal_notes(
    no_notes_client, db, start_node, a_choice
):
    assert _put_mark(no_notes_client, start_node, note="x").status_code == 401
    assert _put_mark(no_notes_client, a_choice, note="x").status_code == 401
    assert db.query(models.GameChoiceMark).count() == 0


def test_marking_does_not_need_manage_catalog(user_client, db, start_node, a_choice):
    """The mirror of both refusals: a plain `user` holds self.personal_notes
    and not manage.catalog, and marks the same items."""
    assert _put_mark(user_client, start_node).status_code == 200
    assert _put_mark(user_client, a_choice).status_code == 200
    assert db.query(models.GameChoiceMark).count() == 2


def test_an_admin_may_mark(owner_client, db, start_node, owner_user):
    res = _put_mark(owner_client, start_node, note="mine")
    assert res.status_code == 200, res.text
    assert db.query(models.GameChoiceMark).one().user_id == owner_user.id


def test_marking_on_a_hidden_game_is_404(
    db, a_game, start_node, a_choice, nsfw_label, catalog_writer
):
    _hide(db, a_game, nsfw_label)
    writer = catalog_writer(extra={PERM_SELF_PERSONAL_NOTES})
    assert _put_mark(writer, start_node).status_code == 404
    assert _put_mark(writer, a_choice).status_code == 404
    assert db.query(models.GameChoiceMark).count() == 0


def test_the_graph_carries_only_the_viewers_own_marks(
    db, a_game, plain_user, client, user_client, start_node, a_choice,
):
    # Two ordinary accounts, both holding self.personal_notes, both with
    # marks on the same graph - so "only mine" has something to leave out.
    other_client = make_viewer(db, client, "othermarker", default_user_permissions())
    other = db.query(models.User).filter_by(username="othermarker").one()
    mine = _mark(db, plain_user, a_game, start_node, note="mine")
    theirs = _mark(db, other, a_game, start_node, note="theirs")
    their_choice = _mark(db, other, a_game, a_choice, done=False, note="later")
    params = {"game_id": str(a_game.system_id)}

    as_user = user_client.get(f"{ROUTE}/graph", params=params).json()["marks"]
    assert as_user == [
        {
            "id": str(mine.system_id),
            "node_id": str(start_node.system_id),
            "done": True,
            "note": "mine",
        }
    ]
    as_other = other_client.get(f"{ROUTE}/graph", params=params).json()["marks"]
    assert {m["id"] for m in as_other} == {
        str(theirs.system_id),
        str(their_choice.system_id),
    }


def test_a_viewer_without_personal_notes_sees_no_marks(
    db, a_game, owner_user, start_node, no_notes_client
):
    _mark(db, owner_user, a_game, start_node)
    res = _graph(no_notes_client, a_game)
    assert res.status_code == 200
    assert res.json()["marks"] == []


def test_a_guest_sees_no_marks(db, a_game, owner_user, start_node, client):
    _mark(db, owner_user, a_game, start_node)
    res = _graph(client, a_game)
    assert res.status_code == 200
    assert res.json()["marks"] == []


def test_deleting_an_item_takes_its_marks(
    owner_client, db, a_game, plain_user, start_node, a_choice, a_story
):
    on_choice = _mark(db, plain_user, a_game, a_choice).system_id
    kept = _mark(db, plain_user, a_game, start_node).system_id

    # Disconnecting leaves every mark alone.
    into, _ = a_story
    assert owner_client.delete(f"{ROUTE}/edges/{into.system_id}").status_code == 204
    db.expire_all()
    assert db.get(models.GameChoiceMark, on_choice) is not None

    assert owner_client.delete(f"{ROUTE}/nodes/{a_choice.system_id}").status_code == 204
    db.expire_all()
    assert db.get(models.GameChoiceMark, on_choice) is None
    assert db.get(models.GameChoiceMark, kept) is not None
