// Frontend: the data completeness tier of the media entry open on Modify, and
// its Does not exist marks as the form holds them.
//
// Opening a media entry reads its stored tier and marks (GET). Every settled
// edit of the form, and every mark toggled, asks the server for the tier the
// form would reach on Save (POST .../preview), so the field tables stay on the
// server. The marks are the form's until Save, which writes them with
// `saveMarks` (PUT .../marks) once the media entry itself has saved.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { endpoints } from "../api/endpoints";
import { fetchJson, jsonBody } from "../api/client";
import { completenessKeys, completenessValues } from "../lib/completeness";
import { useDebouncedValue } from "./useDebouncedValue";

const PREVIEW_DEBOUNCE_MS = 400;
const NO_MARKS = new Set();

// Anything else - an error body, a stub - is not shown as a tier.
const isAnswer = (a) => Array.isArray(a?.fields) && Array.isArray(a?.marks);

export function useCompleteness(mediaType, entryId, form) {
  const id = mediaType && entryId ? `${mediaType}:${entryId}` : null;
  // Everything is held against the media entry it was read for, so an
  // answer still arriving for the previous one is never shown on this one.
  const [state, setState] = useState({ id: null, answer: null, marks: NO_MARKS });
  const current = state.id === id && id !== null;
  const answer = current ? state.answer : null;
  const marks = current ? state.marks : NO_MARKS;

  const marksRef = useRef(marks);
  useEffect(() => {
    marksRef.current = marks;
  }, [marks]);

  const adopt = useCallback((forId, next) => {
    if (isAnswer(next)) setState({ id: forId, answer: next, marks: new Set(next.marks) });
  }, []);

  const reload = useCallback(async () => {
    if (!id) return;
    try {
      adopt(id, await fetchJson(endpoints.completeness.get(mediaType, entryId)));
    } catch {
      // No tier is shown; the form works as it does without one.
    }
  }, [adopt, id, mediaType, entryId]);

  useEffect(() => {
    if (!id) return undefined;
    let live = true;
    fetchJson(endpoints.completeness.get(mediaType, entryId))
      .then((next) => {
        if (live) adopt(id, next);
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [adopt, id, mediaType, entryId]);

  const settledForm = useDebouncedValue(form, PREVIEW_DEBOUNCE_MS);
  const marksKey = [...marks].sort().join(",");
  const keys = useMemo(() => completenessKeys(answer), [answer]);
  const keysKey = keys.join(",");
  useEffect(() => {
    if (!id || !keysKey || !settledForm) return undefined;
    let live = true;
    fetchJson(endpoints.completeness.preview(mediaType, entryId), {
      method: "POST",
      ...jsonBody({
        values: completenessValues(settledForm, keysKey.split(",")),
        marks: marksKey ? marksKey.split(",") : [],
      }),
    })
      .then((next) => {
        if (live && isAnswer(next))
          setState((s) => (s.id === id ? { ...s, answer: next } : s));
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [id, keysKey, settledForm, marksKey, mediaType, entryId]);

  const toggle = useCallback((key) => {
    setState((s) => {
      const next = new Set(s.marks);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return { ...s, marks: next };
    });
  }, []);

  /** Write the form's marks to the media entry just saved. */
  const saveMarks = useCallback(
    async (type, entry) => {
      const next = await fetchJson(endpoints.completeness.marks(type, entry), {
        method: "PUT",
        ...jsonBody({ fields: [...marksRef.current] }),
      });
      adopt(`${type}:${entry}`, next);
      return next;
    },
    [adopt],
  );

  const contextValue = useMemo(
    () =>
      answer
        ? {
            fields: Object.fromEntries(answer.fields.map((f) => [f.key, f])),
            marks,
            toggle,
          }
        : null,
    [answer, marks, toggle],
  );

  return { answer, marks, toggle, saveMarks, reload, contextValue };
}
