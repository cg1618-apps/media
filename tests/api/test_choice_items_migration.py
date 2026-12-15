"""
API integration tests for revision c1h2oitems3: every branch edge becomes an
item under its own uuid, connected from its block and on to where it led; a
mark on a branch moves onto that item, a mark on a link goes, and duplicate
links collapse to one.

Runs the shipped revision's own `reshape` against the test session. A
revision's own test, deleted once the revision has deployed (docs/testing.md,
"Migration tests").

The suite builds its schema from the models, which are the shape AFTER the
revision. So each test puts back, inside its own transaction, the state
`reshape` meets in the real upgrade: the edge's `kind`, `title` and `content`
and the mark's `edge_id` (with its CASCADE foreign key onto the edge, as it
was), and without the constraints the upgrade only adds after `reshape` - a
nullable `to_node_id`, a nullable mark `node_id`, no unique pair of ends and
no self-loop check. The rollback at teardown removes all of it. The item
CHECKs on type and kind are left in place: the upgrade adds them after
`reshape` too, so the rows `reshape` writes have to meet them.

Requires PostgreSQL. See tests/api/conftest.py.
"""

import importlib.util
import uuid
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

from app import models
from tests import databases
from tests.api.conftest import run_alembic

ROOT = Path(__file__).resolve().parents[2]
REVISION = ROOT / "alembic" / "versions" / "c1h2oitems3_choice_items.py"


