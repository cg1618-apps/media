// Frontend: page component file for Admin.
import { useState, useEffect, useRef, useCallback } from "react";
import { Link } from "react-router-dom";
import { useToast } from "../../hooks/useToast";
import { endpoints } from "../../api/endpoints";
import { backupToast, pullToast, runBackup, runPull } from "../../api/sheets";
import { fetchJson, postEventStream } from "../../api/client";
import FxRatesEditor from "./FxRatesEditor";
import LogDetailsModal, {
  LogStatus,
  LogTrigger,
} from "../../components/modals/LogDetailsModal";
import PendingRegistrations from "./PendingRegistrations";
import AnnouncementBoard from "../../components/info/AnnouncementBoard";
import AnnouncementEditor, {
  ANNOUNCEMENTS_QUERY_KEY,
} from "../../components/dashboard/AnnouncementEditor";
import { useApiQuery } from "../../hooks/useApiQuery";
import { useAuth } from "../../contexts/AuthContext";
import { canSeeGatedType, visibleByType } from "../../lib/gatedTypes";
import { entityPath } from "../../lib/entityPath";
import { ownerTypeLabel } from "../../config/mediaRegistry";
import { formatLogTime } from "../../lib/formatters";
import { formatProgress } from "../../lib/progressStep";
import DataCompletenessList from "../../components/review/DataCompletenessList";
import ListCheckModal from "../../components/modals/ListCheckModal";
import CleanOrphansModal from "./CleanOrphans";
import MalNamesNotMatchedModal from "./MalNamesNotMatched";
import NotNeededNoteSectionsModal from "./NotNeededNoteSections";
import ReviewSummaryModal from "./ReviewSummary";
import {
  SEASON_CODES,
  followingSeason,
  formatSeasonValue,
  parseSeason,
} from "../../lib/season";
import DuplicatesView, {
  countDuplicates,
  duplicateSummary,
} from "../../components/review/DuplicatesView";
import MusicView, { musicSummary } from "../../components/review/MusicView";
import RelationView, {
  aloneSummary,
  countAloneGroups,
} from "../../components/review/RelationView";

