"""
The choice graph's reachability rules, on plain rows: which items are the
roots of a group, which items follow an item (its tree), and which items an
item leads on to. The router's link, unlink and delete endpoints act on these
answers; the API tests cover the writes.
"""

from types import SimpleNamespace

from app.services.domain.game_choice import graph_roots, next_items, tree_from


def _node(node_id, kind="part", sort_index=0, type="block", group_id=None):
    return SimpleNamespace(
        system_id=node_id,
        type=type,
        kind=kind if type == "block" else None,
        sort_index=sort_index,
        group_id=group_id,
    )


def _choice(node_id, sort_index=0, group_id=None):
    return _node(node_id, None, sort_index, type="choice", group_id=group_id)


def _edge(from_id, to_id):
    return SimpleNamespace(from_node_id=from_id, to_node_id=to_id)


# --- Roots -------------------------------------------------------------------


def test_the_start_blocks_are_the_roots():
    nodes = [_node("a", "start"), _node("b"), _node("x", "start", 5)]
    assert graph_roots(nodes, [_edge("a", "b")]) == ["a", "x"]


def test_only_a_block_can_be_a_start():
    """A choice never carries a kind; were one to slip through as `start` it
    would still not be a root. The mirror is the start block above."""
    odd = SimpleNamespace(
        system_id="c", type="choice", kind="start", sort_index=0, group_id=None
    )
    nodes = [odd, _node("a", sort_index=1)]
    # With no start, the roots are what nothing leads to - `c` is entered.
    assert graph_roots(nodes, [_edge("a", "c")]) == ["a"]


def test_without_a_start_the_roots_are_the_items_nothing_leads_to():
    nodes = [_node("a"), _choice("b", sort_index=1), _node("c", sort_index=2)]
    edges = [_edge("a", "b")]
    assert graph_roots(nodes, edges) == ["a", "c"]


def test_a_graph_that_is_one_loop_roots_at_its_first_item():
    nodes = [_node("b", sort_index=1), _choice("a", sort_index=0)]
    edges = [_edge("a", "b"), _edge("b", "a")]
    assert graph_roots(nodes, edges) == ["a"]


def test_an_empty_graph_has_no_roots():
    assert graph_roots([], []) == []


# --- The tree of an item -------------------------------------------------------


def test_the_tree_is_the_item_and_everything_only_it_reaches():
    # a -> b -> (choice) c -> d
    nodes = [_node("a", "start"), _node("b"), _choice("c"), _node("d")]
    edges = [_edge("a", "b"), _edge("b", "c"), _edge("c", "d")]
    assert tree_from(nodes, edges, "b") == {"b", "c", "d"}


def test_an_item_shared_with_another_path_is_not_in_the_tree():
    # a -> b -> s, and a -> s directly: s is reached without passing b.
    nodes = [_node("a", "start"), _node("b"), _node("s"), _node("t")]
    edges = [_edge("a", "b"), _edge("b", "s"), _edge("a", "s"), _edge("s", "t")]
    assert tree_from(nodes, edges, "b") == {"b"}


def test_a_loop_back_to_an_ancestor_does_not_drag_it_in():
    # a -> b -> c -> a (a return to the start)
    nodes = [_node("a", "start"), _node("b"), _choice("c")]
    edges = [_edge("a", "b"), _edge("b", "c"), _edge("c", "a")]
    assert tree_from(nodes, edges, "b") == {"b", "c"}


def test_a_loop_back_into_the_item_stays_in_its_tree():
    # a -> b -> c -> b
    nodes = [_node("a", "start"), _node("b"), _choice("c")]
    edges = [_edge("a", "b"), _edge("b", "c"), _edge("c", "b")]
    assert tree_from(nodes, edges, "b") == {"b", "c"}


def test_the_tree_of_the_only_root_is_everything_it_reaches():
    nodes = [_node("a", "start"), _node("b"), _node("lone")]
    edges = [_edge("a", "b")]
    assert tree_from(nodes, edges, "a") == {"a", "b"}


def test_an_item_another_root_reaches_survives_the_tree_of_a_root():
    nodes = [_node("a", "start"), _node("z", "start", 1), _node("m")]
    edges = [_edge("a", "m"), _edge("z", "m")]
    assert tree_from(nodes, edges, "a") == {"a"}


def test_an_item_no_root_reaches_is_in_the_tree_of_what_leads_to_it():
    # x is an island the start never reaches; b leads into it.
    nodes = [_node("a", "start"), _node("b"), _node("x"), _node("y")]
    edges = [_edge("a", "b"), _edge("b", "x"), _edge("x", "y"), _edge("y", "x")]
    assert tree_from(nodes, edges, "b") == {"b", "x", "y"}


def test_the_tree_is_computed_within_the_items_group():
    """The main story and group `g` are two stories side by side: `m` is
    shared in the main story, `gm` is reached only through `gb`."""
    nodes = [
        _node("a", "start"), _node("b"), _node("m"),
        _node("gs", "start", group_id="g"),
        _node("gb", group_id="g"),
        _node("gm", group_id="g"),
    ]
    edges = [
        _edge("a", "b"), _edge("b", "m"), _edge("a", "m"),
        _edge("gs", "gb"), _edge("gb", "gm"),
    ]
    assert tree_from(nodes, edges, "b") == {"b"}
    assert tree_from(nodes, edges, "gb") == {"gb", "gm"}


def test_a_group_without_a_start_roots_at_what_nothing_in_it_leads_to():
    """The main story's start does not make a group's first item entered:
    roots are per group."""
    nodes = [
        _node("a", "start"),
        _choice("g1", group_id="g"),
        _node("g2", sort_index=1, group_id="g"),
        _node("g3", sort_index=2, group_id="g"),
    ]
    edges = [_edge("g1", "g2"), _edge("g2", "g3"), _edge("g1", "g3")]
    # g1 is g's root, and it reaches g3 without passing g2.
    assert tree_from(nodes, edges, "g2") == {"g2"}
    assert tree_from(nodes, edges, "g1") == {"g1", "g2", "g3"}


# --- Where an item leads -------------------------------------------------------


def test_next_items_are_distinct_and_in_connection_order():
    edges = [
        _edge("b", "d"),
        _edge("b", "c"),
        _edge("b", "d"),
        _edge("a", "b"),
    ]
    assert next_items(edges, "b") == ["d", "c"]


def test_next_items_of_an_item_that_leads_nowhere_is_empty():
    assert next_items([_edge("a", "b")], "b") == []
