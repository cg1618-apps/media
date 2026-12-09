import { useMemo, useState } from "react";

import { fetchJson, jsonBody } from "../../api/client";
import { endpoints } from "../../api/endpoints";
import { useApiQuery } from "../../hooks/useApiQuery";
import { useToast } from "../../hooks/useToast";
import ListCheckModal from "../../components/modals/ListCheckModal";

/**
 * Review and delete rows the Google Sheet no longer mentions: the Clean
 * Orphans run, opened as a pop-up from the Control Center.
 *
 * The whole pop-up exists to be honest about what disappears, so three rules
 * drive the markup:
 *
 * 1. Nothing is selected for you. Ever.
 * 2. Select-all skips rows created since the last successful Backup, because
 *    a row you made ten minutes ago looks identical to an orphan from here -
 *    the sheet simply has not been told about it yet.
 * 3. "Deleted" and "detached" are shown as different fates. A quote survives
 *    its entry (quote.media_id is ON DELETE SET NULL); calling that a deletion
 *    would be a lie, and a reviewer who catches the screen lying once stops
 *    reading the numbers.
 */

function isNewerThanBackup(candidate, lastBackupAt) {
  // With no successful Backup ever, nothing can be judged old, so everything
  // counts as new and select-all selects nothing. The reluctant direction.
  if (!lastBackupAt) return true;
  if (!candidate.created_at) return false;
  return new Date(candidate.created_at) > new Date(lastBackupAt);
}

// How each count the scan sends is named on screen. A key missing here falls
// back to its own words.
const COST_LABELS = {
  content_labels: "labels",
  needs_work: "Needs Work marks",
  list_rows: "list rows (every person's)",
  order_steps: "order steps",
  plan_rows: "plan rows",
  game_copies: "game copies",
  book_units: "book units",
  ratings: "book unit ratings",
  cast_rows: "cast rows",
  image_attachments: "image attachments",
  cover_file: "cover file",
};

function describeCounts(counts) {
  return Object.entries(counts ?? {})
    .filter(([, n]) => n > 0)
    .map(([what, n]) => `${n} ${COST_LABELS[what] ?? what.replace(/_/g, " ")}`);
}

function describeBlastRadius(candidate) {
  const deleted = describeCounts(candidate.blast_radius?.deleted);
  const detached = describeCounts(candidate.blast_radius?.detached);

  const parts = [];
  if (deleted.length) parts.push(`also deletes ${deleted.join(", ")}`);
  if (detached.length) parts.push(`detaches ${detached.join(", ")} (they survive)`);
  if (candidate.children > 0) {
    parts.push(`${candidate.children} child row(s) survive, unparented`);
  }
  return parts.length ? parts.join(" · ") : "nothing else";
}

