"""Order request/response schemas."""

from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.counts import NonNegativeCounts

# ==========================================
# ITEM
# ==========================================


class OrderItemBase(BaseModel):
    media_type: Optional[str] = None
    entry_id: Optional[UUID] = None
    # The part this step sits in, or None for an unfiled step. Parts do not
    # move a step: reading order is `position` alone, and an unfiled step may
    # sit before, between or after parts.
    section_id: Optional[UUID] = None
    position: Optional[float] = None
    ep_start: Optional[float] = None
    ep_end: Optional[float] = None
    # "Essential" | "Recommended" | "Normal" | "Optional". Validated against
    # ITEM_IMPORTANCE by the item endpoints; a step carries exactly one rung.
    importance: Optional[str] = "Normal"
    note: Optional[str] = None


class OrderItemCreate(NonNegativeCounts, OrderItemBase):
    """`list_id` comes from the path, so it is not part of the body."""


class OrderItemUpdate(NonNegativeCounts, OrderItemBase):
    pass


class OrderItemResponse(OrderItemBase):
    system_id: UUID
    list_id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class OrderItemResolved(OrderItemResponse):
    """
    An item plus the referenced entry's display data, resolved server-side.

    Resolution cannot be left to the frontend: a collection-scoped order spans
    franchises, so the page has no reason to already hold those entries.
    `missing` is True when `entry_id` no longer exists (entries are FK-less).
    """

    missing: bool = False
    display_name: Optional[str] = None
    # The entry's release date as stored, at whatever precision it carries:
    # "2018-09-01", "NOV 2025" or "2023". None when the entry has no date.
    release_display: Optional[str] = None
    cover_image_file: Optional[str] = None
    cover_image_focus: Optional[str] = None
    franchise_id: Optional[UUID] = None
    status: Optional[str] = None
    total_episodes: Optional[int] = None
    # Anime only, and a label rather than a count - "0", "14.5" and "17.5A"
    # are all real values, so consumers must test for None, never falsiness.
    ep_special: Optional[str] = None


# ==========================================
# SECTION
# ==========================================


class OrderSectionBase(BaseModel):
    section_name: Optional[str] = None
    position: Optional[float] = None
    remark: Optional[str] = None


class OrderSectionCreate(OrderSectionBase):
    """`list_id` comes from the path, so it is not part of the body."""


class OrderSectionUpdate(OrderSectionBase):
    pass


class OrderSectionResponse(OrderSectionBase):
    system_id: UUID
    list_id: UUID
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# LIST
# ==========================================


class OrderListBase(BaseModel):
    franchise_id: Optional[UUID] = None
    collection_id: Optional[UUID] = None
    series_id: Optional[UUID] = None
    list_name: Optional[str] = None
    list_type: Optional[str] = "Custom"
    is_default: Optional[bool] = False
    is_most_recommended: Optional[bool] = False
    # None for a hand-built list; "release" for one whose steps are generated.
    auto_source: Optional[str] = None
    sort_index: Optional[float] = None
    remark: Optional[str] = None


class OrderListCreate(OrderListBase):
    pass


class OrderListUpdate(OrderListBase):
    pass


class OrderListResponse(OrderListBase):
    system_id: UUID
    # The id the SPA puts in the URL. Never gated: a viewer allowed to see the
    # entry must be able to link to it.
    public_id: int
    item_count: int = 0
    # Distinct media types among the items, in a fixed order. One entry means a
    # single-type order; several mean a cross-type one. Derived, not stored.
    media_types: List[str] = []
    # Nullable in the database, and a blank Google Sheets cell parses to None
    # on Pull, so one timestamp-less row must not fail the whole list endpoint.
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class OrderListDetailResponse(OrderListResponse):
    # `items` stays a flat list in reading order, parts included - the guide
    # reads top to bottom and a nested shape would make that the client's job
    # to flatten. `sections` carries the part names and remarks, and each item
    # names its section_id, so the page wraps each run of adjacent steps
    # sharing a section into one part box by walking the flat list once. A
    # part's steps are always adjacent, so one part is always one box.
    items: List[OrderItemResolved] = []
    sections: List[OrderSectionResponse] = []


# ==========================================
# CANDIDATES
# ==========================================


class OrderCandidate(BaseModel):
    """One entry the admin may add as a step, flattened across media types."""

    media_type: str
    entry_id: UUID
    display_name: Optional[str] = None
    release_display: Optional[str] = None
    # Every title the entry answers to, lowercased, so the picker can match a
    # query against any language and not only the displayed name.
    search_names: List[str] = []
    cover_image_file: Optional[str] = None
    cover_image_focus: Optional[str] = None
    franchise_id: Optional[UUID] = None
    status: Optional[str] = None
    total_episodes: Optional[int] = None
    ep_special: Optional[str] = None


# ==========================================
# REORDER
# ==========================================


class OrderSectionPosition(BaseModel):
    """One part's new position, for the reorder that moves it."""

    section_id: UUID
    position: float = Field(allow_inf_nan=False)


