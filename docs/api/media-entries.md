# API: media entries

Last verified: 2026-12-16

## Anime — `/api/anime`

| Method   | Path           | Auth   | Description                                                                                                    |
| -------- | -------------- | ------ | -------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`            | Public | List anime. Optional params: `franchise_id`, `series_id`, `watching_status`, `search_query`, `airing_season` (e.g. `"WIN 2026"`; a `WIN` anime dated December matches the next year), `limit`, `offset`. |
| `GET`    | `/search-mal`  | `manage.catalog` | `?q=` (required), `limit` (1-50, default 10). Searches MAL anime of every type. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/mal-prefill/{mal_id}` | `manage.catalog` | The Add form's fields from one MAL anime record — see [MAL prefill](search.md#mal-prefill). 404 for an id MAL does not have, 502 when Tenrai fails. Read-only. |
| `GET`    | `/{entry_id}` | Public | Get a single anime entry by public_id or UUID.                                                                              |
| `POST`   | `/`            | Admin  | Create an anime entry. Runs episode math and domain rules. Body: `AnimeCreate`.                                |
| `PUT`    | `/{entry_id}` | Admin  | Full update. Runs episode math and domain rules. Body: `AnimeUpdate`. `is_remake` is a boolean that is never empty: a save sending anything else, `null` included, is 422; a create that omits it is `false`. Both write `ep_special` as text, a plain number in its shortest form (`17.0` or the JSON number `17.0` -> `"17"`) and anything else as typed (`"17.5A"`). |
| `PATCH`  | `/{entry_id}` | Admin  | Partial update (e.g. +1 episode). Body: raw JSON dict — see the shared PATCH semantics above.    |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (watching status to "Completed", episodes finished, timestamps).             |
| `DELETE` | `/{entry_id}` | Admin  | Delete an anime entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                  |

**Response model:** `AnimeResponse` (includes computed fields `cum_ep_fin`, `cum_ep_total` - `ep_previous` plus `ep_fin` / `ep_total`, floats like both)

---

## Anime Movie — `/api/anime-movie`

