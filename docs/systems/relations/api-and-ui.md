# Relations: API and canvas

Last verified: 2026-12-10

## API

Router: `app/routers/media_relation.py`, prefix `/api/media-relation`. Reads are public (subject to RBAC visibility via `get_viewer`); writes require `manage.catalog`. Schemas: `app/schemas/media_relation.py`. Frontend endpoint map: `frontend/src/api/endpoints.js` (`endpoints.mediaRelation`).

| Method & path | Auth | Params / body | Response | Errors |
| --- | --- | --- | --- | --- |
| `GET /kinds` | public | — | `RelationKindResponse[]`: `key, label, inverse_label, family, symmetric, stored_as`. Fourteen stored kinds plus `prequel` (label "Prequel", `stored_as: "sequel"`) | — |
| `GET /for-entry` | public, viewer-filtered | query `media_type`, `entry_id` | `MediaRelationResolved[]`: `system_id, relation_type, label, family, direction, remark, other{media_type, entry_id, missing, display_name, label, cover_image_file, cover_image_focus, franchise_id, nav_path}, created_at, updated_at, derived, via` | `400` unknown media type; `404` entry hidden or unknown |
| `GET /` | public, viewer-filtered | exactly one of `franchise_id`, `collection_id`, `series_id` | `MediaRelationResponse[]` (raw rows) — backs the admin page's per-entry count badges. A row naming any hidden endpoint is dropped whole, and a collection's hidden member franchises are skipped (`visible_scope`). A series scope is the entries whose own `series_id` is that series | `400` if not exactly one scope; `404` when the scope's group is hidden from the viewer, worded as for a missing one |
| `GET /graph` | public, viewer-filtered | exactly one of `franchise_id`, `collection_id`, `series_id` | `RelationGraphResponse` `{nodes, edges}`. Node: `key, media_type, entry_id, in_scope, missing, display_name, search_names, cover_image_file, cover_image_focus, franchise_id, nav_path, type_label`. Edge: `system_id, from, to, relation_type, label, inverse_label, family, remark` (`from`/`to` are node keys). A collection's hidden member franchises are skipped | `400` if not exactly one scope; `404` when the scope's group is hidden from the viewer (`visible_scope`), worded as for a missing one |
| `POST /` | admin | `MediaRelationCreate`: `from_type, from_id, kind, to_type, to_id, remark?` | `201` `MediaRelationResponse` (normalized row) | `400` bad kind / type / missing entry; `409` self, duplicate, or a pair already related; `422` a DLC off games, or a malformed body |
| `PATCH /{system_id}` | admin | `MediaRelationUpdate`: `kind?, swap=false, remark?` | `MediaRelationResponse` | `404`; `400` bad kind; `409` self/duplicate after normalization; `422` a DLC off games |
| `DELETE /scope` | admin | exactly one of `franchise_id`, `collection_id`, `series_id` | `{status, deleted, message}` — deletes every row `/graph` would draw for the editor in that scope (including ghost links with one end outside); a row touching a media entry hidden from the editor is kept and not counted. One commit, not recorded in Data History. Not undoable on the page | `400` if not exactly one scope |
| `DELETE /{system_id}` | admin | — | `{status, message}` | `404` |

`DELETE /scope` is declared before `DELETE /{system_id}` on purpose: otherwise a reset would be routed as a delete of the relation with id `"scope"`.

## UI

Dependencies: `@xyflow/react` (React Flow 12) is the only graph library in `frontend/package.json`. **Dagre is not used** — centring a column on its rank bends the spine (`relationLayout.js` says so), so layout is hand-rolled.

### Where it appears

| Surface | Component | Mode |
| --- | --- | --- |
| Admin `/relations` (`frontend/src/pages/admin/Relations.jsx`) | `RelationGraph` + `RelationForm` | editable. The lens is `?owner=franchise:<system_id>`, `?owner=series:<system_id>` or `?owner=collection:<system_id>` (tier toggle Franchise | Series | Collection); a series lens holds the entries whose own `series_id` is that series, so an anime movie appears on it only as a ghost; any other value opens the page with nothing picked. Picking, clearing, switching tier and following a ghost franchise all rewrite it (`replace`, so the back button leaves the page rather than stepping through picks) |
| Collection / Franchise / Series hubs (`frontend/src/pages/detail/*Page.jsx`) | `<RelationGraph readOnly scopeType=… />` | read-only: handles inert, no drag/connect, no Undo/Tidy/Reset, inspector shows plain text. All three hubs give an admin an "Edit relations" link to `/relations` scoped to that group |
| Every media detail page | `frontend/src/components/tracker/RelationsSection.jsx` "Related Entries" card, via `/for-entry` | read-only; the only place derived (transitive) rows appear. Rows are grouped by family in `RELATION_FAMILIES` order, the Prequel above the Sequel within timeline, and otherwise in the server's order |

### Layout — `frontend/src/lib/relationLayout.js` (`layoutGraph`, `mergePositions`)

