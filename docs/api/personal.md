# API: personal data and planning

Last verified: 2026-12-16

## Plan Next — `/api/plan-next`

What is queued to watch or read (kind `next`), or marked for rewatch/reread
(kind `rewatch`), at entry, series, or franchise scope. **One table backs
both Plan-page queues** — the `plan_next` name covers both.

**Per user, and gated on `self.list`** at the router: every route requires an
account that may keep a queue (`401` otherwise) and answers only with the
caller's own rows. There is no site-owner fallback and no public view of
anybody's queue, and an **administrative** account is refused too, because
`self.*` is ownership rather than privilege and an admin keeps no queue.

The wire format sends and accepts `scope` and `target_id`, derived from the
row's owner foreign key. Rules: [R12](../business-logic/R12-personal-tracking.md#plan-marks-next--redo).

| Method   | Path           | Description |
| -------- | -------------- | ----------- |
| `GET`    | `/kinds`       | The vocabulary: `scopes`, `kinds`, `allowed_scopes` per kind and media type, `size_groups`, and `platform_groups` (`{"game": [...], "h-game": [...]}`, each `["PC", "Console", "Handheld Console", "Switch"]`). |
| `GET`    | `/`            | The caller's rows. Optional `media_type`, `scope`, `kind`. A row whose entry is hidden from the caller is left out; a row goes with its target when that is deleted, and one whose target cannot be resolved reads `missing: true`. Each row carries its target's `display_name` (the display order) and `sort_name` (the sort order, which the Plan page sorts by - [R5](../business-logic/R05-names-shown.md)). |
| `POST`   | `/`            | Plan something. Body: `media_type`, `scope`, `target_id`, optional `remark`, `kind` (default `next`) and `platform_group`. 409 when already planned under that kind; 422 for an unknown kind, or a `platform_group` that is not one of `platform_groups` or sits on anything but a game's or an h-game's `next` row. |
| `PATCH`  | `/{system_id}` | Body `{platform_group}`: files one of the caller's own rows under a group, or `null` back under none. Same 422s as create; 404 for another user's row or a hidden target. |
| `DELETE` | `/target`      | Un-plan by `scope`, `media_type`, `target_id` and `kind`. |
| `DELETE` | `/{system_id}` | Un-plan by row id. |

## Seasonal — `/api/seasonal`

| Method  | Path              | Auth   | Description                                                                                         |
| ------- | ----------------- | ------ | --------------------------------------------------------------------------------------------------- |
| `GET`   | `/current-season` | Public | Returns `{current_season}` from `system_configs` (null when unset). The calendar, not anybody's data, so it answers every viewer. |
| `GET`   | `/catalogue`      | Public | `SeasonCount[]` — `{season, entry_count}` for every season the viewer's visible anime aired in, newest first. A season is `release_season` plus its season year - the year of `release_date_jp`, the next one for a `WIN` dated December ([R6](../business-logic/R06-dates-and-seasons.md#an-animes-season-year)) - the pair `?airing_season=` filters on. Narrowed to the viewer's media types and mode. |
| `GET`   | `/`               | `self.list` | List the CALLER'S OWN seasonal records, ordered by `seasonal` descending.                           |
| `GET`   | `/{seasonal_id}`  | `self.list` | Get the caller's own record for one season (e.g. `"WIN 2026"`). `404` when they have none.          |
| `PATCH` | `/{seasonal_id}` | `self.list` | Update `my_rating` on the caller's own row. |

**`PATCH /{seasonal_id}`**

- Any real account, not just an admin - the rating is theirs.
- Body: `SeasonalUpdate`.
- When the caller has no row for the season, it is created if `seasonal_id` is a `"<CODE> <YEAR>"` some anime holds (the anime's season year: a `WIN` anime dated December holds next year's winter); any other value is a `404` and creates nothing.

**Response model:** `SeasonalResponse`.

**Per user, and behind `self.list`, except the two catalogue reads.** A
seasonal row is keyed `(user_id, seasonal)`, its four counters are aggregates
over that user's `user_media_list` rows, and `my_rating` is their own - so a
logged-out visitor gets `401` from `/`, `/{seasonal_id}` and the `PATCH` rather
than somebody else's numbers. `/current-season` and `/catalogue` are about the
catalogue, not an account. The Control Center writes the season value through
`/api/system/config/current_season`, which needs `manage.pipelines`. The
`seasonal` bucket of `/api/search` holds the caller's own rows, and is empty
for a searcher with no account.

## Statistics — `/api/statistics`

| Method | Path | Auth | Description |
| ------ | ---- | ---- | ----------- |
| `GET` | `/catalogue` | `view.statistics` | `CatalogueStatistics` — `by_type`, `by_season` (as `/api/seasonal/catalogue`) and `scores`. **401** for a guest or the admin. |

**`GET /catalogue`**

