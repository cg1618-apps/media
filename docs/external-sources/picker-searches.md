# Add-tab picker searches

Last verified: 2026-12-12

Every Add tab can search the database Fill reads its type from, so the admin
picks the right record and the form stores its id and link. The routes and
the shared result shape are in [api/search.md](../api/search.md#add-tab-picker-searches);
this section is how the searches call out.

| Tab | Source | Search function | Request | Writes on pick |
| --- | --- | --- | --- | --- |
| anime | Tenrai | `search_mal_anime` | `GET /anime?q=&sfw=true` | `mal_id`, `mal_link`, then the [MAL prefill](tenrai.md#mal-prefill) |
| anime movie | Tenrai | `search_mal_anime_movie` | `GET /anime?q=&type=movie&sfw=true` and `&type=ona`, interleaved, duplicates dropped | `mal_id`, `mal_link`, then the [MAL prefill](tenrai.md#mal-prefill) |
| manga | Tenrai | `search_mal_manga` | `GET /manga?q=&sfw=true`, over-fetched, light novels and novels dropped | `mal_id`, `mal_link`, then the [MAL prefill](tenrai.md#mal-prefill) |
| hentai | Tenrai | `search_mal_hentai` | `GET /anime?q=&rating=rx` | `mal_id`, `mal_link`, then the [MAL prefill](tenrai.md#mal-prefill) |
| h-comic | Tenrai | `search_mal_h_comic` | `GET /manga?q=&genres=12`, over-fetched, light novels and novels dropped | `mal_id`, `mal_link` (no name: h-comic has no Romaji column), then the [MAL prefill](tenrai.md#mal-prefill) |
| book | Tenrai | `search_mal_novel` | `GET /manga?q=&type=lightnovel` and `&type=novel`, interleaved, duplicates dropped | `mal_id`, `mal_link`, then the [MAL prefill](tenrai.md#mal-prefill) |
| book | Open Library | `search_openlibrary_works` | `GET /search.json?q=&fields=key,title,subtitle,first_publish_year,author_name,cover_i` | `openlibrary_id`, `openlibrary_link` |
| person | Tenrai | `search_mal_people` | `GET /people?q=` | `mal_link`, MAL's native name into a blank `name_jp`, and its name in western order into a blank `name_en` - skipped with a warning when the person's four names would then be another person's |
| character | Tenrai | `search_mal_characters` | `GET /characters?q=` | `mal_link`, and the two names as for a person |
| person (IMDb picker) | TMDB | `search_tmdb_people(q, limit)` | `GET /search/person` | `imdb_link` (and a blank `name_en`), via `resolve_tmdb_person_imdb_id` |
| movie, TV show, cartoon | TMDB | `search_tmdb(q, limit, kinds)` | `GET /search/movie`, `/search/tv`, or `/search/multi` for cartoon (movie and TV results only) | `imdb_id`, `imdb_link`, via `resolve_tmdb_imdb_id` |
| comic | Comic Vine | `search_comicvine_volumes` | `GET /search/?resources=volume` | `comicvine_id`, `comicvine_link` |
| game, h-game | IGDB | `search_igdb_games` | `POST /v4/games` with `search "…";` | `igdb_id`, `igdb_link`, then a blank CN and JP name from `fetch_igdb_names` ([CN and JP names for a pick](igdb.md#cn-and-jp-names-for-a-pick)) |

**A search is not a Fill, so it does not retry.** Fill runs in the background
and can afford five attempts with exponential backoff; a search box has an
admin watching it, and a request that retries for half a minute and then
fails helps nobody. Every search function, through
`app/services/integrations/external_search.py`:

- makes **one** request with `SEARCH_TIMEOUT` (8 s), still through the
  service's rate limiter (and, for IGDB, its token cache);
- raises `ExternalSearchError` with a human message when the service is
  unreachable, answers with an error status or an unreadable body, or its key
  is not set. The route turns that into a **502** whose `detail` the picker
  shows. It never returns `[]` for a failure, because an empty list reads as
  "no such title";
- is wrapped in `cached_search`: a successful answer is kept for
  `CACHE_TTL_SECONDS` (ten minutes), keyed on the arguments with the query
  stripped and case-folded, up to `CACHE_MAX_ENTRIES` (256). Failures are not
  cached. Like the rate limiters, the cache is per-process memory.

Per source:

- **Tenrai** search is Jikan-compatible. The anime, anime movie, manga and
  book searches send `sfw=true`, so Rx and Hentai-genre titles never appear in
  them. The two gated pickers send a filter of their own instead, never
  `sfw`: hentai asks for `rating=rx` (MAL's "Rx - Hentai"), so it lists
  nothing but hentai; h-comic asks for `genres=12` (MAL's Hentai genre), since
  MAL rates no manga, and so leaves out adult manga MAL files only under
  Erotica. MAL's `type` filter takes one value, so the manga and h-comic
  pickers over-fetch one page and drop the two novel types, and
  the book picker (light novel and novel) and the anime movie picker (Movie
  and ONA) each make two requests and interleave them so neither type crowds
  the other out at a small limit. Each `link` is the record's
  `myanimelist.net` page, which the `MAL_*_ID_PATTERN`s parse back into
  `mal_id`.
- **Tenrai** also answers the [MAL prefill](tenrai.md#mal-prefill) for the picked
  record, under the same one-attempt rules.
- **TMDB** search results carry a TMDB id, not the IMDb id these rows are
  keyed by. Fetching `external_ids` for every result would cost ten requests
  per search against a 40-per-10-second budget, so `external_id` is a ref
  (`movie/603`, `tv/1399`) and only the picked result is resolved, by
  `resolve_tmdb_imdb_id` → `GET /{kind}/{id}/external_ids`. The ref is
  validated against `(movie|tv)/(\d+)` before any request, outside the cache.
- **TMDB people** stand in for an IMDb search, which IMDb does not offer. A
  row is `person/<id>` with the person's `name` as its title, a different
  `original_name` as `title_alt`, `known_for_department` as its detail and
  the `profile_path` thumbnail as its cover; only the picked one is resolved,
  by `resolve_tmdb_person_imdb_id` → `GET /person/{id}/external_ids`, to an
  IMDb name id (an `imdb_id` not starting `nm` counts as none). The ref is
  validated against `person/(\d+)` first.
- **Open Library**'s `link` is `https://openlibrary.org/works/OL…W`, which
  `extract_openlibrary_id` parses back into `openlibrary_id`.
- **Comic Vine** allows 200 requests an hour, so the comic picker searches on
  Enter rather than as the admin types, and a search with no hourly capacity
  left raises at once instead of waiting for the window, which could take the
  rest of the hour. `comicvine_id` is derived from `comicvine_link` only inside
  Fill, so the picker writes the id itself.
- **IGDB**'s `link` is the public `www.igdb.com/games/<slug>` page, which
  carries no id, so the picker writes `igdb_id` from `external_id`. The search
  also asks for `platforms.abbreviation` and `platforms.name`, shown as
  `detail`. The picked result's CN and JP names come from a second request,
  `GET /api/<game|h-game>/igdb-names/{igdb_id}` (`fetch_igdb_names`), under
  the same one-attempt rules but uncached: 404 when IGDB has no game with
  the id, 502 when it cannot be asked.
