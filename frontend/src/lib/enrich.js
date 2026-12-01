// Frontend: the single-entry Replace - the "Autofill" route - and what a page
// says about it.
//
// POST /api/data-control/replace/<type>/<id> answers 200 with
// {status: "success"} when every source answered, or {status: "warning",
// message} when the entry saved but a source failed or warned. Anything
// non-2xx is an error, with the server's `detail` when it sent one.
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
  else
    showToast(
      "warning",
      `Saved, but autofill failed: ${result.message} - run Autofill later.`,
    );
}
