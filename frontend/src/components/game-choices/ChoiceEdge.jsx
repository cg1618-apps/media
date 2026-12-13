// Frontend: one arrow on the choice graph.
//
// Arrows carry no text: every connection is a plain arrow from one item to
// another, whatever the items' types. Clicking one selects it, to disconnect.
//
// A forward arrow is a curve from the bottom of one item to the top of the
// next. A return (a back arrow in choiceLayout) is a stepped line out of the
// right side of the later item and into the right side of the earlier one,
// dashed, so a loop reads as "goes back to" instead of as one more branch.
import { BaseEdge, getBezierPath, getSmoothStepPath } from "@xyflow/react";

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
  const [path] = data.isReturn
    ? getSmoothStepPath({
        sourceX,
        sourceY,
        targetX,
        targetY,
        sourcePosition,
        targetPosition,
        offset: 36,
      })
    : getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition });
  return <BaseEdge id={id} path={path} style={style} markerEnd={markerEnd} interactionWidth={16} />;
}
