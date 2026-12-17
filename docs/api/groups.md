# API: collections, franchises and series

Last verified: 2026-12-16

What the three groups share — `/related`, merge, `/name-matches`, a hidden
record — is in
[API: what entity and group routes share](entity-and-group-routes.md).

On all three:

- **`POST` and `PUT`** take the record's columns plus `rating`, `needs_work` and `content_labels`, saved in the same commit ([conventions](conventions.md#an-add-or-modify-save-is-one-request)). A refusal is a **422** with a plain message. `PUT` is Modify's Save.
- **At least one name.** A `POST`, `PUT` or `PATCH` whose **result** would leave all five name columns (EN, CN, Romaji, JP, Alt) blank after trimming is **422** `"A collection needs at least one name."` (`"A franchise ..."`, `"A series ..."`), checked before anything is applied. Judged on the body's value where it carries a column and the stored one where it does not, so a `PATCH` may not clear the last name ([R5](../business-logic/R05-names-shown.md#names-required)).
- **`PATCH`** takes a [raw JSON dict](conventions.md#patch-with-a-raw-json-dict). The viewer's rating and expectation are not columns: they are written through `PUT /api/me/ratings/{collection|franchise|series}/{id}`.
- **`POST /name-matches`** is the Add and Modify duplicate warning: `{names, exclude_id?}` as [a media entry's](media-entry-routes.md#post-name-matches), answering the visible groups of the kind sharing a name (`[{system_id, public_id, name, franchise: null, season: null}]`). A series match names its franchise. Read-only.
- **Sort.** The lists are by sort name: EN, Romaji, CN, Alt, JP, the first filled ([R5](../business-logic/R05-names-shown.md)).
- **The response** carries `my_rating` and the tier's `*_expectation`, the viewer's own, null without a rating row; and `content_labels`, the group's own labels, read-only here: the only other writer is [`PUT /api/content-labels/...`](authorization.md#apicontent-labels).

## Collection — `/api/collection`

The optional umbrella tier above Franchise (e.g. Marvel, Type-Moon).

| Method   | Path           | Auth   | Description |
| -------- | -------------- | ------ | ----------- |
| `GET`    | `/`            | Public | List all collections. Optional params: `search_query` (searches all five name fields), `limit` (≤2000), `offset`. |
| `GET`    | `/{system_id}` | Public | One collection, by public_id or UUID. |
| `POST`   | `/name-matches` | Admin | The duplicate warning (above). |
| `POST`   | `/`            | Admin  | Create. Body: `CollectionCreate`. |
| `PUT`    | `/{system_id}` | Admin  | Full update. Body: `CollectionUpdate`. A changed `no_built_in_orders` rebuilds the built-in orders under it in the same save. |
| `PATCH`  | `/{system_id}` | Admin  | Partial update (used by inline hub edits). |
| `DELETE` | `/{system_id}` | Admin  | Delete a collection. **Member franchises are NOT deleted** — their `collection_id` is set to `NULL` via the DB constraint. Logs to `deleted_record`. |
| `POST`   | `/{system_id}/merge` | `manage.catalog` | [Merge](entity-and-group-routes.md#merge) collection `source_id` into this one: its franchises and everything else it holds move here. |

**Response model:** `CollectionResponse` (`created_at`/`updated_at` are optional, since a Pull can produce rows without them). The expectation is `collection_expectation`.

**A labelled collection is hidden**, from a viewer whose mode lacks a label it
carries, and so are its franchises, their series and every entry under them,
read-time. The words are "Collection not found." (`DELETE` without the full
stop).

To list a collection's members, use `GET /api/franchise/?collection_id=<uuid>`.

---

## Franchise — `/api/franchise`

| Method   | Path           | Auth   | Description |
| -------- | -------------- | ------ | ----------- |
| `GET`    | `/`            | Public | List all franchises. Optional params: `collection_id` (UUID — one collection's members), `search_query` (all name fields), `limit`, `offset`. |
| `GET`    | `/{system_id}` | Public | One franchise, by public_id or UUID. |
| `GET`    | `/{system_id}/related` | Public | [The related franchises](entity-and-group-routes.md#related-records). |
| `PUT`    | `/{system_id}/related` | Admin  | [Replace them](entity-and-group-routes.md#related-records). |
| `POST`   | `/name-matches` | Admin | The duplicate warning (above). |
| `POST`   | `/`            | Admin  | Create. Body: `FranchiseCreate`. |
| `PUT`    | `/{system_id}` | Admin  | Full update. Body: `FranchiseUpdate`, plus [`related`](entity-and-group-routes.md#related-records). A move to another collection rebuilds the built-in orders of both collections, the franchise and its series in the same save. |
| `PATCH`  | `/{system_id}` | Admin  | Partial update. |
| `DELETE` | `/{system_id}?cascade=` | Admin  | [Delete](#cascade-delete) a franchise. Without `cascade`, its series and media entries of every type keep existing with `franchise_id` set to `NULL`. |
| `POST`   | `/{system_id}/merge` | `manage.catalog` | [Merge](entity-and-group-routes.md#merge) franchise `source_id` into this one: its series, media entries and everything else it holds move here ([refusals below](#merging-franchises-and-series)). |

### Franchise families

A `franchise_type` whose types span two families (`FRANCHISE_FAMILY_FOR_TYPE`,
see
[entry-types.md](../entry-types.md#franchise-families-franchise_family_for_type-apputilsconstantspy))
is **422** on `POST`, `PUT` and `PATCH`, checked before anything is written:

- `"Anime, H-Comic"`, `"Manga, Hentai"` and `"Anime, H-Game"` mix mainstream and restricted. Any list of `H-Comic`, `Hentai` and `H-Game` is the one `restricted` family and accepted.
- So is a `PUT` or `PATCH` that retypes a franchise into another family than an entry it already holds.

A franchise whose types include a gated type's (`H-Comic`, `Hentai`,
`H-Game`) gains that type's content label on every write, whatever
`content_labels` the body sends.

### Cascade Delete

On a franchise, `cascade=true` deletes every media entry of the franchise the
editor can see, each as its own `DELETE` would, then every series the editor
can see, then the franchise. One commit, all or nothing: a failure part-way is
a **500** "Cascade delete failed; nothing was deleted."

- A media entry or series hidden from the editor stays, with no franchise.
- Returns `{status, message, entries_deleted, series_deleted}`, and logs each deleted record to `deleted_record`.
- On a series it deletes the media entries of the series the editor can see, the same way.

### Merging franchises and series

Beside the shared refusals, a **422** with nothing changed for:

- a franchise of the other family
- two franchises whose combined types are not all franchise types
- a franchise one of whose series shares a name with one of this franchise's (the message names each pair)
- a series of another franchise

The surviving franchise's types become both lists combined, its own first. On
a series, a name of the source that another series of the franchise holds is
not filled.

### What a franchise response adds

`FranchiseResponse`; the expectation is `franchise_expectation`.

- **`entry_count`**, on the list only (`GET /{system_id}` leaves it `null`): how many entries in that franchise the viewer may see. A count that included hidden entries would say they exist, so a guest and an admin can read different numbers for one franchise.
- **`has_relations`**, on the list and the detail ([related records](entity-and-group-routes.md#related-records)).

**A franchise is hidden by its own labels and by its collection's**, and its
series and entries are hidden with it; its collection is not.

---

## Series — `/api/series`

| Method   | Path           | Auth   | Description |
| -------- | -------------- | ------ | ----------- |
| `GET`    | `/`            | Public | List all series. Optional params: `franchise_id` (UUID), `search_query`. |
| `GET`    | `/{system_id}` | Public | One series, by public_id or UUID. |
| `GET`    | `/{system_id}/related` | Public | [The related series](entity-and-group-routes.md#related-records). |
| `PUT`    | `/{system_id}/related` | Admin  | [Replace them](entity-and-group-routes.md#related-records). |
| `POST`   | `/name-matches` | Admin | The duplicate warning (above). |
| `POST`   | `/`            | Admin  | Create a series under the franchise named by `franchise_id` (required; **422** "A series needs a franchise."). Body: `SeriesCreate`. |
| `PUT`    | `/{system_id}` | Admin  | Full update; stamps `updated_at`, as `PATCH` does. Body: `SeriesUpdate`, plus [`related`](entity-and-group-routes.md#related-records). |
| `PATCH`  | `/{system_id}` | Admin  | Partial update. A body naming `franchise_id` is resolved as `PUT` resolves it — a UUID string is the id, any other string a franchise name — and a body not naming it leaves the franchise alone. |
| `DELETE` | `/{system_id}?cascade=` | Admin  | Delete a series. Without `cascade`, its media entries keep existing with `series_id` set to `NULL`. With `cascade=true`, its media entries go too ([as for a franchise](#cascade-delete)). Logs to `deleted_record`. |
| `POST`   | `/{system_id}/merge` | `manage.catalog` | [Merge](entity-and-group-routes.md#merge) series `source_id` into this one: its media entries and everything else it holds move here ([refusals above](#merging-franchises-and-series)). |

**A series is hidden by its own labels and by every group above it**: the
franchise's labels and its collection's, read-time through
`series.franchise_id`. The words are "Series not found." A series' labels hide
its entries, not its franchise or its sibling series.

**`SeriesCreate` / `SeriesUpdate` body (= `SeriesBase`):** `franchise_id`, `series_name_en`, `series_name_cn`, `series_name_roman`, `series_name_jp`, `series_name_alt`, `cover_entry_id`, `type_slots`, `size_group_derived`, `size_group_manual`. No `to_rewatch` field — a series' rewatch marks are read and written through [`/api/plan-next`](personal.md#plan-next--apiplan-next) with `scope=series`.

**Response model:** `SeriesResponse` — the fields above plus `system_id`, `created_at`, `updated_at`, `entry_count` and `has_relations` (both as on a franchise), `my_rating`, `series_expectation` and `content_labels`.