class OrderReorder(BaseModel):
    """
    Ordered item ids; positions are renumbered 1..N to match.

    `section_ids` optionally files each step at the same time, one entry per
    item id and in the same order, None meaning unfiled. Order and part travel
    together because a drag changes both at once: committing them as two
    requests would leave the guide in a state the admin never asked for -
    reordered but still filed under the part the step was dragged out of.

    Omitting `section_ids` leaves every step filed where it already is, which
    is what a pure reorder wants.
    """

    item_ids: List[UUID]
    section_ids: Optional[List[Optional[UUID]]] = None
    # Every part of the list exactly once, with the position it is drawn at.
    # Moving a part changes the step order and where an empty part is anchored
    # among the steps, so both have to land in one commit. Positions rather
    # than a bare id order, because an empty part's position is a fractional
    # anchor between two steps' 1..N positions - renumbering parts to 1..N
    # would draw every empty part after the wrong step.
    # Omitting it leaves every part where it already is.
    section_positions: Optional[List[OrderSectionPosition]] = None


# ==========================================
# SHEET SYNC
# ==========================================


class OrderListSheetSync(OrderListCreate):
    """Schema for Google Sheets Order List sync, including timestamps."""

    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class OrderItemSheetSync(OrderItemCreate):
    """Schema for Google Sheets Order Item sync, including timestamps."""

    list_id: Optional[UUID] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class OrderSectionSheetSync(OrderSectionCreate):
    """Schema for Google Sheets Order Section sync, including timestamps."""

    list_id: Optional[UUID] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# ==========================================
# FOLLOW
# ==========================================


class OrderFollowStep(BaseModel):
    """One step of a followed order, as the follower's progress sees it."""

    # 1-based place in the order's reading order, over the steps the viewer
    # can see - the "N" of "step N / total".
    number: int
    # "done" | "active" | "pending" - see app/services/domain/order_follow.py.
    state: str
    # The step's id for the skip endpoints: the order_item's system_id, or the
    # entry's for a built-in order's generated step. The same id the order
    # detail endpoint gives the step as `system_id`.
    step_id: Optional[UUID] = None
    # The follower has marked this step to skip; it is never next.
    skipped: bool = False
    media_type: Optional[str] = None
    entry_id: Optional[UUID] = None
    # The entry's own short id, for its /<type>/<public_id> link.
    public_id: Optional[int] = None
    display_name: Optional[str] = None
    ep_start: Optional[float] = None
    ep_end: Optional[float] = None
    importance: Optional[str] = None
    note: Optional[str] = None
    # The part the step sits in, or None for an unfiled step.
    section_name: Optional[str] = None
    # Whether the entry is out yet, as of today in Taipei - see
    # app/utils/release_date.is_unreleased. None for a missing entry.
    released: Optional[bool] = None


class OrderFollowList(BaseModel):
    """The followed order itself, enough to name and link it."""

    system_id: UUID
    public_id: int
    list_name: Optional[str] = None
    auto_source: Optional[str] = None


class OrderFollowOwner(BaseModel):
    """The group the order belongs to: a franchise, series or collection."""

    tier: str
    system_id: UUID
    public_id: Optional[int] = None
    display_name: Optional[str] = None


class OrderFollowRequest(BaseModel):
    """
    PUT /lists/{id}/follow's optional body. `importance` is the lowest rung
    the follower wants shown as next; omitted, a new follow is "Normal" and an
    existing one keeps its own.
    """

    importance: Optional[str] = None


class OrderFollowSummary(BaseModel):
    """One followed order and where the viewer stands in it."""

    list: OrderFollowList
    owner: OrderFollowOwner
    # The follow's own rung: "Essential" | "Recommended" | "Normal" |
    # "Optional". Only steps at or above it are next.
    importance: str = "Normal"
    # step_id of every step the follower has marked to skip.
    skipped: List[UUID] = []
    done: int
    total: int
    # Every step in progress - there may be several.
    now: List[OrderFollowStep] = []
    # The first step from the start that is pending, not skipped and at or
    # above the follow's importance, or None when none is left.
    up_next: Optional[OrderFollowStep] = None
    # Only when up_next is unreleased: the first candidate after it that is
    # out, or None when there is none.
    up_next_released: Optional[OrderFollowStep] = None


class OrderFollowOccurrence(BaseModel):
    """One step naming the entry, with what is next from it."""

    step: OrderFollowStep
    # The first later step that is pending, not skipped and at or above the
    # follow's importance.
    next: Optional[OrderFollowStep] = None
    # The lookahead behind `next`: the next Recommended and/or Essential
    # steps, at most two. See order_follow.next_steps.
    coming_up: List[OrderFollowStep] = []
    # Only when `next` is unreleased: the first candidate after it that is
    # out, or None when there is none.
    next_released: Optional[OrderFollowStep] = None


class OrderEntryFollow(BaseModel):
    """A followed order containing one entry: the entry detail panel's row."""

    list: OrderFollowList
    owner: OrderFollowOwner
    importance: str = "Normal"
    total: int
    # One per step that names the entry; a split run has several.
    occurrences: List[OrderFollowOccurrence] = []
