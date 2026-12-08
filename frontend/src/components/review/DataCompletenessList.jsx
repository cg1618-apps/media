// Frontend: the Control Center's Data Completeness list - every media entry
// in the section of the data completeness tier it shows, each with the fields
// it still needs for every tier above its own and a Does not exist button on
// each, so a field can be marked without opening the media entry's edit page.
//
// The server computes the list and pages each section fifty rows at a time
// (GET /api/data-control/check/completeness), leaving out a gated type the
// session cannot see; the list filters the same way every other surface naming
// a gated type does. Marking writes the media entry's whole set of marks
// (PUT /api/completeness/.../marks), then refetches that one row and moves it
// to the section of the tier it now shows.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { endpoints } from "../../api/endpoints";
import { fetchJson, jsonBody } from "../../api/client";
import { useAuth } from "../../contexts/AuthContext";
import { visibleByType, visibleMediaTypes } from "../../lib/gatedTypes";
import { MEDIA_TYPE_LABELS, ownerTypeLabel } from "../../config/mediaRegistry";
import { missingLabel } from "../../lib/completeness";
import { Button } from "../ui/primitives";

export const LIST_TIERS = [
  "Complete",
  "Sufficient",
  "Temporarily complete",
  "Minimum",
  "Incomplete",
];

const byTypeThenName = (a, b) =>
  a.media_type.localeCompare(b.media_type) ||
  (a.name || "").localeCompare(b.name || "", undefined, { sensitivity: "base" });

/**
 * `state` with `row`, which showed `fromTier`, moved to the section of the
 * tier it shows now and both counts adjusted; replaced in place when its
 * tier held. A section not loaded yet is left to load it itself.
 */
export function moveRow(state, fromTier, row) {
  const sections = { ...state.sections };
  const counts = { ...state.counts };
  const from = sections[fromTier];
  if (row.tier === fromTier) {
    sections[fromTier] = {
      ...from,
      entries: from.entries.map((r) => (r.system_id === row.system_id ? row : r)),
    };
    return { ...state, sections };
  }
  sections[fromTier] = {
    ...from,
    entries: from.entries.filter((r) => r.system_id !== row.system_id),
  };
  counts[fromTier] = Math.max(0, (counts[fromTier] ?? 1) - 1);
  counts[row.tier] = (counts[row.tier] ?? 0) + 1;
  const to = sections[row.tier];
  if (to) {
    sections[row.tier] = { ...to, entries: [...to.entries, row].sort(byTypeThenName) };
  }
  return { ...state, counts, sections };
}

function sectionsOf(data) {
  return Object.fromEntries(
    data.sections.map((s) => [s.tier, { page: s.page, entries: s.entries }]),
  );
}

export default function DataCompletenessList({ onError }) {
  const auth = useAuth();
  const [mediaType, setMediaType] = useState("");
  const [state, setState] = useState(null);
  const [failed, setFailed] = useState(null);
  const [open, setOpen] = useState(() =>
    Object.fromEntries(LIST_TIERS.map((t) => [t, t !== "Complete"])),
  );
  const [marking, setMarking] = useState(null);

  useEffect(() => {
    let live = true;
    fetchJson(endpoints.dataControl.checkCompleteness({ mediaType }))
      .then((data) => {
        if (!live) return;
        setFailed(null);
        setState({
          mediaType,
          pageSize: data.page_size,
          counts: data.counts,
          sections: sectionsOf(data),
        });
      })
      .catch((e) => {
        if (live) setFailed(e.message);
      });
    return () => {
      live = false;
    };
  }, [mediaType]);

  async function goToPage(tier, page) {
    try {
      const data = await fetchJson(
        endpoints.dataControl.checkCompleteness({ mediaType, tier, page }),
      );
      setState((prev) => ({
        ...prev,
        counts: data.counts,
        sections: { ...prev.sections, ...sectionsOf(data) },
      }));
    } catch (e) {
      onError?.(e.message);
    }
  }

  async function mark(row, key) {
    setMarking(`${row.system_id}:${key}`);
    try {
      await fetchJson(endpoints.completeness.marks(row.media_type, row.system_id), {
        method: "PUT",
        ...jsonBody({ fields: [...row.marks, key] }),
      });
      const fresh = await fetchJson(
        endpoints.dataControl.checkCompletenessEntry(row.media_type, row.system_id),
      );
      setState((prev) => moveRow(prev, row.tier, fresh));
    } catch (e) {
      onError?.(e.message);
    } finally {
      setMarking(null);
    }
  }

  const types = visibleMediaTypes(auth, Object.keys(MEDIA_TYPE_LABELS));
  const loading = !failed && state?.mediaType !== mediaType;

  return (
    <div className="space-y-3">
      <label className="flex items-center gap-2 text-xs text-text-muted">
        <span className="font-mono text-[10px] text-text-faint">Type</span>
        <select
          aria-label="Media type"
          value={mediaType}
          onChange={(e) => setMediaType(e.target.value)}
          className="border border-border rounded-lg px-2 py-1 text-sm font-bold bg-surface"
        >
          <option value="">All types</option>
          {types.map((t) => (
            <option key={t} value={t}>
              {ownerTypeLabel(t)}
            </option>
          ))}
        </select>
      </label>
      {failed && <p className="text-sm text-danger">{failed}</p>}
      {loading && (
        <p className="text-sm text-text-faint">
          <i className="fas fa-circle-notch fa-spin"></i>
        </p>
      )}
      {!loading &&
        !failed &&
        LIST_TIERS.map((tier) => (
          <TierSection
            key={tier}
            tier={tier}
            count={state.counts[tier] ?? 0}
            pageSize={state.pageSize}
            section={state.sections[tier]}
            rows={visibleByType(auth, state.sections[tier]?.entries ?? [], (r) => r.media_type)}
            open={open[tier]}
            onToggle={() => setOpen((prev) => ({ ...prev, [tier]: !prev[tier] }))}
            onPage={(page) => goToPage(tier, page)}
            onMark={mark}
            marking={marking}
          />
        ))}
    </div>
  );
}

