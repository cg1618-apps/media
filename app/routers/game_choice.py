"""
routers/game_choice.py
Handles the game choice graph - one shared graph per game or h-game of ITEMS
(a block, a choice or a condition: one shape, the type only for the reader)
joined by plain CONNECTIONS, items optionally gathered into named GROUPS, and
each user's personal marks on the items.

Reads are gated on seeing the game, exactly as a note's owner is; the graph is
ordinary catalogue data. Every write to the graph needs manage.catalog, as a
relation does. Marks are personal: writing one needs a signed-in account
holding self.personal_notes, as a personal note does, and a read returns only
the viewer's own.

Kept apart from the generic media factory, as media_relation is. The graph
endpoint does not send saves: the page already holds the viewer's own `saves`
notes, so the notes router stays the only place deciding whose saves a viewer
sees.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import models, schemas
from app.dependencies import get_db
from app.models.game_choice import BLOCK_TYPE, NODE_KINDS, NODE_TYPES
from app.services.domain.game_choice import (
    GRAPH_OWNER_TYPES,
    clear_save_links,
    connect,
    delete_items,
    game_edges,
    graph_for_game,
    insert_beside,
    node_of_game,
    tree_from,
    unlink_alone,
    unlink_tree,
    write_mark,
)
from app.services.rbac.enforcement import require_visible_media
from app.services.rbac.permissions import PERM_SELF_PERSONAL_NOTES
from app.services.rbac.resolver import Viewer, get_viewer, require_manage_catalog

router = APIRouter(prefix="/api/game-choice", tags=["Game Choice"])

GAME_NOT_FOUND = "Game not found."
INSERT_POSITIONS = ("after", "before")


# ==========================================
# HELPERS
# ==========================================


def _require_game(db: Session, viewer: Viewer, game_id) -> None:
    """
    The game must exist, be visible to this viewer, and be a game.

    Hidden answers exactly as missing (404), so this cannot be used to learn
    that a labelled entry exists. A visible entry of another media type is a
    422: the id is real, it just cannot own a graph.
    """
    media_type = require_visible_media(
        db, viewer, game_id, GAME_NOT_FOUND, require_media_row=True
    )
    if media_type not in GRAPH_OWNER_TYPES:
        raise HTTPException(
            status_code=422,
            detail=f"Only a game or an h-game has a choice graph, not '{media_type}'.",
        )


def _get_node_or_404(db: Session, node_id: str) -> models.GameChoiceNode:
    row = db.get(models.GameChoiceNode, _uuid_or_404(node_id, "Node not found."))
    if row is None:
        raise HTTPException(status_code=404, detail="Node not found.")
    return row


def _get_edge_or_404(db: Session, edge_id: str) -> models.GameChoiceEdge:
    row = db.get(models.GameChoiceEdge, _uuid_or_404(edge_id, "Edge not found."))
    if row is None:
        raise HTTPException(status_code=404, detail="Edge not found.")
    return row


def _uuid_or_404(value: str, detail: str) -> uuid.UUID:
    """A path id that is not a uuid names nothing, so it answers as missing."""
    try:
        return uuid.UUID(value)
    except ValueError:
        raise HTTPException(status_code=404, detail=detail)


def _get_group_or_404(db: Session, group_id: str) -> models.GameChoiceGroup:
    row = db.get(models.GameChoiceGroup, _uuid_or_404(group_id, "Group not found."))
    if row is None:
        raise HTTPException(status_code=404, detail="Group not found.")
    return row


def _blank_to_none(value):
    """Trimmed text, or None for a blank one."""
    return (value or "").strip() or None


def _validate_title(title) -> str:
    cleaned = (title or "").strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail="An item needs a title.")
    return cleaned


def _validate_type_kind(item_type, kind) -> tuple[str, str | None]:
    """
    The (type, kind) an item is stored with. A block's kind defaults to a
    part; a choice or a condition carries none, whatever was sent.
    """
    if item_type not in NODE_TYPES:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown item type '{item_type}'. Expected one of: {', '.join(NODE_TYPES)}.",
        )
    if item_type != BLOCK_TYPE:
        return item_type, None
    kind = kind or "part"
    if kind not in NODE_KINDS:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown block kind '{kind}'. Expected one of: {', '.join(NODE_KINDS)}.",
        )
    return item_type, kind


def _validate_group(db: Session, game_id, group_id):
    """A group the item goes in must be one of the game's own."""
    if group_id is None:
        return None
    group = db.get(models.GameChoiceGroup, group_id)
    if group is None or group.game_id != game_id:
        raise HTTPException(
            status_code=422, detail="The group must be one of this game's groups."
        )
    return group_id


