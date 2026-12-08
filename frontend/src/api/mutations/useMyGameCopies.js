// Frontend: the caller's own copies of one game or h-game.
//
// A copy is a purchase record and belongs to the account that saves it, so
// the detail page's Copies section writes the whole list through PUT /api/me/copies/{id}
// under self.list, not through the catalogue form. The server answers with the
// caller's copies as stored. Reads serve the same rows as the entry's
// `copies` (and the `ownership` derived from them), so the entry's cached
// detail is what is refreshed after a save.
import { useMutation, useQueryClient } from "@tanstack/react-query";

import { fetchJson, jsonBody } from "../client";
import { endpoints } from "../endpoints";

/** `{ ownerType, mediaId, copies }` → `{ media_id, copies }`. */
export function useSaveMyGameCopies() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ mediaId, copies }) =>
      fetchJson(endpoints.me.copies(mediaId), {
        method: "PUT",
        ...jsonBody({ copies }),
      }),
    // The detail query is keyed by the URL's public id, not the system_id
    // saved here, so every cached entry of the type is refreshed; the lists
    // too, since their ownership filter reads the caller's copies.
    onSuccess: (_saved, { ownerType }) =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: ["media-item", ownerType] }),
        queryClient.invalidateQueries({ queryKey: ["media-list", ownerType] }),
      ]),
  });
}
