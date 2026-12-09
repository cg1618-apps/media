// Frontend: page component file for DataHistory.
import { useState, useEffect, useCallback } from "react";
import { Link } from "react-router-dom";
import { endpoints } from "../../api/endpoints";
import { entityPath } from "../../lib/entityPath";

import { sectionTitleCls } from "../../components/ui/primitives";
// entityPath returns "" when an entity has no public_id; never navigate to the site root.
function goTo(path) {
  if (path) window.location.href = path;
}

function formatDate(dateStr) {
  if (!dateStr) return "-";
  return new Date(dateStr).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function DeletedTable({ records, onRefresh }) {
  const [page, setPage] = useState(1);
  const pageSize = 8;
  const totalPages = Math.ceil(records.length / pageSize) || 1;
  const slice = records.slice((page - 1) * pageSize, page * pageSize);

  async function handleDeleteRecord(recordId) {
    if (!confirm("Delete this record from Recently Deleted Records?")) return;
    await fetch(`/api/system/deleted/${recordId}`, {
      method: "DELETE",
      credentials: "include",
    });
    onRefresh();
  }

  async function handleClearOld() {
    if (!confirm("Delete old records? The 5 most recent entries will be kept."))
      return;
    await fetch("/api/system/deleted", {
      method: "DELETE",
      credentials: "include",
    });
    onRefresh();
  }

  function renderAdditional(d) {
    if (d.type === "System Options" && d.category) {
      return (
        <span className="text-text-faint text-xs">Category: {d.category}</span>
      );
    }
    if (d.type === "Character Identity" && d.category) {
      return (
        <span className="text-text-faint text-xs">Character: {d.category}</span>
      );
    }
    if (d.type === "Franchise" && d.franchise_type) {
      return (
        <span className="text-text-faint text-xs">Type: {d.franchise_type}</span>
      );
    }
    // A tombstone keeps the label it was written under, so a book deleted
    // before the type was renamed still reads "Novel".
    if (["Anime", "TV Show", "Movie", "Cartoon", "Manga", "Book", "Novel"].includes(d.type)) {
      return (
        <div className="text-xs text-text-faint space-y-0.5">
          {d.franchise_cn && <div>Franchise: {d.franchise_cn}</div>}
          {d.series_cn && <div>Series: {d.series_cn}</div>}
        </div>
      );
    }
    if (d.type === "Anime Movie" && d.franchise_cn) {
      return (
        <span className="text-text-faint text-xs">
          Franchise: {d.franchise_cn}
        </span>
      );
    }
    if (d.type === "Series" && d.franchise_cn) {
      return (
        <span className="text-text-faint text-xs">
          Franchise: {d.franchise_cn}
        </span>
      );
    }
    return null;
  }

  return (
    <div className="bg-surface rounded-2xl border border-border shadow-sm overflow-hidden flex flex-col">
      <div className="border-b border-border px-5 py-3 flex items-center justify-between">
        <span className={sectionTitleCls}>
          Recently deleted records
        </span>
        <div className="flex items-center gap-3">
          <button
            onClick={handleClearOld}
            className="text-xs font-bold text-danger/70 hover:text-danger transition"
            title="Delete old records, keep 5 most recent"
          >
            <i className="fas fa-trash mr-1"></i>Clear Old
          </button>
          <button
            onClick={onRefresh}
            className="text-text-faint hover:text-danger transition"
          >
            <i className="fas fa-redo"></i>
          </button>
        </div>
      </div>
      <div className="overflow-x-auto flex-1">
        <table className="w-full text-sm text-left">
          <thead className="text-[10px] font-black text-text-faint bg-surface sticky top-0 border-b border-border shadow-sm z-10">
            <tr>
              <th className="px-5 py-2.5 whitespace-nowrap">Time</th>
              <th className="px-5 py-2.5">Type</th>
              <th className="px-5 py-2.5">Name (CN)</th>
              <th className="px-5 py-2.5">Name (EN)</th>
              <th className="px-5 py-2.5">Additional Info</th>
              <th className="px-3 py-2.5"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {slice.map((d, i) => (
              <tr key={i} className="hover:bg-danger/10 transition group">
                <td className="px-5 py-2.5 text-text-faint whitespace-nowrap text-xs">
                  {formatDate(d.timestamp)}
                </td>
                <td className="px-5 py-2.5">
                  <span className="px-2 py-0.5 rounded text-[9px] font-bold border bg-danger/10 text-danger border-danger/40">
                    {d.type}
                  </span>
                </td>
                <td
                  className="px-5 py-2.5 font-bold text-text max-w-[160px] truncate"
                  title={d.name_cn}
                >
                  {d.name_cn || "-"}
                </td>
                <td
                  className="px-5 py-2.5 text-text-muted max-w-[160px] truncate text-xs"
                  title={d.name_en}
                >
                  {d.name_en || ""}
                </td>
                <td className="px-5 py-2.5 max-w-[180px]">
                  {renderAdditional(d)}
                </td>
                <td className="px-3 py-2.5">
                  <button
                    onClick={() => handleDeleteRecord(d.id)}
                    className="opacity-0 group-hover:opacity-100 text-text-faint/60 hover:text-danger transition"
                    title="Delete this record"
                  >
                    <i className="fas fa-times text-xs"></i>
                  </button>
                </td>
              </tr>
            ))}
            {slice.length === 0 && (
              <tr>
                <td
                  colSpan={6}
                  className="text-center py-6 text-text-faint italic"
                >
                  No deleted entries found
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="bg-surface-2 px-6 py-3 border-t border-border flex items-center justify-between shrink-0">
        <div className="text-xs font-bold text-text-faint">
          Total Deleted: <span className="text-text">{records.length}</span>
        </div>
        <div className="flex items-center gap-4">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="p-2 text-text-faint hover:text-danger disabled:opacity-30 disabled:cursor-not-allowed transition"
          >
            <i className="fas fa-chevron-left"></i>
          </button>
          <div className="text-xs font-black text-text-muted tracking-tighter">
            Page {page} of {totalPages}
          </div>
          <button
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="p-2 text-text-faint hover:text-danger disabled:opacity-30 disabled:cursor-not-allowed transition"
          >
            <i className="fas fa-chevron-right"></i>
          </button>
        </div>
      </div>
    </div>
  );
}

// Recent adds and edits: one list from the server across every media type,
// group and entity, newest first - the newest 50, eight a page. A row opens
// its record's page.
function ChangesTable({ changes, onRefresh }) {
  const [page, setPage] = useState(1);
  const pageSize = 8;
  const totalPages = Math.ceil(changes.length / pageSize) || 1;
  const slice = changes.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="bg-surface rounded-2xl border border-border shadow-sm overflow-hidden flex flex-col">
      <div className="border-b border-border px-5 py-3 flex items-center justify-between">
        <span className={sectionTitleCls}>Recent adds and edits</span>
        <button
          onClick={onRefresh}
          className="text-text-faint hover:text-brand transition"
        >
          <i className="fas fa-redo"></i>
        </button>
      </div>
      <div className="overflow-x-auto flex-1">
        <table className="w-full text-sm text-left">
          <thead className="text-[10px] font-black text-text-faint bg-surface sticky top-0 border-b border-border shadow-sm z-10">
            <tr>
              <th className="px-5 py-2.5 whitespace-nowrap">Time</th>
              <th className="px-5 py-2.5">Change</th>
              <th className="px-5 py-2.5">Type</th>
              <th className="px-5 py-2.5">Name (CN)</th>
              <th className="px-5 py-2.5">Name (EN)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {slice.map((c) => (
              <tr
                key={`${c.route}-${c.public_id}-${c.change}`}
                className="hover:bg-surface-2 transition cursor-pointer"
                onClick={() =>
                  goTo(entityPath(c.route, { public_id: c.public_id, name_en: c.name_en }))
                }
              >
                <td className="px-5 py-2.5 text-text-faint whitespace-nowrap text-xs">
                  {formatDate(c.timestamp)}
                </td>
                <td className="px-5 py-2.5 text-text-muted whitespace-nowrap text-xs font-medium">
                  {c.change}
                </td>
                <td className="px-5 py-2.5">
                  <span className="bg-surface-2 border border-border px-2 py-0.5 rounded text-[10px] font-bold text-text-muted">
                    {c.type}
                  </span>
                </td>
                <td
                  className="px-5 py-2.5 font-bold text-text max-w-[200px] truncate"
                  title={c.name_cn}
                >
                  {c.name_cn || "-"}
                </td>
                <td
                  className="px-5 py-2.5 text-text-muted max-w-[200px] truncate text-xs"
                  title={c.name_en}
                >
                  {c.name_en || ""}
                </td>
              </tr>
            ))}
            {slice.length === 0 && (
              <tr>
                <td colSpan={5} className="text-center py-6 text-text-faint italic">
                  No recent adds or edits
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="bg-surface-2 px-6 py-3 border-t border-border flex items-center justify-between shrink-0">
        <div className="text-xs font-bold text-text-faint">
          Total: <span className="text-text">{changes.length}</span>
        </div>
        <div className="flex items-center gap-4">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="p-2 text-text-faint hover:text-brand disabled:opacity-30 disabled:cursor-not-allowed transition"
          >
            <i className="fas fa-chevron-left"></i>
          </button>
          <div className="text-xs font-black text-text-muted tracking-tighter">
            Page {page} of {totalPages}
          </div>
          <button
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="p-2 text-text-faint hover:text-brand disabled:opacity-30 disabled:cursor-not-allowed transition"
          >
            <i className="fas fa-chevron-right"></i>
          </button>
        </div>
      </div>
    </div>
  );
}

// Fetches a list for the page; an unreachable server leaves it as it is.
function useList(url) {
  const [list, setList] = useState([]);
  const load = useCallback(async () => {
    try {
      const res = await fetch(url, { credentials: "include" });
      if (res.ok) setList(await res.json());
    } catch {
      /* ignore */
    }
  }, [url]);
  return [list, load];
}

export default function DataHistory() {
  const [deleted, loadDeleted] = useList(endpoints.system.deleted());
  const [changes, loadChanges] = useList(endpoints.system.history());

  useEffect(() => {
    loadDeleted();
    loadChanges();
  }, [loadDeleted, loadChanges]);

  return (
    <div className="max-w-[90rem] mx-auto px-4 sm:px-6 lg:px-8 py-8 w-full space-y-8">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-3xl font-black text-text tracking-tight">
            Data History
          </h1>
          <p className="text-sm text-text-faint mt-1">
            Recent additions, modifications, and deletions across the database.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/system"
            className="bg-surface border border-border-strong text-text-muted px-5 py-2.5 rounded-lg text-sm font-bold hover:bg-surface-2 hover:text-text hover:border-border-strong transition shadow-sm flex items-center"
          >
            <i className="fas fa-cog mr-2 text-text-faint"></i> Control Center
          </Link>
        </div>
      </div>

      {/* Database Record History */}
      <div className="space-y-6">
        <div className="flex items-center justify-between border-b-2 border-border pb-2">
          <h2 className="text-2xl font-black text-text tracking-tight">
            Database Record History
          </h2>
          <button
            onClick={() => {
              loadChanges();
              loadDeleted();
            }}
            className="text-text-faint hover:text-brand transition text-sm font-bold"
          >
            <i className="fas fa-redo mr-1"></i> Refresh
          </button>
        </div>

        <ChangesTable changes={changes} onRefresh={loadChanges} />

        {/* Recently Deleted Records */}
        <DeletedTable records={deleted} onRefresh={loadDeleted} />
      </div>
    </div>
  );
}
