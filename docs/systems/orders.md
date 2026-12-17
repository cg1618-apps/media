# Orders

Last verified: 2026-12-10

## Pages

| Page | Holds |
|---|---|
| [Orders: API and pages](orders/api-and-ui.md) | endpoints, the editor, the guide |
| [Orders: following](orders/following.md) | follows, skips, progress, what is next |

## What this is for

An order is a named, ordered guide through a group of media entries — "watch A ep 1-10, then movie B, then A ep 11-12" — owned by one franchise, series or collection. Orders come in two flavours:

- **hand-built** lists, whose steps are stored rows;
- **built-in** ("generated") lists, whose steps are computed from release dates every time they are read.

Every viewer that reads the catalogue can read every order whose owning group it may see; every write to an order is a catalogue editor's (`manage.catalog`). A signed-in member may **follow** one order per group - see [Following](orders/following.md#following).

## Model

Three tables, defined in `app/models/order.py`: `order_list` (one order), `order_section` (an optional part inside a list) and `order_item` (one step), plus the per-user `order_follow` and `order_follow_skip` described under [Following](orders/following.md#following). Every column and constraint is in [data-model/relations-orders-planning.md](../data-model/relations-orders-planning.md#order_list).

- `order_list.public_id` is the short id in `/order/<public_id>/<slug>`. Its unique constraint is **DEFERRABLE INITIALLY DEFERRED** so a Pull may permute ids across rows inside one transaction.
- `media_type` and `entry_id` are **not stored**: the column is `media_id`, and the pair is derived — `entry_id` is a **synonym** for it and `media_type` a read-only `column_property` off the `media` row (`app/models/__init__.py`). The API, the editor, the guide and the Sheets tab all speak the pair, and a step cannot claim a `media_type` that disagrees with the entry it points at.
- The FK is CASCADE, unlike `quote`'s SET NULL, and for the opposite reason: a step is almost pure pointer — `ep_start`, `ep_end`, `position` and `section_id` only mean something relative to an entry — so a step left pointing at nothing is a blank row in a curated list.
- `media_id` is nullable, because a step may be written before its media entry is chosen. `resolve_items` flags `missing: true` for a step whose `media_id` is null or whose type is unknown, so an editor can see and remove it. A *hidden* entry's step is dropped instead, since `missing` means "broken reference, go fix it" and a hidden entry is neither broken nor the viewer's business.

### Constants (`app/services/domain/order.py`, `app/routers/order.py`)

| Name | Value | Where |
| --- | --- | --- |
| `MEDIA_TYPE_MODELS` | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic, game, h-comic, hentai, h-game | domain |
| `ITEM_IMPORTANCE` | `("Essential", "Recommended", "Normal", "Optional")`; `DEFAULT_IMPORTANCE = "Normal"` | domain; mirrored in `OrderEditor.jsx` |
| `BUILT_IN_KINDS` | `release` → "Release Order", every type; `release-<type key>` (`per_type_source`) → "Release Order (<type label>)" (the label from `app/registry.py`), that type only | router |
| `MIN_ENTRIES_FOR_RELEASE` | `2` | `built_in_orders.py` |
| `RANGE_UNITS` | anime/tv-show/cartoon → episode; comic → issue. Every other type is whole-only | domain; mirrored by `supportsEpisodeRange` in `OrderGuide.jsx` |
| `_SINGLE_WINNER_FLAGS` | `is_default`, `is_most_recommended` | router |
| `_TOTAL_FIELDS` | anime/tv-show/cartoon → `ep_total`; manga/book → `ch_total`; comic → `issue_total`; movie types have none | domain |
| `_STATUS_FIELDS` | watching_status for the five watched types and hentai, reading_status for manga/book/comic/h-comic, playing_status for game/h-game | domain |

## Rules

**Steps and parts**

- Reading order is `position` alone (NULL sorts last, stable). Parts do not sort the guide; a part is drawn around whichever run of adjacent steps shares a `section_id`, so an unfiled step may sit before, between or after parts (`sort_items_by_reading_order`).
- A part's steps must be contiguous. Reorder rejects (400) an order that would split a part, checked on the prospective order before any row is written (`first_section_break`).
- A new unfiled step appends after the highest position (`_next_position`). A step added with a `section_id` lands at the end of *that part's run* — midpoint between the part's last step and the next item — so the part stays unbroken. The first step of an empty part appends to the list (`_append_position`).
- A step may only reference a section of its own list (400, `_validate_section`).
- `media_type` must be a known slug and `entry_id` must exist in that table (400, `_validate_entry`), checked in the router before the write, so a bad pair is a 400 rather than a foreign-key error.
- `importance` is a fixed choice: a save changing it to a value off the four rungs is a 422 naming the field, the value and the list; a stored one the save leaves as it is passes (`_validate_importance`). The Sheets parser instead coerces junk to "Normal" (`normalize_importance`).

**The list**

- Exactly one owner (400 mirrors the DB check, `_validate_owner`), fixed at creation: a `PUT` or `PATCH` naming a different one is refused (400, `_reject_owner_change`); restating the current owner is allowed. Every follow copies its order's owner, and the copy is only true while the owner never moves.
- Setting `is_default` or `is_most_recommended` clears that flag on the same owner's other lists only (`_clear_other_winners`). Another series, the franchise above a series and the collection above a franchise keep theirs. The two flags are independent.
- Listing sort: `is_most_recommended` desc, `is_default` desc, `sort_index` asc, `list_name` asc.
- `item_count` and `media_types` are derived, never stored; `media_types` is in the fixed `MEDIA_TYPE_MODELS` order (one type = single-type order, several = cross-type). A built-in list's are counted for the viewer (`_summarize_generated`), so they agree with the steps its detail serves. The editor's writes that echo an order back count every media entry.
- Duplicate copies owner, type, remark, sort_index and every step into a new hand-built list named "… (Copy)", clears both winner flags, and always sets `auto_source = NULL` — this is how a built-in order becomes editable.

**Built-in orders.** Which exist, and what each holds, is [R16](../business-logic/R16-orders.md#built-in-orders).

- They have no item or section rows; every item, section and reorder write is refused with 400 (`_reject_if_generated`). Name, type, remark, flags and delete still work.
- Steps are generated on every read (`build_release_items`) from `list_candidate_entries` sorted by `release_sort_key` (per-type column priority in `RELEASE_PRIORITY`, `app/utils/release_date.py`), then name; undated entries sink to the bottom.
- They are built for the viewer: a media entry the viewer's role or mode hides is not a step, so positions renumber 1..N over what that viewer sees. A generated step's `system_id` is the entry id; every step is whole, "Normal", no note.
- A series-owned order draws on `series_id`; `anime_movies` has none, so anime movies never appear in a series scope.

### The Built-in orders part

`sync_built_in_orders` (`app/services/domain/built_in_orders.py`) brings owners in line. It is the only thing that creates a built-in order; no route does.

It runs:

- in every media type's Sync, over the owners holding the type;
- on every save of a media entry, over its franchise, series and collection and the franchise and series it left;
- on a group save that moves a franchise to another collection, a series to another franchise, or changes a collection's "no built-in orders" (`sync_built_in_orders_under`).

What it does:

- Creates each missing built-in the owner qualifies for (`qualifying_sources`).
- Removes a per-type order its owner no longer qualifies for (a single-type owner, under 2 of the type), any per-type order on a collection, and every built-in on a collection with `no_built_in_orders = true`, its franchises and their series. A removed order's follows and skips go with it (ON DELETE CASCADE).
- Leaves a Release Order on an owner that dropped below 2 media entries, and never touches a hand-built order.
- Flushes and never commits: the save or the Sync that runs it commits.

### Range fields and units

`ep_start`/`ep_end` are generic counts that take a fraction (Ep 12.5); what they count depends on the step's media type. The unit, the "whole-only" rule and `TYPE_LABELS` (each type's name, read by the editor's type filter too) live in `frontend/src/components/tracker/OrderGuide.jsx` (its range tests are `frontend/src/components/tracker/orderRange.test.js`):

| Media type | Range unit label | Range inputs offered? (`supportsEpisodeRange`) |
| --- | --- | --- |
| anime, tv-show, cartoon | `Ep` | yes |
| comic | `#` (issue) | yes |
| manga, book | `Ch` | **no** — `WHOLE_ONLY_TYPES` |
| movie, anime-movie | `Ep` (never shown) | **no** — `WHOLE_ONLY_TYPES` |
| game, h-comic, h-game, hentai | `Ep` (never shown) | **no** — `WHOLE_ONLY_TYPES`: a game is one whole entry, done or not by its `playing_status`, and a hentai step names the entry, never a range of its episodes. The gated three are offered in the editor's type filter only to a session that can see them |
| unknown / null | `Ep` | yes (nothing is lost for an unrecognised type) |

`rangeLabel` renders "Ep 1-10", "Ep 5", "Ch 1-40", "# 1-12", "Ep 5+" or "Ep up to 10". A range is numbered within its media entry, 1..its own total (`ep_total` for anime, tv-show and cartoon, `issue_total` for comic).

**What the server refuses (422)** on add, `PUT` and `PATCH` (`step_range_problem`, `_validate_range`):

- a range on a whole-only type: "A step of this media type covers the whole media entry and takes no range.";
- an end before the start: "A step's range cannot end before it starts.";
- a start or end past the media entry's known total: "A step's range cannot go past the media entry's last episode (12)." ("issue" for a comic). An unknown total sets no limit;
- a negative `ep_start`, `ep_end` or `position`: "Start episode cannot be below 0."

**What passes.** `PUT` and `PATCH` check the step as it will be saved, and only when the save touches the range or the media entry, so a stored range the save leaves alone passes. Pull and Duplicate keep stored steps as they are. A stored range on a whole-only type is still displayed; the editor just hides the inputs rather than clearing data.

**The check.** A stored step whose range passes its media entry's known total - restored by a Pull, or left behind by a total lowered later - is listed, read-only, by the Control Center's **Order Steps Beyond Their Total** (`GET /api/data-control/check/order-steps-beyond-total`, `find_order_steps_beyond_total` in `app/services/domain/order_checks.py`).

**In the editor** the same refusals show under the inputs as they are typed (`rangeProblem` in `OrderGuide.jsx`) and nothing is sent until the range is fixed; both ends are then sent in one `PATCH`.

**Anime specials.** Anime steps also get `ep_special` resolved: the episode a special sits at, as text (`"0"`, `"14.5"`, `"17.5A"`), shown as written ("Ep. Special 17.5A"). Nothing in an order sorts by it; reading order is the steps' positions.

### Viewer visibility

Reads apply RBAC (`app/services/rbac/enforcement.py`).

- **A hidden owner** makes the order read as missing, because its name and owner would confirm the group. `/lists` and `/follows` leave it out (`apply_owner_visibility`), and its detail, follow and unfollow are 404 (`tier_visible`). The follow row itself stays, and a wider mode lists it again.
- **A per-type built-in order is hidden as its media type is**, so its name never tells the viewer the type is there: the same two omissions and 404s, when the viewer's role lacks `media_type.<key>` or the mode hides a gated type (`_hidden_built_in_sources`).
- **Candidates** for a hidden owner are 404, and a collection's hidden member franchises are skipped (`visible_scope`). Each table query is narrowed by `apply_entry_visibility`.
- **Inside a visible order** hidden entries are *removed* from the guide, not flagged missing, for every viewer, the admin included (`drop_hidden_rows` in `resolve_items`).
- **A built-in order** leaves a hidden media entry out on the detail, in a follower's progress and as a step to skip.
- **Duplicate** copies a built-in order's steps without a viewer: an editor's write, which copies every media entry as it does for a hand-built order.
- **A reorder orders the steps the editor can see.** A step whose media entry their mode hides keeps its position, and the visible steps take the remaining positions in the order sent; naming a hidden step is the 400 a foreign id gets. The reply is filtered exactly as a read is, so it never names a step the editor's mode hides.

## Sheets

Five tabs, registered in `app/services/pipelines/tabs.py` in restore order **Order List → Order Section → Order Item → Order Follow → Order Follow Skip** (after every media tab, since items cite entries). Columns are every model column, taken dynamically; parsers are the `parse_order_*_from_sheet` functions in `app/utils/formatter.py`, schemas the `Order*SheetSync` in `app/schemas/order.py`.

- **Order List**: owner ids are strict UUIDs (junk → None → the single-owner check would fail). An id-less row is matched on `list_name` + `franchise_id` + `collection_id` and updated in place.
- **Order Section**: `list_id` is a strict UUID; an unparseable id becomes None.
- **Order Item**: an unparseable `entry_id` → None (shows as a missing step); an unparseable `section_id` → None (the step restores unfiled); a blank or pre-column `importance` restores as "Normal". Items have no natural key, so an id-less item row always inserts.
- **Order Follow**: `user_id` travels as `username`; an unknown name skips the row and is reported. The natural key is `uq_order_follow_group`, so a sheet row for a group the user already follows locally repoints that row rather than colliding with it. A sheet without the `importance` column leaves an existing follow's importance alone and gives a new one `Normal`.
- **Order Follow Skip**: the row names its follow by `username` and `list_id`, because a follow's uuid may differ between databases; a row whose follow is not here is skipped and reported. `item_id` / `media_id` travel unchanged. The natural key is `uq_order_follow_skip_step`.

## Krakoan reading orders

`scripts/seed_krakoan_reading_orders.py` builds two comic reading orders on the Marvel Comics franchise (hard-coded `FRANCHISE_ID`) from `UltimateKrakoanAXEReadingOrder.pdf`: "Ultimate Krakoan × A.X.E. Reading Order" (`list_type` Recommended, `is_most_recommended=True`) and "The Combined Core 精簡整合路線". Each plan is a list of `(section_name, section_remark, entries)`; entries resolve to `comic` rows by `(comic_name_en, release_year)` and carry issue ranges (`ep_start`/`ep_end` as issue numbers), importance and notes. It is idempotent (a same-named list on the franchise is deleted and rebuilt) and rolls back if any entry is unresolved, printing the missing keys. Title mismatches between the PDF and Comic Vine are catalogued in [`notes/comicvine-link-conflicts.md`](../notes/comicvine-link-conflicts.md).

## Related

- Rules: [R16](../business-logic/R16-orders.md); building orders by hand: [P2](../business-logic/P2-editors.md#building-an-order-by-hand-orders).
- `../data-model.md`, `../api.md`, `../frontend/pages.md` — the table, the endpoints and the page.
- `app/utils/release_date.py` — `RELEASE_PRIORITY`, `sort_key`, `display` used by built-in orders.
- `app/services/rbac/enforcement.py` — `apply_entry_visibility`, `drop_hidden_rows`.
- Tests: `tests/api/test_order.py` (the behavioural spec), `test_order_hidden_owner.py`, `test_order_follow.py`, `test_order_built_in_visibility.py`, `test_save_derivations.py`; `tests/unit/test_order_follow_next.py`, `test_release_date.py`.
