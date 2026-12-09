// Frontend: the duplicate warning every media type's, collection's,
// franchise's and series' Add and Modify save asks.
//
//   const { confirmNotDuplicate, duplicateModal } = useDuplicateWarning();
//   if (!(await confirmNotDuplicate("anime", form, editingId))) return;  // Cancel
//
// Sends the form's name columns (config/namingConfigs.js) to
// POST /api/<type>/name-matches, which answers the media entries of the type
// (or the groups of the tier) sharing any name with them - each Alt piece a name of its own, case, spaces
// and punctuation ignored. No match answers true at once; matches show
// DuplicateWarningModal and answer whether Proceed Anyway was pressed.
// `excludeId` is the media entry being modified, so it never matches itself.
// A check that fails answers true: the warning only asks, so it never stands
// between a save and the server. Render `duplicateModal`.
import { useState } from "react";

import { fetchJson, jsonBody } from "../api/client";
import { resource } from "../api/endpoints";
import DuplicateWarningModal from "../components/modals/DuplicateWarningModal";
import { NAMING_CONFIGS } from "../config/namingConfigs";

// A collection's, franchise's or series' five name columns: every one is
// compared, whichever its display name reads.
const GROUP_TIERS = ["collection", "franchise", "series"];
const nameColumns = (type) =>
  GROUP_TIERS.includes(type)
    ? ["en", "cn", "roman", "jp", "alt"].map((key) => `${type}_name_${key}`)
    : NAMING_CONFIGS[type] || [];

/** The form's name columns, as the name-matches body carries them. */
export function formNames(type, form) {
  return Object.fromEntries(
    nameColumns(type).map((field) => [field, form?.[field] ?? null]),
  );
}

export function useDuplicateWarning() {
  const [request, setRequest] = useState(null);

  async function confirmNotDuplicate(type, form, excludeId = null) {
    let matches;
    try {
      matches = await fetchJson(resource(type).nameMatches(), {
        method: "POST",
        ...jsonBody({ names: formNames(type, form), exclude_id: excludeId || null }),
      });
    } catch {
      return true;
    }
    if (!matches?.length) return true;
    const answer = await new Promise((resolve) => setRequest({ matches, resolve }));
    setRequest(null);
    return answer;
  }

  const duplicateModal = request ? (
    <DuplicateWarningModal
      matches={request.matches}
      onProceed={() => request.resolve(true)}
      onCancel={() => request.resolve(false)}
    />
  ) : null;

  return { confirmNotDuplicate, duplicateModal };
}
