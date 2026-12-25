// Frontend: moving a tag value to another category of its group, on the Modify
// page's option editor. The server does the moving, and says which categories
// a value may go to (`move_targets` on the option) and what a move would do
// (`preview`), so neither is worked out here
// (app/services/domain/option_move.py).
//
// It moves the SAVED value: edits not yet saved in the form around it are not
// part of the move.
import { useRef, useState } from "react";

import { fetchJson, jsonBody } from "../../api/client";
import { endpoints } from "../../api/endpoints";
import { Button } from "../ui/primitives";
import { typesLabel } from "./AliasPicker";
import { Field, selectCls } from "./FormField";

const entries = (n) => `${n} media ${n === 1 ? "entry" : "entries"}`;

/** What a previewed move will do, one line each. */
export function moveLines(preview, value, from, to) {
  const lines = [
    `${entries(preview.entries)} tagged ${value} ${
      preview.entries === 1 ? "moves" : "move"
    } from ${from} to ${to}.`,
  ];
  if (preview.merged) lines.push(`${to} already has ${value}: the two merge.`);
  if (preview.stays) {
    lines.push(`${value} stays in ${from} for ${entries(preview.entries_staying)}.`);
  }
  for (const a of preview.aliases_lost) {
    lines.push(
      `Alias dropped, ${to} does not take it: ${a.source} "${a.value}" (${typesLabel(a.media_types)}).`,
    );
  }
  return lines;
}

/** `onMoved(option)` gets the option that holds the value in its new category. */
export default function OptionMove({ option, onMoved }) {
  const [target, setTarget] = useState("");
  const [preview, setPreview] = useState(null);
  const [error, setError] = useState(null);
  const [moving, setMoving] = useState(false);
  // The last category picked, so a slow preview of an earlier one is dropped.
  const asked = useRef("");

  if (!option.move_targets?.length) return null;

  const send = (category, isPreview) =>
    fetchJson(endpoints.options.move(option.system_id), {
      method: "POST",
      ...jsonBody({ category, preview: isPreview }),
    });

  const choose = async (category) => {
    asked.current = category;
    setTarget(category);
    setPreview(null);
    setError(null);
    if (!category) return;
    try {
      const answer = await send(category, true);
      if (asked.current === category) setPreview(answer);
    } catch (e) {
      if (asked.current === category) setError(e.message);
    }
  };

  const confirm = async () => {
    setMoving(true);
    try {
      const result = await send(target, false);
      choose("");
      await onMoved(result.option);
    } catch (e) {
      setError(e.message);
    } finally {
      setMoving(false);
    }
  };

  return (
    <Field label="Move to category">
      <select
        className={selectCls}
        value={target}
        aria-label="Move to category"
        disabled={moving}
        onChange={(e) => choose(e.target.value)}
      >
        <option value="">—</option>
        {option.move_targets.map((c) => (
          <option key={c} value={c}>
            {c}
          </option>
        ))}
      </select>
      {error && (
        <p role="alert" className="mt-2 text-xs text-danger">
          {error}
        </p>
      )}
      {preview && (
        <div className="mt-2 flex items-start justify-between gap-3">
          <ul className="space-y-1 text-xs text-text-muted">
            {moveLines(preview, option.value, option.category, target).map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
          <Button type="button" kind="primary" size="sm" onClick={confirm} disabled={moving}>
            {moving ? "Moving…" : "Move"}
          </Button>
        </div>
      )}
    </Field>
  );
}
