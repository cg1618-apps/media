# API: collections, franchises and series

Last verified: 2026-12-16

## Collection — `/api/collection`

The optional umbrella tier above Franchise (e.g. Marvel, Type-Moon).

| Method   | Path           | Auth   | Description                                                                                                                                    |
| -------- | -------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`            | Public | List all collections, by sort name (EN, Romaji, CN, Alt, JP - the first filled; [R5](../business-logic/R05-names-shown.md)). Optional query params: `search_query` (searches all five name fields), `limit` (≤2000), `offset`. |
| `GET`    | `/{system_id}` | Public | Get a single collection by public_id or UUID.                                                                                                               |
| `POST`   | `/name-matches` | Admin | The Add and Modify duplicate warning: `{names, exclude_id?}` as a media entry's [`POST /name-matches`](media-entries.md#anime--apianime), answering the visible collections sharing a name (`[{system_id, public_id, name, franchise: null, season: null}]`). Read-only. |
| `POST`   | `/`            | Admin  | Create a collection. Body: `CollectionCreate` plus `rating`, `needs_work` and `content_labels`, saved in the same commit (see "An Add or Modify save is one request"). A refusal is a **422** with a plain message. |
| `PUT`    | `/{system_id}` | Admin  | Full update - Modify's Save. Body: `CollectionUpdate` plus `rating`, `needs_work` and `content_labels`. A changed `no_built_in_orders` rebuilds the built-in orders under it in the same save. |
| `PATCH`  | `/{system_id}` | Admin  | Partial update (used by inline hub edits). Body: raw JSON dict.                                                                                |
| `DELETE` | `/{system_id}` | Admin  | Delete a collection. **Member franchises are NOT deleted** — their `collection_id` is set to `NULL` via the DB constraint. Logs to `deleted_record`. |
| `POST`   | `/{system_id}/merge` | `manage.catalog` | Merge collection `source_id` into this one: its franchises and everything else it holds move here, its blank fields fill this one's, and it is deleted and logged to `deleted_record` - see [R11](../business-logic/R11-people-characters-credits.md#merging-two-duplicate-records). Body: `MergeRequest` (`{source_id}`). 400 into itself; 404 either collection missing or hidden from the caller. Returns `{status, system_id}`, the survivor's. |

**Response model:** `CollectionResponse` (`created_at`/`updated_at` are optional, since a Pull can produce rows without them). Every response carries `content_labels`, the labels on the collection itself, read-only here: the only writer is `PUT /api/content-labels/collection/{collection_id}` (see [`/api/content-labels`](authorization.md#apicontent-labels)). `my_rating` and `collection_expectation` are the viewer's own, null without a rating row; `CollectionCreate` / `CollectionUpdate` do not carry them.

**A labelled collection is hidden.** A collection carrying a label the
viewer's mode lacks is absent from the list, the search and the `collection`
search bucket, and its detail, `PUT`, `PATCH` and `DELETE` answer **404
"Collection not found."** (`DELETE` without the full stop), exactly as for a
collection that does not exist. Its franchises, their series and every entry
under them are hidden with it, read-time — see
[authorization/enforcement.md](../authorization/enforcement.md#visibility-enforcement-enforcementpy).

To list a collection's members, use `GET /api/franchise/?collection_id=<uuid>`.

---

## Franchise — `/api/franchise`

| Method   | Path           | Auth   | Description                                                                                                                                                                   |
| -------- | -------------- | ------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`            | Public | List all franchises, by sort name, as collections are. Optional query params: `collection_id` (UUID — filters to one collection's members), `search_query` (searches across all name fields), `limit`, `offset`. |
| `GET`    | `/{system_id}` | Public | Get a single franchise by public_id or UUID.                                                                                                                                               |
| `GET`    | `/{system_id}/related` | Public | The related franchises the viewer may see, by display name: `PeerRelationRef[]` - `system_id`, `public_id`, `display_name` and `remark`, the remark this franchise's side gives the relation (null when none), and `related_to`, the other franchises on this list it is related to (`[{"kind", "id"}]`). 404 if the franchise is absent or hidden. Takes a public_id or UUID. |
| `PUT`    | `/{system_id}/related` | Admin  | Replace this side's related franchises - the detail page's Related box; Modify sends the list as `related` in the franchise's own `PUT` instead. Body `PeerRelationsReplace`: `{"relations": [{"id", "remark", "also_related_to", "not_related_to"}]}`. The studio route's rules: a new relation also appears on the other franchise with no remark there, one left out is removed from both sides, a blank remark is null, 422 for this franchise itself or one absent or hidden from the writer, relations to franchises the writer cannot see are kept, `also_related_to` relates an item to other franchises on the list as well, and `not_related_to` unrelates it from them. Answers as `GET`. |
| `POST`   | `/name-matches` | Admin | The Add and Modify duplicate warning, as collection's. |
| `POST`   | `/`            | Admin  | Create a franchise. Body: `FranchiseCreate` plus `rating` (with `expectation`), `needs_work` and `content_labels`, saved in the same commit; the label of every gated type the franchise's types name is kept whatever the body sends. A refusal is a **422** with a plain message. |
| `PUT`    | `/{system_id}` | Admin  | Full update of a franchise - Modify's Save. Body: `FranchiseUpdate` plus `rating`, `needs_work` and `content_labels`. A move to another collection rebuilds the built-in orders of both collections, the franchise and its series in the same save. It may also carry `related`, the whole related list as `PUT /{system_id}/related` takes its `relations` (the same items and rules), written in the same commit; left out, the relations stay as they are, and a refused save writes none. |
| `PATCH`  | `/{system_id}` | Admin  | Partial update. Body: raw JSON dict. The viewer's rating and expectation are not columns here; they are written through `PUT /api/me/ratings/franchise/{id}`.                    |
| `DELETE` | `/{system_id}?cascade=` | Admin  | Delete a franchise. Without `cascade`, its series and media entries of every type keep existing with `franchise_id` set to `NULL` (ON DELETE SET NULL). With `cascade=true` (Cascade Delete), every media entry of the franchise the editor can see is deleted as its own `DELETE` would, then every series the editor can see, then the franchise - one commit, all or nothing: a failure part-way is a **500** "Cascade delete failed; nothing was deleted." and nothing is deleted. A media entry or series hidden from the editor stays, with no franchise. Returns `{status, message, entries_deleted, series_deleted}`. Logs each deleted record to `deleted_record`. |
| `POST`   | `/{system_id}/merge` | `manage.catalog` | Merge franchise `source_id` into this one: its series, media entries and everything else it holds move here, its blank fields fill this one's, and it is deleted and logged to `deleted_record` - see [R11](../business-logic/R11-people-characters-credits.md#merging-two-duplicate-records). Body: `MergeRequest`. 400 into itself; 404 either franchise missing or hidden from the caller; 422 a franchise of the other family, whose combined types are not all franchise types, or one of whose series shares a name with one of this franchise's (the message names each pair), nothing changed. The survivor's types become both lists combined, its own first. Returns `{status, system_id}`. |

**Franchise families.** A `franchise_type` whose types span two families
(`FRANCHISE_FAMILY_FOR_TYPE`, see
[entry-types.md](../entry-types.md#franchise-families-franchise_family_for_type-apputilsconstantspy)) is **422** on `POST`,
`PUT` and `PATCH` - `"Anime, H-Comic"`, `"Manga, Hentai"` and `"Anime, H-Game"` mix
mainstream and restricted, while any list of `H-Comic`, `Hentai` and `H-Game`
(`"H-Comic, Hentai, H-Game"`) is the one `restricted` family and accepted. So
is a `PUT` or `PATCH` that retypes a franchise into another family than an
entry it already holds. Both are checked before anything is written. A
franchise whose types include a gated type's (`H-Comic`, `Hentai`, `H-Game`)
gains that type's content label on every write.

**Response model:** `FranchiseResponse`. `my_rating` and `franchise_expectation` are the viewer's own, null without a rating row; `FranchiseCreate` / `FranchiseUpdate` do not carry them.

**A franchise is hidden by its own labels and by its collection's.** One
carrying a label the viewer's mode lacks, or sitting in a collection that
does, is absent from the list and search, and its detail and writes answer
404 as for a franchise that does not exist. Its series and entries are hidden
with it; its collection is not.

**`entry_count`.** The list (`GET /`) sets `entry_count` on every row: how many
entries in that franchise the viewer may see, counted over `media` through
`apply_media_visibility` in one grouped query (`app/services/domain/group_counts.py`).
A count that included hidden entries would say they exist, so a guest and an
admin can read different numbers for one franchise. `GET /{system_id}` leaves
it `null`. The series list sets the same field per series.

**`has_relations`.** The list and `GET /{system_id}` set it on every franchise:
`true` when it relates to at least one franchise the viewer may see
(`FRANCHISE_RELATIONS.attach_has_relations`, two queries for the whole page).
The franchise library's Relation filter reads it.

---

## Series — `/api/series`

| Method   | Path           | Auth   | Description                                                                        |
| -------- | -------------- | ------ | ---------------------------------------------------------------------------------- |
| `GET`    | `/`            | Public | List all series, by sort name, as collections are. Optional params: `franchise_id` (UUID), `search_query`. Each row carries a viewer-filtered `entry_count`, as the franchise list does. |
| `GET`    | `/{system_id}` | Public | Get a single series by public_id or UUID.                                                       |
| `GET`    | `/{system_id}/related` | Public | The related series the viewer may see, by display name: `PeerRelationRef[]` - `kind` (`"series"`), `system_id`, `public_id`, `display_name` and `remark`, the remark this series' side gives the relation (null when none), and `related_to`, the other series on this list it is related to. 404 if the series is absent or hidden. Takes a public_id or UUID. |
| `PUT`    | `/{system_id}/related` | Admin  | Replace this side's related series - the detail page's Related box; Modify sends the list as `related` in the series' own `PUT` instead. Body `PeerRelationsReplace`: `{"relations": [{"id", "remark", "also_related_to", "not_related_to"}]}`. The franchise route's rules: a new relation also appears on the other series with no remark there, one left out is removed from both sides, a blank remark is null, 422 for this series itself or one absent or hidden from the writer, relations to series the writer cannot see are kept, `also_related_to` relates an item to other series on the list as well, and `not_related_to` unrelates it from them. Answers as `GET`. |
| `POST`   | `/name-matches` | Admin | The Add and Modify duplicate warning, as collection's; each match names its franchise. |
| `POST`   | `/`            | Admin  | Create a series under the franchise named by `franchise_id` (required; **422** "A series needs a franchise."). Body: `SeriesCreate` plus `rating`, `needs_work` and `content_labels`, saved in the same commit. |
| `PUT`    | `/{system_id}` | Admin  | Full update - Modify's Save; stamps `updated_at`, as `PATCH` does. Body: `SeriesUpdate` plus `rating`, `needs_work` and `content_labels`. It may also carry `related`, the whole related list as `PUT /{system_id}/related` takes its `relations` (the same items and rules), written in the same commit; left out, the relations stay as they are, and a refused save writes none. |
| `PATCH`  | `/{system_id}` | Admin  | Partial update. Body: raw JSON dict. A body naming `franchise_id` is resolved as `PUT` resolves it - a UUID string is the id, any other string a franchise name - and a body not naming it leaves the franchise alone. The viewer's rating and expectation go through `PUT /api/me/ratings/series/{id}`. |
| `DELETE` | `/{system_id}?cascade=` | Admin  | Delete a series. Without `cascade`, its media entries keep existing with `series_id` set to `NULL`. With `cascade=true`, every media entry of the series the editor can see is deleted too, in one commit, all or nothing (as for a franchise). Logs to `deleted_record`. |
| `POST`   | `/{system_id}/merge` | `manage.catalog` | Merge series `source_id` into this one: its media entries and everything else it holds move here, its blank fields fill this one's, and it is deleted and logged to `deleted_record` - see [R11](../business-logic/R11-people-characters-credits.md#merging-two-duplicate-records). Body: `MergeRequest`. 400 into itself; 404 either series missing or hidden from the caller; 422 a series of another franchise, nothing changed. A name of the source another series of the franchise holds is not filled. Returns `{status, system_id}`. |

**A series is hidden by its own labels and by every group above it.** A
series carrying a label the viewer's mode lacks, or whose franchise is hidden
(by the franchise's labels or its collection's), is absent from the list and
from search, and its detail, `PUT`, `PATCH` and `DELETE` answer **404 "Series
not found."**, exactly as for a series that does not exist. The join is
read-time through `series.franchise_id`. A series' labels hide its entries,
not its franchise or its sibling series.

**`has_relations`.** The list and `GET /{system_id}` set it on every series:
`true` when it relates to at least one series the viewer may see
(`SERIES_RELATIONS.attach_has_relations`), as on a franchise. The series
library's Relation filter reads it.

**`SeriesCreate` / `SeriesUpdate` body (= `SeriesBase`):** `franchise_id`, `series_name_en`, `series_name_cn`, `series_name_roman`, `series_name_jp`, `series_name_alt`, `cover_entry_id`, `type_slots`, `size_group_derived`, `size_group_manual`. No `to_rewatch` field — `series` has no rewatch column or virtual field at all; a series' rewatch marks are read and written through `POST` / `DELETE /api/plan-next/target` with `scope=series` directly (see Plan Next below).

**Response model:** `SeriesResponse` — `SeriesCreate`/`SeriesUpdate` fields above plus `system_id`, `created_at`, `updated_at`, `entry_count` (list only), `has_relations` (list and detail), the viewer's own `my_rating` and `series_expectation` (null without a rating row), and `content_labels`, the series' own labels, read-only here: the only writer is `PUT /api/content-labels/series/{series_id}`.

---

> **Media entry routers.** All twelve media types — `anime`, `anime-movie`, `movies`, `tv-shows`, `cartoon`, `manga`, `book`, `comic`, `game`, `h-comic`, `h-game`, `hentai` — are generated by `make_media_router` from their `MEDIA_REGISTRY` spec (`app/routers/_factory.py`, `app/registry.py`); a type's router file adds only what the factory does not generate, such as its picker search. Every type uses `/{entry_id}` for single-entry paths and exposes the same shape: list (`limit`/`offset`, `search_query`, plus the type's `list_filters`), get, `POST`, `PUT`, `PATCH`, `POST /{entry_id}/complete`, `DELETE`, `POST /name-matches`, and `POST /{entry_id}/merge` (`manage.catalog`; body `MergeRequest` `{source_id}`: media entry `source_id`, of the same type, merged into this one and deleted, logged to `deleted_record` - see [R11](../business-logic/R11-people-characters-credits.md#merging-two-duplicate-records); 400 into itself, 404 either missing or hidden from the caller, 422 a media entry of another type; returns `{status, system_id}`). Most types add one or two Add-tab picker searches — `/search-mal`, `/search-tmdb` (with `/tmdb-imdb-id`), `/search-openlibrary`, `/search-comicvine`, `/search-igdb` — listed in each type's table and described under [Add-tab picker searches](search.md#add-tab-picker-searches). Lists are ordered `created_at` descending. Every list and detail response carries the plan flags, the link fields (credits/tags) — see Credits below — and a `sources` list (`SourceRef[]`; every viewer gets `main` and `other`, and `restricted` only with the `sources_restricted` field group). `POST`, `PUT` and `PATCH` accept an optional `sources` key in the body (`SourceWrite[]`): omitted means leave the existing set alone, `[]` clears it, present-and-non-empty replaces the whole set in list order — the same `nested_collections` seam `units` uses on `book`, popped off the body before the columns are applied. A row's `kind` is `access`, `reference` or `guide` (Guides and Notes, whose names are free text, in `other` or `restricted`); a body carrying a `guide` row in `main` is a **422** ("Guides and Notes rows are other or restricted, never main."), and a body carrying a `guide` row on any type but `game` and `h-game` is a **422** ("Guides and Notes are kept on a game or an h-game only, not on anime."), before anything is written. On `anime` and `anime-movie` the body may also carry `exclusive_source` (one Platform value; `null` or blank clears it), written to its `media_tag` row through the same seam, and a body carrying either key is checked against the exclusive-source rule — **422** naming the platform when the tag has no available `main` access row on it, before anything is written ([P1](../business-logic/P1-add-modify-delete.md#pressing-append-entry-media-entries)). See [data-model/credits-tags-sources.md](../data-model/credits-tags-sources.md#media_source). Every list and detail response carries `cover_image_focus` beside `cover_image_file` — the cover's focal point and zoom, `"X% Y%"`, optionally zoomed (`"X% Y% 1.5"`) or fitted (`"X% Y% fit"`), or `null` for centred ([data-model/images.md](../data-model/images.md#image-focal-points)); `POST`, `PUT` and `PATCH` all accept it (422 on any other shape, `""` stored as `null`; a `PATCH` without the key leaves it alone). `PATCH` writes it explicitly (`_patch_cover_focus`), because it is a `media` column proxied onto the entry and `apply_column_patch` would otherwise ignore it as it ignores `cover_image_file` — and `PATCH` is the tracker's, the detail pages' inline edits' and the Seasonal page's bulk edits' save; the Modify page saves every type by `PUT`. `franchise_id` and `series_id` are `media` columns proxied the same way, and `PATCH` writes them explicitly too (`_patch_parent_links`): a body naming either is resolved as `PUT` resolves it — a UUID string is the id, any other string a name — and family-checked first; a body naming neither leaves both alone. `anime-movie` has no series, so `series_id` in its body is ignored. A `PATCH` that carries one of the acting user's progress counters up to its total (`ep_fin` to `ep_total`; manga `ch_fin` to `ch_total` or `vol_fin` to `vol_total`; a 輕小說 / 小說 book's `vol_fin` to the volume total its row shows, any other book's `ch_fin` to `ch_total`; `issue_fin` to `issue_total`; h-comic's region counter) also finishes the entry as `POST /{entry_id}/complete` would, unless the same body sets a status — see [R12](../business-logic/R12-personal-tracking.md#reaching-the-total-completes-the-row). `POST`, `PUT` and `PATCH` refuse three things with a **422** before anything is kept: an external rating or rank past its limit - `mal_rating`, `imdb_rating` and `imdb_series_rating` outside 0-10, `anilist_rating` outside 0-100, `anilist_rank` or `anilist_popularity_rank` below 1 ("AniList rating must be between 0 and 100." - [R13](../business-logic/R13-ratings.md#external-ratings-and-ranks-mal-anilist-imdb)), where a `PATCH` reads a numeric string as its number, a blank string as `null`, and refuses any other string ("IMDb rating must be a number."); a negative count, total, previous-episode count, runtime, progress value or book unit `position` / `ch_count` ("Episode total cannot be below 0." - [R7](../business-logic/R07-counts-and-totals.md#what-the-server-checks-on-counts-and-totals)), and a write that leaves the acting user's own list row above the total it displays, whether the body sent the progress or lowered the total ("Episodes watched (13) is above the episode total (12)." - [R7](../business-logic/R07-counts-and-totals.md#what-the-server-checks-on-counts-and-totals)). Another account's row never blocks a write.

> **`POST /name-matches`** (`manage.catalog`) is the Add and Modify pages' duplicate warning. Body `{names: {column: value}, exclude_id?: uuid}`: `names` is the form's name columns (any column that is not one of the type's name columns is ignored), `exclude_id` the media entry being modified. Answers the media entries of the type sharing a name with the form, ignoring case, width, spaces and punctuation, each piece of an `*_alt` list a name of its own on both sides, sorted by name: `[{system_id, public_id, name, franchise, season}]` - `name` the display name, `franchise` its franchise's display name or `null`, `season` the `season_part` on the types that have one, else `null`. Only the media entries the caller may see are compared, so a gated type answers `[]` to a session that cannot see it. Read-only and refuses nothing; `[]` when no name is given. `find_name_matches` in `app/services/domain/duplicates.py`; the rule is [R2](../business-logic/R02-duplicates-and-uniqueness.md#duplicate-warning-on-add-and-modify).
