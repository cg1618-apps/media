# One release order per media type, only on mixed owners

Release Order (Anime) generalises to Release Order (<type>) for every media
type, keyed `release-<type key>`. The anime key was already `release-anime`,
so every existing row keeps its meaning with no migration.

A per-type order exists only on a franchise or series holding media entries
of 2+ media types, and 2+ of its own type. On a single-type owner it would be
step for step the same as Release Order, a second chip saying nothing new. A
collection gets Release Order only: an umbrella's per-type order has not been
asked for.

**Backfill removes as well as creates.** A per-type order an owner no longer
qualifies for, and every built-in under an opted-out collection, is deleted,
its follows and skips with it. Rejected: leaving them for an editor to delete
by hand, which keeps the very orders the rule says should not exist, owner by
owner, with nothing listing which ones. A Release Order on an owner that has
merely dropped below 2 media entries is kept: it is the order followers are
most likely to be on, and nothing asked for its removal.

**The hub button still makes Release Order only.** Per-type orders come from
Backfill, which already decides which owners qualify for which types.

**Step ranges are checked against the media entry's total**, on add, `PUT`
and `PATCH`, but only when a save touches the range or the media entry. A
range stored before the check, or restored by Pull, does not block a note or
importance edit; refusing those would force the editor to fix a range they did
not touch. Pull and Duplicate copy stored steps as they are for the same
reason: they restore data, they do not author it.