function TierSection({ tier, count, pageSize, section, rows, open, onToggle, onPage, onMark, marking }) {
  const page = section?.page ?? 1;
  const totalPages = Math.max(1, Math.ceil(count / pageSize));
  return (
    <section aria-label={tier} className="bg-surface-2 border border-border rounded-xl p-4">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="w-full flex items-center gap-2 text-sm font-bold text-text"
      >
        <i className={`fas text-xs text-text-faint ${open ? "fa-chevron-down" : "fa-chevron-right"}`}></i>
        <span>{tier}</span>
        <span className="font-mono text-xs text-text-faint">{count}</span>
      </button>
      {open && (
        <div className="mt-2">
          {rows.length === 0 ? (
            <p className="text-xs text-text-faint">No media entry.</p>
          ) : (
            <ul className="space-y-3">
              {rows.map((row) => (
                <TierRow key={row.system_id} row={row} onMark={onMark} marking={marking} />
              ))}
            </ul>
          )}
          {totalPages > 1 && (
            <div className="flex items-center justify-between mt-3">
              <Button size="sm" onClick={() => onPage(page - 1)} disabled={page <= 1}>
                Previous
              </Button>
              <span className="font-mono text-[11px] text-text-faint">
                Page {page} of {totalPages}
              </span>
              <Button size="sm" onClick={() => onPage(page + 1)} disabled={page >= totalPages}>
                Next
              </Button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

function TierRow({ row, onMark, marking }) {
  return (
    <li aria-label={row.name} className="text-xs text-text-muted min-w-0">
      <div className="flex items-center justify-between gap-2">
        <Link
          to={`/modify?id=${row.system_id}&type=${row.media_type}`}
          target="_blank"
          rel="noreferrer"
          className="truncate font-bold hover:text-brand hover:underline"
        >
          {row.name}
        </Link>
        <span className="text-text-faint font-mono shrink-0">
          {ownerTypeLabel(row.media_type)} · {row.tier}
        </span>
      </div>
      {row.needs.map((need) => (
        <div key={need.tier} className="flex flex-wrap items-center gap-1.5 mt-1">
          <span className="font-mono text-[10px] text-text-faint">{need.tier}</span>
          {need.fields.map((field) => (
            <span
              key={field.key}
              className="inline-flex items-center gap-1 border border-border rounded px-1.5 py-0.5 bg-surface"
            >
              <span>{missingLabel(field)}</span>
              <button
                type="button"
                onClick={() => onMark(row, field.key)}
                disabled={marking === `${row.system_id}:${field.key}`}
                aria-label={
                  field.lacks_day
                    ? `Mark the day of ${field.label} of ${row.name} as does not exist`
                    : `Mark ${field.label} of ${row.name} as does not exist`
                }
                className="font-mono text-[10px] text-text-faint hover:text-brand disabled:opacity-60"
              >
                {field.lacks_day ? "No day" : "Does not exist"}
              </button>
            </span>
          ))}
        </div>
      ))}
    </li>
  );
}
