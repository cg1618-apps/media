// Frontend: the collection, franchise and series a form's save creates for it.
//
// When an Add or Modify form names a collection, franchise or series that does
// not exist, the save offers to create it (useGroupQuickCreate). The names it
// offers are the record's own: a franchise and a series each take every name
// the media entry has - EN, CN, Roman, JP and Alt. Before offering, it asks
// the server which existing groups share one of those names
// (groupMatchBody), keeping only the franchises of the new one's family
// (franchiseMatchesOfFamily) and the series under its franchise
// (seriesMatchesUnder). The owner may edit the names in the
// confirmation before anything is written, and may give the franchise more
// franchise types than the one the entry's media type implies - only types
// of the same family, since the server refuses a franchise_type that spans
// two (FRANCHISE_FAMILY_FOR_TYPE).
import { FRANCHISE_FAMILY_FOR_TYPE, RESTRICTED_FAMILY, inFranchiseFamily } from "./gatedTypes";

// Every name a franchise and a series carry, in the order the forms show them.
export const GROUP_NAME_KEYS = ["en", "cn", "roman", "jp", "alt"];

/**
 * The `{ en, cn, roman, jp, alt }` names a group is filled from: `form`'s
 * `<prefix>_name_<key>` for each of `keys`, "" for every other key and for a
 * name the entry does not have.
 */
export function entryGroupNames(form, prefix, keys = GROUP_NAME_KEYS) {
  return Object.fromEntries(
    GROUP_NAME_KEYS.map((key) => [
      key,
      keys.includes(key) ? form?.[`${prefix}_name_${key}`] || "" : "",
    ])
  );
}

/** Whether at least one of `names` holds more than whitespace. */
export function hasAnyName(names) {
  return GROUP_NAME_KEYS.some((key) => (names?.[key] || "").trim());
}

// Each name as the create body carries it: trimmed, and null when blank.
function namesBody(kind, names) {
  return Object.fromEntries(
    GROUP_NAME_KEYS.map((key) => [`${kind}_name_${key}`, (names?.[key] || "").trim() || null])
  );
}

/** The POST /api/franchise/ body for `names` and `types`. */
export function franchiseCreateBody(names, types) {
  return {
    ...namesBody("franchise", names),
    franchise_type: types.length ? types.join(", ") : null,
  };
}

/** The POST /api/collection/ body for `names`. */
export function collectionCreateBody(names) {
  return namesBody("collection", names);
}

/**
 * The POST /api/<kind>/name-matches body for `names`: each non-blank name
 * under its `<kind>_name_<key>` column.
 */
export function groupMatchBody(kind, names) {
  return {
    names: Object.fromEntries(
      GROUP_NAME_KEYS.map((key) => [`${kind}_name_${key}`, (names?.[key] || "").trim()]).filter(
        ([, value]) => value
      )
    ),
  };
}

/**
 * The franchise matches a new franchise implying `type` may be swapped for:
 * those of its family. With no implied type (the Series tab's franchise),
 * every match.
 */
export function franchiseMatchesOfFamily(matches, type) {
  if (!type) return matches;
  const family = FRANCHISE_FAMILY_FOR_TYPE[type] ?? null;
  return matches.filter(
    (m) =>
      (inFranchiseFamily(m.franchise_type, RESTRICTED_FAMILY) ? RESTRICTED_FAMILY : null) === family
  );
}

/** The series matches under the franchise `franchiseId`; none without one. */
export function seriesMatchesUnder(matches, franchiseId) {
  if (!franchiseId) return [];
  return matches.filter(
    (m) => m.franchise_id != null && String(m.franchise_id) === String(franchiseId)
  );
}

/** The POST /api/series/ body for `names`, under `franchiseId`. */
export function seriesCreateBody(franchiseId, names) {
  return { franchise_id: franchiseId, ...namesBody("series", names) };
}

/**
 * The franchise types the confirmation offers: those of `visibleTypes` in the
 * same family as `anchor` (the implied type), in vocabulary order.
 */
export function offeredFranchiseTypes(visibleTypes, anchor) {
  const family = FRANCHISE_FAMILY_FOR_TYPE[anchor] ?? null;
  return visibleTypes.filter((t) => (FRANCHISE_FAMILY_FOR_TYPE[t] ?? null) === family);
}

/** `types` in the order `vocabulary` lists them, any it does not list last. */
export function orderTypes(types, vocabulary) {
  const rank = (t) => {
    const i = vocabulary.indexOf(t);
    return i === -1 ? vocabulary.length : i;
  };
  return [...new Set(types)].sort((a, b) => rank(a) - rank(b));
}
