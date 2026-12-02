// Display-name resolution and name-field helpers.

import { NAMING_CONFIGS } from "../config/namingConfigs";
import { showsField } from "./hComicRegion";

export function cleanString(str) {
  if (!str) return "";
  return str
    .toLowerCase()
    .replace(/[\s\-:;,.'"!?()[\]{}<>~`+*&^%$#@!\\/|]/g, "");
}

// The type key -> name-column prefix, for the types whose key is not their
// prefix. h-comic has a chain of its own below; h-game follows the generic
// one, CN -> EN -> Alt -> Roman -> JP, which is HGameResponse.display_name's.
const NAME_PREFIX = {
  "anime-movie": "anime_movie",
  "tv-show": "tv",
  "h-game": "h_game",
};

function namePrefix(type) {
  return NAME_PREFIX[type] || type;
}

// The grouping tiers above an entry. A franchise or collection may have no
// name, so it reads as "Unknown Title" (series: "Unknown Series"). An entry
// has no placeholder: every entry has at least one name - the server refuses
// a write without one - so a nameless entry type reads as "", which only a
// form's empty draft can produce.
const GROUP_TYPES = new Set(["franchise", "collection"]);

export function getDisplayName(item, type) {
  if (!item) return "";
  const prefix = namePrefix(type);
  if (type === "series") {
    return (
      item.series_name_cn ||
      item.series_name_en ||
      item.series_name_alt ||
      "Unknown Series"
    );
  }
  // EN first, matching Comic.display_name on the backend: Western comics are
  // known by their English titles. Every other type here leads with CN. The
  // naming card (NAMING_CONFIGS) still lists comic's names CN first.
  if (type === "comic") {
    return (
      item.comic_name_en ||
      item.comic_name_cn ||
      item.comic_name_alt ||
      ""
    );
  }
  // HComicResponse.display_name's chain: CN, EN, Alt, then the region's own
  // name. The key is hyphenated, so the generic prefix below cannot reach it.
  if (type === "h-comic") {
    return (
      item.h_comic_name_cn ||
      item.h_comic_name_en ||
      item.h_comic_name_alt ||
      item.h_comic_name_jp ||
      item.h_comic_name_kr ||
      ""
    );
  }
  return (
    item[`${prefix}_name_cn`] ||
    item[`${prefix}_name_en`] ||
    item[`${prefix}_name_alt`] ||
    item[`${prefix}_name_roman`] ||
    item[`${prefix}_name_jp`] ||
    (GROUP_TYPES.has(type) ? "Unknown Title" : "")
  );
}

// Each entry type's label as the server's refusal spells it (spec.label in
// app/registry.py).
const ENTRY_LABELS = {
  anime: "Anime",
  "anime-movie": "Anime Movie",
  movie: "Movie",
  "tv-show": "TV Show",
  cartoon: "Cartoon",
  manga: "Manga",
  book: "Book",
  comic: "Comic",
  game: "Game",
  "h-comic": "H-Comic",
  hentai: "Hentai",
  "h-game": "H-Game",
};

/**
 * Whether an entry form holds at least one name: any of the type's name
 * columns (NAMING_CONFIGS) not blank once trimmed. The server refuses a
 * write without one (the router factory's _check_names); this is the same
 * rule, checked before sending so the form never makes the round trip.
 */
export function entryHasName(form, type) {
  return (NAMING_CONFIGS[type] || []).some(
    (field) => typeof form?.[field] === "string" && form[field].trim(),
  );
}

/** The refusal for an entry without a name, worded as the server's 422. */
export function entryNameRefusal(type) {
  const label = ENTRY_LABELS[type] || type;
  const article = /^[AEIOU]/.test(label) || label.startsWith("H-") ? "An" : "A";
  return `${article} ${label} entry needs at least one name.`;
}

const NAMING_LABELS = {
  cn: "Chinese",
  en: "English",
  jp: "Japanese",
  kr: "Korean",
  roman: "Romaji",
  alt: "Alternative",
};

export function getNamingFields(item, type) {
  let fields = NAMING_CONFIGS[type] || [];
  // An h-comic shows the name of its own region only (JP or KR).
  if (type === "h-comic") {
    fields = fields.filter((field) => showsField(item?.region, field));
  }
  return fields.map((field) => {
    const suffix = field.split("_").pop();
    return {
      label: NAMING_LABELS[suffix] || field,
      value: item?.[field],
    };
  });
}

export function getSortName(item, type) {
  if (!item) return "";
  const prefix = namePrefix(type);
  if (type === "series") {
    return (
      item.series_name_en || item.series_name_cn || item.series_name_alt || ""
    );
  }
  if (type === "h-comic") {
    return (
      item.h_comic_name_en ||
      item.h_comic_name_cn ||
      item.h_comic_name_alt ||
      item.h_comic_name_jp ||
      item.h_comic_name_kr ||
      ""
    );
  }
  return (
    item[`${prefix}_name_en`] ||
    item[`${prefix}_name_roman`] ||
    item[`${prefix}_name_cn`] ||
    item[`${prefix}_name_alt`] ||
    item[`${prefix}_name_jp`] ||
    ""
  );
}

// Shorten a name from the middle instead of the end: "beginning…end" keeps the
// tail, which is where a sequel's season or part number lives - the very piece
// a plain end-truncation ("beginning middle…") throws away.
export function middleTruncate(name, max) {
  const text = String(name ?? "");
  if (max <= 1 || text.length <= max) return text;
  const keep = max - 1; // the ellipsis costs one character
  const head = Math.ceil(keep / 2);
  const tail = keep - head;
  return `${text.slice(0, head).trimEnd()}…${tail ? text.slice(-tail).trimStart() : ""}`;
}

// Studio names. Unlike the media types above, whose fallback chain is fixed
// per type, a studio picks its own display field - display_name_field is
// data. This mirrors Studio.display_name on the backend; change both or
// neither.
export const STUDIO_NAME_FIELDS = [
  { key: "en", label: "English", field: "name_en" },
  { key: "cn", label: "Chinese", field: "name_cn" },
  { key: "jp", label: "Japanese", field: "name_jp" },
  { key: "alt", label: "Alternative", field: "name_alt" },
];

// A person carries the same four name columns and the same display_name_field
// choice as a studio, so the field list is shared rather than copied.
export const PERSON_NAME_FIELDS = STUDIO_NAME_FIELDS;

// A seiyuu's default order (Person.display_name on the backend): known by
// their Chinese name, then the Japanese one.
const SEIYUU_DEFAULT_ORDER = ["cn", "jp", "en", "alt"].map((key) =>
  STUDIO_NAME_FIELDS.find((f) => f.key === key),
);

/** Whether a person holds the seiyuu role in any scope. */
export function isSeiyuu(person) {
  return (person?.roles || []).some((r) => r.role === "seiyuu");
}

/**
 * The name to show for an entity that picks its own display field.
 *
 * Mirrors the `display_name` property Studio and Person carry on the
 * backend: the chosen field wins, and an empty or unset choice falls through
 * `order` - en -> cn -> jp -> alt, or a seiyuu's cn -> jp -> en -> alt. One
 * function for both, because two copies of a fallback chain drift.
 *
 * Both responses already carry a server-computed `display_name`; this exists
 * for the places that hold a form's draft rather than a response - a name
 * being typed has no display_name yet.
 */
function displayEntityName(entity, order = STUDIO_NAME_FIELDS) {
  if (!entity) return "";
  const chosen = STUDIO_NAME_FIELDS.find(
    (f) => f.key === entity.display_name_field,
  );
  if (chosen && entity[chosen.field]?.trim()) return entity[chosen.field].trim();
  for (const { field } of order) {
    if (entity[field]?.trim()) return entity[field].trim();
  }
  return "";
}

export function displayStudioName(studio) {
  return displayEntityName(studio);
}

/** A person's name; a seiyuu (any `roles` row with role seiyuu) defaults CN-first. */
export function displayPersonName(person) {
  return displayEntityName(person, isSeiyuu(person) ? SEIYUU_DEFAULT_ORDER : STUDIO_NAME_FIELDS);
}

// Titles collate as English, whatever the browser's language. localeCompare
// with no locale uses the browser's, and zh-TW's puts Han characters ahead of
// Latin - so a CN-only title would sort before every English one. With "en",
// Latin titles come first and a CJK-only one after them; numeric so "Item 2"
// precedes "Item 10".
const TITLE_COLLATOR = new Intl.Collator("en", { numeric: true });

/** Comparator for two sort names (getSortName / entitySortName). */
export function compareTitles(a, b) {
  return TITLE_COLLATOR.compare(a || "", b || "");
}

/**
 * The sort name of a studio, publisher, person or character: English first,
 * then the name chosen for display.
 */
export function entitySortName(item) {
  if (!item) return "";
  return item.name_en || item.display_name || "";
}