| Method   | Path           | Auth   | Description                                                                                |
| -------- | -------------- | ------ | ------------------------------------------------------------------------------------------ |
| `GET`    | `/`            | Public | List all anime movies. Optional params: `franchise_id`, `watching_status`, `search_query`, `limit`, `offset`. |
| `GET`    | `/search-mal`  | `manage.catalog` | `?q=`, `limit`. Searches MAL anime of the Movie and ONA types, one request each, interleaved. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/mal-prefill/{mal_id}` | `manage.catalog` | The Add form's fields from one MAL anime record — see [MAL prefill](search.md#mal-prefill). 404 / 502 as anime's. Read-only. |
| `GET`    | `/{entry_id}` | Public | Get a single anime movie entry by public_id or UUID.                                                    |
| `POST`   | `/`            | Admin  | Create an anime movie entry. Body: `AnimeMovieCreate`: `release_status` defaults to `Not Released` and `release_type` to `Cinema` (a required fixed choice: 422 on a change to anything but `Cinema` / `ONA` / `Other`). On an ONA, create, `PUT` and `PATCH` all keep `release_date_jp` and `release_date_tw` equal - the date the body changed wins, otherwise JP. |
| `PUT`    | `/{entry_id}` | Admin  | Full update. Body: `AnimeMovieUpdate`.                                                     |
| `PATCH`  | `/{entry_id}` | Admin  | Partial update (e.g. watching status, rating). Body: raw JSON dict.                        |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (watching status to "Completed", timestamps); `release_status` becomes `Released`. |
| `DELETE` | `/{entry_id}` | Admin  | Delete an anime movie entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.        |

**Response model:** `AnimeMovieResponse`

---

## Movie — `/api/movies`

| Method   | Path                   | Auth   | Description                                                                                                             |
| -------- | ---------------------- | ------ | ----------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`                    | Public | List all movie entries. Optional params: `franchise_id`, `series_id`, `watching_status`, `release_status`, `movie_type`, `search_query`. |
| `GET`    | `/search-tmdb`         | `manage.catalog` | `?q=`, `limit`. Searches TMDB movies; `external_id` is a TMDB ref such as `movie/603`. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/tmdb-imdb-id`        | `manage.catalog` | `?ref=movie/603`. Resolves a picked TMDB ref to `{imdb_id, imdb_link}`. 422 on a malformed ref, 404 when TMDB has no IMDb id, 502 when TMDB fails. |
| `GET`    | `/{entry_id}`          | Public | Get a single movie entry by public_id or UUID.                                                                                       |
| `POST`   | `/`                    | Admin  | Create a movie entry. Body: `MovieCreate`; `release_status` defaults to `Not Released`. |
| `PUT`    | `/{entry_id}`          | Admin  | Full update of a movie entry. Body: `MovieUpdate`. |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update (e.g. watching status, rating). Does not re-run pipeline. Body: raw JSON dict.                           |
| `DELETE` | `/{entry_id}`          | Admin  | Delete a movie entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (watching status to "Completed", timestamps); `release_status` becomes `Released`.               |

**Response model:** `MovieResponse`

**IMDb pipeline:** the single-entry Replace (`POST /api/data-control/replace/movie/{entry_id}`, which the Add and Modify pages call after a save) extracts the IMDb ID from `imdb_link`, then asks TMDB only while a column it fills is empty (length, US release date, director credit, the cover file, or a status still empty or `Not Released`) and OMDb only while `imdb_rating` is empty. TMDB's columns are fill-only; the IMDb rating is overwritten when OMDb answers with one, and `ratings_refreshed_at` is stamped. When the day's OMDb quota is spent the entry is saved with TMDB's answer and the route answers 200 with the warning `OMDb: daily quota spent; ratings not refreshed`. TV Show and Cartoon follow the same rule on their own columns, a Special of either routed by TMDB's Find ([external-sources/tmdb-omdb.md](../external-sources/tmdb-omdb.md)). `POST /` and `PUT /{entry_id}` fetch nothing.

---

## TV Show — `/api/tv-shows`

| Method   | Path                    | Auth   | Description                                                                                                                    |
| -------- | ----------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------ |
| `GET`    | `/`                     | Public | List all TV shows. Optional params: `franchise_id`, `series_id`, `watching_status`, `airing_status`, `region`, `search_query`. |
| `GET`    | `/search-tmdb`          | `manage.catalog` | `?q=`, `limit`. Searches TMDB TV series; `external_id` is a ref such as `tv/1399`. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/tmdb-imdb-id`         | `manage.catalog` | `?ref=tv/1399`. As on Movie. |
| `GET`    | `/{entry_id}`         | Public | Get a single TV show entry by public_id or UUID.                                                                                            |
| `POST`   | `/`                     | Admin  | Create a TV show entry. Body: `TVShowCreate`.                       |
| `PUT`    | `/{entry_id}`         | Admin  | Full update of a TV show entry. Body: `TVShowUpdate`. |
| `PATCH`  | `/{entry_id}`         | Admin  | Partial update (e.g. inline ratings). Does not re-run pipeline. Body: raw JSON dict.                                           |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (watching status to "Completed", episodes finished, timestamps).                                        |
| `DELETE` | `/{entry_id}`         | Admin  | Delete a TV show entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                        |

**Response model:** `TVShowResponse`

---

## Cartoon — `/api/cartoon`

| Method   | Path                    | Auth   | Description                                                                                                                        |
| -------- | ----------------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`                     | Public | List all cartoons. Optional params: `franchise_id`, `series_id`, `watching_status`, `airing_status`, `search_query`. |
| `GET`    | `/search-tmdb`          | `manage.catalog` | `?q=`, `limit`. Searches TMDB movies and TV series together (`/search/multi`). Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/tmdb-imdb-id`         | `manage.catalog` | `?ref=movie/…` or `tv/…`. As on Movie. |
| `GET`    | `/{entry_id}`         | Public | Get a single cartoon entry by public_id or UUID.                                                                                                |
| `POST`   | `/`                     | Admin  | Create a cartoon entry. Body: `CartoonCreate`.                          |
| `PUT`    | `/{entry_id}`         | Admin  | Full update of a cartoon entry. Body: `CartoonUpdate`.                    |
| `PATCH`  | `/{entry_id}`         | Admin  | Partial update. Does not re-run pipeline. Body: raw JSON dict.                                                                     |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (watching status to "Completed", episodes finished, timestamps).                                            |
| `DELETE` | `/{entry_id}`         | Admin  | Delete a cartoon entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                            |

