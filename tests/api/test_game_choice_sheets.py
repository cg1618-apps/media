"""
The Game Choice Group, Node, Edge and Mark tabs: a game's choice graph travels
through Backup and Pull like every other table.

Groups, items and connections keep their uuid across databases, so a save
that names an item in `fields["choice_node"]` still resolves after the round
trip. Marks are personal and file under the installation owner on Pull, the
way Game Copy rows do.

Requires PostgreSQL (the run's own database). See tests/api/conftest.py.
"""

import uuid

import pytest

from app import models
from app.services.domain.user_list import installation_owner_id
from app.services.pipelines import backup, pull
from app.services.pipelines.tabs import TAB_BY_NAME, TAB_NAMES

GROUP_TAB = "Game Choice Group"
NODE_TAB = "Game Choice Node"
EDGE_TAB = "Game Choice Edge"
MARK_TAB = "Game Choice Mark"


@pytest.fixture
def db(db_session):
    return db_session


@pytest.fixture
def sheets(monkeypatch):
    def _install(tabs):
        monkeypatch.setattr(pull, "get_all_raw_rows", lambda tab: tabs[tab])

    return _install


@pytest.fixture
def a_game(db):
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Round Trip Game")
    db.add(game)
    db.flush()
    return game


def _backed_up(db, monkeypatch):
    written = {}

    def record(tab, matrix):
        written[tab] = matrix
        return True

    monkeypatch.setattr(backup, "bulk_overwrite_sheet", record)
    backup.execute_backup(db)
    return written


def _block(db, game, title, kind="part", sort_index=0):
    node = models.GameChoiceNode(
        system_id=uuid.uuid4(), game_id=game.system_id, type="block", kind=kind,
        title=title, sort_index=sort_index,
    )
    db.add(node)
    db.flush()
    return node


def test_the_four_tabs_follow_game_copy_in_order():
    at = TAB_NAMES.index("Game Copy")
    assert TAB_NAMES[at + 1 : at + 5] == [GROUP_TAB, NODE_TAB, EDGE_TAB, MARK_TAB]
    assert TAB_BY_NAME[GROUP_TAB].model is models.GameChoiceGroup
    assert TAB_BY_NAME[NODE_TAB].model is models.GameChoiceNode
    assert TAB_BY_NAME[EDGE_TAB].model is models.GameChoiceEdge
    assert TAB_BY_NAME[MARK_TAB].model is models.GameChoiceMark


def test_groups_items_and_connections_are_plain_uuid_identity():
    for tab in (GROUP_TAB, NODE_TAB, EDGE_TAB):
        assert tab not in pull.DERIVED_IDENTITY_KEYS


