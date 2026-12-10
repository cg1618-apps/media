// Frontend: the viewer's own writes for one media entry, one at a time.
//
// A tracker step computes its value from the count on screen and saves it at
// once, so quick + / - clicks make several writes for one media entry. Sent
// together they can reach the server out of order, and an earlier click's
// count would be stored last. So each media entry's personal writes - its
// /api/me/list row and its plan flags - run in the order they were queued, the
// next starting only once the one before it has settled (a failed write does
// not hold up the next). Different media entries do not wait for each other.
//
// The queue also answers whether a write is the last one: a caller settling a
// write's answer skips it while hasNewerListWrite says a later write for the
// same media entry is still to come, because that write's answer is newer and
// will settle the screen itself.

const tails = new Map();
const pending = new Map();

/** Runs `run` after every write already queued for `mediaId`; answers its result. */
export function enqueueListWrite(mediaId, run) {
  pending.set(mediaId, (pending.get(mediaId) || 0) + 1);
  const previous = tails.get(mediaId) || Promise.resolve();
  const result = previous.then(run).finally(() => {
    const left = pending.get(mediaId) - 1;
    if (left > 0) pending.set(mediaId, left);
    else {
      pending.delete(mediaId);
      tails.delete(mediaId);
    }
  });
  // The next write waits for this one to settle, whether it saved or failed.
  tails.set(
    mediaId,
    result.catch(() => {}),
  );
  return result;
}

/**
 * True while a write for `mediaId` is queued or in flight: asked by a write
 * that has just settled, it means a later click's write is still to come.
 */
export function hasNewerListWrite(mediaId) {
  return (pending.get(mediaId) || 0) > 0;
}
