// Frontend: the records related to a studio, a publisher, a franchise or a
// series, each with this side's remark.
//
// A relation is mutual and each side keeps its own remark, read and replaced
// whole through GET/PUT /api/{studio|publisher|franchise|series}/{id}/related.
// Studios and publishers are one pool - a studio may relate to a publisher
// and the other way round (company_relation) - so their picker offers both,
// each marked with its kind, and every row carries `kind`. A franchise relates
// to franchises only, and a series to series only. Adding a record here shows this one on the other's page
// too, with no remark until that page writes one; removing it here removes it
// from both.
//
// The server leaves out every related record the viewer may not see, so this
// renders what it is given. A viewer with nothing to see and nothing to edit
// gets no frame at all. The editor's candidates are the kinds' lists, which
// are filtered the same way, so a hidden record is never offered either.
//
// While editing, every record offers a tick for each other record on the
// list: "this one is also related to that one". A pair shows on both of its
// rows with one shared state, and is sent once, on the later of the two, so
// one tick decides it. A record added in this edit
// starts with every tick on; a record already on the list starts from the
// pairs as they are (each row's `related_to`). Saving sends a newly ticked
// pair as `also_related_to` and an unticked existing one as `not_related_to`,
// which removes both its rows; a pair left as it was is not sent.
//
// On a detail page the box saves through its own button (PUT .../related). On
// a Modify page it is a part of the form (`onChange` given): it opens straight
// into editing, has no buttons of its own and writes nothing - every change
// goes up as the save's `related` list (one item per row, relationItem), and
// the record's Save sends it in its one request. Leaving without saving drops
// it. The page remounts the box (`key`) after a save to read the stored list.
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { fetchJson, jsonBody } from "../../api/client";
import { endpoints } from "../../api/endpoints";
import { useToast } from "../../hooks/useToast";
import { useEntityHref } from "../../lib/entityPath";
import { getDisplayName } from "../../lib/naming";
import ComboBox from "../forms/ComboBox";
import { inputCls } from "../forms/FormField";
import { Button, Slip } from "../ui/primitives";

const linkCls =
  "text-text underline decoration-border-strong underline-offset-4 hover:decoration-brand hover:text-brand transition";

const ENTITY_NAMES = ["name_en", "name_cn", "name_jp", "name_alt"];

// Each kind a picker can offer: what it is called, where its list lives, and
// which of its fields a search reads. The franchise and series lists ask for
// every record: the list routes page at 500 by default, and there are more.
const CANDIDATES = {
  studio: {
    label: "Studio",
    list: () => endpoints.studio.list(),
    nameFields: ENTITY_NAMES,
  },
  publisher: {
    label: "Publisher",
    list: () => endpoints.publisher.list(),
    nameFields: ENTITY_NAMES,
  },
  franchise: {
    label: "Franchise",
    list: () => `${endpoints.resource("franchise").list()}?limit=2000`,
    nameFields: [
      "franchise_name_en",
      "franchise_name_cn",
      "franchise_name_roman",
      "franchise_name_jp",
      "franchise_name_alt",
    ],
  },
  series: {
    label: "Series",
    list: () => `${endpoints.resource("series").list()}?limit=2000`,
    nameFields: [
      "series_name_en",
      "series_name_cn",
      "series_name_roman",
      "series_name_jp",
      "series_name_alt",
    ],
  },
};

// What each page's box is called, where its relations live, and which kinds
// it may relate to.
const KINDS = {
  studio: {
    title: "Related companies",
    related: (id) => endpoints.studio.related(id),
    relatesTo: ["studio", "publisher"],
  },
  publisher: {
    title: "Related companies",
    related: (id) => endpoints.publisher.related(id),
    relatesTo: ["studio", "publisher"],
  },
  franchise: {
    title: "Related franchises",
    related: (id) => endpoints.franchise.related(id),
    relatesTo: ["franchise"],
  },
  series: {
    title: "Related series",
    related: (id) => endpoints.series.related(id),
    relatesTo: ["series"],
  },
};

// A record's name: the server's display_name where the list carries one, the
// SPA's own fallback chain where it does not (the franchise and series lists).
export function recordName(record, kind) {
  return record.display_name || getDisplayName(record, kind) || "Unknown";
}

const keyOf = (kind, id) => `${kind}:${id}`;

function RecordLink({ type, record }) {
  const entityHref = useEntityHref();
  const path = entityHref(type, record);
  return path ? (
    <Link to={path} className={linkCls}>
      {record.display_name}
    </Link>
  ) : (
    <span>{record.display_name}</span>
  );
}

