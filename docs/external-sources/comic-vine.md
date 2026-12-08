# Comic Vine

Last verified: 2026-12-08

A Comic Vine **volume** is one numbered run, which is what one `comic` row is. Titles collide too often to search by name, so the row stores `comicvine_id` and the admin picks the run through a search UI.

| Item | Value |
|---|---|
| Endpoints | `GET /volume/4050-{volume_id}/` (`fetch_comicvine_volume`) and `GET /search/?resources=volume&query=…&limit=…` (`search_comicvine_volumes`, the comic picker's search at `GET /api/comic/search-comicvine?q=&limit=` — single attempt, see [Add-tab picker searches](README.md#add-tab-picker-searches)). Both send `format=json` and a `field_list` (`VOLUME_FIELD_LIST`, `SEARCH_FIELD_LIST`) to keep responses small. |
| User-Agent | `COMICVINE_USER_AGENT = "CG1618-Media-Tracker/1.0"` — mandatory; default agents are rejected. |
| ID from link | `extract_comicvine_id` matches `comicvine\.gamespot\.com/[^/]+/4050-(\d+)`. `4050` is the volume prefix; an issue URL (`4000-…`) is rejected rather than stored. |
| Rate limiter | `ComicVineRateLimiter`: 200 requests per 3600 s. A request past the cap is refused with `LimitUsedUp`, never slept on; the volume autofill turns it into the warning `Comic Vine: hourly request limit used up; skipped`. It also exposes `has_capacity()`, which `specs.py` wires in as the pipeline `budget` — Fill Comic **stops** when the hour is used up and names the comics it skipped, and the log row is `Partial`. `COMICVINE_PAUSE = 1` second between entries. |
| Extra failure codes | 420 (Comic Vine's own "rate limit exceeded") is treated like 429 and retried by the fetcher; the picker search raises instead. A 404, or a 200 whose body has `status_code` 101 ("Object Not Found"), raises `RecordNotFound` without a retry. Any other body `status_code != 1` is an application error: logged, returns `None`. |
| Placeholder covers | Comic Vine returns a stock image instead of omitting `image`. `_pick_cover_url` walks `COVER_URL_KEYS = ("original_url", "super_url", "medium_url")` and returns `None` if the first present URL contains `blank.png` or `image_not_available` (`PLACEHOLDER_IMAGE_MARKERS`). |

## Mapping — `map_comicvine_to_comic_data` and what `autofill_comic_from_comicvine` writes

| Comic Vine field | Mapped key | Written to | Rule |
|---|---|---|---|
| `name` | `comic_name_en` | nothing | Mapped but **never written** — the name is the entry's identity. |
| `start_year` | `volume_label` | `comic.volume_label` | `2018` → `"(2018)"`; fill-only |
| `start_year` | `release_date` | `comic.release_date` | year-precision canonical date, e.g. `1963`; written only where blank, since a year never completes a stored date ([the date rule](../business-rules.md#5-missing-value-checks-that-drive-fill-checkingpy-utilspy)). A year-only release date does not make a comic eligible for Fill: Comic Vine has no day to give |
| `count_of_issues` | `issue_total` | `comic.issue_total` | fill-only |
| `publisher.name` | `publisher` | `media_credit` role `publisher` via `fill_credits_by_name` | only if the entry has no publisher credit yet. The name resolves to a `publisher` entity scoped to `comic` — it is a credit, not a tag |
| `person_credits` with role token `writer` | `writer` | `media_credit` role `author` via `fill_credits_by_name` | only if no author credit yet; names comma-joined, deduplicated, matched on whole tokens (`ARTIST_ROLES = ("penciler", "penciller", "artist")`, so `inker` never matches) |
| `person_credits` with penciler / penciller / artist | `artist` | `media_credit` role `illustrator` | same |
| `image` | `cover_image_url` | cover download | fill-only |

Credits are matched by name, find-or-create, through `fill_credits_by_name`
(`app/services/domain/credits.py`) rather than `replace_credits`:

- A name several people (or publishers) answer to is skipped, and the other
  credits and the cover are still written. It is reported with
  `fetch_warning`: "Comic Vine: 'Stan Lee' matches several people; not
  credited".
- A person found who held the role in no scope is credited and given the role,
  and named in a warning: "Comic Vine: 'Stan Lee' was given the author role".
  A person who already held it, and a person created new, raise no warning.

A comic with a `comicvine_id` whose fetch comes back with nothing is a failure,
reported with `fetch_failed`: "Comic Vine: fetch failed (no such record)" when
Comic Vine has no such volume, "Comic Vine: fetch failed (unavailable)" on a
5xx, a rejected key or retries exhausted. A Fill counts the entry as failed;
the single Replace answers 200 with the reason as a warning.

`end_date` is deliberately not mapped (it would cost a second request per entry). There is no bulk Replace for comics (`replace_select=None`, `in_replace_all=False`) and Fill Comic is excluded from Fill All (`in_fill_all=False`) to protect the hourly quota. The single Replace — the comic page's Autofill button, which the Add page and Modify's Save & Replace also call after a save — runs the same fill for one entry. When `has_capacity()` is false it sends nothing, leaves the entry as saved and answers 200 with a warning (`fetch_warning`: "Comic Vine: hourly budget spent; try again later"), rather than waiting out the hour. No save fetches anything, and a plain Save on Modify spends no quota.