// Streaming box (Fill or Replace)
// specificOptions: [{ label, url }] — renders a select+play row below the "All" button
function StreamBox({
  color,
  borderColor,
  titleColor,
  statusColor,
  title,
  icon,
  allLabel,
  allUrl,
  specificOptions,
  streamRunning,
  onStart,
  onStop,
  status,
}) {
  const [specificSelected, setSpecificSelected] = useState(
    specificOptions?.[0]?.url ?? "",
  );

  const selectCls = `w-full bg-surface border rounded-lg text-[10px] font-bold px-1 py-2 focus:outline-none ${borderColor.replace("border ", "border-")} ${titleColor}`;

  return (
    <div className={`${color} ${borderColor} rounded-xl p-4 flex flex-col`}>
      <h3 className={`text-sm font-bold ${titleColor} mb-3 flex items-center`}>
        <i className={`fas ${icon} mr-2 ${statusColor}`}></i> {title}
      </h3>
      <div className="space-y-2 mt-auto">
        {!streamRunning && (
          <>
            <button
              onClick={() => onStart(allUrl)}
              className={`w-full bg-surface hover:opacity-80 border py-2 rounded-lg text-xs font-bold shadow-sm transition ${borderColor.replace("border ", "border-")} ${titleColor}`}
            >
              {allLabel}
            </button>
            {specificOptions && specificOptions.length > 0 && (
              <div className="flex gap-2">
                <select
                  value={specificSelected}
                  onChange={(e) => setSpecificSelected(e.target.value)}
                  className={selectCls}
                >
                  {specificOptions.map((opt) => (
                    <option key={opt.url} value={opt.url}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => onStart(specificSelected)}
                  disabled={!specificSelected}
                  className={`bg-surface hover:opacity-80 border px-2.5 rounded-lg text-[10px] font-bold disabled:opacity-40 ${borderColor.replace("border ", "border-")} ${titleColor}`}
                >
                  <i className="fas fa-play"></i>
                </button>
              </div>
            )}
          </>
        )}
        {streamRunning && (
          <button
            onClick={onStop}
            className="w-full bg-danger text-white border border-danger-hover py-2 rounded-lg text-xs font-bold transition"
          >
            Force Stop
          </button>
        )}
      </div>
      {status && (
        <div
          className={`mt-2 text-[10px] font-bold break-words ${
            status.startsWith("Error") ||
            status.startsWith("Pipeline stopped") ||
            status.startsWith("Stream Error")
              ? "text-danger"
              : statusColor
          }`}
        >
          {status}
        </div>
      )}
    </div>
  );
}

// Simple sync box (Pull or Push)
function SyncBox({
  color,
  borderColor,
  titleColor,
  statusColor,
  title,
  icon,
  children,
}) {
  return (
    <div className={`${color} ${borderColor} rounded-xl p-4 flex flex-col`}>
      <h3 className={`text-sm font-bold ${titleColor} mb-3 flex items-center`}>
        <i className={`fas ${icon} mr-2 ${statusColor}`}></i> {title}
      </h3>
      <div className="space-y-2 mt-auto">{children}</div>
    </div>
  );
}

// The log's page size: the server pages it, ten runs at a time.
const LOG_PAGE_SIZE = 10;

// Log table: one row per run, one page of them from the server; `total`
// counts every run. A run's operations (Fill Anime under Fill All), and every
// row's trigger, time and status, open in the Details popup
// (LogDetailsModal).
function LogsTable({ logs, total, page, onPage, onRefresh }) {
  const [detailsOf, setDetailsOf] = useState(null);
  const closeDetails = useCallback(() => setDetailsOf(null), []);
  const totalPages = Math.ceil(total / LOG_PAGE_SIZE) || 1;

  async function handleDeleteLog(logId) {
    if (!confirm("Delete this log entry and its operations?")) return;
    await fetch(`/api/system/logs/${logId}`, {
      method: "DELETE",
      credentials: "include",
    });
    // The last row of a later page gone: show the page before it.
    onPage(logs.length === 1 && page > 1 ? page - 1 : page);
  }

  async function handleClearAll() {
    if (!confirm("Delete old logs? The 10 most recent entries will be kept."))
      return;
    await fetch("/api/system/logs", {
      method: "DELETE",
      credentials: "include",
    });
    onPage(1);
  }

  return (
    <div className="bg-surface rounded-2xl border border-border shadow-sm overflow-hidden flex flex-col">
      {detailsOf && <LogDetailsModal log={detailsOf} onClose={closeDetails} />}
      <div className="bg-surface-2 border-b border-border px-6 py-4 flex items-center justify-between">
        <h2 className="text-lg font-black text-text flex items-center">
          Data Control Log
        </h2>
        <div className="flex items-center gap-3">
          <button
            onClick={handleClearAll}
            className="text-xs font-bold text-danger/70 hover:text-danger transition"
            title="Delete old logs, keep 10 most recent"
          >
            <i className="fas fa-trash mr-1"></i>Clear Old
          </button>
          <button
            onClick={onRefresh}
            className="text-text-faint hover:text-brand transition"
          >
            <i className="fas fa-redo"></i>
          </button>
        </div>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="text-[10px] font-black text-text-faint bg-surface border-b border-border">
            <tr>
              <th className="px-6 py-3">Action</th>
              <th className="px-6 py-3">Trigger</th>
              <th className="px-6 py-3">Time</th>
              <th className="px-6 py-3">Status</th>
              <th className="px-6 py-3"></th>
              <th className="px-3 py-3"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {logs.map((log) => {
              const name = log.action_specific || log.action_main || "Unknown";
              return (
                <tr
                  key={log.id}
                  className="hover:bg-surface-2 border-b border-border last:border-0 transition-colors group"
                >
                  <td className="px-6 py-3">
                    <div className="font-bold text-text">
                      {log.action_main || "Unknown"}
                    </div>
                    <div className="text-[10px] text-text-faint">
                      {log.action_specific || ""}
                    </div>
                  </td>
                  <td className="px-6 py-3">
                    <LogTrigger log={log} />
                  </td>
                  <td className="px-6 py-3 text-text-faint whitespace-nowrap">
                    {formatLogTime(log.timestamp)}
                  </td>
                  <td className="px-6 py-3">
                    <LogStatus log={log} />
                  </td>
                  <td className="px-6 py-3 whitespace-nowrap">
                    <button
                      onClick={() => setDetailsOf(log)}
                      aria-label={`Details for ${name}`}
                      className="text-xs font-bold text-text-muted hover:text-brand transition"
                    >
                      Details
                      {log.child_count > 0 && (
                        <span className="ml-1 text-text-faint">({log.child_count})</span>
                      )}
                    </button>
                  </td>
                  <td className="px-3 py-3">
                    <button
                      onClick={() => handleDeleteLog(log.id)}
                      className="opacity-0 group-hover:opacity-100 text-text-faint/60 hover:text-danger transition"
                      title="Delete this log entry"
                    >
                      <i className="fas fa-times text-xs"></i>
                    </button>
                  </td>
                </tr>
              );
            })}
            {logs.length === 0 && (
              <tr>
                <td
                  colSpan={6}
                  className="text-center py-6 italic text-text-faint"
                >
                  No data control logs found
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div className="bg-surface-2 px-6 py-3 border-t border-border flex items-center justify-between shrink-0">
        <div className="text-xs font-bold text-text-faint">
          Total Logs: <span className="text-text">{total}</span>
        </div>
        <div className="flex items-center gap-4">
          <button
            onClick={() => onPage(Math.max(1, page - 1))}
            disabled={page === 1}
            className="p-2 text-text-faint hover:text-brand disabled:opacity-30 disabled:cursor-not-allowed transition"
          >
            <i className="fas fa-chevron-left"></i>
          </button>
          <div className="text-xs font-black text-text-muted tracking-tighter">
            Page {page} of {totalPages}
          </div>
          <button
            onClick={() => onPage(Math.min(totalPages, page + 1))}
            disabled={page >= totalPages}
            className="p-2 text-text-faint hover:text-brand disabled:opacity-30 disabled:cursor-not-allowed transition"
          >
            <i className="fas fa-chevron-right"></i>
          </button>
        </div>
      </div>
    </div>
  );
}

const TENRAI_TYPES = ["TV", "ONA", "OVA", "Movie", "Special"];

function CoverImageModal({
  result,
  onDownload,
  onSetFields,
  onDeleteOrphaned,
  onClose,
  downloading,
  setting,
  deleting,
}) {
  const [selected, setSelected] = useState(new Set());
  const allIds = result.missing.map((m) => m.system_id);
  const allSelected =
    allIds.length > 0 && allIds.every((id) => selected.has(id));

  function toggleAll() {
    setSelected(allSelected ? new Set() : new Set(allIds));
  }
  function toggleOne(id) {
    setSelected((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="bg-surface rounded-2xl shadow-xl w-full max-w-md flex flex-col max-h-[90vh]">
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <h2 className="text-lg font-black text-text">
            Cover Image Check
          </h2>
          <button
            onClick={onClose}
            className="text-text-faint hover:text-text-muted transition text-lg"
          >
            <i className="fas fa-times"></i>
          </button>
        </div>

        <div className="p-6 flex flex-col gap-4 overflow-y-auto">
          {result.should_use_count > 0 && (
            <div className="bg-warning/15 border border-warning/40 rounded-xl p-4">
              <p className="text-sm font-bold text-warning mb-2">
                {result.should_use_count} image
                {result.should_use_count !== 1 ? "s" : ""} in storage not linked
                to any entry
              </p>
              <div className="max-h-32 overflow-y-auto space-y-0.5 mb-3">
                {result.should_use.map((m, i) => (
                  <div key={i} className="text-xs text-text-muted truncate">
                    {m.name}
                  </div>
                ))}
              </div>
              <button
                onClick={onSetFields}
                disabled={setting}
                className="w-full px-3 py-1.5 text-xs font-bold text-on-brand bg-brand hover:bg-brand-hover rounded-lg transition disabled:opacity-60 flex items-center justify-center gap-2"
              >
                {setting && <i className="fas fa-circle-notch fa-spin"></i>}
                {setting ? "Setting..." : "Set All Cover Image Fields"}
              </button>
            </div>
          )}

          {result.orphaned_count > 0 && (
            <div className="bg-surface-2 border border-border rounded-xl p-4">
              <p className="text-sm font-bold text-text-muted mb-2">
                {result.orphaned_count} orphaned file
                {result.orphaned_count !== 1 ? "s" : ""} in storage
              </p>
              <div className="max-h-28 overflow-y-auto space-y-0.5 mb-3">
                {result.orphaned.map((filename, i) => (
                  <div
                    key={i}
                    className="text-xs text-text-faint font-mono truncate"
                  >
                    {filename}
                  </div>
                ))}
              </div>
              <button
                onClick={onDeleteOrphaned}
                disabled={deleting}
                className="w-full px-3 py-1.5 text-xs font-bold text-white bg-danger hover:bg-danger rounded-lg transition disabled:opacity-60 flex items-center justify-center gap-2"
              >
                {deleting && <i className="fas fa-circle-notch fa-spin"></i>}
                {deleting ? "Deleting..." : "Delete All Orphaned Files"}
              </button>
            </div>
          )}

          <p className="text-sm text-text-faint">
            Checked{" "}
            <span className="font-bold text-text">
              {result.total_checked}
            </span>{" "}
            entries with a cover image record.
          </p>

          {result.missing_count === 0 ? (
            <div className="text-center py-6">
              <i className="fas fa-check-circle text-4xl text-success block mb-3"></i>
              <p className="font-bold text-text-muted">
                All cover images are present.
              </p>
            </div>
          ) : (
            <div className="bg-surface-2 border border-border rounded-xl p-4">
              <div className="flex items-center justify-between mb-2">
                <p className="text-sm font-bold text-text">
                  {result.missing_count} missing cover image
                  {result.missing_count !== 1 ? "s" : ""}
                </p>
                <button
                  onClick={toggleAll}
                  className="text-xs text-brand hover:underline"
                >
                  {allSelected ? "Deselect All" : "Select All"}
                </button>
              </div>
              <div className="max-h-44 overflow-y-auto space-y-1">
                {result.missing.map((m) => (
                  <label
                    key={m.system_id}
                    className="flex items-center gap-2 text-xs text-text-muted cursor-pointer truncate"
                  >
                    <input
                      type="checkbox"
                      checked={selected.has(m.system_id)}
                      onChange={() => toggleOne(m.system_id)}
                      className="accent-brand shrink-0"
                    />
                    <span className="font-mono bg-surface-3 px-1 rounded shrink-0">
                      {m.entry_type}
                    </span>
                    <span className="truncate">{m.name}</span>
                  </label>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="flex justify-end gap-3 px-6 pb-5 border-t border-border pt-4">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-bold text-text-muted bg-surface-2 hover:bg-surface-3 rounded-lg transition"
          >
            Close
          </button>
          {result.missing_count > 0 && (
            <>
              <button
                onClick={() => onDownload([...selected])}
                disabled={downloading || selected.size === 0}
                className="px-4 py-2 text-sm font-bold text-brand border border-brand hover:bg-brand-soft rounded-lg transition disabled:opacity-40"
              >
                Download Selected ({selected.size})
              </button>
              <button
                onClick={() => onDownload(null)}
                disabled={downloading}
                className="px-4 py-2 text-sm font-bold text-on-brand bg-brand hover:opacity-90 rounded-lg transition disabled:opacity-60 flex items-center gap-2"
              >
                {downloading && <i className="fas fa-circle-notch fa-spin"></i>}
                {downloading ? "Downloading..." : "Download All"}
              </button>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

// Remove Uncast Characters: every character with no casting, all ticked to
// start - untick the ones to keep. The server re-checks each ticked one and
// skips any cast since this list was drawn.
// What Remove Selected asks before it removes: the count, and the name of
// every identity that goes with the ticked characters.
function uncastConfirmText(characters) {
  const identities = characters.flatMap((c) => c.identities ?? []);
  const noun = characters.length === 1 ? "character" : "characters";
  let text = `Remove ${characters.length} uncast ${noun}?`;
  if (identities.length > 0) {
    text += ` Their identities are deleted with them: ${identities.join(", ")}.`;
  }
  return text;
}

function UncastCharactersModal({ result, onRemove, onClose, removing }) {
  const allIds = result.characters.map((c) => c.system_id);
  const [selected, setSelected] = useState(() => new Set(allIds));
  const allSelected =
    allIds.length > 0 && allIds.every((id) => selected.has(id));

  function toggleAll() {
    setSelected(allSelected ? new Set() : new Set(allIds));
  }
  function toggleOne(id) {
    setSelected((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="bg-surface rounded-2xl shadow-xl w-full max-w-md flex flex-col max-h-[90vh]">
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <h2 className="text-lg font-black text-text">Uncast Characters</h2>
          <button
            onClick={onClose}
            aria-label="Close"
            className="text-text-faint hover:text-text-muted transition text-lg"
          >
            <i className="fas fa-times"></i>
          </button>
        </div>

        <div className="p-6 flex flex-col gap-4 overflow-y-auto">
          {result.count === 0 ? (
            <div className="text-center py-6">
              <i className="fas fa-check-circle text-4xl text-success block mb-3"></i>
              <p className="font-bold text-text-muted">
                Every character is cast on something.
              </p>
            </div>
          ) : (
            <>
              <p className="text-sm text-text-faint">
                Removing a character also removes its identities and its own
                portrait files. Untick any you want to keep.
              </p>
              <div className="bg-surface-2 border border-border rounded-xl p-4">
                <div className="flex items-center justify-between mb-2">
                  <p className="text-sm font-bold text-text">
                    {result.count} character{result.count !== 1 ? "s" : ""}{" "}
                    with no casting
                  </p>
                  <button
                    onClick={toggleAll}
                    className="text-xs text-brand hover:underline"
                  >
                    {allSelected ? "Deselect All" : "Select All"}
                  </button>
                </div>
                <div className="max-h-80 overflow-y-auto space-y-1">
                  {result.characters.map((c) => (
                    <label
                      key={c.system_id}
                      className="flex items-center gap-2 text-xs text-text-muted cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={selected.has(c.system_id)}
                        onChange={() => toggleOne(c.system_id)}
                        aria-label={c.name}
                        className="accent-brand shrink-0"
                      />
                      <Link
                        to={entityPath("character", {
                          public_id: c.public_id,
                          display_name: c.name,
                        })}
                        target="_blank"
                        rel="noreferrer"
                        className="truncate hover:text-brand hover:underline"
                      >
                        {c.name}
                      </Link>
                      {c.identity_count > 0 && (
                        <span className="font-mono bg-surface-3 px-1 rounded shrink-0">
                          +{c.identity_count}{" "}
                          {c.identity_count !== 1 ? "identities" : "identity"}
                        </span>
                      )}
                      {c.has_photo && (
                        <i
                          className="fas fa-image text-text-faint shrink-0"
                          title="Has a portrait"
                        ></i>
                      )}
                    </label>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>

        <div className="flex justify-end gap-3 px-6 pb-5 border-t border-border pt-4">
          <button
            onClick={onClose}
            className="px-4 py-2 text-sm font-bold text-text-muted bg-surface-2 hover:bg-surface-3 rounded-lg transition"
          >
            Close
          </button>
          {result.count > 0 && (
            <button
              onClick={() => {
                const ticked = result.characters.filter((c) => selected.has(c.system_id));
                if (confirm(uncastConfirmText(ticked))) onRemove([...selected]);
              }}
              disabled={removing || selected.size === 0}
              className="px-4 py-2 text-sm font-bold text-white bg-danger hover:opacity-90 rounded-lg transition disabled:opacity-40 flex items-center gap-2"
            >
              {removing && <i className="fas fa-circle-notch fa-spin"></i>}
              {removing ? "Removing..." : `Remove Selected (${selected.size})`}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

// The two game list-price checks. Both list the caller's own copies across
// games and h-games; an h-game row is shown only to a session that may see
// the type, like every other surface naming a gated type.
const LIST_PRICE_REGIONS = [
  ["US", "price_original_us"],
  ["JP", "price_original_jp"],
  ["TW", "price_original_tw"],
];

function listPriceSummary(row) {
  return LIST_PRICE_REGIONS.map(
    ([label, column]) => `${label} ${row[column] ?? "—"}`,
  ).join(" · ");
}

function GameEntryLink({ row }) {
  return (
    <Link
      to={entityPath(row.media_type, {
        public_id: row.public_id,
        display_name: row.name,
      })}
      target="_blank"
      rel="noreferrer"
      className="truncate hover:text-brand hover:underline"
    >
      {row.name}
    </Link>
  );
}

// Seasonal Rows No Anime Holds: each person's seasonal rows whose season no
// anime holds, with every count zero and no rating, all ticked to start. The
// server re-checks each ticked row and skips any that no longer qualifies.
function seasonalRowKey(row) {
  return `${row.user_id} ${row.seasonal}`;
}

function OrphanSeasonalRowsModal({ result, onRemove, onClose, removing }) {
  const allKeys = result.rows.map(seasonalRowKey);
  const [selected, setSelected] = useState(() => new Set(allKeys));
  const allSelected =
    allKeys.length > 0 && allKeys.every((key) => selected.has(key));

  function toggleAll() {
    setSelected(allSelected ? new Set() : new Set(allKeys));
  }
  function toggleOne(key) {
    setSelected((prev) => {
      const next = new Set(prev);
      next.has(key) ? next.delete(key) : next.add(key);
      return next;
    });
  }

  return (
    <ListCheckModal
      title="Seasonal Rows No Anime Holds"
      onClose={onClose}
      footer={
        result.count > 0 && (
          <button
            onClick={() =>
              onRemove(
                result.rows
                  .filter((row) => selected.has(seasonalRowKey(row)))
                  .map(({ user_id, seasonal }) => ({ user_id, seasonal })),
              )
            }
            disabled={removing || selected.size === 0}
            className="px-4 py-2 text-sm font-bold text-white bg-danger hover:opacity-90 rounded-lg transition disabled:opacity-40 flex items-center gap-2"
          >
            {removing && <i className="fas fa-circle-notch fa-spin"></i>}
            {removing ? "Removing..." : `Remove Selected (${selected.size})`}
          </button>
        )
      }
    >
      {result.count === 0 ? (
        <AllClear message="Every seasonal row's season is held by an anime, or has counts or a rating." />
      ) : (
        <div className="bg-surface-2 border border-border rounded-xl p-4">
          <div className="flex items-center justify-between mb-2">
            <p className="text-sm font-bold text-text">
              {counted(result.count, "seasonal row", "seasonal rows")} no anime holds
            </p>
            <button
              onClick={toggleAll}
              className="text-xs text-brand hover:underline"
            >
              {allSelected ? "Deselect All" : "Select All"}
            </button>
          </div>
          <div className="max-h-80 overflow-y-auto space-y-1">
            {result.rows.map((row) => {
              const key = seasonalRowKey(row);
              return (
                <label
                  key={key}
                  className="flex items-center gap-2 text-xs text-text-muted cursor-pointer"
                >
                  <input
                    type="checkbox"
                    checked={selected.has(key)}
                    onChange={() => toggleOne(key)}
                    aria-label={`${row.seasonal} ${row.username ?? ""}`.trim()}
                    className="accent-brand shrink-0"
                  />
                  <span className="font-mono">{row.seasonal}</span>
                  <span className="truncate text-text-faint">{row.username}</span>
                </label>
              );
            })}
          </div>
        </div>
      )}
    </ListCheckModal>
  );
}

const SEASON_LABELS = { WIN: "Winter", SPR: "Spring", SUM: "Summer", FAL: "Fall" };

// Set manually: a season and a year, saved as "<CODE> <YEAR>". Opens on the
// stored season, or on the one Next would set when nothing readable is
// stored.
function SetSeasonModal({ current, onSet, onClose, setting }) {
  const start = parseSeason(current) ?? followingSeason(current);
  const [code, setCode] = useState(start.code);
  const [year, setYear] = useState(String(start.year));
  const valid = /^[0-9]{4}$/.test(year);

  return (
    <ListCheckModal
      title="Set Current Season"
      onClose={onClose}
      footer={
        <button
          onClick={() => onSet(formatSeasonValue({ code, year }))}
          disabled={setting || !valid}
          className="px-4 py-2 text-sm font-bold text-on-brand bg-brand hover:opacity-90 rounded-lg transition disabled:opacity-40 flex items-center gap-2"
        >
          {setting && <i className="fas fa-circle-notch fa-spin"></i>}
          {setting ? "Saving..." : "Set"}
        </button>
      }
    >
      <select
        value={code}
        onChange={(e) => setCode(e.target.value)}
        aria-label="Season"
        className="w-full bg-surface-2 border border-border-strong rounded-lg text-sm font-bold focus:ring-brand focus:border-brand py-2.5"
      >
        {SEASON_CODES.map((c) => (
          <option key={c} value={c}>
            {SEASON_LABELS[c]} ({c})
          </option>
        ))}
      </select>
      <input
        type="number"
        value={year}
        onChange={(e) => setYear(e.target.value)}
        aria-label="Year"
        placeholder="YYYY"
        className="w-full bg-surface-2 border border-border-strong rounded-lg text-sm font-mono focus:ring-brand focus:border-brand py-2.5 px-3"
      />
    </ListCheckModal>
  );
}

function AllClear({ message }) {
  return (
    <div className="text-center py-6">
      <i className="fas fa-check-circle text-4xl text-success block mb-3"></i>
      <p className="font-bold text-text-muted">{message}</p>
    </div>
  );
}

// Game price checks, over the installation owner's copies whoever presses
// the button. Free Games With a List Price: every game held as a Free copy
// whose list price is not 0 in all three regions, all ticked to start; the
// server re-checks each ticked one and skips any that no longer qualifies.
// Bought Copies Without a List Price: the copies the game spend page cannot
// price, each linked to its game. The server leaves h-games out for a
// session that cannot see the type; they are filtered by type here too.
function GamePriceChecksModal({ free, bought, onZero, onClose, zeroing }) {
  const auth = useAuth();
  const entries = visibleByType(auth, free.entries, (e) => e.media_type);
  const copies = visibleByType(auth, bought.copies, (c) => c.media_type);
  const allIds = entries.map((e) => e.system_id);
  const [selected, setSelected] = useState(() => new Set(allIds));
  const allSelected =
    allIds.length > 0 && allIds.every((id) => selected.has(id));
  const ownerFound = free.owner_found !== false && bought.owner_found !== false;

  function toggleAll() {
    setSelected(allSelected ? new Set() : new Set(allIds));
  }
  function toggleOne(id) {
    setSelected((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });
  }

  return (
    <ListCheckModal
      title="Game Price Checks"
      onClose={onClose}
      footer={
        entries.length > 0 && (
          <button
            onClick={() => onZero([...selected])}
            disabled={zeroing || selected.size === 0}
            className="px-4 py-2 text-sm font-bold text-on-brand bg-brand hover:opacity-90 rounded-lg transition disabled:opacity-40 flex items-center gap-2"
          >
            {zeroing && <i className="fas fa-circle-notch fa-spin"></i>}
            {zeroing ? "Saving..." : `Set Selected to 0 (${selected.size})`}
          </button>
        )
      }
    >
      {!ownerFound ? (
        <p className="text-sm text-text-muted">
          No installation owner, so there are no copies to check.
        </p>
      ) : (
        <>
          <h3 className="text-sm font-black text-text">
            Free Games With a List Price
          </h3>
          {entries.length === 0 ? (
            <AllClear message="Every free game's list price is already 0." />
          ) : (
            <div className="bg-surface-2 border border-border rounded-xl p-4">
              <div className="flex items-center justify-between mb-2">
                <p className="text-sm font-bold text-text">
                  {entries.length} free game{entries.length !== 1 ? "s" : ""}{" "}
                  with a list price; a blank region counts as not 0
                </p>
                <button
                  onClick={toggleAll}
                  className="text-xs text-brand hover:underline"
                >
                  {allSelected ? "Deselect All" : "Select All"}
                </button>
              </div>
              <div className="max-h-80 overflow-y-auto space-y-1.5">
                {entries.map((e) => (
                  <label
                    key={e.system_id}
                    className="flex items-start gap-2 text-xs text-text-muted cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      checked={selected.has(e.system_id)}
                      onChange={() => toggleOne(e.system_id)}
                      aria-label={e.name}
                      className="accent-brand shrink-0 mt-0.5"
                    />
                    <span className="flex flex-col min-w-0">
                      <GameEntryLink row={e} />
                      <span className="text-text-faint font-mono">
                        {e.storefronts.join(", ") || "—"} · {listPriceSummary(e)}
                      </span>
                    </span>
                  </label>
                ))}
              </div>
            </div>
          )}
          <h3 className="text-sm font-black text-text">
            Bought Copies Without a List Price
          </h3>
          {copies.length === 0 ? (
            <AllClear message="Every bought copy's game has a list price." />
          ) : (
            <div className="bg-surface-2 border border-border rounded-xl p-4">
              <p className="text-sm font-bold text-text mb-2">
                {copies.length} bought cop{copies.length !== 1 ? "ies" : "y"}{" "}
                with no list price
              </p>
              <div className="max-h-80 overflow-y-auto space-y-1.5">
                {copies.map((c) => (
                  <div
                    key={c.copy_id}
                    className="flex flex-col text-xs text-text-muted min-w-0"
                  >
                    <GameEntryLink row={c} />
                    <span className="text-text-faint font-mono flex gap-2">
                      <span>
                        {c.storefront || "—"} · {c.copy_format || "—"}
                      </span>
                      <span>
                        {c.price_paid != null
                          ? `${c.price_currency || ""} ${c.price_paid}`.trim()
                          : "no price paid"}
                      </span>
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </ListCheckModal>
  );
}

// The catalogue-structure checks: media entries and series without a
// franchise, franchises without a type, franchises and series holding no
// media entry. Read only; each row links to its Modify page, where the save
// that fixes it is made. The server already leaves out a gated record the
// session cannot see; media entries are filtered by type here too, the way
// every other surface naming a gated type does.
function StructureRows({ heading, rows, type }) {
  if (rows.length === 0) return null;
  return (
    <div className="bg-surface-2 border border-border rounded-xl p-4">
      <p className="text-sm font-bold text-text mb-2">{heading}</p>
      <div className="max-h-80 overflow-y-auto space-y-1.5">
        {rows.map((row) => {
          const rowType = type ?? row.media_type;
          return (
            <div
              key={row.system_id}
              className="flex items-center justify-between gap-2 text-xs text-text-muted min-w-0"
            >
              <Link
                to={`/modify?id=${row.system_id}&type=${rowType}`}
                target="_blank"
                rel="noreferrer"
                className="truncate hover:text-brand hover:underline"
              >
                {row.name}
              </Link>
              {!type && (
                <span className="text-text-faint font-mono shrink-0">
                  {ownerTypeLabel(row.media_type)}
                </span>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

function counted(n, one, many) {
  return `${n} ${n === 1 ? one : many}`;
}

function WithoutFranchiseModal({ result, onClose }) {
  const auth = useAuth();
  const entries = visibleByType(auth, result.entries, (e) => e.media_type);
  const series = result.series;

  return (
    <ListCheckModal title="Media Entries and Series Without a Franchise" onClose={onClose}>
      {entries.length === 0 && series.length === 0 ? (
        <AllClear message="Every media entry and series belongs to a franchise." />
      ) : (
        <>
          <StructureRows
            heading={`${counted(entries.length, "media entry", "media entries")} without a franchise`}
            rows={entries}
          />
          <StructureRows
            heading={`${counted(series.length, "series", "series")} without a franchise`}
            rows={series}
            type="series"
          />
        </>
      )}
    </ListCheckModal>
  );
}

function FranchisesWithoutTypeModal({ result, onClose }) {
  return (
    <ListCheckModal title="Franchises Without a Type" onClose={onClose}>
      {result.franchises.length === 0 ? (
        <AllClear message="Every franchise has a type." />
      ) : (
        <StructureRows
          heading={`${counted(result.franchises.length, "franchise", "franchises")} without a type`}
          rows={result.franchises}
          type="franchise"
        />
      )}
    </ListCheckModal>
  );
}

function EmptyGroupsModal({ result, onClose }) {
  return (
    <ListCheckModal title="Empty Franchises and Series" onClose={onClose}>
      {result.franchises.length === 0 && result.series.length === 0 ? (
        <AllClear message="Every franchise and series holds a media entry." />
      ) : (
        <>
          <StructureRows
            heading={`${counted(result.franchises.length, "franchise", "franchises")} with no media entry`}
            rows={result.franchises}
            type="franchise"
          />
          <StructureRows
            heading={`${counted(result.series.length, "series", "series")} with no media entry`}
            rows={result.series}
            type="series"
          />
        </>
      )}
    </ListCheckModal>
  );
}

// Every stored fixed-choice value its list does not offer. Read only; a row
// links to the Modify page of the media entry or record that holds it, where
// a save changing it to a value on its list fixes it.
function ValuesNotOnListModal({ result, onClose }) {
  const auth = useAuth();
  const rows = result.rows.filter(
    (row) => !row.link_type || canSeeGatedType(auth, row.link_type),
  );
  return (
    <ListCheckModal title="Values Not on Their List" onClose={onClose}>
      {rows.length === 0 ? (
        <AllClear message="Every value is on its list." />
      ) : (
        <div className="bg-surface-2 border border-border rounded-xl p-4">
          <p className="text-sm font-bold text-text mb-2">
            {counted(rows.length, "value", "values")} not on{" "}
            {rows.length === 1 ? "its" : "their"} list
          </p>
          <div className="max-h-96 overflow-y-auto space-y-2">
            {rows.map((row, i) => (
              <div key={i} className="text-xs text-text-muted min-w-0">
                <div className="flex items-center justify-between gap-2">
                  {row.link_id ? (
                    <Link
                      to={`/modify?id=${row.link_id}&type=${row.link_type}`}
                      target="_blank"
                      rel="noreferrer"
                      className="truncate hover:text-brand hover:underline"
                    >
                      {row.name || row.record}
                    </Link>
                  ) : (
                    <span className="truncate">{row.name || row.record}</span>
                  )}
                  <span className="text-text-faint font-mono shrink-0">
                    {row.record}
                  </span>
                </div>
                <div className="text-text-faint">
                  {row.field}: <span className="font-mono text-danger">{row.value}</span>
                  {" · "}
                  {row.list.join(", ")}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </ListCheckModal>
  );
}

// The count checks: list rows above the total they display, and books whose
// arc rows pass their totals. Read only, nothing is changed; each row links
// to the media entry. The server leaves out a gated type the session cannot
// see; rows are filtered by type here too.
function ProgressAboveTotalModal({ result, onClose }) {
  const auth = useAuth();
  const rows = visibleByType(auth, result.rows, (r) => r.media_type);
  return (
    <ListCheckModal title="Progress Above Total" onClose={onClose}>
      {rows.length === 0 ? (
        <AllClear message="No list row is above its total." />
      ) : (
        <div className="bg-surface-2 border border-border rounded-xl p-4">
          <p className="text-sm font-bold text-text mb-2">
            {counted(rows.length, "list row", "list rows")} above{" "}
            {rows.length === 1 ? "its" : "their"} total
          </p>
          <div className="max-h-80 overflow-y-auto space-y-1.5">
            {rows.map((row) => (
              <div
                key={`${row.username}-${row.system_id}-${row.field}`}
                className="flex items-center justify-between gap-2 text-xs text-text-muted min-w-0"
              >
                <GameEntryLink row={row} />
                <span className="text-text-faint font-mono shrink-0 flex gap-2">
                  <span>{row.username}</span>
                  <span>{ownerTypeLabel(row.media_type)}</span>
                  <span>
                    {row.label} {formatProgress(row.value)} / {formatProgress(row.total)}
                  </span>
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </ListCheckModal>
  );
}

function BookTotalsModal({ result, onClose }) {
  return (
    <ListCheckModal title="Book Totals and Unit Rows" onClose={onClose}>
      {result.books.length === 0 ? (
        <AllClear message="No book has more arc rows or chapters than its totals, or unit rows its type does not take." />
      ) : (
        <div className="bg-surface-2 border border-border rounded-xl p-4">
          <p className="text-sm font-bold text-text mb-2">
            {counted(result.books.length, "book", "books")} whose unit rows do
            not fit {result.books.length === 1 ? "its" : "their"} totals or type
          </p>
          <div className="max-h-80 overflow-y-auto space-y-1.5">
            {result.books.map((book) => (
              <div
                key={book.system_id}
                className="flex items-center justify-between gap-2 text-xs text-text-muted min-w-0"
              >
                <GameEntryLink row={{ ...book, media_type: "book" }} />
                <span className="text-text-faint font-mono shrink-0 flex gap-2">
                  {book.arcs_over && (
                    <span>
                      {counted(book.arc_rows, "arc row", "arc rows")} / arc total{" "}
                      {formatProgress(book.arc_total)}
                    </span>
                  )}
                  {book.chapters_over && (
                    <span>
                      {formatProgress(book.ch_sum)} chapters in arcs / chapter total{" "}
                      {formatProgress(book.ch_total)}
                    </span>
                  )}
                  {book.wrong_kinds?.length > 0 && (
                    <span>
                      {book.wrong_kinds.join(", ")} rows on a {book.book_type || "book"}
                    </span>
                  )}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </ListCheckModal>
  );
}

function CompaniesWithoutIgdbModal({ result, onClose }) {
  return (
    <ListCheckModal title="Companies on Games Without an IGDB Link" onClose={onClose}>
      {result.companies.length === 0 ? (
        <AllClear message="Every studio and publisher on an IGDB-linked game has an IGDB link." />
      ) : (
        <div className="bg-surface-2 border border-border rounded-xl p-4">
          <p className="text-sm font-bold text-text mb-2">
            {counted(result.companies.length, "company", "companies")} without an IGDB link
          </p>
          <div className="max-h-80 overflow-y-auto space-y-2">
            {result.companies.map((company) => (
              <div key={`${company.kind}-${company.system_id}`} className="text-xs text-text-muted min-w-0">
                <div className="flex items-center gap-2 min-w-0">
                  <span className="text-text-faint shrink-0">
                    {company.kind === "studio" ? "Studio" : "Publisher"}
                  </span>
                  <Link
                    to={entityPath(company.kind, {
                      public_id: company.public_id,
                      display_name: company.name,
                    })}
                    target="_blank"
                    rel="noreferrer"
                    className="truncate font-bold hover:text-brand hover:underline"
                  >
                    {company.name}
                  </Link>
                </div>
                <div className="pl-4 flex flex-col">
                  {company.entries.map((entry) => (
                    <GameEntryLink key={entry.system_id} row={entry} />
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </ListCheckModal>
  );
}

// The relation checks. Read only, nothing is changed; each row links to both
// media entries. The server leaves out a row naming a media entry the session
// cannot see; rows are filtered by type here too.
function SequelsNotLinkedModal({ result, onClose }) {
  const auth = useAuth();
  const rows = visibleByType(auth, result.rows, (r) => r.media_type);
  return (
    <ListCheckModal title="Sequels Not Linked" onClose={onClose}>
      {rows.length === 0 ? (
        <AllClear message="Every neighbouring season pair is related." />
      ) : (
        <div className="bg-surface-2 border border-border rounded-xl p-4">
          <p className="text-sm font-bold text-text mb-2">
            {counted(rows.length, "neighbouring season pair", "neighbouring season pairs")}{" "}
            with no relation
          </p>
          <div className="max-h-80 overflow-y-auto space-y-2">
            {rows.map((row) => (
              <div
                key={`${row.earlier.system_id}-${row.later.system_id}`}
                className="text-xs text-text-muted min-w-0"
              >
                <div className="flex items-center justify-between gap-2">
                  <Link
                    to={entityPath("franchise", {
                      public_id: row.franchise.public_id,
                      display_name: row.franchise.name,
                    })}
                    target="_blank"
                    rel="noreferrer"
                    className="truncate font-bold hover:text-brand hover:underline"
                  >
                    {row.franchise.name}
                  </Link>
                  <span className="text-text-faint font-mono shrink-0">
                    {ownerTypeLabel(row.media_type)}
                  </span>
                </div>
                <div className="flex items-center gap-1.5 min-w-0">
                  <GameEntryLink row={row.earlier} />
                  <i className="fas fa-arrow-right text-text-faint shrink-0"></i>
                  <GameEntryLink row={row.later} />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </ListCheckModal>
  );
}

function RelationLine({ relation }) {
  return (
    <div className="flex items-center gap-1.5 min-w-0">
      <GameEntryLink row={relation.from} />
      <span className="text-text-faint shrink-0">is the {relation.label} of</span>
      <GameEntryLink row={relation.to} />
    </div>
  );
}

function RelationPairRulesModal({ result, onClose }) {
  const auth = useAuth();
  const seen = (entry) => canSeeGatedType(auth, entry.media_type);
  const pairs = result.pairs.filter((p) => seen(p.a) && seen(p.b));
  const dlc = result.dlc.filter((r) => seen(r.from) && seen(r.to));
  return (
    <ListCheckModal title="Relations Breaking the Pair Rules" onClose={onClose}>
      {pairs.length === 0 && dlc.length === 0 ? (
        <AllClear message="Every pair holds one relation, and every DLC joins two games." />
      ) : (
        <>
          {pairs.length > 0 && (
            <div className="bg-surface-2 border border-border rounded-xl p-4">
              <p className="text-sm font-bold text-text mb-2">
                {counted(pairs.length, "pair", "pairs")} related more than once
              </p>
              <div className="max-h-80 overflow-y-auto space-y-2">
                {pairs.map((pair) => (
                  <div
                    key={`${pair.a.system_id}-${pair.b.system_id}`}
                    className="text-xs text-text-muted min-w-0 space-y-0.5"
                  >
                    {pair.relations.map((relation) => (
                      <RelationLine key={relation.system_id} relation={relation} />
                    ))}
                  </div>
                ))}
              </div>
            </div>
          )}
          {dlc.length > 0 && (
            <div className="bg-surface-2 border border-border rounded-xl p-4">
              <p className="text-sm font-bold text-text mb-2">
                {counted(dlc.length, "DLC", "DLCs")} with a media entry that is not a game
              </p>
              <div className="max-h-80 overflow-y-auto space-y-1.5 text-xs text-text-muted">
                {dlc.map((relation) => (
                  <RelationLine key={relation.system_id} relation={relation} />
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </ListCheckModal>
  );
}

// The runs whose results are tabbed tables - Find Duplicates, Music To Track,
// Single-Entry Groups - opened in a wide pop-up whose header counts them.
function ReviewModal({ title, summary, onClose, children }) {
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <div className="bg-surface rounded-2xl shadow-xl w-full max-w-4xl max-h-[85vh] flex flex-col overflow-hidden">
        <div className="flex items-center justify-between px-6 py-4 border-b border-border">
          <div>
            <h2 className="text-lg font-black text-text">{title}</h2>
            <p className="text-xs text-text-faint mt-0.5">{summary}</p>
          </div>
          <button
            onClick={onClose}
            aria-label="Close"
            className="text-text-faint hover:text-text-muted transition text-lg"
          >
            <i className="fas fa-times"></i>
          </button>
        </div>
        <div className="flex-1 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}

function DuplicatesModal({ results, onClose }) {
  const auth = useAuth();
  return (
    <ReviewModal
      title="Duplicate Check Results"
      summary={duplicateSummary(countDuplicates(results, auth))}
      onClose={onClose}
    >
      <DuplicatesView results={results} />
    </ReviewModal>
  );
}

function MusicModal({ results, onClose }) {
  return (
    <ReviewModal
      title="Music To Track"
      summary={musicSummary(results.length)}
      onClose={onClose}
    >
      <MusicView results={results} />
    </ReviewModal>
  );
}

function AloneGroupsModal({ results, onReviewed, onClose }) {
  const auth = useAuth();
  return (
    <ReviewModal
      title="Single-Entry Groups"
      summary={aloneSummary(countAloneGroups(results, auth))}
      onClose={onClose}
    >
      <RelationView results={results} onReviewed={onReviewed} />
    </ReviewModal>
  );
}

// Order steps beyond their total: each links to its order, where the step's
// range is edited.
function OrderStepsBeyondTotalModal({ result, onClose }) {
  return (
    <ListCheckModal title="Order Steps Beyond Their Total" onClose={onClose}>
      {result.steps.length === 0 ? (
        <AllClear message="Every order step's range is within its media entry's total." />
      ) : (
        <div className="bg-surface-2 border border-border rounded-xl p-4">
          <p className="text-sm font-bold text-text mb-2">
            {counted(result.steps.length, "order step", "order steps")}
          </p>
          <div className="max-h-80 overflow-y-auto space-y-1.5">
            {result.steps.map((step) => (
              <div
                key={step.step_id}
                className="flex flex-col text-xs text-text-muted min-w-0"
              >
                <Link
                  to={entityPath("order", {
                    public_id: step.order_public_id,
                    list_name: step.order_name,
                  })}
                  target="_blank"
                  rel="noreferrer"
                  className="truncate hover:text-brand hover:underline"
                >
                  {step.order_name} · {step.name}
                </Link>
                <span className="text-text-faint font-mono">
                  {step.unit} {formatProgress(step.ep_start) ?? "—"}–
                  {formatProgress(step.ep_end) ?? "—"} / total{" "}
                  {formatProgress(step.total)}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </ListCheckModal>
  );
}

// Media entries without a known total, grouped by release status. Read
// only; each links to its Modify page, where a total is filled in.
function WithoutKnownTotalModal({ result, onClose }) {
  const groups = [
    { key: "finished", heading: "Finished" },
    { key: "not_finished", heading: "Not finished" },
  ];
  return (
    <ListCheckModal title="Media Entries Without a Known Total" onClose={onClose}>
      {result.count === 0 ? (
        <AllClear message="Every media entry with a progress counter has a known total." />
      ) : (
        groups
          .filter(({ key }) => result[key].length > 0)
          .map(({ key, heading }) => (
            <div key={key} className="bg-surface-2 border border-border rounded-xl p-4">
              <p className="text-sm font-bold text-text mb-2">
                {heading} ({result[key].length})
              </p>
              <div className="max-h-80 overflow-y-auto space-y-1.5">
                {result[key].map((row) => (
                  <div
                    key={row.system_id}
                    className="flex items-center justify-between gap-2 text-xs text-text-muted min-w-0"
                  >
                    <Link
                      to={`/modify?id=${row.system_id}&type=${row.media_type}`}
                      target="_blank"
                      rel="noreferrer"
                      className="truncate hover:text-brand hover:underline"
                    >
                      {row.name}
                    </Link>
                    <span className="text-text-faint font-mono shrink-0">
                      {ownerTypeLabel(row.media_type)} · {row.release_status || "—"}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ))
      )}
    </ListCheckModal>
  );
}


// One Calculate & Fix button: icon over label, a spinner while it loads.
function CalcButton({ icon, label, loading = false, onClick, primary = false }) {
  const tone = primary
    ? "bg-brand-soft hover:bg-brand/10 border-brand/30 hover:border-brand/50 text-brand"
    : "bg-surface-2 hover:bg-brand-soft border-border hover:border-brand/30 text-text-muted hover:text-brand";
  return (
    <button
      onClick={onClick}
      disabled={!!loading}
      className={`flex flex-col items-center gap-2 p-3 border rounded-xl text-xs font-bold transition disabled:opacity-60 ${tone}`}
    >
      <i className={`fas ${icon} text-lg`}></i>
      {loading ? <i className="fas fa-circle-notch fa-spin"></i> : label}
    </button>
  );
}

function CalcGroup({ label, children }) {
  return (
    <section aria-label={label}>
      <h3 className="text-xs font-black text-text-faint mb-2">
        {label}
      </h3>
      <div className="grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-4 gap-3">
        {children}
      </div>
    </section>
  );
}

// The two game price lists, counted apart and opened in one pop-up.
const GAME_PRICE_LOGICS = ["free_games_with_list_price", "bought_copies_without_list_price"];

// The checks group, in D2's order: each a read-only GET opened in its pop-up.
// `logic` is the check's name in Calculate & Review's counts.
const CHECKS = [
  {
    key: "nofranchise",
    logic: "without_franchise",
    icon: "fa-unlink",
    label: "Media Entries and Series Without a Franchise",
    url: () => endpoints.dataControl.checkWithoutFranchise(),
  },
  {
    key: "untyped",
    logic: "franchises_without_type",
    icon: "fa-tag",
    label: "Franchises Without a Type",
    url: () => endpoints.dataControl.checkFranchisesWithoutType(),
  },
  {
    key: "emptygroups",
    logic: "empty_groups",
    icon: "fa-box-open",
    label: "Empty Franchises and Series",
    url: () => endpoints.dataControl.checkEmptyGroups(),
  },
  {
    key: "progressabove",
    logic: "progress_above_total",
    icon: "fa-arrow-up-right-dots",
    label: "Progress Above Total",
    url: () => endpoints.dataControl.checkProgressAboveTotal(),
  },
  {
    key: "booktotals",
    logic: "book_totals",
    icon: "fa-book",
    label: "Book Totals and Unit Rows",
    url: () => endpoints.dataControl.checkBookTotals(),
  },
  {
    key: "offlist",
    logic: "values_not_on_list",
    icon: "fa-list-ul",
    label: "Values Not on Their List",
    url: () => endpoints.dataControl.checkValuesNotOnList(),
  },
  {
    key: "unlinkedcompanies",
    logic: "companies_without_igdb_link",
    icon: "fa-industry",
    label: "Companies on Games Without an IGDB Link",
    url: () => endpoints.dataControl.checkCompaniesWithoutIgdbLink(),
  },
  {
    key: "pairrules",
    logic: "relation_pair_rules",
    icon: "fa-diagram-project",
    label: "Relations Breaking the Pair Rules",
    url: () => endpoints.dataControl.checkRelationPairRules(),
  },
  {
    key: "ordersteps",
    logic: "order_steps_beyond_total",
    icon: "fa-list-ol",
    label: "Order Steps Beyond Their Total",
    url: () => endpoints.dataControl.checkOrderStepsBeyondTotal(),
  },
  {
    key: "sequelsunlinked",
    logic: "sequels_not_linked",
    icon: "fa-link-slash",
    label: "Sequels Not Linked",
    url: () => endpoints.dataControl.checkSequelsNotLinked(),
  },
];

// The Announcement & Notes card: the board the dashboard shows, and the one
// announcement editor (components/dashboard/AnnouncementEditor), which the
// admin's own dashboard uses too. Both read the ["announcements"] query, so a
// write here refreshes every page showing them.
function AnnouncementsCard() {
  const query = useApiQuery(ANNOUNCEMENTS_QUERY_KEY, endpoints.announcements.list());
  const announcements = query.data || [];
  return (
    <div className="bg-surface rounded-2xl border border-border shadow-sm p-6">
      <h2 className="text-lg font-black text-text mb-4 flex items-center border-b border-border pb-2">
        Announcement &amp; Notes
      </h2>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
        <AnnouncementBoard announcements={announcements} />
        <AnnouncementEditor announcements={announcements} />
      </div>
    </div>
  );
}

export default function Admin() {
  const { showToast } = useToast();
  const auth = useAuth();
  const canManageAnnouncements = auth.has("manage.announcements");
  const canSeeHComic = canSeeGatedType(auth, "h-comic");
  const canSeeHGame = canSeeGatedType(auth, "h-game");
  const canSeeHentai = canSeeGatedType(auth, "hentai");

  // Season config
  // The stored value, null when none is stored; undefined while loading.
  const [currentSeason, setCurrentSeason] = useState(undefined);
  const [seasonModalOpen, setSeasonModalOpen] = useState(false);
  const [settingSeason, setSettingSeason] = useState(false);

  // Data
  const [logs, setLogs] = useState([]);
  const [logTotal, setLogTotal] = useState(0);
  const [logPage, setLogPage] = useState(1);
  // The page loadLogs reloads when a run ends; a ref, so loadLogs keeps one
  // identity and the runs that call it need not depend on the page.
  const logPageRef = useRef(1);

  // Streaming state (global: only one stream at a time)
  const abortRef = useRef(null);
  // Leaving the page must stop the SSE reader; otherwise it keeps calling
  // setStatus/showToast on an unmounted component.
  useEffect(() => () => abortRef.current?.abort(), []);
  const [streamRunning, setStreamRunning] = useState(null); // 'fill' | 'replace' | null
  const [fillStatus, setFillStatus] = useState("");
  const [replaceStatus, setReplaceStatus] = useState("");

  // Pull state. The areas come from the server, which offers a gated type's
  // area only to a session that may see the type.
  const pullAreas = useApiQuery(["pull-areas"], endpoints.dataControl.pullAreas()).data ?? [];
  const [pullArea, setPullArea] = useState("anime");
  const [pullLoading, setPullLoading] = useState(false);
  const [pullProgress, setPullProgress] = useState(null);
  const [pushLoading, setPushLoading] = useState(false);
  const [pushProgress, setPushProgress] = useState(null);

  // Calculate & Fix state
  const [calcLoading, setCalcLoading] = useState({});
  const [duplicateResults, setDuplicateResults] = useState(null);
  const [duplicateOpen, setDuplicateOpen] = useState(false);
  const [coverCheckResult, setCoverCheckResult] = useState(null);
  const [coverCheckOpen, setCoverCheckOpen] = useState(false);
  const [coverDownloading, setCoverDownloading] = useState(false);
  const [coverSetting, setCoverSetting] = useState(false);
  const [coverDeleting, setCoverDeleting] = useState(false);
  const [uncastResult, setUncastResult] = useState(null);
  const [uncastRemoving, setUncastRemoving] = useState(false);
  const [gamePriceResult, setGamePriceResult] = useState(null);
  const [freeListPriceZeroing, setFreeListPriceZeroing] = useState(false);
  const [notNeededResult, setNotNeededResult] = useState(null);
  const [musicResult, setMusicResult] = useState(null);
  const [aloneResult, setAloneResult] = useState(null);
  const [orderStepsResult, setOrderStepsResult] = useState(null);
  const [unknownTotalResult, setUnknownTotalResult] = useState(null);
  const [cleanOpen, setCleanOpen] = useState(false);
  const [noFranchiseResult, setNoFranchiseResult] = useState(null);
  const [untypedResult, setUntypedResult] = useState(null);
  const [emptyGroupsResult, setEmptyGroupsResult] = useState(null);
  const [offListResult, setOffListResult] = useState(null);
  const [progressAboveResult, setProgressAboveResult] = useState(null);
  const [bookTotalsResult, setBookTotalsResult] = useState(null);
  const [unlinkedCompaniesResult, setUnlinkedCompaniesResult] = useState(null);
  const [sequelsUnlinkedResult, setSequelsUnlinkedResult] = useState(null);
  const [pairRulesResult, setPairRulesResult] = useState(null);
  const [orphanSeasonalResult, setOrphanSeasonalResult] = useState(null);
  const [orphanSeasonalRemoving, setOrphanSeasonalRemoving] = useState(false);
  const [completenessOpen, setCompletenessOpen] = useState(false);
  const [malNamesResult, setMalNamesResult] = useState(null);
  // Calculate & Review: the summary's counts, the logic opened from it (the
  // summary hides while its pop-up is up) and the logics being counted again.
  const [review, setReview] = useState(null);
  const [reviewing, setReviewing] = useState(null);
  const [recounting, setRecounting] = useState([]);
  const sawReviewOpen = useRef(false);

  const loadSeason = useCallback(async () => {
    try {
      const res = await fetch("/api/system/config/current_season", {
        credentials: "include",
      });
      if (res.ok) {
        const data = await res.json();
        // The pipelines route answers "Not Set" when nothing is stored.
        setCurrentSeason(
          data.current_season && data.current_season !== "Not Set"
            ? data.current_season
            : null,
        );
      }
    } catch {
      setCurrentSeason(null);
    }
  }, []);

  // One page of the log from the server, the page shown unless one is
  // named; the X-Total-Count header counts every run.
  const loadLogs = useCallback(async (page = logPageRef.current) => {
    try {
      const offset = (page - 1) * LOG_PAGE_SIZE;
      const res = await fetch(
        `/api/system/logs?limit=${LOG_PAGE_SIZE}&offset=${offset}`,
        { credentials: "include" },
      );
      if (!res.ok) return;
      setLogs(await res.json());
      setLogTotal(Number(res.headers.get("X-Total-Count")) || 0);
      logPageRef.current = page;
      setLogPage(page);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    loadSeason();
    loadLogs();
  }, [loadSeason, loadLogs]);

  // Saves "<CODE> <YEAR>": Next's following season, or Set manually's pick.
  async function handleSetSeason(val) {
    setSettingSeason(true);
    try {
      const res = await fetch("/api/system/config/current_season", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_season: val }),
        credentials: "include",
      });
      if (!res.ok) throw new Error("Failed to update season");
      setCurrentSeason(val);
      setSeasonModalOpen(false);
      showToast("success", `Current season set to ${val}.`);
    } catch (e) {
      showToast("error", e.message);
    } finally {
      setSettingSeason(false);
    }
  }

  async function startStream(url, box) {
    if (streamRunning) {
      showToast(
        "warning",
        "A pipeline is already running. Please stop it first.",
      );
      return;
    }
    setStreamRunning(box);
    const setStatus = box === "fill" ? setFillStatus : setReplaceStatus;
    setStatus("Initiating connection...");
    abortRef.current = new AbortController();
    // Fill All / Replace All stream each type's events and then their own
    // last one: each type's end sets the status line and reloads the log,
    // and only the run's last event is toasted, once the stream ends.
    const allRun = url.endsWith("/all");
    let last = null;
    // A Fill or Replace of one type ends with Calculate All, on the server:
    // the page says "Calculating..." until it ends. Force Stop or leaving the
    // page then drops only the events; the Calculate runs on.
    let finished = "";
    let calculating = false;

    try {
      await postEventStream(
        url,
        (data) => {
          if (data.status !== "processing") last = data;
          if (data.status === "processing")
            setStatus(
              `[${data.processed}/${data.total}] Processing: ${data.current_entry}`,
            );
          else if (data.status === "success") {
            finished = `${data.message} (${data.processed}/${data.total})`;
            setStatus(finished);
            if (!allRun) showToast("success", "Pipeline streaming completed.");
            loadLogs();
          } else if (data.status === "calculating") {
            calculating = true;
            setStatus(`${finished} Calculating...`.trim());
          } else if (data.status === "calculated") {
            calculating = false;
            setStatus(finished);
            loadLogs();
          } else if (data.status === "calculate_error") {
            calculating = false;
            setStatus(`Error: Calculate All: ${data.message}`);
            showToast("error", `Calculate All failed: ${data.message}`);
            loadLogs();
          } else if (data.status === "error") {
            setStatus(`Error: ${data.message}`);
            if (!allRun) showToast("error", `Error: ${data.message}`);
            loadLogs();
          }
        },
        { signal: abortRef.current.signal },
      );
      // The run's one toast: its last event, the Backup's failure included.
      if (allRun && last?.status === "success") showToast("success", last.message);
      else if (allRun && last?.status === "error")
        showToast("error", `Error: ${last.message}`);
    } catch (e) {
      if (e.status === 409) {
        // Refused: another Fill, Replace or Calculate, a Pull or a Backup
        // is running. Nothing started.
        setStatus("");
        showToast("warning", e.message);
      } else if (e.name === "AbortError")
        setStatus(
          calculating
            ? "Calculate All keeps running on the server; its result will appear in the Data Control log."
            : "Pipeline stopped forcefully.",
        );
      else {
        setStatus(`Stream Error: ${e.message}`);
        showToast("error", `Stream Error: ${e.message}`);
      }
    } finally {
      setStreamRunning(null);
      abortRef.current = null;
    }
  }

  function stopStream() {
    abortRef.current?.abort();
  }

  // Pull All, or the one area named - streamed like Backup, counting tabs.
  async function handlePull(area) {
    setPullLoading(true);
    try {
      const result = await runPull({
        area,
        onProgress: ({ processed, total }) => setPullProgress(`${processed}/${total}`),
      });
      showToast(...pullToast(result));
      loadLogs();
    } finally {
      setPullLoading(false);
      setPullProgress(null);
    }
  }

  async function handleBackup() {
    setPushLoading(true);
    try {
      const result = await runBackup({
        onProgress: ({ processed, total }) => setPushProgress(`${processed}/${total}`),
      });
      showToast(...backupToast(result));
      loadLogs();
    } finally {
      setPushLoading(false);
      setPushProgress(null);
    }
  }

  async function runCheckCoverImage() {
    setCalcLoading((prev) => ({ ...prev, checkcoverimage: true }));
    try {
      const res = await fetch("/api/data-control/calculate/check-cover-image", {
        credentials: "include",
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Check failed.");
      setCoverCheckResult(data);
      setCoverCheckOpen(true);
      return true;
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
      return false;
    } finally {
      setCalcLoading((prev) => ({ ...prev, checkcoverimage: false }));
    }
  }

  async function handleDownloadMissingCovers(systemIds) {
    setCoverDownloading(true);
    try {
      const res = await fetch(
        "/api/data-control/calculate/download-missing-covers",
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({ system_ids: systemIds }),
        },
      );
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Download failed.");
      showToast("success", data.message || "Download complete.");
      setCoverCheckOpen(false);
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
    } finally {
      setCoverDownloading(false);
    }
  }

  async function handleDeleteOrphanedCovers() {
    const n = coverCheckResult?.orphaned_count ?? 0;
    if (!confirm(`Delete ${n} orphaned file${n !== 1 ? "s" : ""}? No record owns them.`))
      return;
    setCoverDeleting(true);
    try {
      const res = await fetch(
        "/api/data-control/calculate/delete-orphaned-covers",
        {
          method: "DELETE",
          credentials: "include",
        },
      );
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Delete failed.");
      showToast(
        "success",
        `Deleted ${data.deleted_count} orphaned image${data.deleted_count !== 1 ? "s" : ""}.`,
      );
      setCoverCheckOpen(false);
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
    } finally {
      setCoverDeleting(false);
    }
  }

  async function handleSetCoverImageFields() {
    setCoverSetting(true);
    try {
      const res = await fetch(
        "/api/data-control/calculate/set-cover-image-fields",
        {
          method: "POST",
          credentials: "include",
        },
      );
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Set failed.");
      showToast(
        "success",
        `Set ${data.updated_count} cover image field${data.updated_count !== 1 ? "s" : ""}.`,
      );
      setCoverCheckOpen(false);
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
    } finally {
      setCoverSetting(false);
    }
  }

  async function runCheckUncastCharacters() {
    setCalcLoading((prev) => ({ ...prev, uncastcharacters: true }));
    try {
      const res = await fetch(endpoints.dataControl.checkUncastCharacters(), {
        credentials: "include",
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Check failed.");
      setUncastResult(data);
      return true;
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
      return false;
    } finally {
      setCalcLoading((prev) => ({ ...prev, uncastcharacters: false }));
    }
  }

  async function handleRemoveUncastCharacters(systemIds) {
    setUncastRemoving(true);
    try {
      const res = await fetch(endpoints.dataControl.removeUncastCharacters(), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ system_ids: systemIds }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Remove failed.");
      showToast("success", data.message);
      setUncastResult(null);
      loadLogs();
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
    } finally {
      setUncastRemoving(false);
    }
  }

  // A read-only check that opens its result in a modal; true once it has.
  async function runCheck(key, url, setResult) {
    setCalcLoading((prev) => ({ ...prev, [key]: true }));
    try {
      const res = await fetch(url, { credentials: "include" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Check failed.");
      setResult(data);
      return true;
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
      return false;
    } finally {
      setCalcLoading((prev) => ({ ...prev, [key]: false }));
    }
  }

  // Game price checks: both lists in one pop-up.
  async function runGamePriceChecks() {
    setCalcLoading((prev) => ({ ...prev, gameprices: true }));
    try {
      const [free, bought] = await Promise.all(
        [
          endpoints.dataControl.checkFreeGamesWithListPrice(),
          endpoints.dataControl.checkBoughtCopiesWithoutListPrice(),
        ].map(async (url) => {
          const res = await fetch(url, { credentials: "include" });
          const data = await res.json();
          if (!res.ok) throw new Error(data.detail || "Check failed.");
          return data;
        }),
      );
      setGamePriceResult({ free, bought });
      return true;
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
      return false;
    } finally {
      setCalcLoading((prev) => ({ ...prev, gameprices: false }));
    }
  }

  function dropAloneGroup(kind, systemId) {
    setAloneResult((prev) => ({
      ...prev,
      [kind]: prev[kind].filter((g) => g.system_id !== systemId),
    }));
  }

  async function handleZeroFreeGamesListPrice(systemIds) {
    setFreeListPriceZeroing(true);
    try {
      const res = await fetch(endpoints.dataControl.zeroFreeGamesListPrice(), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ system_ids: systemIds }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Update failed.");
      showToast("success", data.message);
      setGamePriceResult(null);
      loadLogs();
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
    } finally {
      setFreeListPriceZeroing(false);
    }
  }

  async function handleRemoveOrphanSeasonalRows(rows) {
    setOrphanSeasonalRemoving(true);
    try {
      const res = await fetch(endpoints.dataControl.removeOrphanSeasonalRows(), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        credentials: "include",
        body: JSON.stringify({ rows }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Remove failed.");
      showToast("success", data.message);
      setOrphanSeasonalResult(null);
      loadLogs();
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
    } finally {
      setOrphanSeasonalRemoving(false);
    }
  }

  async function runFindDuplicates() {
    setCalcLoading((prev) => ({ ...prev, duplicates: true }));
    try {
      const res = await fetch("/api/data-control/check/duplicates", {
        credentials: "include",
      });
      const data = await res.json();
      if (!res.ok)
        throw new Error(data.detail || "Failed to check duplicates.");
      setDuplicateResults(data);
      setDuplicateOpen(true);
      return true;
    } catch (e) {
      showToast("error", `Error: ${e.message}`);
      return false;
    } finally {
      setCalcLoading((prev) => ({ ...prev, duplicates: false }));
    }
  }

  // Calculate All. A failed step is named with its error, as its log row
  // reads ("<step>: <error>").
  async function runCalculateAll() {
    setCalcLoading((prev) => ({ ...prev, calculateall: true }));
    try {
      const data = await fetchJson(endpoints.dataControl.calculateAll(), { method: "POST" });
      showToast("success", data.message || "Calculation complete.");
      loadLogs();
    } catch (e) {
      if (e.status === 409) showToast("warning", e.message);
      else {
        showToast("error", `Calculate All failed: ${e.message}`);
        loadLogs();
      }
    } finally {
      setCalcLoading((prev) => ({ ...prev, calculateall: false }));
    }
  }

  // Calculate & Review: Calculate All's work steps, then the Review summary
  // with every logic's count.
  async function runCalculateAndReview() {
    setCalcLoading((prev) => ({ ...prev, calculatereview: true }));
    try {
      const data = await fetchJson(endpoints.dataControl.calculateReview(), {
        method: "POST",
      });
      setReview({ counts: data.counts });
      loadLogs();
    } catch (e) {
      if (e.status === 409) showToast("warning", e.message);
      else {
        showToast("error", `Calculate & Review failed: ${e.message}`);
        loadLogs();
      }
    } finally {
      setCalcLoading((prev) => ({ ...prev, calculatereview: false }));
    }
  }

  // Counts `logics` again, once a pop-up opened from the summary closes.
  const recount = useCallback(
    async (logics) => {
      setRecounting((prev) => [...prev, ...logics]);
      try {
        const counts = await fetchJson(endpoints.dataControl.reviewCounts(logics));
        setReview((prev) => prev && { counts: { ...prev.counts, ...counts } });
      } catch (e) {
        showToast("error", `Error: ${e.message}`);
      } finally {
        setRecounting((prev) => prev.filter((logic) => !logics.includes(logic)));
      }
    },
    [showToast],
  );

  // Each check's result setter, keyed as CHECKS keys it.
  const checkSetters = {
    nofranchise: setNoFranchiseResult,
    untyped: setUntypedResult,
    emptygroups: setEmptyGroupsResult,
    progressabove: setProgressAboveResult,
    booktotals: setBookTotalsResult,
    offlist: setOffListResult,
    unlinkedcompanies: setUnlinkedCompaniesResult,
    pairrules: setPairRulesResult,
    ordersteps: setOrderStepsResult,
    sequelsunlinked: setSequelsUnlinkedResult,
  };

  // Each Calculate & Review logic: how its pop-up opens (true once it has)
  // and whether it is up. The two game price lists share one pop-up.
  const openCheck = (check) => () =>
    runCheck(check.key, check.url(), checkSetters[check.key]);
  const reviewLogics = {
    data_completeness: [() => (setCompletenessOpen(true), true), completenessOpen],
    music_to_track: [
      () => runCheck("music", endpoints.dataControl.checkMusic(), setMusicResult),
      !!musicResult,
    ],
    uncast_characters: [runCheckUncastCharacters, !!uncastResult],
    orphan_seasonal_rows: [
      () =>
        runCheck(
          "orphanseasonal",
          endpoints.dataControl.checkOrphanSeasonalRows(),
          setOrphanSeasonalResult,
        ),
      !!orphanSeasonalResult,
    ],
    covers: [runCheckCoverImage, coverCheckOpen && !!coverCheckResult],
    alone_groups: [
      () => runCheck("alone", endpoints.dataControl.checkAloneGroups(), setAloneResult),
      !!aloneResult,
    ],
    without_known_total: [
      () =>
        runCheck(
          "unknowntotal",
          endpoints.dataControl.checkWithoutKnownTotal(),
          setUnknownTotalResult,
        ),
      !!unknownTotalResult,
    ],
    mal_names_not_matched: [
      () =>
        runCheck(
          "malnames",
          endpoints.dataControl.checkMalNamesNotMatched(),
          setMalNamesResult,
        ),
      !!malNamesResult,
    ],
    free_games_with_list_price: [runGamePriceChecks, !!gamePriceResult],
    bought_copies_without_list_price: [runGamePriceChecks, !!gamePriceResult],
    not_needed_note_sections: [
      () =>
        runCheck(
          "notneeded",
          endpoints.dataControl.checkNotNeededNoteSections(),
          setNotNeededResult,
        ),
      !!notNeededResult,
    ],
    duplicates: [runFindDuplicates, duplicateOpen && !!duplicateResults],
    clean_orphans: [() => (setCleanOpen(true), true), cleanOpen],
    without_franchise: [openCheck(CHECKS[0]), !!noFranchiseResult],
    franchises_without_type: [openCheck(CHECKS[1]), !!untypedResult],
    empty_groups: [openCheck(CHECKS[2]), !!emptyGroupsResult],
    progress_above_total: [openCheck(CHECKS[3]), !!progressAboveResult],
    book_totals: [openCheck(CHECKS[4]), !!bookTotalsResult],
    values_not_on_list: [openCheck(CHECKS[5]), !!offListResult],
    companies_without_igdb_link: [openCheck(CHECKS[6]), !!unlinkedCompaniesResult],
    relation_pair_rules: [openCheck(CHECKS[7]), !!pairRulesResult],
    order_steps_beyond_total: [openCheck(CHECKS[8]), !!orderStepsResult],
    sequels_not_linked: [openCheck(CHECKS[9]), !!sequelsUnlinkedResult],
  };

  async function openFromReview(logic) {
    sawReviewOpen.current = false;
    setReviewing(logic);
    const opened = await reviewLogics[logic][0]();
    if (!opened) setReviewing(null);
  }

  // The pop-up opened from the summary has closed: back to the summary, and
  // what it may have acted on is counted again.
  const reviewingOpen = reviewing ? reviewLogics[reviewing][1] : false;
  useEffect(() => {
    if (!reviewing) return;
    if (reviewingOpen) {
      sawReviewOpen.current = true;
      return;
    }
    if (!sawReviewOpen.current) return;
    sawReviewOpen.current = false;
    setReviewing(null);
    recount(GAME_PRICE_LOGICS.includes(reviewing) ? GAME_PRICE_LOGICS : [reviewing]);
  }, [reviewing, reviewingOpen, recount]);

  return (
    <div className="max-w-[90rem] mx-auto px-4 sm:px-6 lg:px-8 py-8 w-full space-y-8">
      {review && !reviewing && (
        <ReviewSummaryModal
          counts={review.counts}
          recounting={recounting}
          onOpen={openFromReview}
          onClose={() => setReview(null)}
        />
      )}
      {malNamesResult && (
        <MalNamesNotMatchedModal
          result={malNamesResult}
          onClose={() => setMalNamesResult(null)}
        />
      )}
      {uncastResult && (
        <UncastCharactersModal
          result={uncastResult}
          onRemove={handleRemoveUncastCharacters}
          onClose={() => setUncastResult(null)}
          removing={uncastRemoving}
        />
      )}
      {gamePriceResult && (
        <GamePriceChecksModal
          free={gamePriceResult.free}
          bought={gamePriceResult.bought}
          onZero={handleZeroFreeGamesListPrice}
          onClose={() => setGamePriceResult(null)}
          zeroing={freeListPriceZeroing}
        />
      )}
      {notNeededResult && (
        <NotNeededNoteSectionsModal
          result={notNeededResult}
          onCleared={loadLogs}
          onClose={() => setNotNeededResult(null)}
        />
      )}
      {completenessOpen && (
        <ListCheckModal
          title="Data Completeness"
          onClose={() => setCompletenessOpen(false)}
          wide
        >
          <DataCompletenessList onError={(message) => showToast("error", message)} />
        </ListCheckModal>
      )}
      {musicResult && (
        <MusicModal results={musicResult} onClose={() => setMusicResult(null)} />
      )}
      {aloneResult && (
        <AloneGroupsModal
          results={aloneResult}
          onReviewed={dropAloneGroup}
          onClose={() => setAloneResult(null)}
        />
      )}
      {orderStepsResult && (
        <OrderStepsBeyondTotalModal
          result={orderStepsResult}
          onClose={() => setOrderStepsResult(null)}
        />
      )}
      {unknownTotalResult && (
        <WithoutKnownTotalModal
          result={unknownTotalResult}
          onClose={() => setUnknownTotalResult(null)}
        />
      )}
      {cleanOpen && (
        <CleanOrphansModal
          onClose={() => setCleanOpen(false)}
          onApplied={() => loadLogs()}
        />
      )}
      {noFranchiseResult && (
        <WithoutFranchiseModal
          result={noFranchiseResult}
          onClose={() => setNoFranchiseResult(null)}
        />
      )}
      {untypedResult && (
        <FranchisesWithoutTypeModal
          result={untypedResult}
          onClose={() => setUntypedResult(null)}
        />
      )}
      {emptyGroupsResult && (
        <EmptyGroupsModal
          result={emptyGroupsResult}
          onClose={() => setEmptyGroupsResult(null)}
        />
      )}
      {offListResult && (
        <ValuesNotOnListModal
          result={offListResult}
          onClose={() => setOffListResult(null)}
        />
      )}
      {progressAboveResult && (
        <ProgressAboveTotalModal
          result={progressAboveResult}
          onClose={() => setProgressAboveResult(null)}
        />
      )}
      {unlinkedCompaniesResult && (
        <CompaniesWithoutIgdbModal
          result={unlinkedCompaniesResult}
          onClose={() => setUnlinkedCompaniesResult(null)}
        />
      )}
      {bookTotalsResult && (
        <BookTotalsModal
          result={bookTotalsResult}
          onClose={() => setBookTotalsResult(null)}
        />
      )}
      {sequelsUnlinkedResult && (
        <SequelsNotLinkedModal
          result={sequelsUnlinkedResult}
          onClose={() => setSequelsUnlinkedResult(null)}
        />
      )}
      {pairRulesResult && (
        <RelationPairRulesModal
          result={pairRulesResult}
          onClose={() => setPairRulesResult(null)}
        />
      )}
      {orphanSeasonalResult && (
        <OrphanSeasonalRowsModal
          result={orphanSeasonalResult}
          onRemove={handleRemoveOrphanSeasonalRows}
          onClose={() => setOrphanSeasonalResult(null)}
          removing={orphanSeasonalRemoving}
        />
      )}
      {coverCheckOpen && coverCheckResult && (
        <CoverImageModal
          result={coverCheckResult}
          onDownload={handleDownloadMissingCovers}
          onSetFields={handleSetCoverImageFields}
          onDeleteOrphaned={handleDeleteOrphanedCovers}
          onClose={() => setCoverCheckOpen(false)}
          downloading={coverDownloading}
          setting={coverSetting}
          deleting={coverDeleting}
        />
      )}
      {duplicateOpen && duplicateResults && (
        <DuplicatesModal
          results={duplicateResults}
          onClose={() => setDuplicateOpen(false)}
        />
      )}
      {/* 1. Header. The link is the System page reached from here, Data
          History, which the nav leaves to this page. The Entry and Note
          pages have nav groups of their own. */}
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 border-b border-border pb-6">
        <h1 className="text-3xl font-black text-text tracking-tight">
          Control Center
        </h1>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/data-history"
            className="bg-surface border border-border-strong text-text-muted px-5 py-2.5 rounded-lg text-sm font-bold hover:text-brand hover:border-brand transition shadow-sm flex items-center"
          >
            Data History
          </Link>
        </div>
      </div>

      {/* Registrations waiting for approval: drawn only for admin.authz,
          which the panel checks itself. */}
      <PendingRegistrations />

      {/* 2. Top Grid: Season Config & Data Control */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {/* Current Season Block */}
        <div className="bg-surface rounded-2xl border border-border shadow-sm p-6 flex flex-col">
          <h2 className="text-lg font-black text-text mb-4 flex items-center border-b border-border pb-2">
            Current
            Season
          </h2>
          <div className="text-center mb-6">
            <div className="text-3xl font-black text-brand tracking-tight">
              {currentSeason === undefined
                ? "Loading..."
                : currentSeason ?? "Not Set"}
            </div>
          </div>
          <div className="space-y-3 mt-auto">
            <button
              onClick={() =>
                handleSetSeason(formatSeasonValue(followingSeason(currentSeason)))
              }
              disabled={settingSeason || currentSeason === undefined}
              className="w-full bg-brand hover:bg-brand-hover text-on-brand rounded-lg py-2.5 text-sm font-bold transition shadow-sm disabled:opacity-60"
            >
              {settingSeason
                ? "Processing..."
                : `Next (${formatSeasonValue(followingSeason(currentSeason))})`}
            </button>
            <button
              onClick={() => setSeasonModalOpen(true)}
              disabled={settingSeason || currentSeason === undefined}
              className="w-full bg-surface-2 border border-border-strong text-text-muted hover:text-brand hover:border-brand rounded-lg py-2.5 text-sm font-bold transition disabled:opacity-60"
            >
              Set manually
            </button>
          </div>
          {seasonModalOpen && (
            <SetSeasonModal
              current={currentSeason}
              onSet={handleSetSeason}
              onClose={() => setSeasonModalOpen(false)}
              setting={settingSeason}
            />
          )}
        </div>

        {/* Data Control Action Buttons */}
        <div className="bg-surface rounded-2xl border border-border shadow-sm p-6 xl:col-span-2 flex flex-col">
          <h2 className="text-lg font-black text-text mb-4 flex items-center border-b border-border pb-2">
            Data Control
            Actions
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 flex-1">
            {/* Fill */}
            <StreamBox
              color="bg-surface"
              borderColor="border border-border"
              titleColor="text-text"
              statusColor="text-text-muted"
              title="Fill"
              icon="fa-magic"
              allLabel="Fill All"
              allUrl="/api/data-control/fill/all"
              specificOptions={[
                { label: "Anime", url: "/api/data-control/fill/anime" },
                {
                  label: "Anime Movie",
                  url: "/api/data-control/fill/anime-movie",
                },
                { label: "Movie", url: "/api/data-control/fill/movie" },
                { label: "TV Show", url: "/api/data-control/fill/tv-show" },
                { label: "Cartoon", url: "/api/data-control/fill/cartoon" },
                { label: "Manga", url: "/api/data-control/fill/manga" },
                { label: "Book", url: "/api/data-control/fill/book" },
                // Deliberately absent from Fill All: Comic Vine allows only
                // ~200 requests/hour, so a bulk comic fill is triggered on
                // purpose rather than riding along with every full run.
                { label: "Comic", url: "/api/data-control/fill/comic" },
                // Unlike Comic, Game rides along in Fill All too - IGDB has no
                // hourly quota to protect. The button is for filling one type
                // after linking an igdb_id, without a full run.
                { label: "Game", url: "/api/data-control/fill/game" },
                // Tenrai's manga record over the h-comic table, fill-only, in
                // Fill All; the run ends in the region clears and the label.
                // Gated like every other h-comic surface.
                ...(canSeeHComic
                  ? [{ label: "H-Comic", url: "/api/data-control/fill/h-comic" }]
                  : []),
                // Game's IGDB and Steam fill over the h-game table, in Fill
                // All like Game. Gated like every other h-game surface.
                ...(canSeeHGame
                  ? [{ label: "H-Game", url: "/api/data-control/fill/h-game" }]
                  : []),
                // Tenrai's airing status, release date, episode count and
                // cover over the hentai table, fill-only, in Fill All. Gated
                // like every other hentai surface.
                ...(canSeeHentai
                  ? [{ label: "Hentai", url: "/api/data-control/fill/hentai" }]
                  : []),
                // A non-media type: a studio fills its logo and
                // founding facts from MAL's producer record, then what is
                // still blank from IGDB's company record. Replace has no
                // Studio row to match - see PipelineSpec.fill_only.
                { label: "Studio", url: "/api/data-control/fill/studio" },
                // A publisher fills from IGDB's company record. Fill only.
                { label: "Publisher", url: "/api/data-control/fill/publisher" },
                // Every person with a MAL link fills from MAL's people
                // record, whatever their role; then every person with an
                // IMDb link fills what is still blank from TMDB's person
                // record. Fill All runs both, MAL first.
                { label: "Person (MAL)", url: "/api/data-control/fill/person-mal" },
                { label: "Person (TMDB)", url: "/api/data-control/fill/person-tmdb" },
                // A character with a MAL link fills its names and portrait
                // from MAL's character record, in Fill All too. Identities
                // have no MAL record, so only the character row is filled.
                { label: "Character", url: "/api/data-control/fill/character" },
              ]}
              streamRunning={streamRunning === "fill"}
              onStart={(url) => startStream(url, "fill")}
              onStop={stopStream}
              status={fillStatus}
            />

            {/* Replace */}
            <StreamBox
              color="bg-surface"
              borderColor="border border-border"
              titleColor="text-text"
              statusColor="text-text-muted"
              title="Replace"
              icon="fa-bolt"
              allLabel="Replace All"
              allUrl="/api/data-control/replace/all"
              specificOptions={[
                { label: "Anime", url: "/api/data-control/replace/anime" },
                {
                  label: "Anime Movie",
                  url: "/api/data-control/replace/anime-movie",
                },
                { label: "Movie", url: "/api/data-control/replace/movie" },
                { label: "TV Show", url: "/api/data-control/replace/tv-show" },
                { label: "Cartoon", url: "/api/data-control/replace/cartoon" },
                { label: "Manga", url: "/api/data-control/replace/manga" },
                { label: "Book", url: "/api/data-control/replace/book" },
                // Replace for games runs IGDB (fill-only - nothing in it
                // drifts) and then Steam: the Metacritic score and this
                // collection's own playtime and achievements.
                { label: "Game", url: "/api/data-control/replace/game" },
                // Manga's Tenrai fields, still fill-only.
                ...(canSeeHComic
                  ? [{ label: "H-Comic", url: "/api/data-control/replace/h-comic" }]
                  : []),
                // Game's Replace (IGDB, then Steam), limited to what h_game has.
                ...(canSeeHGame
                  ? [{ label: "H-Game", url: "/api/data-control/replace/h-game" }]
                  : []),
                // The same fields, still fill-only: Replace completes
                // what is blank and overwrites nothing.
                ...(canSeeHentai
                  ? [{ label: "Hentai", url: "/api/data-control/replace/hentai" }]
                  : []),
              ]}
              streamRunning={streamRunning === "replace"}
              onStart={(url) => startStream(url, "replace")}
              onStop={stopStream}
              status={replaceStatus}
            />

            {/* Pull */}
            <SyncBox
              color="bg-surface"
              borderColor="border border-border"
              titleColor="text-text"
              statusColor="text-text-muted"
              title="Pull"
              icon="fa-cloud-download-alt"
            >
              <button
                onClick={() => handlePull()}
                disabled={pullLoading}
                className="w-full bg-surface hover:border-text border border-border-strong text-text py-2 rounded-lg text-xs font-bold shadow-sm transition disabled:opacity-60"
              >
                {pullLoading ? (
                  <>
                    <i className="fas fa-circle-notch fa-spin"></i>
                    {pullProgress && <span className="ml-2">{pullProgress}</span>}
                  </>
                ) : (
                  "Pull All"
                )}
              </button>
              <div className="flex gap-2">
                <select
                  value={pullArea}
                  onChange={(e) => setPullArea(e.target.value)}
                  className="w-full bg-surface border border-border-strong text-text rounded-lg text-[10px] font-bold px-1 py-2"
                >
                  {pullAreas.map((area) => (
                    <option key={area.key} value={area.key}>
                      {area.label}
                    </option>
                  ))}
                </select>
                <button
                  onClick={() => handlePull(pullArea)}
                  disabled={pullLoading}
                  className="bg-surface hover:border-text border border-border-strong text-text px-2.5 rounded-lg text-[10px] font-bold disabled:opacity-60"
                >
                  <i className="fas fa-play"></i>
                </button>
              </div>
            </SyncBox>

            {/* Push */}
            <SyncBox
              color="bg-surface"
              borderColor="border border-border"
              titleColor="text-text"
              statusColor="text-text-muted"
              title="Push"
              icon="fa-cloud-upload-alt"
            >
              <button
                onClick={handleBackup}
                disabled={pushLoading}
                className="w-full bg-surface hover:border-text border border-border-strong text-text py-2 rounded-lg text-xs font-bold shadow-sm transition disabled:opacity-60"
              >
                {pushLoading ? (
                  <>
                    <i className="fas fa-circle-notch fa-spin"></i>
                    {pushProgress && <span className="ml-2">{pushProgress}</span>}
                  </>
                ) : (
                  "Push All Data"
                )}
              </button>
            </SyncBox>
          </div>
        </div>
      </div>

      {/* 3. Calculate & Fix: Calculate All and every run and check that
          creates reviewable results, in three groups - Calculate All and the
          catalogue-wide reviews, the other runs, the checks. Each button
          opens its results in a pop-up, whose own actions act from there. */}
      <div className="bg-surface rounded-2xl border border-border shadow-sm p-6 space-y-5">
        <h2 className="text-lg font-black text-text flex items-center border-b border-border pb-2">
          Calculate &amp;
          Fix
        </h2>
        <CalcGroup label="Calculate">
          <CalcButton
            icon="fa-calculator"
            label="Calculate All"
            loading={calcLoading.calculateall}
            onClick={runCalculateAll}
            primary
          />
          <CalcButton
            icon="fa-clipboard-check"
            label="Calculate & Review"
            loading={calcLoading.calculatereview}
            onClick={runCalculateAndReview}
            primary
          />
          <CalcButton
            icon="fa-tasks"
            label="Data Completeness"
            onClick={() => setCompletenessOpen(true)}
          />
          <CalcButton
            icon="fa-music"
            label="Music To Track"
            loading={calcLoading.music}
            onClick={() =>
              runCheck("music", endpoints.dataControl.checkMusic(), setMusicResult)
            }
          />
        </CalcGroup>
        <CalcGroup label="Runs">
          <CalcButton
            icon="fa-user-slash"
            label="Remove Uncast Characters"
            loading={calcLoading.uncastcharacters}
            onClick={runCheckUncastCharacters}
          />
          <CalcButton
            icon="fa-calendar-times"
            label="Seasonal Rows No Anime Holds"
            loading={calcLoading.orphanseasonal}
            onClick={() =>
              runCheck(
                "orphanseasonal",
                endpoints.dataControl.checkOrphanSeasonalRows(),
                setOrphanSeasonalResult,
              )
            }
          />
          <CalcButton
            icon="fa-image"
            label="Check & Download Covers"
            loading={calcLoading.checkcoverimage}
            onClick={runCheckCoverImage}
          />
          <CalcButton
            icon="fa-object-ungroup"
            label="Single-Entry Groups"
            loading={calcLoading.alone}
            onClick={() =>
              runCheck("alone", endpoints.dataControl.checkAloneGroups(), setAloneResult)
            }
          />
          <CalcButton
            icon="fa-question-circle"
            label="Media Entries Without a Known Total"
            loading={calcLoading.unknowntotal}
            onClick={() =>
              runCheck(
                "unknowntotal",
                endpoints.dataControl.checkWithoutKnownTotal(),
                setUnknownTotalResult,
              )
            }
          />
          <CalcButton
            icon="fa-user-tag"
            label="MAL Names Not Matched"
            loading={calcLoading.malnames}
            onClick={() =>
              runCheck(
                "malnames",
                endpoints.dataControl.checkMalNamesNotMatched(),
                setMalNamesResult,
              )
            }
          />
          <CalcButton
            icon="fa-tags"
            label="Game Price Checks"
            loading={calcLoading.gameprices}
            onClick={runGamePriceChecks}
          />
          <CalcButton
            icon="fa-eye-slash"
            label="Not-Needed Note Sections With Rows"
            loading={calcLoading.notneeded}
            onClick={() =>
              runCheck(
                "notneeded",
                endpoints.dataControl.checkNotNeededNoteSections(),
                setNotNeededResult,
              )
            }
          />
          <CalcButton
            icon="fa-clone"
            label="Find Duplicates"
            loading={calcLoading.duplicates}
            onClick={runFindDuplicates}
          />
          <CalcButton
            icon="fa-broom"
            label="Clean Orphans"
            onClick={() => setCleanOpen(true)}
          />
        </CalcGroup>
        <CalcGroup label="Checks">
          {CHECKS.map((check) => (
            <CalcButton
              key={check.key}
              icon={check.icon}
              label={check.label}
              loading={calcLoading[check.key]}
              onClick={() =>
                runCheck(check.key, check.url(), checkSetters[check.key])
              }
            />
          ))}
        </CalcGroup>
      </div>

      {/* 4. Announcement & Notes. Its own permission, not the
          page's: manage.announcements is what the announcement writes
          ask, and the admin and super hold it beside manage.pipelines. */}
      {canManageAnnouncements && <AnnouncementsCard />}

      {/* 5. Exchange Rates, which feed the game spend block on /statistics */}
      <FxRatesEditor showToast={showToast} />

      {/* 6. Data Control Log */}
      <LogsTable
        logs={logs}
        total={logTotal}
        page={logPage}
        onPage={loadLogs}
        onRefresh={() => {
          loadLogs();
        }}
      />
    </div>
  );
}

