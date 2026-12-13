"""
The game choice graph: reading one game's graph, the cross-row rules a CHECK
cannot state, and the personal marks.

The graph itself is catalogue data, one shared copy per game. Saves point into
it through `note.fields["choice_node"]`, and marks hang off it per user; both
are personal, which is why the read takes the viewer's user id and returns
only their marks, and why deleting a node reaches into other users' saves.
"""

from collections import deque
from typing import Iterable, Optional
from uuid import UUID

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.models import GameChoiceEdge, GameChoiceMark, GameChoiceNode, Note
from app.models.game_choice import BRANCH_KINDS, LINK_KIND
from app.utils.note_sections import GAME_OWNERS

# The media types that own a graph: game, and h-game, which reuses game's
# notes wholesale and so its saves too.
GRAPH_OWNER_TYPES: tuple[str, ...] = GAME_OWNERS


def graph_for_game(db: Session, game_id, user_id: Optional[UUID]) -> dict:
    """
    One game's nodes and edges, each ordered by sort_index then creation, and
    the marks `user_id` holds on them. No user, no marks.
    """
    nodes = (
        db.query(GameChoiceNode)
        .filter(GameChoiceNode.game_id == game_id)
        .order_by(
            GameChoiceNode.sort_index,
            GameChoiceNode.created_at,
            GameChoiceNode.system_id,
        )
        .all()
    )
    edges = (
        db.query(GameChoiceEdge)
        .filter(GameChoiceEdge.game_id == game_id)
        .order_by(
            GameChoiceEdge.sort_index,
            GameChoiceEdge.created_at,
            GameChoiceEdge.system_id,
        )
        .all()
    )
    marks = []
    if user_id is not None:
        marks = (
            db.query(GameChoiceMark)
            .filter(
                GameChoiceMark.game_id == game_id,
                GameChoiceMark.user_id == user_id,
            )
            .order_by(GameChoiceMark.created_at, GameChoiceMark.system_id)
            .all()
        )
    return {"nodes": nodes, "edges": edges, "marks": marks}


def node_of_game(db: Session, node_id, game_id) -> Optional[GameChoiceNode]:
    """The node `node_id` names if it belongs to `game_id`, else None."""
    if node_id is None:
        return None
    return (
        db.query(GameChoiceNode)
        .filter(
            GameChoiceNode.system_id == node_id,
            GameChoiceNode.game_id == game_id,
        )
        .first()
    )


def parse_node_id(value) -> Optional[UUID]:
    """A `choice_node` value as a uuid, or None when it cannot be one."""
    if isinstance(value, UUID):
        return value
    if not isinstance(value, str):
        return None
    try:
        return UUID(value.strip())
    except ValueError:
        return None


def clear_save_links(db: Session, node_id) -> None:
    """
    Remove `choice_node` from every note naming this node, leaving the rest of
    each note's fields as they are. Does not commit: the node's delete commits
    both together.

    Saves are personal, so this rewrites other users' rows; that is correct,
    because the node they named no longer exists. Run before the node's delete
    is flushed, inside the same transaction.
    """
    db.execute(
        text(
            "UPDATE note SET fields = fields - 'choice_node' "
            "WHERE fields->>'choice_node' = :node_id"
        ),
        {"node_id": str(node_id)},
    )
    # The UPDATE bypassed the session, so any Note it already holds is stale.
    for obj in list(db.identity_map.values()):
        if isinstance(obj, Note):
            db.expire(obj, ["fields"])


def write_mark(
    db: Session,
    user_id: UUID,
    game_id,
    *,
    node_id=None,
    edge_id=None,
    done: bool,
    note: Optional[str],
) -> Optional[GameChoiceMark]:
    """
    Upsert the user's mark on one node or one edge, and return it.

    A mark that is not done and carries no note says nothing, so it is
    removed rather than stored, and None is returned. Does not commit.
    """
    note = (note or "").strip() or None
    query = db.query(GameChoiceMark).filter(GameChoiceMark.user_id == user_id)
    if node_id is not None:
        query = query.filter(GameChoiceMark.node_id == node_id)
    else:
        query = query.filter(GameChoiceMark.edge_id == edge_id)
    row = query.first()

    if not done and note is None:
        if row is not None:
            db.delete(row)
        return None

    if row is None:
        row = GameChoiceMark(
            user_id=user_id,
            game_id=game_id,
            node_id=node_id,
            edge_id=edge_id,
        )
        db.add(row)
    row.done = done
    row.note = note
    return row


