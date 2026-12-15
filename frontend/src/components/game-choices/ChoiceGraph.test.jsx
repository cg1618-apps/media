// Frontend: the rows-to-canvas mapping behind ChoiceGraph, and what each item
// is drawn as.
//
// jsdom measures nothing, so React Flow never draws an edge in a test; what
// an arrow will look like is pinned here, on the objects handed to it. A
// block and a pill are rendered on their own to pin that they are drawn as
// different things.
import { render, screen, within } from "@testing-library/react";
import { ReactFlowProvider } from "@xyflow/react";
import { describe, expect, it } from "vitest";

import ChoiceEdge, { pathThrough } from "./ChoiceEdge";
import { connectionIntent, toFlow } from "./ChoiceGraph";
import ChoiceNode from "./ChoiceNode";
import ChoicePill from "./ChoicePill";
import { groupGraph, marksByNode } from "./choiceGraphData";
import { GRAPH, SIDE, block, choice, connection } from "./testGraph";

const byId = (list) => Object.fromEntries(list.map((x) => [x.id, x]));
const MAIN = groupGraph(GRAPH, null);
const itemOf = (id) => GRAPH.nodes.find((n) => n.id === id);

describe("toFlow", () => {
  it("draws a block as a block and a choice or a condition as a pill, every item once", () => {
    const { nodes } = toFlow({ graph: MAIN });
    expect(Object.fromEntries(nodes.map((n) => [n.id, n.type]))).toEqual({
      "n-start": "block",
      "n-bridge": "block",
      "c-cross": "pill",
      "c-back": "pill",
      "k-luck": "pill",
      "n-good": "block",
      "n-bad": "block",
    });
  });

  it("draws one arrow per connection, from item to item", () => {
    const { edges } = toFlow({ graph: MAIN });
    expect(edges.map((e) => [e.id, e.source, e.target])).toEqual(
      expect.arrayContaining([
        ["e-start", "n-start", "n-bridge"],
        ["e-cross", "n-bridge", "c-cross"],
        ["e-good", "c-cross", "n-good"],
        ["e-luck", "n-bridge", "k-luck"],
      ]),
    );
    expect(edges).toHaveLength(6);
    for (const e of edges) {
      expect(e.type).toBe("choice");
      expect(e.sourceHandle).toBe("out");
      expect(e.targetHandle).toBe("in");
    }
  });

  it("draws only the story it is given: a group's items on their own", () => {
    const { nodes, edges } = toFlow({ graph: groupGraph(GRAPH, SIDE) });
    expect(nodes.map((n) => n.id).sort()).toEqual(["q-ask", "q-end", "q-start"]);
    expect(edges.map((e) => e.id).sort()).toEqual(["q-1", "q-2"]);
  });

  it("draws an arrow between two done items heavier, and a return dashed through the side handles", () => {
    const graph = {
      nodes: [block("a", "start", "A"), choice("b", "Again")],
      edges: [connection("ab", "a", "b"), connection("ba", "b", "a")],
    };
    const marks = marksByNode([
      { id: "m1", node_id: "a", done: true, note: null },
      { id: "m2", node_id: "b", done: true, note: null },
    ]);
    const plain = byId(toFlow({ graph }).edges);
    const edges = byId(toFlow({ graph, marks }).edges);

    expect(edges.ab.style.strokeWidth).toBeGreaterThan(plain.ab.style.strokeWidth);
    expect(edges.ba.data.isReturn).toBe(true);
    expect(edges.ba.style.strokeDasharray).toBeTruthy();
    expect(edges.ba.sourceHandle).toBe("return-out");
    expect(edges.ba.targetHandle).toBe("return-in");
    expect(edges.ab.data.isReturn).toBe(false);
    expect(edges.ab.style.strokeDasharray).toBeUndefined();
  });

  it("does not draw an arrow heavier when only one of its items is done", () => {
    const marks = marksByNode([{ id: "m", node_id: "n-bridge", done: true, note: null }]);
    const plain = byId(toFlow({ graph: MAIN }).edges);
    const edges = byId(toFlow({ graph: MAIN, marks }).edges);
    expect(edges["e-cross"].style.strokeWidth).toBe(plain["e-cross"].style.strokeWidth);
  });

  it("draws a selected connection heavier", () => {
    const plain = byId(toFlow({ graph: MAIN }).edges);
    const edges = byId(toFlow({ graph: MAIN, selected: { type: "edge", id: "e-luck" } }).edges);
    expect(edges["e-luck"].style.strokeWidth).toBeGreaterThan(plain["e-luck"].style.strokeWidth);
    expect(edges["e-cross"].style.strokeWidth).toBe(plain["e-cross"].style.strokeWidth);
  });

  it("hands an arrow that skips ranks its lane's waypoints, and others none", () => {
    // a -> b -> c -> d, and a -> d past b and c.
    const graph = {
      nodes: [
        block("a", "start", "A", 0),
        choice("b", "B", 1),
        block("c", "part", "C", 2),
        block("d", "ending", "D", 3),
      ],
      edges: [
        connection("ab", "a", "b", 0),
        connection("bc", "b", "c"),
        connection("cd", "c", "d"),
        connection("ad", "a", "d", 1),
      ],
    };
    const { nodes, edges } = toFlow({ graph });
    const flowEdges = byId(edges);
    const flowNodes = byId(nodes);
    expect(flowEdges.ad.data.points).toHaveLength(4);
    expect(flowEdges.ab.data.points).toEqual([]);
    // The lane runs beside b and c, never through them.
    for (const id of ["b", "c"]) {
      const n = flowNodes[id];
      for (const pt of flowEdges.ad.data.points) {
        const inside = pt.x >= n.position.x && pt.x <= n.position.x + n.width;
        expect(inside).toBe(false);
      }
    }
  });

  it("lays two starts' branches out side by side", () => {
    const graph = {
      nodes: [block("s1", "start", "One", 0), choice("x", "X", 1), block("s2", "start", "Two", 2)],
      edges: [connection("1", "s1", "x"), connection("2", "s2", "x")],
    };
    const nodes = byId(toFlow({ graph }).nodes);
    // x belongs to the first start, so the second start sits right of both.
    expect(nodes.s2.position.x).toBeGreaterThan(nodes.x.position.x + nodes.x.width);
    expect(nodes.s2.position.x).toBeGreaterThan(nodes.s1.position.x + nodes.s1.width);
  });

  it("hands each item its mark, its saves, its size and its laid-out position", () => {
    const marks = marksByNode([
      { id: "m", node_id: "n-good", done: true, note: null },
      { id: "m2", node_id: "c-cross", done: false, note: "risky" },
    ]);
    const saves = new Map([
      ["n-bridge", [{ system_id: "s", locator: "2" }]],
      ["c-cross", [{ system_id: "t", locator: "5" }]],
    ]);
    const nodes = byId(
      toFlow({ graph: MAIN, marks, saves, selected: { type: "node", id: "c-cross" } }).nodes,
    );

    expect(nodes["n-good"].data.mark.done).toBe(true);
    expect(nodes["n-bridge"].data.saves).toHaveLength(1);
    // A save may sit at any item, a choice included.
    expect(nodes["c-cross"].data.saves).toHaveLength(1);
    expect(nodes["n-start"].data.saves).toEqual([]);
    expect(nodes["c-cross"].data.mark.note).toBe("risky");
    expect(nodes["c-cross"].data.selected).toBe(true);
    expect(nodes["n-bridge"].data.selected).toBe(false);
    // A selected connection selects no item.
    const withEdge = byId(toFlow({ graph: MAIN, selected: { type: "edge", id: "c-cross" } }).nodes);
    expect(withEdge["c-cross"].data.selected).toBe(false);
    // Under the bridge: its choice, then the ending the choice leads to.
    expect(nodes["n-bridge"].position.y).toBeLessThan(nodes["c-cross"].position.y);
    expect(nodes["c-cross"].position.y).toBeLessThan(nodes["n-good"].position.y);
    // Sizes: a block with a description is larger than a title-only one, and
    // the React Flow node carries the same size as its data.
    expect(nodes["n-bridge"].data.size.height).toBeGreaterThan(nodes["n-start"].data.size.height);
    expect(nodes["n-bridge"].width).toBe(nodes["n-bridge"].data.size.width);
    expect(nodes["n-bridge"].height).toBe(nodes["n-bridge"].data.size.height);
  });
});

