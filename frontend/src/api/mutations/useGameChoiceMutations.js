// Frontend: the query and mutation hooks for one game's choice graph.
//
// One read - `GET /api/game-choice/graph?game_id=` answers the blocks, the
// branches and links out of them and the viewer's own marks together - and every write
// refetches it, the way useResourceMutations does for the Resources tree. The
// graph is small and the layout is a pure function of the rows, so there is
// no optimistic cache update to keep in step with the server.
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { fetchJson, jsonBody } from "../client";
import { endpoints } from "../endpoints";
import { useApiQuery } from "../../hooks/useApiQuery";

/** The cache key every query and invalidation of one game's graph shares. */
export const choiceGraphQueryKey = (gameId) => ["game-choice-graph", gameId];

/** `{nodes, edges, marks}` for one game; idle until there is a game id. */
export function useChoiceGraph(gameId) {
  return useApiQuery(choiceGraphQueryKey(gameId), endpoints.gameChoice.graph(), {
    params: { game_id: gameId },
    enabled: Boolean(gameId),
  });
}

function useGraphMutation(gameId, mutationFn) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn,
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: choiceGraphQueryKey(gameId) }),
  });
}

/** `{ kind, title, content?, sort_index? }` → the created node. */
export function useCreateChoiceNode(gameId) {
  return useGraphMutation(gameId, (body) =>
    fetchJson(endpoints.gameChoice.createNode(), {
      method: "POST",
      ...jsonBody({ game_id: gameId, ...body }),
    }),
  );
}

/** `{ id, data: { kind?, title?, content?, sort_index? } }` → the node. */
export function usePatchChoiceNode(gameId) {
  return useGraphMutation(gameId, ({ id, data }) =>
    fetchJson(endpoints.gameChoice.patchNode(id), { method: "PATCH", ...jsonBody(data) }),
  );
}

/**
 * The block and what follows it, `{ node_ids }`, the block first - what
 * useDeleteChoiceTree deletes and a move `with_tree` carries. Under the
 * graph's key, so every graph write refetches it too. Idle until `enabled`.
 */
export function useChoiceTree(gameId, nodeId, enabled = true) {
  return useApiQuery(
    [...choiceGraphQueryKey(gameId), "tree", nodeId],
    endpoints.gameChoice.nodeTree(nodeId),
    { enabled: Boolean(gameId && nodeId && enabled) },
  );
}

/**
 * `id` → deletes the node alone. The server first joins its neighbours (what
 * led to it goes on to the one block it led to, or is left open), then deletes
 * it with the edges out of it, and clears the saves' links to it.
 */
export function useDeleteChoiceNode(gameId) {
  return useGraphMutation(gameId, (id) =>
    fetchJson(endpoints.gameChoice.removeNode(id), { method: "DELETE" }),
  );
}

/** `id` → deletes the node and what follows it; saves' links to them are cleared. */
export function useDeleteChoiceTree(gameId) {
  return useGraphMutation(gameId, (id) =>
    fetchJson(endpoints.gameChoice.nodeTree(id), { method: "DELETE" }),
  );
}

/**
 * `id` → takes the node out of the story and keeps it: what led to it goes on
 * to the one block it led to, or is left open.
 */
export function useDetachChoiceNode(gameId) {
  return useGraphMutation(gameId, (id) =>
    fetchJson(endpoints.gameChoice.detachNode(id), { method: "POST" }),
  );
}

/**
 * `{ id, to_node_id? | to_edge_id?, with_tree }` → moves the node under a block
 * (a new link) or under a branch with no next part, alone or with what follows.
 */
export function useMoveChoiceNode(gameId) {
  return useGraphMutation(gameId, ({ id, ...body }) =>
    fetchJson(endpoints.gameChoice.moveNode(id), { method: "POST", ...jsonBody(body) }),
  );
}

/**
 * `{ id, position: "after" | "before", kind, title, content? }` → the new
 * node. After: it takes over every edge out of `id`, which links to it.
 * Before: every edge into `id` from another block leads to it, and it links
 * to `id`.
 */
export function useInsertChoiceNode(gameId) {
  return useGraphMutation(gameId, ({ id, ...body }) =>
    fetchJson(endpoints.gameChoice.insertNode(id), { method: "POST", ...jsonBody(body) }),
  );
}

/**
 * `{ kind, from_node_id, to_node_id?, title?, content?, sort_index? }` → the
 * created edge. A `choice` or `condition` is a branch and may have no
 * `to_node_id` yet; a `link` always has one and no title.
 */
export function useCreateChoiceEdge(gameId) {
  return useGraphMutation(gameId, (body) =>
    fetchJson(endpoints.gameChoice.createEdge(), {
      method: "POST",
      ...jsonBody({ game_id: gameId, ...body }),
    }),
  );
}

/**
 * `{ id, data: { kind?, title?, content?, sort_index?, to_node_id? } }` → the
 * edge. `kind` switches only between choice and condition; `to_node_id: null`
 * clears a branch's next part.
 */
export function usePatchChoiceEdge(gameId) {
  return useGraphMutation(gameId, ({ id, data }) =>
    fetchJson(endpoints.gameChoice.patchEdge(id), { method: "PATCH", ...jsonBody(data) }),
  );
}

/** `id` → deletes the edge. */
export function useDeleteChoiceEdge(gameId) {
  return useGraphMutation(gameId, (id) =>
    fetchJson(endpoints.gameChoice.removeEdge(id), { method: "DELETE" }),
  );
}

/**
 * `{ id, title, kind?, content? }` → `{ node, edge }`: creates the branch's
 * next block and points the branch at it. Refused (409) if it already has one.
 */
export function useCreateNextPart(gameId) {
  return useGraphMutation(gameId, ({ id, ...body }) =>
    fetchJson(endpoints.gameChoice.nextPart(id), { method: "POST", ...jsonBody(body) }),
  );
}

/**
 * The viewer's own mark on a node or an edge: `{ target: "node" | "edge", id,
 * done, note }`. An upsert; done false with no note removes the row.
 */
export function useSetChoiceMark(gameId) {
  return useGraphMutation(gameId, ({ target, id, done, note }) =>
    fetchJson(
      target === "edge" ? endpoints.gameChoice.markEdge(id) : endpoints.gameChoice.markNode(id),
      { method: "PUT", ...jsonBody({ done: Boolean(done), note: note || null }) },
    ),
  );
}