**Response model:** `CartoonResponse`

---

## Manga — `/api/manga`

| Method   | Path                   | Auth   | Description                                                                                                                          |
| -------- | ---------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------ |
| `GET`    | `/`                    | Public | List all manga. Optional params: `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `search_query`. |
| `GET`    | `/search-mal`          | `manage.catalog` | `?q=`, `limit`. Searches MAL manga, excluding light novels and novels. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/mal-prefill/{mal_id}` | `manage.catalog` | The Add form's fields from one MAL manga record — see [MAL prefill](search.md#mal-prefill). 404 / 502 as anime's. Read-only. |
| `GET`    | `/{entry_id}`          | Public | Get a single manga entry by public_id or UUID.                                                                                                    |
| `POST`   | `/`                    | Admin  | Create a manga entry. Body: `MangaCreate`.                                  |
| `PUT`    | `/{entry_id}`          | Admin  | Full update of a manga entry. Body: `MangaUpdate`.                            |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update. Does not re-run pipeline. Body: raw JSON dict.                                                                       |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (reading status to "Completed", volumes/chapters finished, serialization status).                             |
| `DELETE` | `/{entry_id}`          | Admin  | Delete a manga entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                                |

**Response model:** `MangaResponse`

`next_vol_release_date_jp` and `next_vol_release_date_tw` - when the next
volume comes out - are ordinary optional fields on every body and the
response, in the partial-ISO release format and validated by the same
`release_date_validator` as `release_date`: a value that is not `YYYY`,
`YYYY-MM` or `YYYY-MM-DD` (after normalising) is a 422, and a blank is `null`.

---

## Book — `/api/book`

| Method   | Path                   | Auth   | Description                                                                                                                           |
| -------- | ---------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`                    | Public | List all books. Optional params: `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `search_query`. `units` are eagerly loaded (`selectinload`) on every row. |
| `GET`    | `/search-mal`          | `manage.catalog` | `?q=`, `limit`. Searches MAL light novels and novels. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/mal-prefill/{mal_id}` | `manage.catalog` | The Add form's fields from one MAL manga record (MAL files novels as manga) — see [MAL prefill](search.md#mal-prefill). 404 / 502 as anime's. Read-only. |
| `GET`    | `/search-openlibrary`  | `manage.catalog` | `?q=`, `limit`. Searches Open Library works; `external_id` is the `OL…W` id. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |
| `GET`    | `/{entry_id}`          | Public | Get a single book entry by public_id or UUID.                                                                                                      |
| `POST`   | `/`                    | Admin  | Create a book entry. Body: `BookCreate`.                                      |
| `PUT`    | `/{entry_id}`          | Admin  | Full update of a book entry. Body: `BookUpdate`.                                |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update. Does not re-run pipeline. Body: raw JSON dict.                                                                        |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields: reading status "Completed"; volumes finished = the volume total the row displays (TW or original), unchanged on a chapter or arc display; a volume-only book (輕小說, 小說) stops there, its arc and chapter progress untouched; otherwise with arc rows every arc closed and chapters = their counts' sum, otherwise chapters = the chapter total when known; serialization status 完結 unless it is 腰斬. No total is changed. |
| `DELETE` | `/{entry_id}`          | Admin  | Delete a book entry. `book_unit` rows cascade-delete (`ON DELETE CASCADE`), their cover attachments released with the book's. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`. |

**Response model:** `BookResponse`

**`units` — the `book_unit` child rows.** `POST`/`PUT` bodies accept an
optional `units: BookUnitWrite[]` array (`BookCreate`/`BookUpdate`, via
`BookBase.units`), and so does `PATCH`: the router lifts `units` out of
every write body before the row is touched (`MediaTypeSpec.nested_collections`)
and hands it to `write_book_units`. A missing `units` key leaves the
existing rows untouched; an empty array `[]` deletes them all. Each item:

- `system_id` (optional) — present on an item to update that existing row,
  absent to insert a new one. Separately: any **existing** row whose
  `system_id` appears in no item of the array is **deleted** — deletion is
  by the array omitting an id, not by an item lacking the field.
