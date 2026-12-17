# API: orders

Last verified: 2026-12-16

## Order — `/api/order`

Named, ordered, cross-media-type viewing guides owned by a franchise, a
series or a collection. Reads are public; every write to an order is admin-only, and a
member's own follows are written under `self.list`.

| Method   | Path                          | Auth   | Description                                                                                                                                        |
| -------- | ----------------------------- | ------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/lists`                      | Public | List order summaries (no items). Optional params: `franchise_id`, `collection_id`, `series_id` (owner filters), `search_query`, `auto` (`exclude` hides generated lists, which would otherwise bury the hand-built ones in a cross-owner view; `only` shows just them), `limit` (≤2000), `offset`. Sorted most-recommended, then default, then `sort_index`, then name. An order whose owning collection, franchise or series the viewer's mode hides is left out. |
| `GET`    | `/lists/{system_id}`          | Public | One order with its items **resolved** to display data. A step naming a media entry hidden from the viewer is left out, on a hand-built and a built-in order alike. 404 when its owning group is hidden from the viewer, as for a missing order. |
| `GET` | `/candidates` | Public | Every entry an order for this owner may include, across the twelve media types. Exactly one of `franchise_id` / `collection_id` / `series_id` required (400 otherwise). |
| `POST`   | `/lists`                      | Admin  | Create an order. Body: `OrderListCreate`. 400 unless exactly one owner is given.                                                               |
| `PUT`    | `/lists/{system_id}`          | Admin  | Full update. Body: `OrderListUpdate`. 400 if it names a different owner - an order's owner is fixed at creation.                              |
| `PATCH`  | `/lists/{system_id}`          | Admin  | Partial update (inline edits). Body: raw JSON dict. 400 if it names a different owner.                                                             |
| `DELETE` | `/lists/{system_id}`          | Admin  | Delete an order. Items cascade; the media entries are untouched. Not recorded in Data History.                                    |
| `POST`   | `/lists/{system_id}/duplicate` | Admin | Copy an order and its steps into a new, editable list named `"<name> (Copy)"`. Keeps the owner, type, note and `sort_index`; clears `is_default` and `is_most_recommended`; always sets `auto_source` to null. A built-in source has its generated steps written out as real rows. 404 on an unknown id. |
| `POST` | `/lists/{system_id}/items` | Admin | Add a step. |
| `PUT`    | `/items/{item_id}`            | Admin  | Full update of one step. Body: `OrderItemUpdate`. 422 on a negative range or position, or a refused range, as `POST` - checked on the step as it will be saved, when the body touches the range or the media entry.                                                |
| `PATCH`  | `/items/{item_id}`            | Admin  | Partial update (episode range, `importance`, note). Body: raw JSON dict. 422 on a negative range or position, or a refused range, as `PUT`.                                                                          |
| `DELETE` | `/items/{item_id}`            | Admin  | Remove one step.                                                                                                                                   |
| `GET` | `/follows` | `self.list` | The caller's followed orders, each an `OrderFollowSummary`. |
| `GET` | `/follows/entry/{entry_id}` | `self.list` | The followed orders that step through one entry (`media.system_id`), each an `OrderEntryFollow`. |
| `PUT` | `/lists/{system_id}/follow` | `self.list` | Follow the order (`public_id` or UUID). Optional body `OrderFollowRequest` `{importance}`. |
| `DELETE` | `/lists/{system_id}/follow`   | `self.list` | Unfollow; the follow's skips go with it. 404 when the order is unknown or not followed. |
| `PUT`    | `/lists/{system_id}/follow/skips/{step_id}` | `self.list` | Mark one step of a followed order to skip. `step_id` is the step's `system_id` from the order detail. Idempotent. Answers the order's `OrderFollowSummary`. 404 when the order is unknown or not followed, or the step is not one of its steps for this viewer. |
| `DELETE` | `/lists/{system_id}/follow/skips/{step_id}` | `self.list` | Clear a skip mark. Idempotent. Answers the order's `OrderFollowSummary`. 404 when the order is unknown or not followed. |
| `PUT` | `/lists/{system_id}/reorder` | Admin | Renumber positions to 1..N, and optionally re-file each step into a part. Body: `OrderReorder` (`item_ids`, optional `section_ids`, optional `section_positions`). |

**`GET /candidates`**

- Every entry an order for this owner may include, flattened across the twelve media tables, in the resolver's shape (`display_name`, `cover_image_file`, `cover_image_focus`, `franchise_id`, `status`, `total_episodes`, `ep_special`).
- Exactly one of `franchise_id` / `collection_id` / `series_id` required (400 otherwise); a series owner is the entries whose own `series_id` is that series, not widened to its franchise.
- 404 when the owner is hidden from the viewer; a collection's hidden member franchises are skipped.

**`POST /lists/{system_id}/items`**

- Appends unless `position` is given.
- Body: `OrderItemCreate`.
- 400 on an unknown media type or a nonexistent entry; 422 on a negative `ep_start`, `ep_end` or `position` ("Start episode cannot be below 0."), and on a refused range: any range on a whole-only type, an end before the start, or a start or end past the media entry's known total (`ep_total`, or `issue_total` for a comic; none when unknown).

**`GET /follows`**

- The caller's followed orders, each an `OrderFollowSummary`: `list`, `owner` (`tier`, `system_id`, `public_id`, `display_name`), `importance` (the follow's rung), `skipped` (the step ids it skips), `done` and `total` (over the steps the follow admits - at or above its importance, not skipped - `done` being those finished), `now` (every active step), `up_next` (the first pending, unskipped step at or above the follow's importance, or null) and `up_next_released` (only when `up_next` is unreleased: the first such step after it that is out, or null when there is none).

**`GET /follows/entry/{entry_id}`**

- The followed orders that step through one entry (`media.system_id`), each an `OrderEntryFollow`: `list`, `owner`, `importance`, `total` and one `occurrences` element per step naming the entry, with `step`, `next` (the direct next from that step), `coming_up` (the next Recommended and/or Essential steps after it) and `next_released` (only when `next` is unreleased: the first candidate after it that is out, or null when there is none).
- `[]` when none does.

**`PUT /lists/{system_id}/follow`**

- Follow the order (`public_id` or UUID), replacing the caller's follow of another order in the same group and dropping that follow's skips.
- Optional body `OrderFollowRequest` `{importance}`: a new follow takes it or `Normal`, an existing one changes to it or keeps its own.
- Idempotent.
- Answers the order's `OrderFollowSummary`.
- 404 on an unknown order, 422 on an importance changed to a value off its list.

**`PUT /lists/{system_id}/reorder`**

- 400 unless the payload names every step the editor can see exactly once (a step on a media entry their mode hides keeps its position, and the steps sent take the remaining positions), if `section_positions` names a part twice or misses one, or if the order would split a part.
- Replies with the order's detail filtered as the editor's read is: a step on a media entry hidden from them is left out.

### Reordering

- **`section_ids`** is optional and runs parallel to `item_ids` — one entry per step, `null` for unfiled. Order and part travel in one request because a drag changes both at once; committing them separately would leave the guide reordered but still filed under the part the step was dragged out of. Omitting it leaves every step filed where it already is.
- **`section_positions`** is optional too: a list of `{section_id, position}` naming **every** part of the list exactly once. Each part's `position` is written in the same commit as the steps.
    - It carries positions rather than an id order because an empty part is anchored by a fractional position between two steps' 1..N positions, and renumbering parts 1..N would draw every empty part after the wrong step.
    - The editor sends it on every move, so moving a part — steps and all, or empty — is one request. Omitting it leaves every part where it is.
- A 400 writes nothing.

### Built-in orders

A list with an `auto_source` — `release` (Release Order, every type) or
`release-<type key>` (Release Order (<type label>), that type's media entries
only) — has no `order_item` rows: `GET /lists/{id}` computes its steps from
the entries' release dates each time, so entries added later appear on their
own. Which owners get one, how steps are sorted and what keeps them in step is
in [systems/orders.md](../systems/orders.md#rules).

- **Editing.** Every item endpoint (add, update, delete, reorder) returns 400 for such a list; its own name, type, note and flags stay editable. `POST /lists/{id}/duplicate` is how one becomes editable: it materializes the generated steps into a hand-built copy.
- **Dates.** The sort reads JP then TW for anime and anime movies, TW then USA for movies, and `release_date` for everything else. A date missing precision resolves to the **first of that period**: a bare year is 1 January, so a year-only manga ties with a 1 January release and the two are separated by name.
- **Visibility.** The steps are built for the viewer: a media entry hidden from them by their role's media-type permission or their mode's content labels is not a step, and `GET /lists` counts the order's `item_count` and `media_types` the same way. A per-type order is hidden as its media type is: `GET /lists` leaves it out and its detail is 404 for a viewer whose role lacks the type or whose mode hides the gated type.
- **None** for an owner holding fewer than **2** media entries — a franchise that is a single movie, TV series or book has nothing to order — and none under a collection with `no_built_in_orders` set (迪士尼, whose members are unrelated standalone works), its franchises and their series.

### Following

The follow routes are gated on `self.list` (401 otherwise, an admin account
included) and read or write only the caller's own `order_follow` rows. A user
follows at most one order per franchise, series or collection.

Each step in a follow response is an `OrderFollowStep`: `number` (1-based over
the steps the viewer can see), `state` (`done` / `active` / `pending`),
`step_id`, `skipped`, `media_type`, `entry_id`, `public_id`, `display_name`,
`ep_start`, `ep_end`, `importance`, `note`, `section_name` and `released`
(whether the entry is out yet, as of today in Taipei; null for a missing
entry). The state rules are in
[systems/orders/following.md](../systems/orders/following.md#progress), and so
is [the release rule](../systems/orders/following.md#what-is-next).

### What an order answers

**Single-winner flags.** `is_default` (opens first) and `is_most_recommended`
(the one to follow) are independent, and each is limited to one list per owner:
setting either on create, `PUT`, or `PATCH` clears it on the same owner's
other lists only — the same collection, franchise or series. Another series,
or the franchise above a series, keeps its own.

**Derived scope.** Every list response carries `media_types` — the distinct
media types among its steps, in the fixed order of `MEDIA_TYPE_MODELS`
(`app/services/domain/order.py`: anime, anime-movie, movie, tv-show, cartoon,
manga, book, comic, game, h-comic, hentai, h-game). One entry means a single-type order,
several mean a cross-type one, and an empty list has none yet. It is computed,
never stored. On `GET /lists` a hand-built order's `media_types` and
`item_count` count a step on a media entry hidden from the viewer too (an
[accepted residual](../authorization/writes-and-notes.md#accepted-residuals)).

**Response models:** `OrderListResponse` (adds computed `item_count` and `media_types`),
`OrderListDetailResponse` (adds `items`), `OrderItemResponse`,
`OrderCandidate`.

**Item resolution.** The detail endpoint gives each item `display_name`,
`cover_image_file`, `cover_image_focus`, `franchise_id`, `status`,
`total_episodes` and `ep_special` (anime only, a string such as `"17.5A"`)
beside its `media_type` and `entry_id`. Deleting an entry deletes its steps; a
step written without an entry still comes back with `missing: true` rather
than being dropped.

---

## Order — Sections

The grouping tier above an order's items. All five require admin, and all
refuse a built-in (generated) list, the same way the item endpoints do.

| Method | Path | Body | Notes |
| --- | --- | --- | --- |
| POST | `/api/order/lists/{system_id}/sections` | `OrderSectionCreate` | Appends unless `position` is given. `position` is measured against the **items**, since it only anchors the part while it is empty. |
| PUT | `/api/order/sections/{section_id}` | `OrderSectionUpdate` | Full update. |
| PATCH | `/api/order/sections/{section_id}` | free dict | Partial: name, position, remark. |
| DELETE | `/api/order/sections/{section_id}` | — | Steps are **not** deleted; `section_id` is SET NULL and they become ungrouped. |

`GET /api/order/lists/{system_id}` also returns `sections`. `items` stays
a **flat list in reading order** — ordered by `position` alone. Each item names
its `section_id`, and a client wraps each run of *adjacent* steps sharing one
into a part box by walking the flat list once. A part's steps are always
adjacent, so one part is always one box.

An item may only name a section of its own list; `POST`/`PUT`/`PATCH` on an
item, and `reorder`, reject a foreign `section_id` with 400.

`POST /lists/{id}/items` with a `section_id` and no `position` appends to the
end of **that part**, not the end of the list — appending to the tail would
split every part the new step then sat behind.
