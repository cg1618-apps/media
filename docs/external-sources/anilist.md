# AniList

Last verified: 2026-12-10

What Fill and Replace write, and when: [D4](../business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type).

AniList is a public GraphQL API. No key is needed and no key exists — `ANILIST_URL = "https://graphql.anilist.co"` is called anonymously.

| Item | Value |
|---|---|
| Endpoint | `POST https://graphql.anilist.co`, one `Page(perPage: 50) { media(idMal_in: $ids, type: $type) { ... } }` query per batch (`BATCH_QUERY` in `app/services/integrations/anilist.py`). |
| Lookup key | `idMal` — the same MAL id these four tables already carry in `mal_id`. No second id column exists or is needed. |
| Media type | `ANIME` for anime and anime movies; `MANGA` for manga **and** book — AniList has no separate light-novel type (it marks them `format: NOVEL` inside `MANGA`). |
| Score | `averageScore` → `anilist_rating` (`Integer`, AniList's own 0–100 scale — not normalized to MAL's 0–10). |
| Rankings | Only the `allTime` row of each kind is stored: `RATED` in `anilist_rank`, `POPULAR` in `anilist_popularity_rank`. `rankings` also carries yearly and seasonal rows, which say nothing about where a title sits against the whole collection. |
| Link | A record's `siteUrl` is upserted as an AniList `reference` row (`upsert_main_source`). |
| Fill eligibility | `has_missing_values_anilist`; the rule, and the unreleased exemption, is [D4](../business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type). An entry AniList has no record of, or no rank for, is therefore picked by every Fill ([open-items.md](../open-items.md)). |

**Rate limiter.** `AniListRateLimiter` is a sliding 60-second window. AniList's docs say 90 requests/minute; the API actually serves 30. The limiter starts at the pessimistic 30, and then `observe()` adopts whatever `X-RateLimit-Limit` the last response reported: the header is trusted over both the documentation and the starting constant, because either could be wrong in either direction.

**Batching.** Up to 50 `mal_id`s go into one request (`BATCH_SIZE = 50`): at 30 requests a minute, one request per entry would add tens of minutes to a Fill over a thousand MAL-linked entries, and batches bring that to about a minute. `fetch_anilist_batch` raises rather than silently truncating if handed more than 50 ids.

**Cache.** `prime_anilist_cache(entries, media_type)` fetches the `mal_id`s of the entries a run touches, and the run then reads the cache per entry.

- It is the `prime` hook on the four specs, called once the run knows its entries: after Fill has read ids from links and picked its queue, and after bulk Replace has selected its entries. So a Fill touching three anime asks for three ids.
- `anilist_record` fetches an id the cache does not hold on its own: for the single-entry Replace, which primes nothing, and for an entry whose `mal_id` is first derived during a bulk Replace.
- `reset_anilist_cache` is the specs' `post_run`, so a cached answer never outlives its run.

**Empty results are normal.** An id AniList resolves finds a `Media` record with a null `averageScore` and an empty `rankings` array about as often as a fully-scored one. That stub is a real response, not a failure, and is treated identically to an id AniList has no record for at all. Roughly a third of a real collection's entries carry a score with **no** all-time rank; that is the expected shape, not a partial fetch.

**Write rule.** Replace (the bulk Replace, **Autofill & update**, the Add save, **Save & Replace**) overwrites the three values - scores and ranks drift; Fill (`overwrite=False`) writes them only when empty. Either way only **per value**: a fetched `None` never blanks a column that already holds a real number, because a stub record must not erase a good score.

**Failures.** A network error, a 429, a non-200, a GraphQL `errors` array, or an unparseable body make `fetch_anilist_batch` return `None` - a failed block, which is not `{}` (a block that answered without these ids).

- The cache remembers each id of a failed block as failed. `anilist_record` raises `AniListUnavailable` for it, reported per entry as `AniList: fetch failed (unavailable)`.
- An id the block answered without is "no record", not a failure.
- Nothing is raised to the run: AniList is additive, so the entry's MAL half still lands.
