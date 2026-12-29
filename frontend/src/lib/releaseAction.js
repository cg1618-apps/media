// Frontend: the admin toolbar's release button on a detail page.
//
// One button, worded per media type, that moves an entry one step along its
// release axis. Types that run over time take two steps (Not Yet Aired ->
// Airing -> Finished Airing; 未出 -> 連載中 -> 完結); types released all at
// once take one (a film's Not Released -> Released; a movie-format anime's
// Not Yet Aired -> Finished Airing; a game's Unreleased -> Released). A
// movie-format anime or cartoon that is already Airing can still finish.
// `releaseAction` returns null whenever there is no next step - already
// released, cancelled, on hiatus, or no status recorded at all - and the
// page then renders no button.
//
// Games deliberately skip `Ongoing`: a live-service title is released, and
// it is not a step on the way to anything.
//
// The release step (`ask: true`) also asks for the details that go with a
// release - the release date columns, and on anime the broadcast slot and my
// watch day - but only the ones still empty, and every one is optional.
// `releaseDetailFields` lists them; an empty list means no dialog.
//
// Mark airing also moves a `Watch When Airs` watching status to
// `Active Watching`, in the same write; a film's Mark released moves
// `Watch When Released` the same way, and a game's (Game, H-Game) moves
// `Play When Released` to `Active Playing`.
//
// The release axis and its details are the work's; the watching status and
// my watch day are the viewer's own list fields. RELEASE_PERSONAL_FIELDS
// names those, so the page can send them through /api/me and the rest through
// the catalogue PATCH. For a viewer without self.list (`canTrack: false`) the
// step neither moves the status nor asks for my watch day.
import { RELEASE_PRIORITY } from "./releaseDate";

export const RELEASE_PERSONAL_FIELDS = new Set([
  "watching_status",
  "playing_status",
  "my_watch_day",
]);

const AIR_PENDING = ["Not Yet Aired"];

// A film's release_status (FILM_RELEASE_STATUSES) - movie and anime movie.
// The key is shared with games, whose vocabulary is GAME_PENDING's below.
const FILM_PENDING = ["Not Released"];

const SERIALIZING = ["連載中", "連載中 (不穩定)", "連載中 (有生之年)"];

const GAME_PENDING = ["Unreleased", "Early Access"];

function step(field, label, value, toast, ask = false) {
  return { label, payload: { [field]: value }, toast, ask };
}

// Marking an entry airing starts watching it when I was waiting for it to
// air - the same move the future-release card's bolt makes (MediaCard).
function markAiring(entry, canTrack) {
  const action = step("airing_status", "Mark airing", "Airing", "Marked as airing", true);
  if (!canTrack || entry.watching_status !== "Watch When Airs") return action;
  action.payload.watching_status = "Active Watching";
  action.toast = "Marked as airing · Active Watching";
  return action;
}

function airing(entry, { oneShot, canTrack }) {
  const status = entry.airing_status;
  if (AIR_PENDING.includes(status)) {
    return oneShot
      ? step("airing_status", "Mark released", "Finished Airing", "Marked as released", true)
      : markAiring(entry, canTrack);
  }
  if (status === "Airing") {
    return step(
      "airing_status",
      "Mark finished airing",
      "Finished Airing",
      "Marked as finished airing",
    );
  }
  return null;
}

function serialization(entry, { pending }) {
  const status = entry.serialization_status;
  if (pending && status === pending) {
    return step(
      "serialization_status",
      "Mark serializing",
      "連載中",
      "Marked as serializing",
      true,
    );
  }
  if (SERIALIZING.includes(status)) {
    return step(
      "serialization_status",
      "Mark finished serializing",
      "完結",
      "Marked as finished serializing",
    );
  }
  return null;
}

// A film's release starts watching it when I was waiting for that release.
function film(entry, canTrack) {
  if (!FILM_PENDING.includes(entry.release_status)) return null;
  const action = step("release_status", "Mark released", "Released", "Marked as released", true);
  if (!canTrack || entry.watching_status !== "Watch When Released") return action;
  action.payload.watching_status = "Active Watching";
  action.toast = "Marked as released · Active Watching";
  return action;
}

// A game's release starts playing it when I was waiting for that release.
function game(entry, canTrack) {
  if (!GAME_PENDING.includes(entry.release_status)) return null;
  const action = step("release_status", "Mark released", "Released", "Marked as released", true);
  if (!canTrack || entry.playing_status !== "Play When Released") return action;
  action.payload.playing_status = "Active Playing";
  action.toast = "Marked as released · Active Playing";
  return action;
}

// `type` is the data-layer key the pages pass to endpoints.resource().
export function releaseAction(type, entry, { canTrack = true } = {}) {
  if (!entry) return null;
  switch (type) {
    case "anime":
    case "cartoon":
      return airing(entry, { oneShot: entry.airing_type === "Movie", canTrack });
    case "tv-show":
    case "hentai":
      return airing(entry, { oneShot: false, canTrack });
    case "anime-movie":
    case "movie":
      return film(entry, canTrack);
    case "comic":
      // MANGA_SERIALIZATION_STATUSES has no not-yet-released value.
      return serialization(entry, { pending: null });
    case "manga":
    case "book":
    case "h-comic":
      // BOOK_SERIALIZATION_STATUSES and H_COMIC_SERIALIZATION_STATUSES
      // both have 未出.
      return serialization(entry, { pending: "未出" });
    case "game":
    case "h-game":
      return game(entry, canTrack);
    default:
      return null;
  }
}

const DATE_LABELS = {
  release_date: "Release date",
  release_date_jp: "Release date (JP)",
  release_date_tw: "Release date (TW)",
  release_date_usa: "Release date (USA)",
};

// Anime is the only type with a broadcast slot. A movie-format anime has no
// weekly slot, so it is asked for the date alone.
const ANIME_SCHEDULE = [
  { field: "broadcast_day", label: "Broadcast day", kind: "day" },
  { field: "broadcast_time", label: "Broadcast time", kind: "time" },
  { field: "my_watch_day", label: "My watch day", kind: "day" },
];

// An ONA anime movie has one release date, held in both release_date_jp and
// release_date_tw; the server copies JP to TW on write, so only JP is asked.
const ONA_DATE = [{ field: "release_date_jp", label: "Release date", kind: "date" }];

// The empty fields the release dialog offers, in display order.
export function releaseDetailFields(type, entry, { canTrack = true } = {}) {
  if (!entry) return [];
  const fields =
    type === "anime-movie" && entry.release_type === "ONA"
      ? [...ONA_DATE]
      : (RELEASE_PRIORITY[type] || []).map((field) => ({
          field,
          label: DATE_LABELS[field],
          kind: "date",
        }));
  if (type === "anime" && entry.airing_type !== "Movie") {
    fields.push(...ANIME_SCHEDULE);
  }
  return fields.filter(
    ({ field }) =>
      (entry[field] == null || entry[field] === "") &&
      (canTrack || !RELEASE_PERSONAL_FIELDS.has(field)),
  );
}
