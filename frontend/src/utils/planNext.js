// Frontend: Plan page bucket resolution, mirroring app/services/domain/size_group.py.
//
// For most media types a bucket is a standing property of a franchise or series,
// stored as two maps keyed by media type: size_group_derived (written by
// Calculate) and size_group_manual (written by the admin). Manual wins per key.
//
// Comic, manga and book are different: they group by a column on the entry
// itself and never inherit. Game and h-game are different again: they group
// by the plan row's own platform_group, which the caller picks. An anime
// media entry is sized by its own episode total and never inherits: a Movie
// is "movie", a TV anime or an ONA of 6+ episodes is banded by its total, and
// everything else is "other". The manga, book and anime airing vocabularies
// are frontend-only - the Python side covers derived size buckets and the
// platform groups, which these are not.

import { PLATFORM_GROUP_TYPES, planNextGroups } from "../config/planNextGroups";
import { compareTitles } from "../lib/naming";

// Upper bound of each band, in vocabulary order. Only comic and anime media
// entries are banded here - every other type inherits its bucket rather than
// computing one client-side. Hand-maintained copies of SIZE_THRESHOLDS in
// app/utils/plan_next_kinds.py - keep them in sync by hand.
const COMIC_BANDS = [
  [3, "1_3"],
  [10, "4_10"],
  [null, "11_plus"],
];

export function effectiveBucket(derived, manual, mediaType) {
  if (manual && manual[mediaType]) return manual[mediaType];
  if (derived && derived[mediaType]) return derived[mediaType];
  return null;
}

function comicBucket(issueTotal) {
  if (!issueTotal || issueTotal <= 0) return null;
  for (const [upper, key] of COMIC_BANDS) {
    if (upper === null || issueTotal <= upper) return key;
  }
  return null;
}

function groupBucket(group, mediaType) {
  if (!group) return null;
  return effectiveBucket(
    group.size_group_derived,
    group.size_group_manual,
    mediaType,
  );
}

// Categorical self-grouping: the entry's own column value IS the bucket key,
// with no band arithmetic. Anything outside the tab's vocabulary (including
// null) falls through to `fallback` - "其他" for book, which owns a real
// 其他 key, and null for manga, whose empties belong in the trailing group.
function selfBucket(mediaType, value, fallback = null) {
  const keys = planNextGroups(mediaType).map((g) => g.key);
  return keys.includes(value) ? value : fallback;
}

function inheritedBucket(mediaType, series, franchise) {
  return groupBucket(series, mediaType) ?? groupBucket(franchise, mediaType);
}

// Anime's bands by value: up to 12 is 12 EP, from 30 is 30+ EP, and anything
// between - 12.5 and 29.5 included - is 24 EP.
function animeBand(epTotal) {
  if (!epTotal || epTotal <= 0) return null;
  if (epTotal <= 12) return "12ep";
  if (epTotal < 30) return "24ep";
  return "30ep_plus";
}

// Whether an anime media entry is a season: a TV anime, or an ONA of 6+
// episodes, never one numbered as a special episode. The same test as
// anime_counts_toward_size in app/services/domain/size_group.py, which
// decides what a series' or franchise's size sums.
function animeCountsTowardSize({ airing_type, ep_total, ep_special }) {
  if (ep_special) return false;
  if (airing_type === "TV") return true;
  return airing_type === "ONA" && (ep_total || 0) >= 6;
}

// An anime media entry's group is its own, never its series' or franchise's:
// a Movie is "movie"; a season is banded by its own episode total; an OVA,
// OAD, Special, shorter ONA and a row with no airing type are "other". A TV
// anime whose total is unknown is 12 EP.
function animeEntryBucket(entry) {
  if (!entry) return "other";
  if (entry.airing_type === "Movie") return "movie";
  if (!animeCountsTowardSize(entry)) return "other";
  return animeBand(entry.ep_total) ?? (entry.airing_type === "TV" ? "12ep" : "other");
}

// An entry's bucket is never stored. Comic, manga and book resolve it from
// their own column instead of inheriting it, because each has a grouping of
// its own that says more than its franchise's size would: comic by issue
// count, manga by serialization status, book by type. Anime reads its own
// airing type and episode total. `selfValue` carries whichever column the
// type reads (the media entry itself for anime, the plan row's
// platform_group for game and h-game). Every other type inherits: series
// first, then franchise.
export function entryBucket(mediaType, selfValue, series, franchise) {
  if (mediaType === "comic") return comicBucket(selfValue);
  if (mediaType === "manga") return selfBucket("manga", selfValue);
  if (mediaType === "book") return selfBucket("book", selfValue, "其他");
  if (PLATFORM_GROUP_TYPES.includes(mediaType)) return selfBucket(mediaType, selfValue);
  if (mediaType === "anime") return animeEntryBucket(selfValue);
  return inheritedBucket(mediaType, series, franchise);
}

// A series- or franchise-scope row's bucket: the group's own size. An anime
// group that has none is filed under "other" with the unsized airing types;
// any other type's lands in the trailing ungrouped pile. A comic series row
// reads its series' size group, not an issue total of its own: only a comic
// media entry is banded by its own total.
export function groupRowBucket(mediaType, series, franchise) {
  if (mediaType === "anime") return inheritedBucket("anime", series, franchise) ?? "other";
  if (mediaType === "comic") return inheritedBucket("comic", series, franchise);
  return entryBucket(mediaType, null, series, franchise);
}

// Buckets in vocabulary order, always all of them so an empty band still
// renders its heading, plus a trailing ungrouped pile.
export function groupByBucket(rows, mediaType) {
  const grouped = {};
  for (const { key } of planNextGroups(mediaType)) grouped[key] = [];
  grouped.ungrouped = [];
  for (const row of rows) {
    const key = row.bucket && row.bucket in grouped ? row.bucket : "ungrouped";
    grouped[key].push(row);
  }
  return grouped;
}

/** Two plan rows by their target's title: the server's sort name (the sort
 * order, EN first), the shown name when a row has none. */
export function comparePlanRowTitles(a, b) {
  return compareTitles(a.sort_name ?? a.display_name, b.sort_name ?? b.display_name);
}
