// Frontend: the single-entry Replace - the "Autofill" route - and what a page
// says about it.
//
// POST /api/data-control/replace/<type>/<id> answers 200 with
// {status: "success"} when every source answered, or {status: "warning",
// message} when the entry saved but a source failed or warned. Anything
// non-2xx is an error, with the server's `detail` when it sent one.
import { fetchJson } from "../api/client";
import { endpoints } from "../api/endpoints";

/** The message for a non-2xx answer: the server's detail when it is text. */
function errorMessage(res, body) {
  return typeof body?.detail === "string" && body.detail
    ? body.detail
    : `HTTP ${res.status}`;
}

/**
 * POSTs the single-entry Replace and reads its answer.
 * Resolves to { status: "success" | "warning" | "error", message }, plus the
 * server's `warnings` (one reason per source) on a warning; never rejects.
 */
export async function runAutofill(type, id) {
  try {
    const res = await fetch(endpoints.dataControl.replaceSingle(type, id), {
      method: "POST",
      credentials: "include",
    });
    const body = await res.json().catch(() => ({}));
    if (!res.ok) return { status: "error", message: errorMessage(res, body) };
    if (body?.status === "warning")
      return { status: "warning", message: body.message, warnings: body.warnings ?? [] };
    return { status: "success", message: body?.message };
  } catch {
    return { status: "error", message: "network error" };
  }
}

/**
 * Runs the single-entry Replace after a save and re-reads the entry.
 * Resolves to { entry, status, message }: `entry` is the re-read row, or null
 * when the Replace or the re-read failed, so the caller keeps what it has.
 */
export async function enrichEntry(type, id) {
  const result = await runAutofill(type, id);
  if (result.status === "error") return { entry: null, ...result };
  try {
    const fresh = await fetch(endpoints.resource(type).detail(id), {
      credentials: "include",
    });
    if (fresh.ok) return { entry: await fresh.json(), ...result };
  } catch {
    // Falls through to the error below.
  }
  return { entry: null, status: "error", message: "the entry could not be re-read" };
}

/**
 * The toast for an enrichEntry result: green `successMessage` on success, the
 * server's message in yellow on a warning, and a yellow "saved, but" on an
 * error - the save itself stands either way.
 */
export function showEnrichToast(showToast, result, successMessage) {
  if (result.status === "success") showToast("success", successMessage);
  else if (result.status === "warning") showToast("warning", result.message);
  else showToast("warning", autofillFailedMessage(result.message));
}

/** The one wording for a save that stood and an Autofill that failed. */
export function autofillFailedMessage(message) {
  return `Saved, but autofill failed: ${message} - run Autofill later.`;
}

/**
 * An entity's Autofill (character, person, studio): POST
 * /api/<kind>/<id>/autofill, whose 200 body is the entity plus
 * `autofill_warnings` - one reason per source that failed. Resolves to
 * { entity, status: "success" | "warning" | "error", message }; never
 * rejects. `entity` is null on an error, so the caller keeps what it has.
 */
export async function runEntityAutofill(kind, id) {
  try {
    const entity = await fetchJson(endpoints[kind].autofill(id), { method: "POST" });
    const warnings = entity?.autofill_warnings ?? [];
    if (warnings.length) return { entity, status: "warning", message: warnings.join("; ") };
    return { entity, status: "success" };
  } catch (err) {
    return { entity: null, status: "error", message: err.message || "network error" };
  }
}

/**
 * The toast for an entity save, with or without its autofill (`result` from
 * runEntityAutofill above, null for a plain Save): green when
 * everything went through, yellow when the save stood and a source did not.
 */
export function showEntitySaveToast(showToast, label, result) {
  if (!result) showToast("success", `${label} updated.`);
  else if (result.status === "success") showToast("success", `${label} updated and autofilled.`);
  else if (result.status === "warning") showToast("warning", `${label} saved, but: ${result.message}`);
  else showToast("warning", autofillFailedMessage(result.message));
}

// The ids each entity's Autofill fetches by (derived by the save from the
// links): an entity holding none has no source, and its Autofill is a 422.
const ENTITY_SOURCE_IDS = {
  person: ["mal_id", "imdb_id"],
  character: ["mal_id"],
  // A page link carries only a slug, which Autofill looks the id up by.
  studio: ["mal_id", "igdb_id", "igdb_link"],
  publisher: ["igdb_id", "igdb_link"],
};

/** Whether the saved entity has a source link its Autofill can fetch from. */
export function hasEntitySource(kind, entity) {
  return (ENTITY_SOURCE_IDS[kind] || []).some((key) => entity?.[key] != null);
}

/**
 * The Add page's Autofill after an entity save - run on the record the POST
 * answered with, a record that already existed included. Null, with nothing
 * fetched, when it has no source link.
 */
export async function autofillAfterAdd(kind, entity) {
  if (!hasEntitySource(kind, entity)) return null;
  return runEntityAutofill(kind, entity.system_id);
}

/** The Add page's toast for an entity save and its Autofill (null: none ran). */
export function showEntityAddToast(showToast, label, result) {
  if (!result || result.status === "success")
    showToast("success", `${label} appended successfully.`);
  else if (result.status === "warning")
    showToast("warning", `${label} appended, but: ${result.message}`);
  else showToast("warning", autofillFailedMessage(result.message));
}
