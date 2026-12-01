# Comic Vine

Last verified: 2026-12-01

A Comic Vine **volume** is one numbered run, which is what one `comic` row is. Titles collide too often to search by name, so the row stores `comicvine_id` and the admin picks the run through a search UI.

| Item | Value |
|---|---|
| Endpoints | `GET /volume/4050-{volume_id}/` (`fetch_comicvine_volume`) and `GET /search/?resources=volume&query=…&limit=…` (`search_comicvine_volumes`, the comic picker's search at `GET /api/comic/search-comicvine?q=&limit=` — single attempt, see [Add-tab picker searches](README.md#add-tab-picker-searches)). Both send `format=json` and a `field_list` (`VOLUME_FIELD_LIST`, `SEARCH_FIELD_LIST`) to keep responses small. |
| User-Agent | `COMICVINE_USER_AGENT = "CG1618-Media-Tracker/1.0"` — mandatory; default agents are rejected. |
| ID from link | `extract_comicvine_id` matches `comicvine\.gamespot\.com/[^/]+/4050-(\d+)`. `4050` is the volume prefix; an issue URL (`4000-…`) is rejected rather than stored. |
| Rate limiter | `ComicVineRateLimiter`: 200 requests per 3600 s. It also exposes `has_capacity()`, which `specs.py` wires in as the pipeline `budget` — Fill Comic **stops** when the hour's budget is gone instead of sleeping the rest of the hour. `COMICVINE_PAUSE = 1` second between entries. |
| Extra failure codes | 420 (Comic Vine's own "rate limit exceeded") is treated like 429 and retried by the fetcher; the picker search raises instead. A 200 whose body has `status_code != 1` is an application error: logged, returns `None`. |
| Placeholder covers | Comic Vine returns a stock image instead of omitting `image`. `_pick_cover_url` walks `COVER_URL_KEYS = ("original_url", "super_url", "medium_url")` and returns `None` if the first present URL contains `blank.png` or `image_not_available` (`PLACEHOLDER_IMAGE_MARKERS`). |

## Mapping — `map_comicvine_to_comic_data` and what `autofill_comic_from_comicvine` writes

| Comic Vine field | Mapped key | Written to | Rule |
|---|---|---|---|
| `name` | `comic_name_en` | nothing | Mapped but **never written** — the name is the entry's identity. |
| `start_year` | `volume_label` | `comic.volume_label` | `2018` → `"(2018)"`; fill-only |
| `start_year` | `release_date` | `comic.release_date` | year-precision canonical date, e.g. `1963`; fill-only |
| `count_of_issues` | `issue_total` | `comic.issue_total` | fill-only |
| `publisher.name` | `publisher` | `media_credit` role `publisher` via `replace_credits` | only if the entry has no publisher credit yet. `replace_credits` resolves the name to a `publisher` entity and scopes it to `comic` — it is a credit, not a tag |
| `person_credits` with role token `writer` | `writer` | `media_credit` role `author` via `replace_credits` | only if no author credit yet; names comma-joined, deduplicated, matched on whole tokens (`ARTIST_ROLES = ("penciler", "penciller", "artist")`, so `inker` never matches) |
| `person_credits` with penciler / penciller / artist | `artist` | `media_credit` role `illustrator` | same |
| `image` | `cover_image_url` | cover download | fill-only |

`end_date` is deliberately not mapped (it would cost a second request per entry). There is no bulk Replace for comics (`replace_select=None`, `in_replace_all=False`) and Fill Comic is excluded from Fill All (`in_fill_all=False`) to protect the hourly quota. The single Replace — the comic page's Autofill button, which the Add page and Modify's Save & Replace also call after a save — runs the same fill for one entry. When `has_capacity()` is false it sends nothing, leaves the entry as saved and answers 200 with a warning (`fetch_warning`: "Comic Vine: hourly budget spent; try again later"), rather than waiting out the hour. No save fetches anything, and a plain Save on Modify spends no quota.