def test_the_graph_round_trips_and_a_save_still_resolves(
    db, sheets, monkeypatch, a_game, owner_user
):
    group = models.GameChoiceGroup(
        system_id=uuid.uuid4(), game_id=a_game.system_id, name="Side quest",
        sort_index=2,
    )
    db.add(group)
    db.flush()
    start = models.GameChoiceNode(
        system_id=uuid.uuid4(), game_id=a_game.system_id, type="block",
        kind="start", title="Prologue", content="Read the letter", sort_index=0,
    )
    choice = models.GameChoiceNode(
        system_id=uuid.uuid4(), game_id=a_game.system_id, type="choice",
        title="Spare him", content="He remembers", sort_index=1,
    )
    end = models.GameChoiceNode(
        system_id=uuid.uuid4(), game_id=a_game.system_id, type="block",
        kind="ending", title="Good End", sort_index=2,
    )
    side = models.GameChoiceNode(
        system_id=uuid.uuid4(), game_id=a_game.system_id, group_id=group.system_id,
        type="condition", title="Affection ≥ 5", sort_index=3,
    )
    side_end = models.GameChoiceNode(
        system_id=uuid.uuid4(), game_id=a_game.system_id, group_id=group.system_id,
        type="block", kind="ending", title="Side End", sort_index=4,
    )
    db.add_all([start, choice, end, side, side_end])
    db.flush()
    for a, b, order in (
        (start, choice, 0), (choice, end, 0), (end, start, 1), (side, side_end, 0),
    ):
        db.add(models.GameChoiceEdge(
            system_id=uuid.uuid4(), game_id=a_game.system_id,
            from_node_id=a.system_id, to_node_id=b.system_id, sort_index=order,
        ))
    save = models.Note(
        system_id=uuid.uuid4(), media_id=a_game.system_id,
        author_id=owner_user.id, section="saves", locator="1", kind="regular",
        fields={"choice_node": str(side.system_id)},
    )
    db.add(save)
    db.flush()

    def group_state():
        return {
            g.system_id: (g.game_id, g.name, g.sort_index)
            for g in db.query(models.GameChoiceGroup).all()
        }

    def node_state():
        return {
            n.system_id: (
                n.game_id, n.group_id, n.type, n.kind, n.title, n.content,
                n.sort_index,
            )
            for n in db.query(models.GameChoiceNode).all()
        }

    def edge_state():
        return {
            e.system_id: (e.game_id, e.from_node_id, e.to_node_id, e.sort_index)
            for e in db.query(models.GameChoiceEdge).all()
        }

    before = (group_state(), node_state(), edge_state())
    written = _backed_up(db, monkeypatch)
    for tab, model, rows in (
        (GROUP_TAB, models.GameChoiceGroup, 1),
        (NODE_TAB, models.GameChoiceNode, 5),
        (EDGE_TAB, models.GameChoiceEdge, 4),
    ):
        assert written[tab][0] == [c.name for c in model.__table__.columns], tab
        assert len(written[tab]) == rows + 1, tab

    db.query(models.GameChoiceGroup).delete()
    db.query(models.GameChoiceNode).delete()
    db.flush()
    assert db.query(models.GameChoiceEdge).count() == 0

    sheets({tab: written[tab] for tab in (GROUP_TAB, NODE_TAB, EDGE_TAB)})
    for tab in (GROUP_TAB, NODE_TAB, EDGE_TAB):
        result = pull.execute_pull_specific(db, tab, log_action=False)
        assert result["status"] == "success", result
        assert result["rows_added"] == len(written[tab]) - 1, result

    db.expire_all()
    assert (group_state(), node_state(), edge_state()) == before
    linked = db.get(models.Note, save.system_id).fields["choice_node"]
    assert db.get(models.GameChoiceNode, uuid.UUID(linked)).title == "Affection ≥ 5"


def test_a_second_pull_updates_rather_than_duplicates(
    db, sheets, monkeypatch, a_game
):
    _block(db, a_game, "Only")
    written = _backed_up(db, monkeypatch)
    sheets({NODE_TAB: written[NODE_TAB]})

    result = pull.execute_pull_specific(db, NODE_TAB, log_action=False)

    assert result["rows_updated"] == 1
    assert result["rows_added"] == 0
    assert db.query(models.GameChoiceNode).count() == 1


def test_a_node_tab_written_before_items_had_a_type_reads_as_blocks(
    db, sheets, monkeypatch, a_game
):
    """Before items, every node row was a block and the tab carried no
    `type` or `group_id`. Its kinds are kept, and the CHECK that ties a kind
    to a block is met."""
    headers = [
        "system_id", "game_id", "kind", "title", "content", "sort_index",
        "created_at", "updated_at",
    ]
    start, end = uuid.uuid4(), uuid.uuid4()
    game = str(a_game.system_id)
    sheets({NODE_TAB: [
        headers,
        [str(start), game, "start", "Prologue", "", "0", "", ""],
        [str(end), game, "ending", "Good End", "", "1", "", ""],
    ]})

    result = pull.execute_pull_specific(db, NODE_TAB, log_action=False)

    assert result["status"] == "success", result
    assert result["rows_added"] == 2, result
    db.expire_all()
    rows = {
        n.system_id: (n.type, n.kind, n.group_id)
        for n in db.query(models.GameChoiceNode).all()
    }
    assert rows == {start: ("block", "start", None), end: ("block", "ending", None)}


