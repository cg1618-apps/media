// Frontend: table columns and sort comparators shared by every library config.
//
// Each library type declares its columns in pages/library/configs/*.jsx. The
// columns below were copied into all nine of them; a change to how a rating
// chip or the watch/read toggle looks now happens once, here.
//
// `personal: true` marks a column or sort whose value is the viewer's own -
// a list-row field (user_list.LIST_FIELDS), a plan flag, a game copy - rather
// than a fact about the work. LibraryLayout drops every such def for a viewer
// without self.list (lib/libraryScope.js), so the factories below that read
// one carry the flag themselves and no config can forget it.
//
// Colour never encodes a category here: airing status and the toggle's
// target are text in a chip, the rating figures are plain mono numerals.
import {
  getDisplayName,
  getRatingWeight,
  getPlayingButtonConfig,
  getReadingButtonConfig,
  getStatusButtonConfig,
} from "../../utils/media";
import { H_COMIC_USEFULNESS } from "../../config/fieldOptions";
import { Chip } from "../ui/primitives";

const HIDDEN = {
  md: "hidden md:table-cell",
  lg: "hidden lg:table-cell",
  xl: "hidden xl:table-cell",
};

/** Parent franchise's name in the display order, or an italic "None". */
export function franchiseColumn() {
  return {
    key: "franchise",
    header: "Franchise",
    tdClass: "text-xs text-text-muted font-medium truncate max-w-[12rem]",
    render: (item, { franchiseDict }) => {
      const f = franchiseDict[item.franchise_id];
      return f ? (
        getDisplayName(f, "franchise", "Unknown")
      ) : (
        <span className="text-text-faint/60 italic">None</span>
      );
    },
  };
}

/**
 * Airing status chip; `hidden` picks the breakpoint below which it collapses.
 * `field` is the column the chip reads - release_status on the two film types.
 */
export function airingStatusColumn({
  key = "status",
  header = "Status",
  hidden = "md",
  field = "airing_status",
} = {}) {
  const cls = hidden ? HIDDEN[hidden] : "";
  return {
    key,
    header,
    thClass: cls,
    tdClass: `text-center ${cls}`.trim(),
    render: (item) =>
      item[field] ? <Chip className="text-[9px]">{item[field]}</Chip> : "-",
  };
}

/** A film's release status chip - see airingStatusColumn. */
export function releaseStatusColumn(options = {}) {
  return airingStatusColumn({ ...options, field: "release_status" });
}

export function myRatingColumn() {
  return {
    key: "my",
    personal: true,
    header: "My",
    thClass: HIDDEN.lg,
    tdClass: `text-center ${HIDDEN.lg}`,
    render: (item) =>
      item.my_rating ? (
        <span className="inline-flex items-center justify-center w-6 h-6 border border-brand text-brand font-display font-bold text-sm leading-none">
          {item.my_rating}
        </span>
      ) : (
        "-"
      ),
  };
}

export function malRatingColumn({ hidden = "lg" } = {}) {
  return {
    key: "mal",
    header: "MAL",
    thClass: HIDDEN[hidden],
    tdClass: `text-xs text-center ${HIDDEN[hidden]}`,
    render: (item) =>
      item.mal_rating != null && item.mal_rating !== "" ? (
        <span className="font-mono text-text tabular-nums">{item.mal_rating}</span>
      ) : (
        "-"
      ),
  };
}

function imdbValue(item, field) {
  const value = item[field];
  return value != null && value !== "" && value !== "N/A" ? value : null;
}

// On a TV show or cartoon, imdb_rating is the season's own and
// imdb_series_rating the whole show's; each gets a column of its own.
export function imdbRatingColumn({
  field = "imdb_rating",
  key = "imdb",
  header = "IMDb",
} = {}) {
  return {
    key,
    header,
    thClass: HIDDEN.lg,
    tdClass: `text-xs text-center ${HIDDEN.lg}`,
    render: (item) =>
      imdbValue(item, field) ? (
        <span className="font-mono text-text tabular-nums">{imdbValue(item, field)}</span>
      ) : (
        "-"
      ),
  };
}

