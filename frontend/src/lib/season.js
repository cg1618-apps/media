// Anime seasons are calendar quarters: WIN is Jan–Mar, SPR Apr–Jun, SUM
// Jul–Sep, FAL Oct–Dec. The codes match the "SSS YYYY" strings stored in
// system_configs.current_season.

export const SEASON_CODES = ["WIN", "SPR", "SUM", "FAL"];

// The form the server stores and accepts: a code and a 4-digit year.
const STORED_SEASON = /^(WIN|SPR|SUM|FAL) ([0-9]{4})$/;

// The season after the one `date` falls in — the value an admin is usually
// about to set as the current season.
export function nextSeason(date = new Date()) {
  const index = Math.floor(date.getMonth() / 3) + 1;
  return {
    code: SEASON_CODES[index % 4],
    year: date.getFullYear() + (index === 4 ? 1 : 0),
  };
}

// A stored "FAL 2026" as { code, year }; null for nothing stored or a value
// that is not in the stored form.
export function parseSeason(raw) {
  const match = STORED_SEASON.exec(raw || "");
  return match ? { code: match[1], year: Number(match[2]) } : null;
}

// The season after the stored one (FAL rolls over into WIN of the next
// year); with nothing readable stored, the season after `date`'s.
export function followingSeason(raw, date = new Date()) {
  const season = parseSeason(raw);
  if (!season) return nextSeason(date);
  const index = SEASON_CODES.indexOf(season.code) + 1;
  return {
    code: SEASON_CODES[index % 4],
    year: season.year + (index === 4 ? 1 : 0),
  };
}

// { code, year } in the stored form, "WIN 2027".
export function formatSeasonValue({ code, year }) {
  return `${code} ${year}`;
}
