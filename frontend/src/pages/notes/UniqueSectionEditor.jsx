// Frontend: the form that defines one of a game's own note sections (專屬系統
// Unique Systems) - its title and the fields its rows have. Rows are edited in
// the section itself, which StructuredSection draws from this definition.
//
// Every section has a Name, which is not listed here. A saved field keeps
// whether it is Mine and whether it is links, since those decide where its
// values live; the server refuses a change to either. Removing a saved field
// only hides it, so it moves to a list it can be restored from; a field not
// saved yet is simply dropped.
import { useEffect, useRef, useState } from "react";

import AutoGrowTextarea from "../../components/ui/AutoGrowTextarea";
import { Button } from "../../components/ui/primitives";
import {
  DragHandle,
  SortableItem,
  SortableList,
  arrayMove,
} from "../../components/ui/Sortable";
import { DraftPopup, SaveCancel, brandTagCls, inputCls, rowCls, tagButtonCls } from "./sections/ui";
import * as api from "./api";

const TYPES = [
  ["text", "Short text"],
  ["textarea", "Long text"],
  ["number", "Number"],
  ["choice", "Choice"],
  ["links", "Links"],
];
const mayGroup = (f) => !f.personal && (f.type === "text" || f.type === "choice");

let nextId = 0;
const draftOf = (field) => ({
  id: `field-${nextId++}`,
  key: field.key ?? null,
  label: field.label ?? "",
  type: field.type ?? "text",
  // One choice per line, so a choice may hold a comma.
  choices: (field.options || []).join("\n"),
  personal: Boolean(field.personal),
  group: Boolean(field.group),
  removed: Boolean(field.removed),
});

const choicesOf = (f) => f.choices.split("\n").map((o) => o.trim()).filter(Boolean);

const payloadOf = (f) => ({
  key: f.key,
  label: f.label.trim(),
  type: f.type,
  options: f.type === "choice" ? choicesOf(f) : [],
  personal: f.personal,
  group: f.group && mayGroup(f) && !f.removed,
  removed: f.removed,
});

function Toggle({ label, pressed, disabled = false, onClick }) {
  return (
    <button
      type="button"
      aria-pressed={pressed}
      disabled={disabled}
      onClick={onClick}
      className={`${pressed ? brandTagCls : tagButtonCls} disabled:opacity-40 disabled:pointer-events-none`}
    >
      {label}
    </button>
  );
}

function FieldRow({ field, linksTaken, onChange, onRemove }) {
  const name = field.label.trim() || "new field";
  const saved = field.key !== null;
  const types = TYPES.filter(([type]) =>
    type === "links"
      ? field.type === "links" || (!saved && !linksTaken)
      : !(saved && field.type === "links"),
  );
  return (
    <SortableItem id={field.id} className={`${rowCls} space-y-2`}>
      <div className="flex items-center gap-2">
        <DragHandle label={name} />
        <input
          value={field.label}
          aria-label="Field name"
          placeholder="Field name"
          onChange={(e) => onChange({ label: e.target.value })}
          className={inputCls}
        />
        <select
          value={field.type}
          aria-label={`Type of ${name}`}
          onChange={(e) => onChange({ type: e.target.value })}
          className={`${inputCls} max-w-32`}
        >
          {types.map(([type, label]) => (
            <option key={type} value={type}>
              {label}
            </option>
          ))}
        </select>
        <button
          type="button"
          onClick={onRemove}
          aria-label={`Remove ${name}`}
          title="Remove"
          className="text-text-faint hover:text-danger text-xs px-1"
        >
          <i className="fas fa-times"></i>
        </button>
      </div>
      {field.type === "choice" && (
        <AutoGrowTextarea
          value={field.choices}
          aria-label={`Choices of ${name}`}
          placeholder="One choice per line"
          onChange={(e) => onChange({ choices: e.target.value })}
          className={inputCls}
        />
      )}
      {field.type !== "links" && (
        <div className="flex gap-1.5">
          <Toggle
            label="Mine"
            pressed={field.personal}
            disabled={saved}
            onClick={() => onChange({ personal: !field.personal })}
          />
          {mayGroup(field) && (
            <Toggle
              label="Group by"
              pressed={field.group}
              onClick={() => onChange({ group: !field.group })}
            />
          )}
        </div>
      )}
    </SortableItem>
  );
}

/**
 * `sectionId` null makes a new section. `onSave(definition)` and `onDelete()`
 * answer whether the write landed; the popup stays open on a refusal, so
 * nothing typed is lost. `onClose` closes it.
 */
