"""
SHEET_TABS order is the RESTORE order, and it is a contract now.

Steps 0-2 replaced the FK-less (media_type, entry_id) pairs with real foreign
keys. An out-of-order restore used to leave quiet orphans; it now raises a
ForeignKeyViolation at the tab's commit and rolls back every row on that tab.
For User Media List that is every user's entire list.

Each tab also declares the tabs its rows cite (SheetTab.parents); the tests at
the end hold those declarations to the models' foreign keys and to this order.

Metadata only; no database.
"""

import pytest

from app.services.pipelines.tabs import SHEET_TABS, TAB_BY_NAME, TAB_NAMES
from app.utils.credit_roles import credit_roles_for, tag_fields_for

MEDIA_TABS = [
    "Anime", "Anime Movie", "Movies", "TV Shows", "Cartoons",
    "Manga", "Book", "Comic", "Game",
]


def _at(name):
    assert name in TAB_NAMES, f"no {name!r} tab is registered"
    return TAB_NAMES.index(name)


def test_users_is_first():
    # Nothing points at users, and steps 3 and 5 add user_id to plan_next,
    # seasonal, note, meme and quote. First now means nothing moves later.
    assert _at("Users") == 0


def test_media_precedes_every_media_tab():
    # step 0: each detail table's system_id is an FK to media.system_id.
    for tab in MEDIA_TABS:
        assert _at("Media") < _at(tab), f"Media must precede {tab}"


def test_the_tiers_precede_media():
    # media.franchise_id and media.series_id are real FKs.
    assert _at("Collection") < _at("Franchise") < _at("Series") < _at("Media")


def test_user_media_list_follows_both_of_its_parents():
    # user_media_list.user_id -> users.id, .media_id -> media.system_id.
    assert _at("Users") < _at("User Media List")
    assert _at("Media") < _at("User Media List")


def test_user_media_list_follows_every_media_tab():
    """
    Not required by a foreign key - Media alone satisfies those - but a list
    row is meaningless without the entry it annotates, and a human reading the
    sheet during an environment switch expects it beside the catalogue.
    """
    for tab in MEDIA_TABS:
        assert _at(tab) < _at("User Media List")


def test_plan_next_and_seasonal_follow_users():
    """Both carry a NOT NULL user_id since step 3."""
    assert _at("Users") < _at("Plan Next")
    assert _at("Users") < _at("Seasonal")


def test_the_registry_has_no_duplicate_names():
    assert len(set(TAB_NAMES)) == len(TAB_NAMES)


def test_character_identity_sits_between_character_and_its_castings():
    # character_identity.character_id is a real FK, and a cast row's
    # identity_id must find its identity.
    assert _at("Character") < _at("Character Identity") < _at("Character Casting")


def test_needs_work_follows_every_owner_it_names():
    """needs_work's four owner columns are real FKs onto media and the tiers."""
    for tab in ("Collection", "Franchise", "Series", "Media"):
        assert _at(tab) < _at("Needs Work"), f"{tab} must precede Needs Work"


# ---------------------------------------------------------------------------
# The declared dependencies (SheetTab.parents) against the models and the order
# ---------------------------------------------------------------------------

# Foreign keys deliberately left undeclared: a collection's cover franchise
# points FORWARD (collection and franchise cite each other), and no order
# satisfies a cycle.
UNDECLARED_FOREIGN_KEYS: frozenset[tuple[str, str]] = frozenset(
    {("Collection", "Franchise")}
)


def _fk_parents(tab) -> set[str]:
    by_table = {t.model.__table__.name: t.name for t in SHEET_TABS}
    parents = {
        by_table[fk.column.table.name]
        for fk in tab.model.__table__.foreign_keys
        if fk.column.table.name in by_table
    }
    parents.discard(tab.name)
    return {p for p in parents if (tab.name, p) not in UNDECLARED_FOREIGN_KEYS}


def _hand_declared(tab) -> set[str]:
    """The links no foreign key states: an entry tab's credit and tag cells,
    the Character tab's tag cells, and a casting's FK-less entry pair."""
    if tab.media_type:
        targets = {role.target for role in credit_roles_for(tab.media_type)}
        tabs = {
            {"person": "Person", "studio": "Studio", "publisher": "Publisher"}[t]
            for t in targets
        }
        if tag_fields_for(tab.media_type):
            tabs.add("System Options")
        return tabs
    return {
        "Character": {"System Options"},
        "Character Casting": {"Media"},
    }.get(tab.name, set())


def _declared(tab) -> set[str]:
    return {link.parent for link in tab.parents} - {tab.name}


@pytest.mark.parametrize("tab", SHEET_TABS, ids=lambda t: t.name)
def test_every_foreign_key_is_declared_and_nothing_else_is(tab):
    assert _declared(tab) == _fk_parents(tab) | _hand_declared(tab)


@pytest.mark.parametrize("tab", SHEET_TABS, ids=lambda t: t.name)
def test_every_declared_parent_restores_first(tab):
    for parent in _declared(tab):
        assert _at(parent) < _at(tab.name), f"{parent} must precede {tab.name}"


@pytest.mark.parametrize("tab", SHEET_TABS, ids=lambda t: t.name)
def test_every_link_names_columns_the_sheet_carries(tab):
    """A link filters an area Pull by sheet cells, so each column it names
    must be one Backup writes - on the tab, and on the parent it cites."""
    written = {c.name for c in tab.model.__table__.columns} - set(tab.drop_columns)
    written |= {name for name, _fn in tab.extra_columns}
    for link in tab.parents:
        assert set(link.columns) <= written, (tab.name, link)
        parent = TAB_BY_NAME[link.parent]
        parent_written = {
            c.name for c in parent.model.__table__.columns
        } - set(parent.drop_columns)
        parent_written |= {name for name, _fn in parent.extra_columns}
        assert set(link.parent_columns) <= parent_written, (tab.name, link)
