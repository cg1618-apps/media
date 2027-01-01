// The dashboard's Coming Next section: what the viewer is waiting on or has
// planned that releases in the season after the current one, and — kept
// apart from it — what in the current season has not aired or released yet.
//
// Seasons are calendar quarters (WIN Jan–Mar, SPR Apr–Jun, SUM Jul–Sep,
// FAL Oct–Dec), matching calculate_seasonal_from_month on the backend. Anime
// keep their own release_season, which MAL may set against the month, paired
// with the JP date's season year (a WIN anime dated December is next year's); every
// other type's season is derived from the month of its primary release date,
// so a year-only date has no season and is left out.
import {
  animeSeasonYear,
  primaryReleaseValue,
  releaseScore,
} from "./releaseDate";
import { isFilmType, WAIT_FOR_RELEASE_STATUSES } from "../config/fieldOptions";

const SEASON_CODES = ["WIN", "SPR", "SUM", "FAL"];

// The types Coming Next covers, in display order. Reading types have no
// "when released" status, and the gated types are not shown on the dashboard.
export const COMING_NEXT_TYPES = [
  { type: "anime", label: "Anime" },
  { type: "anime-movie", label: "Anime Movie" },
  { type: "movie", label: "Movie" },
  { type: "tv-show", label: "TV Show" },
  { type: "cartoon", label: "Cartoon" },
  { type: "game", label: "Game" },
];

// Each sub-section's statuses per status field. Games and films say
// "released" where the airing types say "airs"; a type holds only its own
// spelling, so matching both is matching the one it has.
const SUBSECTION_STATUS = {
  airs: { watching_status: WAIT_FOR_RELEASE_STATUSES, playing_status: ["Play When Released"] },
  planned: { watching_status: ["Plan to Watch"], playing_status: ["Plan to Play"] },
};

const STATUS_FIELD = {
  game: "playing_status",
};

/** "SPR 2026" -> { code: "SPR", year: 2026 }; null when unset or malformed. */
export function parseSeason(raw) {
  const match = /^(WIN|SPR|SUM|FAL) (\d{4})$/.exec(String(raw ?? "").trim());
  return match ? { code: match[1], year: Number(match[2]) } : null;
}

/** The season a calendar date falls in. */
export function seasonOfDate(date) {
  return {
    code: SEASON_CODES[Math.floor(date.getMonth() / 3)],
    year: date.getFullYear(),
  };
}

export function seasonAfter({ code, year }) {
  const index = SEASON_CODES.indexOf(code) + 1;
  return index === SEASON_CODES.length
    ? { code: SEASON_CODES[0], year: year + 1 }
    : { code: SEASON_CODES[index], year };
}

export function formatSeason({ code, year }) {
  return `${code} ${year}`;
}

/** The entry's release season, or null when its date carries no month. */
export function entrySeason(entry, mediaType) {
  // An anime's release_season names its JP broadcast, so it pairs with the
  // season year of release_date_jp only (a December WIN is next year's).
  if (mediaType === "anime" && SEASON_CODES.includes(entry.release_season)) {
    const year = animeSeasonYear(entry.release_season, entry.release_date_jp);
    if (year) return { code: entry.release_season, year };
  }
  const value = primaryReleaseValue(mediaType, entry);
  if (!value) return null;
  const [year, month] = String(value).split("-").map(Number);
  if (!year) return null;
  if (!month) return null;
  return { code: SEASON_CODES[Math.floor((month - 1) / 3)], year };
}

/** Whether the entry's release season is `season`. */
export function inSeason(entry, mediaType, season) {
  const s = entrySeason(entry, mediaType);
  return !!s && s.code === season.code && s.year === season.year;
}

// The status column each type is released by, and the values that mean "not
// out yet". Games and the two films both carry release_status, each with its
// own vocabulary (GAME_RELEASE_STATUSES, FILM_RELEASE_STATUSES); the airing
// types carry airing_status.
const GAME_UNRELEASED = { field: "release_status", values: ["Unreleased"] };
const FILM_UNRELEASED = { field: "release_status", values: ["Not Released"] };
const AIRING_UNRELEASED = { field: "airing_status", values: ["Not Yet Aired"] };

function unreleasedAxis(mediaType) {
  if (mediaType === "game") return GAME_UNRELEASED;
  return isFilmType(mediaType) ? FILM_UNRELEASED : AIRING_UNRELEASED;
}

function dateScore(date) {
  return (
    date.getFullYear() * 10000 + (date.getMonth() + 1) * 100 + date.getDate()
  );
}

/**
 * Whether the entry has not aired or released yet as of `today`. Its
 * airing_status (release_status for games and films) decides when set; an
 * entry with no
 * status falls back to its primary release date lying after today, where a
 * date missing its day or month counts from the first of that period.
 */
export function isUnreleased(entry, mediaType, today) {
  const { field, values } = unreleasedAxis(mediaType);
  const status = entry[field];
  if (status) return values.includes(status);
  return (
    releaseScore(primaryReleaseValue(mediaType, entry)) > dateScore(today)
  );
}

/**
 * Splits `lists` ({ [mediaType]: entries }) into the two sub-sections for
 * `season`. Each is an array of { type, label, items } in COMING_NEXT_TYPES
 * order, sorted by release date, with empty types omitted. With `today`,
 * only entries that have not aired or released by then are kept — the
 * current season's view.
 */
export function selectComingNext(lists, season, today = null) {
  const section = (key) =>
    COMING_NEXT_TYPES.map(({ type, label }) => {
      const field = STATUS_FIELD[type] || "watching_status";
      const statuses = SUBSECTION_STATUS[key][field];
      const items = (lists[type] || [])
        .filter(
          (e) =>
            statuses.includes(e[field]) &&
            inSeason(e, type, season) &&
            (!today || isUnreleased(e, type, today)),
        )
        .sort(
          (a, b) =>
            releaseScore(primaryReleaseValue(type, a)) -
            releaseScore(primaryReleaseValue(type, b)),
        );
      return { type, label, items };
    }).filter((group) => group.items.length > 0);

  return { airs: section("airs"), planned: section("planned") };
}