def _last_node_sort(db: Session, game_id) -> int:
    last = (
        db.query(func.max(models.GameChoiceNode.sort_index))
        .filter(models.GameChoiceNode.game_id == game_id)
        .scalar()
    )
    return 0 if last is None else last + 1


def _new_item(db: Session, game_id, group_id, fields) -> models.GameChoiceNode:
    """A new item from `fields`, checked, added and flushed - after every item
    already in the game by sort_index."""
    item_type, kind = _validate_type_kind(fields.type, fields.kind)
    row = models.GameChoiceNode(
        system_id=uuid.uuid4(),
        game_id=game_id,
        group_id=group_id,
        type=item_type,
        kind=kind,
        title=_validate_title(fields.title),
        content=_blank_to_none(fields.content),
        sort_index=_last_node_sort(db, game_id),
    )
    db.add(row)
    # The item must exist before a connection's foreign key names it.
    db.flush()
    return row


def _same_group_target(db: Session, row, target_id, detail: str):
    """The item `target_id` names, if it is another item of `row`'s game and
    group; 422 otherwise."""
    target = node_of_game(db, target_id, row.game_id)
    if target is None or target.group_id != row.group_id:
        raise HTTPException(status_code=422, detail=detail)
    if target.system_id == row.system_id:
        raise HTTPException(
            status_code=422, detail="An item cannot connect to itself."
        )
    return target


def _already_connected(db: Session, from_id, to_id) -> bool:
    return (
        db.query(models.GameChoiceEdge.system_id)
        .filter_by(from_node_id=from_id, to_node_id=to_id)
        .first()
        is not None
    )