describe("connectionIntent", () => {
  const drag = (source, target, sourceHandle = "out", targetHandle = "in") => ({
    source,
    target,
    sourceHandle,
    targetHandle,
  });

  it("reads a drag from one item's bottom onto another's top as a connection", () => {
    expect(connectionIntent(drag("n-bridge", "c-cross"))).toEqual({ from: "n-bridge", to: "c-cross" });
    expect(connectionIntent(drag("c-cross", "k-luck"))).toEqual({ from: "c-cross", to: "k-luck" });
  });

  it("refuses a drop on the same item, or on the wrong handles", () => {
    expect(connectionIntent(drag("a", "a"))).toBeNull();
    expect(connectionIntent(drag("a", "b", "return-out"))).toBeNull();
    expect(connectionIntent(drag("a", "b", "out", "return-in"))).toBeNull();
    expect(connectionIntent(drag("a", "b", "in", "out"))).toBeNull();
  });
});

describe("ChoiceEdge", () => {
  it("draws a path through every waypoint, leaving and arriving vertically", () => {
    expect(
      pathThrough([
        { x: 0, y: 0 },
        { x: 40, y: 20 },
        { x: 40, y: 60 },
      ]),
    ).toBe("M 0,0 C 0,10 40,10 40,20 C 40,40 40,40 40,60");
  });

  it("draws an arrow with waypoints through them, and one without as a plain curve", () => {
    const edge = (data) =>
      render(
        <ReactFlowProvider>
          <svg>
            <ChoiceEdge
              id="e"
              sourceX={0}
              sourceY={0}
              targetX={0}
              targetY={200}
              sourcePosition="bottom"
              targetPosition="top"
              data={data}
            />
          </svg>
        </ReactFlowProvider>,
      )
        .container.querySelector("path")
        .getAttribute("d");
    const through = edge({
      isReturn: false,
      points: [
        { x: 60, y: 50 },
        { x: 60, y: 150 },
      ],
    });
    expect(through).toBe("M 0,0 C 0,25 60,25 60,50 C 60,100 60,100 60,150 C 60,175 0,175 0,200");
    const plain = edge({ isReturn: false, points: [] });
    expect(plain).toMatch(/^M ?0,0 ?C/);
    expect(plain).not.toContain("60");
  });
});

