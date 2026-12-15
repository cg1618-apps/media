import { useState } from "react";
import { Link } from "react-router-dom";

import { fetchJson, jsonBody } from "../../api/client";
import { endpoints } from "../../api/endpoints";
import { useToast } from "../../hooks/useToast";
import { useAuth } from "../../contexts/AuthContext";
import { visibleByType } from "../../lib/gatedTypes";
import { ownerTypeLabel } from "../../config/mediaRegistry";
import ListCheckModal from "../../components/modals/ListCheckModal";

// Not-needed note sections holding rows: each game or h-game section marked
// Not needed on the Modify page that still holds rows, which the detail page
// hides from everyone. Per row, Clear mark: the server re-checks that the
// section is still marked and still holds rows before clearing it
// (app/services/domain/note_section_marks.py), and the row goes either way.

const rowKey = (row) => `${row.system_id} ${row.section}`;

export default function NotNeededNoteSectionsModal({ result, onCleared, onClose }) {
  const auth = useAuth();
  const { showToast } = useToast();
  const [settled, setSettled] = useState(() => new Set());
  const [busy, setBusy] = useState(null);

  async function clearMark(row) {
    setBusy(rowKey(row));
    try {
      const done = await fetchJson(endpoints.dataControl.clearNoteSectionMarks(), {
        method: "POST",
        ...jsonBody({ rows: [{ system_id: row.system_id, section: row.section }] }),
      });
      setSettled((prev) => new Set(prev).add(rowKey(row)));
      showToast(done.cleared_count ? "success" : "warning", done.message);
      onCleared?.();
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
    } finally {
      setBusy(null);
    }
  }

  const rows = visibleByType(auth, result.rows, (r) => r.media_type).filter(
    (row) => !settled.has(rowKey(row)),
  );

  return (
    <ListCheckModal title="Not-Needed Note Sections With Rows" onClose={onClose} wide>
      {rows.length === 0 ? (
        <div className="text-center py-6">
          <i className="fas fa-check-circle text-4xl text-success block mb-3"></i>
          <p className="font-bold text-text-muted">
            Every note section marked not needed is empty.
          </p>
        </div>
      ) : (
        <div className="bg-surface-2 border border-border rounded-xl p-4">
          <p className="text-sm font-bold text-text mb-2">
            {rows.length} {rows.length === 1 ? "section" : "sections"} marked not needed
            with rows
          </p>
          <ul className="max-h-96 overflow-y-auto divide-y divide-border">
            {rows.map((row) => (
              <li
                key={rowKey(row)}
                className="flex items-center justify-between gap-3 py-2 text-xs text-text-muted min-w-0"
              >
                <div className="min-w-0">
                  <Link
                    to={`/modify?id=${row.system_id}&type=${row.media_type}`}
                    target="_blank"
                    rel="noreferrer"
                    className="block truncate font-bold hover:text-brand hover:underline"
                  >
                    {row.name}
                  </Link>
                  <span className="text-text-faint font-mono">
                    {ownerTypeLabel(row.media_type)} · {row.section_label} ·{" "}
                    {row.row_count} {row.row_count === 1 ? "row" : "rows"}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => clearMark(row)}
                  disabled={busy !== null}
                  aria-label={`Clear mark: ${row.name}, ${row.section_label}`}
                  className="shrink-0 px-2 py-0.5 font-bold text-brand border border-brand/40 rounded hover:bg-brand-soft disabled:opacity-40"
                >
                  Clear mark
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </ListCheckModal>
  );
}
