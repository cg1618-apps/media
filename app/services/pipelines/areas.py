"""
Pull areas: what a Pull of less than the whole sheet restores.

An area names its OWN tabs and its CHILD tabs. A Pull of it restores, in the
restore order (tabs.SHEET_TABS):

- its PARENT tabs whole - every tab its own and child tabs cite, directly or
  through another parent (SheetTab.parents), so whatever a restored row
  points at is there;
- its own tabs whole - except Media, which an entry area pulls filtered to
  its media_type;
- its child tabs filtered to the rows that cite the area's rows: a row is
  kept when one of its links onto an own or child tab names a row that tab
  kept, or - for a tab that cites itself (Note's parent_id) - a row of its
  own that is kept.

Media and the entry tabs are never pulled as somebody else's parent. Pulling
Media whole would add `media` rows with no entry row behind them, and pulling
another entry type is that type's own area. A child row citing an entry this
database lacks is skipped and reported, or fails its tab, as it would in
Pull All.
"""

from dataclasses import dataclass
from typing import Callable, Optional

from app.services.pipelines.legacy_names import legacy_cell_values
from app.services.pipelines.tabs import MEDIA_TYPE_FOR_TAB, TAB_BY_NAME, TAB_NAMES
from app.services.rbac.gated_types import gated_types
from app.utils.formatter import parse_row_to_dict


@dataclass(frozen=True)
class Area:
    key: str
    label: str
    own: tuple[str, ...]
    children: tuple[str, ...] = ()
    # Entry areas: the hyphenated media_type their Media rows are filtered to.
    media_type: Optional[str] = None


# Every entry area's children: the tabs whose rows hang off an entry.
ENTRY_CHILDREN: tuple[str, ...] = (
    "User Media List",
    "Order Item",
    "Media Relation",
    "Plan Next",
    "Quote",
    "Character Casting",
    "Character Casting Voice",
    "Meme",
    "User Favorite",
    "Note",
    "Note Mark",
    "Needs Work",
    "Media Source",
    "Source Value",
    "Media Content Label",
)
_GAME_CHILDREN = (
    "Game Copy",
    "Game Choice Group",
    "Game Choice Node",
    "Game Choice Edge",
    "Game Choice Mark",
    "Game Note Section",
)
# The children only some types have.
TYPE_CHILDREN: dict[str, tuple[str, ...]] = {
    "book": ("Book Unit", "User Book Unit Rating"),
    "game": _GAME_CHILDREN,
    "h-game": _GAME_CHILDREN + ("User Highlight Group Order",),
    "h-comic": ("User Highlight Group Order",),
}


def _entry_area(tab: str, media_type: str) -> Area:
    return Area(
        key=media_type,
        label=tab,
        own=("Media", tab),
        children=ENTRY_CHILDREN + TYPE_CHILDREN.get(media_type, ()),
        media_type=media_type,
    )


AREAS: dict[str, Area] = {
    area.key: area
    for area in (
        *(_entry_area(tab, media_type) for tab, media_type in MEDIA_TYPE_FOR_TAB.items()),
        Area(
            key="groups",
            label="Groups",
            own=("Collection", "Franchise", "Series"),
            children=(
                "Franchise Relation",
                "Series Relation",
                "User Rating",
                "Plan Next",
                "Note",
                "Note Mark",
                "Needs Work",
                "Franchise Content Label",
                "Collection Content Label",
                "Series Content Label",
            ),
        ),
        Area(
            key="orders",
            label="Order lists",
            own=("Order List", "Order Section", "Order Item"),
            children=("Order Follow", "Order Follow Skip"),
        ),
        Area(
            key="options",
            label="Options",
            own=(
                "System Options",
                "System Option Scope",
                "System Option Usage",
                "System Option Alias",
            ),
        ),
        Area(key="system-configs", label="System Configs", own=("System Configs",)),
        Area(key="seasonal", label="Seasonal", own=("Seasonal",)),
    )
}

# Never pulled whole as another tab's parent (see the module docstring).
NEVER_A_PARENT: frozenset[str] = frozenset({"Media", *MEDIA_TYPE_FOR_TAB})


class UnknownArea(ValueError):
    """The area named is not one Pull restores."""


def get_area(key: str) -> Area:
    try:
        return AREAS[key]
    except KeyError:
        raise UnknownArea(f"Unknown pull area: {key}") from None


def is_gated(area: Area) -> bool:
    """True for a gated type's area, offered only to a session that may see it."""
    return area.media_type in gated_types()


def parent_tabs(area: Area) -> set[str]:
    """Every tab the area's own and child tabs cite, transitively, that is
    pulled whole as a parent."""
    pulled = set(area.own) | set(area.children)
    parents: set[str] = set()
    pending = list(pulled)
    while pending:
        tab = pending.pop()
        for link in TAB_BY_NAME[tab].parents:
            parent = link.parent
            if parent in pulled or parent in parents or parent in NEVER_A_PARENT:
                continue
            parents.add(parent)
            pending.append(parent)
    return parents


def area_tabs(area: Area) -> list[str]:
    """The tabs a Pull of the area restores, in restore order."""
    included = parent_tabs(area) | set(area.own) | set(area.children)
    return [tab for tab in TAB_NAMES if tab in included]


def _cell(row: dict, column: str) -> str:
    return str(row.get(column) or "").strip().casefold()


def _key(row: dict, columns: tuple[str, ...]) -> Optional[tuple[str, ...]]:
    values = tuple(_cell(row, column) for column in columns)
    return values if all(values) else None


RowSelector = Callable[[list, list], list]


def row_selector(
    area: Area, tab: str, kept: dict[str, list[dict]]
) -> Optional[RowSelector]:
    """
    How the area narrows `tab`'s rows, given the rows each earlier tab of the
    Pull kept (`kept`, by tab, as {header: cell} dicts); None to pull the tab
    whole.
    """
    if tab == "Media" and area.media_type:
        return lambda headers, rows: [
            row for row in rows
            if _cell(_as_dict(tab, headers, row), "media_type") == area.media_type
        ]
    if tab not in area.children:
        return None

    filtered = set(area.own) | set(area.children)
    links = [
        link for link in TAB_BY_NAME[tab].parents
        if link.columns and link.parent in filtered
    ]
    outer = [link for link in links if link.parent != tab]
    self_links = [link for link in links if link.parent == tab]
    wanted = {
        index: {
            key
            for parent_row in kept.get(link.parent, [])
            if (key := _key(parent_row, link.parent_columns)) is not None
        }
        for index, link in enumerate(outer)
    }

    def select(headers: list, rows: list) -> list:
        cells = [_as_dict(tab, headers, row) for row in rows]
        chosen = {
            index
            for index, row in enumerate(cells)
            if any(
                _key(row, link.columns) in wanted[n]
                for n, link in enumerate(outer)
            )
        }
        # A tab that cites itself keeps the rows hanging off a kept row, to
        # any depth: a note nested under an entry's note is the entry's too.
        for link in self_links:
            grew = True
            while grew:
                own_keys = {
                    _key(cells[i], link.parent_columns) for i in chosen
                } - {None}
                more = {
                    index
                    for index, row in enumerate(cells)
                    if index not in chosen and _key(row, link.columns) in own_keys
                }
                chosen |= more
                grew = bool(more)
        return [row for index, row in enumerate(rows) if index in chosen]

    return select


def _as_dict(tab: str, headers: list, row: list) -> dict:
    """A sheet row as {header: cell}, with an older sheet's spellings mapped
    onto the current ones (legacy_cell_values)."""
    return legacy_cell_values(tab, parse_row_to_dict(headers, row))
