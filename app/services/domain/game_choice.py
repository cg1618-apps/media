"""
The game choice graph: reading one game's graph, the cross-row rules a CHECK
cannot state, the personal marks, and the operations that rewire items.

An item is a block, a choice or a condition - one shape, connected by plain
connections (`GameChoiceEdge`). Items sit in the main story or in one named
group, and a connection never leaves its group.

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

from app.models import (
    GameChoiceEdge,
    GameChoiceGroup,
    GameChoiceMark,
    GameChoiceNode,
    Note,
)
from app.models.game_choice import BLOCK_TYPE
from app.utils.note_sections import GAME_OWNERS

# The media types that own a graph: game, and h-game, which reuses game's
# notes wholesale and so its saves too.
GRAPH_OWNER_TYPES: tuple[str, ...] = GAME_OWNERS


def graph_for_game(db: Session, game_id, user_id: Optional[UUID]) -> dict:
    """
    One game's groups, items and connections, each ordered by sort_index then
    creation, and the marks `user_id` holds on them. No user, no marks.
    """
    groups = (
        db.query(GameChoiceGroup)
        .filter(GameChoiceGroup.game_id == game_id)
        .order_by(
            GameChoiceGroup.sort_index,
            GameChoiceGroup.created_at,
            GameChoiceGroup.system_id,
        )
        .all()
    )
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
    return {"groups": groups, "nodes": nodes, "edges": edges, "marks": marks}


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
    node_id,
    *,
    done: bool,
    note: Optional[str],
) -> Optional[GameChoiceMark]:
    """
    Upsert the user's mark on one item, and return it.

    A mark that is not done and carries no note says nothing, so it is
    removed rather than stored, and None is returned. Does not commit.
    """
    note = (note or "").strip() or None
    row = (
        db.query(GameChoiceMark)
        .filter(GameChoiceMark.user_id == user_id, GameChoiceMark.node_id == node_id)
        .first()
    )
    if not done and note is None:
        if row is not None:
            db.delete(row)
        return None
    if row is None:
        row = GameChoiceMark(user_id=user_id, game_id=game_id, node_id=node_id)
        db.add(row)
    row.done = done
    row.note = note
    return row


# ==========================================
# REACHABILITY
# ==========================================
#
# Pure functions over the rows: an item needs `system_id`, `type`, `kind`,
# `group_id` and `sort_index`, and the items come in graph order
# (graph_for_game's); a connection needs `from_node_id` and `to_node_id`. The
# roots mirror step 1 of the page's layout (frontend/src/lib/choiceLayout.js),
# so "what follows an item" means the same on the server as the drawing
# shows. Each group is its own story with its own roots.


def _is_start(node) -> bool:
    return node.type == BLOCK_TYPE and node.kind == "start"


def graph_roots(nodes: list, edges: Iterable) -> list:
    """
    Where one story starts: its `start` blocks; failing those, the items
    nothing leads to; failing those, the first item by sort_index. Give it one
    group's items.
    """
    ordered = sorted(nodes, key=lambda n: n.sort_index or 0)
    roots = [n.system_id for n in ordered if _is_start(n)]
    if roots:
        return roots
    entered = {e.to_node_id for e in edges if e.to_node_id != e.from_node_id}
    roots = [n.system_id for n in ordered if n.system_id not in entered]
    if roots:
        return roots
    return [ordered[0].system_id] if ordered else []


def _successors(edges: Iterable) -> dict:
    """item id -> the items it connects to."""
    out: dict = {}
    for e in edges:
        out.setdefault(e.from_node_id, []).append(e.to_node_id)
    return out


def _reach(successors: dict, starts: Iterable, avoid=None) -> set:
    """Every item reachable from `starts`, never entering `avoid`."""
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
    The item and what follows it: `node_id`, plus every item of its group
    reachable from it that no root of that group reaches without passing
    through it. An item shared with another path is not in it, nor is an
    ancestor a loop leads back to.
    """
    group = next((n.group_id for n in nodes if n.system_id == node_id), None)
    members = [n for n in nodes if n.group_id == group]
    ids = {n.system_id for n in members}
    inside = [e for e in edges if e.from_node_id in ids and e.to_node_id in ids]
    successors = _successors(inside)
    elsewhere = _reach(successors, graph_roots(members, inside), avoid=node_id)
    return (_reach(successors, [node_id]) - elsewhere) | {node_id}