- `CatalogueStatistics` — `by_type` (`{media_type, entry_count, franchise_count}[]`, a type with no visible entry absent; `franchise_count` is the distinct franchises holding at least one visible entry of the type, through `media.franchise_id`), `by_season` (as `/api/seasonal/catalogue`), and `scores` — `mal`, `anilist`, `imdb` and `metacritic`, each `{media_type, bucket, entry_count}[]` over every type carrying that column (MAL and AniList: anime, anime movie, manga, book; IMDb: movie, TV show, cartoon; Metacritic: game, its critic score).
- `bucket` is the lower bound: MAL and IMDb in one-point buckets 0-9, AniList and Metacritic in ten-point buckets 0-90, a perfect score folded into the top one; an unscored entry is in none, and an `imdb_rating` that is not a plain number (`N/A`) counts as unscored.
- Every count is narrowed to the media types the role holds and the labels its mode shows (`services/domain/catalogue_stats.py`).
- **401** for a guest or the admin.

---

## Dashboard — `/api/dashboard`

What the dashboard needs beyond the routes it links to (`app/routers/dashboard.py`).

| Method | Path | Auth | Description |
| ------ | ---- | ---- | ----------- |
| `GET`  | `/summary` | `manage.requests` | `DashboardSummary` — `{pending_registrations, open_requests}`: how many accounts wait for approval and how many requests and reports are open. Counts only. Any other viewer gets **401**. |
| `GET`  | `/recent` | Public | `RecentEntry[]` — `{system_id, media_type, public_id, display_name, cover_image_file, cover_image_focus, created_at}`: the newest `per_type` entries **of each** media type the viewer may see, newest first. `per_type` 1–24, default 6. A type the role lacks and an entry its mode hides are left out, and a type with nothing visible has no rows. |

---

## My List — `/api/me`

The caller's own `user_media_list` row, for one entry. Gated at **router
level** on `self.list`, so a route added here later is closed by default; an
anonymous visitor and a viewer without the permission both get **401**.