# ==========================================
# REACHABILITY
# ==========================================
#
# Pure functions over the rows: a node needs `system_id`, `kind` and
# `sort_index`, and the nodes come in graph order (graph_for_game's); an edge
# needs `from_node_id`, `to_node_id` and `kind`. The roots mirror step 1 of
# the page's layout (frontend/src/lib/choiceLayout.js), so "what follows a
# block" means the same on the server as the drawing shows.


def graph_roots(nodes: list, edges: Iterable) -> list:
    """
    Where the story starts: the `start` blocks; failing those, the blocks
    nothing leads to (a branch looping onto its own block is not an
    entrance); failing those, the first block by sort_index.
    """
    ordered = sorted(nodes, key=lambda n: n.sort_index or 0)
    roots = [n.system_id for n in ordered if n.kind == "start"]
    if roots:
        return roots
    entered = {
        e.to_node_id
        for e in edges
        if e.to_node_id is not None and e.to_node_id != e.from_node_id
    }
    roots = [n.system_id for n in ordered if n.system_id not in entered]
    if roots:
        return roots
    return [ordered[0].system_id] if ordered else []


def _successors(edges: Iterable) -> dict:
    """block id -> the blocks its branches and links lead to."""
    out: dict = {}
    for e in edges:
        if e.to_node_id is not None:
            out.setdefault(e.from_node_id, []).append(e.to_node_id)
    return out


def _reach(successors: dict, starts: Iterable, avoid=None) -> set:
    """Every block reachable from `starts`, never entering `avoid`."""
    seen = {s for s in starts if s != avoid}
    queue = deque(seen)
    while queue:
        for nxt in successors.get(queue.popleft(), ()):
            if nxt != avoid and nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)
    return seen


def tree_from(nodes: list, edges: list, node_id) -> set:
    """
    The block and what follows it: `node_id`, plus every block reachable from
    it that no root reaches without passing through it. A block shared with
    another path is not in it, nor is an ancestor a loop leads back to.
    """
    successors = _successors(edges)
    elsewhere = _reach(successors, graph_roots(nodes, edges), avoid=node_id)
    return (_reach(successors, [node_id]) - elsewhere) | {node_id}


def next_blocks(edges: Iterable, node_id) -> list:
    """The distinct blocks `node_id` leads to, in edge order, never itself."""
    found: list = []
    for e in edges:
        if (
            e.from_node_id == node_id
            and e.to_node_id is not None
            and e.to_node_id != node_id
            and e.to_node_id not in found
        ):
            found.append(e.to_node_id)
    return found


# ==========================================
# MOVING AND DELETING BLOCKS
# ==========================================
#
# None of these commits: the router commits each operation as one.


def game_edges(db: Session, game_id) -> list:
    """Every edge of the game, in graph order, as live session rows."""
    return graph_for_game(db, game_id, None)["edges"]


def splice_out(db: Session, node: GameChoiceNode, edges: list) -> None:
    """
    Take `node` out of the graph's connections, joining its neighbours.

    Every edge into it from another block goes on to the block it leads to,
    when it leads to exactly one; otherwise a branch into it leads nowhere and
    a link into it, which cannot, is deleted. A link is deleted too rather
    than turned into a self-loop or a second link between the same two
    blocks. The node's own branches stay on it, leading nowhere; its own
    links are deleted.
    """
    nexts = next_blocks(edges, node.system_id)
    onward = nexts[0] if len(nexts) == 1 else None
    links = {
        (e.from_node_id, e.to_node_id)
        for e in edges
        if e.kind == LINK_KIND and e.to_node_id != node.system_id
    }
    for e in edges:
        if e.from_node_id == node.system_id:
            if e.kind == LINK_KIND:
                db.delete(e)
            else:
                e.to_node_id = None
        elif e.to_node_id == node.system_id:
            if e.kind in BRANCH_KINDS:
                e.to_node_id = onward
            elif (
                onward is None
                or onward == e.from_node_id
                or (e.from_node_id, onward) in links
            ):
                db.delete(e)
            else:
                e.to_node_id = onward
                links.add((e.from_node_id, onward))
    db.flush()


