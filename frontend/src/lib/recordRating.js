// Frontend: the editor's own rating inside a record's save (D5).
//
// A studio's, publisher's, person's or character's save is one request: the
// record's columns and, under `rating`, what the form changed of the
// editor's own rating ({my_rating?}; a key left out is left as it is). The
// server writes both in one commit and answers the record with the stored
// rating, so nothing is sent to /api/me/ratings.
import { myRatingChanges } from "../api/mutations/useMyRatingMutations";

/**
 * The save body's `{rating}` for `form` measured against `loaded` (the
 * record as last loaded or saved; null for a new one): empty when nothing
 * changed or the viewer keeps no list (`ownData`, self.list), so a viewer
 * without one never sends a key the server would refuse.
 */
export function ratingSaveExtra(ownerType, form, loaded, ownData) {
  if (!ownData) return {};
  const rating = myRatingChanges(ownerType, form, loaded);
  return Object.keys(rating).length ? { rating } : {};
}

/** Refetches the lists and searches that sort or filter on a rating. */
export function invalidateRatingReads(queryClient, ownerType) {
  queryClient.invalidateQueries({ queryKey: ["media-list", ownerType] });
  queryClient.invalidateQueries({ queryKey: ["api", "search"] });
}
