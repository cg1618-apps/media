// A game's or h-game's note sections marked Not needed, as its Modify tab
// edits them (app/routers/note_section_marks.py). The marks arrive on the
// entry (`note_section_marks`); each change is written at once, as the notes
// beside it are, rather than on the form's Save.
//
// `canMark` is manage.catalog, which both routes ask. Without it the tab gets
// no toggles and no Mark empty button: `templateProps` is empty.
import { useContext, useState } from "react";
import { QueryClientContext } from "@tanstack/react-query";

import { fetchJson, jsonBody } from "../../api/client";
import { endpoints } from "../../api/endpoints";
import { useAuth } from "../../contexts/AuthContext";
import { useToast } from "../../hooks/useToast";

const keysOf = (marks) => Object.keys(marks || {}).sort();

export function useNoteSectionMarks(mediaType, entry) {
  const auth = useAuth();
  const showToast = useToast()?.showToast;
  // The entry's own response carries the marks, so the detail page reads them
  // from its cached entry; a write refetches it.
  const queryClient = useContext(QueryClientContext);
  const canMark = Boolean(auth?.has?.("manage.catalog")) && Boolean(entry?.system_id);
  const [marked, setMarked] = useState(() => keysOf(entry?.note_section_marks));
  const [busy, setBusy] = useState(false);

  // Another entry, or the entry read again (a Save answers with it), resets
  // the marks to what it carries - during render, so nothing draws stale.
  const storedKey = `${entry?.system_id}|${keysOf(entry?.note_section_marks).join(",")}`;
  const [syncedKey, setSyncedKey] = useState(storedKey);
  if (syncedKey !== storedKey) {
    setSyncedKey(storedKey);
    setMarked(keysOf(entry?.note_section_marks));
  }

  async function write(request) {
    setBusy(true);
    try {
      const body = await request();
      setMarked(keysOf(body.note_section_marks));
      queryClient?.invalidateQueries({ queryKey: ["media-item", mediaType] });
      return body;
    } catch (e) {
      showToast?.("error", `Error: ${e.message}`);
      return null;
    } finally {
      setBusy(false);
    }
  }

  const onNotNeededChange = (key, next) => {
    const sections = next
      ? [...new Set([...marked, key])]
      : marked.filter((k) => k !== key);
    return write(() =>
      fetchJson(endpoints.noteSectionMarks.put(mediaType, entry.system_id), {
        method: "PUT",
        ...jsonBody({ sections }),
      }),
    );
  };

  const markEmpty = async () => {
    const body = await write(() =>
      fetchJson(endpoints.noteSectionMarks.markEmpty(mediaType, entry.system_id), {
        method: "POST",
      }),
    );
    if (body) {
      const n = body.marked.length;
      showToast?.(
        "success",
        n
          ? `Marked ${n} empty section${n === 1 ? "" : "s"} not needed.`
          : "No empty section left to mark.",
      );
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
