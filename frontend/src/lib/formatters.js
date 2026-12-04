// Misc display/data helpers: length, release, progress, ratings, options, type parsing.
import { animeSeasonYear, formatReleaseDate } from "./releaseDate";
import { arcProgressView, effectiveProgressDisplay } from "./bookUnits";
import { byAppearances, usageCounts } from "./suggestionOrder";

// The Bahamut row lives in `sources` (kind "access", bucket "main") rather
// than the old boolean-plus-URL column pair the entry table used to carry.
// The ONE place that predicate is written - MediaCard, DashboardCard and the
// library configs all call this rather than re-deriving it.
//
// A main row cites its vocabulary value by `option_id`, which survives an
// admin renaming "Bahamut" to anything else, so that is what a caller holding
// the Platform option id should match on. The name match is the fallback:
// for a caller with no options bag to hand, and for a row whose option was
// deleted out from under it.
export const BAHAMUT_VALUE = "動畫瘋";

export function getBahaRow(entry, bahamutOptionId) {
  const rows = (entry.sources || []).filter(
    (s) => s.kind === "access" && s.bucket === "main",
  );
  if (bahamutOptionId) {
    const byId = rows.find((s) => s.option_id === bahamutOptionId);
    if (byId) return byId;
  }
  return rows.find((s) => s.name === BAHAMUT_VALUE);
}

export function isBaha(entry, bahamutOptionId) {
  return getBahaRow(entry, bahamutOptionId)?.available === true;
}

// An anime's release line. The season belongs to the JP broadcast, so its
// year is the JP date's season year; with no season, the JP date then the TW
// one.
export function getReleaseFallback(entry) {
  const jp = entry.release_date_jp;
  const seasonYear = animeSeasonYear(entry.release_season, jp);
  if (entry.release_season && seasonYear)
    return `${entry.release_season} ${seasonYear}`;
  const date = jp || entry.release_date_tw;
  if (date) return formatReleaseDate(date);
  return "TBA";
}

const RATING_WEIGHT = { S: 0, "A+": 1, A: 2, B: 3, C: 4, D: 5, E: 6, F: 7 };
export function getRatingWeight(rating) {
  return RATING_WEIGHT[rating] !== undefined ? RATING_WEIGHT[rating] : 99;
}

/**
 * Suggestion list for one "tags" field, given its `source` descriptor from
 * fieldMeta.js and the page's fetched `sources` bag ({ options, people,
 * studios, publishers, usage } — see lib/sources.js).
 *
 * `kind` selects where the values come from:
 *   option -> sources.options, filtered by category (+ scope and usage, when given)
 *   person -> sources.people[`${role}|${scope||""}`] — already server-filtered
 *   studio -> sources.studios, unfiltered here (studios have no role/scope
 *             concept; the empty-box scope is getIdleSourceValues below)
 *   publisher -> sources.publishers[scope] — already server-filtered, because
 *                a publisher IS scoped to the media types it is offered on
 *
 * Every value is returned, whatever its scope: ensureSourceValues reads this
 * list to decide what already exists, and a value left out would be created a
 * second time. Where lib/suggestionOrder.js has counts for the field, the list
 * is most-used first (ties by name); otherwise it keeps the endpoint's order.
 */
export function getSourceValues(sources, source) {
  return orderedSourceItems(sources, source).map((item) => item.name);
}

/**
 * What a tags field offers before anything is typed, or undefined for "the
 * whole list" (MultiSelect's default). Only a studio field narrows: it offers
 * the studios credited on a visible entry of the form's media type, most
 * credited first. Typing still reaches every studio - MultiSelect matches the
 * typed text against getSourceValues - so one that has only worked on another
 * type is a few letters away, after the in-scope matches. Without counts (the
 * usage request failed) nothing narrows.
 */
export function getIdleSourceValues(sources, source) {
  if (source?.kind !== "studio") return undefined;
  const counts = usageCounts(sources, source);
  if (!counts) return undefined;
  return orderedSourceItems(sources, source)
    .filter((item) => counts[item.id] > 0)
    .map((item) => item.name);
}

