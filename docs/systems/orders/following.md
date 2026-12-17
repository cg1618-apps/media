# Following

Last verified: 2026-12-10

A signed-in member holding `self.list` may follow an order. A follow is per user, and a user follows **at most one order per group** — the franchise, series or collection that owns it. Following another order of the same group replaces the first; unfollowing deletes the row. A built-in order is followed like any other.

A follow carries an **importance**, one of the four rungs a step carries: the lowest rung the follower wants shown as next. A follow at `Recommended` passes over every `Normal` and `Optional` step; at `Optional` it passes over none. A new follow is `Normal` unless the follower picks another, and it may be changed at any time. A follower may also mark any step to **skip**; a skipped step is never next. Both are the follower's own and read by nobody else.

## `order_follow` and `order_follow_skip`

Columns and constraints: [data-model/relations-orders-planning.md](../../data-model/relations-orders-planning.md#order_follow).

- `uq_order_follow_group` is the one-per-group rule, held by the database; NULLS NOT DISTINCT because two of the three owner columns are NULL on every row. The owner is copied rather than read through `list_id` so the rule can be a constraint, and the copy stays true because a list's owner cannot change.
- `PUT /lists/{id}/follow` finds the caller's row for the order's group and repoints its `list_id`, or inserts one; it never deletes and re-inserts, so the unique constraint is never in question. Repointing clears the row's skips, which named the other order's steps.
- The API names either kind of step by one `step_id` - the `system_id` the detail endpoint gives it - and `_skip_columns` stores it in the column the order's kind calls for: `item_id` for a hand-built order's step, `media_id` for a built-in order's.
- Skips live and die with the follow: unfollowing, following another order of the group, deleting the step or deleting the entry each take them. Why it is a table and why it does not survive a refollow: [`notes/decisions/2026-11-25-follow-importance-and-skips.md`](../../notes/decisions/2026-11-25-follow-importance-and-skips.md).

## Progress

Computed on every read, per viewer, from the viewer's own `user_media_list` rows; nothing is stored. The steps counted are exactly the ones the guide draws for that viewer, because `_resolved_steps` in the router serves both. The rules live in `app/services/domain/order_follow.py`:

| State | When |
| --- | --- |
| **done** | The status is in a completed set (`COMPLETED_WATCH_STATUSES`, `_READ_`, `_PLAY_`), or is `Dropped` or `Temp Dropped`; **or** the step has an `ep_end` and the viewer's unit count for the entry is at least `ep_end` |
| **active** | The status is an in-progress one (`Active` or `Passive` `Watching` / `Reading` / `Playing`), the step is not done by its range, and the range has been reached |
| **pending** | Everything else: no list row, `Might …`, `Plan to …`, `Watch When Airs`, `Watch When Released`, `Paused`, `Won't …` |

A range is reached when its `ep_start` is not beyond the next unit (`units + 1 < ep_start` stays pending), so the second half of a split run is not "now" while the first half is being watched.

The unit count is `UNIT_FIELDS`: `ep_fin` for anime, TV show, cartoon and hentai; `issue_fin` for comic; `ch_fin` for manga and book. A type with no unit count (movies, games, h-comic, h-game) is done by status alone.

`done / total` counts only the steps the follow admits: at or above its importance and not skipped; `done` is those finished. A finished step below the follow's importance, or a skipped one, counts in neither (`summarize`). **Now** is every active step — there may be several. Each step is numbered 1..N over the steps the viewer can see, and carries its `importance`, its `step_id` and whether it is `skipped`.

## What is next

Decided in one place, `next_steps` in `app/services/domain/order_follow.py`, which both the dashboard and the entry page read, so the two cannot disagree. A step is a **candidate** when it is pending (not done and not already active — an active step is "now", not "next"), not skipped, and at or above the follow's importance on the ladder `Optional < Normal < Recommended < Essential`.

- **Direct next** is the first candidate after the step the viewer stands on. On the dashboard (`up_next`) the viewer stands before the first step, so it is the earliest candidate in reading order, even when later steps are done: a gap is exactly what the follower needs to see.
- **Coming up** is the lookahead behind it, also candidates only:
  - A `Normal` or `Optional` next is followed by the first `Recommended`-or-`Essential` step after it, and, when that one is `Recommended`, by the first `Essential` after that. So an `Essential` that comes before the next `Recommended` is shown alone.
  - A `Recommended` next is followed by the first `Essential` after it.
  - An `Essential` next is followed by nothing.
- **Next released** is set only when the direct next is not released yet: the first candidate after it that is out, under the same candidacy rules (`next_released` on an occurrence, `up_next_released` on the dashboard), or null when the order holds no such step. The unreleased step stays the direct next — the follower's place in the order does not move.

Whether a step is out is `released` on every step, computed once per read by `is_unreleased` in `app/utils/release_date.py` against today in Taipei (`get_taipei_now`), and mirroring `isUnreleased` in `frontend/src/lib/comingNext.js`. The type's status column decides when set (`UNRELEASED_STATUS`):

| Types | Column | Not out yet |
| --- | --- | --- |
| anime, tv-show, cartoon, hentai | `airing_status` | `Not Yet Aired` |
| movie, anime-movie | `release_status` | `Not Released` |
| game, h-game | `release_status` | `Unreleased` (`Early Access` is playable, so it is out) |
| manga, book, h-comic | `serialization_status` | `未出` |
| comic | `serialization_status` | none: a set status always means out |

With no status, the entry is unreleased when its primary release date (`RELEASE_PRIORITY`) lies after today, a partial date counting from the first of its period; an undated entry with no status counts as out. A missing entry's step has `released: null`.

Example, a `Normal` follow standing on F of F, G (Optional), H, I, J (Recommended), K, L (Essential): next is H, coming up J then L. `tests/unit/test_order_follow_next.py` holds it verbatim with every other case.

## Entry context and split runs

`GET /follows/entry/{entry_id}` answers one element per followed order that steps through the entry. An entry that appears in several steps of one order (a split run) gets one **occurrence** per step, each with its own `next`, `coming_up` and `next_released`, read from that step's place, because the two halves sit at different places. A step's fields: [api/orders.md](../../api/orders.md#order--apiorder), plus its `step_id` and whether it is `skipped`.

## UI

Each is drawn only for `has("self.list")`. Components are in `frontend/src/components/tracker/`.

- **Follow / Following** (`FollowOrderButton.jsx`), on the order page's header and beside the selected order on a hub: the two places a follow is made.
  - An importance picker sits before the button: "Every step", "Normal and up", "Recommended and up", "Essential only". Before following it chooses the rung the follow starts at, `Normal` by default; once following, changing it changes the follow's rung at once.
  - The hub marks the group's followed order "Following".
- **Skip / Skipped** (`SkipToggle.jsx`), beside every step of the entry panel and of the order page's guide. A skipped step's row is dimmed there.
- **The entry page's panel** (`FollowedOrderPanel.jsx`), under the header of all twelve entry detail pages. Its eyebrow is "Following order" on every type, since an order may mix watching, reading and playing.
  - "order (group) · step N / total · <importance>", then per occurrence the **Next** step and, captioned "Coming up", the lookahead steps, each with its range, importance, part name, note and skip toggle.
  - A Next step not out yet carries a **Not released** chip and is followed, captioned "Next released", by `next_released`, or by "No released entry ahead."
  - "Nothing left after this step." when there is no next. Nothing at all when no followed order holds the entry.
- **The dashboard** (`FollowedOrders.jsx`): "Followed orders (n)", directly under Coming Next on `/`, collapsed by default. One row per order: group · order (linked), `done / total`, every **Now** step and the **Next** step, drawn exactly as the panel draws it. Notes are left to the order page.

Both draw a step with `FollowedStep.jsx`, so it reads the same in each.

Hooks: `frontend/src/api/mutations/useOrderFollows.js`. Every follow, unfollow, importance change and skip refreshes all of them.
