// A game's or h-game's note sections marked Not needed, as its Modify tab
// edits them. The marked section keys are a field of the form
// (`not_needed_sections`), so a toggle changes the page alone: the form's Save
// writes them, and leaving without saving drops them.
//
// Mark empty asks the server which sections hold no rows
// (app/routers/note_section_marks.py) - the page cannot count other accounts'
// personal rows - and marks them in the form.
//
// `canMark` is manage.catalog, which the save asks. Without it the tab gets
// no toggles and no Mark empty button: `templateProps` is empty.
import { useEffect, useRef, useState } from "react";

import { fetchJson } from "../../api/client";
import { endpoints } from "../../api/endpoints";
import { useAuth } from "../../contexts/AuthContext";
import { useToast } from "../../hooks/useToast";

export function useNoteSectionMarks(mediaType, entryId, marked, onChange) {
  const auth = useAuth();
  const showToast = useToast()?.showToast;
  const canMark = Boolean(auth?.has?.("manage.catalog")) && Boolean(entryId);
  // The toggles wait while Mark empty is answered, so its answer is added to
  // the marks it was asked over.
  const [busy, setBusy] = useState(false);
  // An answer for a media entry no longer in the editor is dropped.
  const openEntry = useRef(entryId);
  useEffect(() => {
    openEntry.current = entryId;
    return () => {
      openEntry.current = null;
    };
  }, [entryId]);

  const onNotNeededChange = (key, next) =>
    onChange(next ? [...new Set([...marked, key])] : marked.filter((k) => k !== key));

  const markEmpty = async () => {
    setBusy(true);
    try {
      const { sections } = await fetchJson(
        endpoints.noteSectionMarks.empty(mediaType, entryId),
      );
      if (openEntry.current !== entryId) return;
      const added = sections.filter((key) => !marked.includes(key));
      if (added.length) onChange([...marked, ...added]);
      const n = added.length;
      showToast?.(
        "success",
        n
          ? `Marked ${n} empty section${n === 1 ? "" : "s"} not needed. Press Save to keep ${n === 1 ? "it" : "them"}.`
          : "No empty section left to mark.",
      );
    } catch (e) {
      showToast?.("error", `Error: ${e.message}`);
    } finally {
      setBusy(false);
    }
  };

  return {
    canMark,
    busy,
    markEmpty,
    templateProps: canMark
      ? { notNeeded: marked, onNotNeededChange, notNeededBusy: busy }
      : {},
  };
}
