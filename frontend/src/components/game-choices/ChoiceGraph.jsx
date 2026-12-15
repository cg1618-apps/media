// Frontend: one story of a game's choice graph on a React Flow canvas - the
// main story, or one group.
//
// Drawing only. The rows come in (`graph` - one story's items and
// connections - the viewer's `marks` and `saves` by item), positions, sizes
// and the waypoints of an arrow that skips ranks come from choiceLayout, and
// every gesture goes back out through a callback -
// the card renders this read-only and still, the modal renders it pannable
// and, for an admin, connectable.
//
// Every item is one React Flow node: a block (ChoiceNode) or a choice or
// condition (ChoicePill). Every connection is one arrow (ChoiceEdge); clicking
// it selects it.
//
// Nothing is dragged: positions are not stored, so a hand-placed item would
// jump back on the next refetch. The layout is the graph's own statement of
// its shape.
import { useEffect, useMemo } from "react";
import {
  Controls,
  MarkerType,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

import { useThemeOrLight } from "../../contexts/ThemeContext";
import { choiceLayout } from "../../lib/choiceLayout";
import { tokenColor } from "../relations/RelationGraph";
import ChoiceEdge from "./ChoiceEdge";
import ChoiceNode, {
  HANDLE_IN,
  HANDLE_OUT,
  HANDLE_RETURN_IN,
  HANDLE_RETURN_OUT,
} from "./ChoiceNode";
import ChoicePill from "./ChoicePill";

const nodeTypes = { block: ChoiceNode, pill: ChoicePill };
const edgeTypes = { choice: ChoiceEdge };

const NO_MARKS = new Map();
const NO_SAVES = new Map();

const isSelected = (selected, type, id) => selected?.type === type && selected.id === id;

export function toFlow({ graph, marks = NO_MARKS, saves = NO_SAVES, selected }) {
  const nodes = graph?.nodes || [];
  const edges = graph?.edges || [];
  const layout = choiceLayout(nodes, edges, marks);

  const flowNodes = nodes.map((node) => {
    const p = layout.items[node.id];
    return {
      id: node.id,
      type: node.type === "block" ? "block" : "pill",
      position: { x: p.x, y: p.y },
      width: p.width,
      height: p.height,
      data: {
        node,
        saves: saves.get(node.id) || [],
        mark: marks.get(node.id),
        selected: isSelected(selected, "node", node.id),
        size: { width: p.width, height: p.height },
      },
    };
  });

  const muted = tokenColor("--c-text-muted");
  const brand = tokenColor("--c-brand");
  const flowEdges = layout.arrows.map((a) => {
    // An arrow between two done items is a path taken.
    const done = Boolean(marks.get(a.from)?.done && marks.get(a.to)?.done);
    const picked = isSelected(selected, "edge", a.id);
    const stroke = done || picked ? brand : muted;
    return {
      id: a.id,
      type: "choice",
      source: a.from,
      target: a.to,
      sourceHandle: a.isReturn ? HANDLE_RETURN_OUT : HANDLE_OUT,
      targetHandle: a.isReturn ? HANDLE_RETURN_IN : HANDLE_IN,
      markerEnd: { type: MarkerType.ArrowClosed, color: stroke },
      // Done is told by weight and the accent; a return by its dash.
      style: {
        stroke,
        strokeWidth: done || picked ? 2.5 : 1.5,
        strokeDasharray: a.isReturn ? "6 4" : undefined,
      },
      // An arrow that skips ranks is drawn through its lane's waypoints.
      data: { isReturn: a.isReturn, points: a.points },
    };
  });

  return { nodes: flowNodes, edges: flowEdges };
}

/**
 * What a drag from one handle to another means, or null when it means
 * nothing: from any item's bottom handle onto another item's top handle, a
 * connection between them.
 */
export function connectionIntent(c) {
  if (c.sourceHandle !== HANDLE_OUT || c.targetHandle !== HANDLE_IN) return null;
  if (c.source === c.target) return null;
  return { from: c.source, to: c.target };
}

function Canvas({
  graph,
  marks,
  saves,
  interactive = false,
  editable = false,
  selected = null,
  focus = null,
  onSelect,
  onConnect,
  onPaneClick,
}) {
  const theme = useThemeOrLight();
  const { setCenter, getZoom } = useReactFlow();
  const { nodes, edges } = useMemo(
    () => toFlow({ graph, marks, saves, selected }),
    [graph, marks, saves, selected],
  );

  // "Show in graph": centre the canvas on the asked-for item. `focus` carries
  // a nonce, so asking for the same item twice centres it twice.
  useEffect(() => {
    if (!focus) return;
    const target = nodes.find((n) => n.id === focus.id);
    if (!target) return;
    setCenter(target.position.x + target.width / 2, target.position.y + target.height / 2, {
      zoom: Math.max(getZoom(), 1),
      duration: 300,
    });
    // Only a new request moves the canvas, not a refetch of the same graph.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [focus]);

  // The still preview answers nothing; everything below is the modal's.
  const still = !interactive;
  return (
    <ReactFlow
      // Re-mounted when the graph's size changes, so the preview fits again.
      key={still ? `${nodes.length}:${edges.length}` : "canvas"}
      colorMode={theme}
      nodes={nodes}
      edges={edges}
      nodeTypes={nodeTypes}
      edgeTypes={edgeTypes}
      nodesDraggable={false}
      nodesConnectable={editable}
      elementsSelectable={interactive}
      isValidConnection={(c) => connectionIntent(c) !== null}
      onConnect={
        editable && onConnect
          ? (c) => {
              const intent = connectionIntent(c);
              if (intent) onConnect(intent);
            }
          : undefined
      }
      onNodeClick={interactive && onSelect ? (_e, n) => onSelect({ type: "node", id: n.id }) : undefined}
      onEdgeClick={interactive && onSelect ? (_e, e) => onSelect({ type: "edge", id: e.id }) : undefined}
      onPaneClick={interactive ? onPaneClick : undefined}
      panOnDrag={interactive}
      zoomOnScroll={interactive}
      zoomOnPinch={interactive}
      zoomOnDoubleClick={interactive}
      preventScrolling={interactive}
      fitView
      fitViewOptions={{ padding: 0.2 }}
      minZoom={0.1}
      proOptions={{ hideAttribution: false }}
    >
      {interactive ? <Controls showInteractive={false} /> : null}
      {interactive ? <MiniMap pannable zoomable /> : null}
    </ReactFlow>
  );
}

// React Flow's hooks need a provider per canvas: the card's preview and the
// modal's canvas are two separate graphs on one page.
export default function ChoiceGraph(props) {
  return (
    <ReactFlowProvider>
      <Canvas {...props} />
    </ReactFlowProvider>
  );
}
