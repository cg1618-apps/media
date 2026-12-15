// Frontend: one choice or condition on the choice graph - a pill.
//
// The same kind of item as a block, connected the same way; only the drawing
// says it is a step the player picks (a choice) or one the game decides (a
// condition): a rounded pill on an accent tint, in smaller type, led by an
// icon - a branch icon for a choice, a question icon for a condition.
//
// Sized by choiceLayout's sizeOf (PILL) - the width as it is, the height as a
// minimum: a title-only pill is compact and fully round; one with a shared
// description or the viewer's note is wider, carries them, and rounds only its
// corners so they have room. All of its text is shown, wrapped, never clipped
// - the title, the description with its own line breaks, the note - and
// should sizeOf's estimate fall short the pill grows taller.
//
// The viewer's saves at it wear the same badge as on a block.
//
// Handles as on a block: top in and bottom out for forward arrows, the two on
// the right for return arrows only.
import { Handle, Position } from "@xyflow/react";

import { PILL } from "../../lib/choiceLayout";
import { itemType } from "./choiceGraphData";
import {
  HANDLE_IN,
  HANDLE_OUT,
  HANDLE_RETURN_IN,
  HANDLE_RETURN_OUT,
  SaveBadge,
} from "./ChoiceNode";

export default function ChoicePill({ data, isConnectable = true }) {
  const { node, saves = [], mark, selected, size } = data;
  const type = itemType(node.type);
  const done = Boolean(mark?.done);
  const note = (mark?.note || "").trim();
  const content = (node.content || "").trim();
  const plain = !content && !note;
  const hidden = isConnectable ? "" : " !pointer-events-none !opacity-0";

  return (
    <div
      data-testid={`choice-item-${node.id}`}
      data-type={node.type}
      data-done={done ? "true" : "false"}
      style={{
        width: size?.width,
        minHeight: size?.height,
        padding: `${PILL.PAD_Y}px ${PILL.PAD_X}px`,
      }}
      className={`relative flex border bg-brand-soft text-text ${
        plain ? "rounded-full" : "rounded-[12px]"
      } ${done ? "border-brand ring-1 ring-brand" : "border-brand/40"} ${
        selected ? "ring-2 ring-brand ring-offset-2 ring-offset-surface-2" : ""
      }`}
    >
      <Handle
        id={HANDLE_IN}
        type="target"
        position={Position.Top}
        isConnectable={isConnectable}
        className={`!h-2 !w-2 !bg-text-faint${hidden}`}
      />
      <Handle
        id={HANDLE_RETURN_IN}
        type="target"
        position={Position.Right}
        isConnectable={false}
        style={{ top: "30%" }}
        className="!pointer-events-none !opacity-0"
      />

      <div
        className={`flex w-full min-w-0 flex-col justify-center ${
          plain ? "items-center text-center" : "items-stretch text-left"
        }`}
      >
        <div className={`flex min-w-0 items-start gap-1 ${plain ? "justify-center" : ""}`}>
          <i
            data-testid="item-icon"
            className={`fas ${type.icon} mt-[2px] w-3 shrink-0 text-[10px] text-brand`}
            title={type.label}
            aria-label={type.label}
          ></i>
          <span className="min-w-0 break-words text-[11px] leading-[14px]">{node.title}</span>
          {done ? (
            <i className="fas fa-check mt-[2px] shrink-0 text-[10px] text-brand" title="Done" aria-label="Done"></i>
          ) : null}
        </div>
        {content ? (
          <p
            data-testid="pill-excerpt"
            className="mt-0.5 whitespace-pre-wrap break-words text-[10px] leading-[13px] text-text-muted"
          >
            {content}
          </p>
        ) : null}
        {note ? (
          <p
            data-testid="pill-note"
            className="mt-0.5 flex min-w-0 items-start gap-1 text-[10px] leading-[13px] text-text-faint"
          >
            <i className="fas fa-note-sticky mt-[2px] shrink-0" title="My note" aria-label="Has my note"></i>
            <span className="min-w-0 whitespace-pre-wrap break-words">{note}</span>
          </p>
        ) : null}
      </div>

      <SaveBadge saves={saves} />

      <Handle
        id={HANDLE_OUT}
        type="source"
        position={Position.Bottom}
        isConnectable={isConnectable}
        className={`!h-2 !w-2 !bg-brand${hidden}`}
      />
      <Handle
        id={HANDLE_RETURN_OUT}
        type="source"
        position={Position.Right}
        isConnectable={false}
        style={{ top: "70%" }}
        className="!pointer-events-none !opacity-0"
      />
    </div>
  );
}