function statusToggleColumn({ key, header, statusField, buttonConfig, fallback, hidden }) {
  const cls = hidden ? HIDDEN[hidden] : "";
  return {
    key,
    header,
    personal: true,
    // Echoed back so a caller (and a test) can read which field the column
    // toggles without re-deriving it from the render closure.
    statusField,
    fallback,
    thClass: cls,
    tdClass: `text-center ${cls}`.trim(),
    stopPropagation: true,
    // `canTrack`, not `isAdmin`. This toggles the VIEWER'S OWN list row, so
    // the question is self.list - "may you write your own rows" - and not
    // manage.catalog, which is what isAdmin has meant since Phase A. Gating
    // it on the catalogue permission made the `user` role usable through the
    // API and useless through the UI.
    render: (item, { canTrack, handleStatusToggle }) => {
      const status = item[statusField];
      const btn = buttonConfig(status);
      if (canTrack) {
        return (
          <button
            type="button"
            onClick={(e) => handleStatusToggle(e, item, btn.target)}
            className="w-6 h-6 flex items-center justify-center border border-border-strong bg-surface text-text-muted hover:border-text hover:text-text transition-colors mx-auto font-mono text-[13px] leading-none"
            title={`${status ?? fallback} → ${btn.target}`}
          >
            {btn.symbol}
          </button>
        );
      }
      return status ? (
        <Chip tone="muted" className="text-[9px] max-w-full">
          {status}
        </Chip>
      ) : (
        "-"
      );
    },
  };
}

/** Admin: one-click advance of watching_status; viewer: the status as text. */
export function watchButtonColumn() {
  return statusToggleColumn({
    key: "watch",
    header: "Watch",
    statusField: "watching_status",
    buttonConfig: getStatusButtonConfig,
    fallback: "Might Watch",
  });
}

/** Same for reading_status (manga, book, comic). Collapses below xl. */
export function readButtonColumn() {
  return statusToggleColumn({
    key: "read",
    header: "Read",
    statusField: "reading_status",
    buttonConfig: getReadingButtonConfig,
    fallback: "Might Read",
    hidden: "xl",
  });
}

/** Same for playing_status (game). Collapses below xl. */
export function playButtonColumn() {
  return statusToggleColumn({
    key: "play",
    header: "Play",
    statusField: "playing_status",
    buttonConfig: getPlayingButtonConfig,
    fallback: "Might Play",
    hidden: "xl",
  });
}

/** A plan-next / rewatch checkbox bound to one virtual boolean field. */
export function planFlagColumn(field, header) {
  return {
    key: field,
    header,
    personal: true,
    thClass: HIDDEN.xl,
    tdClass: `text-center ${HIDDEN.xl}`,
    stopPropagation: true,
    render: (item, { canTrack, handleStatusToggle }) => (
      <input
        type="checkbox"
        checked={!!item[field]}
        disabled={!canTrack}
        onChange={(e) => handleStatusToggle(e, item, e.target.checked, field)}
        className="w-4 h-4 accent-brand disabled:opacity-40"
      />
    ),
  };
}

// ---------------------------------------------------------------------------
// Sort comparators
// ---------------------------------------------------------------------------

/**
 * My Rating, built per library. A rating tie falls through to the type's
 * public score - `publicScore`, the library's own MAL, IMDb or Metacritic
 * sort, higher first - and then to `title`, the library's title order. A type
 * with no public score (comic and the gated three) passes none and goes
 * straight to the title. Both get the franchise and series lookups the
 * sort is called with, since anime's title order reads them. A media entry carries no expectation; that tie-break
 * is the grouping tiers' (lib/groupSort.js).
 */
