// Frontend: the counts the navigation draws beside a row and on its tab.
//
// One today: `aliasPending`, the source values the Alias Review page lists
// (GET /api/aliases/pending/count). Read only for a viewer holding
// manage.options - the key that route asks - and read again on every route
// change and whenever the review page says it changed something
// (ALIAS_REVIEW_CHANGED), so mapping or blocking a value drops the badge.
//
// Plain fetch rather than a query hook, as the rest of the nav reads: the nav
// takes no query client, and a count read once per page is fresh enough.
import { useEffect, useState } from "react";

import { endpoints } from "../api/endpoints";

export const ALIAS_REVIEW_CHANGED = "alias-review-changed";

/** Tell the nav badge to read its count again. */
export function announceAliasReviewChanged() {
  window.dispatchEvent(new Event(ALIAS_REVIEW_CHANGED));
}

/** `{ aliasPending: number }` for the viewer, 0 where it may not read one. */
export function useNavBadges(has, pathname) {
  const canReview = has("manage.options");
  const [aliasPending, setAliasPending] = useState(0);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const bump = () => setTick((t) => t + 1);
    window.addEventListener(ALIAS_REVIEW_CHANGED, bump);
    return () => window.removeEventListener(ALIAS_REVIEW_CHANGED, bump);
  }, []);

  useEffect(() => {
    if (!canReview) return undefined;
    let live = true;
    fetch(endpoints.aliases.pendingCount(), { credentials: "include" })
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (live) setAliasPending(Number(data?.count) || 0);
      })
      .catch(() => {
        if (live) setAliasPending(0);
      });
    return () => {
      live = false;
    };
  }, [canReview, pathname, tick]);

  return { aliasPending: canReview ? aliasPending : 0 };
}
