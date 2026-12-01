# AniDB

Last verified: 2026-12-01

AniDB fills a **hentai** only, after MAL and fill-only, for what MAL left
blank: the cover above all - MAL misses many hentai OVAs - and the release
date, the airing status, the episode count and the Official site reference
row. It never writes
a name: the names are the entry's identity. `app/services/integrations/anidb.py`
calls the documented HTTP API
([HTTP_API_Definition](https://wiki.anidb.net/HTTP_API_Definition)):

```
GET http://api.anidb.net:9001/httpapi?request=anime&client=<ANIDB_CLIENT>
    &clientver=<ANIDB_CLIENTVER>&protover=1&aid=<aid>
```

It answers a gzip-compressed `<anime>` document, or an `<error>` document
(`<error>Banned</error>`, `<error>Anime not found</error>`,
`<error code="...">client version missing or invalid</error>`). `requests`
inflates the body when the response says it is gzipped; a body that still
starts with the gzip magic is inflated by the client. The XML is parsed with
the standard library's `ElementTree`.

| Concern | Behaviour |
|---|---|
| Registered client | AniDB answers only a client registered on the site (profile, then "Add client", for the HTTP API). `ANIDB_CLIENT` and `ANIDB_CLIENTVER` carry its name and version; `settings.anidb_enabled` is true only when both are set. While it is false nothing is sent, one line (`AniDB is disabled: ANIDB_CLIENT / ANIDB_CLIENTVER are not set.`) is logged once per process, and no hentai is queued for AniDB - see [Eligibility and Replace](#hentai-eligibility-and-replace). Disabled is not an error: the run is not stopped. |
| Keyed by | `anidb_id`, extracted from `anidb_link` by `apply_extract_anidb_id` (`extract_anidb_aid` in `app/utils/anidb_utils.py`). Both URL forms are read: `https://anidb.net/anime/<aid>` (and the short `anidb.net/a<aid>`), and the old `anidb.net/perl-bin/animedb.pl?show=anime&aid=<aid>`. |
| Throttle | AniDB bans a client that asks more often than about once every two seconds, so requests are spaced by `MIN_INTERVAL` (4 s). One request per hentai at most, and none when MAL already filled all four columns. |
| Repeat requests | AniDB also bans a client that fetches the same anime more than once a day. Every answer - a record, or a not-found - is cached in-process for `CACHE_SECONDS` (24 hours), so a Fill followed by a Replace, or an entry AniDB has no picture for, costs one request a day. The cache is per process: a restart forgets it. |
| Errors | An `<error>` answer other than a not-found **halts** the client: no further request is sent, and `anidb.has_capacity()` turns false. That is the hentai spec's `budget`, so the run stops at the next entry and reports the rest as left for the next run, exactly as an exhausted Steam or Comic Vine budget does - the MAL half of those entries waits too. The spec's `pre_run` (`anidb.start_run()`) lifts the halt at the start of the next Fill or Replace, which then spends one request to learn whether the ban still stands. The single-entry Replace never fires `pre_run`, so after a halt it sends nothing to AniDB until a bulk run has started. A not-found is an answer about one aid, not about the client, and does not halt. |
| Retry | None. A network error, a non-200 status or a body that is not XML is a logged `None` that neither halts nor is cached; `autofill_hentai_from_anidb` catches, logs and reports (`fetch_failed`) anything that escapes - see [A failed fetch](README.md#a-failed-fetch). |
| Cover | `<picture>` is a file name on AniDB's image CDN, `https://cdn-eu.anidb.net/images/main/<picture>` (`cdn-us` and `cdn` serve the same files; `img7.anidb.net`, which older clients name, only redirects). The CDN serves it with no key and no `Referer`. |

## Mapping — `map_anidb_to_hentai_data`

Only direct children of `<anime>` are read: a character carries a
`<picture>` of its own and an external resource a `<url>`, and neither is the
anime's.

| AniDB field | Written to | Rule |
|---|---|---|
| `startdate` | `release_date` | Kept at AniDB's precision (`YYYY-MM-DD`, or coarser). Fill-only. As with MAL, the date is the anime's - a multi-episode OVA's first episode. |
| `startdate`, `enddate`, `episodecount` | `airing_status` | Derived, since AniDB publishes no status: Finished Airing once the end date has passed, or once a single-episode anime has started; Not Yet Aired while the start date is ahead; Airing when it has started and its end is unknown or ahead; nothing when a coarse date contains today. Fill-only. |
| `episodecount` | `ep_total` | Fill-only. AniDB writes `0` while the count is unknown; that maps to nothing, never to a length. |
| `picture` | `cover_image_file` | The CDN URL above, downloaded to `static/covers/hentai/` only when the entry still has no cover - after MAL's. |
| `url` | `media_source` reference row `Official site` | Through `upsert_main_source`; added only when the entry has none. |

Titles, tags, creators, ratings and characters are not read.

## The hentai order

`_fill_hentai` (`app/services/pipelines/specs.py`) and
`apply_single_replace_hentai` (`app/services/domain/post_processing.py`) run
`autofill_hentai_from_mal`, then `autofill_hentai_from_anidb`. Both are
fill-only, so the order is the priority: the cover, the date, the status and
the episode count are MAL's wherever MAL has them. The Calculate page's missing-cover tool follows the
same order, and handles a hentai with an `anidb_id` (while AniDB is enabled) as
well as one with a `mal_id`.

## Hentai eligibility and Replace

`has_missing_values_hentai_anidb` (`app/services/domain/checking.py`) is the
hentai spec's second `fill_eligible` clause, beside the MAL one: AniDB enabled,
an `anidb_id`, and one of `HENTAI_FIELDS_TO_FILL` blank. An entry with only an
AniDB link is therefore picked up by Fill and Fill All while AniDB is enabled,
and never while it is not, so an unconfigured machine does not queue entries
nothing would fill. hentai's `replace_select` includes `anidb_id` and
`anidb_link`, and AniDB stays fill-only under Replace.