@pytest.fixture(scope="module")
def revision():
    spec = importlib.util.spec_from_file_location("_choice_items", REVISION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def old_shape(db_session):
    db = db_session
    for statement in (
        "ALTER TABLE game_choice_edge ADD COLUMN kind VARCHAR NOT NULL",
        "ALTER TABLE game_choice_edge ADD COLUMN title TEXT",
        "ALTER TABLE game_choice_edge ADD COLUMN content TEXT",
        "ALTER TABLE game_choice_edge ALTER COLUMN to_node_id DROP NOT NULL",
        "ALTER TABLE game_choice_edge DROP CONSTRAINT uq_game_choice_edge_ends",
        "ALTER TABLE game_choice_edge DROP CONSTRAINT ck_game_choice_edge_no_self",
        "ALTER TABLE game_choice_mark ADD COLUMN edge_id UUID "
        "REFERENCES game_choice_edge(system_id) ON DELETE CASCADE",
        "ALTER TABLE game_choice_mark ALTER COLUMN node_id DROP NOT NULL",
    ):
        db.execute(text(statement))
    return db


@pytest.fixture
def a_game(db_session):
    game = models.Game(system_id=uuid.uuid4(), game_name_en="Branching Game")
    db_session.add(game)
    db_session.flush()
    return game


def _block(db, game, title, kind="part", sort_index=0):
    node = models.GameChoiceNode(
        system_id=uuid.uuid4(), game_id=game.system_id, type="block", kind=kind,
        title=title, sort_index=sort_index,
    )
    db.add(node)
    db.flush()
    return node.system_id


def _old_edge(db, game, kind, from_id, to_id, title=None, content=None, sort_index=0):
    edge_id = uuid.uuid4()
    db.execute(
        text(
            "INSERT INTO game_choice_edge (system_id, game_id, kind, from_node_id, "
            "to_node_id, title, content, sort_index, created_at, updated_at) "
            "VALUES (:id, :game, :kind, :from_id, :to_id, :title, :content, "
            ":sort, now(), now())"
        ),
        {
            "id": edge_id, "game": game.system_id, "kind": kind, "from_id": from_id,
            "to_id": to_id, "title": title, "content": content, "sort": sort_index,
        },
    )
    return edge_id


def _old_mark(db, user, game, node_id=None, edge_id=None, done=True, note=None):
    mark_id = uuid.uuid4()
    db.execute(
        text(
            "INSERT INTO game_choice_mark (system_id, user_id, game_id, node_id, "
            "edge_id, done, note) VALUES (:id, :user, :game, :node, :edge, :done, :note)"
        ),
        {
            "id": mark_id, "user": user.id, "game": game.system_id, "node": node_id,
            "edge": edge_id, "done": done, "note": note,
        },
    )
    return mark_id


@pytest.fixture
def old_graph(old_shape, a_game, plain_user):
    """
    Blocks S(start), P, E(ending). Branches: a choice S -> P, a condition
    from S that leads nowhere yet, and a choice P -> P that asks again. Links:
    P -> E twice (the duplicate) and E -> S. Marks on a branch, on a link, on
    a block, and on the self-looping branch.
    """
    db = old_shape
    s = _block(db, a_game, "S", kind="start")
    p = _block(db, a_game, "P", sort_index=1)
    e = _block(db, a_game, "E", kind="ending", sort_index=2)
    spare = _old_edge(db, a_game, "choice", s, p, "Spare him", "He remembers", 0)
    nowhere = _old_edge(db, a_game, "condition", s, None, "Affection ≥ 5", None, 1)
    again = _old_edge(db, a_game, "choice", p, p, "Ask again", None, 2)
    link = _old_edge(db, a_game, "link", p, e, sort_index=0)
    duplicate = _old_edge(db, a_game, "link", p, e, sort_index=3)
    back = _old_edge(db, a_game, "link", e, s)
    marks = {
        "spare": _old_mark(db, plain_user, a_game, edge_id=spare, note="spared"),
        "link": _old_mark(db, plain_user, a_game, edge_id=link),
        "block": _old_mark(db, plain_user, a_game, node_id=s, note="read it"),
        "again": _old_mark(db, plain_user, a_game, edge_id=again, done=False, note="?"),
    }
    return {
        "s": s, "p": p, "e": e, "spare": spare, "nowhere": nowhere,
        "again": again, "link": link, "duplicate": duplicate, "back": back,
        "marks": marks,
    }


def _edges(db):
    return db.execute(
        text(
            "SELECT system_id, from_node_id, to_node_id, sort_index, kind "
            "FROM game_choice_edge"
        )
    ).all()


def test_each_branch_becomes_an_item_under_its_own_uuid(
    revision, old_graph, old_shape, a_game
):
    db = old_shape
    revision.reshape(db.connection())
    db.expire_all()

    items = {
        n.system_id: n
        for n in db.query(models.GameChoiceNode).filter_by(game_id=a_game.system_id)
    }
    assert set(items) == {
        old_graph[k] for k in ("s", "p", "e", "spare", "nowhere", "again")
    }
    spare = items[old_graph["spare"]]
    assert (spare.type, spare.kind, spare.group_id) == ("choice", None, None)
    assert (spare.title, spare.content, spare.sort_index) == (
        "Spare him", "He remembers", 0,
    )
    nowhere = items[old_graph["nowhere"]]
    assert (nowhere.type, nowhere.kind, nowhere.title, nowhere.sort_index) == (
        "condition", None, "Affection ≥ 5", 1,
    )
    again = items[old_graph["again"]]
    assert (again.type, again.title, again.sort_index) == ("choice", "Ask again", 2)
    # The blocks are untouched.
    s = items[old_graph["s"]]
    assert (s.type, s.kind, s.title) == ("block", "start", "S")


def test_each_branch_is_connected_from_its_block_and_on_to_where_it_led(
    revision, old_graph, old_shape
):
    db = old_shape
    revision.reshape(db.connection())

    g = old_graph
    rows = _edges(db)
    pairs = sorted((r.from_node_id, r.to_node_id) for r in rows)
    assert pairs == sorted([
        (g["s"], g["spare"]),
        (g["spare"], g["p"]),
        # Led nowhere: a way in and no way on.
        (g["s"], g["nowhere"]),
        # The self-looping branch: from its block and back to it.
        (g["p"], g["again"]),
        (g["again"], g["p"]),
        # The links, the duplicate collapsed to one.
        (g["p"], g["e"]),
        (g["e"], g["s"]),
    ])
    by_pair = {(r.from_node_id, r.to_node_id): r for r in rows}
    # A connection into an item takes the branch's place among its block's.
    assert by_pair[(g["s"], g["spare"])].sort_index == 0
    assert by_pair[(g["s"], g["nowhere"])].sort_index == 1
    assert by_pair[(g["p"], g["again"])].sort_index == 2
    # No branch row is left, and every row is a link.
    ids = {r.system_id for r in rows}
    assert not ids & {g["spare"], g["nowhere"], g["again"]}
    assert {r.kind for r in rows} == {"link"}


def test_the_links_are_kept_and_a_duplicate_collapses_to_the_first(
    revision, old_graph, old_shape
):
    db = old_shape
    revision.reshape(db.connection())

    ids = {r.system_id for r in _edges(db)}
    assert old_graph["link"] in ids
    assert old_graph["back"] in ids
    assert old_graph["duplicate"] not in ids


def test_marks_on_branches_move_onto_their_items_and_marks_on_links_go(
    revision, old_graph, old_shape
):
    """The mark's edge_id still cascades from the edge, as it did: a mark
    left pointing at its branch when the branch row is deleted would vanish,
    so the surviving marks prove they were moved first."""
    db = old_shape
    revision.reshape(db.connection())

    g, m = old_graph, old_graph["marks"]
    rows = {
        r.system_id: r
        for r in db.execute(
            text("SELECT system_id, node_id, edge_id, done, note FROM game_choice_mark")
        ).all()
    }
    assert set(rows) == {m["spare"], m["block"], m["again"]}
    assert (rows[m["spare"]].node_id, rows[m["spare"]].edge_id) == (g["spare"], None)
    assert (rows[m["spare"]].done, rows[m["spare"]].note) == (True, "spared")
    assert (rows[m["again"]].node_id, rows[m["again"]].note) == (g["again"], "?")
    assert (rows[m["block"]].node_id, rows[m["block"]].note) == (g["s"], "read it")


def test_the_result_meets_the_constraints_the_upgrade_adds_after_it(
    revision, old_graph, old_shape
):
    """Without the duplicate link and the self-looping branch reshaped away,
    these would fail - which is what the upgrade would do next."""
    db = old_shape
    revision.reshape(db.connection())

    for statement in (
        "ALTER TABLE game_choice_edge ALTER COLUMN to_node_id SET NOT NULL",
        "ALTER TABLE game_choice_edge ADD CONSTRAINT ck_after_no_self "
        "CHECK (to_node_id <> from_node_id)",
        "ALTER TABLE game_choice_edge ADD CONSTRAINT uq_after_ends "
        "UNIQUE (from_node_id, to_node_id)",
        "ALTER TABLE game_choice_mark ALTER COLUMN node_id SET NOT NULL",
    ):
        db.execute(text(statement))


def test_a_graph_without_branches_or_duplicates_is_left_as_it_is(
    revision, old_shape, a_game, plain_user
):
    """The mirror: with nothing to reshape, every link and mark stays."""
    db = old_shape
    a = _block(db, a_game, "A", kind="start")
    b = _block(db, a_game, "B", sort_index=1)
    link = _old_edge(db, a_game, "link", a, b)
    mark = _old_mark(db, plain_user, a_game, node_id=b)

    revision.reshape(db.connection())

    rows = _edges(db)
    assert [(r.system_id, r.from_node_id, r.to_node_id) for r in rows] == [(link, a, b)]
    assert db.query(models.GameChoiceNode).count() == 2
    assert db.execute(text("SELECT system_id FROM game_choice_mark")).scalars().all() == [mark]


def test_the_revision_is_irreversible(revision):
    """Declared so, which `deploy/migrations downgrade` refuses to step over."""
    assert revision.irreversible is True


# --- The downgrade, through the real chain ------------------------------------
#
# Against a private copy of the migrated head, as the other migration tests
# run: rows written at head, then `alembic downgrade` to the revision before.

REVISION_ID = "c1h2oitems3"
_GAME = "00000000-0000-0000-0000-00000000c001"
_A = "00000000-0000-0000-0000-00000000c0a1"
_B = "00000000-0000-0000-0000-00000000c0b1"


def _run(database, *args):
    result = run_alembic(database, *args)
    return result.returncode, f"{result.stdout[-2000:]}\n{result.stderr[-2000:]}"


def _execute(database, statements):
    engine = create_engine(databases.server_url(database))
    try:
        with engine.begin() as conn:
            out = [conn.execute(text(sql)) for sql in statements]
            return [list(r) if r.returns_rows else None for r in out]
    finally:
        engine.dispose()


def _previous() -> str:
    script = ScriptDirectory.from_config(Config(str(ROOT / "alembic.ini")))
    return script.get_revision(REVISION_ID).down_revision


def _blocks_and_a_link(database):
    _execute(database, [
        "INSERT INTO media (system_id, media_type, public_id, display_name) "
        f"VALUES ('{_GAME}', 'game', 990001, 'Downgrade Game')",
        f"INSERT INTO games (system_id, game_name_en) VALUES ('{_GAME}', 'Downgrade Game')",
        "INSERT INTO game_choice_node (system_id, game_id, type, kind, title, sort_index) "
        f"VALUES ('{_A}', '{_GAME}', 'block', 'start', 'A', 0), "
        f"('{_B}', '{_GAME}', 'block', 'ending', 'B', 1)",
        "INSERT INTO game_choice_edge (system_id, game_id, from_node_id, to_node_id, sort_index) "
        f"VALUES (gen_random_uuid(), '{_GAME}', '{_A}', '{_B}', 0)",
    ])


def test_a_graph_of_blocks_and_connections_downgrades_to_links_and_back(migrated_head_copy):
    _blocks_and_a_link(migrated_head_copy)

    code, out = _run(migrated_head_copy, "downgrade", _previous())
    assert code == 0, out
    [rows] = _execute(migrated_head_copy, [
        "SELECT kind, from_node_id::text, to_node_id::text, title FROM game_choice_edge",
    ])
    assert rows == [("link", _A, _B, None)]

    code, out = _run(migrated_head_copy, "upgrade", REVISION_ID)
    assert code == 0, out
    [rows] = _execute(migrated_head_copy, [
        "SELECT n.type, n.kind FROM game_choice_node n ORDER BY sort_index",
    ])
    assert rows == [("block", "start"), ("block", "ending")]


@pytest.mark.parametrize(
    "extra",
    [
        "INSERT INTO game_choice_node (system_id, game_id, type, title) "
        f"VALUES (gen_random_uuid(), '{_GAME}', 'choice', 'Cross it')",
        "INSERT INTO game_choice_group (system_id, game_id, name) "
        f"VALUES (gen_random_uuid(), '{_GAME}', 'Side quest')",
    ],
    ids=["a choice item", "a group"],
)
def test_the_downgrade_refuses_and_changes_nothing_while_the_branch_shape_cannot_hold_it(
    migrated_head_copy, extra
):
    """The mirror of the test above: the same blocks and link, plus one thing
    the old shape has no place for, so the refusal is that thing's doing."""
    _blocks_and_a_link(migrated_head_copy)
    _execute(migrated_head_copy, [extra])
    # The head, which is this revision only until a later one lands: the
    # downgrade runs in one transaction, so a refusal leaves it where it was.
    version = "SELECT version_num FROM alembic_version"
    [[(before,)]] = _execute(migrated_head_copy, [version])

    code, out = _run(migrated_head_copy, "downgrade", _previous())
    assert code != 0
    assert "Cannot downgrade c1h2oitems3" in out
    [[(current,)]] = _execute(migrated_head_copy, [version])
    assert current == before
