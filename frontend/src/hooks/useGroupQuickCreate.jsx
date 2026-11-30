// Frontend: an entry form's save creates the franchise and series it names.
//
// Every Add and Modify save of a media type does the same thing before it
// writes the entry: when the form names a franchise or a series that does
// not exist, confirm each (GroupCreateModal) - showing the names that will be
// used, editable, and the franchise's types - and create it, the franchise
// first and then the series under it, and carry on with their ids. This hook
// holds those confirmations and writes, so the twenty-odd saves share one flow.
//
//   const { createMissingGroups, groupCreateModal } = useGroupQuickCreate({...});
//   const groups = await createMissingGroups({ franchiseId, seriesId, franchise, series, update });
//   if (!groups) return;   // cancelled, or a create failed (a toast said which)
//
// `franchise` is `{ names, type }` - the entry's names and the franchise type
// its media type implies, which stays ticked - or `{ names, types }` for a
// form with no implied type (the Series tab's), or null when nothing is to be
// created. `series` is `{ names, text }` or null. `update(key, value)` is the
// form's updater: each group created is written into the form's
// `<group>_id` / `<group>_text`, so a save that stops after the franchise was
// created (the series cancelled or failed, or the entry's own write failed)
// leaves the form on that franchise, and saving again does not create it twice.
// A new franchise with an existing `seriesId` is refused before anything is
// asked: that series belongs to another franchise. Render `groupCreateModal`.
import { useRef, useState } from "react";

import GroupCreateModal from "../components/modals/GroupCreateModal";
import { FRANCHISE_TYPES } from "../config/fieldOptions";
import { useAuth } from "../contexts/AuthContext";
import { visibleFranchiseTypes } from "../lib/gatedTypes";
import {
  franchiseCreateBody,
  offeredFranchiseTypes,
  orderTypes,
  seriesCreateBody,
} from "../lib/groupQuickCreate";
import { getDisplayName } from "../lib/naming";

async function postJson(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    credentials: "include",
  });
  return res.ok ? res.json() : null;
}

export function useGroupQuickCreate({ showToast, onFranchiseCreated, onSeriesCreated }) {
  const auth = useAuth();
  const [request, setRequest] = useState(null);
  const requestCount = useRef(0);

  // Shows one confirmation and answers its edited group, or null on cancel.
  // Every confirmation gets a fresh `key`, so the dialog seeds its fields from
  // this group's names rather than keeping the previous dialog's state.
  async function confirmGroup(kind, group, franchiseTypes = []) {
    requestCount.current += 1;
    const key = requestCount.current;
    const answer = await new Promise((resolve) => {
      setRequest({ key, kind, group, franchiseTypes, resolve });
    });
    setRequest(null);
    return answer;
  }

  async function createFranchise(franchise) {
    const locked = franchise.type ? [franchise.type] : [];
    const initial = franchise.types ?? [];
    const offered = orderTypes(
      [
        ...offeredFranchiseTypes(
          visibleFranchiseTypes(auth, FRANCHISE_TYPES),
          locked[0] ?? initial[0],
        ),
        ...locked,
      ],
      FRANCHISE_TYPES,
    );
    const answer = await confirmGroup(
      "franchise",
      { names: franchise.names, types: initial, lockedTypes: locked },
      offered,
    );
    if (!answer) return null;
    const nf = await postJson("/api/franchise/", franchiseCreateBody(answer.names, answer.types));
    if (!nf) showToast("error", "Failed to create franchise");
    return nf;
  }

  async function createSeries(series, franchiseId) {
    const answer = await confirmGroup("series", { names: series.names, text: series.text });
    if (!answer) return null;
    const ns = await postJson("/api/series/", seriesCreateBody(franchiseId, answer.names));
    if (!ns) showToast("error", "Failed to create series");
    return ns;
  }

  async function createMissingGroups({
    franchiseId,
    seriesId,
    franchise = null,
    series = null,
    update,
  }) {
    // An existing series names its own franchise, so it never belongs under
    // one created here. The pickers prevent this; the save refuses it anyway.
    if (franchise && seriesId) {
      showToast("error", "That series belongs to another franchise");
      return null;
    }

    let newFranchiseId = franchiseId;
    if (franchise) {
      const nf = await createFranchise(franchise);
      if (!nf) return null;
      newFranchiseId = nf.system_id;
      onFranchiseCreated?.(nf);
      update?.("franchise_id", nf.system_id);
      update?.("franchise_text", getDisplayName(nf, "franchise"));
    }

    let newSeriesId = seriesId;
    if (series) {
      const ns = await createSeries(series, newFranchiseId);
      if (!ns) return null;
      newSeriesId = ns.system_id;
      onSeriesCreated?.(ns);
      update?.("series_id", ns.system_id);
      update?.("series_text", getDisplayName(ns, "series"));
    }
    return { franchiseId: newFranchiseId, seriesId: newSeriesId };
  }

  const groupCreateModal = request ? (
    <GroupCreateModal
      key={request.key}
      kind={request.kind}
      group={request.group}
      franchiseTypes={request.franchiseTypes}
      onConfirm={(edited) => request.resolve(edited)}
      onCancel={() => request.resolve(null)}
    />
  ) : null;

  return { createMissingGroups, groupCreateModal };
}
