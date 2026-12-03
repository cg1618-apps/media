// The Alias Review page's pure helpers: which categories a value of each
// kind may land in, how the pending list is grouped, and how an action's
// preview reads in its confirm dialog.
import {
  ALIAS_CATEGORIES,
  ALL_SOURCE,
  SOURCE_LABELS,
  aliasSourcesFor,
  typesLabel,
} from "../components/forms/AliasPicker";

export { SOURCE_LABELS };

// Mirrors KIND_ONLY_CATEGORIES in app/utils/source_fields.py: a mode or a
// platform lands in its own category and no other.
const KIND_ONLY_CATEGORIES = {
  mode: ["Game Mode"],
  platform: ["Game Platform"],
};

const RESERVED = new Set(Object.values(KIND_ONLY_CATEGORIES).flat());

/**
 * The alias categories a source value of `kind` may be mapped into; with a
 * `source`, only those that take it (an IGDB value never lands in Genre
 * Main, a MAL one never in a game category).
 */
export function categoriesForKind(kind, source) {
  const categories =
    KIND_ONLY_CATEGORIES[kind] ?? ALIAS_CATEGORIES.filter((c) => !RESERVED.has(c));
  return source ? categories.filter((c) => aliasSourcesFor(c).includes(source)) : categories;
}

/**
 * The sources a Map or New option of a `source` value may write into
 * `category`: All first, which is the default, then the value's own source,
 * each only where the category takes it.
 */
export function reviewSourcesFor(category, source) {
  const allowed = aliasSourcesFor(category);
  return [ALL_SOURCE, source].filter((s, i, list) => allowed.includes(s) && list.indexOf(s) === i);
}

/**
 * The category a review form starts at: a mode's or a platform's own; a
 * game's genre or theme in Game Genre or Game Theme; any other type's in
 * Genre Main, where MAL's and TMDB's values land on first review.
 */
export function defaultCategory(kind, mediaTypes) {
  if (KIND_ONLY_CATEGORIES[kind]) return KIND_ONLY_CATEGORIES[kind][0];
  const types = mediaTypes || [];
  if (types.length && types.every((t) => t === "game")) {
    return kind === "theme" ? "Game Theme" : "Game Genre";
  }
  return "Genre Main";
}


/**
 * The pending list as sections, one per (source, kind), in the order the API
 * serves it: `[{ key, source, kind, label, values: [...] }]`.
 */
export function pendingSections(pending) {
  const sections = new Map();
  for (const group of pending || []) {
    const key = `${group.source}:${group.kind}`;
    if (!sections.has(key)) {
      sections.set(key, {
        key,
        source: group.source,
        kind: group.kind,
        label: `${SOURCE_LABELS[group.source] ?? group.source} ${group.kind}`,
        values: [],
      });
    }
    sections.get(key).values.push(group);
  }
  return [...sections.values()];
}

const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

/**
 * The confirm dialog's lines for a map, new option or block preview. A block
 * is the one with no `kind`: it is per value, whatever kind it comes as.
 */
export function previewLines(preview) {
  if (!preview) return [];
  const isBlock = !preview.kind;
  const lines = [];
  if (preview.new_option_scopes?.length) {
    const option = preview.options?.[0];
    lines.push(
      `${option.category} ${option.value} is created, offered on ${preview.new_option_scopes.join(", ")}.`,
    );
  }
  for (const addition of preview.scope_additions || []) {
    lines.push(
      `${addition.category} ${addition.value} is also offered on ${addition.media_types.join(", ")}.`,
    );
  }
  if (!isBlock) {
    lines.push(
      `${plural(preview.tags_added, "tag is", "tags are")} added to ${plural(
        preview.entries,
        "entry",
        "entries",
      )}.`,
    );
  } else {
    lines.push(
      `${plural(preview.tags_removed, "tag", "tags")} an alias gave ${
        preview.tags_removed === 1 ? "is" : "are"
      } removed from ${plural(preview.entries, "entry", "entries")}.`,
    );
  }
  for (const change of preview.alias_changes || []) {
    lines.push(
      change.deleted
        ? `The alias to ${change.category} ${change.option_value} is deleted.`
        : `The alias to ${change.category} ${change.option_value} covers ${typesLabel(
            change.to_types,
          )}.`,
    );
  }
  return lines;
}