The payload keys are the media type's own — `watching_status` for an anime,
`reading_status` for a manga, `playing_status` for a game — read from
`LIST_FIELDS` in `app/services/domain/user_list.py`, the single place that says
which keys a type owns.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/me/list/{media_id}` | The caller's row. Never creates one: an entry they have never touched reads back the type's default status and `null` for the rest, the same values `attach_list_fields` puts on an untouched entry. 404 on an unknown `media_id`. |
| PUT | `/api/me/list/{media_id}` | Upsert the caller's row. 404 on an unknown `media_id`. |
| PUT | `/api/me/plan-flags/{media_id}` | The caller's plan flags on one entry, by the type's own keys (`watch_next`, `to_rewatch`, `read_next`, `to_reread`, `play_next`, `to_replay`, as `PLAN_FLAG_FIELDS` gives each type). Body `{key: bool}`; a key left out is untouched, a key the type lacks is **422**. Returns every flag the type has as the caller now holds it. 404 on an unknown or hidden entry. |

**`PUT /api/me/list/{media_id}`**

- Upsert.
- A key this media type does not own is **422**, not silently dropped - `is_pinged` on a gated type among them.
- 404 on an unknown `media_id`.
- Each fixed-choice value it carries - the status, `my_rating`, anime's `my_watch_day`, an h-type's `usefulness` - is checked against its list when it differs from the caller's stored value (**422** naming the field, the value and the list), and `completed_at` must be a date (`YYYY-MM-DD`) or an ISO date-time (`YYYY-MM-DDTHH:MM[:SS]`) - a unix number or any other form is **422** - before the row is created; its time of day is kept, and a date alone keeps the stored time on the stored day, else 00:00 ([R12](../business-logic/R12-personal-tracking.md#completed-date-and-paused-at)).
- As on the entry endpoints, an h-comic's counter its region does not use is cleared and a book's arc cursor is derived.
- The `time_fin` rules apply here as on the entry endpoints: stripped, a blank stored as `null`, and cleared when `ep_fin` goes up or down or the status becomes Completed ([R12](../business-logic/R12-personal-tracking.md#completed-date-and-paused-at)).
- A status moving into Completed stamps `completed_at` - the tracker dates a finish, which the catalogue entry endpoints do not ([R12](../business-logic/R12-personal-tracking.md#completed-date-and-paused-at)) - and a write that carries the progress counter up to its total finishes the caller's row as a catalogue `PATCH` does ([R12](../business-logic/R12-personal-tracking.md#reaching-the-total-completes-the-row)); the work's airing or serialization status is finished too, as Mark completed sets it, only when the caller holds `manage.catalog`.
- A negative count is **422** ("Episodes watched cannot be below 0."), and so is a write that leaves the row above the total it displays - a book's by its progress display, so switching the display is refused too ("Volumes read (15) is above the TW volume total (12)."); a row already above its total still takes a write that sends neither the value nor what picks its total ([R7](../business-logic/R07-counts-and-totals.md#what-the-server-checks-on-counts-and-totals)).
- On an anime it recounts the caller's seasonal counts in the same commit ([R6](../business-logic/R06-dates-and-seasons.md#seasonal-rows)).
- Ends in Completion agreement over every list row of the media entry ([D1](../business-logic/D1-logic-that-does-work.md#completion-agreement)); a status the save sent wins over the caller's row's count.

Neither route takes a user id, so there is no shape of request that writes
somebody else's list. Catalogue writes are unaffected and stay behind
`Depends(require_manage_catalog)` on the per-type entry endpoints.

---

## My Ratings — `/api/me`

The caller's own rating of a collection, franchise, series, character,
person, studio or publisher, the expectation of a collection, franchise or
series, and the rating of and remark on a book unit
(`app/routers/me_ratings.py`). Gated at **router level** on `self.list`, as
My List is: a logged-out visitor, a viewer without the permission and the
`admin` account (which holds no `self.*` key) all get **401**.

| Method | Path | Notes |
|---|---|---|
| PUT | `/api/me/ratings/{owner_type}/{owner_id}` | Body `{my_rating?, expectation?}`, **partial**: only the keys sent change, and `null` or `""` clears one. Returns `{owner_type, owner_id, my_rating, expectation}`. |
| PUT | `/api/me/book-units/{unit_id}` | Body `{my_rating?, remark?}`, partial as above. Returns `{unit_id, my_rating, remark}`. **422** for a rating outside `MY_RATINGS` or any other key; **404** "Book unit not found." for a unit that does not exist or whose book the caller may not see. |

**`PUT /api/me/ratings/{owner_type}/{owner_id}`**

- `owner_type` is `collection`, `franchise`, `series`, `character`, `identity`, `person`, `studio` or `publisher`; `owner_id` a `system_id` or `public_id`, as the owner's GET accepts.
- Body `{my_rating?, expectation?}`, **partial**: only the keys sent change, and `null` or `""` clears one.
- Returns `{owner_type, owner_id, my_rating, expectation}`.
- **422** for a rating outside `MY_RATINGS`, an expectation outside `FRANCHISE_EXPECTATIONS`, an expectation on a character, identity, person, studio or publisher, or any other key.
- **404** for an unknown owner type, and for an owner that does not exist or that the caller's GET would not answer (a hidden collection, franchise or series - each answers as its page does, `collection_visible` included; an entity without its kind's view key - `view.character`, `view.person`, `view.studio` or `view.publisher` - or hidden by its shared-record visibility; an identity answers to `view.character` and is hidden exactly when its character is), in the owner's own not-found words.

Each route writes one row, the caller's, and takes no user id. A row left
holding neither value is deleted, so "never rated" and "cleared" are one
state.

---

## My Favourites — `/api/me`

The caller's own favourite quotes and memes (`app/routers/me_favorites.py`,
table `user_favorite`). Gated at **router level** on two features:
`favourites`, and `quotes_memes`, the switch every quote and meme read is
behind. A logged-out visitor, an account without either switch and the
`admin` account all get **401**.

| Method | Path | Notes |
|---|---|---|
| PUT | `/api/me/favorites/{kind}/{id}` | Body `{"is_favorite": bool}`. Returns `{kind, item_id, is_favorite}`. |

**`PUT /api/me/favorites/{kind}/{id}`**

- `kind` is `quote` or `meme`; `id` its `system_id`.
- Body `{"is_favorite": bool}` - the key is required, any other key is **422**.
- Idempotent: favouring a favourite, or clearing what is not one, changes nothing.
- Returns `{kind, item_id, is_favorite}`.
- **404** for an unknown kind, and for a quote or meme that does not exist or that the caller's GET would not answer (an entry or owner hidden from the caller), in the item's own not-found words.

The route writes one row, the caller's, and takes no user id. Clearing a
favourite deletes the row.

---

## My Highlight Group Order — `/api/me`

The caller's own order of the highlight groups on an h-comic or an h-game
(`app/routers/me_highlights.py`, table `user_highlight_group_order`). Gated at
**router level** on `self.personal_notes`, the permission the highlight rows
are written under: a logged-out visitor, a viewer without it and the `admin`
account all get **401**.

| Method | Path | Notes |
|---|---|---|
| PUT | `/api/me/highlight-group-order/{media_id}` | Body `{"group_order": [names] \| null}`. Returns `{media_id, group_order}`. |

**`PUT /api/me/highlight-group-order/{media_id}`**

- `media_id` is the entry's `system_id`.
- Body `{"group_order": [names] | null}` - the key is required.
- The list is read and written whole, trimmed, with blanks and repeats dropped; `null`, `[]` or a list of blanks clears the order and deletes the row.
- Returns `{media_id, group_order}`.
- **422** for a value that is not a list of strings, a missing key or any other key, and for a JP h-comic (it has no highlights section).
- **404** "Entry not found." for an entry that does not exist, is not an h-comic or h-game, or that the caller's GET would not answer.

The order is read back as `highlight_group_order` on the h-comic and h-game
list, detail and search responses - the viewer's own, `null` for anyone else.
When an h-comic's region becomes JP, every account's order on it is deleted.
