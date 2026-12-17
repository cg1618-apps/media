# Orders

Last verified: 2026-12-10

## Pages

| Page | Holds |
|---|---|
| [Orders: API and pages](orders/api-and-ui.md) | endpoints, the editor, the guide |
| [Orders: following](orders/following.md) | follows, skips, progress, what is next |

## What this is for

An order is a named, ordered guide through a group of media entries — "watch A ep 1-10, then movie B, then A ep 11-12" — owned by one franchise, series or collection. Orders come in two flavours: **hand-built** lists whose steps are stored rows, and **built-in** ("generated") lists whose steps are computed from release dates every time they are read. Every viewer that reads the catalogue can read every order whose owning group it may see; every write to an order is a catalogue editor's (`manage.catalog`). A signed-in member may **follow** one order per group, at an importance of their choosing, mark steps of it to skip, and read their progress through it — see [Following](orders/following.md#following).

## Model

Three tables, defined in `app/models/order.py`: `order_list` (one order), `order_section` (an optional part inside a list) and `order_item` (one step), plus the per-user `order_follow` and `order_follow_skip` described under [Following](orders/following.md#following). Every column and constraint is in [data-model/relations-orders-planning.md](../data-model/relations-orders-planning.md#order_list). `order_list.public_id` is the short id in `/order/<public_id>/<slug>`; `uq_order_list_public_id` is **DEFERRABLE INITIALLY DEFERRED** so a Pull may permute ids across rows inside one transaction - see [external-sources/google-sheets.md](../external-sources/google-sheets.md). `list_type` is not validated server-side; the editor offers `LIST_TYPES` (`frontend/src/components/tracker/OrderEditor.jsx`).

`media_type` and `entry_id` are **not stored**: the column is `media_id`, and the pair is derived — `entry_id` is a **synonym** for it and `media_type` a read-only `column_property` off the `media` row (`app/models/__init__.py`). The API wire format, the editor, the guide and the Google Sheets tab all speak the pair, and a step cannot claim a `media_type` that disagrees with the entry it points at. The FK is CASCADE, unlike `quote`'s SET NULL, and for the opposite reason: a step is almost pure pointer — `ep_start`, `ep_end`, `position` and `section_id` only mean something relative to an entry — so a step left pointing at nothing is a blank row in a curated list.

A step's `media_id` is nullable: a step may be written before its media entry is chosen. A **dangling** step cannot exist: deleting an entry removes its steps in the database. `resolve_items` still flags `missing: true` for a step whose `media_id` is null or whose type is unknown, so the admin can see and remove it; a *hidden* entry's step is dropped instead, since `missing` means "broken reference, go fix it" and a hidden entry is neither broken nor the viewer's business.

### Constants (`app/services/domain/order.py`, `app/routers/order.py`)

| Name | Value | Where |
| --- | --- | --- |
| `MEDIA_TYPE_MODELS` | anime, anime-movie, movie, tv-show, cartoon, manga, book, comic, game, h-comic, hentai, h-game | domain |
| `ITEM_IMPORTANCE` | `("Essential", "Recommended", "Normal", "Optional")`; `DEFAULT_IMPORTANCE = "Normal"` | domain; mirrored in `OrderEditor.jsx` |
| `BUILT_IN_KINDS` | `release` → "Release Order", every type; one per media type, `release-<type key>` (`per_type_source`) → "Release Order (<type label>)" (the label from `app/registry.py`), that type only | router |
| `MIN_ENTRIES_FOR_RELEASE` | `2` — an owner with fewer media entries in scope gets no Release Order, and a per-type order needs 2 of its own type | `built_in_orders.py` |
| `RANGE_UNITS` | anime/tv-show/cartoon → episode; comic → issue. Every other type is whole-only | domain; mirrored by `supportsEpisodeRange` in `OrderGuide.jsx` |
| `_SINGLE_WINNER_FLAGS` | `is_default`, `is_most_recommended` | router |
| `_TOTAL_FIELDS` | anime/tv-show/cartoon → `ep_total`; manga/book → `ch_total`; comic → `issue_total`; movie types have none | domain |
| `_STATUS_FIELDS` | watching_status for the five watched types and hentai, reading_status for manga/book/comic/h-comic, playing_status for game/h-game | domain |

## Rules

| Rule | Where enforced |
| --- | --- |
| Reading order is `position` alone (NULL sorts last, stable). Parts do not sort the guide; a part is drawn around whichever run of adjacent steps shares a `section_id`, so an unfiled step may sit before, between or after parts. | `sort_items_by_reading_order`, list-detail query; `TestPartsDoNotSortTheGuide` |
| A part's steps must be contiguous. Reorder rejects (400) an order that would split a part, checked on the prospective order before any row is written. | `first_section_break`; reorder endpoint; `TestPartsStayContiguous` |
| A new unfiled step appends after the highest position (`_next_position`). A step added with a `section_id` lands at the end of *that part's run* — midpoint between the part's last step and the next item — so the part stays unbroken. First step of an empty part appends to the list. | `_append_position`; `TestAddingAStepToAPart` |
| A step may only reference a section of its own list (400 otherwise). | `_validate_section` |
| `media_type` must be a known slug and `entry_id` must exist in that table (400) — checked in the router before the write, so a bad pair is a 400 rather than a foreign-key error. | `_validate_entry`, `entry_exists` |
| `importance` is a fixed choice: a save changing it to a value off the four rungs is a 422 naming the field, the value and the list; a stored one the save leaves as it is passes. The Sheets parser instead coerces junk to "Normal" (`normalize_importance`). | `_validate_importance` (`fixed_choices.check_changed_or_422`) |
| Exactly one owner (400 mirrors the DB check). | `_validate_owner` |
| The owner is fixed at creation: a `PUT` or `PATCH` naming a different `franchise_id`, `collection_id` or `series_id` is refused (400); restating the current owner is allowed. Every follow copies its order's owner, and the copy is only true while the owner never moves. | `_reject_owner_change`; `TestOwnerIsImmutable` |
| Setting `is_default` or `is_most_recommended` on a list clears that flag on the same owner's other lists only — the orders whose one owner column (`collection_id`, `franchise_id` or `series_id`) names the same group. Another series, the franchise above a series and the collection above a franchise keep theirs. The two flags are independent. | `_clear_other_winners`, `_enforce_single_winners`; `TestMostRecommended`, `TestSingleWinnerFlagsStayWithinTheOwner` |
| Built-in lists have no item/section rows; every item/section/reorder write is refused with 400. Name, type, remark, flags and delete still work. | `_reject_if_generated`; `TestGeneratedListIsReadOnly` |
| Built-in steps are generated on every read from `list_candidate_entries` sorted by `release_sort_key` (per-type column priority in `app/utils/release_date.py: RELEASE_PRIORITY`), then name; undated entries sink to the bottom. They are built for the viewer: a media entry the viewer's role (`media_type.<key>`) or mode (content labels) hides is not a step, so positions renumber 1..N over what that viewer sees; `system_id` of a generated step is the entry id; every step is whole, "Normal", no note. | `build_release_items`; `TestReleaseOrder` |
| Built-in orders are created only by the Built-in orders part (below); no route creates one. An owner with fewer than 2 media entries in scope gets none, and neither does a collection with `no_built_in_orders = true` (`app/models/collection.py`), its franchises or their series. | `sync_built_in_orders`; `TestReleaseOrder`, `TestSingleWorkFranchisesGetNoOrder`, `TestCollectionOptOut` |
| A per-type order holds only its type's media entries and sits beside Release Order. It exists for a franchise or series only when that owner holds media entries of 2+ media types **and** 2+ media entries of its type; a collection has Release Order only. | `built_in_orders.qualifying_sources`; `TestPerTypeBuiltIn` |
| The Built-in orders part (`app/services/domain/built_in_orders.py`: `sync_built_in_orders`) brings owners in line, and runs in every media type's Sync over the owners holding the type, on every save of a media entry over its franchise, series and collection and the franchise and series it left, and on a group save that moves a franchise to another collection, a series to another franchise, or changes a collection's "no built-in orders" (`sync_built_in_orders_under`). It creates each missing built-in the owner qualifies for, and removes a per-type order its owner no longer qualifies for (a single-type owner, under 2 of the type), any per-type order on a collection, and every built-in on an opted-out collection, its franchises and their series. A removed order's follows and skips go with it (ON DELETE CASCADE). A Release Order on an owner that dropped below 2 media entries stays. Hand-built orders are never touched. It flushes and never commits: the save or the Sync that runs it commits. | `sync_built_in_orders`; `TestBuiltInOrdersSyncPerType`, `TestCollectionOptOut`, `tests/api/test_save_derivations.py` |
| Series-owned orders draw on `series_id`; `anime_movies` has no `series_id`, so anime movies never appear in a series scope. | `list_candidate_entries`; `TestSeriesOwnedBuiltIn` |
| Duplicate copies owner, type, remark, sort_index and every step into a new hand-built list named "… (Copy)", clears both winner flags, and always sets `auto_source = NULL` — this is how a built-in order becomes editable. | `duplicate_order_list`; `TestDuplicateOrderList`, `TestDuplicateGeneratedList` |
| `item_count` and `media_types` are derived, never stored; `media_types` is in the fixed `MEDIA_TYPE_MODELS` order (single type = single-type order, several = cross-type). | `_summarize`, `_summarize_generated`, `_ordered_types`; `TestMediaScope` |
| A built-in list's `item_count` and `media_types` in `/lists` are counted for the viewer (`apply_media_visibility` on the grouped `media` queries), so they agree with the steps its detail serves that viewer. The admin writes that echo an order back count every media entry. | `_summarize_generated`; `test_order_built_in_visibility.py` |
| Listing sort: `is_most_recommended` desc, `is_default` desc, `sort_index` asc, `list_name` asc. | `get_order_lists` |

### Range fields and units

`ep_start`/`ep_end` are generic counts that take a fraction (Ep 12.5); what they count depends on the step's media type. The unit, the "whole-only" rule and `TYPE_LABELS` (each type's name, read by the editor's type filter too) live in `frontend/src/components/tracker/OrderGuide.jsx` (its range tests are `frontend/src/components/tracker/orderRange.test.js`):

| Media type | Range unit label | Range inputs offered? (`supportsEpisodeRange`) |
| --- | --- | --- |
| anime, tv-show, cartoon | `Ep` | yes |
| comic | `#` (issue) | yes |
| manga, book | `Ch` | **no** — `WHOLE_ONLY_TYPES` |
| movie, anime-movie | `Ep` (never shown) | **no** — `WHOLE_ONLY_TYPES` |
| game | `Ep` (never shown) | **no** — `WHOLE_ONLY_TYPES`: a game is one whole entry, done or not by its `playing_status` |
| h-comic, h-game, hentai | `Ep` (never shown) | **no** — `WHOLE_ONLY_TYPES` (a hentai step names the entry, never a range of its episodes); each offered in the editor's type filter only to a session that can see it |
| unknown / null | `Ep` | yes (nothing is lost for an unrecognised type) |

`rangeLabel` renders "Ep 1-10", "Ep 5", "Ch 1-40", "# 1-12", "Ep 5+" or "Ep up to 10". A range is numbered within its media entry, 1..its own total (`ep_total` for anime, tv-show and cartoon, `issue_total` for comic). The server refuses (422) on add, `PUT` and `PATCH` a range on a whole-only type ("A step of this media type covers the whole media entry and takes no range."), an end before the start ("A step's range cannot end before it starts."), and a start or end past the media entry's known total ("A step's range cannot go past the media entry's last episode (12)." — "issue" for a comic); an unknown total sets no limit (`step_range_problem`, `_validate_range`; `TestStepRangesAreChecked`). `PUT` and `PATCH` check the step as it will be saved, and only when the save touches the range or the media entry, so a stored range the save leaves alone passes; Pull and Duplicate keep stored steps as they are. A stored step whose range passes its media entry's known total - restored by a Pull, or left behind by a total lowered later - is listed by the Control Center's **Order Steps Beyond Their Total** (`GET /api/data-control/check/order-steps-beyond-total`, `find_order_steps_beyond_total` in `app/services/domain/order_checks.py`), read-only. The editor shows the same refusals under the inputs as the admin types (`rangeProblem` in `OrderGuide.jsx`) and sends nothing until the range is fixed; both ends are then sent in one `PATCH`. A stored range on a whole-only type is still displayed; the editor just hides the inputs rather than clearing data. A negative `ep_start`, `ep_end` or `position` is refused too (422, "Start episode cannot be below 0."). Anime steps also get `ep_special` resolved: the episode a special sits at, as text (`"0"`, `"14.5"`, `"17.5A"`), which `specialLabel` shows as written ("Ep. Special 17.5A"). Nothing in an order sorts by it; reading order is the steps' positions.

### Viewer visibility

Reads apply RBAC (`app/services/rbac/enforcement.py`). An order whose owning collection, franchise or series the viewer's mode hides reads as missing: `/lists` and `/follows` leave it out (`apply_owner_visibility`), and its detail, follow and unfollow are 404 (`tier_visible`), because its name and owner would confirm the group. The follow row itself stays, and a wider mode lists it again. A per-type built-in order is hidden as its media type is: when the viewer's role lacks `media_type.<key>` or the mode hides a gated type, `/lists` and `/follows` leave Release Order (<type>) out and its detail, follow and unfollow are 404 (`_hidden_built_in_sources`; `TestPerTypeOrderOfAHiddenType`), so its name never tells the viewer the type is there. Candidates for a hidden owner are 404, and a collection's hidden member franchises are skipped (`visible_scope`). Inside a visible order, the list-detail endpoint passes the `Viewer` into `resolve_items`, which calls `drop_hidden_rows` for every viewer, the admin included — hidden entries are *removed* from the guide, not flagged missing. The candidates endpoint passes the viewer into `list_candidate_entries`, which wraps each table query in `apply_entry_visibility`. Built-in lists are generated for the viewer: `_resolved_steps` passes the `Viewer` to `build_release_items`, which hands it to `list_candidate_entries`, so a media entry hidden from them is left out of Release Order and the per-type orders on the detail, in a follower's progress and as a step to skip (`test_order_built_in_visibility.py`). Duplicate copies a built-in order's steps without a viewer — an editor's write, which copies every media entry as it does for a hand-built order. A reorder orders the steps the editor can see: a step whose media entry their mode hides keeps its position, and the visible steps take the remaining positions in the order sent (`drop_hidden_rows` on the list's items; naming a hidden step is the 400 a foreign id gets). The reorder reply calls the detail handler with the editor's `Viewer`, so it is filtered exactly as a read is and never names a step the editor's mode hides.

## Sheets

Backup writes and Pull restores five tabs, registered in `app/services/pipelines/tabs.py` in restore order **Order List → Order Section → Order Item → Order Follow → Order Follow Skip** (after every media tab, since items cite entries). Columns are every model column, taken dynamically by `app/services/pipelines/backup.py` (`tab.model.__table__.columns`); parsers are `parse_order_list_from_sheet`, `parse_order_section_from_sheet`, `parse_order_item_from_sheet` in `app/utils/formatter.py`.

| Tab | Restore behaviour (`app/services/pipelines/pull.py`) |
| --- | --- |
| Order List | Owner ids are strict UUIDs (junk → None → single-owner check would fail). An id-less row is matched on `list_name` + `franchise_id` + `collection_id` and updated in place. |
| Order Section | `list_id` strict UUID; an unparseable id becomes None. |
| Order Item | `entry_id` unparseable → None (shows as a missing step); `section_id` unparseable → None (step restores unfiled); `importance` coerced via `normalize_importance` so a blank or pre-column cell restores as "Normal". Items have no natural key, so an id-less item row always inserts. |
| Order Follow | After Order Item. `user_id` is dropped for `username` and resolved by Pull exactly as Plan Next's is (an unknown name skips the row and is reported). The natural key is `uq_order_follow_group` - `(user_id, franchise_id, series_id, collection_id)` - so a sheet row for a group the user already follows locally repoints that row rather than colliding with it. `importance` is coerced via `normalize_importance`; a sheet without the column leaves an existing follow's importance alone and gives a new one the `Normal` default. Parser: `parse_order_follow_from_sheet`. |
| Order Follow Skip | After Order Follow. `follow_id` is dropped: the row names its follow by `username` and `list_id`, because Order Follow is matched by its natural key and a follow's uuid may differ between databases. Pull resolves the user, then the follow of that order by that user; a row whose follow is not here is skipped and reported. `item_id` / `media_id` travel unchanged. The natural key is `uq_order_follow_skip_step`. Parser: `parse_order_follow_skip_from_sheet`. |

Sheet-sync schemas (`Order*SheetSync`) live in `app/schemas/order.py`.

## Krakoan reading orders

`scripts/seed_krakoan_reading_orders.py` builds two comic reading orders on the Marvel Comics franchise (hard-coded `FRANCHISE_ID`) from `UltimateKrakoanAXEReadingOrder.pdf`: "Ultimate Krakoan × A.X.E. Reading Order" (`list_type` Recommended, `is_most_recommended=True`) and "The Combined Core 精簡整合路線". Each plan is a list of `(section_name, section_remark, entries)`; entries resolve to `comic` rows by `(comic_name_en, release_year)` and carry issue ranges (`ep_start`/`ep_end` as issue numbers), importance and notes. It is idempotent (a same-named list on the franchise is deleted and rebuilt) and rolls back if any entry is unresolved, printing the missing keys. Title mismatches between the PDF and Comic Vine are catalogued in [`notes/comicvine-link-conflicts.md`](../notes/comicvine-link-conflicts.md).

## Related

- Rules: [R16](../business-logic/R16-orders.md); building orders by hand: [P2](../business-logic/P2-editors.md#building-an-order-by-hand-orders).
- `../data-model.md`, `../api.md`, `../frontend/pages.md` — the table, the endpoints and the page.
- `app/utils/release_date.py` — `RELEASE_PRIORITY`, `sort_key`, `display` used by built-in orders.
- `app/services/rbac/enforcement.py` — `apply_entry_visibility`, `drop_hidden_rows`.
- `tests/api/test_order_hidden_owner.py` — an order or relations scope whose owning group is hidden reads as missing.
- `tests/api/test_order_follow.py` — following: one per group, per user, permission, every progress rule, visibility, built-in orders, entry context, importance, skips and their refusals, Sheets.
- `tests/unit/test_order_follow_next.py` — what is next: the importance ladder, the direct next, the lookahead and the next released step.
- `tests/unit/test_release_date.py` — `is_unreleased`: each type's status column, the date fallback.
- `tests/api/test_order_built_in_visibility.py` — a built-in order's steps, count and follow progress leave out a media entry hidden by a content label or by the role's media-type permission, with the mirror where it is visible.
- `tests/api/test_order.py` — the behavioural spec (≈150 tests across lists, built-ins, series owners, opt-out, candidates, parts, contiguity, duplication).
