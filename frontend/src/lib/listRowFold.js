// Frontend: folding a saved list row into the media entry a page holds.
//
// PUT /api/me/list answers with the caller's row only, so a page folds it into
// the entry it already holds. Two things the row cannot carry follow from it:
//
//   - anime's cumulative count (`cum_ep_fin`, ep_previous + ep_fin) is a field
//     the media entry's response computes, so the fold recomputes it - the
//     count changes the moment episodes finished do;
//   - a save that carried the counter to its total finishes the row, and for
//     an editor the work as well (Finished Airing / 完結), which only the media
//     entry knows - so a finishing save is the cue to re-read it
//     (`finishedBySave`, `refreshAfterListSave`).
import { fetchJson } from "../api/client";
import { justCompleted } from "./progressToast";

/** The entry with the saved row folded in, and its derived counts recomputed. */
export function foldListRow(entry, saved) {
  const next = { ...entry, ...(saved || {}) };
  if ("ep_previous" in next || "cum_ep_fin" in next) {
    next.cum_ep_fin = (Number(next.ep_previous) || 0) + (Number(next.ep_fin) || 0);
  }
  return next;
}

/**
 * True when this save finished the row by count: the answer is Completed, the
 * row was not, and the save did not name a status of its own.
 */
export function finishedBySave(before, saved, sent, statusField) {
  if (sent && statusField && statusField in sent) return false;
  return justCompleted(before, saved);
}

/**
 * After a list save: the type's cached media entries are marked stale, so the
 * next detail page to open reads the saved row - without refetching one that
 * is open, whose page folds the answer in itself and would otherwise flicker
 * back between quick steps. When the save finished the row, the type's
 * library lists refetch too: the work's status may have changed with it.
 */
export function refreshAfterListSave(queryClient, type, finished) {
  queryClient.invalidateQueries({ queryKey: ["media-item", type], refetchType: "none" });
  if (finished) queryClient.invalidateQueries({ queryKey: ["media-list", type] });
}

/**
 * For a page that holds its rows in local state (the seasonal pages): settle
 * one progress save and answer the updater for its row - the saved row folded
 * in, over the media entry re-read from `entryUrl` when the save finished it.
 */
export async function settleListSave(queryClient, type, before, saved, entryUrl) {
  const finished = justCompleted(before, saved);
  refreshAfterListSave(queryClient, type, finished);
  const fresh = finished ? await fetchJson(entryUrl) : null;
  return (row) => foldListRow(fresh ? { ...row, ...fresh } : row, saved);
}