- `unit_kind` — one of `volume`, `arc`, `story`, `chapter`, and one the
  book's `type` holds: `輕小說` and `小說` volume only, `網路小說` arc only,
  `短篇集`, `指南/設定集` and `其他` volume, story and chapter
  (`check_book_unit_kinds`). Checked on change: a unit whose kind the save
  leaves as it is, under a type it leaves as it is, is not checked; a new or
  re-kinded unit, or every unit when the type changes, is. Anything else is
  **422** - `"A 小說 holds volume units, not arc; change or remove those
  units first."`, or `"Unit kind 'x' is not on its list (...)."` - before
  anything is written.
- `position` (float, required) — order within the book; not unique.
- `unit_key`, `name_cn`, `name_en` (all optional strings).
- `ch_count` (optional float) — only meaningful on `unit_kind = "arc"`; the
  router (`write_book_units`) forces it to `null` on any other kind before
  the row is written, regardless of what the client sent, so a re-kinded row
  cannot trip `ck_book_unit_ch_count_arc_only`.
- `release_date_jp`, `release_date_tw` (optional strings, any kind) — the
  unit's own release dates in the partial-ISO format. A malformed value is a
  422 on every write: `BookUnitWrite`'s `release_date_validator` answers it on
  `POST` / `PUT`, and `write_book_units` on `PATCH`, whose body is a raw dict.
  A blank is `null`.

Each unit in a response also carries `cover_image_file`, the unit's cover. It
is not a `units` item field: the cover is set and removed through the image
library ([`/api/images`](images.md#images--apiimages), owner type `book-unit`), and a
units save leaves it as it is.

The list (`GET /`) carries every book's `units`, dates and covers included,
which is all Future Releases needs to list upcoming units under their books;
there is no separate units read.

An item carries **no** `my_rating` or `remark`: a unit's rating and remark
are each reader's own, written through
[`PUT /api/me/book-units/{unit_id}`](personal.md#my-ratings--apime). An item that still
names either has the key ignored, as every catalogue write ignores a personal
field, so a units save neither files the writer's opinion nor clears anybody's.

The response's `units` array (`BookUnitResponse[]`) mirrors the same fields
plus `system_id` and a computed field, **`display_key`**: an explicit
`unit_key` if set, otherwise a generated label like `"Vol 1"` / `"Arc 2"`
(`unit_display_key`, prefix from `BOOK_UNIT_KEY_PREFIX` — see
[options/constants.md](../options/constants.md#book-unit-kinds-apputilsconstantspy)). `display_key`
is display-time only; it is never stored.

Every write (create, update and patch, whether or not it carries `units`) recomputes
`arc_total`, `ch_total`, `ch_fin` from the book's arc rows and normalises
`arc_fin`/`ch_fin_in_arc` — see
[R12](../business-logic/R12-personal-tracking.md#book-progress-through-arcs-and-chapters).

---

## Comic — `/api/comic`

Western comic runs. Enriched from Comic Vine by volume ID — see the Comic
Fill/Replace notes under Data Control below.

| Method   | Path                   | Auth   | Description                                                                                                                           |
| -------- | ---------------------- | ------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| `GET`    | `/`                    | Public | List all comics. Optional params: `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `search_query`. |
| `GET`    | `/{entry_id}`          | Public | Get a single comic entry by public_id or UUID.                                                                                                     |
| `POST`   | `/`                    | Admin  | Create a comic entry. Body: `ComicCreate`. |
| `PUT`    | `/{entry_id}`          | Admin  | Full update of a comic entry. Body: `ComicUpdate`.        |
| `PATCH`  | `/{entry_id}`          | Admin  | Partial update. Does not re-run pipeline. Body: raw JSON dict.                                                                        |
| `POST`   | `/{entry_id}/complete` | Admin  | Sets completion fields (reading status to "Completed", serialization status to `完結` unless it is `腰斬`, issues finished/total snapped to the higher of the two). |
| `DELETE` | `/{entry_id}`          | Admin  | Delete a comic entry. Deletes its cast rows and voices and its image attachments; the attached image, and the downloaded cover file, go too unless anything else uses them. Logs to `deleted_record`.                                                 |
| `GET`    | `/search-comicvine`   | `manage.catalog` | `?q=`, `limit`. Searches Comic Vine volumes so the right run can be identified; `detail` carries the publisher and issue count. Returns `ExternalSearchResult[]` (see [Add-tab picker searches](search.md#add-tab-picker-searches)); 502 with a `detail` when the source fails. |

**Response model:** `ComicResponse`

---
