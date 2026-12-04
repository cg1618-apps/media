// Builds the form patch applied when an admin auto-fills from an existing entry.
//
// Replaces six near-duplicate applyXAutofill functions that used to live in
// Add.jsx, each with its own hardcoded field list. The list now comes from the
// field registry (or the admin's configuration on /defaults), and the three
// special cases those functions had are preserved here.

import { getFieldMap } from "../config/formFields";
import { isBlankValue } from "./externalPick";
import { getDisplayName } from "./naming";

// An entity picker's id and its display-name partner land together or not at
// all, so a typed name with no id yet is not overwritten by another entity.
const LOOKUP_PAIRS = [
  ["franchise_id", "franchise_text"],
  ["series_id", "series_text"],
  ["collection_id", "collection_text"],
];

// A form value the admin has not filled: blank, an empty list, or still the
// type's starting default (a default is not something the admin chose).
function isUnfilled(value, fallback) {
  if (isBlankValue(value)) return true;
  if (Array.isArray(value) && value.length === 0) return true;
  return JSON.stringify(value) === JSON.stringify(fallback);
}

/**
 * The part of an auto-fill `patch` that lands on `form`: fill-only, like the
 * MAL pick (externalPick.js, blankOnlyPatch). A field takes the picked entry's
 * value only while it is unfilled, and a blank value in the picked entry never
 * clears anything - so what the admin already entered survives the pick.
 */
export function fillOnlyAutofillPatch(form, patch, defaults = {}) {
  const out = {};
  const paired = new Set();
  for (const [idKey, textKey] of LOOKUP_PAIRS) {
    if (!(idKey in patch)) continue;
    paired.add(idKey).add(textKey);
    if (isBlankValue(patch[idKey])) continue;
    if (isBlankValue(form[idKey]) && isBlankValue(form[textKey])) {
      out[idKey] = patch[idKey];
      out[textKey] = patch[textKey];
    }
  }
  for (const [key, value] of Object.entries(patch)) {
    if (paired.has(key)) continue;
    if (isUnfilled(value, defaults[key])) continue;
    if (isUnfilled(form[key], defaults[key])) out[key] = value;
  }
  return out;
}

/**
 * @param source     the existing entry the admin picked
 * @param type       media type slug
 * @param fieldKeys  which fields to copy (from autofillFields())
 * @param ctx        { allFranchises, allSeries, allCollections } for resolving
 *                   entity names,
 *                   plus { defaults } for fields that fall back rather than blank
 * @returns a partial form object to spread over current form state
 */
export function buildAutofillPatch(source, type, fieldKeys, ctx = {}) {
  const {
    allFranchises = [],
    allSeries = [],
    allCollections = [],
    defaults = {},
  } = ctx;
  const byKey = getFieldMap(type);
  const patch = {};

  for (const key of fieldKeys) {
    const meta = byKey[key];
    if (!meta || meta.autofillable === false) continue;

    // Entity pickers carry a display-name partner field that has to be
    // resolved alongside the id, or the ComboBox shows an empty box.
    if (meta.lookup === "franchise") {
      const f = allFranchises.find((x) => x.system_id === source.franchise_id);
      patch.franchise_id = source.franchise_id || null;
      patch.franchise_text = f ? getDisplayName(f, "franchise") : "";
      continue;
    }
    if (meta.lookup === "series") {
      const s = allSeries.find((x) => x.system_id === source.series_id);
      patch.series_id = source.series_id || null;
      patch.series_text = s ? getDisplayName(s, "series") : "";
      continue;
    }
    if (meta.lookup === "collection") {
      const c = allCollections.find(
        (x) => x.system_id === source.collection_id,
      );
      patch.collection_id = source.collection_id || null;
      patch.collection_text = c ? getDisplayName(c, "collection") : "";
      continue;
    }

    const value = source[key];

    // The DB stores a real boolean; the form's Yes/No select stores a string.
    if (meta.coerce === "tristate") {
      patch[key] = value === true ? "true" : value === false ? "false" : "";
      continue;
    }
    if (typeof meta.builtIn === "boolean") {
      patch[key] = Boolean(value);
      continue;
    }
    if (Array.isArray(meta.builtIn)) {
      // Link-backed array fields (comic.events) arrive from the API as the
      // comma-joined string the entry payload has always used, so split
      // rather than discard - otherwise auto-fill silently copies nothing.
      patch[key] = Array.isArray(value)
        ? value
        : typeof value === "string"
          ? value
              .split(",")
              .map((s) => s.trim())
              .filter(Boolean)
          : [];
      continue;
    }
    // A field whose blank form value is null (h-game's base game and its
    // multi-choice lists) keeps the source's value as it is: for those lists
    // null means "not recorded" and [] "none of these", and "" is neither.
    if (meta.builtIn === null) {
      patch[key] = value ?? null;
      continue;
    }
    // Most fields blank out when the source has no value. A few are marked to
    // fall back to the configured default instead, so auto-filling from an
    // entry with a gap doesn't wipe a deliberate default.
    if (!value && meta.autofillFallback === "default") {
      patch[key] = defaults[key] ?? "";
      continue;
    }
    patch[key] = value || "";
  }

  return patch;
}
