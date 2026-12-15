// Frontend: shared fixtures for the choice graph's component tests.
//
// The graph read's shape: `{groups, nodes, edges, marks}`. Every node is an
// ITEM - a block (with a kind), a choice or a condition - and every edge a
// plain CONNECTION from one item to another.
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { render } from "@testing-library/react";
import { vi } from "vitest";

export const GAME_ID = "11111111-1111-1111-1111-111111111111";

/** Any item. `group_id` null is the main story. */
export const item = (id, type, kind, title, sort_index = 0, content = null, group_id = null) => ({
  id,
  game_id: GAME_ID,
  group_id,
  type,
  kind: type === "block" ? kind : null,
  title,
  content,
  sort_index,
});

/** A block of `kind` (start, part or ending). */
export const block = (id, kind, title, sort_index = 0, content = null, group_id = null) =>
  item(id, "block", kind, title, sort_index, content, group_id);

/** A choice: the player picks. */
export const choice = (id, title, sort_index = 0, content = null, group_id = null) =>
  item(id, "choice", null, title, sort_index, content, group_id);

/** A condition: the game decides. */
export const condition = (id, title, sort_index = 0, content = null, group_id = null) =>
  item(id, "condition", null, title, sort_index, content, group_id);

/** A connection from one item to another. */
export const connection = (id, from, to, sort_index = 0) => ({
  id,
  game_id: GAME_ID,
  from_node_id: from,
  to_node_id: to,
  sort_index,
});

/** A named group. */
export const group = (id, name, sort_index = 0) => ({ id, game_id: GAME_ID, name, sort_index });

export const SIDE = "g-side";

// The main story: the prologue leads to the bridge; out of the bridge two
// choices, each to an ending (one marked done by the viewer), and a
// condition that leads nowhere yet. A side group, "The well", holds a story
// of its own: a start, a choice and an ending the viewer has also reached.
export const GRAPH = {
  groups: [group(SIDE, "The well")],
  nodes: [
    block("n-start", "start", "Prologue", 0),
    block("n-bridge", "part", "The bridge", 1, "A troll guards it."),
    choice("c-cross", "Cross it", 2),
    choice("c-back", "Turn back", 3),
    condition("k-luck", "Luck ≥ 5", 4, "Rolled at the gate"),
    block("n-good", "ending", "Good end", 5),
    block("n-bad", "ending", "Bad end", 6),
    block("q-start", "start", "At the well", 0, null, SIDE),
    choice("q-ask", "Ask the well", 1, null, SIDE),
    block("q-end", "ending", "Wet end", 2, null, SIDE),
  ],
  edges: [
    connection("e-start", "n-start", "n-bridge"),
    connection("e-cross", "n-bridge", "c-cross", 0),
    connection("e-back", "n-bridge", "c-back", 1),
    connection("e-luck", "n-bridge", "k-luck", 2),
    connection("e-good", "c-cross", "n-good"),
    connection("e-bad", "c-back", "n-bad"),
    connection("q-1", "q-start", "q-ask"),
    connection("q-2", "q-ask", "q-end"),
  ],
  marks: [
    { id: "m1", node_id: "n-good", done: true, note: "Got it" },
    { id: "m2", node_id: "q-end", done: true, note: null },
  ],
};

export const EMPTY_GRAPH = { groups: [], nodes: [], edges: [], marks: [] };

/**
 * Answers the graph read with `graph`, every write with `writeBody`, and a
 * read of a url in `reads` with its own body.
 */
export function stubFetch(graph = GRAPH, writeBody = { id: null }, reads = {}) {
  const fetchMock = vi.fn(async (url, init = {}) => {
    const isRead = !init.method || init.method === "GET";
    const body = isRead ? (reads[url] ?? graph) : writeBody;
    return { ok: true, status: 200, json: async () => body };
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

/** The first call matching `method` and `url`, with its JSON body parsed. */
export function findCall(fetchMock, method, url) {
  const call = fetchMock.mock.calls.find(([u, init]) => u === url && init?.method === method);
  return call ? { url: call[0], body: call[1].body ? JSON.parse(call[1].body) : undefined } : null;
}

/** Every call matching `method` and `url`. */
export function findCalls(fetchMock, method, url) {
  return fetchMock.mock.calls.filter(([u, init]) => u === url && init?.method === method);
}

/** React Flow measures with ResizeObserver, which jsdom does not have. */
export function stubFlowDom() {
  class Stub {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  vi.stubGlobal("ResizeObserver", Stub);
  vi.stubGlobal("DOMMatrixReadOnly", class {});
}

export function renderWithQuery(ui, { path = "/" } = {}) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  // In a router: the card links to the full page.
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}