describe("drawing", () => {
  const draw = (ui) => render(<ReactFlowProvider>{ui}</ReactFlowProvider>);
  const size = { width: 150, height: 40 };

  it("shows every line of a long title, description and note, growing rather than clipping", () => {
    const long = "A very long line of text that goes on and on, 長い長い文章が続きます。".repeat(6);
    const node = { ...itemOf("n-bridge"), title: long, content: `${long}\n${long}` };
    const pill = { ...itemOf("k-luck"), title: long, content: long };
    const mark = { done: false, note: long };
    draw(
      <>
        <ChoiceNode data={{ node, size, mark }} />
        <ChoicePill data={{ node: pill, size, mark }} />
      </>,
    );
    for (const id of ["choice-item-n-bridge", "choice-item-k-luck"]) {
      const item = screen.getByTestId(id);
      // The estimate is a floor, not a fixed height.
      expect(item.style.minHeight).toBe("40px");
      expect(item.style.height).toBe("");
      expect(item.innerHTML).not.toMatch(/line-clamp|truncate|overflow-hidden/);
    }
    const excerpt = screen.getByTestId("block-excerpt");
    expect(excerpt.className).toContain("whitespace-pre-wrap");
    expect(excerpt.textContent).toBe(`${long}\n${long}`);
    expect(screen.getByTestId("block-note")).toHaveTextContent(long);
    expect(screen.getByTestId("pill-excerpt").className).toContain("break-words");
    expect(screen.getByTestId("pill-note")).toHaveTextContent(long);
  });

  it("draws a choice or a condition as a pill with its type's icon, not as a block", () => {
    draw(
      <>
        <ChoicePill data={{ node: itemOf("c-cross"), size }} />
        <ChoicePill data={{ node: itemOf("k-luck"), size }} />
        <ChoiceNode data={{ node: itemOf("n-bridge"), size }} />
      </>,
    );
    const pill = screen.getByTestId("choice-item-c-cross");
    const condition = screen.getByTestId("choice-item-k-luck");
    const bridge = screen.getByTestId("choice-item-n-bridge");
    expect(pill).toHaveAttribute("data-type", "choice");
    expect(condition).toHaveAttribute("data-type", "condition");
    expect(bridge).toHaveAttribute("data-type", "block");
    expect(pill.className).toContain("rounded-full");
    expect(pill.className).toContain("bg-brand-soft");
    expect(bridge.className).not.toContain("rounded");
    expect(bridge.className).not.toContain("bg-brand-soft");

    const choiceIcon = within(pill).getByTestId("item-icon");
    const conditionIcon = within(condition).getByTestId("item-icon");
    expect(choiceIcon).toHaveAttribute("aria-label", "Choice");
    expect(choiceIcon.className).toContain("fa-code-branch");
    expect(conditionIcon).toHaveAttribute("aria-label", "Condition");
    expect(conditionIcon.className).toContain("fa-circle-question");
    // A pill with a description is no longer fully round.
    expect(condition.className).not.toContain("rounded-full");
    expect(condition).toHaveTextContent("Rolled at the gate");
  });

  it("marks a done pill and shows the viewer's note on it", () => {
    draw(<ChoicePill data={{ node: itemOf("c-cross"), size, mark: { done: true, note: "Safe" } }} />);
    const pill = screen.getByTestId("choice-item-c-cross");
    expect(pill).toHaveAttribute("data-done", "true");
    expect(within(pill).getByLabelText("Done")).toBeInTheDocument();
    expect(pill).toHaveTextContent("Safe");
  });

  it("marks a start with a play icon and an ending with a flag, and a part with neither", () => {
    draw(
      <>
        <ChoiceNode data={{ node: itemOf("n-start"), size }} />
        <ChoiceNode data={{ node: itemOf("n-bridge"), size }} />
        <ChoiceNode data={{ node: itemOf("n-good"), size }} />
      </>,
    );
    expect(within(screen.getByTestId("choice-item-n-start")).getByLabelText("Start")).toBeInTheDocument();
    expect(within(screen.getByTestId("choice-item-n-good")).getByLabelText("Ending")).toBeInTheDocument();
    const part = screen.getByTestId("choice-item-n-bridge");
    expect(within(part).queryByLabelText("Start")).toBeNull();
    expect(within(part).queryByLabelText("Ending")).toBeNull();
  });

  it("shows a block's description excerpt and the viewer's note excerpt", () => {
    draw(<ChoiceNode data={{ node: itemOf("n-bridge"), size, mark: { done: false, note: "Pay him" } }} />);
    expect(screen.getByTestId("block-excerpt")).toHaveTextContent("A troll guards it.");
    expect(screen.getByTestId("block-note")).toHaveTextContent("Pay him");
  });

  it("badges a block with the viewer's saves", () => {
    const saves = [
      { system_id: "s1", locator: "3", title: "Before the bridge" },
      { system_id: "s2", locator: "Auto 1", title: null },
    ];
    draw(<ChoiceNode data={{ node: itemOf("n-bridge"), size, saves }} />);
    const badge = screen.getByTestId("save-badge");
    expect(badge).toHaveTextContent("3 Auto 1");
    expect(badge).toHaveAttribute("title", "3 · Before the bridge\nAuto 1");
  });

  it("badges a choice with the viewer's saves the same way", () => {
    const saves = [{ system_id: "s1", locator: "5", title: null }];
    draw(<ChoicePill data={{ node: itemOf("c-cross"), size, saves }} />);
    expect(within(screen.getByTestId("choice-item-c-cross")).getByTestId("save-badge")).toHaveTextContent("5");
  });

  it("wears no badge without saves", () => {
    draw(<ChoicePill data={{ node: itemOf("c-cross"), size }} />);
    expect(screen.queryByTestId("save-badge")).toBeNull();
  });
});
