// Frontend: the Control Center's list of media entries short of a data
// completeness tier, each with the fields it still needs for that tier and a
// Does not exist button on each, so a field can be marked without opening the
// media entry's edit page.
//
// The server computes the list (GET /api/data-control/check/short-of-tier)
// and leaves out a gated type the session cannot see; the list filters the
// same way every other surface naming a gated type does. Marking writes the
// media entry's whole set of marks (PUT /api/completeness/.../marks), and a
// media entry left needing nothing for the tier leaves the list.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { endpoints } from "../../api/endpoints";
import { fetchJson, jsonBody } from "../../api/client";
import { useAuth } from "../../contexts/AuthContext";
import { visibleByType } from "../../lib/gatedTypes";
import { ownerTypeLabel } from "../../config/mediaRegistry";
import { missingLabel } from "../../lib/completeness";

export const SHORT_OF_TIERS = [
  "Complete",
  "Temporarily complete",
  "Sufficient",
  "Minimum",
];

export function markRow(rows, systemId, key, marks) {
  return rows
    .map((row) =>
      row.system_id === systemId
        ? {
            ...row,
            marks,
            missing: row.missing.filter((m) => m.key !== key),
          }
        : row,
    )
    .filter((row) => row.missing.length > 0);
}

export default function ShortOfTierList({ onError }) {
  const auth = useAuth();
  const [tier, setTier] = useState(SHORT_OF_TIERS[0]);
  const [result, setResult] = useState(null);
  const [failed, setFailed] = useState(null);
  const [marking, setMarking] = useState(null);

  useEffect(() => {
    let live = true;
    fetchJson(endpoints.dataControl.checkShortOfTier(tier))
      .then((data) => {
        if (!live) return;
        setFailed(null);
        setResult(data);
      })
      .catch((e) => {
        if (live) setFailed(e.message);
      });
    return () => {
      live = false;
    };
  }, [tier]);

  const loading = !failed && result?.tier !== tier;
  const rows = result?.tier === tier
    ? visibleByType(auth, result.entries, (e) => e.media_type)
    : [];

  async function mark(row, key) {
    setMarking(`${row.system_id}:${key}`);
    try {
      const answer = await fetchJson(
        endpoints.completeness.marks(row.media_type, row.system_id),
        { method: "PUT", ...jsonBody({ fields: [...row.marks, key] }) },
      );
      setResult((prev) => ({
        ...prev,
        entries: markRow(prev.entries, row.system_id, key, answer.marks),
      }));
    } catch (e) {
      onError?.(e.message);
    } finally {
      setMarking(null);
    }
  }

  return (
    <div className="space-y-3">
      <label className="flex items-center gap-2 text-xs text-text-muted">
        <span className="font-mono text-[10px] text-text-faint">Short of</span>
        <select
          aria-label="Tier"
          value={tier}
          onChange={(e) => setTier(e.target.value)}
          className="border border-border rounded-lg px-2 py-1 text-sm font-bold bg-surface"
        >
          {SHORT_OF_TIERS.map((t) => (
            <option key={t} value={t}>
              {t}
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
      {!loading && !failed && rows.length === 0 && (
        <p className="text-sm font-bold text-text-muted text-center py-6">
          No media entry is short of {tier}.
        </p>
      )}
      {!loading && rows.length > 0 && (
        <div className="bg-surface-2 border border-border rounded-xl p-4">
          <p className="text-sm font-bold text-text mb-2">
            {rows.length} media entr{rows.length !== 1 ? "ies" : "y"} short of{" "}
            {tier}
          </p>
          <ul className="max-h-[60vh] overflow-y-auto space-y-3">
            {rows.map((row) => (
              <li key={row.system_id} className="text-xs text-text-muted min-w-0">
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
                <div className="flex flex-wrap gap-1.5 mt-1">
                  {row.missing.map((m) => (
                    <span
                      key={m.key}
                      className="inline-flex items-center gap-1 border border-border rounded px-1.5 py-0.5 bg-surface"
                    >
                      <span>{missingLabel(m)}</span>
                      <button
                        type="button"
                        onClick={() => mark(row, m.key)}
                        disabled={marking === `${row.system_id}:${m.key}`}
                        aria-label={`Mark ${m.label} of ${row.name} as does not exist`}
                        className="font-mono text-[10px] text-text-faint hover:text-brand disabled:opacity-60"
                      >
                        Does not exist
                      </button>
                    </span>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
