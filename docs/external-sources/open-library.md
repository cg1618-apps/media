# Open Library

Last verified: 2026-12-10

What Fill and Replace write, and when: [D4](../business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type).

Open Library fills `book` entries that MAL does not catalogue — mainly Western
published books, the `小說` bucket of `book.type`. It needs **no API key**, but
`OPENLIBRARY_USER_AGENT = "CG1618-Media-Tracker/1.0"` is still mandatory: Open
Library throttles generic client agents.

An Open Library **work** is one book. A work id (`OL…W`) is distinct from an
**edition** id (`OL…M`, one printing of a work) and an **author** id (`OL…A`).
`book.openlibrary_id` is a `String`, unlike Comic Vine's `Integer`
`comicvine_id`, because the trailing letter is the only signal that the stored
id names a work and not an edition or an author — storing the bare number
would discard it.

Because one book entry can span several books (`Mistborn` is one entry and
three novels), the stored work id names the entry's **anchor book** — book 1,
or the only book — not "the entry". This is why the mapping below is narrow:
see [Autofill](#autofill--autofill_book_from_openlibrary) further down.

| Item | Value |
|---|---|
| Endpoints | `GET /works/{id}.json` (always), `GET /works/{id}/editions.json?limit=1000` (only when `want_editions`), `GET /authors/{OL…A}.json` (only when `want_authors`, at most 3 authors) — all in `fetch_openlibrary_work(work_id, *, want_editions, want_authors)`. |
| Why conditional | The two flags keep the steady-state cost to one call per entry - see below. |
| Rate limiter | `OpenLibraryRateLimiter`: 100 requests per 60 s, the same in-memory sliding-window shape as the others. Open Library publishes no hard quota; this is politeness, not a ceiling they enforce. |
| Pipeline pacing | No pause of its own: book's `fill_sleep` is `MAL_PAUSE` (1 s) whichever branch ran. |
| Retry / failure | The [shared `@retry`](README.md#shared-behaviour). A 404 on the work raises `RecordNotFound`, not retried; a 404 on an edition list or an author → warning, `None`. 5xx → warning, `None`. |
| Work id source | `openlibrary_id` on the row; `extract_openlibrary_id(url)` in `app/utils/openlibrary_utils.py` pulls it from `openlibrary_link` with `openlibrary\.org/works/(OL\d+W)`. An edition URL, an author URL, a bare id, `""` and `None` all return `None` — never a wrong id, mirroring `extract_comicvine_id`'s rejection of issue URLs. |

`editions.json?limit=1000` can return a thousand entries, and every write is
fill-only, so an entry that already has what a call would supply never makes
it. `autofill_book_from_openlibrary` computes the two flags:

- `want_editions = not book.release_date_jp`. A year is all Open Library gives,
  so a JP date already set, even year-only, can never use the response. For the
  same reason a date short of a day does not make the book eligible for Fill.
- `want_authors = not credit_names(db, book.system_id, "author")`.

## Mapping — `map_openlibrary_to_book_data`

| Source | Column | Rule |
|---|---|---|
| `editions[].publish_date` | `release_date_jp` | `_earliest_edition_year`: regex `(1[4-9]\d\d\|20\d\d)` over each edition's `publish_date`, minimum year kept, anything after next year discarded, then `app.utils.release_date.normalize`. No editions → `None`. Deliberately **not** `work.first_publish_date` (usually unpopulated) and **not** the search API's `first_publish_year` (often wrong). Written at **year precision**, as Comic Vine's `start_year` is written to comic's `release_date`. |
| `authors[].name` | `author` credit | comma-joined by the mapper, then split again by `split_names` in the autofill before `fill_credits_by_name`. |
| `work.covers` | `cover_image_url` | first entry that is not `-1` → `https://covers.openlibrary.org/b/id/{id}-L.jpg`. Open Library uses `-1` as a "no cover here" sentinel inside the `covers` array rather than omitting the slot; an unfiltered `covers[0]` would eventually download a 404. All `-1` or an absent `covers` → `None`. |

## Autofill — `autofill_book_from_openlibrary`

Fill-only, and deliberately narrow. It writes exactly four things:

- `release_date_jp`, from the editions, only where blank.
- `release_date_tw`: TW copies the JP date when blank, or when TW is a shorter
  date the JP date agrees with — typed or just filled, never Open Library's own
  year, and with no editions request when JP is already set.
- `cover_image_file`, via `download_cover_image`.
- the `author` credit, only when the entry has none yet.

The author is matched by name through `fill_credits_by_name`, as Comic Vine's
credits are: a name several people answer to is skipped with a warning
("Open Library: 'Brandon Sanderson' matches several people; not credited")
and the dates and cover are still written; a person found who held the
`author` role in no scope is credited, given it, and named in a warning
("Open Library: 'Brandon Sanderson' was given the author role").

A book with an `openlibrary_id` whose work fetch comes back with nothing is a
failure, reported with `fetch_failed`: "Open Library: fetch failed (no such
record)" on a 404, "Open Library: fetch failed (unavailable)" on a 5xx or
retries exhausted.

It **never** writes `end_date`, `vol_total_original`, `ch_total`,
`serialization_status`, `mal_rating`, `mal_rank`, or any `book_name_*` column
— all of those are true of the whole multi-book entry, not of the one anchor
book the stored id names, and Open Library has no way to supply them (or, for
the names, no business supplying them at all).

**Replace routes the way Fill does**, bulk and single: a book with no `mal_link`
and an `openlibrary_id` is filled from Open Library, and every other book is
refetched from MAL and AniList and never from Open Library. The Open Library
writes stay fill-only under Replace, so it overwrites nothing.
