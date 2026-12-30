# API: games

Last verified: 2026-12-30

## Game — `/api/game`

One row is a **purchasable** — a base game, a DLC, an expansion or a bundle —
not a work; a DLC is an ordinary game row carrying `base_game_id`. It has the
routes in
[API: what every media entry route shares](media-entry-routes.md), with two
additions: an `ownership` list filter and a nested `copies` collection.

- **List params:** `franchise_id`, `series_id`, `playing_status`, `release_status`, `game_type`, `search_query`, and [`ownership`](#the-ownership-filter).
- **Bodies:** `GameCreate` — every `games` column plus `copies` and the shared source-write fields — and `GameUpdate`. `is_main` is a fixed choice (`GAME_IS_MAIN`), checked on change (422). `copies` is honoured on `PATCH` too.
- **`/complete`** sets `playing_status = "Completed"` and **nothing else**: `completion_level`, the three `all_*` flags and the achievement pair are independent axes only the user can judge.
- **`DELETE`** takes the game's `game_copy` rows too.
- IGDB and Steam are asked by the single-entry Replace (`/replace/game/{entry_id}`), never by a save.

| Method   | Path                   | Auth   | Description |
| -------- | ---------------------- | ------ | ----------- |
| `GET`    | `/search-igdb`         | `manage.catalog` | `?q=`, `limit`. Searches IGDB ([Add-tab picker searches](search.md#add-tab-picker-searches)). `external_id` is the numeric IGDB id, `link` the public slug page (which `extract_igdb_id` cannot parse, so the form writes `igdb_id` itself). |
| `GET`    | `/igdb-names/{igdb_id}` | `manage.catalog` | The CN and JP names IGDB holds for a picked game, for the Add form ([IGDB names](search.md#igdb-names)). |

**Response model:** `GameResponse` — the columns, `display_name`, `copies`,
the `sources` / credit / tag link fields, and the two virtual plan flags
`play_next` and `to_replay` (declared on the schema explicitly: the router
factory sets them, but pydantic drops an undeclared field silently).

**`note_section_marks`** is a response field only: the note sections marked
Not needed, `{key: "not_needed"}` or `null`. A body carrying it leaves it
alone. `PUT` and `PATCH`
write it as **`not_needed_sections`**, the whole set of marked section keys:
absent or `null` leaves the marks alone, `[]` clears them, and a section left
out is unmarked. A section holding rows may be marked. A key that is not one
of the sections the type's detail page shows (`sections_for` less the `hidden`
ones, `app/utils/note_sections.py`) is **422**, naming it, and nothing of the
save is kept; one already stored that the registry no longer has is dropped.

### Copies

**`copies`** is a nested collection, on the contract `units` established for
books: a `GameCopyIO` item with a `system_id` updates that row, one without
inserts, and a row the payload omits is **deleted**. Omitting the key
entirely (`null`) means "not supplied" and leaves the rows alone; `[]` clears
them. Nothing beyond its `system_id` makes a copy unique: one account may
hold several copies of a game on one storefront and format, and two accounts
each hold their own. Beside the purchase, a copy carries `sell_price` / `sell_currency`
and `hours_played` (decimal hours); both are stored as sent and nothing
reads them back into the game's own `hours_played` or the spend checks.
The `copies` of these entry routes are the editor's own, written from the
Add / Modify form; every holder of `self.list` writes its own through
[`PUT /api/me/copies/{media_id}`](#my-copies--apime), on the same contract,
from the detail page's My tracker card. A caller without `self.list` has its
`copies` skipped and the rest of the save goes through.

**The `copies` array carries only the acting user's rows**, on the read side
of both the list and the detail route (`attach_own_copies`). A copy is a
purchase record, not a fact about the game, so the relationship holds every
account's rows and the response must not — and `GameCopyIO` exposes no
`user_id`, so nothing downstream could tell them apart. A caller with no
account sees an empty array rather than somebody else's purchases.

**Never assign a filtered list to the relationship**: `Game.copies` is
`cascade="all, delete-orphan"`, so an assignment would delete every row the
filter dropped on the next flush.

### The ownership filter

**`?ownership=Owned`** matches a game with a `game_copy` row whose `ownership`
equals the value passed; there is no `games.ownership` column. A game with a Wishlist
copy on one store and an Owned copy on another therefore matches **both**
`?ownership=Owned` and `?ownership=Wishlist`. The `ownership` field on
`GameResponse` is the single word `derive_game_ownership` computes from the
copies the response carries - the caller's own - with precedence Owned →
Subscription → Wishlist → Not Owned, and `null` when none of them holds one.

### Where the source ids come from

`steam_appid` / `steam_link` are normally adopted from IGDB by the fill, and
Steam's autofill keys off `steam_appid` - see
[external-sources/steam.md](../external-sources/steam.md). The Fill pipeline
behind `igdb_id` is described in [external-sources/igdb.md](../external-sources/igdb.md).
The three `hltb_*` times are typed by hand on Add and Modify; no pipeline
writes them.

---

## Game Choice — `/api/game-choice`

One game's choice graph - its **items** (`nodes`: a `block`, a `choice` or a
`condition`), the **connections** between them (`edges`), its named
**groups** - and each viewer's own marks on its items. Router
`app/routers/game_choice.py`, schemas `app/schemas/game_choice.py`; the
system is [systems/game-choices.md](../systems/game-choices.md). Kept apart
from the generic media factory, as Media Relation is.

Every route needs the game visible to the caller (`require_visible_media`): a
hidden or unknown game answers **404 "Game not found."**, and a visible entry
of any type but `game` or `h-game` answers **422**. Graph writes need
`manage.catalog`; a mark needs a signed-in account holding
`self.personal_notes`, which the `admin` role never holds - so the admin
account cannot write marks and reads none. The tables' `system_id` is sent as
`id` in every response.

An item's `type` is `block`, `choice` or `condition` (422 "Unknown item type
…"); only a block has a `kind`, `start`, `part` or `ending` (default `part`,
422 "Unknown block kind …"), and a choice or a condition stores none, whatever
was sent. Every item needs a `title` (422 "An item needs a title."); title is
trimmed, and blank `content` is stored as `null`. A new item takes the
`sort_index` after every item of the game and goes in the group of the item
it is made from. Each operation is one commit.

| Method   | Path                    | Auth | Description |
| -------- | ----------------------- | -------- | ----------- |
| `GET` | `/graph?game_id=` | Public | The game's whole graph, with the caller's own marks: `GameChoiceGraphResponse` `{groups, nodes, edges, marks}`. |
| `GET`    | `/nodes/{node_id}/tree` | Public | `GameChoiceTreeResponse` `{node_ids}`: the item and every item of its group reachable from it that no root of the group (its start blocks; else its items nothing leads to; else its first by `sort_index`) reaches without passing through it - the item first, the rest in the graph read's order. What a `with_tree` delete, unlink or link acts on. |
| `POST`   | `/groups`               | `manage.catalog`  | Create a group (201). Body `GameChoiceGroupCreate`: `game_id`, `name`, `sort_index?` (default: after the game's groups). 422 "A group needs a name." on a blank name; stored trimmed. |
| `PATCH`  | `/groups/{group_id}`    | `manage.catalog`  | Partial update of `name`, `sort_index` (`GameChoiceGroupUpdate`). A group never moves to another game. |
| `DELETE` | `/groups/{group_id}`    | `manage.catalog`  | **204**. Deletes the group and every item in it, each as `DELETE /nodes/{id}?with_tree=true` deletes one, saves' links cleared first. |
| `POST`   | `/nodes`                | `manage.catalog`  | Create an item, connected to nothing (201). Body `GameChoiceNodeCreate`: `game_id`, `group_id?` (none: the main story), `type? = "block"`, `kind?`, `title`, `content?`, `sort_index?`. 422 "The group must be one of this game's groups.". |
| `PATCH`  | `/nodes/{node_id}`      | `manage.catalog`  | Partial update of `type`, `kind`, `title`, `content`, `sort_index` (`GameChoiceNodeUpdate`, only the keys sent); the merged type and kind are checked as a new item's. Turning a block into a choice or a condition drops its kind; turning one into a block gives it the `kind` sent, or `part`. An item never moves to another game or group. |
| `DELETE` | `/nodes/{node_id}` | `manage.catalog` | **204**. Delete an item, alone or with its tree. Query `with_tree? = false`. |
| `POST`   | `/nodes/{node_id}/next` | `manage.catalog`  | **201** the new item. Body `GameChoiceItemFields`: `type? = "block"`, `kind?`, `title`, `content?`. Connected from this item, after its other connections. |
| `POST` | `/nodes/{node_id}/insert` | `manage.catalog` | **201** the new item, put after or before this one. Body `GameChoiceInsert`: as `/next`, plus `position` (`"after"` or `"before"`). |
| `POST` | `/nodes/{node_id}/unlink` | `manage.catalog` | **204**. Disconnect an item, which is kept. Body `GameChoiceUnlink`: `with_tree? = true`. |
| `PUT`    | `/nodes/{node_id}/mark` | `self.personal_notes` | The caller's whole mark on one item, of any type. Body `GameChoiceMarkWrite` `{done, note?}`. An upsert; `done: false` with a blank note deletes the row, and the response then carries `id: null`. Response `GameChoiceMarkResponse` `{id, node_id, done, note}`. |
| `POST`   | `/edges`                | `manage.catalog`  | Create a connection (201). Body `GameChoiceEdgeCreate`: `game_id`, `from_node_id`, `to_node_id`, `sort_index?` (default: after the connections already leaving `from_node_id`). 422 "Both ends of a connection must be items of the same game.", "Both ends of a connection must be in the same group.", "An item cannot connect to itself."; **409** "These items are already connected.". |
| `DELETE` | `/edges/{edge_id}`      | `manage.catalog`  | **204**. The one connection goes; the items it joins are untouched. Not recorded in Data History. |

**`GET /graph?game_id=`**

- `GameChoiceGraphResponse` `{groups, nodes, edges, marks}`.
- Groups (`id, game_id, name, sort_index`), items (`id, game_id, group_id, type, kind, title, content, sort_index`) and connections (`id, game_id, from_node_id, to_node_id, sort_index`) each ordered by `sort_index`, then creation.
- `marks` (`id, node_id, done, note`) holds only the caller's own rows, and is `[]` for a caller without `self.personal_notes` (a guest, the `admin` account).
- Saves are **not** sent: the page reads the viewer's own `saves` notes from `/api/notes`.

**`DELETE /nodes/{node_id}`**

- Query `with_tree? = false`.
- Alone, the item is first unlinked as `/unlink` with `with_tree: false` does, so its neighbours are joined, then deleted.
- With `with_tree`, every item of its tree is deleted and nothing is joined.
- Every connection into or out of a deleted item and every mark on it go by foreign key, and `choice_node` is removed from the `fields` of every note naming it, other users' saves included.
- Not recorded in Data History.

**`POST /nodes/{node_id}/insert`**

- After: the new item takes over every connection out of this one, in order, and this one leads to it - A → B and C becomes A → D → B and C.
- Before: every connection into this one leads to the new item, and the new item leads to this one.
- 422 "Insert an item 'after' or 'before' another.".

**`POST /nodes/{node_id}/unlink`**

- With `with_tree`, every connection into it from outside its tree is deleted; the tree keeps its own.
- Alone, it loses every connection; when it led to exactly one other item, every connection into it goes on there instead (A → B → C becomes A → C), except one that would connect an item to itself or repeat a connection, which is deleted.

A path id that is not a uuid, or names no row, answers **404** ("Node not
found." / "Edge not found." / "Group not found."). A mark route answers
**401** "You may not write personal notes." before it looks the item up.

---

## Game Note Sections — `/api/game-note-sections`

The definitions of a game's own note sections
([systems/notes/custom-sections.md](../systems/notes/custom-sections.md)).
Their rows go through [`/api/notes`](notes.md). Every route needs
`manage.catalog` (**401** without it); a hidden or unknown game or section is
**404**, an entry that is not a game **422**.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `""` | `game_id`: the game's sections in order, removed fields included, each with its `row_count` |
| `POST` | `""` | `{game_id, title, fields}`: create (201), last in order |
| `PATCH` | `/reorder` | `{game_id, ordered_ids}`: every section of the game once, else 400 |
| `PATCH` | `/{id}` | `title`, and `fields` as the whole list in order. A stored field left out is removed, not dropped |
| `DELETE` | `/{id}` | The section and its rows, **204** |

A field is `{key, label, type, options, personal, group, removed}`; `key` is
null on a new one. A definition breaking a rule is **422** with the reason.

## FX Rates — `/api/fx-rates`

The hand-maintained exchange rates the Statistics page converts game spend
with. Stored as one JSON string in `system_configs` under the key `fx_rates`
— one key rather than one per currency, so `as_of` cannot drift out of sync
with the numbers it describes. `system_configs` is a backed-up sheet tab, so
rates entered on one machine reach the other by Backup / Pull All.

Rates are typed by hand and stored, never fetched: a personal collection's
spend does not need live FX, and a stored rate printed beside its `as_of`
date is honest in a way a stale cached fetch is not.

| Method | Path | Auth               | Description                                                                     |
| ------ | ---- | ------------------ | ------------------------------------------------------------------------------- |
| `GET`  | `/`  | Public             | `{base, as_of, rates}`. All null/empty when no rates have been entered.          |
| `PUT`  | `/`  | `manage.pipelines` | Replace the whole table. Body: `{base, as_of, rates: {CODE: number}}`.           |

Not part of `/api/system` deliberately, and the reason is the gate: every
route there sits behind `manage.pipelines`, but `/statistics` asks only for
`view.statistics`. A viewer who can see the spend block has to be able to read the
rates it converts with, so the read is open and only the write is gated.

An unset table and an unparseable stored row answer the same way — no rates
at all. The page then prints per-currency subtotals and no converted total,
because a figure built from a rate nobody entered looks exactly like a real
one. `PUT` forces `rates[base] = 1`. The base and every rate must be one of
USD, TWD and JPY (`FX_CURRENCIES` in `app/schemas/system.py`), the three the
list prices are recorded in; any other code, a rate of zero and a non-ISO
`as_of` are refused with `422`. `GET` serves the stored table as it is, so a
rate saved earlier for another currency still reads back until the next
`PUT` replaces the table. Spend recorded in a currency with no rate keeps
its own subtotal and is left out of the converted totals.

---

## My Copies — `/api/me`

The caller's own copies of one game or h-game (`app/routers/me_copies.py`).
Gated at **router level** on `self.list`, as My List is: an anonymous
visitor, a viewer without the permission and the admin all get **401**.
`media_id` is the game's or h-game's `system_id`; a media entry of any other
type, an unknown id and a media entry the caller cannot see are the same
**404** `"Entry not found"`.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/me/copies/{media_id}` | `{media_id, copies: [GameCopyIO]}` - the caller's copies, in `position` order. Another account's copies are never in it. |
| PUT | `/api/me/copies/{media_id}` | Replaces the caller's copies. Body `{copies: [GameCopyIO]}`; the key is required and nothing else is accepted (**422**). |

**`PUT /api/me/copies/{media_id}`**

- The `copies` contract of the entry routes ([Game](#game--apigame)): a row with a `system_id` of one of the caller's copies updates it, a row without one - or with the id of a copy that is not the caller's - is inserted, a copy the list omits is deleted, and `[]` deletes every one.
- Several copies on one storefront and format are kept.
- A storefront, ownership, format, acquisition or currency off its list is **422** when the row is new or the value changed, and an `acquired_date` that is not `YYYY`, `YYYY-MM` or `YYYY-MM-DD` is **422**; a refused list writes nothing.
- Answers as `GET` does.

Only the caller's copies are read, matched or deleted, and no route takes a
user id. `write_game_copies` (`app/services/domain/game_copies.py`) is the
one reconciliation behind this route and the entry routes' `copies`.