- Pure, DOM-free, unit-tested (`relationLayout.test.js`).
- **Clusters** via union-find over usable edges (both ends known, not self). Each connected cluster is walked separately and stacked vertically in bands (`CLUSTER_GAP` 120px, or `TIGHT_CLUSTER_GAP` 48px when both neighbours are single-row).
- **Grid of slots**: every node takes one `(rank, row)`. `GRID = 24`, `NODE_WIDTH = 192`, `NODE_HEIGHT = 72`, `RANK_PITCH = 288`, `ROW_PITCH = 168` — the canvas snaps dragging to the same grid.
- **Timeline** (`sequel`) steps a rank, staying in its row, so a run of sequels is one straight horizontal spine. A timeline edge runs `to → from` (original → later work).
- **Every other family** steps a row: up towards the original, down towards the derived work, ordered within a fan by `KIND_ORDER` (the registry's key order; `kindRank` puts unknown kinds last). Siblings share one row and fan across ranks so connectors turn in the empty gutter. Rows are **opened** (everything shifts out) rather than skipped, and columns a stretched connector now crosses are reserved (`reserveCrossings`).
- Spine start: fewest prequels, then longest sequel chain (`chainLengths`), then most downward branches on the chain (`chainHubs`), then key order.
- **Tray**: nodes no relation touches go below the deepest placed node (`TRAY_TOP_GAP` 120px) in a 4-column band with `section: "tray"`; connected nodes get `section: "graph"`.
- `mergePositions` keeps every previously seen coordinate across a refetch, so adding/editing/removing a relation draws a line and moves nothing; auto-layout runs at load and again only when **Tidy** empties the position map.

### Handles — `frontend/src/lib/relationHandles.js`

Four handles in two groups: left/right = `timeline` (sequel/prequel only), top/bottom = `middle` (the other three families). `kindsForGroup` filters the `/kinds` payload by family, so a drag off a side handle can only become Sequel/Prequel and one off a top/bottom handle anything else.

`kindsForEnds` drops DLC from a kind list once either known end is not a Game or an H-Game, the rule the server refuses with `422`. `ConnectPopup`, `EdgeInspector` and `RelationForm` all apply it; on a stored row the row's own kind stays on the list, so a DLC stored off games still shows what it is. `RelationForm` also leaves out of its picker every media entry a stored row already links the selected one to; one a chain only implies stays.

### Canvas interactions — `frontend/src/components/relations/RelationGraph.jsx`

| Interaction | Behaviour |
| --- | --- |
| Drag node → node | `onConnect` opens `ConnectPopup` at the drop point with both ends known; the handle group gates the kinds |
| Drag → empty canvas | `onConnectEnd` opens the popup with a **global search** for the far end — this is how a cross-franchise link is made |
| `ConnectPopup` (`components/relations/ConnectPopup.jsx`) | Reads as a sentence "{subject} is the {kind} of {object}"; **Prequel is listed first** (timeline group); **Swap** flips subject/object; remark box. A refusal - `409` for a pair already related, `422` for a DLC off games - keeps the popup open with the server message so the typed kind and remark are not lost |
| Click edge | `EdgeInspector` (`components/relations/EdgeInspector.jsx`): kind select (posts kind as typed, server re-normalizes), Swap (disabled for symmetric kinds with an explanatory title), remark, Remove |
| Click in-scope node | `NodePanel` (`components/relations/NodePanel.jsx`): link out to the detail page and **Isolate** toggle, which dims everything more than one hop away; type chips (one per media type on canvas) dim whole types and compose with isolate |
| Click ghost node | Dashed, dimmed node from another franchise; clicking it calls `onPickGhostFranchise` and the admin page switches scope to that franchise |
| Missing node | Endpoint whose row is gone: red border/background with a `fa-link-slash` icon (`components/relations/RelationNode.jsx`). Defensive only — the foreign keys keep a stored relation from naming a deleted entry |
| Undo | `undoLast` replays the inverse request recorded for the last write (see below); a failure drops the entry |
| Tidy | Clears `positionsRef` and refetches, so `layoutGraph` recomputes everything from scratch |
| Reset | Confirm dialog, then `DELETE /scope` (the relations the editor can see; those touching a hidden media entry stay); empties the undo stack because the rows it remembers are gone; there is no recovery |
| Fullscreen | Class swap on the wrapper |
| Dark mode | `colorMode={theme}` on `<ReactFlow>` from `useThemeOrLight()` (`contexts/ThemeContext`) |

### Undo — `frontend/src/lib/relationUndo.js`

An in-memory stack on the admin page, dead on reload (rows are shared with other editors). Each write records the one request that reverses it (`undoRequest`): create → `DELETE {id}`; delete → `POST` the old row back (`storedTupleFromEdge`); swap → `PATCH {swap: true}`; kind change → `PATCH {kind: restoringKind(...)}`. `restoringKind` is the subtle part: undoing Sequel→Prequel must send `prequel` (the input kind that stores as the old row from the other side), because sending `sequel` against the flipped row would normalize to the flipped row again. `describeEntry` builds the tooltip text.

### Edge styles — `FAMILY_STYLE` in `RelationGraph.jsx`, `FanEdge.jsx`

Edges are drawn reversed (`source: e.to`, `target: e.from`) so every arrow runs original → derivative. Timeline edges use React Flow `smoothstep`; the other three families use the custom `FanEdge`, which spreads a fan by angle and renders its label as an opaque HTML chip.

| Family | Stroke | Dash | Arrowhead | Label chip |
| --- | --- | --- | --- | --- |
| timeline | `#4f46e5` indigo | solid | yes | no — the arrow already says which way it reads |
| equivalence | `#0ea5e9` sky | dashed `6 4` | no | yes |
| branch | `#10b981` emerald | solid | yes | yes |
| derivation | `#f59e0b` amber | dotted `2 4` | yes | yes |

Unknown families fall back to the derivation style. Stroke width is 2 throughout.
