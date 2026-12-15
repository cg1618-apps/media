// Frontend: one arrow on the choice graph.
//
// Arrows carry no text: every connection is a plain arrow from one item to
// another, whatever the items' types. Clicking one selects it, to disconnect.
//
// A forward arrow is a curve from the bottom of one item to the top of the
// next. One that skips ranks carries choiceLayout's waypoints (`data.points`,
// its lane through every rank it passes) and is drawn through them: one
// curve per step, leaving and arriving vertically, so it runs straight down
// its lane beside the items in those ranks and bends only between ranks. A
// return (a back arrow in choiceLayout) is a stepped line out of the right
// side of the later item and into the right side of the earlier one, dashed,
// so a loop reads as "goes back to" instead of as one more branch.
import { BaseEdge, getBezierPath, getSmoothStepPath } from "@xyflow/react";

/**
 * An SVG path through `points` in order: a cubic curve from each point to the
 * next whose control points sit half-way down, so every step leaves and
 * arrives vertically and two points one above the other join in a straight
 * line.
 */
export function pathThrough(points) {
  const [first, ...rest] = points;
  let path = `M ${first.x},${first.y}`;
  let from = first;
  for (const to of rest) {
    const mid = (from.y + to.y) / 2;
    path += ` C ${from.x},${mid} ${to.x},${mid} ${to.x},${to.y}`;
    from = to;
  }
  return path;
}

export default function ChoiceEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  style,
  markerEnd,
  data = {},
}) {
  let path;
  if (data.isReturn) {
    [path] = getSmoothStepPath({
      sourceX,
      sourceY,
      targetX,
      targetY,
      sourcePosition,
      targetPosition,
      offset: 36,
    });
  } else if (data.points?.length) {
    path = pathThrough([
      { x: sourceX, y: sourceY },
      ...data.points,
      { x: targetX, y: targetY },
    ]);
  } else {
    [path] = getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition });
  }
  return <BaseEdge id={id} path={path} style={style} markerEnd={markerEnd} interactionWidth={16} />;
}
