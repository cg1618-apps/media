// Frontend: every media entry list a group page reads, in type order.
//
// A group's cover is borrowed from one of its media entries, and the group
// libraries (franchise, collection) and the Plan page resolve it from the
// lists fetched here. getFranchiseCover() needs the full set: a type left out
// falls back to the placeholder silently. Each source pairs the media type a
// cover is filed under with the list route it is read from, in the order of
// MEDIA_TYPES (config/fieldOptions.js), so a tie between two media entries
// goes to the earlier type.
//
// A type the role lacks answers an empty list from the server, so it adds no
// cover. A gated type is fetched only for a session that can see it, so a
// narrower one never asks.
import { canSeeGatedType } from "./gatedTypes";

export const ENTRY_SOURCES = Object.freeze([
  ["anime", "/api/anime/"],
  ["anime-movie", "/api/anime-movie/"],
  ["movie", "/api/movies/"],
  ["tv-show", "/api/tv-shows/"],
  ["cartoon", "/api/cartoon/"],
  ["manga", "/api/manga/"],
  ["book", "/api/book/"],
  ["comic", "/api/comic/"],
  ["game", "/api/game/"],
  ["h-comic", "/api/h-comic/"],
  ["h-game", "/api/h-game/"],
  ["hentai", "/api/hentai/"],
]);

/** The sources this session may read, in type order. */
export function visibleEntrySources(auth) {
  return ENTRY_SOURCES.filter(([type]) => canSeeGatedType(auth, type));
}
