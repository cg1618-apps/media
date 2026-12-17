# API: media entries

Last verified: 2026-12-16

The eight mainstream types. [Games](games.md) and the
[gated types](gated-types.md) have pages of their own.

Every type has the routes in
[API: what every media entry route shares](media-entry-routes.md): list, get,
`POST`, `PUT`, `PATCH`, `/complete`, `DELETE`, `/name-matches` and `/merge`,
with their refusals. Each section below gives the type's own list params, its
bodies and response, its extra routes, and what its `/complete` sets.

The picker searches (`/search-…`) take `?q=` and `limit`, need
`manage.catalog`, and answer as
[Add-tab picker searches](search.md#add-tab-picker-searches) says.
`/mal-prefill/{mal_id}`, also `manage.catalog`, answers the Add form's fields
from one MAL record ([MAL prefill](search.md#mal-prefill)): 404 for an id MAL
does not have, 502 when Tenrai fails, read-only.

## Anime — `/api/anime`

- **List params:** `franchise_id`, `series_id`, `watching_status`, `search_query`, `airing_season` (e.g. `"WIN 2026"`; a `WIN` anime dated December matches the next year), `limit`, `offset`.
- **Bodies:** `AnimeCreate`, `AnimeUpdate`. **Response:** `AnimeResponse`, which includes the computed `cum_ep_fin` and `cum_ep_total` — `ep_previous` plus `ep_fin` / `ep_total`, floats like both.
- **`/complete`:** watching status "Completed", episodes finished, timestamps.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-mal` | Searches MAL anime of every type. `q` required, `limit` 1-50, default 10. |
| `GET` | `/mal-prefill/{mal_id}` | From a MAL anime record. |

`POST` and `PUT` run episode math and domain rules:

- `is_remake` is a boolean that is never empty: a `PUT` sending anything else, `null` included, is 422; a create that omits it is `false`.
- `ep_special` is written as text, a plain number in its shortest form (`17.0` or the JSON number `17.0` → `"17"`) and anything else as typed (`"17.5A"`).

---

## Anime Movie — `/api/anime-movie`

- **List params:** `franchise_id`, `watching_status`, `search_query`, `limit`, `offset`.
- **Bodies:** `AnimeMovieCreate`, `AnimeMovieUpdate`. **Response:** `AnimeMovieResponse`.
- **`/complete`:** watching status "Completed", timestamps; `release_status` becomes `Released`.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-mal` | Searches MAL anime of the Movie and ONA types, one request each, interleaved. |
| `GET` | `/mal-prefill/{mal_id}` | From a MAL anime record. |

- `release_status` defaults to `Not Released`, and `release_type` to `Cinema` (a required fixed choice: 422 on a change to anything but `Cinema` / `ONA` / `Other`).
- On an ONA, create, `PUT` and `PATCH` all keep `release_date_jp` and `release_date_tw` equal — the date the body changed wins, otherwise JP.

---

## Movie — `/api/movies`

- **List params:** `franchise_id`, `series_id`, `watching_status`, `release_status`, `movie_type`, `search_query`.
- **Bodies:** `MovieCreate` (`release_status` defaults to `Not Released`), `MovieUpdate`. **Response:** `MovieResponse`.
- **`/complete`:** watching status "Completed", timestamps; `release_status` becomes `Released`.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-tmdb` | Searches TMDB movies; `external_id` is a TMDB ref such as `movie/603`. |
| `GET` | `/tmdb-imdb-id` | `manage.catalog`. `?ref=movie/603`. Resolves a picked TMDB ref to `{imdb_id, imdb_link}`. 422 on a malformed ref, 404 when TMDB has no IMDb id, 502 when TMDB fails. |

**IMDb pipeline.** The single-entry Replace
(`POST /api/data-control/replace/movie/{entry_id}`) extracts the IMDb ID from
`imdb_link`, then asks each source only while it has something to fill:

- **TMDB**, while a column it fills is empty: length, US release date, director credit, the cover file, or a status still empty or `Not Released`. Its columns are fill-only.
- **OMDb**, only while `imdb_rating` is empty. The rating is overwritten when OMDb answers with one, and `ratings_refreshed_at` is stamped. When the day's quota is spent the entry is saved with TMDB's answer and the route answers 200 with the warning `OMDb: daily quota spent; ratings not refreshed`.

TV Show and Cartoon follow the same rule on their own columns, a Special of
either routed by TMDB's Find
([external-sources/tmdb-omdb.md](../external-sources/tmdb-omdb.md)).

---

## TV Show — `/api/tv-shows`

- **List params:** `franchise_id`, `series_id`, `watching_status`, `airing_status`, `region`, `search_query`.
- **Bodies:** `TVShowCreate`, `TVShowUpdate`. **Response:** `TVShowResponse`.
- **`/complete`:** watching status "Completed", episodes finished, timestamps.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-tmdb` | Searches TMDB TV series; `external_id` is a ref such as `tv/1399`. |
| `GET` | `/tmdb-imdb-id` | `?ref=tv/1399`. As on Movie. |

---

## Cartoon — `/api/cartoon`

- **List params:** `franchise_id`, `series_id`, `watching_status`, `airing_status`, `search_query`.
- **Bodies:** `CartoonCreate`, `CartoonUpdate`. **Response:** `CartoonResponse`.
- **`/complete`:** watching status "Completed", episodes finished, timestamps.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-tmdb` | Searches TMDB movies and TV series together (`/search/multi`). |
| `GET` | `/tmdb-imdb-id` | `?ref=movie/…` or `tv/…`. As on Movie. |

---

## Manga — `/api/manga`

- **List params:** `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `search_query`.
- **Bodies:** `MangaCreate`, `MangaUpdate`. **Response:** `MangaResponse`.
- **`/complete`:** reading status "Completed", volumes and chapters finished, serialization status.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-mal` | Searches MAL manga, excluding light novels and novels. |
| `GET` | `/mal-prefill/{mal_id}` | From a MAL manga record. |

`next_vol_release_date_jp` and `next_vol_release_date_tw` — when the next
volume comes out — are ordinary optional fields on every body and the
response, checked as `release_date` is: a value that is not `YYYY`, `YYYY-MM`
or `YYYY-MM-DD` (after normalising) is a 422, and a blank is `null`.

---

## Book — `/api/book`

- **List params:** `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `search_query`.
- **Bodies:** `BookCreate`, `BookUpdate`. **Response:** `BookResponse`.
- **`DELETE`** takes the `book_unit` rows too (`ON DELETE CASCADE`), their cover attachments released with the book's.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-mal` | Searches MAL light novels and novels. |
| `GET` | `/mal-prefill/{mal_id}` | From a MAL manga record (MAL files novels as manga). |
| `GET` | `/search-openlibrary` | Searches Open Library works; `external_id` is the `OL…W` id. |

**`/complete`** sets the reading status "Completed" and the serialization
status 完結 unless it is 腰斬. No total is changed. Progress:

- volumes finished = the volume total the row displays (TW or original), unchanged on a chapter or arc display
- a volume-only book (輕小說, 小說) stops there, its arc and chapter progress untouched
- otherwise, with arc rows, every arc is closed and chapters = their counts' sum; with none, chapters = the chapter total when known

### `units`: the `book_unit` child rows

`POST`, `PUT` and `PATCH` accept an optional `units: BookUnitWrite[]` array
(`write_book_units`). A missing `units` key leaves the existing rows
untouched; an empty array `[]` deletes them all. Each item:

- `system_id` (optional) — present on an item to update that existing row,
  absent to insert a new one. Separately: any **existing** row whose
  `system_id` appears in no item of the array is **deleted** — deletion is
  by the array omitting an id, not by an item lacking the field.
- `unit_kind` — one of `volume`, `arc`, `story`, `chapter`, and one the
  book's `type` holds: `輕小說` and `小說` volume only, `網路小說` arc only,
  `短篇集`, `指南/設定集` and `其他` volume, story and chapter. Checked on
  change: a new or re-kinded unit, or every unit when the type changes. Anything else is
  **422** - `"A 小說 holds volume units, not arc; change or remove those
  units first."`, or `"Unit kind 'x' is not on its list (...)."` - before
  anything is written.
- `position` (float, required) — order within the book; not unique.
- `unit_key`, `name_cn`, `name_en` (all optional strings).
- `ch_count` (optional float) — only meaningful on `unit_kind = "arc"`; on
  any other kind it is stored as `null`, whatever the client sent.
- `release_date_jp`, `release_date_tw` (optional strings, any kind) — the
  unit's own release dates in the partial-ISO format. A malformed value is a
  422 on every write, `PATCH` included. A blank is `null`.

Each unit in a response also carries `cover_image_file`, the unit's cover. It
is not a `units` item field: the cover is set and removed through the image
library ([`/api/images`](images.md#images--apiimages), owner type `book-unit`), and a
units save leaves it as it is.

The list (`GET /`) carries every book's `units`, dates and covers included,
which is all Future Releases needs to list upcoming units under their books;
there is no separate units read.

A unit's `my_rating` and `remark` are **each reader's own**: served on each
unit for the viewer, `null` for anyone with none, and written only through
[`PUT /api/me/book-units/{unit_id}`](personal.md#my-ratings--apime). An item
that names either has the key ignored, so a units save neither files the
writer's opinion nor clears anybody's.

The response's `units` array (`BookUnitResponse[]`) mirrors the same fields
plus `system_id` and a computed **`display_key`**, never stored: an explicit
`unit_key` if set, otherwise a generated label like `"Vol 1"` / `"Arc 2"`
([options/constants.md](../options/constants.md#book-unit-kinds-apputilsconstantspy)).

Every write (create, update and patch, whether or not it carries `units`) recomputes
`arc_total`, `ch_total`, `ch_fin` from the book's arc rows and normalises
`arc_fin`/`ch_fin_in_arc` — see
[R12](../business-logic/R12-personal-tracking.md#book-progress-through-arcs-and-chapters).

---

## Comic — `/api/comic`

Western comic runs, enriched from Comic Vine by volume ID
([Fill](data-control.md#fill) and [Replace](data-control.md#replace)).

- **List params:** `franchise_id`, `series_id`, `reading_status`, `serialization_status`, `search_query`.
- **Bodies:** `ComicCreate`, `ComicUpdate`. **Response:** `ComicResponse`.
- **`/complete`:** reading status "Completed", serialization status `完結` unless it is `腰斬`, issues finished and total snapped to the higher of the two.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/search-comicvine` | Searches Comic Vine volumes so the right run can be identified; `detail` carries the publisher and issue count. |