def next_items(edges: Iterable, node_id) -> list:
    """The distinct items `node_id` connects to, in connection order."""
    found: list = []
    for e in edges:
        if e.from_node_id == node_id and e.to_node_id not in found:
            found.append(e.to_node_id)
    return found


# ==========================================
# REWIRING ITEMS
# ==========================================
#
# None of these commits: the router commits each operation as one.


def game_edges(db: Session, game_id) -> list:
    """Every connection of the game, in graph order, as live session rows."""
    return graph_for_game(db, game_id, None)["edges"]


def _next_sort(db: Session, from_node_id) -> int:
    last = (
        db.query(func.max(GameChoiceEdge.sort_index))
        .filter(GameChoiceEdge.from_node_id == from_node_id)
        .scalar()
    )
    return 0 if last is None else last + 1


def connect(db: Session, from_node: GameChoiceNode, to_node: GameChoiceNode) -> GameChoiceEdge:
    """One new connection, after the ones already leaving `from_node`."""
    edge = GameChoiceEdge(
        game_id=from_node.game_id,
        from_node_id=from_node.system_id,
        to_node_id=to_node.system_id,
        sort_index=_next_sort(db, from_node.system_id),
    )
    db.add(edge)
    db.flush()
    return edge


def unlink_alone(db: Session, node: GameChoiceNode, edges: list) -> None:
    """
    Take `node` out of the graph, joining its neighbours.

    When it connects to exactly one other item, every connection into it
    from another item goes on there instead (A -> B -> C becomes A -> C),
    unless that would connect an item to itself or repeat a connection it
    already has; then it is deleted. When it connects to none or to several,
    every connection into it is deleted. Its own connections out go too.
    """
    nexts = next_items(edges, node.system_id)
    onward = nexts[0] if len(nexts) == 1 else None
    pairs = {
        (e.from_node_id, e.to_node_id)
        for e in edges
        if node.system_id not in (e.from_node_id, e.to_node_id)
    }
    for e in edges:
        if e.from_node_id == node.system_id:
            db.delete(e)
        elif e.to_node_id == node.system_id:
            if (
                onward is None
                or onward == e.from_node_id
                or (e.from_node_id, onward) in pairs
            ):
                db.delete(e)
            else:
                e.to_node_id = onward
                pairs.add((e.from_node_id, onward))
    db.flush()


def unlink_tree(db: Session, node: GameChoiceNode, edges: list, tree: set) -> None:
    """
    Cut `node` and what follows it off from the rest: every connection into
    it from outside its tree is deleted. The tree keeps its own connections,
    a loop back into it from inside included.
    """
    for e in edges:
        if e.to_node_id == node.system_id and e.from_node_id not in tree:
            db.delete(e)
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
    Put `new_node` into the story right after or right before `node`.

    After: every connection out of `node` now leaves `new_node`, keeping its
    order, and `node` connects to `new_node` (A -> B and C becomes
    A -> D -> B and C). Before: every connection into `node` now leads to
    `new_node`, and `new_node` connects to `node`. The caller has added and
    flushed `new_node`.
    """
    for e in edges:
        if after and e.from_node_id == node.system_id:
            e.from_node_id = new_node.system_id
        elif not after and e.to_node_id == node.system_id:
            e.to_node_id = new_node.system_id
    db.flush()
    upper, lower = (node, new_node) if after else (new_node, node)
    connect(db, upper, lower)


def delete_items(db: Session, node_ids: Iterable) -> None:
    """
    Delete these items with everything that goes with them: every connection
    into or out of them and every mark on them (foreign keys), and every
    save's link to them.
    """
    ids = list(node_ids)
    if not ids:
        return
    for node_id in ids:
        clear_save_links(db, node_id)
    db.flush()
    for node in db.query(GameChoiceNode).filter(GameChoiceNode.system_id.in_(ids)).all():
        db.delete(node)
    db.flush()
