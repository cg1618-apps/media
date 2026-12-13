// Frontend: the query and mutation hooks for one game's choice graph.
//
// One read - `GET /api/game-choice/graph?game_id=` answers the groups, the
// items, the connections between them and the viewer's own marks together -
// and every write refetches it, the way useResourceMutations does for the
// Resources tree. The graph is small and the layout is a pure function of the
// rows, so there is no optimistic cache update to keep in step with the
// server.
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { fetchJson, jsonBody } from "../client";
import { endpoints } from "../endpoints";
import { useApiQuery } from "../../hooks/useApiQuery";

const G = endpoints.gameChoice;

/** The cache key every query and invalidation of one game's graph shares. */
export const choiceGraphQueryKey = (gameId) => ["game-choice-graph", gameId];

/** `{groups, nodes, edges, marks}` for one game; idle until there is a game id. */
export function useChoiceGraph(gameId) {
  return useApiQuery(choiceGraphQueryKey(gameId), G.graph(), {
    params: { game_id: gameId },
    enabled: Boolean(gameId),
  });
}

/**
 * The item and what follows it, `{ node_ids }`, the item first - what a
 * delete, unlink or link with `with_tree` acts on. Under the graph's key, so
 * every graph write refetches it too. Idle until `enabled`.
 */
export function useChoiceTree(gameId, nodeId, enabled = true) {
  return useApiQuery([...choiceGraphQueryKey(gameId), "tree", nodeId], G.nodeTree(nodeId), {
    enabled: Boolean(gameId && nodeId && enabled),
  });
}

function useGraphMutation(gameId, mutationFn) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: () => queryClient.invalidateQueries({ queryKey: choiceGraphQueryKey(gameId) }),
  });
}

const post = (url, body) => fetchJson(url, { method: "POST", ...jsonBody(body) });
const patch = (url, body) => fetchJson(url, { method: "PATCH", ...jsonBody(body) });
const remove = (url) => fetchJson(url, { method: "DELETE" });

// --- Groups -------------------------------------------------------------------

/** `{ name }` → the created group, after the game's others. */
export const useCreateChoiceGroup = (gameId) =>
  useGraphMutation(gameId, (body) => post(G.createGroup(), { game_id: gameId, ...body }));

/** `{ id, data: { name?, sort_index? } }` → the group. */
export const usePatchChoiceGroup = (gameId) =>
  useGraphMutation(gameId, ({ id, data }) => patch(G.group(id), data));

/** `id` → deletes the group and every item in it. */
export const useDeleteChoiceGroup = (gameId) =>
  useGraphMutation(gameId, (id) => remove(G.group(id)));

// --- Items --------------------------------------------------------------------

/** `{ type, kind?, title, content?, group_id? }` → the created item, unconnected. */
export const useCreateChoiceNode = (gameId) =>
  useGraphMutation(gameId, (body) => post(G.createNode(), { game_id: gameId, ...body }));

/** `{ id, data: { type?, kind?, title?, content? } }` → the item. */
export const usePatchChoiceNode = (gameId) =>
  useGraphMutation(gameId, ({ id, data }) => patch(G.node(id), data));

/**
 * `{ id, withTree }` → deletes the item. Alone, its neighbours are joined
 * first; with what follows, its tree goes and nothing is joined.
 */
export const useDeleteChoiceNode = (gameId) =>
  useGraphMutation(gameId, ({ id, withTree }) =>
    remove(`${G.node(id)}?with_tree=${withTree ? "true" : "false"}`),
  );

/** `{ id, type, kind?, title, content? }` → the new item, connected from `id`. */
export const useAddNextChoiceNode = (gameId) =>
  useGraphMutation(gameId, ({ id, ...body }) => post(G.nextNode(id), body));

/**
 * `{ id, position: "after" | "before", type, kind?, title, content? }` → the
 * new item. After: it takes every connection out of `id`, which connects to
 * it. Before: every connection into `id` leads to it, and it connects to `id`.
 */
export const useInsertChoiceNode = (gameId) =>
  useGraphMutation(gameId, ({ id, ...body }) => post(G.insertNode(id), body));

/**
 * `{ id, to_node_id, with_tree, keep }` → connects the item under another.
 * `keep` adds one connection; otherwise the item (alone or with what follows)
 * is unlinked first, so it moves.
 */
export const useLinkChoiceNode = (gameId) =>
  useGraphMutation(gameId, ({ id, ...body }) => post(G.linkNode(id), body));

/** `{ id, with_tree }` → cuts the item (and what follows) off, or takes it alone out. */
export const useUnlinkChoiceNode = (gameId) =>
  useGraphMutation(gameId, ({ id, ...body }) => post(G.unlinkNode(id), body));

// --- Connections --------------------------------------------------------------

/** `{ from_node_id, to_node_id }` → the created connection. */
export const useCreateChoiceEdge = (gameId) =>
  useGraphMutation(gameId, (body) => post(G.createEdge(), { game_id: gameId, ...body }));

/** `id` → removes one connection; the items stay. */
export const useDeleteChoiceEdge = (gameId) =>
  useGraphMutation(gameId, (id) => remove(G.edge(id)));

// --- Marks --------------------------------------------------------------------

/**
 * The viewer's own mark on one item: `{ id, done, note }`. An upsert; done
 * false with no note removes the row.
 */
export const useSetChoiceMark = (gameId) =>
  useGraphMutation(gameId, ({ id, done, note }) =>
    fetchJson(G.markNode(id), {
      method: "PUT",
      ...jsonBody({ done: Boolean(done), note: note || null }),
    }),
  );
