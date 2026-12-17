# API: search

Last verified: 2026-12-16

## Add-tab picker searches

Each Add tab can identify a new entry against the outside database Fill reads
it from, so the admin picks the right record instead of pasting a link. Every
search is a `GET ?q=&limit=` on the type's own prefix, needs
`manage.catalog` - and, on hentai and h-comic, a mode that shows the type, or
it is a 404 (`app/routers/_gated_type.py`) - and answers with the same shape,
`ExternalSearchResult` (`app/schemas/external_search.py`):

| Field | Meaning |
| --- | --- |
| `external_id` | The source's id as a string — a MAL, IGDB or Comic Vine number, an Open Library `OL…W`, or a TMDB ref (`movie/603`, `tv/1399`). |
| `link` | The record's public page: the value the type's `*_link` column holds. |
| `title` | The source's main title or name. |
| `title_alt` | A second name that tells two results apart (English or native title, subtitle, kanji name), or `null`. |
| `year` | Release, first-air or first-publish year, or `null`. |
| `detail` | One short disambiguating line — `TV · 28 eps`, `Marvel · 75 issues`, an author, platforms — or `null`. |
| `cover_url` | A remote thumbnail, or `null`. Never downloaded; it is only shown in the picker. |

| Route | Source |
| --- | --- |
| `/api/anime/search-mal`, `/api/anime-movie/search-mal`, `/api/manga/search-mal`, `/api/book/search-mal`, `/api/hentai/search-mal`, `/api/h-comic/search-mal`, `/api/person/search-mal`, `/api/character/search-mal` | MyAnimeList, through Tenrai |
| `/api/book/search-openlibrary` | Open Library |
| `/api/movies/search-tmdb`, `/api/tv-shows/search-tmdb`, `/api/cartoon/search-tmdb` | TMDB |
| `/api/person/search-imdb` | TMDB people (IMDb has no public search) |
| `/api/comic/search-comicvine` | Comic Vine |
| `/api/game/search-igdb`, `/api/h-game/search-igdb` | IGDB |
| `/api/game/igdb-names/{igdb_id}`, `/api/h-game/igdb-names/{igdb_id}` | IGDB, the picked game's CN and JP names ([below](#igdb-names)) |

Movie, TV show and cartoon rows are keyed by IMDb id, which a TMDB search
result does not carry. So the SPA resolves only the result the admin picks,
with `GET /api/<type>/tmdb-imdb-id?ref=<external_id>` →
`{imdb_id, imdb_link}`: 422 on a malformed ref, 404 when TMDB knows no IMDb
id for the title, 502 when TMDB fails. A person picked in the IMDb search is
resolved the same way through `GET /api/person/tmdb-imdb-id?ref=person/<id>`,
which answers the IMDb **name** id (`nm…`) and its
`https://www.imdb.com/name/<nm>/` link.

### MAL prefill

A MAL pick on the anime, anime movie, manga, book, hentai or h-comic tab goes
one step further: `GET /api/<type>/mal-prefill/{mal_id}` (`anime`,
`anime-movie`, `manga`, `book`, `hentai`, `h-comic`; `manage.catalog`, and on
the two gated types a mode that shows the type) answers a flat object of **form field
names** to values, with every null left out, and the SPA fills only the
fields the admin left blank. It carries exactly what that type's MAL autofill
writes on Fill and Replace, under the same conditions, plus MAL's English and
Japanese titles, its synonyms as the alternative name, and - on the four
ungated types - the credits:

