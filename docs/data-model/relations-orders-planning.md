# Data model: relations, orders and planning

Last verified: 2026-12-16

## Relations and orders

### `media_relation`

One typed link between two media entries, stored once and read both ways.
Model: `MediaRelation`. Direction matters: the row reads `from` → `to`; with
`relation_type = "sequel"`, `from` is the sequel **of** `to`, and the reverse
label ("Prequel") is derived at read time, never stored.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `from_type` | String | no | | MEDIA_TYPE_KEYS |
| `from_id` | UUID | no | | With `from_type`, FK onto `media` (below) |
| `relation_type` | String | no | | One of the **14 stored** RELATION_KEYS (the dropdown offers 15: `prequel` is accepted and normalised to a swapped `sequel`) |
| `to_type` | String | no | | |
| `to_id` | UUID | no | | With `to_type`, FK onto `media` (below) |
| `remark` | Text | yes | | e.g. "covers ep 1-12 only" |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: `ck_media_relation_no_self` CHECK `NOT (from_type = to_type AND
from_id = to_id)`; `uq_media_relation_pair` UNIQUE (`from_type`, `from_id`,
`relation_type`, `to_type`, `to_id`) - the service normalises direction
(symmetric kinds sort their endpoints) so this actually catches the
"same fact from the other side" duplicate. The wider rule - one relation per
pair, whatever its kind, and a DLC only between two games - is the router's
(`app/routers/media_relation.py`), not the table's, so rows stored before it
are kept; indexes `ix_media_relation_from`,
`ix_media_relation_to`. `fk_media_relation_from` (`from_id`, `from_type`) and
`fk_media_relation_to` (`to_id`, `to_type`) each reference
`media(system_id, media_type)` ON DELETE CASCADE, so deleting an entry deletes
every relation touching it from either end, and a relation can neither name a
missing entry nor file an id under the wrong type.

### `order_list`

