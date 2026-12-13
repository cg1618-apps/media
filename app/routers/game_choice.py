"""
routers/game_choice.py
Handles the game choice graph - one shared graph per game or h-game of blocks
(story parts) and the edges out of them, and each user's personal marks on it.

An edge is a BRANCH - a `choice` the player makes or a `condition` the game
decides - or a plain `link`. A branch has a title, may exist before it leads
anywhere, and then leads to exactly one block; a link carries no text and
always leads to another block.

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
from app.models.game_choice import BRANCH_KINDS, EDGE_KINDS, LINK_KIND, NODE_KINDS
from app.services.domain.game_choice import (
    GRAPH_OWNER_TYPES,
    attach_under,
    cut_entrances,
    delete_blocks,
    game_edges,
    graph_for_game,
    insert_beside,
    node_of_game,
    splice_out,
    tree_from,
    write_mark,
)
from app.services.rbac.enforcement import require_visible_media
from app.services.rbac.permissions import PERM_SELF_PERSONAL_NOTES
from app.services.rbac.resolver import Viewer, get_viewer, require_manage_catalog

router = APIRouter(prefix="/api/game-choice", tags=["Game Choice"])

GAME_NOT_FOUND = "Game not found."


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


def _validate_kind(kind) -> str:
    if kind not in NODE_KINDS:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown node kind '{kind}'. Expected one of: {', '.join(NODE_KINDS)}.",
        )
    return kind


def _validate_title(title) -> str:
    cleaned = (title or "").strip()
    if not cleaned:
        raise HTTPException(status_code=422, detail="A node needs a title.")
    return cleaned


def _blank_to_none(value):
    """Trimmed text, or None for a blank one."""
    return (value or "").strip() or None


def _validated_edge(
    db: Session, game_id, *, kind, from_node_id, to_node_id, title, content
) -> tuple[str, str | None, str | None]:
    """
    Check one edge as it would be stored - a new one, or a PATCH merged onto
    the row - and return its (kind, title, content), trimmed, blanks as None.

    The CHECKs on the table say the same about each row, so Pull cannot write
    what this refuses; the same-game rule is the router's alone, because a
    CHECK cannot see across rows.
    """
    if kind not in EDGE_KINDS:
        raise HTTPException(
            status_code=422,
            detail=f"Unknown edge kind '{kind}'. Expected one of: {', '.join(EDGE_KINDS)}.",
        )
    title, content = _blank_to_none(title), _blank_to_none(content)
    if kind == LINK_KIND:
        if to_node_id is None:
            raise HTTPException(status_code=422, detail="A link must lead to a block.")
        if title is not None or content is not None:
            raise HTTPException(
                status_code=422, detail="A link carries no title or description."
            )
        if to_node_id == from_node_id:
            raise HTTPException(
                status_code=422, detail="A link cannot lead back to its own block."
            )
    elif title is None:
        raise HTTPException(status_code=422, detail="A branch needs a title.")
    # 422, not 404: the missing thing is a value in the payload, and the edge's
    # game_id is denormalised, so every end it names must belong to that game.
    for end in (from_node_id, to_node_id):
        if end is not None and node_of_game(db, end, game_id) is None:
            raise HTTPException(
                status_code=422,
                detail="Both ends of an edge must be blocks of the same game.",
            )
    return kind, title, content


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


def _mark_response(row, *, node_id=None, edge_id=None) -> dict:
    """The stored mark, or the empty one a removed mark reads back as."""
    if row is None:
        return {
            "id": None,
            "node_id": node_id,
            "edge_id": edge_id,
            "done": False,
            "note": None,
        }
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
    """Every node and edge of the game's graph, and the viewer's own marks."""
    _require_game(db, viewer, game_id)
    return graph_for_game(db, game_id, _viewer_marks_user(viewer))


# ==========================================
# NODES (manage.catalog)
# ==========================================


@router.post(
    "/nodes",
    response_model=schemas.GameChoiceNodeResponse,
    status_code=201,
    summary="Create Node",
)
def create_node(
    payload: schemas.GameChoiceNodeCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    _require_game(db, admin, payload.game_id)
    row = models.GameChoiceNode(
        system_id=uuid.uuid4(),
        game_id=payload.game_id,
        kind=_validate_kind(payload.kind),
        title=_validate_title(payload.title),
        content=_blank_to_none(payload.content),
        sort_index=payload.sort_index or 0,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.patch(
    "/nodes/{node_id}",
    response_model=schemas.GameChoiceNodeResponse,
    summary="Update Node",
)
def update_node(
    node_id: str,
    payload: schemas.GameChoiceNodeUpdate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Changes only the fields sent. A node never moves to another game."""
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    data = payload.model_dump(exclude_unset=True)
    if "kind" in data:
        row.kind = _validate_kind(data["kind"])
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
    summary="Delete Node",
)
def delete_node(
    node_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Removes the node alone, in one commit with everything that goes with it.
    It is first taken out of the graph as /detach does - what led to it goes
    on to the one block it led to, or is left open - then deleted with the
    edges out of it, every mark on it, and every save's link to it.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    splice_out(db, row, game_edges(db, row.game_id))
    delete_blocks(db, [row.system_id])
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/nodes/{node_id}/detach",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove A Node From The Story",
)
def detach_node(
    node_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Takes the node out of the graph's connections and keeps it. Every edge
    into it goes on to the block it leads to, when it leads to exactly one;
    otherwise a branch into it leads nowhere and a link into it is deleted.
    Its own branches stay on it, leading nowhere; its own links are deleted.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    splice_out(db, row, game_edges(db, row.game_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


def _move_target(db: Session, row, payload):
    """
    The block or the branch a move names, checked: exactly one of them, of
    the node's own game, not the node itself nor one of its branches, and a
    branch that is not a link and leads nowhere yet.
    """
    if (payload.to_node_id is None) == (payload.to_edge_id is None):
        raise HTTPException(
            status_code=422, detail="Move a block under one block or one branch."
        )
    if payload.to_node_id is not None:
        target = node_of_game(db, payload.to_node_id, row.game_id)
        if target is None:
            raise HTTPException(
                status_code=422, detail="The target must be a block of the same game."
            )
        if target.system_id == row.system_id:
            raise HTTPException(
                status_code=422, detail="A block cannot move under itself."
            )
        return target, None
    branch = db.get(models.GameChoiceEdge, payload.to_edge_id)
    if branch is None or branch.game_id != row.game_id:
        raise HTTPException(
            status_code=422, detail="The target must be a branch of the same game."
        )
    if branch.kind == LINK_KIND:
        raise HTTPException(
            status_code=422, detail="Only a branch takes a next block, not a link."
        )
    if branch.from_node_id == row.system_id:
        raise HTTPException(status_code=422, detail="A block cannot move under itself.")
    if branch.to_node_id is not None:
        raise HTTPException(
            status_code=409, detail="This branch already leads to a block."
        )
    return None, branch


@router.post(
    "/nodes/{node_id}/move",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Move A Node",
)
def move_node(
    node_id: str,
    payload: schemas.GameChoiceMove,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Moves the node under another block (a new link from it) or under a
    branch that leads nowhere (its next part), in one commit.

    Alone, the node is first taken out as /detach does. With `with_tree`, it
    keeps every edge out of it and what follows it moves along: only the
    ways into it from outside its tree are closed, and a target inside that
    tree is refused, since the moved part would have no way in.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    under_node, under_branch = _move_target(db, row, payload)
    edges = game_edges(db, row.game_id)
    if payload.with_tree:
        nodes = graph_for_game(db, row.game_id, None)["nodes"]
        tree = tree_from(nodes, edges, row.system_id)
        anchor = under_node.system_id if under_node else under_branch.from_node_id
        if anchor in tree:
            raise HTTPException(
                status_code=422, detail="A block cannot move under what follows it."
            )
        cut_entrances(db, row, edges, tree)
    else:
        splice_out(db, row, edges)
    attach_under(db, row, under_node=under_node, under_branch=under_branch)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


INSERT_POSITIONS = ("after", "before")


@router.post(
    "/nodes/{node_id}/insert",
    response_model=schemas.GameChoiceNodeResponse,
    status_code=201,
    summary="Insert A Node After Or Before Another",
)
def insert_node(
    node_id: str,
    payload: schemas.GameChoiceInsert,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Creates a block and puts it into the story beside this one, in one
    commit. After: the new block takes over every edge out of this one, and
    this one links to it (A -> B and C becomes A -> D -> B and C). Before:
    every edge into this one from another block leads to the new block
    instead, and the new block links to this one. The new block goes after
    every block already in the game by sort_index.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    if payload.position not in INSERT_POSITIONS:
        raise HTTPException(
            status_code=422,
            detail="Insert a block 'after' or 'before' another.",
        )
    last = (
        db.query(func.max(models.GameChoiceNode.sort_index))
        .filter(models.GameChoiceNode.game_id == row.game_id)
        .scalar()
    )
    new = models.GameChoiceNode(
        system_id=uuid.uuid4(),
        game_id=row.game_id,
        kind=_validate_kind(payload.kind),
        title=_validate_title(payload.title),
        content=_blank_to_none(payload.content),
        sort_index=0 if last is None else last + 1,
    )
    db.add(new)
    # The block must exist before an edge's foreign key names it.
    db.flush()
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


def _tree_ids(db: Session, row) -> list:
    """The node's tree, the node first and the rest in graph order."""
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
    summary="Get A Node And What Follows It",
)
def get_tree(
    node_id: str,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    The blocks DELETE /tree would delete and a move with `with_tree` would
    carry: the node, and every block reachable from it that no root reaches
    without passing through it. Read like the graph.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, viewer, row.game_id)
    return {"node_ids": _tree_ids(db, row)}


@router.delete(
    "/nodes/{node_id}/tree",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete A Node And What Follows It",
)
def delete_tree(
    node_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Deletes the node's tree (as GET /tree reads it) in one commit, each
    block as a single delete would take it, except that nothing is joined:
    a branch into the tree from a block that stays leads nowhere, and a link
    into it is deleted.
    """
    row = _get_node_or_404(db, node_id)
    _require_game(db, admin, row.game_id)
    delete_blocks(db, _tree_ids(db, row))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ==========================================
# EDGES (manage.catalog)
# ==========================================


@router.post(
    "/edges",
    response_model=schemas.GameChoiceEdgeResponse,
    status_code=201,
    summary="Create Edge",
)
def create_edge(
    payload: schemas.GameChoiceEdgeCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Draws one branch or link out of a block of the game. Rejoining and cycles
    are allowed, and a branch may lead back to its own block; a link may not.
    """
    _require_game(db, admin, payload.game_id)
    kind, title, content = _validated_edge(
        db,
        payload.game_id,
        kind=payload.kind,
        from_node_id=payload.from_node_id,
        to_node_id=payload.to_node_id,
        title=payload.title,
        content=payload.content,
    )
    row = models.GameChoiceEdge(
        system_id=uuid.uuid4(),
        game_id=payload.game_id,
        kind=kind,
        from_node_id=payload.from_node_id,
        to_node_id=payload.to_node_id,
        title=title,
        content=content,
        sort_index=payload.sort_index or 0,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


@router.patch(
    "/edges/{edge_id}",
    response_model=schemas.GameChoiceEdgeResponse,
    summary="Update Edge",
)
def update_edge(
    edge_id: str,
    payload: schemas.GameChoiceEdgeUpdate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Changes only the fields sent, then validates the merged row as a new one.
    `to_node_id: null` clears a branch's next part. A branch may switch
    between choice and condition; a branch never becomes a link, nor a link a
    branch.
    """
    row = _get_edge_or_404(db, edge_id)
    _require_game(db, admin, row.game_id)
    data = payload.model_dump(exclude_unset=True)
    kind = data.get("kind", row.kind)
    if kind != row.kind and not (kind in BRANCH_KINDS and row.kind in BRANCH_KINDS):
        raise HTTPException(
            status_code=422,
            detail="An edge may only switch between choice and condition.",
        )
    to_node_id = data["to_node_id"] if "to_node_id" in data else row.to_node_id
    kind, title, content = _validated_edge(
        db,
        row.game_id,
        kind=kind,
        from_node_id=row.from_node_id,
        to_node_id=to_node_id,
        title=data["title"] if "title" in data else row.title,
        content=data["content"] if "content" in data else row.content,
    )
    row.kind, row.to_node_id, row.title, row.content = kind, to_node_id, title, content
    if "sort_index" in data:
        row.sort_index = data["sort_index"] or 0
    db.commit()
    db.refresh(row)
    return row


@router.post(
    "/edges/{edge_id}/next",
    response_model=schemas.GameChoiceNextResponse,
    status_code=201,
    summary="Create The Next Block Of A Branch",
)
def create_next(
    edge_id: str,
    payload: schemas.GameChoiceNextCreate,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """
    Creates a new block in the branch's game and points the branch at it, in
    one transaction. The block goes after every block already in the game.
    A link always leads somewhere already (422); so may a branch (409).
    """
    edge = _get_edge_or_404(db, edge_id)
    _require_game(db, admin, edge.game_id)
    if edge.kind == LINK_KIND:
        raise HTTPException(
            status_code=422, detail="Only a branch takes a next block, not a link."
        )
    if edge.to_node_id is not None:
        raise HTTPException(
            status_code=409, detail="This branch already leads to a block."
        )
    last = (
        db.query(func.max(models.GameChoiceNode.sort_index))
        .filter(models.GameChoiceNode.game_id == edge.game_id)
        .scalar()
    )
    node = models.GameChoiceNode(
        system_id=uuid.uuid4(),
        game_id=edge.game_id,
        kind=_validate_kind(payload.kind),
        title=_validate_title(payload.title),
        content=_blank_to_none(payload.content),
        sort_index=0 if last is None else last + 1,
    )
    db.add(node)
    # The block must exist before the branch's foreign key names it.
    db.flush()
    edge.to_node_id = node.system_id
    db.commit()
    db.refresh(node)
    db.refresh(edge)
    return {"node": node, "edge": edge}


@router.delete(
    "/edges/{edge_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete Edge",
)
def delete_edge(
    edge_id: str,
    db: Session = Depends(get_db),
    admin: Viewer = Depends(require_manage_catalog),
):
    """Removes one edge and its marks. The blocks it joins are untouched."""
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
    summary="Mark A Node",
)
def mark_node(
    node_id: str,
    payload: schemas.GameChoiceMarkWrite,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    Sets the viewer's own mark on one node. Not done and no note removes it,
    and the response then carries `id: null`.
    """
    _authorize_mark(viewer)
    node = _get_node_or_404(db, node_id)
    _require_game(db, viewer, node.game_id)
    row = write_mark(
        db,
        viewer.user_id,
        node.game_id,
        node_id=node.system_id,
        done=payload.done,
        note=payload.note,
    )
    db.commit()
    if row is not None:
        db.refresh(row)
    return _mark_response(row, node_id=node.system_id)


@router.put(
    "/edges/{edge_id}/mark",
    response_model=schemas.GameChoiceMarkResponse,
    summary="Mark An Edge",
)
def mark_edge(
    edge_id: str,
    payload: schemas.GameChoiceMarkWrite,
    db: Session = Depends(get_db),
    viewer: Viewer = Depends(get_viewer),
):
    """
    The same as marking a node, for one branch. A link is only the arrow
    between two blocks, so it takes no mark (422).
    """
    _authorize_mark(viewer)
    edge = _get_edge_or_404(db, edge_id)
    _require_game(db, viewer, edge.game_id)
    if edge.kind == LINK_KIND:
        raise HTTPException(
            status_code=422, detail="Only blocks and branches can be marked."
        )
    row = write_mark(
        db,
        viewer.user_id,
        edge.game_id,
        edge_id=edge.system_id,
        done=payload.done,
        note=payload.note,
    )
    db.commit()
    if row is not None:
        db.refresh(row)
    return _mark_response(row, edge_id=edge.system_id)
