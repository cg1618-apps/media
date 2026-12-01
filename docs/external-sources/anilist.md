# AniList

Last verified: 2026-11-26

AniList is a public GraphQL API. No key is needed and no key exists — `ANILIST_URL = "https://graphql.anilist.co"` is called anonymously.

| Item | Value |
|---|---|
| Endpoint | `POST https://graphql.anilist.co`, one `Page(perPage: 50) { media(idMal_in: $ids, type: $type) { ... } }` query per batch (`BATCH_QUERY` in `app/services/integrations/anilist.py`). |
| Rate limiter | `AniListRateLimiter`, a sliding 60-second window. AniList's docs say 90 requests/minute; the API actually serves 30/minute. The limiter starts at the pessimistic 30 and then `observe()` adopts whatever `X-RateLimit-Limit` the last response actually reported — the header is trusted over both the documentation and the starting constant, because either could be wrong in either direction. |
| Batching | Up to 50 `mal_id`s go into one request (`BATCH_SIZE = 50`). Over the ~1066 entries across anime, anime movies, manga and book that carry a `mal_id`, one request per entry at 30/minute would add roughly 36 minutes to a Fill run; batches of 50 bring that to ~22 requests, about a minute. `fetch_anilist_batch` raises rather than silently truncating if handed more than 50 ids. |
| Lookup key | `idMal` — the same MAL id these four tables already carry in `mal_id`, extracted from `mal_link` the same way Tenrai's is. No second id column exists or is needed. |
| Media type | `ANIME` for anime and anime movies; `MANGA` for manga **and** book — AniList has no separate light-novel type, distinguishing them internally by `format: NOVEL` inside its `MANGA` media type, which is transparent to this integration. |
| Rankings | AniList's `rankings` array mixes a `RATED` and a `POPULAR` kind across three scopes (all-time, year, season) — six rows for a well-ranked title. Only the `allTime` row of each kind is stored, in `anilist_rank` (rated) and `anilist_popularity_rank` (popularity): a seasonal or yearly rank says nothing about where a title sits against the whole collection. |
| Score | `averageScore` → `anilist_rating` (`Integer`, AniList's own 0–100 scale — not normalized to MAL's 0–10). |
| Empty results are normal | An id AniList resolves finds a `Media` record with a null `averageScore` and an empty `rankings` array about as often as it finds a fully-scored one — a resolved-but-empty stub is a real response, not a failure, and is treated identically to an id AniList has no record for at all. Roughly a third of a real collection's entries carry a score with **no** all-time rank; that is the expected shape, not a partial fetch. |
| Cache | `prime_anilist_cache(db, model, media_type)` fetches every `mal_id` on the table in blocks of 50 and is wired as the `pre_run` hook on the anime, anime movie, manga and book Fill/Replace specs, so a run reads the cache per entry instead of issuing a request per entry. The single-entry Replace path gets no `pre_run` (see [data-actions.md](../data-actions.md)); `anilist_record` falls back to a one-id fetch there rather than silently returning nothing for an unprimed table. |
| Write rule | `autofill_from_anilist` overwrites `anilist_rating`, `anilist_rank` and `anilist_popularity_rank` on every run (scores and ranks drift, which is what Replace is for) — but only **per value**: a fetched `None` never blanks a column that already holds a real number, because a stub record must not erase a good score. It also upserts an AniList `reference` row via `upsert_main_source` when the record carries a `siteUrl`. |
| Failure handling | Same shape as the other clients: a network error, a non-200, a GraphQL `errors` array, or an unparseable body all return `{}`/`None` and are logged, never raised — AniList is additive, so an entry is never worse off for it being unreachable. |
