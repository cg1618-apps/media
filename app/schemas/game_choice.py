"""Game choice graph request/response schemas."""

from typing import List, Optional
from uuid import UUID

from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class GameChoiceGroupCreate(BaseModel):
    """One new named group. The name is checked by the router."""

    game_id: UUID
    name: Optional[str] = None
    sort_index: Optional[int] = None


class GameChoiceGroupUpdate(BaseModel):
    """Partial: only the fields sent are changed. The game never changes."""

    name: Optional[str] = None
    sort_index: Optional[int] = None


class GameChoiceGroupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(validation_alias=AliasChoices("system_id", "id"))
    game_id: UUID
    name: str
    sort_index: int


class GameChoiceItemFields(BaseModel):
    """
    What a new item carries. `type` defaults to a block and a block's `kind`
    to a part; a choice or a condition takes no kind. `type`, `kind` and
    `title` are plain strings here and checked by the router, so a bad value
    answers with the same one-line `detail` every other refusal on this
    router carries.
    """

    type: Optional[str] = "block"
    kind: Optional[str] = None
    title: Optional[str] = None
    content: Optional[str] = None


class GameChoiceNodeCreate(GameChoiceItemFields):
    """One new item, unconnected, in the main story or in `group_id`."""

    game_id: UUID
    group_id: Optional[UUID] = None
    sort_index: Optional[int] = None


class GameChoiceNodeUpdate(BaseModel):
    """
    Partial: only the fields sent are changed, and the merged item is checked
    as a new one. Turning a block into a choice or a condition drops its kind;
    turning one into a block gives it `kind`, or a part. The game and the
    group never change.
    """

    type: Optional[str] = None
    kind: Optional[str] = None
    title: Optional[str] = None
    content: Optional[str] = None
    sort_index: Optional[int] = None


class GameChoiceNodeResponse(BaseModel):
    """A stored item. The table's `system_id` is sent as `id`."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(validation_alias=AliasChoices("system_id", "id"))
    game_id: UUID
    group_id: Optional[UUID] = None
    type: str
    kind: Optional[str] = None
    title: str
    content: Optional[str] = None
    sort_index: int


class GameChoiceInsert(GameChoiceItemFields):
    """The item to put right after or right before another: `position` is
    "after" or "before"."""

    position: Optional[str] = None


class GameChoiceLink(BaseModel):
    """
    Where an item is connected under: `to_node_id`, an item of the same group.
    `keep` adds one more connection and changes nothing else. Otherwise the
    item is first unlinked - with what follows it (`with_tree`, the default)
    or alone.
    """

    to_node_id: UUID
    with_tree: bool = True
    keep: bool = False


class GameChoiceUnlink(BaseModel):
    """`with_tree`: cut the item and what follows it off from the rest, or
    (false) take the item alone out and join its neighbours."""

    with_tree: bool = True


class GameChoiceEdgeCreate(BaseModel):
    """One new connection, from one item to another of the same group."""

    game_id: UUID
    from_node_id: UUID
    to_node_id: UUID
    sort_index: Optional[int] = None


class GameChoiceEdgeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID = Field(validation_alias=AliasChoices("system_id", "id"))
    game_id: UUID
    from_node_id: UUID
    to_node_id: UUID
    sort_index: int


class GameChoiceTreeResponse(BaseModel):
    """The items an item's tree holds - itself first - in graph order."""

    node_ids: List[UUID]


class GameChoiceMarkWrite(BaseModel):
    """The whole of the viewer's mark on one item."""

    done: bool = False
    note: Optional[str] = None


class GameChoiceMarkResponse(BaseModel):
    """
    The viewer's mark. `id` is None when the write left nothing to keep - not
    done and no note - and the row was removed rather than stored empty.
    """

    model_config = ConfigDict(from_attributes=True)

    id: Optional[UUID] = Field(default=None, validation_alias=AliasChoices("system_id", "id"))
    node_id: UUID
    done: bool = False
    note: Optional[str] = None


class GameChoiceGraphResponse(BaseModel):
    """Everything one game's graph draws, plus the viewer's own marks."""

    groups: List[GameChoiceGroupResponse]
    nodes: List[GameChoiceNodeResponse]
    edges: List[GameChoiceEdgeResponse]
    marks: List[GameChoiceMarkResponse]
