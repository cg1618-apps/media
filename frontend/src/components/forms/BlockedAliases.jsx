// The blocked source values, beside the alias editor on the admin Add and
// Modify pages (System → Alias).
//
// A block is an alias row with no option: the source's value becomes nothing
// on the types it covers, so it is neither tagged nor pending review there.
// It is not an option's alias, so the option PUT never touches it; this
// section reads GET /api/aliases/blocked and writes through the review API's
// block and unblock, the same calls the Alias Review page makes. A block's
// preview names the tags its cleanup removes before it is confirmed.
//
// Loaded when it is opened rather than with the tab: most visits to the Alias
// tab edit an option's aliases and never look at the blocks.
import { useState } from "react";

import { errorMessage } from "../../api/client";
import { endpoints } from "../../api/endpoints";
import { announceAliasReviewChanged } from "../../hooks/useNavBadges";
import { previewLines } from "../../lib/aliasReview";
import ConfirmModal from "../modals/ConfirmModal";
import { ALIAS_SOURCES, AliasTypePicker, SOURCE_LABELS, typesLabel } from "./AliasPicker";
import { Field, inputCls } from "./FormField";

async function post(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    credentials: "include",
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(errorMessage(data, "The request failed."));
  return data;
}

export default function BlockedAliases({ showToast }) {
  const [open, setOpen] = useState(false);
  const [rows, setRows] = useState(null);
  const [source, setSource] = useState(ALIAS_SOURCES[0]);
  const [value, setValue] = useState("");
  const [types, setTypes] = useState([]);
  const [preview, setPreview] = useState(null);
  const [busy, setBusy] = useState(false);

  async function load() {
    const res = await fetch(endpoints.aliases.blocked(), { credentials: "include" });
    const data = res.ok ? await res.json().catch(() => []) : [];
    setRows(Array.isArray(data) ? data : []);
  }

  function toggle() {
    setOpen((was) => !was);
    if (!open && rows === null) load();
  }

  const body = { source, value: value.trim(), media_types: types };

  async function askBlock() {
    try {
      setPreview(await post(endpoints.aliases.block(), { ...body, preview: true }));
    } catch (err) {
      showToast?.("error", err.message);
    }
  }

  async function confirmBlock() {
    setBusy(true);
    try {
      await post(endpoints.aliases.block(), body);
      announceAliasReviewChanged();
      showToast?.("success", `'${body.value}' blocked on ${typesLabel(types)}.`);
      setPreview(null);
      setValue("");
      setTypes([]);
      await load();
    } catch (err) {
      showToast?.("error", err.message);
    } finally {
      setBusy(false);
    }
  }

  async function unblock(row, mediaTypes) {
    try {
      await post(endpoints.aliases.unblock(), {
        source: row.source,
        value: row.value,
        media_types: mediaTypes,
      });
      announceAliasReviewChanged();
      showToast?.("success", `'${row.value}' unblocked on ${mediaTypes.join(", ")}.`);
      await load();
    } catch (err) {
      showToast?.("error", err.message);
    }
  }

  return (
    <div className="mt-6 border-t border-border pt-4">
      <button
        type="button"
        onClick={toggle}
        aria-expanded={open}
        className="text-xs font-bold text-brand hover:text-brand-hover flex items-center gap-1.5"
      >
        <i className={`fas ${open ? "fa-chevron-down" : "fa-chevron-right"}`}></i>
        Blocked values
      </button>

      {open && (
        <div className="mt-3 space-y-4">
          {rows === null ? (
            <p className="text-xs text-text-faint">Loading…</p>
          ) : rows.length === 0 ? (
            <p className="text-xs text-text-faint">No value is blocked.</p>
          ) : (
            <ul className="space-y-2" aria-label="Blocked values">
              {rows.map((row) => (
                <li
                  key={row.id}
                  className="flex flex-wrap items-center gap-2 text-sm"
                >
                  <span className="font-mono text-xs text-text-faint w-12">{row.source}</span>
                  <span className="font-bold text-text">{row.value}</span>
                  <span className="text-xs text-text-muted">on</span>
                  {row.media_types.map((t) => (
                    <button
                      key={t}
                      type="button"
                      title={`Unblock on ${t}`}
                      aria-label={`Unblock ${row.value} on ${t}`}
                      onClick={() => unblock(row, [t])}
                      className="px-2 py-0.5 rounded-full border border-border text-[11px] font-bold text-text-muted hover:border-danger hover:text-danger"
                    >
                      {t} ×
                    </button>
                  ))}
                </li>
              ))}
            </ul>
          )}

          <div className="space-y-2">
            <Field label="Block a value">
              <div className="flex gap-2">
                <select
                  className="w-36 shrink-0 border border-border rounded-lg px-3 py-2 text-sm font-medium focus:outline-none focus:ring-2 focus:ring-brand bg-surface"
                  aria-label="Block source"
                  value={source}
                  onChange={(e) => setSource(e.target.value)}
                >
                  {ALIAS_SOURCES.map((s) => (
                    <option key={s} value={s}>
                      {SOURCE_LABELS[s]}
                    </option>
                  ))}
                </select>
                <input
                  className={inputCls}
                  aria-label="Block value"
                  placeholder="The source's value, e.g. Award Winning"
                  value={value}
                  onChange={(e) => setValue(e.target.value)}
                />
              </div>
            </Field>
            <AliasTypePicker
              types={types}
              onChange={setTypes}
              label="Block media types"
              allowEmpty={false}
            />
            <button
              type="button"
              disabled={!value.trim() || types.length === 0}
              onClick={askBlock}
              className="px-4 py-2 rounded-lg bg-danger hover:bg-danger-hover text-white text-sm font-bold disabled:opacity-40"
            >
              Block…
            </button>
          </div>
        </div>
      )}

      {preview && (
        <ConfirmModal
          title={`Block '${preview.value}'`}
          confirmLabel="Block"
          danger
          busy={busy}
          onConfirm={confirmBlock}
          onCancel={() => setPreview(null)}
        >
          <p className="text-sm text-text mb-2">
            {preview.source} &lsquo;{preview.value}&rsquo; becomes nothing on{" "}
            {typesLabel(preview.media_types)}.
          </p>
          <ul className="text-sm text-text-muted list-disc pl-5 space-y-1">
            {previewLines(preview).map((line) => (
              <li key={line}>{line}</li>
            ))}
          </ul>
        </ConfirmModal>
      )}
    </div>
  );
}
