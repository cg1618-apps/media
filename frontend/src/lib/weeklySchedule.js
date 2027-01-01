// The dashboard's two weekly schedules: which anime each one holds. An airing
// anime is in whatever its season or watching status; one that has not aired
// yet joins it when it belongs to the current season. Both need the day that
// places them in a column.
import { inSeason, isUnreleased } from "./comingNext";

const PLANNED_STATUSES = ["Watch When Airs", "Plan to Watch"];

function isUpcomingThisSeason(anime, season, today) {
  return inSeason(anime, "anime", season) && isUnreleased(anime, "anime", today);
}

/** Anime with a broadcast day that air now, or are due this season. */
export function selectBroadcastSchedule(animeList, season, today) {
  return animeList.filter(
    (a) =>
      a.broadcast_day &&
      (a.airing_status === "Airing" || isUpcomingThisSeason(a, season, today)),
  );
}

/**
 * Anime with a watch day that air now, or are due this season and the viewer
 * is waiting for or plans to watch.
 */
export function selectWatchSchedule(animeList, season, today) {
  return animeList.filter(
    (a) =>
      a.my_watch_day &&
      (a.airing_status === "Airing" ||
        (PLANNED_STATUSES.includes(a.watching_status) &&
          isUpcomingThisSeason(a, season, today))),
  );
}
