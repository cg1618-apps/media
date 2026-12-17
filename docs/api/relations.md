# Media Relation — `/api/media-relation`

Last verified: 2026-12-16

Typed links between two media entries. Reads are public; every write is
admin-only, matching orders. Rules: [R15](../business-logic/R15-relations.md).

| Method   | Path                                     | Auth   | Description                                                                                                               |
| -------- | ---------------------------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/kinds`                                 | Public | The relation vocabulary: `key`, `label`, `inverse_label`, `family` (`timeline`, `equivalence`, `branch`, `derivation`), `symmetric`, `stored_as`. Fifteen entries — the fourteen stored kinds (`sequel`, `alternative`, `corresponding`, `renew`, `directors_cut`, `extended`, `remake`, `remaster`, `side_story`, `spin_off`, `setting`, `dlc`, `related`, `adaptation`) plus `prequel`, which is stored as a swapped `sequel`. |
| `GET`    | `/for-entry?media_type=&entry_id=`       | Public | Every relation touching one entry, from **both** endpoints, each resolved to the far entry's display data and labelled for the side being viewed. |
| `GET`    | `/?franchise_id=`, `?collection_id=` or `?series_id=` | Public | Every relation with at least one endpoint among a scope's entries (a series scope: the entries whose own `series_id` is that series). Backs the admin page's count badges in one request. Exactly one scope param, else 400. 404 when the scope is hidden from the viewer; a collection's hidden member franchises are skipped. |
| `GET`    | `/graph?franchise_id=`, `?collection_id=` or `?series_id=` | Public | Everything the `/relations` canvas draws for one scope, in one request: `{nodes, edges}`. Exactly one scope param, else 400. A series scope resolves against `series_id` directly (an anime movie has no `series_id`, so it can only appear as a ghost). **Viewer-filtered**: nodes and edges touching an entry the viewer may not see are dropped. A hidden scope, at any tier, is 404. |
| `POST`   | `/`                                      | Admin  | Create. Body is the relation as typed; direction is normalized before writing. A pair already related, under any kind and either way round, is refused: one relation per pair. A DLC needs a Game or an H-Game at both ends. |
| `PATCH`  | `/{system_id}`                           | Admin  | Edit `kind`, `swap` and/or `remark`. Changing the kind re-normalizes, so Sequel → Prequel flips the stored endpoints; `swap: true` trades the endpoints over keeping the kind, which is the only way to turn an Adaptation or a Spin-off around. Swapping a symmetric kind is a no-op, and one that would duplicate an existing row is a 409. A change to `dlc` off games is a 422. A pair stored with several rows before the one-relation rule stays editable. |
| `DELETE` | `/{system_id}`                           | Admin  | Delete. Not recorded in Data History. The two entries are untouched.                                  |
| `DELETE` | `/scope?franchise_id=`, `?collection_id=` or `?series_id=` | Admin  | Reset: every relation the `/graph` endpoint would draw for that scope, deleted in one transaction. Returns `{status, deleted, message}`. Rows with only one endpoint in scope (the canvas's ghost links) go too. A row touching a media entry hidden from the editor is kept and not counted. Not recorded in Data History, and the page offers no undo for it. Exactly one scope param, else 400. Declared above `/{system_id}` so the path is not read as a relation id. |

**Create body**

```json
{
  "from_type": "anime", "from_id": "…",
  "kind": "prequel",
  "to_type": "anime-movie", "to_id": "…",
  "remark": null
}
```

`kind` accepts any of the fifteen user-facing keys. `prequel` is stored as a
`sequel` row with the endpoints swapped; a symmetric kind (`alternative`,
`corresponding`, `related`) has its two `(type, id)` pairs sorted. Both rewrites exist so one fact is one row.

**Errors**

- `400` — unknown `kind`, unknown media type, or an endpoint that does not exist.
- `409` — self-relation, or a duplicate. The duplicate message names the
  existing row's id and notes it may have been entered from the other side.
  Both mirror table constraints so neither surfaces as a 500. Also, on
  create, a pair already related under another kind: "These two media
  entries are already related (Sequel). A pair holds one relation: change
  its kind instead." Only stored rows count, not a pair a chain implies.
- `422` — a DLC with a media entry that is not a Game or an H-Game at
  either end, on create or on a PATCH to `dlc`; or a malformed body.

**Reading direction.** A row reads `from` → `to` ("`from` is the *label* of
`to`"). `/for-entry` labels the entry at the **far** end, so viewing `from`
returns the kind's `inverse_label` and viewing `to` returns its `label`: if A is
the Sequel of B, A's page shows B as "Prequel" and B's shows A as "Sequel".
`direction` is `"forward"` when the viewed entry is `from`.

Both endpoints are foreign keys onto `media`, ON DELETE CASCADE, so deleting
an entry deletes its relations and a far endpoint always exists. The `missing`
field stays in the response, from the resolver it shares with orders, and is
always false here.

**Transitive kinds.** `/for-entry` also returns rows no `media_relation` row
names directly. `alternative` and `corresponding` are transitive, so with
`A-corresponding-B` and `B-corresponding-C` stored, A's response includes C.
Those inferred rows carry `derived: true`, a null `system_id`, no `remark`, no
timestamps, and a `via` naming the neighbour the chain arrived through. They
sort after the stored rows. Chains cross kinds and resolve to their weakest
link, so `A-alternative-B` with `B-corresponding-C` gives A a `corresponding`
row for C; where several routes reach an entry, the strongest one any of them
supports wins. Chains are walked through entries the viewer may see only: a
hidden entry is neither listed nor passed through, so a far end reached only
by way of a hidden one is dropped and no `via` names a hidden entry. `/graph` is unaffected — it returns stored rows only, which is
what keeps the canvas from drawing a mesh.

**Graph response.** `nodes` covers every entry in the scope, including ones
with no relations, plus a "ghost" node for each relation endpoint outside the
scope (`in_scope: false`). `missing` is always false: a relation's endpoints
are foreign keys onto `media`, so no stored row names a deleted entry. Each node is keyed `"{media_type}:{entry_id}"` and carries
the entry's `cover_image_file` and `cover_image_focus`. `edges` mirror
the stored `media_relation` rows, with `from`/`to` as the same node keys and
both `label` and `inverse_label` carried along so the canvas can label an edge
from either end without a second copy of the kind vocabulary.

---
