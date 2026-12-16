// Frontend: the one request of an Add or Modify save (D5).
//
// A media entry's Add (POST) and Modify (PUT) carry, beside the record's own
// columns, everything else the form saves - credits and tags, the cast, the
// cover picked before the media entry existed, the 待補充 mark and the
// content labels - and the server writes all of it in one commit, the labels
// last. A collection's, franchise's or series' save carries its rating, mark
// and labels; a studio's, publisher's, person's or character's its rating and
// image. None of these is written before or after the request; the data
// completeness marks and Autofill stay steps of their own after it.
import { entryLabelKeys, groupLabelKeys } from "../components/forms/ContentLabelPicker";
import { castSavePayload } from "./castSave";
import { buildCreditsPayload } from "./payloads";
import { ownerTypeLabel } from "../config/mediaRegistry";

/** The 待補充 mark as a save sends it, or undefined to leave it alone. */
function needsWorkPayload(needsWork) {
  if (!needsWork) return undefined;
  return needsWork.flagged
    ? { flagged: true, note: (needsWork.note || "").trim() || null }
    : { flagged: false };
}

/**
 * A media entry's save body: `payload` (its columns) plus the form's credits
 * and tags, `cast` (left out when undefined), the cover picked before the
 * media entry existed, `needsWork` (left out when undefined) and the content
 * labels (left out when `contentLabels` is undefined).
 */
export function entrySaveBody(mediaType, payload, form, { cast, contentLabels, needsWork } = {}) {
  const { credits, tags } = buildCreditsPayload(mediaType, form);
  const body = { ...payload, credits, tags };
  if (cast !== undefined) body.cast = castSavePayload(cast);
  if (form?.pending_image_id) body.cover_image_id = form.pending_image_id;
  const mark = needsWorkPayload(needsWork);
  if (mark) body.needs_work = mark;
  if (contentLabels !== undefined) {
    body.content_labels = entryLabelKeys(mediaType, contentLabels);
  }
  return body;
}

/** The note section keys a game or h-game marks Not needed, as its form holds them. */
export function notNeededSections(entry) {
  return Object.keys(entry?.note_section_marks || {}).sort();
}

/**
 * The marked sections a Modify save sends: the whole set when the form
 * changed it, else undefined (the server leaves the marks alone), so a save
 * that never touched them cannot undo a mark cleared elsewhere meanwhile.
 */
export function notNeededToSave(form, entry) {
  const next = [...(form.not_needed_sections ?? [])].sort();
  const same = next.join(",") === notNeededSections(entry).join(",");
  return same ? undefined : next;
}

/**
 * A collection's, franchise's or series' save body: `payload` plus the
 * editor's `rating` ({my_rating?, expectation?}, left out when empty), the
 * mark and the labels. `franchiseType` is the franchise_type a franchise's
 * save writes, whose gated labels stay.
 */
export function groupSaveBody(kind, payload, { rating, needsWork, contentLabels, franchiseType } = {}) {
  const body = { ...payload };
  if (rating && Object.keys(rating).length) body.rating = rating;
  const mark = needsWorkPayload(needsWork);
  if (mark) body.needs_work = mark;
  if (contentLabels !== undefined) {
    body.content_labels = groupLabelKeys(kind, contentLabels, franchiseType);
  }
  return body;
}

/** A studio's, publisher's, person's or character's save body. */
export function entitySaveBody(payload, { rating, imageId } = {}) {
  const body = { ...payload };
  if (rating && Object.keys(rating).length) body.rating = rating;
  if (imageId) body.image_id = imageId;
  return body;
}

/** The one toast wording every type's Add and Modify answers with (P1). */
export function saveToast(mediaType, kind) {
  const label = ownerTypeLabel(mediaType);
  if (kind === "added") return `${label} added successfully.`;
  if (kind === "enriched") return `${label} updated and enriched successfully.`;
  return `${label} updated successfully.`;
}

/** Whether a media entry's form names no franchise, picked or typed (R1). */
export function franchiseMissing(form) {
  return !form?.franchise_id && !(form?.franchise_text || "").trim();
}
