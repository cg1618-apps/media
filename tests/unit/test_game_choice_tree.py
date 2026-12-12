"""
The choice graph's reachability rules, on plain rows: which blocks are the
roots, which blocks follow a block (its tree), and which block a block leads
on to. The router's move and delete endpoints act on these answers; the API
tests cover the writes.
"""

from types import SimpleNamespace

from app.services.domain.game_choice import graph_roots, next_blocks, tree_from


def _node(node_id, kind="part", sort_index=0):
    return SimpleNamespace(system_id=node_id, kind=kind, sort_index=sort_index)


def _edge(from_id, to_id, kind="link"):
    return SimpleNamespace(from_node_id=from_id, to_node_id=to_id, kind=kind)


# --- Roots -------------------------------------------------------------------


def test_the_start_blocks_are_the_roots():
    nodes = [_node("a", "start"), _node("b"), _node("x", "start", 5)]
    assert graph_roots(nodes, [_edge("a", "b")]) == ["a", "x"]


def test_without_a_start_the_roots_are_the_blocks_nothing_leads_to():
    nodes = [_node("a"), _node("b", sort_index=1), _node("c", sort_index=2)]
    edges = [_edge("a", "b"), _edge("c", "c", kind="choice")]
    # A branch looping onto its own block is not an entrance.
    assert graph_roots(nodes, edges) == ["a", "c"]


def test_a_graph_that_is_one_loop_roots_at_its_first_block():
    nodes = [_node("b", sort_index=1), _node("a", sort_index=0)]
    edges = [_edge("a", "b"), _edge("b", "a")]
    assert graph_roots(nodes, edges) == ["a"]


def test_an_empty_graph_has_no_roots():
    assert graph_roots([], []) == []


# --- The tree of a block ------------------------------------------------------


def test_the_tree_is_the_block_and_everything_only_it_reaches():
    # a -> b -> c -> d
    nodes = [_node("a", "start"), _node("b"), _node("c"), _node("d")]
    edges = [_edge("a", "b"), _edge("b", "c", kind="choice"), _edge("c", "d")]
    assert tree_from(nodes, edges, "b") == {"b", "c", "d"}


def test_a_block_shared_with_another_path_is_not_in_the_tree():
    # a -> b -> s, and a -> s directly: s is reached without passing b.
    nodes = [_node("a", "start"), _node("b"), _node("s"), _node("t")]
    edges = [_edge("a", "b"), _edge("b", "s"), _edge("a", "s"), _edge("s", "t")]
    assert tree_from(nodes, edges, "b") == {"b"}


def test_a_loop_back_to_an_ancestor_does_not_drag_it_in():
    # a -> b -> c -> a (a return to the start)
    nodes = [_node("a", "start"), _node("b"), _node("c")]
    edges = [_edge("a", "b"), _edge("b", "c"), _edge("c", "a")]
    assert tree_from(nodes, edges, "b") == {"b", "c"}


def test_a_branch_leading_nowhere_adds_nothing():
    nodes = [_node("a", "start"), _node("b")]
    edges = [_edge("a", "b"), _edge("b", None, kind="condition")]
    assert tree_from(nodes, edges, "b") == {"b"}


def test_the_tree_of_the_only_root_is_everything_it_reaches():
    nodes = [_node("a", "start"), _node("b"), _node("lone")]
    edges = [_edge("a", "b")]
    assert tree_from(nodes, edges, "a") == {"a", "b"}


def test_a_block_another_root_reaches_survives_the_tree_of_a_root():
    nodes = [_node("a", "start"), _node("z", "start", 1), _node("m")]
    edges = [_edge("a", "m"), _edge("z", "m")]
    assert tree_from(nodes, edges, "a") == {"a"}


def test_a_block_no_root_reaches_is_in_the_tree_of_what_leads_to_it():
    # x is an island the start never reaches; b leads into it.
    nodes = [_node("a", "start"), _node("b"), _node("x"), _node("y")]
    edges = [_edge("a", "b"), _edge("b", "x"), _edge("x", "y"), _edge("y", "x")]
    assert tree_from(nodes, edges, "b") == {"b", "x", "y"}


# --- Where a block leads ------------------------------------------------------


def test_next_blocks_are_distinct_and_never_the_block_itself():
    edges = [
        _edge("b", "c", kind="choice"),
        _edge("b", "c"),
        _edge("b", "b", kind="choice"),
        _edge("b", None, kind="condition"),
        _edge("a", "b"),
    ]
    assert next_blocks(edges, "b") == ["c"]


def test_next_blocks_keeps_every_distinct_target_in_order():
    edges = [_edge("b", "c", kind="choice"), _edge("b", "d", kind="choice")]
    assert next_blocks(edges, "b") == ["c", "d"]
