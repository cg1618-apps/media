// Frontend: a form's save creates the collection, franchise and series it
// names.
//
// Every Add and Modify save of a media type (and the franchise editor's, for
// its collection) does the same thing before it writes its record: for each
// collection, franchise or series the form names by typing rather than
// picking, in that order, it
//   1. asks the server which existing groups of that tier share one of the
//      new group's names (POST /api/<kind>/name-matches): EN, CN, Roman, JP
//      and each Alt piece, ignoring case. A franchise match counts only when
//      it is of the new franchise's family (the media entry's; a franchise
//      with no implied type, the Series tab's, keeps every match); a series
//      match only when it sits under the franchise the series goes under,
//      so a series under a franchise this save just created has none.
//   2. on a match, asks GroupMatchModal: Use existing points the form at that
//      group and creates nothing; Create new goes on to step 3.
//   3. confirms the new group in GroupCreateModal - its names, editable, and
//      a franchise's types - and creates it.
// Cancel at either pop-up stops the save. This hook holds those pop-ups and
// writes, so the twenty-odd saves share one flow.
//
//   const { createMissingGroups, groupCreateModal } = useGroupQuickCreate({...});
//   const groups = await createMissingGroups({
//     collectionId, franchiseId, seriesId, collection, franchise, series, update,
//   });
//   if (!groups) return;   // cancelled, or a create failed (a toast said which)
//   // groups = { collectionId, franchiseId, seriesId }
//
// `collection` is `{ names, text }` or null. `franchise` is `{ names, type }` -
// the media entry's names and the franchise type its media type implies, which
// stays ticked - or `{ names, types }` for a form with no implied type (the
// Series tab's: none ticked, at least one must be), or null when nothing is to
// be created. `series` is `{ names, text }` or null. `update(key, value)` is
// the form's updater: each group used or created is written into the form's
// `<group>_id` / `<group>_text`, so a save that stops after the franchise
// (the series cancelled or failed, or the record's own write failed) leaves
// the form on that franchise, and saving again does not create it twice.
// A new franchise with an existing `seriesId` is refused before anything is
// asked: that series belongs to another franchise. Render `groupCreateModal`.
import { useRef, useState } from "react";

