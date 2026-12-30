// Frontend: thin fetch wrappers for the note endpoints. The notes page reads
// its own structure from the backend registry, so there is no local config.
//
// These go through the shared client so cookies are sent and backend `detail`
// messages surface as Error messages. DELETE answers 204, which has no body,
// so it cannot use fetchJson.
import { buildUrl, fetchJson, jsonBody } from "../../api/client";
import { endpoints } from "../../api/endpoints";

const BASE = "/api/notes";

// 204 No Content: succeed without parsing a body.
const fetchNoContent = async (url, options = {}) => {
  const res = await fetch(url, { credentials: "include", ...options });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new Error(data?.detail || data?.message || res.statusText || "Request failed");
  }
  return null;
};

// `ownerId` is given for a game alone: it adds the sections that game defines
// for itself (`custom`).
export const fetchSections = (ownerType, ownerId) =>
  fetchJson(
    buildUrl(`${BASE}/sections`, {
      owner_type: ownerType,
      ...(ownerId ? { owner_id: ownerId } : {}),
    }),
  );

// The definitions of a game's own sections (專屬系統 Unique Systems), removed
// fields included, for the editor. The page draws from fetchSections.
const UNIQUE = "/api/game-note-sections";

export const fetchUniqueSections = (gameId) =>
  fetchJson(buildUrl(UNIQUE, { game_id: gameId }));

export const createUniqueSection = (gameId, definition) =>
  fetchJson(UNIQUE, { method: "POST", ...jsonBody({ game_id: gameId, ...definition }) });

export const updateUniqueSection = (id, definition) =>
  fetchJson(`${UNIQUE}/${id}`, { method: "PATCH", ...jsonBody(definition) });

export const reorderUniqueSections = (gameId, orderedIds) =>
  fetchJson(`${UNIQUE}/reorder`, {
    method: "PATCH",
    ...jsonBody({ game_id: gameId, ordered_ids: orderedIds }),
  });

// Takes the section's rows with it.
export const deleteUniqueSection = (id) =>
  fetchNoContent(`${UNIQUE}/${id}`, { method: "DELETE" });

// The values of one system_option category offered on this owner type, as
// strings in their sort order - the suggestions behind a section's
// `kind_category` (Song Type) or `link_text_category` (Song Source).
export const fetchOptionValues = async (category, ownerType) => {
  const rows = await fetchJson(
    buildUrl(`/api/options/${encodeURIComponent(category)}`, { scope: ownerType }),
  );
  return (rows || []).map((row) => row.value);
};

// A tag field's picker: its category's values, most-used first (every
// account's rows counted) - GET /api/notes/tag-values.
export const fetchTagValues = async (section, field) => {
  const rows = await fetchJson(buildUrl(`${BASE}/tag-values`, { section, field }));
  return (rows || []).map((row) => row.value);
};

export const fetchNotes = (ownerType, ownerId) =>
  fetchJson(buildUrl(BASE, { owner_type: ownerType, owner_id: ownerId }));

// One owner's memes, through the same /api/meme read the Memes section makes:
// an entry's detail page reads its series' and franchise's here, to show them
// after the entry's own. Memes are not notes - the `external` memes section's
// rows live in the meme table - so /api/notes never carries them.
export const fetchMemes = (ownerType, ownerId) =>
  fetchJson(endpoints.memes.byOwner(ownerType, ownerId));

export const createNote = (payload) =>
  fetchJson(BASE, { method: "POST", ...jsonBody(payload) });

export const updateNote = (id, payload) =>
  fetchJson(`${BASE}/${id}`, { method: "PATCH", ...jsonBody(payload) });

// Renumbers sort_index for one section of one owner. `orderedIds` must name
// exactly that section's notes - the endpoint answers 400 otherwise, which is
// what keeps a partial list from quietly renumbering half a section. A
// hierarchical section therefore sends its whole tree, flattened depth-first.
//
// `personal` names the kind renumbered in a `kind_choice` section, whose
// catalogue writer orders its personal and public rows apart; `orderedIds`
// is then exactly the caller's rows of that kind. Left out, the key is not
// sent, and the server reads the kind from the caller as in any other section.
export const reorderNotes = (ownerType, ownerId, section, orderedIds, personal) =>
  fetchJson(`${BASE}/reorder`, {
    method: "PATCH",
    ...jsonBody({
      owner_type: ownerType,
      owner_id: ownerId,
      section,
      ordered_ids: orderedIds,
      ...(personal === undefined ? {} : { personal }),
    }),
  });

// Switches one row of a `kind_choice` section between personal and public.
// Only a manage.catalog holder may, and only on a row it wrote; the row moves
// to the end of its new kind. Answers the row as the caller now reads it.
export const switchNoteKind = (id, personal) =>
  fetchJson(`${BASE}/${id}/kind`, { method: "PATCH", ...jsonBody({ personal }) });

// Renames one group of one section of one owner, `from` to `to`, in one
// write: every row the caller could edit that is filed under `from` is filed
// under `to` (onto an existing group, the two merge). Answers {renamed: n}.
export const renameGroup = (ownerType, ownerId, section, from, to) =>
  fetchJson(`${BASE}/rename-group`, {
    method: "POST",
    ...jsonBody({ owner_type: ownerType, owner_id: ownerId, section, from, to }),
  });

// The caller's own personal values on one catalogue row - `values` is
// {key: value | null}, each key a personal field's key or "status" for a
// section-level personal status. A null clears that value; a key not named is
// left alone. Answers the row as the caller now reads it.
export const markNote = (id, values) =>
  fetchJson(`${BASE}/${id}/mark`, { method: "PUT", ...jsonBody({ values }) });

// A new cycle of one owner for the caller: clears its own collected values on
// the rows that reset and every beaten. Answers {cleared: n}.
export const ngReset = (ownerType, ownerId) =>
  fetchJson(`${BASE}/ng-reset`, {
    method: "POST",
    ...jsonBody({ owner_type: ownerType, owner_id: ownerId }),
  });

export const deleteNote = (id) =>
  fetchNoContent(`${BASE}/${id}`, { method: "DELETE" });