def cut_entrances(db: Session, node: GameChoiceNode, edges: list, tree: set) -> None:
    """
    Close every way into `node` from outside its tree: a branch leads
    nowhere, a link is deleted. A loop back into it from inside its tree
    stays, since it moves with the block.
    """
    for e in edges:
        if e.to_node_id == node.system_id and e.from_node_id not in tree:
            if e.kind == LINK_KIND:
                db.delete(e)
            else:
                e.to_node_id = None
    db.flush()


def attach_under(
    db: Session,
    node: GameChoiceNode,
    *,
    under_node: Optional[GameChoiceNode] = None,
    under_branch: Optional[GameChoiceEdge] = None,
) -> None:
    """
    Connect `node` under a block, by a new link after that block's other
    edges, or under a branch, as its next part. The caller has checked that
    the branch leads nowhere.
    """
    if under_branch is not None:
        under_branch.to_node_id = node.system_id
    else:
        last = (
            db.query(func.max(GameChoiceEdge.sort_index))
            .filter(GameChoiceEdge.from_node_id == under_node.system_id)
            .scalar()
        )
        db.add(
            GameChoiceEdge(
                game_id=node.game_id,
                kind=LINK_KIND,
                from_node_id=under_node.system_id,
                to_node_id=node.system_id,
                sort_index=0 if last is None else last + 1,
            )
        )
    db.flush()


def delete_blocks(db: Session, node_ids: Iterable) -> None:
    """
    Delete these blocks with everything that goes with them: the edges out
    of them and every mark on them (foreign keys), every link into them
    (deleted here, since SET NULL would leave a link the CHECK refuses), and
    every save's link to them. A branch into them from a block that stays
    leads nowhere again (ON DELETE SET NULL).
    """
    ids = list(node_ids)
    if not ids:
        return
    for link in (
        db.query(GameChoiceEdge)
        .filter(GameChoiceEdge.kind == LINK_KIND, GameChoiceEdge.to_node_id.in_(ids))
        .all()
    ):
        db.delete(link)
    for node_id in ids:
        clear_save_links(db, node_id)
    # The links must be gone before the nodes' SET NULL reaches them.
    db.flush()
    for node in db.query(GameChoiceNode).filter(GameChoiceNode.system_id.in_(ids)).all():
        db.delete(node)
    db.flush()


def insert_beside(
    db: Session,
    node: GameChoiceNode,
    new_node: GameChoiceNode,
    *,
    after: bool,
    edges: list,
) -> None:
    """
    Put `new_node` into the story right after or right before `node`, joined
    to it by a link.

    After: every edge out of `node` - its branches and its links - now hangs
    from `new_node`, keeping its order, and `node` links to `new_node`
    (A -> B and C becomes A -> D -> B and C). A branch that led back to its
    own block leads back to `new_node`, the block now asking. Before: every
    edge into `node` from another block now leads to `new_node`, and
    `new_node` links to `node`; a branch looping onto `node` stays on it.
    The caller has added and flushed `new_node`.
    """
    for e in edges:
        if after and e.from_node_id == node.system_id:
            if e.to_node_id == node.system_id:
                e.to_node_id = new_node.system_id
            e.from_node_id = new_node.system_id
        elif (
            not after
            and e.to_node_id == node.system_id
            and e.from_node_id != node.system_id
        ):
            e.to_node_id = new_node.system_id
    db.flush()
    upper, lower = (node, new_node) if after else (new_node, node)
    last = (
        db.query(func.max(GameChoiceEdge.sort_index))
        .filter(GameChoiceEdge.from_node_id == upper.system_id)
        .scalar()
    )
    db.add(
        GameChoiceEdge(
            game_id=node.game_id,
            kind=LINK_KIND,
            from_node_id=upper.system_id,
            to_node_id=lower.system_id,
            sort_index=0 if last is None else last + 1,
        )
    )
    db.flush()
