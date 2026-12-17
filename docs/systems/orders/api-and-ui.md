# Orders: API and pages

Last verified: 2026-12-10

## API

Router: `app/routers/order.py`, prefix `/api/order`. Schemas: `app/schemas/order.py`. Every endpoint, its body and its errors: [api/orders.md](../../api/orders.md#order--apiorder).

- Writes are `Depends(require_manage_catalog)` (401 for guests). The six follow routes are each `Depends(require_self_list)` instead and act on the caller's own rows only.
- `GET /lists` searches `list_name` case-insensitively and returns 500 rows unless `limit` (1–2000) says otherwise.
- `GET /candidates` is sorted by type then name, and each row includes `search_names` for the picker.
- `GET /follows` lists the oldest follow first.
- A `PATCH` takes a raw dict, its columns whitelisted by `apply_column_patch` (`app/routers/_patching.py`).

Frontend endpoint map: `frontend/src/api/endpoints.js` (`endpoints.order.*`).

## UI

What each reading page draws, and the follow controls on it, is in [frontend/pages/hubs-and-orders.md](../../frontend/pages/hubs-and-orders.md#orderpage--orderpublicid).

### The hub tab: `OrderSection.jsx`

On the Franchise, Series and Collection pages. It loads the owner's lists and opens the first (the backend sorts most-recommended, then default, first). A scope filter (cross-type vs single type) shows when scopes differ.

An admin gets an "Edit" link that opens the order on show in the editor (`/orders?owner=<tier>:<system_id>&order=<system_id>`); with no order yet, "Build one by hand" opens `/orders` on this group alone. There is no button that adds a built-in order.

### The guide: `OrderGuide.jsx`

Draws `/order/:publicId/:slug?` (`pages/detail/OrderPage.jsx`) and the hub tab. `buildBlocks` folds the flat item list into part boxes and loose runs.

- **Filters** (All / Hide optional / Essentials only) are shown only when they would change something.
- **Step numbers** follow visible rows, 1..N across parts. The type pick and Hide skipped are the exception: under either, each step keeps its number from the whole order.
- **Badges**: range, importance, type, release, total, Ep. Special. The viewer's status sits at the far right of the row, only for a holder of `self.list`.
- Optional rows are dimmed; missing rows dashed.
- The order page tints status and importance (`config/orderColors.js`); the hub tab keeps them in ink.

### The admin page: `/orders` (`Orders.jsx`)

Owner-first search over collections, franchises, series and orders. The scoped owner is `?owner=<tier>:<system_id>` and the order open in the editor is `?order=<system_id>`, so a reload or a hub's "Edit" lands on that order; opening a search hit writes both in one update (`frontend/src/lib/orderPaths.js`). A "Show built-in" toggle (built-ins are left out by default), per-order Duplicate and Delete, and a create form with `LIST_TYPES`.

### The editor: `OrderEditor.jsx`

- A band across the top carries the order's scope and an "Open full page" link to `/order/:id`.
- The entry picker reads `/candidates`: search over `search_names`, a type filter, and hide-added.
- Per step: from/to inputs (hidden for whole-only types, range refusals under them), four importance buttons, a note, a typed position box, and a grip.
- **Moving.** Steps and parts are dragged by their grip, or moved one place with ArrowUp / ArrowDown on it.
  - A step dropped on a row takes that row's slot and part, dropped on a part's box joins that part, dropped in a gap between blocks is unfiled there.
  - A step moved by the box or the keys adopts the part of its new neighbours.
  - A part is dragged whole, steps and all.
- **Parts** are boxes: add part ("Part N"), rename, remark, "Add entry to this part".
- **Every move - a whole part included - is one PUT** to `/reorder` carrying `item_ids`, `section_ids` and every part's `section_positions`, built by the pure `orderLayout.js`. It is applied on screen at once, and every further move is refused until it settles.
- A built-in list shows an explanation instead of the picker.
