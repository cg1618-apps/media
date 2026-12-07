// Frontend: the media entries a form's tag fields can be replaced from or
// compared with (components/forms/TagReplace.jsx and TagCompare.jsx).
//
// The sources are the other media entries of the form's franchise, of this
// media type, that carry at least one of `fields` - read from the list
// endpoint, which already filters by franchise and returns every tag field and
// series_id, newest-made first, through the viewer's visibility rules. The
// series split is made here, from that one list.
//
// The list is read again whenever the form switches media entry (Modify's own
// picker) and whenever either picker is focused, so a sibling saved since -
// on this page or another - is offered as it is now. And a pick reads that
// one media entry afresh before using it, so a replace or a comparison never
// uses tags from before the source's last save, whatever the list held.
//
// The comparison belongs to one scope - media type, franchise, series and the
// media entry being edited - and is dropped when any of them changes, or when
// the compared media entry is no longer among the sources.
import { useCallback, useEffect, useState } from "react";

import { endpoints } from "../api/endpoints";
import { getDisplayName } from "../lib/naming";

/** A tag field's value as its list of tags: a comma string or an array. */
export function splitTags(value) {
  const parts = Array.isArray(value) ? value : String(value || "").split(",");
  return parts.map((v) => String(v).trim()).filter(Boolean);
}

export default function useTagSources({
  mediaType,
  franchiseId,
  seriesId,
  entryId,
  fields,
  what = "genres & labels",
  onChange,
}) {
  const [entries, setEntries] = useState([]);
  const [message, setMessage] = useState("");
  const [reads, setReads] = useState(0);
  const scope = [mediaType, franchiseId || "", seriesId || "", entryId || ""].join("|");
  const [comparison, setComparison] = useState({ scope, entry: null });

  useEffect(() => {
    if (!franchiseId) return undefined;
    let cancelled = false;
    const qs = new URLSearchParams({ franchise_id: franchiseId }).toString();
    fetch(`${endpoints.resource(mediaType).list()}?${qs}`, { credentials: "include" })
      .then((res) => (res.ok ? res.json() : []))
      .then((list) => {
        if (!cancelled) setEntries(Array.isArray(list) ? list : []);
      })
      .catch(() => {
        /* best effort — the tags can still be picked by hand */
      });
    return () => {
      cancelled = true;
    };
  }, [mediaType, franchiseId, entryId, reads]);

  const refresh = useCallback(() => setReads((n) => n + 1), []);

  const tagCount = (entry) =>
    fields.reduce((n, key) => n + splitTags(entry[key]).length, 0);

  // A stale list from a franchise the form has since cleared is not offered.
  const sources = franchiseId
    ? entries.filter((e) => e.system_id !== entryId && tagCount(e) > 0)
    : [];
  const inSeries = seriesId ? sources.filter((e) => e.series_id === seriesId) : [];
  const elsewhere = seriesId ? sources.filter((e) => e.series_id !== seriesId) : sources;

  const compared =
    comparison.scope === scope &&
    comparison.entry &&
    sources.some((s) => s.system_id === comparison.entry.system_id)
      ? comparison.entry
      : null;

  // The media entry as it is stored now, or the listed copy when the read
  // fails.
  async function latest(listed) {
    try {
      const res = await fetch(endpoints.resource(mediaType).detail(listed.system_id), {
        credentials: "include",
      });
      if (res.ok) {
        const fresh = await res.json();
        if (fresh && fresh.system_id === listed.system_id) return fresh;
      }
    } catch {
      /* fall back to the listed copy */
    }
    return listed;
  }

  // REPLACES each of `fields` with the source's value, clearing a field the
  // source has empty. Nothing is saved until the form is.
  async function replaceFrom(id) {
    const listed = sources.find((s) => s.system_id === id);
    if (!listed) return;
    const entry = await latest(listed);
    for (const key of fields) onChange(key, splitTags(entry[key]).join(", "));
    setMessage(
      `Replaced ${what} with ${getDisplayName(entry, mediaType)}'s. Save to keep them.`,
    );
  }

  async function compareWith(id) {
    const listed = sources.find((s) => s.system_id === id);
    if (!listed) {
      setComparison({ scope, entry: null });
      return;
    }
    const entry = await latest(listed);
    setComparison({ scope, entry });
  }

  return {
    mediaType,
    seriesId,
    what,
    sources,
    inSeries,
    elsewhere,
    tagCount,
    message,
    compared,
    replaceFrom,
    compareWith,
    refresh,
  };
}