function orderedSourceItems(sources, source) {
  const items = sourceItems(sources, source);
  const counts = usageCounts(sources, source);
  return counts ? byAppearances(items, counts) : items;
}

// { id, name } for every value of one descriptor, in the endpoint's order.
// Empty names are dropped: they would collide with a typed value in the
// Set-based "already exists" check in ensureSourceValues.js. display_name is
// computed server-side for people, studios and publishers - do not re-derive
// it here, that would be a second source of truth.
function sourceItems(sources, source) {
  if (!source || !sources) return [];
  let rows = [];
  let nameOf = (row) => row.display_name;
  if (source.kind === "option") {
    nameOf = (row) => row.value;
    rows = (sources.options || []).filter(
      (o) =>
        o.category === source.category &&
        (!source.scope ||
          !o.scopes ||
          o.scopes.length === 0 ||
          o.scopes.includes(source.scope)) &&
        (!source.usage ||
          !o.usages ||
          o.usages.length === 0 ||
          o.usages.includes(source.usage)),
    );
  } else if (source.kind === "person") {
    rows = sources.people?.[`${source.role}|${source.scope || ""}`] || [];
  } else if (source.kind === "studio") {
    rows = sources.studios || [];
  } else if (source.kind === "publisher") {
    // A map keyed by media type: fetchAllSources asks /api/publisher once per
    // scope. An unscoped descriptor (the COMMON_FIELD_META fallback no live
    // type uses) finds no key and suggests nothing, rather than falling back
    // to every publisher.
    rows = sources.publishers?.[source.scope] || [];
  }
  return rows
    .map((row) => ({ id: row.system_id, name: nameOf(row) }))
    .filter((item) => !!item.name);
}

// A data control log row's time, as the Control Center's log and its
// Details popup print it: "Nov 26, 09:40 AM". "-" when the row has none.
export function formatLogTime(dateStr) {
  if (!dateStr) return "-";
  return new Date(dateStr).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatLength(minutes) {
  if (!minutes) return null;
  const hrs = Math.floor(minutes / 60);
  const mins = minutes % 60;
  if (hrs === 0) return `${mins}min`;
  if (mins === 0) return `${hrs}hr`;
  return `${hrs}hr ${mins}min`;
}

export function parseTypes(franchiseType) {
  if (!franchiseType) return [];
  return franchiseType
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);
}

/**
 * Human-readable progress for a book, branching on progress_display.
 *
 * The arc_ch case is two-stage: the arc being read and the chapters read
 * inside it (arcProgressView), so the denominator is that arc's own ch_count
 * rather than the whole book's chapter total.
 */
export function getBookProgress(book) {
  switch (effectiveProgressDisplay(book)) {
    case "vol_tw":
      return `${book.vol_fin ?? 0} / ${book.vol_total_tw ?? "?"} VOL TW`;
    case "vol_original":
      return `${book.vol_fin ?? 0} / ${book.vol_total_original ?? "?"} VOL JP/KR`;
    case "arc": {
      // Finished arcs over the arc count — the same "how far through" reading
      // the volume displays give, one level up from arc_ch's chapter cursor.
      const arcs = (book.units || []).filter((u) => u.unit_kind === "arc");
      return `${book.arc_fin ?? 0} / ${arcs.length} ARC`;
    }
    case "arc_ch": {
      const arcs = (book.units || [])
        .filter((u) => u.unit_kind === "arc")
        .sort((a, b) => a.position - b.position);
      if (arcs.length === 0) {
        return `${book.ch_fin ?? 0} / ${book.ch_total ?? "?"} CH`;
      }
      const view = arcProgressView(arcs, book.arc_fin, book.ch_fin_in_arc);
      return `arc ${view.arcNumber} · ${view.chInArc}/${view.arc?.ch_count ?? "?"} CH`;
    }
    default:
      return `${book.ch_fin ?? 0} / ${book.ch_total ?? "?"} CH`;
  }
}