export default function UniqueSectionEditor({ gameId, sectionId, onSave, onDelete, onClose }) {
  const [title, setTitle] = useState("");
  const [fields, setFields] = useState([]);
  const [rowCount, setRowCount] = useState(0);
  const [loaded, setLoaded] = useState(sectionId === null);
  const [error, setError] = useState(null);
  const [confirming, setConfirming] = useState(false);
  const busy = useRef(false);

  useEffect(() => {
    if (sectionId === null) return;
    let cancelled = false;
    api
      .fetchUniqueSections(gameId)
      .then((rows) => {
        if (cancelled) return;
        const row = rows.find((r) => r.id === sectionId);
        if (!row) throw new Error("Section not found.");
        setTitle(row.title);
        setFields(row.fields.map(draftOf));
        setRowCount(row.row_count);
        setLoaded(true);
      })
      .catch((e) => {
        if (!cancelled) setError(String(e.message || e));
      });
    return () => {
      cancelled = true;
    };
  }, [gameId, sectionId]);

  const live = fields.filter((f) => !f.removed);
  const removed = fields.filter((f) => f.removed);
  const ready =
    loaded &&
    title.trim() &&
    live.every((f) => f.label.trim() && (f.type !== "choice" || choicesOf(f).length));

  const change = (id, patch) =>
    setFields((prev) =>
      prev.map((f) => {
        if (f.id === id) return { ...f, ...patch };
        // One field groups the rows, so choosing it lets go of the other.
        return patch.group ? { ...f, group: false } : f;
      }),
    );
  const remove = (field) =>
    field.key === null
      ? setFields((prev) => prev.filter((f) => f.id !== field.id))
      : change(field.id, { removed: true, group: false });
  const once = async (work) => {
    if (busy.current) return;
    busy.current = true;
    if (await work()) onClose();
    else busy.current = false;
  };

  return (
    <DraftPopup
      title={sectionId === null ? "Add section" : "Edit section"}
      onClose={onClose}
    >
      {error && <p className="text-sm text-danger">{error}</p>}
      {loaded && (
        <div className="space-y-3">
          <input
            value={title}
            aria-label="Section title"
            placeholder="Section title"
            onChange={(e) => setTitle(e.target.value)}
            className={inputCls}
          />
          <SortableList
            ids={live.map((f) => f.id)}
            onMove={(from, to) => setFields([...arrayMove(live, from, to), ...removed])}
          >
            {live.map((f) => (
              <FieldRow
                key={f.id}
                field={f}
                linksTaken={fields.some((o) => o.id !== f.id && o.type === "links")}
                onChange={(patch) => change(f.id, patch)}
                onRemove={() => remove(f)}
              />
            ))}
          </SortableList>
          <Button
            type="button"
            size="sm"
            onClick={() => setFields([...live, draftOf({}), ...removed])}
          >
            Add field
          </Button>
          {removed.length > 0 && (
            <div className="space-y-1">
              <p className="font-mono text-[10px] text-text-faint">Removed</p>
              <div className="flex flex-wrap gap-1.5">
                {removed.map((f) => (
                  <button
                    key={f.id}
                    type="button"
                    onClick={() => change(f.id, { removed: false })}
                    className={tagButtonCls}
                  >
                    {`Restore ${f.label}`}
                  </button>
                ))}
              </div>
            </div>
          )}
          <div className="flex items-end justify-between gap-2">
            <SaveCancel
              onSave={() =>
                ready &&
                once(() => onSave({ title: title.trim(), fields: fields.map(payloadOf) }))
              }
              onCancel={onClose}
            />
            {sectionId !== null && !confirming && (
              <Button type="button" size="sm" onClick={() => setConfirming(true)}>
                Delete section
              </Button>
            )}
          </div>
          {confirming && (
            <div className="flex items-center gap-2">
              <span className="font-mono text-[10px] text-text-muted">
                {rowCount
                  ? `Delete it and its ${rowCount} ${rowCount === 1 ? "row" : "rows"}?`
                  : "Delete it?"}
              </span>
              <Button type="button" kind="danger" size="sm" onClick={() => once(onDelete)}>
                Delete
              </Button>
              <Button type="button" size="sm" onClick={() => setConfirming(false)}>
                Keep
              </Button>
            </div>
          )}
        </div>
      )}
    </DraftPopup>
  );
}