One named viewing order belonging to **exactly one** franchise, collection or
series. Model: `OrderList` (`app/models/order.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `public_id` | Integer | no | `nextval('order_list_public_id_seq')` | The short id in the order's URL; DEFERRABLE INITIALLY DEFERRED unique, as every `public_id` (see [Conventions](../data-model.md#conventions-shared-by-every-table)) |
| `franchise_id` | UUID | yes | | FK `franchise` ON DELETE **CASCADE**, indexed |
| `collection_id` | UUID | yes | | FK `collection` ON DELETE CASCADE, indexed |
| `series_id` | UUID | yes | | FK `series` ON DELETE CASCADE, indexed. A series-owned order can never contain anime movies (no `series_id` there). |
| `list_name` | String | yes | | `display_name` falls back to "Untitled Order" |
| `list_type` | String | yes | `"Custom"` | `Custom`, `Chronological`, `Release` or `Recommended` - the four the order editor offers (`LIST_TYPES` in `frontend/src/components/tracker/OrderEditor.jsx`); `Release` is stamped on generated lists. Plain string, not validated as an enum |
| `is_default` | Boolean | yes | `False` | The list that opens first |
| `is_most_recommended` | Boolean | yes | `False` | The single one to follow; need not be the default |
| `auto_source` | String | yes | | NULL for an ordinary list. `release` (Release Order) or `release-<type key>` (one media type's Release Order (<type>)) mark a **generated** list whose steps are built from release dates on every read; it has no item rows and the item endpoints refuse to write to it (`BUILT_IN_KINDS` in `app/routers/order.py`). |
| `sort_index` | Float | yes | | |
| `remark` | Text | yes | | |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraint: `ck_order_list_single_owner` - exactly one of
`franchise_id` / `collection_id` / `series_id` is non-NULL (CASCADE rather
than SET NULL on the owners because a nulled owner would leave an
unsavable orphan). Relationships: `items`, `sections` (both cascade
delete-orphan, ordered by `position`), `franchise`, `collection`, `series`.

### `order_section`

Optional grouping tier ("Part 3 - X of Swords") between a list and its items.
A section does **not** sort the guide - reading order is the item's own
`position`; a part is drawn around whichever run of adjacent items shares a
`section_id`, and the reorder endpoint refuses an order that would split one.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `list_id` | UUID | no | | FK `order_list` ON DELETE CASCADE, indexed |
| `position` | Float | yes | | Only matters while the part has no steps: anchors an empty part in the item stream |
| `section_name` | String | yes | | `display_name` falls back to "Untitled Section" |
| `remark` | Text | yes | | Commentary printed under the heading |
| `created_at` / `updated_at` | DateTime | yes | now | |

### `order_item`

One step in a list. The same entry may appear in several steps of one list -
that is how a split run (A ep 1-10 → B → A ep 11-12) is expressed.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `list_id` | UUID | no | | FK `order_list` ON DELETE CASCADE, indexed |
| `position` | Float | yes | | Float so a step can be slotted between two others |
| `media_id` | UUID | yes | | FK `media.system_id` ON DELETE CASCADE, indexed - see [Tables that hang off an entry or a group](../data-model.md#tables-that-hang-off-an-entry-or-a-group). `media_type` and `entry_id` are served by the API, derived from this |
| `section_id` | UUID | yes | | FK `order_section` ON DELETE **SET NULL** - deleting a part leaves its steps unsectioned |
| `ep_start` / `ep_end` | Float | yes | | Both NULL = the whole entry; each takes a fraction (Ep 12.5). Unit depends on type (Ep / Ch / issue #) - see [entry-types.md](../entry-types.md) |
| `importance` | String | yes | `"Normal"` | ITEM_IMPORTANCE: Essential / Recommended / Normal / Optional |
| `note` | Text | yes | | |
| `created_at` / `updated_at` | DateTime | yes | now | |

### `order_follow`

One user following one order. A user follows at most one order per
group; following another of the group repoints the row, unfollowing deletes
it. Model: `OrderFollow` (`app/models/order.py`). Progress through
the order is computed on read and not stored - see
[systems/orders/following.md](../systems/orders/following.md#following).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `user_id` | UUID | no | | FK `users.id` ON DELETE CASCADE (`fk_order_follow_user`), indexed |
| `list_id` | UUID | no | | FK `order_list` ON DELETE CASCADE (`fk_order_follow_list`), indexed |
| `franchise_id` / `series_id` / `collection_id` | UUID | yes | | The followed order's owner, copied when the follow is written; each an FK to its tier, ON DELETE CASCADE |
| `importance` | String | no | `'Normal'` (server default) | The lowest rung shown as next: Essential / Recommended / Normal / Optional, the same four a step carries |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: `ck_order_follow_one_owner` - exactly one owner column is
set; `uq_order_follow_group` - UNIQUE NULLS NOT DISTINCT `(user_id,
franchise_id, series_id, collection_id)`, which is the one-per-group rule.
The owner copy stays true because `order_list`'s owner cannot be
changed once the list exists (the list endpoints answer 400).

### `order_follow_skip`

One step a follow has marked to skip; a skipped step is never the
follower's next. Model: `OrderFollowSkip` (`app/models/order.py`).
Repointing the follow at another order of its group clears its skips.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `follow_id` | UUID | no | | FK `order_follow` ON DELETE CASCADE (`fk_order_follow_skip_follow`), indexed |
| `item_id` | UUID | yes | | A hand-built order's step: FK `order_item` ON DELETE CASCADE (`fk_order_follow_skip_item`) |
| `media_id` | UUID | yes | | A built-in order's generated step, named by its entry: FK `media.system_id` ON DELETE CASCADE (`fk_order_follow_skip_media`) |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: `ck_order_follow_skip_one_step` - exactly one of `item_id`
and `media_id` is set; `uq_order_follow_skip_step` - UNIQUE NULLS NOT
DISTINCT `(follow_id, item_id, media_id)`, so a step is skipped at most
once per follow.

---

## Planning

### `plan_next`

What is queued to watch/read next (`kind = next`) or marked for
rewatch/reread (`kind = rewatch`), at entry, series or franchise scope. **The
row's existence is the flag** - un-planning deletes the row. Model: `PlanNext` (`app/models/plan_next.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `kind` | String | no | **server_default `"next"`** | `next` / `rewatch` (KINDS). The server default is load-bearing: a Pull of a Plan Next sheet backed up before this column existed carries no `kind` header, and the ORM must omit the column so the DB fills it. |
| `user_id` | UUID | no | | FK `users.id` `ON DELETE CASCADE` (`fk_plan_next_user`) - whose queue this is |
| `media_type` | String | no | | Hyphenated key. Stored on every row, group scopes included (it is the Plan page's tab discriminator, not the owner kind). |
| `media_id` | UUID | yes | | Entry-scope owner. Composite FK `fk_plan_next_media_type` on `(media_id, media_type)` -> `media(system_id, media_type)`, `ON DELETE CASCADE` |
| `franchise_id` | UUID | yes | | Franchise-scope owner. FK `fk_plan_next_franchise` `ON DELETE CASCADE` |
| `series_id` | UUID | yes | | Series-scope owner. FK `fk_plan_next_series` `ON DELETE CASCADE` |
| `remark` | Text | yes | | e.g. "after the movie" |
| `platform_group` | String | yes | | The group a queued game or h-game is filed under on the Plan page's Do next tab: one of `PLATFORM_GROUPS` (`PC`, `Console`, `Handheld Console`, `Switch`) in `app/utils/plan_next_kinds.py`, or NULL for ungrouped. Only a game's or an h-game's `kind = next` row may hold one (`PLATFORM_GROUP_MEDIA_TYPES`); the router refuses it (422) anywhere else. Validated in the API layer, not a DB enum. Travels in the Plan Next sheet tab; a sheet backed up before the column existed restores every row ungrouped |
| `created_at` / `updated_at` | DateTime | yes | now | |

Exactly one owner column is set: `ck_plan_next_one_owner` is
`CHECK (num_nonnulls(media_id, franchise_id, series_id) = 1)`. There is no
collection scope, because `SCOPES` has none.

Constraints: `uq_plan_next_target`
`UNIQUE NULLS NOT DISTINCT (user_id, kind, media_type, media_id, franchise_id,
series_id)`; index `ix_plan_next_user_kind_type` on
`(user_id, kind, media_type)`. Nothing clears these rows by hand: every
owner, and the user, cascades in the database.

`scope` and `target_id` are not columns: they are read-only properties on the
model, derived from whichever owner column is set, and they are the API's
wire format and the Plan Next sheet tab's headers.

---