import { resource } from "../api/endpoints";
import GroupCreateModal from "../components/modals/GroupCreateModal";
import GroupMatchModal from "../components/modals/GroupMatchModal";
import { FRANCHISE_TYPES } from "../config/fieldOptions";
import { useAuth } from "../contexts/AuthContext";
import { visibleFranchiseTypes } from "../lib/gatedTypes";
import {
  collectionCreateBody,
  franchiseCreateBody,
  franchiseMatchesOfFamily,
  groupMatchBody,
  offeredFranchiseTypes,
  orderTypes,
  seriesCreateBody,
  seriesMatchesUnder,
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

// The existing groups of `kind` sharing one of `names`; none when the check
// itself fails, so a failed check never blocks a save.
async function nameMatches(kind, names) {
  const matches = await postJson(resource(kind).nameMatches(), groupMatchBody(kind, names));
  return Array.isArray(matches) ? matches : [];
}

export function useGroupQuickCreate({
  showToast,
  onCollectionCreated,
  onFranchiseCreated,
  onSeriesCreated,
}) {
  const auth = useAuth();
  const [request, setRequest] = useState(null);
  const requestCount = useRef(0);

  // Shows one pop-up and answers what it resolves to. Every pop-up gets a
  // fresh `key`, so a dialog seeds its fields from this group's names rather
  // than keeping the previous dialog's state.
  async function ask(prompt) {
    requestCount.current += 1;
    const key = requestCount.current;
    const answer = await new Promise((resolve) => {
      setRequest({ key, ...prompt, resolve });
    });
    setRequest(null);
    return answer;
  }

  // The match pop-up: `{ use: match }`, `{ create: true }`, or null on Cancel.
  // With no matches it is not shown and answers `{ create: true }`.
  async function chooseExisting(kind, matches, text) {
    if (!matches.length) return { create: true };
    return ask({ modal: "match", kind, matches, text });
  }

  // The create dialog: the edited group, or null on Cancel.
  function confirmGroup(kind, group, franchiseTypes = []) {
    return ask({ modal: "create", kind, group, franchiseTypes });
  }

  // `{ existing: match }`, `{ created: record }`, or null when cancelled or
  // the create failed (a toast says which). `matches` are those the owner may
  // pick instead; `create(answer)` posts the dialog's answer.
  async function resolveGroup(kind, { matches, text, group, franchiseTypes, create }) {
    const choice = await chooseExisting(kind, matches, text);
    if (!choice) return null;
    if (choice.use) return { existing: choice.use };
    const answer = await confirmGroup(kind, group, franchiseTypes);
    if (!answer) return null;
    const created = await create(answer);
    if (!created) {
      showToast("error", `Failed to create ${kind}`);
      return null;
    }
    return { created };
  }

  async function resolveCollection(collection) {
    return resolveGroup("collection", {
      matches: await nameMatches("collection", collection.names),
      text: collection.text,
      group: { names: collection.names, text: collection.text },
      create: (answer) => postJson("/api/collection/", collectionCreateBody(answer.names)),
    });
  }

  async function resolveFranchise(franchise) {
    const locked = franchise.type ? [franchise.type] : [];
    const initial = franchise.types ?? [];
    const offered = orderTypes(
      [
        ...offeredFranchiseTypes(
          visibleFranchiseTypes(auth, FRANCHISE_TYPES),
          locked[0] ?? initial[0]
        ),
        ...locked,
      ],
      FRANCHISE_TYPES
    );
    return resolveGroup("franchise", {
      matches: franchiseMatchesOfFamily(
        await nameMatches("franchise", franchise.names),
        franchise.type
      ),
      text: franchise.text,
      group: { names: franchise.names, types: initial, lockedTypes: locked },
      franchiseTypes: offered,
      create: (answer) =>
        postJson("/api/franchise/", franchiseCreateBody(answer.names, answer.types)),
    });
  }

  // A franchise created moments ago has no series yet, so nothing to match.
  async function resolveSeries(series, franchiseId, franchiseIsNew) {
    return resolveGroup("series", {
      matches: franchiseIsNew
        ? []
        : seriesMatchesUnder(await nameMatches("series", series.names), franchiseId),
      text: series.text,
      group: { names: series.names, text: series.text },
      create: (answer) => postJson("/api/series/", seriesCreateBody(franchiseId, answer.names)),
    });
  }

  // Points the form at the group `resolved` names and answers its id.
  function pointForm(kind, resolved, update, onCreated) {
    const record = resolved.created;
    const id = record ? record.system_id : resolved.existing.system_id;
    const text = record ? getDisplayName(record, kind) : resolved.existing.name;
    if (record) onCreated?.(record);
    update?.(`${kind}_id`, id);
    update?.(`${kind}_text`, text);
    return id;
  }

  async function createMissingGroups({
    collectionId,
    franchiseId,
    seriesId,
    collection = null,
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

    let newCollectionId = collectionId;
    if (collection) {
      const resolved = await resolveCollection(collection);
      if (!resolved) return null;
      newCollectionId = pointForm("collection", resolved, update, onCollectionCreated);
    }

    let newFranchiseId = franchiseId;
    let franchiseIsNew = false;
    if (franchise) {
      const resolved = await resolveFranchise(franchise);
      if (!resolved) return null;
      franchiseIsNew = Boolean(resolved.created);
      newFranchiseId = pointForm("franchise", resolved, update, onFranchiseCreated);
    }

    let newSeriesId = seriesId;
    if (series) {
      const resolved = await resolveSeries(series, newFranchiseId, franchiseIsNew);
      if (!resolved) return null;
      newSeriesId = pointForm("series", resolved, update, onSeriesCreated);
    }
    return { collectionId: newCollectionId, franchiseId: newFranchiseId, seriesId: newSeriesId };
  }

  let groupCreateModal = null;
  if (request?.modal === "match") {
    groupCreateModal = (
      <GroupMatchModal
        key={request.key}
        kind={request.kind}
        text={request.text}
        matches={request.matches}
        onUseExisting={(match) => request.resolve({ use: match })}
        onCreateNew={() => request.resolve({ create: true })}
        onCancel={() => request.resolve(null)}
      />
    );
  } else if (request) {
    groupCreateModal = (
      <GroupCreateModal
        key={request.key}
        kind={request.kind}
        group={request.group}
        franchiseTypes={request.franchiseTypes}
        onConfirm={(edited) => request.resolve(edited)}
        onCancel={() => request.resolve(null)}
      />
    );
  }

  return { createMissingGroups, groupCreateModal };
}