def _authorize_mark(viewer: Viewer) -> None:
    """
    A mark is a personal note on the graph, so it takes the personal-note
    gate: a signed-in account holding self.personal_notes. 401 otherwise, in
    the shape require_permission answers with.
    """
    if viewer.user_id is None or not viewer.has(PERM_SELF_PERSONAL_NOTES):
        raise HTTPException(
            status_code=401,
            detail="You may not write personal notes.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def _viewer_marks_user(viewer: Viewer):
    """Whose marks the graph read returns: the viewer's, if they may hold any."""
    if viewer.user_id is None or not viewer.has(PERM_SELF_PERSONAL_NOTES):
        return None
    return viewer.user_id


def _mark_response(row, node_id) -> dict:
    """The stored mark, or the empty one a removed mark reads back as."""
    if row is None:
        return {"id": None, "node_id": node_id, "done": False, "note": None}
    return schemas.GameChoiceMarkResponse.model_validate(row).model_dump()


# ==========================================
# READS
# ==========================================


@router.get(
    "/graph",
    response_model=schemas.GameChoiceGraphResponse,
    summary="Get One Game's Choice Graph",
)
def get_graph(
    game_id: uuid.UUID = Query(...),
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """Every group, item and connection of the game's graph, and the viewer's
    own marks."""
    _require_game(db, viewer, game_id)
    return graph_for_game(db, game_id, _viewer_marks_user(viewer))


def _tree_ids(db: Session, row) -> list:
    """The item's tree, the item first and the rest in graph order."""
    graph = graph_for_game(db, row.game_id, None)
    tree = tree_from(graph["nodes"], graph["edges"], row.system_id)
    rest = [
        n.system_id
        for n in graph["nodes"]
        if n.system_id in tree and n.system_id != row.system_id
    ]
    return [row.system_id, *rest]


@router.get(
    "/nodes/{node_id}/tree",
    response_model=schemas.GameChoiceTreeResponse,
    summary="Get An Item And What Follows It",
)
def get_tree(
    node_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    The items a delete, unlink or link with `with_tree` acts on: the item,
    and every item of its group reachable from it that no root of the group
    reaches without passing through it. Read like the graph.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, viewer, row.game_id)
    return {"node_ids": _tree_ids(db, row)}


# ==========================================
# GROUPS (manage.catalog)
# ==========================================


def _validate_name(name) -> str:
    cleaned = (name or "").strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail="A group needs a name.")
    return cleaned


@router.post(
    "/groups",
    response_model=schemas.GameChoiceGroupResponse,
    status_code=201,
    summary="Create Group",
)
def create_group(
    payload: schemas.GameChoiceGroupCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """A new named group, after the game's other groups unless sort_index is
    sent."""
    _require_game(db, admin, payload.game_id)
    if payload.sort_index is None:
        last = (
            db.query(func.max(models.GameChoiceGroup.sort_index))
            .filter(models.GameChoiceGroup.game_id == payload.game_id)
            .scalar()
        )
        sort_index = 0 if last is None else last + 1
    else:
        sort_index = payload.sort_index
    row = models.GameChoiceGroup(
        system_id=uuid.uuid4(),
        game_id=payload.game_id,
        name=_validate_name(payload.name),
        sort_index=sort_index,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.patch(
    "/groups/{group_id}",
    response_model=schemas.GameChoiceGroupResponse,
    summary="Update Group",
)
def update_group(
    group_id: str,
    payload: schemas.GameChoiceGroupUpdate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    row = _get_group_or_404(db, group_id)
    _require_game(db, admin, row.game_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data:
        row.name = _validate_name(data["name"])
    if "sort_index" in data:
        row.sort_index = data["sort_index"] or 0
    db.commit()
    db.refresh(row)
    return row


@router.delete(
    "/groups/{group_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Group",
)
def delete_group(
    group_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Deletes the group and every item in it, as deleting each would, in one
    commit."""
    row = _get_group_or_404(db, group_id)
    _require_game(db, admin, row.game_id)
    ids = [
        n.system_id
        for n in db.query(models.GameChoiceNode.system_id).filter_by(group_id=row.system_id)
    ]
    for node_id in ids:
        clear_save_links(db, node_id)
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ==========================================
# ITEMS (manage.catalog)
# ==========================================


@router.post(
    "/nodes",
    response_model=schemas.GameChoiceNodeResponse,
    status_code=201,
    summary="Create Item",
)
def create_node(
    payload: schemas.GameChoiceNodeCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """One new item, connected to nothing, in the main story or a group."""
    _require_game(db, admin, payload.game_id)
    group_id = _validate_group(db, payload.game_id, payload.group_id)
    row = _new_item(db, payload.game_id, group_id, payload)
    if payload.sort_index is not None:
        row.sort_index = payload.sort_index
    db.commit()
    db.refresh(row)
    return row


@router.patch(
    "/nodes/{node_id}",
    response_model=schemas.GameChoiceNodeResponse,
    summary="Update Item",
)
def update_node(
    node_id: str,
    payload: schemas.GameChoiceNodeUpdate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Changes only the fields sent; the merged type and kind are checked as a
    new item's. An item never moves to another game or group here.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    data = payload.model_dump(exclude_unset=True)
    if "type" in data or "kind" in data:
        item_type = data.get("type") or row.type
        kind = data["kind"] if "kind" in data else row.kind
        row.type, row.kind = _validate_type_kind(item_type, kind)
    if "title" in data:
        row.title = _validate_title(data["title"])
    if "content" in data:
        row.content = _blank_to_none(data["content"])
    if "sort_index" in data:
        row.sort_index = data["sort_index"] or 0
    db.commit()
    db.refresh(row)
    return row


@router.delete(
    "/nodes/{node_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Item",
)
def delete_node(
    node_id: str,
    with_tree: bool = Query(False),
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Alone: the item is first unlinked, its neighbours joined (A -> B -> C
    becomes A -> C), then deleted. With `with_tree`: the item and what
    follows it are deleted, and nothing is joined. Either way every
    connection and mark on a deleted item goes with it, and every save's link
    to one. One commit.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    if with_tree:
        delete_items(db, _tree_ids(db, row))
    else:
        unlink_alone(db, row, game_edges(db, row.game_id))
        delete_items(db, [row.system_id])
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/nodes/{node_id}/next",
    response_model=schemas.GameChoiceNodeResponse,
    status_code=201,
    summary="Add The Next Item",
)
def create_next(
    node_id: str,
    payload: schemas.GameChoiceItemFields,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """A new item in this one's group, connected from it after its other
    connections. One commit."""
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    new = _new_item(db, row.game_id, row.group_id, payload)
    connect(db, row, new)
    db.commit()
    db.refresh(new)
    return new


@router.post(
    "/nodes/{node_id}/insert",
    response_model=schemas.GameChoiceNodeResponse,
    status_code=201,
    summary="Insert An Item After Or Before Another",
)
def insert_node(
    node_id: str,
    payload: schemas.GameChoiceInsert,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    A new item in this one's group, put right beside it, in one commit.
    After: the new item takes over every connection out of this one, and
    this one connects to it (A -> B and C becomes A -> D -> B and C). Before:
    every connection into this one leads to the new item instead, and the new
    item connects to this one.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    if payload.position not in INSERT_POSITIONS:
        raise HTTPException(
            status_code=422,
            detail="Insert an item 'after' or 'before' another.",
        )
    new = _new_item(db, row.game_id, row.group_id, payload)
    insert_beside(
        db,
        row,
        new,
        after=payload.position == "after",
        edges=game_edges(db, row.game_id),
    )
    db.commit()
    db.refresh(new)
    return new


@router.post(
    "/nodes/{node_id}/unlink",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Unlink An Item",
)
def unlink_node(
    node_id: str,
    payload: schemas.GameChoiceUnlink,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    With `with_tree` (the default): every connection into the item from
    outside its tree is deleted, so it and what follows it stand apart,
    still connected among themselves. Alone: the item loses every connection
    and its neighbours are joined when it led to exactly one item. The items
    are kept.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    edges = game_edges(db, row.game_id)
    if payload.with_tree:
        unlink_tree(db, row, edges, set(_tree_ids(db, row)))
    else:
        unlink_alone(db, row, edges)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/nodes/{node_id}/link",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Link An Item Under Another",
)
def link_node(
    node_id: str,
    payload: schemas.GameChoiceLink,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Connects the item under `to_node_id`, an item of the same group, in one
    commit. With `keep`, that one connection is added and nothing else
    changes. Without it, the item is first unlinked - with what follows it,
    or alone - so this moves it; with what follows, a target inside its tree
    is refused, since the moved part would have no way in.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    target = _same_group_target(
        db, row, payload.to_node_id, "Link an item under an item of the same group."
    )
    if payload.keep:
        if _already_connected(db, target.system_id, row.system_id):
            raise HTTPException(
                status_code=409, detail="These items are already connected."
            )
    else:
        edges = game_edges(db, row.game_id)
        if payload.with_tree:
            tree = set(_tree_ids(db, row))
            if target.system_id in tree:
                raise HTTPException(
                    status_code=422,
                    detail="An item cannot be linked under what follows it.",
                )
            unlink_tree(db, row, edges, tree)
        else:
            unlink_alone(db, row, edges)
    connect(db, target, row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ==========================================
# CONNECTIONS (manage.catalog)
# ==========================================


@router.post(
    "/edges",
    response_model=schemas.GameChoiceEdgeResponse,
    status_code=201,
    summary="Create Connection",
)
def create_edge(
    payload: schemas.GameChoiceEdgeCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Connects one item to another of the same game and group. Rejoining and
    cycles are allowed; an item connecting to itself, or twice to the same
    item, is not.
    """
    _require_game(db, admin, payload.game_id)
    source = node_of_game(db, payload.from_node_id, payload.game_id)
    target = node_of_game(db, payload.to_node_id, payload.game_id)
    if source is None or target is None:
        raise HTTPException(
            status_code=422,
            detail="Both ends of a connection must be items of the same game.",
        )
    if source.group_id != target.group_id:
        raise HTTPException(
            status_code=422,
            detail="Both ends of a connection must be in the same group.",
        )
    if source.system_id == target.system_id:
        raise HTTPException(
            status_code=422, detail="An item cannot connect to itself."
        )
    if _already_connected(db, source.system_id, target.system_id):
        raise HTTPException(
            status_code=409, detail="These items are already connected."
        )
    edge = connect(db, source, target)
    if payload.sort_index is not None:
        edge.sort_index = payload.sort_index
    db.commit()
    db.refresh(edge)
    return edge


@router.delete(
    "/edges/{edge_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disconnect",
)
def delete_edge(
    edge_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Removes one connection. The items it joined are untouched."""
    row = _get_edge_or_404(db, edge_id)
    _require_game(db, admin, row.game_id)
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ==========================================
# MARKS (personal)
# ==========================================


@router.put(
    "/nodes/{node_id}/mark",
    response_model=schemas.GameChoiceMarkResponse,
    summary="Mark An Item",
)
def mark_node(
    node_id: str,
    payload: schemas.GameChoiceMarkWrite,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Sets the viewer's own mark on one item: done, and a note of their own.
    Not done and no note removes it, and the response then carries
    `id: null`.
    """
    _authorize_mark(viewer)
    node = _get_node_or_404(db, node_id)
    _require_game(db, viewer, node.game_id)
    row = write_mark(
        db,
        viewer.user_id,
        node.game_id,
        node.system_id,
        done=payload.done,
        note=payload.note,
    )
    db.commit()
    if row is not None:
        db.refresh(row)
    return _mark_response(row, node.system_id)