// The records the picker offers, as ComboBox items, without those already
// chosen and without the record the page is about. `candidates` is
// {kind: records}; a kind's label marks its rows when more than one is
// offered.
export function pickerItems(candidates, chosen, self) {
  const taken = new Set([
    ...chosen.map((r) => keyOf(r.kind, r.system_id)),
    keyOf(self.kind, self.id),
  ]);
  const kinds = Object.keys(candidates);
  return kinds.flatMap((kind) =>
    (candidates[kind] || [])
      .filter((r) => !taken.has(keyOf(kind, r.system_id)))
      .map((r) => {
        const name = recordName(r, kind);
        return {
          id: keyOf(kind, r.system_id),
          label: kinds.length > 1 ? `${name} · ${CANDIDATES[kind].label}` : name,
          searchText: [name, ...CANDIDATES[kind].nameFields.map((f) => r[f])]
            .filter(Boolean)
            .join(" "),
        };
      })
  );
}

// The records the draft row at `index` may also be related to: every other
// row on the list.
export function alsoRelatedTargets(draft, index) {
  return draft.filter((_, i) => i !== index);
}

// Whether the stored state relates two draft rows, as either side records it.
function storedPair(row, other) {
  return (
    !row.isNew &&
    !other.isNew &&
    (row.relatedTo.includes(keyOf(other.kind, other.system_id)) ||
      other.relatedTo.includes(keyOf(row.kind, row.system_id)))
  );
}

// Whether the draft rows `row` and `other` are to be related: the admin's tick
// when there is one, otherwise on for a row added in this edit and the stored
// state for a row already on the list. A tick is written to both rows, so the
// answer is the same from either side.
export function isTicked(row, other) {
  const otherKey = keyOf(other.kind, other.system_id);
  if (otherKey in row.ticks) return row.ticks[otherKey];
  return row.isNew || other.isNew || storedPair(row, other);
}

// One draft row as the PUT sends it. A pair is sent once, on the later of its
// two rows. A new row names every ticked pair; a row already on the list names
// only the pairs that change, if any.
export function relationItem(draft, index) {
  const r = draft[index];
  const item = { kind: r.kind, id: r.system_id, remark: r.remark.trim() || null };
  const targets = draft.slice(0, index);
  const target = (o) => ({ kind: o.kind, id: o.system_id });
  const wasRelated = (o) => storedPair(r, o);
  const also = targets.filter((o) => isTicked(r, o) && (r.isNew || !wasRelated(o)));
  const not = targets.filter((o) => !isTicked(r, o) && wasRelated(o));
  if (r.isNew) return { ...item, also_related_to: also.map(target) };
  return {
    ...item,
    ...(also.length ? { also_related_to: also.map(target) } : {}),
    ...(not.length ? { not_related_to: not.map(target) } : {}),
  };
}

