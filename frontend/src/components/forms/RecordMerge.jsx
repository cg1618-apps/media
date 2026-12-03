// Frontend: the Merge action of the admin Delete page for a media entry, a
// collection, a franchise or a series - the fix for a duplicate, as the
// person, character, studio and publisher tabs offer theirs.
//
// The selected record is the one merged away; the record picked here
// survives. The server does the moving and every refusal
// (app/services/domain/record_merge.py); the candidates offered are already
// narrowed to the ones it accepts (mergeCandidates).
import { useState } from "react";

import { endpoints } from "../../api/endpoints";
import { fetchJson, jsonBody } from "../../api/client";
import { mediaTypeLabel } from "../../config/mediaRegistry";
import RecordSummaryCard from "../info/RecordSummaryCard";

const GROUP_LABELS = { collection: "Collection", franchise: "Franchise", series: "Series" };

// What a record holds only one of: where both have one, the merge keeps the
// survivor's (record_merge.py, _move_whole_or_drop).
const ONE_PER_RECORD = {
  book: "Where both have one - a Needs Work mark, book units",
  game: "Where both have one - a Needs Work mark, a choice graph",
  "h-game": "Where both have one - a Needs Work mark, a choice graph",
};

/** The one-per-record sets a merge of `type` keeps the survivor's of. */
export function onePerRecord(type) {
  return ONE_PER_RECORD[type] || "Where both have a Needs Work mark";
}

// R1: H-Comic, Hentai and H-Game are the restricted family; every other type,
// and an untyped franchise, is mainstream.
const RESTRICTED_TYPES = new Set(["H-Comic", "Hentai", "H-Game"]);

/** The families a franchise_type value spans. */
export function franchiseFamilies(franchiseType) {
  const tokens = String(franchiseType || "")
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);
  if (tokens.length === 0) return ["mainstream"];
  return [...new Set(tokens.map((t) => (RESTRICTED_TYPES.has(t) ? "restricted" : "mainstream")))].sort();
}

/**
 * The records `record` may merge into: never itself; a franchise only one of
 * the same family; a series only one of the same franchise. A media entry's
 * list is already one type.
 */
export function mergeCandidates(type, record, items) {
  const others = (items || []).filter((item) => item.system_id !== record.system_id);
  if (type === "franchise") {
    const family = franchiseFamilies(record.franchise_type).join();
    return others.filter((f) => franchiseFamilies(f.franchise_type).join() === family);
  }
  if (type === "series") {
    return others.filter((s) => (s.franchise_id ?? null) === (record.franchise_id ?? null));
  }
  return others;
}

export function mergeLabel(type) {
  return GROUP_LABELS[type] || mediaTypeLabel(type);
}

/**
 * `renderPicker({ placeholder, items, onSelect })` draws the page's own
 * search box over `items`; `title(item)` names a record; `onMerged()` runs
 * once the merge has succeeded.
 */
export default function RecordMerge({ type, record, items, title, renderPicker, onMerged, onError }) {
  const [open, setOpen] = useState(false);
  const [target, setTarget] = useState(null);
  const [merging, setMerging] = useState(false);
  // A refused merge's reason, from the server, shown until the next try.
  const [refusal, setRefusal] = useState(null);
  const label = mergeLabel(type);
  const noun = GROUP_LABELS[type] ? label.toLowerCase() : "media entry";

  async function confirm() {
    setMerging(true);
    setRefusal(null);
    try {
      await fetchJson(endpoints.resource(type).merge(target.system_id), {
        method: "POST",
        ...jsonBody({ source_id: record.system_id }),
      });
      setOpen(false);
      setTarget(null);
      await onMerged();
    } catch (e) {
      setRefusal(e.message);
      onError(e.message);
    } finally {
      setMerging(false);
    }
  }

  if (!open) {
    return (
      <div className="flex justify-end mt-3">
        <button
          onClick={() => setOpen(true)}
          className="px-3 py-1.5 bg-brand/10 text-brand rounded-lg text-xs font-bold hover:bg-brand/20 transition flex items-center gap-1"
        >
          <i className="fas fa-code-merge"></i> Merge Into Another {label}
        </button>
      </div>
    );
  }

  return (
    <div className="mt-3 space-y-2">
      {renderPicker({
        placeholder: `Search ${label.toLowerCase()} to merge into...`,
        items: mergeCandidates(type, record, items),
        onSelect: (item) => {
          setTarget(item);
          setRefusal(null);
        },
      })}
      {target && (
        <>
          <RecordSummaryCard
            type={type}
            record={target}
            title={title(target)}
            heading="Survives"
          />
          <div className="flex items-center justify-between bg-surface-2 rounded-xl p-3 gap-3">
            <div className="text-xs text-text-muted">
              Merge <span className="font-bold text-text">{title(record)}</span> into{" "}
              <span className="font-bold text-text">{title(target)}</span>. Everything
              linked to it moves to the surviving {noun}; its blank fields are filled
              from this one, and the duplicate is deleted. Where an account rated or
              listed both, the survivor&apos;s row is kept.{" "}
              {`${onePerRecord(type)}: the survivor's is kept and this one's dropped.`}
              {type === "franchise" ? " Its types join the survivor's." : null}
            </div>
            <button
              onClick={confirm}
              disabled={merging}
              className="shrink-0 px-3 py-1.5 bg-brand text-on-brand rounded-lg text-xs font-bold hover:bg-brand-hover transition flex items-center gap-1 disabled:opacity-50"
            >
              <i className={`fas ${merging ? "fa-circle-notch fa-spin" : "fa-code-merge"}`}></i>
              {merging ? "Merging..." : "Confirm Merge"}
            </button>
          </div>
          {refusal && (
            <p role="alert" className="text-xs text-danger bg-danger/10 border border-danger/40 rounded-xl p-3">
              {refusal}
            </p>
          )}
        </>
      )}
      <button
        onClick={() => {
          setOpen(false);
          setTarget(null);
        }}
        className="text-xs text-text-faint hover:text-text-muted font-bold"
      >
        Cancel merge
      </button>
    </div>
  );
}
