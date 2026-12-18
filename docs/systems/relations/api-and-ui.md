# Relations: API and canvas

Last verified: 2026-12-10

## API

Router: `app/routers/media_relation.py`, prefix `/api/media-relation`. Reads are public (subject to RBAC visibility via `get_viewer`); writes require `manage.catalog`. Schemas: `app/schemas/media_relation.py`. Frontend endpoint map: `frontend/src/api/endpoints.js` (`endpoints.mediaRelation`).

Every endpoint, its body, response and errors: [api/relations.md](../../api/relations.md). What it does not spell out:

- `GET /` drops a row naming any hidden endpoint whole; it backs the admin page's per-entry count badges. A hidden scope's `404` is worded as for a missing one.
- `GET /for-entry` is `404` for a hidden or unknown entry and `400` for an unknown media type. Each row is `system_id, relation_type, label, family, direction, remark, other{media_type, entry_id, missing, display_name, label, cover_image_file, cover_image_focus, franchise_id, nav_path}, created_at, updated_at, derived, via`.
- A `/graph` node is `key, media_type, entry_id, in_scope, missing, display_name, search_names, cover_image_file, cover_image_focus, franchise_id, nav_path, type_label`; an edge is `system_id, from, to, relation_type, label, inverse_label, family, remark`.
- `PATCH` and `DELETE /{system_id}` are `404` on an unknown relation.

`DELETE /scope` is declared before `DELETE /{system_id}` on purpose: otherwise a reset would be routed as a delete of the relation with id `"scope"`.

## UI

The canvas is `@xyflow/react` (React Flow 12), the only graph library in `frontend/package.json`. **Dagre is not used** — centring a column on its rank bends the spine — so layout is hand-rolled.

### Where it appears

- **Admin `/relations`** (`frontend/src/pages/admin/Relations.jsx`), editable. The lens is `?owner=franchise:<system_id>`, `?owner=series:<system_id>` or `?owner=collection:<system_id>`; any other value opens the page with nothing picked. Picking, clearing, switching tier and following a ghost franchise all rewrite it in place, so the back button leaves the page rather than stepping through picks.
- **Collection, franchise and series hubs**, read-only: no drag, connect, Undo, Tidy or Reset, and the inspector shows plain text. All three give an admin an "Edit relations" link to `/relations` scoped to that group.
- **Every media detail page**, the "Related Entries" card (`frontend/src/components/tracker/RelationsSection.jsx`), through `/for-entry`. Read-only, and the only place derived (transitive) rows appear. Rows are grouped by family, the Prequel above the Sequel within timeline, and otherwise in the server's order.

### Layout — `frontend/src/lib/relationLayout.js` (`layoutGraph`, `mergePositions`)

- **Clusters**: each connected cluster is walked separately and stacked vertically in bands.
- **Grid of slots**: every node takes one `(rank, row)`; dragging snaps to the same grid.
- **Timeline** (`sequel`) steps a rank, staying in its row, so a run of sequels is one straight horizontal spine, running original → later work.
- **Every other family** steps a row: up towards the original, down towards the derived work, ordered within a fan by the registry's key order (unknown kinds last). Siblings share one row and fan across ranks so connectors turn in the empty gutter. Rows are **opened** (everything shifts out) rather than skipped, and columns a stretched connector crosses are reserved.
- **Where a spine starts**: fewest prequels, then longest sequel chain, then most downward branches on the chain, then key order.
- **Tray**: nodes no relation touches go below the deepest placed node.
- **Positions are kept across a refetch**, so adding, editing or removing a relation draws a line and moves nothing. Auto-layout runs at load, and again only on **Tidy**.

### Handles — `frontend/src/lib/relationHandles.js`

Four handles in two groups: left/right = `timeline` (sequel/prequel only), top/bottom = `middle` (the other three families). `kindsForGroup` filters the `/kinds` payload by family, so a drag off a side handle can only become Sequel/Prequel and one off a top/bottom handle anything else.

`kindsForEnds` drops DLC from a kind list once either known end is not a Game or an H-Game, the rule the server refuses with `422`. `ConnectPopup`, `EdgeInspector` and `RelationForm` all apply it; on a stored row the row's own kind stays on the list, so a DLC stored off games still shows what it is. `RelationForm` also leaves out of its picker every media entry a stored row already links the selected one to; one a chain only implies stays.

### Canvas interactions — `frontend/src/components/relations/RelationGraph.jsx`

| Interaction | Behaviour |
| --- | --- |
| Drag node → node | The connect popup opens at the drop point with both ends known; the handle group gates the kinds |
| Drag → empty canvas | The popup opens with a **global search** for the far end — this is how a cross-franchise link is made |
| Connect popup (`ConnectPopup.jsx`) | Reads as a sentence "{subject} is the {kind} of {object}"; **Prequel is listed first** (timeline group); **Swap** flips subject/object; remark box. A refusal (`409`, `422`) keeps the popup open with the server message so the typed kind and remark are not lost |
| Click edge (`EdgeInspector.jsx`) | Kind select, Swap (disabled for symmetric kinds, saying why), remark, Remove |
| Click in-scope node (`NodePanel.jsx`) | Link out to the detail page and an **Isolate** toggle, which dims everything more than one hop away |
| Type chips | One per media type on the canvas; each dims a whole type and composes with isolate |
| Click ghost node | A dashed, dimmed node from another franchise; the admin page switches scope to that franchise |
| Missing node (`RelationNode.jsx`) | An endpoint whose row is gone, marked in red. Defensive only — the foreign keys keep a stored relation from naming a deleted entry |
| Undo | Replays the inverse of the last write (see below); a failure drops the entry |
| Tidy | Recomputes the whole layout from scratch |
| Reset | Confirm dialog, then `DELETE /scope`; empties the undo stack because the rows it remembers are gone; there is no recovery |
| Fullscreen | The canvas fills the window |

### Undo — `frontend/src/lib/relationUndo.js`

An in-memory stack on the admin page, dead on reload (rows are shared with other editors). Each write records the one request that reverses it:

- create → `DELETE {id}`; delete → `POST` the old row back;
- swap → `PATCH {swap: true}`;
- kind change → `PATCH {kind: restoringKind(...)}`. This is the subtle part: undoing Sequel→Prequel must send `prequel` (the input kind that stores as the old row from the other side), because sending `sequel` against the flipped row would normalize to the flipped row again.

### Edge styles — `FAMILY_STYLE` in `RelationGraph.jsx`, `FanEdge.jsx`

Every arrow runs original → derivative, so edges are drawn reversed (`source: e.to`, `target: e.from`). The three families other than timeline spread a fan by angle and carry their label as an opaque chip.

| Family | Line | Arrowhead | Label chip |
| --- | --- | --- | --- |
| timeline | solid indigo | yes | no — the arrow already says which way it reads |
| equivalence | dashed sky | no | yes |
| branch | solid emerald | yes | yes |
| derivation | dotted amber | yes | yes |

Unknown families fall back to the derivation style.