export default function RelatedRecords({ type, recordId, isAdmin, onChange }) {
  const formMode = typeof onChange === "function";
  const kind = KINDS[type];
  const { showToast } = useToast();
  const [related, setRelated] = useState([]);
  const [editing, setEditing] = useState(false);
  const [draft, setDraftState] = useState([]);
  // Every edit of the list; on a Modify page it also goes up as the save's
  // `related` list.
  const setDraft = (next) => {
    setDraftState(next);
    if (formMode) onChange(next.map((_, index) => relationItem(next, index)));
  };
  const [candidates, setCandidates] = useState({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!recordId) return undefined;
    let cancelled = false;
    fetchJson(kind.related(recordId))
      .then((rows) => {
        if (cancelled) return;
        const list = Array.isArray(rows) ? rows : [];
        setRelated(list);
        if (formMode) start(list);
      })
      .catch(() => !cancelled && setRelated([]));
    return () => {
      cancelled = true;
    };
    // start reads only its argument and stable setters.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [kind, recordId, formMode]);

  function start(list = related) {
    setDraftState(
      list.map((r) => ({
        ...r,
        remark: r.remark ?? "",
        relatedTo: (r.related_to || []).map((t) => keyOf(t.kind, t.id)),
        ticks: {},
      }))
    );
    setEditing(true);
    // Fetched when editing starts, not before: it is every record.
    Promise.all(
      kind.relatesTo.map((k) =>
        fetchJson(CANDIDATES[k].list())
          .then((rows) => [k, Array.isArray(rows) ? rows : []])
          .catch(() => [k, []])
      )
    ).then((pairs) => setCandidates(Object.fromEntries(pairs)));
  }

  const setRemark = (key, remark) =>
    setDraft(draft.map((r) => (keyOf(r.kind, r.system_id) === key ? { ...r, remark } : r)));

  // One pair, one state: the tick is written to both of its rows.
  const toggleAlso = (row, other) => {
    const rowKey = keyOf(row.kind, row.system_id);
    const otherKey = keyOf(other.kind, other.system_id);
    const ticked = !isTicked(row, other);
    setDraft(
      draft.map((r) => {
        const key = keyOf(r.kind, r.system_id);
        if (key === rowKey) return { ...r, ticks: { ...r.ticks, [otherKey]: ticked } };
        if (key === otherKey) return { ...r, ticks: { ...r.ticks, [rowKey]: ticked } };
        return r;
      })
    );
  };

  const save = useCallback(async () => {
    setSaving(true);
    try {
      const rows = await fetchJson(kind.related(recordId), {
        method: "PUT",
        ...jsonBody({ relations: draft.map((_, index) => relationItem(draft, index)) }),
      });
      setRelated(rows || []);
      setEditing(false);
      showToast("success", `${kind.title} saved`);
    } catch (e) {
      showToast("error", e.message || `${kind.title} failed to save`);
    } finally {
      setSaving(false);
    }
  }, [draft, kind, recordId, showToast]);

  if (!recordId) return null;
  if (related.length === 0 && !isAdmin && !formMode) return null;

  const actions =
    isAdmin && !editing && !formMode ? (
      <Button size="sm" onClick={() => start()}>
        Edit
      </Button>
    ) : null;

  return (
    <Slip title={kind.title} actions={actions}>
      {!editing ? (
        related.length === 0 ? (
          <p className="text-sm text-text-faint">No {kind.title.toLowerCase()}.</p>
        ) : (
          <ul className="space-y-1.5" aria-label={kind.title}>
            {related.map((r) => (
              <li key={keyOf(r.kind, r.system_id)} className="text-sm">
                <RecordLink type={r.kind || type} record={r} />
                {kind.relatesTo.length > 1 && (
                  <span className="ml-1.5 font-mono text-[10px] text-text-faint">
                    {CANDIDATES[r.kind]?.label}
                  </span>
                )}
                {r.remark && <span className="text-text-muted"> — {r.remark}</span>}
              </li>
            ))}
          </ul>
        )
      ) : (
        <div className="space-y-2">
          <ul className="space-y-2" aria-label={`${kind.title} being edited`}>
            {draft.map((r, index) => {
              const key = keyOf(r.kind, r.system_id);
              const name = recordName(r, r.kind);
              const targets = alsoRelatedTargets(draft, index);
              return (
                <li key={key} className="text-sm">
                  <div className="flex items-center gap-2">
                    <span className="w-40 shrink-0 truncate text-text">
                      {name}
                      {kind.relatesTo.length > 1 && (
                        <span className="text-text-faint"> · {CANDIDATES[r.kind]?.label}</span>
                      )}
                    </span>
                    <input
                      className={`${inputCls} flex-1 min-w-0`}
                      value={r.remark}
                      onChange={(e) => setRemark(key, e.target.value)}
                      placeholder="Remark (optional)"
                      aria-label={`Remark for ${name}`}
                    />
                    <button
                      type="button"
                      onClick={() =>
                        setDraft(draft.filter((x) => keyOf(x.kind, x.system_id) !== key))
                      }
                      aria-label={`Remove ${name}`}
                      className="text-text-faint hover:text-danger px-1"
                    >
                      <i className="fas fa-times text-xs"></i>
                    </button>
                  </div>
                  {targets.length > 0 && (
                    <fieldset
                      aria-label={`Also relate ${name} to`}
                      className="mt-1 ml-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-text-muted"
                    >
                      <span className="text-text-faint">Also related to:</span>
                      {targets.map((o) => {
                        const otherKey = keyOf(o.kind, o.system_id);
                        return (
                          <label key={otherKey} className="inline-flex items-center gap-1">
                            <input
                              type="checkbox"
                              checked={isTicked(r, o)}
                              onChange={() => toggleAlso(r, o)}
                            />
                            {recordName(o, o.kind)}
                          </label>
                        );
                      })}
                    </fieldset>
                  )}
                </li>
              );
            })}
          </ul>
          <ComboBox
            items={pickerItems(candidates, draft, { kind: type, id: recordId })}
            selectedId={null}
            inputText=""
            onSelect={(key) => {
              const [pickedKind, id] = key.split(":");
              const record = (candidates[pickedKind] || []).find((c) => String(c.system_id) === id);
              if (record) {
                setDraft([
                  ...draft,
                  {
                    kind: pickedKind,
                    system_id: record.system_id,
                    public_id: record.public_id,
                    display_name: recordName(record, pickedKind),
                    remark: "",
                    isNew: true,
                    relatedTo: [],
                    ticks: {},
                  },
                ]);
              }
            }}
            onType={() => {}}
            onClear={() => {}}
            placeholder="Search to add…"
          />
          {!formMode && (
            <div className="flex gap-2">
              <Button kind="primary" size="sm" onClick={save} disabled={saving}>
                {saving ? "Saving…" : "Save"}
              </Button>
              <Button size="sm" onClick={() => setEditing(false)}>
                Cancel
              </Button>
            </div>
          )}
        </div>
      )}
    </Slip>
  );
}