| Type | Fields |
| --- | --- |
| `anime` | `anime_name_en`, `anime_name_jp`, `anime_name_alt`, `airing_type`, `airing_status`, `release_season`, `release_date_jp`, `release_date_tw` (not on an `airing_type` of `Movie`), `ep_total`, `runtime_min`, `mal_rating`, `mal_rank`, `studio` |
| `anime-movie` | `anime_movie_name_en`, `anime_movie_name_jp`, `anime_movie_name_alt`, `release_status`, `release_date_jp`, `length_min` (MAL's duration in whole minutes), `release_type` (MAL's `Movie` → `Cinema`, `ONA` → `ONA`, any other type → `Other`), `release_date_tw` (an ONA only, equal to `release_date_jp`), `mal_rating`, `mal_rank`, `studio` |
| `manga` | `manga_name_en`, `manga_name_jp`, `manga_name_alt`, `serialization_status`, `release_date`, `end_date`, `vol_total` and `ch_total` (only when the status is `完結`), `mal_rating`, `mal_rank`, `author_plot` (MAL's Story), `author_draw` (Art) |
| `book` | `book_name_en`, `book_name_jp`, `book_name_alt`, `serialization_status`, `release_date_jp`, `end_date`, `vol_total_original` and `ch_total` (only when `完結`), `mal_rating`, `mal_rank`, `author` (Story), `illustrator` (Art) |
| `hentai` | `hentai_name_en`, `hentai_name_jp`, `hentai_name_alt`, `airing_status`, `release_date` (MAL's aired date), `ep_total` |
| `h-comic` | `h_comic_name_en`, `h_comic_name_jp`, `h_comic_name_alt`, `serialization_status`, `release_date`, `end_date`. Not `ch_total`: the autofill fills it on a KR entry alone, and the Add form has no region until the admin picks one, so the save's autofill decides. |

`mal_rank` is a string, as the column is; the credit fields are comma-joined
names, as the form holds them, and so is `<type>_name_alt`. A credited studio or person is matched the way
the MAL autofill matches it ([R11](../business-logic/R11-people-characters-credits.md#credits-each-entry-type-takes-and-how-credited-names-are-matched)):
a match is named by one of its own names that the save path resolves back to
it — its display name when that does — and anything else by MAL's name, a
person's in western order. The cover and the Official/Twitter reference rows
are not in it; the single-entry Replace that runs after the save fetches those. The route never creates or links
a row. One attempt, no retry: 404 when MAL has no such id, 502 with a
`detail` when Tenrai fails.

### IGDB names

An IGDB pick on the game or h-game tab goes one step further:
`GET /api/game/igdb-names/{igdb_id}` or `/api/h-game/igdb-names/{igdb_id}`
(`manage.catalog`; `app/routers/_external_search.py`, `run_igdb_names`)
answers the Chinese and Japanese names IGDB holds for the picked game:

```json
{"name_cn": "巫師3：狂獵", "name_jp": "ウィッチャー3 ワイルドハント"}
```

Either value is `null` when IGDB holds no name that qualifies. `name_cn` is
a Traditional Chinese name only - the `zh-TW` localization, else an
alternative name whose comment says Chinese and traditional; `name_jp` is the
`ja-JP` localization, else an alternative name whose comment says Japanese
and is not a romanization. The rule and what IGDB actually holds are in
[external-sources/igdb.md](../external-sources/igdb.md#cn-and-jp-names-for-a-pick).
The SPA fills each into the form's CN and JP name fields only where they are
blank. One IGDB request, one attempt, not cached: 404 when IGDB has no game
with the id, 502 with a `detail` when IGDB fails or is not configured, 422
for an id below 1. The route never writes anything.

A search that cannot be answered — the source is down, refuses the request,
or its key is not configured — is a **502** whose `detail` says which, never
an empty list, so the picker can tell "no such title" from "Comic Vine is
down". Results are cached per process for ten minutes; how each source is
called, and why a search does not retry, is in
[external-sources/picker-searches.md](../external-sources/picker-searches.md#add-tab-picker-searches).

---

## Search — `/api/search`

Cross-type search. One request covers every named table, so the nav dropdown and
the `/search` page each make a single call instead of fanning out over twelve
list endpoints.

| Method | Path | Auth   | Description                                     |
| ------ | ---- | ------ | ----------------------------------------------- |
| `GET`  | `/`  | `view.search` | Every entry, group, season and staff record matching a query; characters on request. |

**Query parameters**

| Name    | Default | Description                                                                                    |
| ------- | ------- | ---------------------------------------------------------------------------------------------- |
| `q`     | `""`    | Search text. Empty or all-punctuation returns empty buckets, never the whole collection.       |
| `scope` | `all`   | One bucket key, or `all`. An unrecognised value is a `422`.                                    |
| `limit` | `500`   | Cap per bucket, 1–2000.                                                                        |
| `characters` | `false` | `true` adds a `character` bucket, searched at `scope=all` only. The `/search` page sends it; the nav dropdown does not. |

**Matching.** The query and every name column are lowercased and stripped of
whitespace and punctuation before the substring test, so `re zero` finds
`Re:Zero`. This mirrors the frontend's `cleanString` (`frontend/src/lib/naming.js`)
and runs in SQL via `translate()`; the two character lists are kept in step by
hand, in `app/services/domain/search.py`. Note that `%` is on the stripped list
and `_` is not, which is why the `LIKE` autoescapes.

**Ordering.** Within a bucket, whole-title matches come first, then the type's
name column ascending (`comic` sorts on `comic_name_en`, `seasonal` descending;
`person`, `studio`, `publisher` and `character` sort on
`COALESCE(name_en, name_cn, name_jp, name_alt)`,
because their display name is a per-row choice among four nullable columns and
no single column can order them).
Sorting in SQL rather than after the fact means an exact match cannot be cut by
`limit` before it is floated.

**Entry rows.** A media bucket's rows are the rows that type's list endpoint
returns, with the same non-column fields attached by the same helper
(`attach_entry_list_fields`, `app/services/domain/entry_fields.py`): the
caller's own status, progress and rating, sources, content labels, plan flags
and game copies. A search card and a library card therefore cannot
disagree; a logged-out caller gets the personal fields empty, as on the list
routes.

**Response:** `SearchResponse`

```
{
  "query": "gundam",
  "scope": "all",
  "results": {
    "collection": [...], "franchise": [...], "series": [...],
    "anime": [...], "anime-movie": [...], "movie": [...], "tv-show": [...],
    "cartoon": [...], "manga": [...], "book": [...], "comic": [...],
    "game": [...], "h-comic": [...], "h-game": [...], "hentai": [...],
    "seasonal": [...], "person": [...], "studio": [...], "publisher": [...],
    "character": [...]
  }
}
```

**Which buckets a response carries.** A bucket is present only for a type
the viewer may see, and a type it may not see has **no key at all** — not an
empty bucket, which would still say the type exists. This holds whatever the
scope and whether or not `q` is empty (`_viewer_may_search`,
`app/services/domain/search.py`; `SearchBuckets`, `app/routers/search.py`):

| Bucket | Present when |
| --- | --- |
| `collection`, `franchise`, `series`, `seasonal` | always |
| each media type (`anime` … `hentai`) | the role holds `media_type.<type>` |
| a gated type (`h-comic`, `h-game`, `hentai`) | as above, **and** the mode shows the type's label — which is `unrestricted` for all three |
| `person`, `studio`, `publisher` | the viewer holds `view.person`, `view.studio`, `view.publisher` |
| `character` | `characters=true` **and** the viewer holds `view.character` |

A present bucket is empty for the types the scope did not ask about. A
`scope` naming a bucket the viewer may not see is accepted and answers with
every present bucket empty. The admin account holds no `view.search`, so the
route answers it **401**, as it does a guest. The SPA reads every bucket as
`results[type] ?? []`, so an absent bucket draws no section, no tab and no
count. An h-comic row carries its derived `animation_status`,
as on its own list. Rows carry the same response schema as that type's own list endpoint —
plan flags, link fields, RBAC visibility, and field gating all included.

**People, studios and publishers.** `person`, `studio` and `publisher` are
searchable across all four name columns and carry the same
`PersonResponse` / `StudioResponse` / `PublisherResponse` the
library endpoints return, `credit_count` included — computed here for the whole
bucket in one `filter_visible_pairs` call rather than per row, so the number
matches `/api/person/` and `/api/studio/` without the N+1. Every row also
carries `media_types` and `restricted`, a person `display_photo_file` and `display_photo_focus`, and a studio or publisher `display_logo_file` and `display_logo_focus`, from
the same one-pass resolver its own list uses (`entity_photos.person_media` for
people, `credits.credit_summaries` for studios and publishers). The rows go through
the same shared-record rule as their lists
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)), so a person, studio or
publisher whose every connection is hidden, or which is rated above the
viewer's access mode, is absent from its bucket. The
`collection`, `franchise` and `series` buckets go through the tier's own
visibility gate, so a group hidden by its own labels or by a group above it is
absent, and each row carries its `content_labels`.

**Characters.** With `characters=true` the response carries a `character`
bucket for a viewer holding `view.character`; without either there is no such
key, so the nav dropdown never sees one.
The bucket matches `name_en`, `name_cn`, `name_jp` and `name_alt` with the
same normalisation and exact-first ordering as every other bucket, and is
filled at `scope=all` only — at any other scope it is present and empty.
`character` is not a scope: `scope=character` is a `422`. Rows are the
`CharacterResponse` `GET /api/character/` returns, `casting_count`, the
resolved picture, `media_types`, `restricted`, the tag lists and
`identities` included, built by the same helper
(`character_responses`, `app/services/domain/character_responses.py`) in
three queries for the whole bucket. A character goes through the same
shared-record rule as its list, so one whose every casting is on a hidden
entry is absent. Only character names are matched: an identity's names do
not find its character, and identities are not a bucket of their own.

**Franchise expansion.** At `scope=all`, a franchise whose name matched brings
its anime with it, so searching a franchise name finds the shows in it even when
none of their own titles contain the query. A scoped anime search does not
expand: that is a question about anime names.

---