export function CleanOrphansReport({ report, onApply, busy = false }) {
  const [selected, setSelected] = useState(() => new Set());

  const lastBackupAt = report?.last_backup_at ?? null;

  const populated = useMemo(
    () =>
      Object.entries(report?.tabs ?? {}).filter(([, rows]) => rows.length > 0),
    [report],
  );

  function toggle(systemId) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(systemId)) next.delete(systemId);
      else next.add(systemId);
      return next;
    });
  }

  function selectAll(rows) {
    setSelected((prev) => {
      const next = new Set(prev);
      rows
        .filter((c) => !isNewerThanBackup(c, lastBackupAt))
        .forEach((c) => next.add(c.system_id));
      return next;
    });
  }

  function apply() {
    if (selected.size === 0) return;
    const items = populated
      .flatMap(([, rows]) => rows)
      .filter((c) => selected.has(c.system_id))
      .map((c) => ({ tab: c.tab, system_id: c.system_id }));
    const noun = items.length === 1 ? "row" : "rows";
    if (!confirm(`Delete ${items.length} selected ${noun}? Each is re-checked against the sheet first.`))
      return;
    onApply(items);
  }

  return (
    <div className="space-y-6">
      <p data-testid="backup-stamp" className="text-sm text-text-muted">
        {lastBackupAt
          ? `Last successful Backup: ${new Date(lastBackupAt).toLocaleString()}`
          : "No successful Backup has ever run: every row counts as newer, and is ticked by hand."}
      </p>

      {report?.anomalies?.length > 0 && (
        <div
          data-testid="anomalies"
          className="rounded-xl border border-border bg-surface-2 p-3 text-sm"
        >
          <p className="font-bold">Anomalies — reported, not deletable</p>
          <ul className="list-disc pl-5 text-text-muted">
            {report.anomalies.map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </div>
      )}

      {populated.length === 0 && (
        <div className="text-center py-6">
          <i className="fas fa-check-circle text-4xl text-success block mb-3"></i>
          <p className="font-bold text-text-muted">
            Nothing to clean. Every local row is still named in the sheet.
          </p>
        </div>
      )}

      {populated.map(([tab, rows]) => (
        <section key={tab} className="rounded-xl border border-border bg-surface-2">
          <header className="flex items-center justify-between border-b border-border p-3">
            <h3 className="text-sm font-bold text-text">
              {tab} — {rows.length} candidate{rows.length === 1 ? "" : "s"}
            </h3>
            <button
              type="button"
              data-testid={`select-all-${tab}`}
              onClick={() => selectAll(rows)}
              className="text-xs text-brand hover:underline"
            >
              Select all older than the last Backup
            </button>
          </header>

          <ul className="divide-y divide-border">
            {rows.map((candidate) => {
              const isNew = isNewerThanBackup(candidate, lastBackupAt);
              return (
                <li key={candidate.system_id} className="flex gap-3 p-3">
                  <input
                    type="checkbox"
                    data-testid={`row-${candidate.system_id}`}
                    checked={selected.has(candidate.system_id)}
                    onChange={() => toggle(candidate.system_id)}
                    className="mt-1 accent-brand shrink-0"
                  />
                  <div className="min-w-0">
                    <p className="truncate font-medium">
                      {candidate.display_name || "(no name)"}{" "}
                      <span className="text-text-muted">
                        · {candidate.label}
                        {candidate.public_id ? ` #${candidate.public_id}` : ""}
                      </span>
                    </p>
                    <p
                      data-testid={`blast-${candidate.system_id}`}
                      className="text-sm text-text-muted"
                    >
                      {describeBlastRadius(candidate)}
                    </p>
                    {isNew && (
                      <p
                        data-testid={`newer-${candidate.system_id}`}
                        className="text-sm text-warning"
                      >
                        Created after the last Backup — probably yours, not garbage.
                      </p>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </section>
      ))}

      {populated.length > 0 && (
        <div className="flex justify-end">
          <button
            type="button"
            data-testid="apply"
            onClick={apply}
            disabled={busy || selected.size === 0}
            className="px-4 py-2 text-sm font-bold text-white bg-danger hover:opacity-90 rounded-lg transition disabled:opacity-40 flex items-center gap-2"
          >
            {busy && <i className="fas fa-circle-notch fa-spin"></i>}
            Delete {selected.size} selected
          </button>
        </div>
      )}
    </div>
  );
}

// The rows the re-scan spared, each named as the report it was ticked in
// named it, with the server's reason.
function SparedRows({ spared }) {
  return (
    <div data-testid="spared" className="rounded-xl border border-warning/40 bg-warning/15 p-3 text-sm">
      <p className="font-bold text-warning">
        {spared.length} {spared.length === 1 ? "row" : "rows"} not deleted
      </p>
      <ul className="list-disc pl-5 text-text-muted">
        {spared.map((row) => (
          <li key={`${row.tab} ${row.system_id}`}>
            {row.name} · {row.tab}: {row.reason}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function CleanOrphansModal({ onClose, onApplied }) {
  // Scans as it opens, and every time it opens: nothing is cached, because a
  // report older than this moment may name rows that are gone.
  const scan = useApiQuery("clean-orphans-scan", endpoints.dataControl.cleanScan(), {
    staleTime: 0,
    queryOptions: { gcTime: 0, retry: false, refetchOnWindowFocus: false },
  });
  const [applying, setApplying] = useState(false);
  const [applyError, setApplyError] = useState(null);
  const [spared, setSpared] = useState([]);
  const { showToast } = useToast();

  async function apply(items) {
    setApplying(true);
    setApplyError(null);
    setSpared([]);
    // Names as the reviewed report showed them: the re-scan replaces it.
    const names = new Map(
      Object.values(scan.data?.tabs ?? {})
        .flat()
        .map((c) => [`${c.tab} ${c.system_id}`, c.display_name || "(no name)"]),
    );
    try {
      const result = await fetchJson(endpoints.dataControl.cleanApply(), {
        method: "POST",
        ...jsonBody({ items }),
      });
      setSpared(
        (result.skipped ?? []).map((row) => ({
          ...row,
          name: names.get(`${row.tab} ${row.system_id}`) ?? row.system_id,
        })),
      );
      onApplied?.(result);
      // Re-scan rather than mutating the list in place: the server may have
      // skipped ids it no longer considers orphaned, and the pop-up must show
      // what is actually true now rather than what was requested.
      await scan.refetch();
    } catch (err) {
      if (err.status === 409) {
        // Refused while a Pull or a Backup runs; nothing was deleted.
        showToast("warning", err.message);
      } else {
        setApplyError(err.message);
      }
    } finally {
      setApplying(false);
    }
  }

  // An aborted scan lists nothing: an earlier report must not stay up as
  // though it were still true.
  const error = applyError ?? (scan.isError ? scan.error.message : null);
  const report = scan.isError ? null : scan.data;

  return (
    <ListCheckModal title="Clean Orphans" onClose={onClose} wide>
      {error && (
        <p data-testid="clean-error" className="text-sm text-danger">
          {error}
        </p>
      )}
      {spared.length > 0 && <SparedRows spared={spared} />}
      {scan.isPending && (
        <p className="text-sm text-text-muted flex items-center gap-2">
          <i className="fas fa-circle-notch fa-spin"></i>
          Scanning...
        </p>
      )}
      {report && (
        <CleanOrphansReport
          // Each scan starts the report afresh, with nothing ticked.
          key={scan.dataUpdatedAt}
          report={report}
          onApply={apply}
          busy={applying || scan.isFetching}
        />
      )}
    </ListCheckModal>
  );
}