def test_a_current_node_tab_keeps_each_items_type(db, sheets, monkeypatch, a_game):
    """The mirror: a tab that carries `type` is read as written, so the
    old-tab reading above is not applied to it."""
    headers = [c.name for c in models.GameChoiceNode.__table__.columns]
    choice_id = uuid.uuid4()
    row = {
        "system_id": str(choice_id),
        "game_id": str(a_game.system_id),
        "group_id": "",
        "type": "choice",
        "kind": "",
        "title": "Spare him",
        "sort_index": "0",
    }
    sheets({NODE_TAB: [headers, [row.get(h, "") for h in headers]]})

    result = pull.execute_pull_specific(db, NODE_TAB, log_action=False)

    assert result["status"] == "success", result
    db.expire_all()
    node = db.get(models.GameChoiceNode, choice_id)
    assert (node.type, node.kind) == ("choice", None)


@pytest.mark.parametrize(
    "stale",
    [("kind", "title"), ("option",), ("kind",)],
    ids=["kind-and-title", "option", "kind-only"],
)
def test_an_edge_tab_written_before_items_is_refused_whole(
    db, sheets, monkeypatch, a_game, stale
):
    """
    Such a tab's branches are now items of the node tab, so it cannot be read
    into connections. The rows name two real items - the tab would restore
    but for its headers - so the refusal is the headers' doing; the mirror is
    the current tab below, carrying the same two items.
    """
    start = _block(db, a_game, "Prologue", kind="start")
    end = _block(db, a_game, "Good End", kind="ending", sort_index=1)
    headers = ["system_id", "game_id", *stale, "from_node_id", "to_node_id",
               "sort_index", "created_at", "updated_at"]
    row = [str(uuid.uuid4()), str(a_game.system_id), *(["Spare him"] * len(stale)),
           str(start.system_id), str(end.system_id), "0", "", ""]
    if "kind" in stale:
        row[headers.index("kind")] = "link"
    sheets({EDGE_TAB: [headers, row]})

    result = pull.execute_pull_specific(db, EDGE_TAB, log_action=False)

    assert result["status"] == "error", result
    assert "backed up before" in result["message"]
    assert db.query(models.GameChoiceEdge).count() == 0


def test_a_current_edge_tab_restores(db, sheets, monkeypatch, a_game):
    start = _block(db, a_game, "Prologue", kind="start")
    end = _block(db, a_game, "Good End", kind="ending", sort_index=1)
    headers = [c.name for c in models.GameChoiceEdge.__table__.columns]
    edge_id = uuid.uuid4()
    row = {
        "system_id": str(edge_id),
        "game_id": str(a_game.system_id),
        "from_node_id": str(start.system_id),
        "to_node_id": str(end.system_id),
        "sort_index": "3",
    }
    sheets({EDGE_TAB: [headers, [row.get(h, "") for h in headers]]})

    result = pull.execute_pull_specific(db, EDGE_TAB, log_action=False)

    assert result["status"] == "success", result
    db.expire_all()
    edge = db.get(models.GameChoiceEdge, edge_id)
    assert (edge.from_node_id, edge.to_node_id, edge.sort_index) == (
        start.system_id, end.system_id, 3,
    )


def test_a_mark_restores_onto_the_installation_owner(
    db, sheets, monkeypatch, a_game, plain_user
):
    node = _block(db, a_game, "Marked")
    owner = installation_owner_id(db)
    headers = [c.name for c in models.GameChoiceMark.__table__.columns]
    row = {
        "system_id": str(uuid.uuid4()),
        # Names a user this database has never seen; it is not trusted.
        "user_id": str(uuid.uuid4()),
        "game_id": str(a_game.system_id),
        "node_id": str(node.system_id),
        "done": "TRUE",
        "note": "left door",
    }
    sheets({MARK_TAB: [headers, [row.get(h, "") for h in headers]]})

    result = pull.execute_pull_specific(db, MARK_TAB, log_action=False)

    assert result["status"] == "success", result
    mark = db.query(models.GameChoiceMark).one()
    assert mark.user_id == owner
    assert mark.node_id == node.system_id
    assert mark.done is True
    assert mark.note == "left door"