export function myRatingSort({ publicScore, title }) {
  return {
    key: "my_rating",
    label: "My Rating",
    personal: true,
    compare: (a, b, ...rest) =>
      getRatingWeight(a.my_rating) - getRatingWeight(b.my_rating) ||
      (publicScore ? publicScore.compare(a, b, ...rest) : 0) ||
      title(a, b, ...rest),
  };
}

// The three gated types share h-comic's usefulness vocabulary, which is listed
// most useful first; a sort follows that order, with an unset value last.
function usefulnessWeight(value) {
  const index = H_COMIC_USEFULNESS.indexOf(value);
  return index === -1 ? H_COMIC_USEFULNESS.length : index;
}

export const usefulnessSort = {
  key: "usefulness",
  label: "Usefulness",
  personal: true,
  compare: (a, b) => usefulnessWeight(a.usefulness) - usefulnessWeight(b.usefulness),
};

function numericDesc(read) {
  return (a, b) => read(b) - read(a);
}

// A sort may name the field a grid card shows in its score slot, so that
// sorting by a figure and reading a different one off the card cannot happen.
// LibraryLayout reads `cardScoreField`; a sort that omits it leaves the card
// on its own default.
export const malRatingSort = {
  key: "mal_rating",
  label: "MAL Rating",
  cardScoreField: "mal_rating",
  compare: numericDesc((x) => (x.mal_rating != null ? parseFloat(x.mal_rating) : -1)),
};

// A rank is better when it is SMALLER, and an unranked entry sorts last
// rather than first - which is why this is not numericDesc with a sign flip.
// Roughly a third of AniList-scored entries carry no all-time rank at all
// (see docs/external-sources/anilist.md), so the null arm is the common case, not an
// edge one.
function rankAsc(read) {
  return (a, b) => {
    const ra = read(a);
    const rb = read(b);
    if (ra == null && rb == null) return 0;
    if (ra == null) return 1;
    if (rb == null) return -1;
    return ra - rb;
  };
}

// AniList's averageScore is an integer on its own 0-100 scale, not MAL's
// 0-10 - the two are never compared, only sorted on separately.
export const anilistRatingSort = {
  key: "anilist_rating",
  label: "AniList Score",
  cardScoreField: "anilist_rating",
  compare: numericDesc((x) => (x.anilist_rating != null ? Number(x.anilist_rating) : -1)),
};

export const anilistPopularitySort = {
  key: "anilist_popularity_rank",
  label: "AniList Popularity",
  cardScoreField: "anilist_rating",
  compare: rankAsc((x) =>
    x.anilist_popularity_rank != null ? Number(x.anilist_popularity_rank) : null
  ),
};

export const imdbRatingSort = {
  key: "imdb_rating",
  label: "IMDb Rating",
  compare: numericDesc((x) => parseFloat(imdbValue(x, "imdb_rating") ?? -1)),
};

// A TV show's or cartoon's two IMDb sorts. The whole show's rating is the
// one called "IMDb Rating" there; the season's own imdb_rating is the average
// of its episodes, so its sort is "IMDb AVG Rating". The key stays
// imdb_rating either way, so a saved sort keeps working.
export const imdbAvgRatingSort = { ...imdbRatingSort, label: "IMDb AVG Rating" };

export const imdbSeriesRatingSort = {
  key: "imdb_series_rating",
  label: "IMDb Rating",
  compare: numericDesc((x) => parseFloat(imdbValue(x, "imdb_series_rating") ?? -1)),
};

/**
 * A Runtime sort over one minutes column - an anime's runtime per episode,
 * an anime movie's length - longest first, unknown last.
 */
export function runtimeSort(field) {
  const minutes = (x) => {
    const n = x[field] == null || x[field] === "" ? NaN : Number(x[field]);
    return Number.isFinite(n) ? n : -1;
  };
  return { key: field, label: "Runtime", compare: (a, b) => minutes(b) - minutes(a) };
}