def test_a_mark_row_naming_an_edge_lands_on_the_item_of_that_uuid(
    db, sheets, monkeypatch, a_game, owner_user
):
    """
    A mark tab written while a branch was an edge carries `node_id` and
    `edge_id`, and a mark on a branch names it by edge_id. The migration gave
    the branch's item the same uuid, so that is the item the mark lands on.
    The second row marks a block by node_id, as both shapes do.
    """
    choice = models.GameChoiceNode(
        system_id=uuid.uuid4(), game_id=a_game.system_id, type="choice",
        title="Spare him", sort_index=0,
    )
    db.add(choice)
    block = _block(db, a_game, "Prologue", kind="start")
    headers = [
        "system_id", "user_id", "game_id", "node_id", "edge_id", "done", "note",
        "created_at", "updated_at",
    ]
    game = str(a_game.system_id)
    sheets({MARK_TAB: [
        headers,
        [str(uuid.uuid4()), str(owner_user.id), game, "", str(choice.system_id),
         "TRUE", "spared", "", ""],
        [str(uuid.uuid4()), str(owner_user.id), game, str(block.system_id), "",
         "FALSE", "read it", "", ""],
    ]})

    result = pull.execute_pull_specific(db, MARK_TAB, log_action=False)

    assert result["status"] == "success", result
    assert result["rows_added"] == 2, result
    db.expire_all()
    marks = {m.node_id: (m.done, m.note) for m in db.query(models.GameChoiceMark).all()}
    assert marks == {
        choice.system_id: (True, "spared"),
        block.system_id: (False, "read it"),
    }


def test_a_mark_under_a_foreign_uuid_updates_the_local_one(
    db, sheets, monkeypatch, a_game, owner_user
):
    """The same person marks the same item on both machines, under two uuids.
    Inserting the sheet's would collide with the one-mark-per-item constraint
    and roll the whole tab back, so the natural key retargets it."""
    node = _block(db, a_game, "Marked")
    owner = installation_owner_id(db)
    assert owner == owner_user.id  # a mark belongs to somebody
    local = models.GameChoiceMark(
        system_id=uuid.uuid4(), user_id=owner, game_id=a_game.system_id,
        node_id=node.system_id, done=False, note="local",
    )
    db.add(local)
    db.flush()
    local_id = local.system_id

    headers = [c.name for c in models.GameChoiceMark.__table__.columns]
    row = {
        "system_id": str(uuid.uuid4()),
        "user_id": str(owner),
        "game_id": str(a_game.system_id),
        "node_id": str(node.system_id),
        "done": "TRUE",
        "note": "from the sheet",
    }
    sheets({MARK_TAB: [headers, [row.get(h, "") for h in headers]]})

    result = pull.execute_pull_specific(db, MARK_TAB, log_action=False)

    assert result["status"] == "success", result
    marks = db.query(models.GameChoiceMark).all()
    assert len(marks) == 1
    assert marks[0].system_id == local_id
    assert marks[0].note == "from the sheet"
    assert marks[0].done is True


def test_a_whole_graph_backed_up_before_blocks_had_kinds_still_restores_its_nodes(
    db, sheets, monkeypatch, a_game
):
    """A node tab from before blocks were start/part/ending holds the old
    kinds `choice` and `scene`; both fold into `part`, as that revision did to
    stored rows, or the CHECK rolls the tab back."""
    node_headers = [
        "system_id", "game_id", "kind", "title", "content", "sort_index",
        "created_at", "updated_at",
    ]
    start, fork, scene, end = (uuid.uuid4() for _ in range(4))
    game = str(a_game.system_id)
    sheets({NODE_TAB: [
        node_headers,
        [str(start), game, "start", "Prologue", "", "0", "", ""],
        [str(fork), game, "choice", "The fork", "", "1", "", ""],
        [str(scene), game, "scene", "Rooftop", "", "2", "", ""],
        [str(end), game, "ending", "Good End", "", "3", "", ""],
    ]})

    result = pull.execute_pull_specific(db, NODE_TAB, log_action=False)
    assert result["status"] == "success", result
    assert result["rows_added"] == 4, result

    db.expire_all()
    rows = {n.system_id: (n.type, n.kind) for n in db.query(models.GameChoiceNode).all()}
    assert rows == {
        start: ("block", "start"),
        fork: ("block", "part"),
        scene: ("block", "part"),
        end: ("block", "ending"),
    }
