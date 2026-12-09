# Business Rules

Last verified: 2026-12-09

**What this is for.** This is the catalogue of every rule the backend applies to
data on its own — values it derives, checks it runs, and normalisations it
performs — written for a human who wants to know *why a field changed* without
reading the code. Each section names the function that owns the rule
(`app/services/domain/*.py`, `app/utils/*.py`) so the code can be checked
against the prose. The pipelines that *trigger* these rules (Fill, Replace,
Calculate, Pull) are described in `docs/data-actions.md`; the external sources
they read from are in `external-sources/README.md`. The code is the truth; where the
older `business-rules.md` disagrees with this file, this file is current.

Type keys used throughout are the hyphenated media-type slugs from
`app/utils/media_resolver.py`: `anime`, `anime-movie`, `movie`, `tv-show`,
`cartoon`, `manga`, `book`, `comic`, `game`.

---

## 1. Release dates (`app/utils/release_date.py`)

Every release-date column stores a **truncated ISO-8601 string** whose length
tells you its precision. There is no companion precision column.

| Stored shape | Meaning              | Example      |
| ------------ | -------------------- | ------------ |
| `YYYY`       | year known           | `2023`       |
| `YYYY-MM`    | year and month known | `2025-11`    |
| `YYYY-MM-DD` | exact date           | `2018-09-01` |

The regex `^\d{4}(-\d{2}(-\d{2})?)?$` is mirrored by a CHECK constraint on every
release column and by `isValidReleaseDate()` in the frontend.

### The four functions

| Function     | What it does                                                                                                                                                                                                                                                                                       |
| ------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `is_valid`   | True only for the right shape **and** a real calendar date. `2024-13` matches the regex but fails; so does `2023-02-30`.                                                                                                                                                                             |
| `normalize`  | Converts any value this project has ever stored or received into the canonical form: canonical strings pass through; `"2020.0"` / `2020.0` (a year that went through a spreadsheet or an Integer column) becomes `2020`; legacy `"JUL 2001"` becomes `2001-07`; full ISO dates from TMDB/Tenrai pass through. Anything else (including an ISO-shaped value with a bad month) returns `None` — it is rejected rather than clamped. |
| `sort_key`   | `(year, month, day)` tuple for ordering. Missing precision resolves to the **first** of the period: `2020` sorts as `(2020, 1, 1)`, `2025-11` as `(2025, 11, 1)`. Returns `None` when nothing parses.                                                                                                |
| `display`    | The stored value verbatim (stripped). Deliberately **not** derived from `sort_key`, because that would show an invented `-01-01` day the entry never had.                                                                                                                                             |

### Writes are checked against the calendar

`release_date_validator` (`app/schemas/release_date_field.py`) runs `normalize`
and `is_valid` on every write schema's date fields, so Add and Modify refuse a
date that is not on the calendar with a 422 rather than a database error. It
covers every type's release and end dates, Manga next-volume dates, book unit
dates, a game copy's acquired date, and a studio's and a publisher's
`founded_date` / `defunct_date`. The studio and publisher check sits on their
Create and Update schemas only, not on the response, so a value stored before
the check still reads; their `PATCH` routes apply the same check by hand
(`coerce_release_date`).

### Undated entries sort last

`UNDATED = (9999, 99, 99)`. List sorting substitutes this tuple when `sort_key`
returns `None`, so entries without a date land at the bottom rather than
mixing with the year 1.

### Which column represents the entry — `RELEASE_PRIORITY`

Some tables have more than one release column. Sorting, list display and
airing-status derivation read them in this order and use the first non-empty
one:

| Type          | Columns, most preferred first       |
| ------------- | ----------------------------------- |
| `anime`       | `release_date_jp`, `release_date_tw` |
| `anime-movie` | `release_date_jp`, `release_date_tw` |
| `movie`       | `release_date_tw`, `release_date_usa` |
| `tv-show`     | `release_date`                      |
| `cartoon`     | `release_date`                      |
| `manga`       | `release_date`                      |
| `book`        | `release_date_jp`, `release_date_tw` |
| `comic`       | `release_date`                      |

`DATE_COLUMNS` (keyed by `__tablename__`) is the wider list that also includes
run-end columns (`manga.end_date`, `book.end_date`, `comic.end_date`),
`movies.release_date_usa`, and `studio.founded_date` / `studio.defunct_date`;
the Sheets backup formatter uses it to know which cells to protect with an
apostrophe (see `docs/data-actions.md`).

### Season is derived only at month precision

`apply_calculate_seasonal_from_month` (derivation.py) fills `anime.release_season`
from the month of `release_date_jp` - the season is always the Japanese
airing's, never `release_date_tw`'s - **only when**:

1. `release_season` is currently `None`, and
2. `release_date_jp` is at least `YYYY-MM` (length ≥ 7).

A year-only date leaves the season untouched. Autofill writes `release_season`
straight from Tenrai independently of any month, so an anime can legitimately
carry a season with no month — clearing it would destroy real data. Month →
season mapping (`calculate_seasonal_from_month` in utils.py):

| Months      | Season |
| ----------- | ------ |
| Jan–Mar     | `WIN`  |
| Apr–Jun     | `SPR`  |
| Jul–Sep     | `SUM`  |
| Oct–Dec     | `FAL`  |

`anime_post_processing` adds one more gate before calling it: the entry must
have `airing_type == "TV"`. (`sync_seasonal_counts`, section 6, counts ONA /
Movie / Special too — an ONA with a month but no season is never given one here
and therefore is counted in no season.)

### An anime's season year

`release_season` holds no year, so wherever a season is named with one
(`WIN 2027`) the year is derived from `release_date_jp` by `anime_season_year`
(`app/services/domain/seasonal.py`; mirrored by `animeSeasonYear` in
`frontend/src/lib/releaseDate.js`):

- the year of `release_date_jp`, and
- **the next year when `release_season` is `WIN` and the date is in December.**
  A winter anime that starts airing in December belongs to the winter that
  follows: `WIN` dated `2026-12-05` is `WIN 2027`, the same as `WIN` dated
  `2027-01-15`.

Any other season dated December keeps its own year (`FAL` dated `2026-12-05`
is `FAL 2026`). The month → season mapping above is unchanged: a December
date derives `FAL`, so only a `WIN` set by Tenrai or by hand moves a year.
The rule applies to every anime season with a year: the Seasonal buckets
(section 6), `?airing_season=`, the catalogue season counts, and the frontend's
detail page, library search, Coming Next, Future releases and Plan pages.

---

## 2. ID extraction from links (`derivation.py`, `utils.py`, `comicvine_utils.py`)

Each Fill run starts by re-deriving external IDs from stored links. An
unparseable link never clears an existing ID.

| Function                          | Reads             | Writes         | Pattern                                         |
| --------------------------------- | ----------------- | -------------- | ----------------------------------------------- |
| `apply_extract_mal_id_anime`      | `mal_link`        | `mal_id` (int) | `myanimelist.net/anime/(\d+)`                   |
| `apply_extract_mal_id_manga_book`| `mal_link`        | `mal_id` (int) | `myanimelist.net/manga/(\d+)`                   |
| `apply_extract_mal_id_studio`     | `mal_link`        | `mal_id` (int) | `myanimelist.net/anime/producer/(\d+)` — a studio's MAL URL is `/anime/producer/56/A-1_Pictures`. The anime pattern above cannot match it (it wants digits straight after `/anime/` and meets the word `producer`), and this one cannot match a plain anime link, so the two never poach each other |
| `apply_extract_mal_id_character`  | `mal_link`        | `mal_id` (int) | `myanimelist.net/character/(\d+)` — a character's MAL URL is `/character/11/Edward_Elric`. Derived on Fill and on every character `POST`, `PUT` and `PATCH` that carries a link |
| `apply_extract_mal_id_person`     | `mal_link`        | `mal_id` (int) | `myanimelist.net/people/(\d+)` — a person's MAL URL is `/people/185/Kana_Hanazawa` |
| `apply_extract_imdb_id`           | `imdb_link`       | `imdb_id` (str)| `imdb.com/title/tt(\d+)` → stored as `"tt…"`   |
| `apply_extract_imdb_id_person`    | `imdb_link`       | `imdb_id` (str)| `imdb.com/name/nm(\d+)` → stored as `"nm…"` — a person's IMDb page; a `/title/` URL is rejected, as a `/name/` one is by the title pattern |
| `apply_extract_comicvine_id`      | `comicvine_link`  | `comicvine_id` | `comicvine.gamespot.com/<slug>/4050-(\d+)` — the `4050-` prefix means "volume"; issue (`4000-`) and character (`4005-`) URLs are rejected |
| `apply_extract_igdb_id`           | `igdb_link`       | `igdb_id` (int)| `api\.igdb\.com/v\d+/games/(\d+)` — a public `www.igdb.com` URL carries only a slug, no id, and is rejected here; the id of such an entry is looked up from IGDB by the slug inside the fill (below) |
| `apply_extract_anidb_id`          | `anidb_link`      | `anidb_id` (int) | `anidb\.net/(?:anime/\|a)(\d+)`, or the old `anidb\.net/perl-bin/animedb\.pl?...aid=(\d+)` — an episode, creator or search URL names no anime and is rejected. Nothing fetches from AniDB; the id is kept beside its hand-typed link |
| `apply_extract_steam_appid`       | `steam_link`      | `steam_appid` (int) | `store\.steampowered\.com/app/(\d+)` — a `steamcommunity.com` hub link uses the same `/app/<id>/` shape but is rejected, since it is not the store page the prices and Metacritic score come from |

`imdb_id` is a **string** like `tt7660850`, never an integer and never
zero-padded by the app.

`apply_extract_hentai_ids` runs `apply_extract_mal_id_anime` and
`apply_extract_anidb_id` the same way, for a hentai that can carry a MAL
link, an AniDB link, or both. `apply_extract_person_ids` does the same for a
person's MAL and IMDb links, on every person `POST`, `PUT`, and a `PATCH`
that carries either link.

`apply_extract_game_ids` runs both game extractors — IGDB then Steam — and
returns True when either set an id, rather than short-circuiting on the
first: a game can carry an IGDB link, a Steam link, or both, and the two
sources are independent. Where the id itself comes from differs by source:
`igdb_id`/`igdb_link` are typed in or set by the IGDB picker; `steam_appid`/
`steam_link` are normally adopted as a pair from IGDB's own `external_games`
data (fill-only, and only when the entry has neither yet, so a hand-typed
Steam link is never paired with an IGDB appid for a different edition) —
`apply_extract_steam_appid` only comes into play when a `steam_link` was
hand-typed ahead of any IGDB Fill. See
[external-sources/README.md](external-sources/steam.md).

`apply_extract_igdb_id` stays pure: it reads only an API URL and never asks
IGDB. A hand-pasted public link (`www.igdb.com/games/<slug>`) is turned into
an id by `autofill_igdb_id_from_link`, which runs before the IGDB fill in
Fill and in every Replace, only for an entry with no `igdb_id`, and asks IGDB
once - `where slug = "<slug>"` - for the game's id. An unknown slug is
reported as "no such record" and leaves the id empty. Fill selects such an
entry through `needs_igdb_id_lookup` - see
[external-sources/igdb.md](external-sources/igdb.md#the-id-from-a-public-link).

### SteamDB, derived from the appid

`derive_steamdb_source(game, db)` gives a game with a `steam_appid` its
SteamDB link, as `https://steamdb.info/app/<appid>/`
(`steamdb_link_for`). SteamDB addresses an app by exactly the appid the store
URL carries, so the derivation needs no request of its own — which is why it
runs before `autofill_game_from_steam` rather than inside it, and a
rate-limited or unreachable storefront never costs the entry its link.

The link is **not a column**. A link a pipeline fetches on is a column
(`igdb_link`, `steam_link`); a link that is only ever displayed is a
`media_source` `reference` / `main` row drawn from the Reference Source
vocabulary, and SteamDB is one of those (see
[entry-types.md](entry-types.md)). The write goes through
`upsert_main_source`, so it obeys Fill's rule: an existing SteamDB row is left
alone, url and all, and a hand-entered one wins.

It runs in both game pipelines, and in Fill it runs as **post-processing**,
not inside `_fill_game`. That distinction is the whole of its reach: `fill()`
only ever sees entries that passed `fill_eligible`, which reads columns, and
`has_missing_values_game_steam` is deliberately "Steam has written nothing at
all" — so a game with a price, a Metacritic score or an achievement count is
never queued again and a row derived inside `fill()` would never reach it.
`game_post_processing` runs for every entry in the run, after the queue, so an
appid IGDB supplied in that same pass is still in hand. Replace derives it in
`apply_single_replace_game`, which is also the single-entry Replace the Add
page and Modify's Save & Replace call after a game's save. A game entered
before this existed picks its row up on the next Autofill, Save & Replace or
Replace Game.

### Metacritic and HowLongToBeat links

A game's two review-site links are reference rows of the same kind as SteamDB
— `Metacritic` and `HowLongToBeat` in the Reference Source vocabulary — on a
game and an h-game alike, and both are written through `upsert_main_source`,
so an existing row of either is left alone and a hand-entered one wins. Unlike
SteamDB, neither is derivable from a column, so both are fetched, and both
are written only by the fills that fetch: inside Fill (for the entries it
queues) and inside Replace, never in post-processing.

- **Metacritic** rides on the Steam storefront answer
  `autofill_game_from_steam` already fetches: `appdetails`' `metacritic.url`,
  normalised by `metacritic_link_for` to the page Metacritic itself redirects
  to — `https://www.metacritic.com/game/<slug>/`, the tracking query and the
  legacy platform segment gone. A game Steam has no Metacritic block for gets
  no row. It costs no request of its own, which is also why a game Fill no
  longer queues (Steam has written its prices) gets the link from the next
  Replace or Autofill rather than from Fill.
- **HowLongToBeat** is a search of the site, `autofill_hltb_source`, kept only
  when exactly one result matches one of the game's names exactly (the release
  year breaking a tie) — `https://howlongtobeat.com/game/<id>`. A failed or
  ambiguous search writes no row. The row is fill-only: a game that already
  has one keeps it, and is still searched for its times, taking the result
  whose id is the stored link's (below).

### HowLongToBeat times, and a miss stored on the entry

A game's and an h-game's `hltb_main`, `hltb_main_extra` and
`hltb_completionist` come from the same HowLongToBeat search result as the
link: `comp_main`, `comp_plus` and `comp_100`, seconds converted to hours and
rounded to one decimal (`hltb_utils.hltb_times`). IGDB is not asked for them.

- **Replace overwrites them; Fill writes them only where empty**
  (`autofill_hltb_source(..., overwrite=...)`).
- **A 0 is "no data"** and is never written, by either action, so a stored
  figure survives a result that has none.
- **An entry with a stored link is matched by the link, not the name rule.**
  It is searched by name, and the result whose `game_id` is the link's id is
  taken. No such result keeps everything stored and is neither a failure nor
  a miss. A stored row whose URL carries no game id is not searched.
- **A miss is stored per entry, not remembered per process.** When a search
  for an entry with no link finds no single confident match,
  `hltb_missed_at` is set to the Taipei time; a later match clears it. Fill
  does not search a stamped entry; the bulk Replace, the Autofill button and
  Save & Replace always search, so they retry it. The stamp survives a
  restart and travels in Backup and Pull.
- **A search that could not be made is a failure, not a miss**: reported as
  `HowLongToBeat: fetch failed (<reason>)`, and nothing is stamped.
- **Fill selects** a game or h-game (`has_missing_values_hltb`) while its
  HowLongToBeat row or any of the three times is empty, it has a Latin name
  to search by, and `hltb_missed_at` is `NULL`. Because a 0 is never
  written, a game HowLongToBeat holds no completionist time for stays
  selected and is searched on every Fill - accepted
  ([open-items.md](open-items.md)).
- `HLTB_ENABLED=false` asks nothing, writes nothing and stamps nothing.

The matching rules and the search mechanism are in
[external-sources/howlongtobeat.md](external-sources/howlongtobeat.md).

### Season / Part from the names

`apply_extract_season_from_title` fills `season_part` from the entry's names,
for TV and ONA anime and for TV Shows and Cartoons of airing type `TV`; any
other airing type is left alone. It runs from post-processing, and only while
`season_part` is `None`.

The names are read in order, and the first that states a season or a part is
used: anime `anime_name_en`, then `anime_name_roman`, then `anime_name_cn`; a
TV Show `tv_name_en`, then `tv_name_cn`; a Cartoon `cartoon_name_en`, then
`cartoon_name_cn`. The Alt name is never read.

| Name | Season N | Part N |
| --- | --- | --- |
| EN, Roman (`extract_season_from_title`) | `Season N`, `Nst` / `Nnd` / `Nrd` / `Nth Season` (`2nd Season`; `Second Season` is not read) | `Part N`, `Cour N` |
| CN (`extract_season_from_chinese_title`) | `第N季` | `上半` (Part 1), `下半` (Part 2), `第N部分` |

Case does not matter in EN and Roman. In CN, N is digits or Chinese numerals
up to the hundreds (`chinese_numeral_to_int`: `二` → 2, `十二` → 12, `二十一`
→ 21). The value is stored as `"Season N"`, `"Part N"` or `"Season N Part M"`,
whatever order the name gives them in: `"Attack on Titan Season 3 Part 2"` and
`"進擊的巨人 第三季 下半"` both store `"Season 3 Part 2"`.

### "Season 1" for a lone entry

`derive_season_1_anime` / `derive_season_1_tv_show` / `derive_season_1_cartoon`:
when `season_part` is `None`, the entry has a franchise, and it is the **only**
entry of its kind in that franchise (anime and cartoon: only TV entries count;
TV show: every entry counts), set `season_part = "Season 1"`.

---

## 3. `ep_previous` — cumulative episodes before this season (`derive_ep_previous_anime`)

`ep_previous` is the number of episodes that aired in earlier seasons of the
same run, so that "episode 5 of Season 3" can be shown as an absolute episode
number.

**Eligible entries** (all must hold): same `franchise_id`; `airing_type` is
`TV` or `ONA`; `ep_special` is `NULL`; `season_part` is set.

**Sibling groups.** Eligible entries are partitioned by `series_id`; entries
with no series form their own group. Each group is processed independently.
When a caller passes an explicit `series_id` (the anime write path does), only
that one group is processed; when omitted, every group in the franchise is.

**Ordering inside a group.** Sort key is `season_part_sort_key`, shared with the
sequel seed (section 13): `(season number, part number)` parsed
from `season_part` with `SEASON_PATTERN` (`season\s*(\d+)`) and `PART_PATTERN`
(`part\s*(\d+)` or `cour\s*(\d+)`); a missing number defaults to 1. So
`"Season 2"` sorts as `(2, 1)`, `"Season 2 Part 2"` as `(2, 2)`, and a stored
`"Season 1 Cour 2"` as `(1, 2)`, the same as `"Season 1 Part 2"`.

**A tie skips the group.** A group holding two entries with the same key
(`"Season 1"` and `"Part 1"`, or `"Season 2"` and `"Season 2 Part 1"`) cannot
be ordered, so nothing in it is filled - as the sequel seed (section 13)
skips it.

**Assignment**, walking the sorted list:

1. Entries whose `ep_previous` is already set are skipped — the rule **only
   fills `None`**, it never repairs a wrong value.
2. The Season 1 Part 1 entry - key `(1, 1)`, whatever its spelling:
   `"Season 1"`, `"Season 1 Part 1"`, `"Part 1"`, `"Cour 1"`, or no number
   at all - gets `ep_previous = 0`.
3. Anything else that is first in the list stops the walk (`break`).
4. Otherwise `ep_previous = prev.ep_previous + prev.ep_total`, where `prev` is
   the entry just before it in sort order. If `prev.ep_total` is missing or 0, or
   `prev.ep_previous` is `None`, the walk **breaks** — every later season in
   that group is left `None` on this run.

**Worked example.** A franchise with `Season 1` (12 ep), `Season 2` (24 ep),
`Season 3` (ep_total unknown), `Season 4` (12 ep):

| Entry    | ep_total | Result                          |
| -------- | -------- | ------------------------------- |
| Season 1 | 12       | 0 (rule 2)                      |
| Season 2 | 24       | 0 + 12 = 12                     |
| Season 3 | None     | 12 + 24 = 36                    |
| Season 4 | 12       | **None** — S3 has no `ep_total`, walk breaks |

Once Season 3's `ep_total` is filled, the next Calculate/Fill sets Season 4 to 36 + N.

**Who calls it.** `derive_ep_previous_all_anime` loops every distinct
`franchise_id` found on the anime table (no franchise-type filter) and commits;
it runs after Fill Anime, Replace Anime, single-entry Replace Anime (non-bulk),
and Calculate All. Every anime save (section 15) calls the single-group
form for the entry just written, and only fills what is empty.

---

## 4. Completion rules (`completion.py`)

`COMPLETED_WATCH_STATUSES` and `COMPLETED_READ_STATUSES` are
`{"Completed", "Completed (解說)"}` — the "explained via a summary video" status
counts as completed everywhere. `COMPLETED_PLAY_STATUSES` is `{"Completed"}`:
there is no games analogue of the 解說 status, but the frozenset is declared
anyway so it reads beside its two siblings and a second completed-ish status
later is a one-line change.

### Finishing is two facts, not one

Every completion helper comes in halves, because "this finished airing" and
"I finished it" are different claims about different things:

- the **catalogue** half is a fact about the work - it finished airing, the
  serialisation closed, the published volume count settled. It lives on the
  entry, everyone sees it, and a pipeline may assert it.
- the **personal** half is a fact about one person - their status, their
  rating, how far they got. It lives on that person's `user_media_list` row,
  and **a pipeline may never write it**. Fill, Replace, Pull and the autofill
  hooks are held to that by
  `tests/services/test_pipelines_write_no_personal_columns.py`.

| Type | Catalogue half | Personal half |
| --- | --- | --- |
| Anime, TV Show, Cartoon, Hentai | `mark_tv_catalog` - `airing_status = "Finished Airing"` | `mark_tv_list` - `status = "Completed"`, `ep_fin = ep_total` when the total is known, `time_fin` cleared |
| Anime Movie, Movie | `mark_movie_catalog` - `release_status = "Released"` | `mark_movie_list` - `status = "Completed"`, `time_fin` cleared |
| Manga | `mark_reading_catalog` - `serialization_status = "完結"` unless it is `腰斬` | `mark_reading_list` - `status`, `ch_fin`, `vol_fin`, `vol_fin_page = 0` |
| Book | `mark_book_catalog` - `serialization_status = "完結"` unless it is `腰斬`; every total left as typed: the original and TW volume totals are never made equal, and `arc_total` / `ch_total` are never set from the arc rows | `mark_book_list` - `status`; `vol_fin` = the volume total the row displays (`vol_tw` → `vol_total_tw`, `vol_original` → `vol_total_original`) when that total is known, and left as it is on a row showing chapters or arcs; a volume-only book (輕小說, 小說) moves volumes only, its arc and chapter counters untouched; any other book: with arc rows every arc closed and `ch_fin` = their `ch_count` sum; without, `ch_fin = ch_total` when known |
| Comic | `mark_comic_catalog` - `serialization_status = "完結"` unless it is `腰斬` | `mark_comic_list` - `status`, `issue_fin` |
| H-Comic | `mark_h_comic_catalog` (`app/services/domain/h_comic.py`) - `serialization_status = "完結"` unless it is `腰斬` | `mark_h_comic_list` - `status`, and the region's counter: `page_fin = page_total` (JP) or `ch_fin = ch_total` (KR) when the total is known |
| Game, H-Game | `mark_game_catalog` - sets nothing; a game has no catalogue-side notion of being finished | `mark_game_list` - `status` only; a game's depth of finish is not a fraction (see below) |

Two of those halves are narrower than the single helper they replace, on
purpose:

- `mark_book_catalog` sets **no** total. One reader's `vol_fin` is not the
  work's published length, the TW run can be shorter than the original, and
  the arc rows are often incomplete.
- `mark_comic_catalog` does **not** raise `issue_total` to meet a reader who
  is further along. One person being ahead of the recorded issue count is not
  evidence about how many issues were published.

`POST /{id}/complete` runs both halves: the catalogue one on the entry, the
personal one on the acting user's list row, creating that row if it does not
exist yet. `apply_list_completion_timestamp` stamps `completed_at` on the list
row whenever a tracker write moves it **into** a completed status from one that
is not, so `completed_at` is the latest finish: an entry finished, moved back
to Watching and finished again is dated today on the Completions page, not on
the first finish. A write that leaves an already-completed row completed keeps
its stamp.

### Only the tracker dates a finish

`completed_at` records when this user finished something, so only the writes
that *are* a finish stamp it:

| Surface | Request | Stamps |
| --- | --- | --- |
| Mark completed (detail page) | `POST /api/<type>/{id}/complete` | yes |
| A status change from the detail page's tracker, a media card or the dashboard | `PUT /api/me/list/{media_id}` | yes, on a move into Completed |
| `+` / typing the total, on the detail page, the dashboard or the seasonal pages | `PUT /api/me/list/{media_id}` | yes - it finishes the row (below) |
| Pull All | the `User Media List` tab, restored | the stored value, as it was backed up |
| The admin edit form: Modify's entry save and Add's create | `PATCH` / `PUT` / `POST /api/<type>/` | **no** |

The admin edit form sends the personal fields beside the catalogue write, and
saving a form is not finishing anything: a status of Completed sent through
the catalogue entry endpoints is written, and `completed_at` is left exactly
as it was - null stays null, a set stamp keeps its date. That is
`stamp_status=False` on `write_list_payload`, which the entry endpoints pass
and `PUT /api/me/list` does not. A finish by count is still a finish and
stamps on every route that runs it, but the form always sends its status, so
it never runs from a form save (see "A status in the same payload wins").

### A completed date sent by hand

A write may also carry `completed_at` itself - `PUT /api/me/list` and every
media entry `POST`, `PUT` and `PATCH`. It takes two forms and nothing else
(`app/schemas/completed_at_field.py`):

- a date, `YYYY-MM-DD`;
- an ISO date-time, `YYYY-MM-DDTHH:MM`, with optional `:SS` and a fraction
  of a second - the form the API serves it in.

A unix number, another separator (`2026/01/02`, a space before the time), a
time zone suffix or a day off the calendar is **422** `"completed_at: ... is
not a date. Use YYYY-MM-DD or YYYY-MM-DDTHH:MM[:SS]."`; a blank clears it.

The time of day is kept: the completion page orders the finishes of one day by
it. A date alone carries no time, so it keeps the stored time when it names the
day already stored - a form that shows only the date saves back without
reordering that day - and is stored at 00:00 otherwise
(`resolve_completed_at`, run by `apply_list_payload`).

### Reaching the total completes

A write that carries the acting user's progress counter **up to** its total
finishes the entry exactly as `POST /{id}/complete` would: the personal half
above and the `completed_at` stamp, and on a catalogue `PATCH` the catalogue
half too. This is the tracker's stepper - pressing `+` on 9 / 10, or typing
10 - which goes through `PUT /api/me/list` on every page that has one: the
detail pages, the dashboard, and the seasonal pages.

- **The counters** are the type's `progress_counter` in `app/registry.py`
  (`app/services/domain/completion.py`), and any one of them reaching its
  total finishes the row:
  - anime, TV show, cartoon and hentai: `ep_fin / ep_total`;
  - manga: `ch_fin / ch_total`, and `vol_fin / vol_total` (`manga_counter`);
  - book: a volume-only type (輕小說, 小說) counts `vol_fin` against the
    volume total its row shows - `vol_total_tw` on a VOL TW display,
    `vol_total_original` on VOL JP / KR; every other book counts
    `ch_fin / ch_total` (`book_counter`);
  - comic: `issue_fin / issue_total`;
  - h-comic: the region's own counter (`page_fin / page_total` for JP,
    `ch_fin / ch_total` for KR), none without a region.

  Movies, games and h-games have none, so a save never finishes them by count.
- **It is a crossing, not a level** (`reached_total`): a counter was below
  its total before the write and is at or above it after. Re-saving a counter
  that already sat at its total - a rewatch left at 10 / 10 - changes nothing,
  and neither does an unknown total. With two counters each is compared with
  itself. A row that sits at its total without having crossed it is completed
  by Completion agreement instead, with no completed date (below).
- **A status in the same payload wins.** The Modify form sends the status it
  shows, so a form save that reaches the total while saying `Dropped` stays
  `Dropped` - over Completion agreement too, for that row on that save.
- **`PATCH` and the caller's own `PUT /api/me/list`.** The entry endpoints'
  `POST` and `PUT` never finish an entry by count.
- **`PUT /api/me/list` finishes the work only for an editor.** It always
  runs the personal half and the stamp. The catalogue half - the airing or
  serialization status, as Mark completed sets it - runs too, and the
  entry's `updated_at` moves, only when the caller holds `manage.catalog`:
  that status is a catalogue fact, and the list route is open to members who
  may not edit the catalogue. Any other member finishes their own row and
  nothing else. Both paths share `write_list_payload` in
  `services/domain/user_list.py`, so the rule cannot drift between them. The
  tracker's controls use `PUT /api/me/list`; the catalogue `PATCH` is the
  admin edit form's save, whose own status never stamps `completed_at` (see
  "Only the tracker dates a finish").
- **The pages show the work's new status at once.** After a save that
  finished the row, the dashboard stepper, the detail pages' tracker and the
  library status button refetch the media entry and the library lists, so an
  editor sees Finished Airing / 完結 without reloading.

The response carries the new status, and the frontend's toast says "Marked as
Completed!" rather than "Episodes updated!" when a write changed the status
into Completed (`frontend/src/lib/progressToast.js`).

### Completion agreement

`agree_completion` (`app/services/domain/completion_agreement.py`) is the
last part of every type's post-processing (section 8) - so it runs on every
save, Fill, Replace, Autofill and Calculate All - and it ends every tracker
save (`PUT /api/me/list`). It reads every list row of the media entry, of
every account:

- **Empty status first.** Just before it, `apply_status_default` gives a row
  with no status the type's default (`DEFAULT_STATUS`: Might Watch, Might
  Read, Might Play).
- **Completed below a known total**: the counter is set to the total, as Mark
  completed does (the type's `mark_completed_list`). `Completed (解說)` keeps
  its counters.
- **A counter at or above a known total, status not completed**: the row
  becomes `Completed`. `completed_at` is never set here; a row completed by
  agreement keeps an empty date.
- **No known total** on a type with a counter: the counter parts and the
  release-status part are skipped.
- **A catalogue editor's completed row** (an account whose role holds
  `manage.catalog`): the work's release status is set as Mark completed sets
  it (`mark_completed`: Finished Airing, Released, 完結; 腰斬 kept). A
  member's row never changes the work. Movie, Anime Movie, Game and H-Game
  have no counter, so only this part applies to them.
- **Paused at** (`time_fin`) is cleared on every `Completed` and
  `Completed (解說)` row.
- **A status the same save sent wins** over that row's count: the save names
  the row (`keeping_sent_status`), and it is not moved into Completed by
  agreement.

What a pipeline fetches never completes a row: a source may say only that the
**work** has finished airing, which `autofill` writes. A row is completed by
its own account's save, by Mark completed, by reaching the total, or by
Completion agreement comparing the row's own counter with the work's total.

### Progress numbers are floats

Every progress count and total is a float: `ep_fin`, `ep_total`,
`ep_previous`, `issue_fin`, `issue_total`, `page_fin`, `page_total`,
`vol_fin`, `vol_total`, `ch_fin`, `ch_total`, book's `arc_fin`,
`ch_fin_in_arc` and totals, H-Comic's `ch_behind`, and an order step's
`ep_start` / `ep_end`. A viewer can be 2.5 episodes into a show whose
total is 12.5. Not `achievements_total`, and not `vol_fin_page`, which is a
page. Every way a value arrives keeps the fraction: the API schemas, the
viewer's `PUT /api/me/list`, a Pull (`parse_from_sheet(..., float)`), and the
Fill/Replace clamp above.

**The tracker's + and − go to the next integer in that direction**: + is
`floor(x) + 1` and − is `ceil(x) - 1`, so `1.2` + → `2`, `1.2` − → `1`,
`2.5` + → `3`, `2.5` − → `2`, and an integer steps by one (`2` + → `3`).
A value within `1e-9` of an integer counts as that integer, so float noise
never makes a step skip one. − stops at 0. + stops at the total and never
passes it, a fractional one included: `2` + with a total of `2.5` → `2.5`;
at the total it does nothing. The rule is one helper,
`frontend/src/lib/progressStep.js`, and every stepper uses it - the detail
pages' trackers, the dashboard cards, and book's arc cursor (`arcStep`,
`wholeArcStep`). Typing into a counter takes a fraction as typed.

Whole values display without `.0`, and a sum's float noise is rounded away
for display (`formatProgress`): `ep_previous` 0.1 plus `ep_fin` 0.2 shows a
cumulative 0.3.

### External ratings and ranks have limits

Every person's edit refuses an external rating or rank past its limit with a
**422** naming the field ("MAL rating must be between 0 and 10."):

| Field | Allowed |
|---|---|
| `mal_rating` | 0 to 10 |
| `anilist_rating` | 0 to 100 |
| `anilist_rank`, `anilist_popularity_rank` | 1 or more |
| `imdb_rating`, `imdb_series_rating` | 0 to 10 |

Both ends are allowed. `mal_rank` is free text (`#1234`) and is not checked.
The limits are `EXTERNAL_RATING_LIMITS` in
`app/services/domain/external_ratings.py`.

- **The write schemas** of anime, anime movie, manga, book, movie, TV show and
  cartoon mix in `ExternalRatingLimits` (`app/schemas/external_ratings.py`).
  Response schemas do not: a read serves whatever is stored.
- **The entry `PATCH`**, whose body is a raw dict, checks the same limits
  (`normalize_patch_ratings`). A numeric string is read as its number, a blank
  string clears the value, and any other string is refused ("IMDb rating must
  be a number.").
- **The forms** take these as number inputs with the same `min` and `max`.
- **Data no person typed is not refused.** Pull, Fill, Autofill and Replace
  write the source's value whatever it is. An OMDb or sheet value that is not
  a number ("N/A") is stored as empty, since the IMDb columns are numbers.

### No count is below 0

Every person's edit refuses a negative count with a **422** naming the field
("Episode total cannot be below 0."): episode, volume, chapter, arc, issue
and page totals; previous episodes; runtime; every progress counter,
`vol_fin_page`, `ch_fin_in_arc`, `ch_behind` and the achievement pair
included; an order step's `ep_start` / `ep_end` and `position`; a book unit's
`position` and `ch_count`. The labels are `COUNT_LABELS` in
`app/services/domain/count_limits.py`.

- **The write schemas** - every media type's `Create` / `Update`, a book's
  `BookUnitWrite` and an order step's `OrderItemCreate` / `OrderItemUpdate` -
  mix in `NonNegativeCounts` (`app/schemas/counts.py`). Response schemas do
  not: a read serves whatever is stored.
- **The raw-dict paths** check the same rule themselves: an entry `PATCH`
  (its catalogue keys and each item of a nested list, such as a book's
  `units`) and `PUT /api/me/list` (through `write_list_payload`).
- **The forms refuse first, in the same words** (`frontend/src/lib/progressLimit.js`):
  an Add or Modify save of a media entry (`formCountProblem`, a warning
  toast), a typed tracker count (`ProgressInput`'s `limit`, or the card's own
  handler, an error toast) and an order step's episodes in `OrderEditor`.
- **Data no person typed is not refused.** Pull, Autofill, Fill and Replace
  write what their source held; the per-type clamp
  ([Episode / volume / chapter math](#episode--volume--chapter-math)) still
  runs where it ran.

### Progress above its total is refused

A write that leaves the acting user's list row above the total it displays
is refused with a **422** naming the field and both numbers: "Episodes
watched (13) is above the episode total (12)." A blank total refuses
nothing, and values the row's display does not show are not compared. The
rule is `progress_overruns` in `app/services/domain/count_limits.py`, which
the check "Progress Above Total" ([below](#the-check-progress-above-total)) shares, so the two agree on what
"above" means.

| Type | Compared |
| --- | --- |
| Anime, TV Show, Cartoon, Hentai | `ep_fin` ≤ `ep_total` |
| Comic | `issue_fin` ≤ `issue_total` |
| H-Comic | the region's counter: `page_fin` ≤ `page_total` (JP), `ch_fin` ≤ `ch_total` (KR) |
| Manga | `vol_fin` ≤ `vol_total` and `ch_fin` ≤ `ch_total`; `vol_fin_page` has no total |
| Book, VOL JP/KR | `vol_fin` ≤ `vol_total_original` |
| Book, VOL TW | `vol_fin` ≤ `vol_total_tw` |
| Book, CH | `ch_fin` ≤ `ch_total` |
| Book, ARC | `arc_fin` ≤ the number of arc rows |
| Book, ARC + CH | `arc_fin` ≤ the number of arc rows, and `ch_fin_in_arc` ≤ the current arc's `ch_count` |

- **A book is checked by its effective progress display**: the row's
  `progress_display` when the book can show it, else the type's default
  (`effective_progress_display` in `book_units.py`, the server's mirror of
  `effectiveProgressDisplay` in `frontend/src/lib/bookUnits.js`).
- **The current arc** is the arc row at index `arc_fin` in position order.
  Reading past the last arc row is allowed - an ongoing web novel is read
  into an arc nobody has entered yet - so `arc_fin` equal to the row count
  is not above it, and that arc has no chapter count to pass; nor has an arc
  whose `ch_count` is blank or 0.
- **The arc count shown** - the library card's ARC (`1 / 5 ARC`) and
  ARC + CH (`arc 2/5 · 3/112 CH`), the dashboard tracker and the detail
  tracker - is the book's `arc_total` when it is known, else the number of
  its arc rows: one helper, `arcCountShown` in `frontend/src/lib/bookUnits.js`.
  The limit above stays the row count, since the rows are what the cursor
  walks.
- **Switching a row's display** to one whose total is below the volumes read
  is refused like any other overrun.
- **Every request path that writes a list row** checks it, in
  `write_list_payload`: the entry endpoints' `POST`, `PUT` and `PATCH`, and
  `PUT /api/me/list`. The check runs after the payload is applied and the
  book cursor derived, and before a finish by count, which would set the
  counter to its total and hide what was sent.
- **Only a write answerable for the overrun is refused**: one carrying the
  counted value, its total, or what picks the total (a book's display, type
  or units; an h-comic's region). A Modify save that lowers a total below
  the editor's **own** row is refused; another account's row never blocks
  it. A row a Pull left above its total still takes a write that touches
  none of these - a status change - and is listed by the check.
- **Pull, Fill and Replace do not refuse.** Pull restores the row as backed
  up; Fill and Replace never write a list row.
- **The forms refuse first, in the same words**, by the same table
  (`progressOverrunProblem` in `frontend/src/lib/progressLimit.js`): an Add
  or Modify save of a media entry, whose form holds the editor's own row, as
  a warning toast; a typed count on the dashboard cards (`DashboardCard`,
  `BookDashboardCard`, `ComicDashboardCard`) and on the detail pages'
  trackers (`EpisodeStepper`, `BookTrackerBlock`, the manga and h-comic
  counters) as an error toast. A form's book in ARC + CH is checked for its
  arcs only; the server also checks the chapters in the current arc.

### The check "Progress Above Total"

A row can still be above its total: a Pull restores rows as they were
backed up, and a total another account read past can be lowered. The
Control Center's **Progress Above Total** (`GET
/api/data-control/check/progress-above-total`, `find_progress_above_total`
in `app/services/domain/count_checks.py`) lists every such row of every
account - account, media entry, value, total - by the same
`progress_overruns` an edit is refused by, one line per value above its
total. It is read-only, writes no log row, changes nothing, needs
`manage.pipelines`, and leaves out a gated type the session's mode cannot
see. It is not a Calculate All step.

### A paused position is cleared by progress

`time_fin` - **Paused at** in the UI - is where the viewer stopped playback in
one of the six watching types (anime, anime movie, movie, TV show, cartoon,
hentai): `1:10:00` into a movie, `14:35` into the episode after `ep_fin`. It
is free text and is never parsed; a write stores it stripped, and a blank as
NULL (`clean_time_fin`).

A position belongs to one point in the work, so the server drops it when the
viewer moves past that point. The rules run in `apply_list_payload`
(`clear_stale_time_fin` in `app/services/domain/user_list.py`), after the
payload is applied and against what the row held before it, so they hold
whatever client writes and on every request path that writes a list row: the
entry endpoints' `POST`, `PUT` and `PATCH` - which is the detail page's
tracker, the Add and Modify forms, the dashboard's `+` and the seasonal pages
- and the caller's own `PUT /api/me/list/{media_id}`.

1. **Becoming Completed clears it.** The status moving from outside
   `COMPLETED_WATCH_STATUSES` (`Completed`, `Completed (解說)`) into it sets
   `time_fin` to NULL, whatever else the write carried, including a position
   sent in the same write: a finished work has nothing paused part-way.
   **It is a transition, not a level.** A write that re-sends `Completed` on
   a row that already was Completed is not becoming anything, so a rewatch of
   a finished entry can record where it paused.
2. **`ep_fin` changing clears it** - anime, TV show, cartoon and hentai -
   up or down, blank included, because the position belonged to the episode
   after the old count and a new count points at another one. A blank counts
   as 0, so only a different number is a change; re-saving the same count
   leaves the position alone.
   **A new position in the same write wins.** When that write also carries a
   non-empty `time_fin` that differs from the stored one, the writer has said
   where the episode is paused, and that value stands. Re-sending the stored
   value is not new: the Modify form sends every field back as it loaded
   them, so changing the episode there still clears the position.

`POST /{id}/complete`, and a `PATCH` that carries `ep_fin` to its total (see
above), finish through `mark_tv_list` / `mark_movie_list`, which clear
`time_fin` themselves - so reaching the total clears it even when the same
write named a new position.

A Pull restores `time_fin` verbatim and runs neither rule: the sheet is a
copy of rows that were already consistent when they were backed up.

### A game has five completion axes, and they are independent

Every other media type answers "how far in am I" with one fraction. A game
answers it with five columns that move separately, none derived from any
other and none derived from `playing_status`:

| Axis | Column(s) | Why it is its own axis |
| --- | --- | --- |
| Depth of content | `completion_level` (`Main Story` → `Main + Extras` → `Post-game` → `Completionist`) | A ladder of how much of the game was played. Independent of `playing_status`: `Active Playing` **plus** `Main Story` is the ordinary state of having rolled credits and still playing for achievements. |
| Endings | `all_endings` (GAME_COMPLETION_FLAGS) | Orthogonal to the ladder: every ending can be seen on a main-story-only run, and missed on a Completionist one. `Inapplicable` for a game with no endings to see. |
| Achievements, judged | `all_achievements` (GAME_ACHIEVEMENT_FLAGS: `Fully` → `Yes` → `No`, or `Inapplicable`) | Deliberately not derived from the counts below. The counts are frequently unknown - a row entered before the numbers were looked up, which is `NULL`, or a platform that publishes no achievement list, which is `Inapplicable` - so "did I get them all" is answered directly. `Fully` is every achievement including the hidden ones, `Yes` every one except them. |
| Collectibles | `all_collected` (GAME_COMPLETION_FLAGS) | Every in-game collectible gathered. A Completionist run can still miss one, and a game with nothing to collect is `Inapplicable`. |
| Achievements, counted | `achievements_earned` / `achievements_total` | A number the platform keeps, not a judgement about content. |

Consequences worth stating plainly, because they are what makes games unlike
every other type:

- `playing_status = "Completed"` does **not** imply any particular
  `completion_level`, and no `completion_level` implies `Completed`.
- There is deliberately **no "partly completed" status**. A game whose credits
  rolled but whose post-game is untouched — Pokémon with the story done and the
  Pokédex empty — is `Completed` (or `Active Playing`, if still going) plus
  `completion_level = "Main Story"`. A `completion_level` below `Completionist`
  *is* the partial signal; putting depth of finish back into the status would
  make combinations like "Partial Completed + Completionist" meaningless.
- `Play Anytime` is the opposite case: nothing to resume and nothing to finish.
  It separates from `Paused` (mid-playthrough, means to finish) and
  `Temp Dropped` (walked away). One value covers sandbox, live-service and
  roguelike titles, because what differs between Minecraft, Valorant and Slay
  the Spire is the game's design, not the state the user is in — the
  live-service half of that is already visible on `release_status = "Ongoing"`.
- No check function and no post-processing pass infers completion from the
  numbers. Only the user knows, so `POST /{id}/complete` on a game or H-Game
  runs `mark_game_catalog`, which sets nothing, and `mark_game_list`, which
  sets the list row's `status` to `Completed` and leaves `completion_level`,
  the three `all_*` flags and the achievement counts exactly as they were.
- `hours_played` is not progress either: nothing compares it to
  `hltb_main` / `hltb_main_extra` / `hltb_completionist`, which are reference
  times, not totals to fill.

### Ownership is derived from the copy rows

A game has no `ownership` column. `derive_game_ownership(entry)`
(`app/services/domain/game_copies.py`) reads the entry's `game_copy` rows and
returns the first kind any of them carries, in the fixed precedence
**Owned → Subscription → Wishlist → Not Owned**, or `None` when there
are no copies. Nothing to keep in sync: the copy rows are the only truth.
`Free` is not an ownership: a copy claimed for nothing is `Owned`, and how it
was got is its `acquisition` (`Free`).

The list filter `?ownership=` (registry `extra_filters=_game_ownership`) is
therefore an `EXISTS` over `game_copy`, not a column comparison — it asks for
games with at least one copy row saying that word, which is a slightly wider
question than "the derived value equals it" for a game holding several kinds
of copy. The `ownership` on `GameResponse` and `HGameResponse` is
`derive_game_ownership` over the copies the response carries, which are the
viewer's own.

### Game copies are the account's own

A `game_copy` row is one account's purchase record (`user_id`), on a game or
an h-game; nothing else keeps one. Every account holding `self.list` writes
its own copies from the detail page's Copies section, through
`PUT /api/me/copies/{media_id}`, and an editor also through the Add / Modify
form's `copies`. Both go through `write_game_copies`
(`app/services/domain/game_copies.py`), which reconciles **only the saver's
rows**:

- a save that does not send `copies` leaves them unchanged; `[]` deletes the
  saver's copies; a row with the `system_id` of one of the saver's copies
  updates it, a row without one is inserted, a copy the list omits is
  deleted - another account's copies are never matched, read or deleted;
- an account without `self.list` keeps no copies: on the Add / Modify form
  its `copies` are skipped and the rest of the save goes through, and the
  `/api/me/copies` route answers it 401;
- nothing makes a copy unique beyond its id, so one account may hold several
  copies of a game on one storefront and format;
- the acquired date is `YYYY`, `YYYY-MM` or `YYYY-MM-DD`, and the storefront,
  ownership, format, acquisition and both currencies are fixed choices,
  refused (422) when a save changes them to a value off their list.

### A list price and the copies held

A game's list price is its three `price_original_us` / `_jp` / `_tw`
columns, the undiscounted storefront price. The Control Center's Game
Price Checks compare it with the installation owner's copies
(`app/services/domain/game_price_checks.py`), across games and h-games
alike, and its two lists read zero differently on purpose:

- **A Free copy's game should read exactly 0 in all three regions.** A
  blank region is a column nobody filled, not a recorded "costs nothing",
  so Free Games With a List Price lists any game held Free whose three
  prices are not all 0, and its fix sets all three to 0. The fix re-checks
  each ticked game first and skips one no longer held Free or already 0.
  A 0 survives Steam: `price_original_*` is fill-only, written only while
  the column is NULL, and Backup and Pull carry `0.00` through the sheet.
- **A Bought copy's game has no list price when every region is NULL or
  0** — the game spend block's `listPrice` rule, where a zero list price on
  a bought game is a column never filled in. Bought Copies Without a List
  Price lists every such copy; it writes nothing, because there is no
  price to supply on the admin's behalf. It lists a bought copy with no
  `price_paid` too, which the spend block does not count, since its game
  is missing the same figure.

Both read the installation owner's copies (`installation_owner_id`),
whoever presses the button: a copy is a purchase record and belongs to its
owner, and the checks ask about the catalogue's prices against the one
collection the installation keeps. With no installation owner nothing is
listed, and each answer's `owner_found` is false. The fix still writes the
game's own columns, which are catalogue facts, but only on a game the owner
holds a Free copy of. An h-game is left out, from both lists and the fix,
for a caller whose mode cannot see the type.

---

## 4a. Book two-stage progress (`app/services/domain/book_units.py`)

A book with `book_unit` arc rows (`type = "網路小說"`, or any book an admin
gave arc rows to) tracks progress in two stages instead of one flat chapter
counter: `arc_fin` counts arcs that are **fully finished**, and
`ch_fin_in_arc` is the chapter position inside the arc currently being read
— the arc at index `arc_fin` (0-based) among the book's arc rows in
`position` order. Screens show that arc one-based, as arc `arc_fin + 1`
(`arcProgressView`, see [entry-types.md](entry-types.md)); what is stored is
the finished count.

**Derivation** (`derive_book_catalog` for the work's half and
`derive_book_list` for each reader's cursor, called unconditionally on every
create/update/patch by the router, whether or not the write touched `units`,
and by Calculate's Sync: Book):

- **The totals are never derived.** `arc_total`, `ch_total`,
  `vol_total_original` and `vol_total_tw` are typed or filled from an
  external source, and no save, Calculate step or Mark completed works them
  out from the unit rows: a book's unit information is often incomplete, so
  the rows' count or chapter sum is not the work's length. A book whose rows
  go past its totals, or that holds rows of a kind its type does not take,
  is listed by the check "Book totals and unit rows" instead
  ([below](#book-totals-and-unit-rows)).

- **Volume-only type first** (`type` in `BOOK_VOLUME_ONLY_TYPES`, i.e.
  `輕小說` and `小說`): nothing is derived. `arc_total` and `ch_total`
  go to null, `arc_fin`, `ch_fin` and `ch_fin_in_arc` to `0`, and the volume
  columns are left alone. This branch wins even when arc rows are present —
  the editor cannot create them for these types, but a sheet Pull can, and a
  type that counts volumes has no chapter counter to derive. Because the rule
  lives here rather than in the forms, it also holds for Pull, Fill and
  Calculate.
- With no arc rows: only `ch_fin_in_arc` is zeroed; `arc_fin` and `ch_fin`
  are left as stored (flat) values.
- With arc rows: `ch_fin = sum(ch_count of the arc_fin fully-finished arcs) + ch_fin_in_arc`.
  `arc_fin`/`ch_fin_in_arc` are first passed through the rollover rule below.

**Choosing the counter** (`progressDisplayOptions` / `effectiveProgressDisplay`,
`frontend/src/lib/bookUnits.js` - display only, no server component):
`progress_display` may hold `vol_original`, `vol_tw`, `ch`, `arc` or `arc_ch`,
but the dropdown offers only what the entry can render - volume counters
except on `網路小說`, chapter counters except on the volume-only types, and the two
arc counters only once the book actually has arc rows. A stored value outside
that set is ignored for rendering and the derived mode is used instead, so a
`網路小說` row left holding `vol_tw` by a Pull or a type change cannot draw a
volume row the type does not have.

`arc` steps a whole arc at a time (`wholeArcStep`): `arc_fin` moves by one and
`ch_fin_in_arc` resets to `0`, which keeps `ch_fin` exactly the sum of the
finished arcs. It is clamped at both ends, unlike the chapter rollover below,
which deliberately runs past the last recorded arc.

**Rollover** (`normalize_arc_progress`, mirrored in the frontend as
`arcStep` in `frontend/src/lib/bookUnits.js`): folds an out-of-range
`ch_fin_in_arc` into the right arc after a step.

- *Carry up*: while the current arc (`counts[arc_fin]`) has a known,
  positive `ch_count` and `ch_fin_in_arc >= ch_count`, subtract that arc's
  count from `ch_fin_in_arc` and increment `arc_fin`. An arc with an unknown
  (`None` or `0`) `ch_count` stops the carry — there is no width to
  subtract past it.
- *Carry stops at the last recorded arc, on purpose* (Decision D): an
  ongoing web novel is read into an arc nobody has entered a row for yet, so
  carrying past the last arc would discard real progress. `ch_fin_in_arc` is
  **not** clamped there — a value larger than the last arc's `ch_count` is
  left as-is once `arc_fin` reaches the arc count.
- *Borrow down*: a negative `ch_fin_in_arc` (stepping back past the start of
  the current arc) decrements `arc_fin` and adds the previous arc's
  `ch_count`; a result still negative at `arc_fin == 0` clamps to `0`.

**Worked example** (the anchor case): arc 1 has `ch_count = 100`, arc 2 has
`ch_count = 112`. A cursor of `arc_fin = 1, ch_fin_in_arc = 101` (into arc 2,
101 chapters in) derives
`ch_fin = 100 (arc 1, fully finished) + 101 = 201` — **not** 101 or 213.
`ch_total` stays whatever was typed or filled, blank included.

**Display key** (`unit_display_key` / `unitDisplayKey`): a unit's shown
label is its explicit `unit_key` if set, otherwise
`"{BOOK_UNIT_KEY_PREFIX[unit_kind]} {position}"` (e.g. `"Vol 1"`,
`"Arc 2"`). Generated, never stored; computed server-side as
`BookUnitResponse.display_key` and previewed client-side before save.

**Decision B — volume/arc asymmetry, deliberate.** Only `arc` rows are
authoritative. `volume`, `story` and `chapter` rows are optional display
enrichment: adding, editing or deleting them never changes `vol_fin`,
`vol_total_original` or `vol_total_tw`, which remain the denominators for
volume-based progress exactly as they were before `book_unit` existed. The
asymmetry exists because `ch_count` — the one number progress derivation
needs — lives only on arc rows; a volume has no equivalent "width".

### Book totals and unit rows

Because the totals are never derived, a book's arc rows can pass them. The
Control Center's **Book Totals and Unit Rows** (`GET
/api/data-control/check/book-totals`, `find_book_totals_over` in
`app/services/domain/count_checks.py`) lists every book with more arc rows
than its `arc_total`, or whose arc rows' `ch_count`s add up to more than its
`ch_total` - each only when that total is set. Fewer rows than the total is
a book whose units are not all entered, which is normal, and is not listed.
It also lists every book holding unit rows of a kind its book type does not
take (`BOOK_UNIT_KINDS_BY_TYPE`, read through `unit_kinds_for_type`: 輕小說
and 小說 volumes only, 網路小說 arcs only, 短篇集, 指南/設定集 and 其他
volumes, stories and chapters, a type off the list volumes only) - a Pull,
or a type changed after the rows were entered, can leave them. Each row
names its `book_type` and the `wrong_kinds` it holds, sorted.
Read-only, no log row, changes nothing, `manage.pipelines`.

**Companies on Games Without an IGDB Link** (`company_checks.py`) lists every
studio and publisher credited on a Game or H-Game that has an `igdb_id`,
where the company itself has none, each with the media entries it is
credited on. Read-only, no log row, changes nothing, `manage.pipelines`; a
gated type's media entries are left out for a session that cannot see it.

---

## 5. Missing-value checks that drive Fill (`checking.py`, `utils.py`)

Fill queues an entry only if `has_missing_values_<type>` says something is
blank. "Blank" means `None`, an empty/whitespace string, or a date short of a
day - a year (`2020`) or a year and month (`2020-05`) - the same test the
data completeness tier uses (`release_date.is_unfilled`). The field lists live
in `app/utils/utils.py`.

**A date short of a day queues the media entry, except for a year-only
source.** Comic Vine (Comic) and Open Library (Book) give a year and never a
day, so their checks count a date missing only when it is blank: a year-only
media entry would otherwise be fetched on every run for nothing. Where a
source has no day either, the date stays short of one and the media entry is
queued again on the next Fill, as for any other field its source cannot fill.

**What Fill writes into a date** (`release_date.fuller`, through
`fill_date`), Fill and Replace alike: a blank date takes the source's date; a
date short of a day takes a more precise one that agrees with it - the same
year, and the same month when a month is stored (`2020-05` becomes
`2020-05-17`, never `2020-06-01`); anything else is kept. So no write makes a
date less complete, and a source that disagrees never overrides a date typed
by hand. Every date-writing source does this: Tenrai, TMDB, IGDB, DLsite,
Comic Vine and Open Library (whose `release_date_tw` copy of the JP date
follows the same rule).

**Fill and the data completeness tier are separate.** Fill decides what is
incomplete by its own per-type lists below, not by the tables of section 5a:
it does not read the tier, so a media entry below Complete is not queued for
that. The one point where they meet is the **Does not exist mark**: a field
carrying it is never missing for Fill - a column, a credit (keyed as the edit
form keys it, `completeness.mark_key`), and a date short of a day marked "No
day" alike - and Fill, Replace and Autofill never write into it
(`marked_fields_kept` around every fetch in `runner.py` puts back what a
fetch wrote there, and `_download_cover` does not download a marked cover).

**The credits a source fills** (`FILL_CREDIT_ROLES`, `has_missing_credits` in
`checking.py`): Anime and Anime Movie `studio`; Manga and Book (the MAL row
only) `author` and `illustrator`; Game `studio` and `publisher` (發行商) and
H-Game `studio`, on the IGDB row (an `igdb_id`). A media entry is queued while
any of these roles has no credit and is not marked. A credit its source cannot
supply - a MAL studio held for review, an IGDB game with no developer - leaves
the media entry queued on every Fill, as any other gap its source cannot fill
does.

| Type        | `*_FIELDS_TO_FILL`                                                                                                        | Extra rules                                                                                                                                                                                                                                                                             |
| ----------- | ------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Anime       | `airing_type, airing_status, release_date_jp, release_season, mal_rating, mal_rank, ep_total, runtime_min, cover_image_file` | `release_date_tw` is missing too, except on an anime typed `Movie`, whose TW date MAL's never fills (`anime_release_date_tw`). `Not Yet Aired` entries ignore missing `mal_rating`/`mal_rank`. `ep_previous` is *added* as missing only when it is `None` **and** the entry is TV/ONA with no `ep_special` and a non-blank `season_part` (the same eligibility as section 3). Because Tenrai cannot supply `ep_previous`, an anime whose only gap is that field is re-fetched on every run. `official_link`/`twitter_link` are gone from this list on purpose: Fill now writes them as `media_source` reference rows, and the columns themselves were dropped, so naming a dropped column here would make every anime read as permanently missing. Also missing on an AniList gap (below). |
| Anime Movie | `release_status, release_date_jp, length_min, mal_rating, mal_rank, cover_image_file`                       | `Not Released` ignores rating/rank. `ep_total` is **not** required (and autofill never writes it); `release_type` is not checked - `Cinema` is a value, not a gap. A film MAL gives no duration for stays eligible. Same `official_link`/`twitter_link` exclusion as Anime. Also missing on an AniList gap (below). |
| Movie       | `length_min, release_status, release_date_usa, imdb_rating, cover_image_file`                                             | Plus `MOVIE_LINK_FIELDS_TO_FILL = [("credit","director")]`: the entry is also missing if it has no `director` credit row in `media_credit`. The spec additionally requires `imdb_id`; `apply_extract_imdb_id` derives it from `imdb_link` first, so a link-only movie is queued. |
| TV Show     | On `TV` or with no airing type: `airing_status, release_date, imdb_rating, imdb_series_rating, ep_total, runtime_min, cover_image_file` (`TV_SHOW_FIELDS_TO_FILL`); on `Special`: `release_date, imdb_rating, cover_image_file` (`SPECIAL_FIELDS_TO_FILL`) | The spec additionally requires `imdb_id`, derived from the link first. A Special is routed by TMDB's Find to the movie, TV or episode path (below), so it is checked only on the three columns every path fills. |
| Cartoon     | `TV`: `airing_status, release_date, imdb_rating, imdb_series_rating, ep_total, runtime_min, cover_image_file` (`CARTOON_TV_FIELDS_TO_FILL`); `Movie`: `airing_status, release_date, imdb_rating, runtime_min, cover_image_file` (`CARTOON_MOVIE_FIELDS_TO_FILL`); `Special`, any other airing type and none: `release_date, imdb_rating, cover_image_file` (`SPECIAL_FIELDS_TO_FILL`) | The list is chosen by `airing_type` in `has_missing_values_cartoon`. Every airing type is filled; the spec additionally requires `imdb_id`, derived from the link first. `runtime_min` is checked on TV and Movie, where TMDB has a runtime to give, and not on a routed entry, whose episode path often has none - checking it there would queue such an entry on every Fill. |
| Manga       | `serialization_status, release_date, end_date, mal_rating, mal_rank, cover_image_file`                                     | `未出` ignores rating/rank. When `serialization_status == "完結"`, also missing if **either** `vol_total` or `ch_total` is `None` - so a finished series MAL gives one total for stays eligible. Also missing on an AniList gap (below). |
| Book        | same as manga, with `release_date_jp` for `release_date`                                                                  | Gate: `mal_link is None` → never missing by this list. `未出` ignores rating/rank. `完結` rule uses `vol_total_original` and `ch_total`, missing when **either** is `None`. Also missing on an AniList gap (below), on the MAL branch. A book with no `mal_link` and an `openlibrary_id` is checked by `has_missing_values_book_openlibrary` instead: `BOOK_OPENLIBRARY_FIELDS_TO_FILL` (`release_date_jp`, `release_date_tw`, `cover_image_file`) and the `author` credit. |
| Comic       | `release_date, issue_total, cover_image_file`                                                                             | Plus `COMIC_LINK_FIELDS_TO_FILL`: `author` credit, `illustrator` credit, `publisher` credit — Comic Vine's publisher resolves to a `publisher` entity, not a tag. Imprint, continuity, era and events and `end_date` are manual and never required — Comic Vine does not model them.                                                          |
| H-Comic     | `serialization_status, release_date, end_date, cover_image_file` (`H_COMIC_FIELDS_TO_FILL`)                               | The spec additionally requires `mal_id`. On a KR entry whose `serialization_status` is `完結`, also missing while `ch_total` is `None`; a JP entry counts pages, which MAL does not report. |
| Hentai      | `airing_status, release_date, ep_total, cover_image_file` (`HENTAI_FIELDS_TO_FILL`)                                       | The spec requires `mal_id`; an `anidb_id` alone does not queue an entry, since nothing fetches from AniDB. These are the only four things Tenrai fills on a hentai, so nothing else can make one eligible. |
| Studio      | `mal_link, founded_date, name_jp, website_url, logo_file`                                                                 | One of the four non-media types Fill covers, with the two Person pipelines and Character. The spec additionally requires `mal_id` to be set — a studio with no MAL id has no source to fill from, however empty it is. Pasting the producer URL into `mal_link` is enough: `apply_extract_mal_id_studio` derives the id before eligibility is checked (section 2), on Fill and on every studio write. `my_rating`, `countries` and `defunct_date` are absent on purpose: MAL's producer record reports none of them, so listing them would leave every studio permanently missing. |
| Person (MAL) | `mal_link, name_en, name_jp, photo_file` (`PERSON_FIELDS_TO_FILL`)                                                      | A non-media type. Walks `person`; the spec also requires `mal_id`, and nothing else — whatever role the person holds. `apply_extract_mal_id_person` derives the id from a pasted people URL first, on Fill and on every person write. Birthday, website and the about text are not columns, so they are not listed. `name_alt` is not checked: a person missing only the alternate names is not fetched, though a fill that runs for another gap still writes them. |
| Person (TMDB) | `name_en, photo_file, gender` (`PERSON_TMDB_FIELDS_TO_FILL`, `has_missing_values_person_tmdb`)                         | A non-media type, run after Person (MAL). The spec also requires `imdb_id`; `apply_extract_imdb_id_person` derives it from a pasted `imdb.com/name/nm<digits>/` URL first, on Fill and on every person write. `gender` counts as a gap though TMDB often reports none (`0`) or one outside the person vocabulary (`3`): such a person stays eligible and is fetched again on every run, the cost of never guessing a gender. |
| Character   | `mal_link, name_en, name_jp, photo_file` (`CHARACTER_FIELDS_TO_FILL`)                                                    | A non-media type. The spec additionally requires `mal_id`; `apply_extract_mal_id_character` derives it from a pasted character URL first, on Fill and on every character write. `name_cn` is absent on purpose: MAL carries no Chinese name, so listing it would leave every character permanently missing. `name_alt` is not checked either: a character missing only its nicknames is not fetched, though a fill that runs for another gap still writes them. Only the character row is checked - an identity has no MAL link to fill from. |
| Game        | `igdb_link, release_date, cover_image_file` (`GAME_FIELDS_TO_FILL`)                                | Four clauses, ORed rather than gated together: the IGDB clause above requires `igdb_id` set; `needs_igdb_id_lookup(e)` admits an entry with a public IGDB link and no `igdb_id`, so its id can be looked up by the slug; `has_missing_values_hltb(db, e)` admits one whose HowLongToBeat row or any of `hltb_main`, `hltb_main_extra`, `hltb_completionist` is empty, that has a Latin name, and whose last search did not miss (`hltb_missed_at` is `NULL`) - the times are HowLongToBeat's, not IGDB's, so they are not in the column list; the Steam clause is separate and ignores this column list entirely — `has_missing_values_game_steam(e)` is true when `steam_appid` is set and Steam has written **nothing at all** yet (`metacritic_score`, `price_original_us` and `achievements_total` all `None`). Deliberately not folded into the column list above: a free game has no price, an obscure one no Metacritic score, and many have no achievements, so testing those individually would leave such an entry eligible forever. `steam_appid` itself is written by IGDB, not typed in or picked directly — pasting a `store.steampowered.com/app/<id>` link into `steam_link` and running `apply_extract_steam_appid` (section 2) is the only hand-typed path onto it. Refreshing columns Steam already filled is Replace's job, not Fill's — see [external-sources/README.md](external-sources/steam.md). A missing cover counts only through the IGDB clause: a game linked to Steam alone whose Steam columns are filled is not queued for its cover alone; Replace, which selects every entry with a `steam_appid`, still fetches it. |

**The genre gap.** A media entry without genres is also Fill-eligible,
whatever its columns say: anime, anime movie and manga with a `mal_id`, a
MAL-linked book with a `mal_id`, a movie, TV show or cartoon with an `imdb_id`
(TMDB), and a game with an `igdb_id`, each while
`needs_source_values(db, entry.system_id, media_type, source)` holds - every
field source values fill is empty (Genre Main, Genre Sub and Label; on a game
Game Genre, Game Theme, Game Mode and Game Platform) **and** no `source_value`
row of that source is recorded for it. A tag in any of those fields, set by
hand or by an alias, keeps the media entry out; so does a recorded value still
pending review. Fill clears a media entry's source values once every one is
mapped or blocked (`clear_settled_source_values`, before it selects), so after
the review the fields decide alone. The flow is two Fills: the first records
the values and tags what already resolves, the owner settles the rest, and the
next one clears the settled rows and skips the media entry, whose fields now
hold its genres. A media entry whose source returns no genre, or only blocked
ones, records nothing that stays and is asked again on every Fill - accepted.
A value remapped or unblocked after its media entry was cleared reaches it only
through Replace. The gated types have no such clause: they record nothing.
See [systems/aliases.md](systems/aliases.md).

**The AniList gap.** On anime, anime movie, manga and book (book's MAL branch), an entry with a `mal_id` is also Fill-eligible while `has_missing_values_anilist(db, entry)` is true: `anilist_rating`, `anilist_rank` or `anilist_popularity_rank` is `None`, or it has no AniList `reference` row in `media_source`. An unreleased entry - `airing_status` `Not Yet Aired`, `release_status` `Not Released`, `serialization_status` `未出` - is exempt from all four, as from its MAL rating and rank. An entry AniList has no record of, or no all-time rank for, is therefore picked by every Fill - accepted ([open-items.md](open-items.md)).

**Airing types and the IMDb autofills.** `CARTOON_AIRING_TYPES = ("TV", "Movie", "Special")` and
`TV_SHOW_AIRING_TYPES = ("TV", "Special")` (`constants.py`) are what the
dropdowns offer via `/api/constants`. Fill, Replace and the single Replace
run on a cartoon of **every** airing type, and on a TV show of either.

- **The airing type decides the path where it can.** A cartoon on `TV` and a
  TV show on `TV` (or with no airing type) take the TV path - the season
  `season_part` names, read from TMDB's season record and OMDb's season
  listing. A cartoon on `Movie` takes the movie path.
- **A Special is routed by TMDB.** A cartoon's or TV show's `Special` - and
  a cartoon of any other airing type, or none - is routed by what TMDB's
  `/find/{imdb_id}?external_source=imdb_id` returns for its IMDb id:
  `movie_results` → the movie path, `tv_results` → the TV path,
  `tv_episode_results` → the episode path, the movie winning when several
  come back. The episode path writes the episode's air date as
  `release_date`, its runtime when TMDB gives one, the **show's** poster as
  the cover (one more request, `/tv/{show_id}`; the episode's still is
  landscape), and OMDb's rating for the episode's own IMDb id as
  `imdb_rating`. The path found is not stored; each fetch routes again
  (`_autofill_season_entry` in `autofill.py`).
- **Nothing found.** A Find answer with none of the three is reported as
  `TMDB: fetch failed (no such record)`.

The full field list per path is [external-sources/tmdb-omdb.md](external-sources/tmdb-omdb.md#routing-a-special).

**Fill writes scores only when empty.** A Fill writes `mal_rating`, `mal_rank`, the three AniList values, `imdb_rating` and `imdb_series_rating` - and on games Steam's `metacritic_score`, `hours_played` and `achievements_earned` and HowLongToBeat's three `hltb_*` times - only where the entry has none; the bulk Replace, **Autofill & update**, the Add save and **Save & Replace** overwrite them whenever the source has a value ([data-actions.md](data-actions.md)). The IMDb two are asked for outside the bulk Replace only while one of them is empty, because OMDb's daily quota is spent on every request ([external-sources/tmdb-omdb.md](external-sources/tmdb-omdb.md#when-each-source-is-asked)).

The link checks (`_link_missing`) read `media_credit` / `media_tag` through
`credit_names` / `tag_values`; the dropped `director` / `writer` / `artist` /
`publisher` columns are no longer consulted anywhere.

### Episode / volume / chapter math

`apply_validate_episode_math` (anime, TV, cartoon, hentai) and `apply_validate_vol_math`
/ `apply_validate_ch_math` (manga) sanitise the pair `(total, fin)`:

- `total` in `(None, "", "?")` → `None` (episodes only accept `"?"`); non-numeric or non-finite (`nan`, `inf`) → `None`; negative → 0.
- `fin` in `(None, "")` → 0; non-numeric or non-finite → 0; negative → 0.
- `fin > total` → `fin = total`.
- Both are floats and are never truncated: a total of `12.5` stays `12.5`
  ([Progress numbers are floats](#progress-numbers-are-floats)).

The episode version is skipped entirely when both values are `None`.

### 動畫瘋 (Bahamut) availability

`apply_check_baha` (anime, anime movie): a 動畫瘋 link means the entry is
available on Bahamut's 動畫瘋. The `Platform` value is `動畫瘋`, and code
finds it by that name (`BAHAMUT_VALUE`), so renaming it on the Options page
breaks this rule — rename it in a migration that changes the constant too.
The verdict lives on the entry's 動畫瘋 `main`
`access` row in `media_source` — if that row's `url` is set and its
`available` is `None`, set `available = True`. Never overwrites an existing
verdict.

---

## 5a. Data completeness (`app/services/domain/completeness.py`)

Every media entry has a data completeness tier. It is computed from the media
entry's fields every time it is asked for, is never stored and cannot be set
by hand.

| Tier | Reached when |
| --- | --- |
| Complete | every field the type's table marks C is filled |
| Temporarily complete | Manga, Book and Comic only, while the Serialization Status is on-going: every field marked T is filled |
| Sufficient | every field marked S is filled |
| Minimum | every field marked M is filled |
| Incomplete | anything less |

- **The tiers are checked top down**, and the first one met is the tier shown.
- **Temporarily complete and Sufficient are not steps of each other.** Each
  needs fields the other does not: Temporarily complete leaves out what an
  on-going series cannot have yet (End Date, the totals) and asks for what
  Sufficient does not (the AniList values, Cast, Reference Sources). A media
  entry meeting both shows Temporarily complete, so it ranks above Sufficient.
- **On-going** is a Serialization Status of `連載中`, `連載中 (不穩定)`,
  `連載中 (有生之年)`, `停更`, `可能更多` or `未出` (`ONGOING_STATUSES`): a
  series that has not ended. On any other status - `完結`, `腰斬`, or a blank
  one - Temporarily complete does not apply and is never shown.
- **Filled** means the field holds a value or carries the Does not exist mark.
  A number counts as a value even when it is `0`; a blank or whitespace
  string, `None` and an empty list do not. **A date short of a day is not a
  value**: a year (`2020`) or a year and month (`2020-05`) in any date field
  of the table - Release Date, the JP, TW and USA release dates, End Date -
  misses every tier that needs the field, until it is complete to the day or
  marked. The answer flags such a field `lacks_day`, and the edit form and the
  Control Center list name it "Release Date JP (no day)". Credits and tags are filled when the
  media entry has at least one row of that role or tag field; Main Sources and
  Reference Sources when it has a `media_source` row of bucket `main` and kind
  `access` or `reference`; Cast when it has a `character_casting` row; Units
  (Book) when it has a `book_unit` row; Content Labels (the gated types) when
  it holds at least one label.
- **A field with a condition** is needed only on a media entry that meets it
  (the "Only when" column). On any other media entry it is ignored by every
  tier and draws no mark button.

### The Does not exist mark

- **A field that cannot be filled** - the media entry has no MAL page, a book
  has no Taiwanese edition - is marked Does not exist, and then counts as
  filled for every tier.
- **The marks are stored as one value per media entry**, the `field_marks`
  JSONB column on the type's own table, holding only the marked fields:
  `{"mal_link": "does_not_exist"}`. A media entry with no marks holds `NULL`.
- **Only a field of the type's table can be marked.** A key outside it is
  refused (422).
- **A value clears the mark.** A mark is removed once its field holds a value
  typed on an edit-form save (the PUT and the PATCH of the type's router).
  Setting the marks drops any field that already holds a value. So a field
  never carries a value and a mark at once.
- **Fill, Replace and Autofill never write a marked field** and never count it
  as empty ([section 5](#5-missing-value-checks-that-drive-fill-checkingpy-utilspy)):
  whatever a fetch wrote there - a column, a credit, a tag, a source row - is
  put back when the fetch ends (`marked_fields_kept`), so a "No day" date is
  not completed either. `clear_filled_marks` still runs after each fetch and
  so finds nothing to clear.
- **A date short of a day can be marked.** The mark then says no fuller date
  exists: the year or month is kept, shown and editable, the mark button reads
  "No day", and the field counts as filled. The mark is cleared once the date
  is complete to the day, typed or filled.
- **Pull restores the marks verbatim** from the sheet's `field_marks` column
  ([external-sources/google-sheets.md](external-sources/google-sheets.md)).

### Field tables

C = Complete, T = Temporarily complete, S = Sufficient, M = Minimum. A field's
key is the name the edit form gives it: anime's composer is `music`, manga's
author `author_plot`, TV Show's and Cartoon's Official Source
`original_source`.

#### Anime

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `anime_name_cn` | C, S, M |  |
| Name EN | `anime_name_en` | C, S |  |
| Name JP | `anime_name_jp` | C, S |  |
| Franchise | `franchise_id` | C, S, M |  |
| Main / Spinoff | `is_main` | C, S, M |  |
| Original / Remake | `original_or_remake` | C, S, M |  |
| Season / Part | `season_part` | C, S, M | not for airing type Movie |
| Airing Type | `airing_type` | C, S, M |  |
| Airing Status | `airing_status` | C, S, M |  |
| Runtime | `runtime_min` | C |  |
| MAL Rating | `mal_rating` | C, S |  |
| MAL Rank | `mal_rank` | C, S |  |
| AniList Rating | `anilist_rating` | C |  |
| AniList Rank | `anilist_rank` | C |  |
| AniList Popularity Rank | `anilist_popularity_rank` | C |  |
| Release Season | `release_season` | C, S, M |  |
| Release Date JP | `release_date_jp` | C, S, M |  |
| Release Date TW | `release_date_tw` | C |  |
| EP Total | `ep_total` | C, S, M |  |
| EP Previous | `ep_previous` | C |  |
| Studio | `studio` | C, S, M |  |
| Distributor TW | `distributor_tw` | C, S |  |
| Director | `director` | C, S |  |
| Producer | `producer` | C |  |
| Music / Composer | `music` | C |  |
| Genre Main | `genre_main` | C, S |  |
| Genre Sub | `genre_sub` | C, S |  |
| Cast | `cast` | C |  |
| Cover Image | `cover_image_file` | C, S |  |
| Main Sources | `main_sources` | C, S |  |
| Reference Sources | `reference_sources` | C |  |
| MAL Link | `mal_link` | C, S, M |  |

#### Anime Movie

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `anime_movie_name_cn` | C, S, M |  |
| Name EN | `anime_movie_name_en` | C, S |  |
| Name JP | `anime_movie_name_jp` | C, S |  |
| Franchise | `franchise_id` | C, S, M |  |
| Release Status | `release_status` | C, S, M |  |
| Release Type | `release_type` | C, S, M |  |
| Runtime | `length_min` | C, S |  |
| MAL Rating | `mal_rating` | C, S |  |
| MAL Rank | `mal_rank` | C, S |  |
| AniList Rating | `anilist_rating` | C |  |
| AniList Rank | `anilist_rank` | C |  |
| AniList Popularity Rank | `anilist_popularity_rank` | C |  |
| Release Date JP | `release_date_jp` | C, S, M |  |
| Release Date TW | `release_date_tw` | C |  |
| Studio | `studio` | C, S, M |  |
| Distributor TW | `distributor_tw` | C, S |  |
| Director | `director` | C, S |  |
| Genre Main | `genre_main` | C, S |  |
| Genre Sub | `genre_sub` | C, S |  |
| Cast | `cast` | C |  |
| Cover Image | `cover_image_file` | C, S |  |
| Main Sources | `main_sources` | C, S |  |
| Reference Sources | `reference_sources` | C |  |
| MAL Link | `mal_link` | C, S, M |  |

#### Movie

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `movie_name_cn` | C, S, M |  |
| Name EN | `movie_name_en` | C, S |  |
| Franchise | `franchise_id` | C, S, M |  |
| Main / Spinoff | `is_main` | C, S, M |  |
| Movie Type | `movie_type` | C, S, M |  |
| Release Status | `release_status` | C, S, M |  |
| Runtime | `length_min` | C, S |  |
| IMDb Rating | `imdb_rating` | C, S |  |
| Release Date TW | `release_date_tw` | C, S, M |  |
| Release Date USA | `release_date_usa` | C |  |
| Director | `director` | C, S, M |  |
| Genre Main | `genre_main` | C, S |  |
| Genre Sub | `genre_sub` | C, S |  |
| Cover Image | `cover_image_file` | C, S |  |
| Exclusive Source | `original_source` | C |  |
| Main Sources | `main_sources` | C, S |  |
| Reference Sources | `reference_sources` | C |  |
| IMDb Link | `imdb_link` | C, S, M |  |

#### TV Show

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `tv_name_cn` | C, S, M |  |
| Name EN | `tv_name_en` | C, S |  |
| Franchise | `franchise_id` | C, S, M |  |
| Main / Spinoff | `is_main` | C, S, M |  |
| Season | `season_part` | C, S, M |  |
| Region | `region` | C, S, M |  |
| Airing Type | `airing_type` | C, S, M |  |
| Airing Status | `airing_status` | C, S, M |  |
| Runtime | `runtime_min` | C |  |
| IMDb Rating | `imdb_rating` | C, S |  |
| IMDb Show Rating | `imdb_series_rating` | C, S |  |
| Release Date | `release_date` | C, S, M |  |
| Total Episodes | `ep_total` | C, S, M |  |
| Genre Main | `genre_main` | C, S |  |
| Genre Sub | `genre_sub` | C, S |  |
| Cover Image | `cover_image_file` | C, S |  |
| Original Source | `original_source` | C |  |
| Main Sources | `main_sources` | C, S |  |
| Reference Sources | `reference_sources` | C |  |
| IMDb Link | `imdb_link` | C, S, M |  |

#### Cartoon

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `cartoon_name_cn` | C, S, M |  |
| Name EN | `cartoon_name_en` | C, S |  |
| Franchise | `franchise_id` | C, S, M |  |
| Main / Spinoff | `is_main` | C, S, M |  |
| Season | `season_part` | C, S, M | not for airing type Movie |
| Airing Type | `airing_type` | C, S, M |  |
| Airing Status | `airing_status` | C, S, M |  |
| Runtime | `runtime_min` | C |  |
| IMDb Rating | `imdb_rating` | C, S |  |
| IMDb Show Rating | `imdb_series_rating` | C, S |  |
| Release Date | `release_date` | C, S, M |  |
| Total Episodes | `ep_total` | C, S, M |  |
| Genre Main | `genre_main` | C, S |  |
| Genre Sub | `genre_sub` | C, S |  |
| Cover Image | `cover_image_file` | C, S |  |
| Original Source | `original_source` | C |  |
| Main Sources | `main_sources` | C, S |  |
| Reference Sources | `reference_sources` | C |  |
| IMDb Link | `imdb_link` | C, S, M |  |

#### Manga

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `manga_name_cn` | C, T, S, M |  |
| Name EN | `manga_name_en` | C, T, S |  |
| Name JP | `manga_name_jp` | C, T, S | region 日漫 |
| Franchise | `franchise_id` | C, T, S, M |  |
| Serialization Status | `serialization_status` | C, T, S, M |  |
| Region | `region` | C, T, S, M |  |
| Main / Spinoff | `is_main` | C, T, S, M |  |
| MAL Rating | `mal_rating` | C, T, S |  |
| MAL Rank | `mal_rank` | C, T, S |  |
| AniList Rating | `anilist_rating` | C, T |  |
| AniList Rank | `anilist_rank` | C, T |  |
| AniList Popularity Rank | `anilist_popularity_rank` | C, T |  |
| Release Date | `release_date` | C, T, S, M |  |
| End Date | `end_date` | C |  |
| Ch Total | `ch_total` | C, S, M |  |
| Vol Total | `vol_total` | C, S |  |
| Author (Plot) | `author_plot` | C, T, S |  |
| Author (Art) | `author_draw` | C, T, S |  |
| Publisher TW | `publisher_tw` | C, T, S |  |
| Genre Main | `genre_main` | C, T, S |  |
| Genre Sub | `genre_sub` | C, T, S |  |
| Serialization Platform | `serialization_platform` | C, T |  |
| Cast | `cast` | C, T |  |
| Cover Image | `cover_image_file` | C, T, S |  |
| Main Sources | `main_sources` | C, T, S |  |
| Reference Sources | `reference_sources` | C, T |  |
| MAL Link | `mal_link` | C, T, S, M |  |

#### Book

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `book_name_cn` | C, T, S, M |  |
| Name EN | `book_name_en` | C, T, S |  |
| Name JP | `book_name_jp` | C, T, S | region 日本 |
| Franchise | `franchise_id` | C, T, S, M |  |
| Region | `region` | C, T, S, M |  |
| Type | `type` | C, T, S, M |  |
| Main / Spinoff | `is_main` | C, T, S, M |  |
| Serialization Status | `serialization_status` | C, T, S, M |  |
| Release Date JP | `release_date_jp` | C, T, S, M |  |
| Release Date TW | `release_date_tw` | C, T |  |
| End Date | `end_date` | C |  |
| Ch Total | `ch_total` | C | where the type has it |
| Arc Total | `arc_total` | C | where the type has it |
| Total Volumes JP / KR | `vol_total_original` | C, S, M | where the type has it |
| Vol Total TW | `vol_total_tw` | C | where the type has it |
| Author | `author` | C, T, S |  |
| Illustrator | `illustrator` | C, T, S |  |
| Publisher TW | `publisher_tw` | C, T, S |  |
| Genre Main | `genre_main` | C, T, S |  |
| Genre Sub | `genre_sub` | C, T, S |  |
| Serialization Platform | `serialization_platform` | C, T |  |
| Cast | `cast` | C, T |  |
| Units | `units` | C, T |  |
| Cover Image | `cover_image_file` | C, T, S |  |
| Main Sources | `main_sources` | C, T, S |  |
| Reference Sources | `reference_sources` | C, T |  |
| MAL Link | `mal_link` | C, T, S, M | type 輕小說 |
| Open Library Link | `openlibrary_link` | C, T | type not 輕小說 or 網路小說 |

#### Comic

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `comic_name_cn` | C, T, S, M |  |
| Name EN | `comic_name_en` | C, T, S |  |
| Franchise | `franchise_id` | C, T, S, M |  |
| Comic Type | `comic_type` | C, T, S, M |  |
| Volume Label | `volume_label` | C, T |  |
| Serialization Status | `serialization_status` | C, T, S, M |  |
| Read Order | `read_order` | C, T |  |
| Release Date | `release_date` | C, T, S, M |  |
| End Date | `end_date` | C |  |
| Total Issues | `issue_total` | C, S, M |  |
| Writer | `writer` | C, T, S, M |  |
| Artist | `artist` | C, T, S |  |
| Publisher | `publisher` | C, T, S |  |
| Imprint | `imprint` | C, T |  |
| Continuity | `continuity` | C, T |  |
| Era | `era` | C, T |  |
| Genre Main | `genre_main` | C, T |  |
| Genre Sub | `genre_sub` | C, T |  |
| Cover Image | `cover_image_file` | C, T, S |  |
| Main Sources | `main_sources` | C, T, S |  |
| Reference Sources | `reference_sources` | C, T |  |
| Comic Vine Link | `comicvine_link` | C, T, S, M |  |

#### Game

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `game_name_cn` | C, S, M |  |
| Name EN | `game_name_en` | C, S |  |
| Franchise | `franchise_id` | C, S, M |  |
| Main / Remake | `is_main` | C, S, M |  |
| Game Type | `game_type` | C, S, M |  |
| Base Game | `base_game_id` | C, S, M | for DLC, expansion, bundle |
| Release Status | `release_status` | C, S, M |  |
| Metacritic | `metacritic_score` | C, S |  |
| Metacritic User | `metacritic_user_score` | C, S |  |
| HLTB Main | `hltb_main` | C |  |
| HLTB Main + Extra | `hltb_main_extra` | C |  |
| HLTB Completionist | `hltb_completionist` | C |  |
| MSRP US | `price_original_us` | C |  |
| MSRP JP | `price_original_jp` | C |  |
| MSRP TW | `price_original_tw` | C |  |
| Release Date | `release_date` | C, S, M |  |
| Achievements Total | `achievements_total` | C |  |
| Developer | `studio` | C, S |  |
| Publisher | `publisher` | C |  |
| Director | `director` | C |  |
| Composer | `composer` | C |  |
| Platform | `game_platform` | C, S |  |
| Mode | `game_mode` | C, S |  |
| Combat Mode | `combat_mode` | C, S |  |
| Genre | `game_genre` | C, S |  |
| Theme | `game_theme` | C, S |  |
| Cover Image | `cover_image_file` | C, S |  |
| Reference Sources | `reference_sources` | C |  |
| IGDB ID | `igdb_id` | C, S, M |  |
| IGDB Link | `igdb_link` | C, S, M |  |
| Steam Link | `steam_link` | C |  |

#### H-Comic

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `h_comic_name_cn` | C, S, M |  |
| Name EN | `h_comic_name_en` | C |  |
| Name JP | `h_comic_name_jp` | C, S | JP |
| Name KR | `h_comic_name_kr` | C, S | KR |
| Franchise | `franchise_id` | C, S, M |  |
| Region | `region` | C, S, M |  |
| Serialization Status | `serialization_status` | C, S, M |  |
| Originality | `originality` | C, S | JP |
| Animation Status | `animation_status` | C | JP |
| Release Date | `release_date` | C, S |  |
| End Date | `end_date` | C |  |
| Page Total | `page_total` | C, S | JP |
| Chapter Total | `ch_total` | C, S | KR |
| Club | `club` | C |  |
| 繪師 | `illustrator` | C |  |
| Author | `author` | C | KR |
| Genre Plot | `h_genre_plot` | C, S |  |
| Genre Appearance | `h_genre_appearance` | C, S |  |
| Genre Relation | `h_genre_relation` | C, S |  |
| Official Source | `original_source` | C, S, M | KR |
| Content Labels | `content_labels` | C, S, M |  |
| Cast | `cast` | C |  |
| Cover Image | `cover_image_file` | C, S |  |
| Main Sources | `main_sources` | C, S |  |
| Reference Sources | `reference_sources` | C |  |

#### H-Game

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `h_game_name_cn` | C, S, M |  |
| Name EN | `h_game_name_en` | C, S |  |
| Name JP | `h_game_name_jp` | C, S |  |
| Franchise | `franchise_id` | C, S, M |  |
| Main / Remake | `is_main` | C, S, M |  |
| Game Type | `game_type` | C, S, M |  |
| Base Game | `base_game_id` | C, S, M | for DLC, expansion, bundle |
| Release Status | `release_status` | C, S, M |  |
| Play Style | `playstyle` | C |  |
| Series Number | `series_number` | C, S |  |
| Language | `language_availability` | C, S |  |
| Platform | `platform` | C, S |  |
| HLTB Main | `hltb_main` | C |  |
| HLTB Main + Extra | `hltb_main_extra` | C |  |
| HLTB Completionist | `hltb_completionist` | C |  |
| Art Style | `art_style` | C, S |  |
| H 演出 Art Style | `h_art_style` | C, S |  |
| H 演出形式 | `h_presentation` | C, S |  |
| Dialogue Audio | `dialogue_audio` | C |  |
| Sound Effect | `sound_effect` | C |  |
| MSRP US | `price_original_us` | C |  |
| MSRP JP | `price_original_jp` | C |  |
| MSRP TW | `price_original_tw` | C |  |
| Release Date | `release_date` | C, S |  |
| Achievements Total | `achievements_total` | C |  |
| Developer | `studio` | C, S |  |
| Genre | `h_game_genre` | C, S |  |
| Theme | `h_game_theme` | C, S |  |
| Genre Plot | `h_genre_plot` | C, S |  |
| Genre Appearance | `h_genre_appearance` | C, S |  |
| Genre Relation | `h_genre_relation` | C, S |  |
| Content Labels | `content_labels` | C, S, M |  |
| Cover Image | `cover_image_file` | C, S |  |
| Reference Sources | `reference_sources` | C |  |
| Steam Link | `steam_link` | C |  |
| DLsite Link JP | `dlsite_link_jp` | C, S, M |  |
| DLsite Link TW | `dlsite_link_tw` | C |  |

#### Hentai

| Field | Key | Needed for | Only when |
| --- | --- | --- | --- |
| Name CN | `hentai_name_cn` | C, S, M |  |
| Name EN | `hentai_name_en` | C, S |  |
| Name JP | `hentai_name_jp` | C, S |  |
| Franchise | `franchise_id` | C, S, M |  |
| Airing Status | `airing_status` | C, S, M |  |
| Source Material | `source_material` | C, S |  |
| Originality | `originality` | C, S |  |
| Series Number | `series_number` | C, S, M |  |
| Release Date | `release_date` | C, S, M |  |
| Total Episodes | `ep_total` | C, S, M |  |
| Studio | `studio` | C, S |  |
| Director | `director` | C, S |  |
| Author | `author` | C |  |
| Genre Plot | `h_genre_plot` | C, S |  |
| Genre Appearance | `h_genre_appearance` | C, S |  |
| Genre Relation | `h_genre_relation` | C, S |  |
| Content Labels | `content_labels` | C, S, M |  |
| Cast | `cast` | C |  |
| Cover Image | `cover_image_file` | C, S |  |
| Main Sources | `main_sources` | C, S |  |
| Reference Sources | `reference_sources` | C |  |
| MAL Link | `mal_link` | C, S, M |  |

---

## 6. Seasonal buckets (`seasonal.py`)

**Key format is `"SSS YYYY"`** — season abbreviation first, then year, one
space: `"SPR 2025"`, `"WIN 2024"`. `system_configs.current_season` is stored in
the same form, and `POST /api/system/config/current_season` refuses anything
else - a season code (`WIN`, `SPR`, `SUM`, `FAL`) and a 4-digit year - with a
422 (`CurrentSeasonUpdate`).

**A seasonal row is per user.** The primary key is
`(user_id, seasonal)`, the rating is that user's, and so are the four counters.

`create_missing_seasonal` scans anime for distinct `(release_season, season
year)` pairs - the season year is [`anime_season_year`](#an-animes-season-year)
of `release_date_jp`, the Japanese airing's, never the Taiwanese one - where
both are non-null and inserts a `Seasonal`
row for **every user** and every key that does not already exist - the seasons
are a catalogue fact, the row is a per-user one, so it is the cross product
that has to exist. A user with nothing in that season gets a row of zeroes.
Commits only if it added something.

`sync_seasonal_counts` zeroes every seasonal's four counters and recounts from
**that row's user's `user_media_list` rows** - statuses live there and on no
entry table - joined through `media` to anime that have a season, a
date, **whatever its airing type** (OVA, OAD and Other count as TV does):

| Counter           | Statuses                                              |
| ----------------- | ----------------------------------------------------- |
| `entry_completed` | `Completed`, `Completed (解說)`                        |
| `entry_planned`   | `Plan to Watch`, `Watch When Airs`, `Watch When Released` |
| `entry_watching`  | `Active Watching`, `Passive Watching`, `Paused`        |
| `entry_dropped`   | `Temp Dropped`, `Dropped`                              |

`Might Watch` and `Won't Watch` are counted nowhere, and neither is an entry
the user has no list row for at all. A `(user_id, key)` pair with no `Seasonal`
row is skipped (run `create_missing_seasonal` first — `run_sync_anime` does).

**A person's counts follow their list.** `recount_user_seasonal(db, user_id)`
creates the rows that person is missing for the seasons the catalogue holds
(`catalogue_seasons`), then recounts every one of their rows from their own
list. It runs inside the write, before its commit, whenever one of their anime
list rows changes:

- `PUT /api/me/list/{media_id}` on an anime, every time;
- an anime entry's `POST`, `PUT` and `PATCH` (`_factory._write_list`), when
  the acting user's list row is new or its status changed;
- an anime's `POST /complete`, when it changed the status.

**An anime save does not recount on its own.** A save that changes an anime's
season, JP date or airing type while leaving the person's status as it was
leaves the counts as they were; Calculate's Sync (`sync_seasonal_counts`)
brings them in line.

**Rating a season creates its row.** `PATCH /api/seasonal/{seasonal}` on a
season the caller has no row for creates the row when the value is a
`"<CODE> <YEAR>"` some anime holds - the season year is
[`anime_season_year`](#an-animes-season-year), so a `WIN` anime dated December
makes next year's winter ratable (`season_some_anime_holds`). Any other value
is a 404 and creates nothing.

**Rows no anime holds are a check, not a step.** A seasonal row whose season
no anime holds any longer, with all four counts zero and no rating, is listed
by the Control Center's **Seasonal Rows No Anime Holds**
(`find_orphan_seasonal_rows`) and removed only when ticked there
(`remove_orphan_seasonal_rows`, which re-checks each row). Calculate All never
removes a seasonal row.

---

## 7. Size groups (`size_group.py`, `plan_next.py`, `plan_next_kinds.py`)

A size bucket says how big a commitment a franchise or series is, per media
type. It is stored as two JSONB maps on `franchise` and `series`:

- `size_group_derived` — rewritten by every save of a bucketed type and by its Sync (`derive_size_groups`), never read for overrides.
- `size_group_manual` — written by the admin, never touched by a derivation.

`effective_bucket(derived, manual, media_type)`: the manual key wins when
present and truthy, else the derived key, else `None`.

### Thresholds (`SIZE_THRESHOLDS` / `SIZE_MEASURE`)

| Type      | Measure                              | Bands (upper bound → key)                          |
| --------- | ------------------------------------ | -------------------------------------------------- |
| `anime`   | sum of `ep_total` over the group's TV anime and ONA anime of 6+ episodes (`anime_counts_toward_size`: movies, OVAs, OADs, specials, shorter ONAs, no airing type and a row with `ep_special` are not counted) | ≤12 → `12ep`; below 30 → `24ep`; 30 and up → `30ep_plus` (a fraction banded by value: 12.5 and 29.5 are `24ep`) |
| `tv-show` | entry count                          | 1 → `1season`; 2 → `2season`; else `3season_plus`  |
| `cartoon` | entry count                          | same as tv-show                                     |
| `movie`   | entry count                          | 1 → `standalone`; 2–3 → `2_3movies`; else `4movies_plus` |
| `comic`   | sum of `issue_total`                 | ≤3 → `1_3`; ≤10 → `4_10`; else `11_plus`           |

`bucket_for` returns `None` for a missing or zero measure — "nothing measured"
is not "small". Anime movie, manga and book have no bucket vocabulary.

### Derivation (`derive_size_groups`)

For every franchise and every series, build the map `{media_type: bucket}` for
the five bucketed types from the entries whose `franchise_id` / `series_id`
points at the group (a null `ep_total` counts as 0 in the sum; anime sums
only its counted media entries, and a group whose sum is 0 has no anime
key). Comic is
**series-only** — it is skipped at franchise tier. The map is written to
`size_group_derived` only if it differs; the function returns how many groups
changed. It takes the franchises and series to rewrite (`franchise_ids`,
`series_ids`; none = every group): a save of an Anime, Movie, TV Show,
Cartoon or Comic media entry passes its own and the ones it left (section
15), and each of those five types' Syncs the groups that hold the type.

A media entry's group is never stored and never set by hand; the Plan page
works it out when it draws the row (`entryBucket`,
`frontend/src/utils/planNext.js`). A comic run buckets on its own
`issue_total`. An anime media entry is sized by its own `ep_total`, never by
its series or franchise: a TV anime, or an ONA of 6+ episodes, takes the band
its own total falls in (the same test as `anime_counts_toward_size`); a Movie
is filed under **Movie**; an OVA, OAD, Special, an ONA under 6 episodes, one
with no airing type and one numbered as a special episode under **Other**. A
TV anime whose total is unknown is filed under **12 EP**. Every other type's media entry inherits its series'
effective bucket, then its franchise's.

The anime tab's headings are 12 EP, 24 EP, 30+ EP, Movie and Other, in that
order. An anime series or franchise row with no size group is filed under
**Other** too (`groupRowBucket`). Neither Movie nor Other is a size bucket, so
neither is stored, derived or overridable. Hentai has no airing type and is
not grouped.

---

## 8. Per-type post-processing (`post_processing.py`)

Every media type has one, `POST_PROCESSORS[media_type](entry, db, editors)`
(`post_process_entry` for one media entry). It runs on every save (section
15), on **every** media entry of the type after a Fill's fetch loop and after
a bulk Replace's - also when nothing was fetched - at the end of every
single-entry Replace, and over every media entry in Calculate All
(`run_post_processing`). It fetches nothing and commits nothing.

| Type        | Parts, in order |
| ----------- | --------------- |
| Anime       | count cleanup (episode total, previous episodes, and the special-episode number in its shortest form) → `apply_check_baha` → if no season, has a date, and `airing_type == "TV"`, `apply_calculate_seasonal_from_month` → if no `season_part`: extract from the names, then Season-1 rule → personal parts |
| Anime Movie | `apply_check_baha` → ONA dates made equal (`align_ona_dates`: an ONA with no TW date takes JP's, one whose two differ takes TW's into JP; a Cinema release keeps both) → personal parts |
| Movie       | personal parts |
| TV Show     | count cleanup → if no `season_part`: extract from the names, then Season-1 rule → personal parts |
| Cartoon     | count cleanup → if no `season_part`: extract from the names, then Season-1 rule (TV cartoons only) → personal parts |
| Manga, Book, Comic, H-Comic, Hentai | count cleanup → personal parts |
| Game, H-Game | count cleanup → SteamDB link from the Steam app id (`derive_steamdb_source`) → personal parts |

- **Count cleanup** (`count_cleanup.clean_counts`): each stored total of the
  type (`COUNT_COLUMNS`: episode, volume, chapter, arc, issue, page and
  achievement totals, an anime's previous episodes, an h-comic's chapters
  behind) is made a whole number, never below zero; a value that is not a
  number is cleared.
- **Personal parts**, last on every type: the status default, then
  Completion agreement ([section 4](#completion-agreement)).

### Single-entry Replace (`apply_single_replace_<type>`)

What one entry goes through on the single-entry Replace route (the Autofill
button, which Add and Modify's Save & Replace call after a save) and in bulk
Replace:

| Type        | Steps                                                                                                                                              |
| ----------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Anime       | extract MAL id → `autofill_anime_from_mal` (ratings forced) → `autofill_from_anilist` (as `ANIME`) → anime post-processing → **if not bulk**, `derive_ep_previous_all_anime` (bulk callers do it once after the loop) |
| Anime Movie | extract MAL id → `autofill_anime_movie_from_mal` (ratings forced; `release_type` written only when not bulk) → `autofill_from_anilist` (as `ANIME`) → anime-movie post-processing |
| Movie       | extract IMDb id → `autofill_movie_from_imdb` → movie post-processing                                                                                 |
| TV Show     | extract IMDb id → autofill → tv-show post-processing                                                                                                 |
| Cartoon     | extract IMDb id → autofill → cartoon post-processing                                                                                                 |
| Manga       | extract MAL id → `autofill_manga_from_mal` (ratings forced) → `autofill_from_anilist` (as `MANGA`) → manga post-processing |
| Book        | extract MAL and Open Library ids → with a `mal_link`, `autofill_book_from_mal` (ratings forced) → `autofill_from_anilist` (as `MANGA`); with no `mal_link` and an `openlibrary_id`, `autofill_book_from_openlibrary` (fill-only) → book post-processing. Bulk Replace selects books linked to either source |
| Comic       | single-entry only (no bulk Replace): `autofill_comic_from_comicvine` (fill-only) → comic post-processing; when the hourly Comic Vine budget is spent nothing is sent and the route answers a warning |
| Game        | extract IGDB and Steam ids → `autofill_igdb_id_from_link` → `autofill_game_from_igdb` (fill-only) → `derive_steamdb_source` → `autofill_game_from_steam` (skipped with a warning on a single Replace when the storefront window is spent) → `autofill_hltb_source` → the Steam capsule, then header image, while the cover is empty → game post-processing |
| H-Comic     | extract MAL id → `autofill_h_comic_from_mal` (fill-only; no AniList) → h-comic post-processing |
| Hentai      | extract MAL and AniDB ids → `autofill_hentai_from_mal` (airing status, release date, episode count, cover, and the Official site / Twitter reference rows; all fill-only; no AniList) → hentai post-processing |
| H-Game      | Game's steps with `autofill_h_game_from_dlsite` first and IGDB's cover held back; cover order DLsite, Steam capsule, IGDB, Steam header image → h-game post-processing |

After it the route runs the type's Sync ([data-actions.md](data-actions.md), section 5.2).

The `bulk` parameter decides `derive_ep_previous_all_anime` on anime, the
`release_type` write on anime movie, `always_fetch` (TMDB and OMDb asked every
time rather than only while a column is empty) on movie, TV show and cartoon,
and the Steam storefront check on game and H-Game. Manga, book, H-Comic and
hentai accept it for signature parity and ignore it. Fill-only vs overwrite semantics of the autofill functions
are in `external-sources/README.md`.

---

## 9. Duplicate detection (`duplicates.py`, `app/utils/clustering.py`)

Every finder is the same rule with different parameters: rows that agree
**exactly** on a grouping key and are pairwise related by a looser test are
duplicates, **transitively** (A~B and B~C put A, B, C in one cluster).
`cluster(items, match, key)` is a union-find: items are bucketed by `key`, only
pairs within a bucket are compared with `match`, and clusters of two or more
are returned in first-member order. A blank franchise or series is a value
like any other in a key: two records with no franchise are compared with each
other, never with one that has a franchise. Every cluster row carries the
record's `system_id`.

The default `match` is "share at least one name": `a.get_all_names() &
b.get_all_names()` is non-empty (case-insensitive, every name column, each
fragment of an `*_alt` list a name of its own - section 10).

| Report key        | Rows considered                        | Exact key                                                                   | Match                                                                                                   |
| ----------------- | -------------------------------------- | --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| `franchise`       | all franchises but one whose every type is hidden | none                                                              | shared name **and** a type in common (each comma-separated token of `franchise_type` is a type), or either franchise untyped: an untyped franchise is compared by name against every franchise, so it can join typed franchises of different types into one cluster |
| `series`          | all series                             | `franchise_id`                                                              | shared name                                                                                             |
| `collection`      | all collections                        | none                                                                        | shared name                                                                                             |
| `character`       | characters cast in at least one media entry | none                                                                   | shared name **and** a franchise in common: each character's franchises are those of the media entries it is cast in (`character_casting` → `media.franchise_id`) |
| `anime`           | all anime                              | `(franchise_id, series_id, airing_type, season_part lower-stripped, is_main, original_or_remake, ep_special)` | shared name                                                                                             |
| `anime_movie`     | all                                    | `(franchise_id, release_type)` - an anime movie has no series               | shared name                                                                                             |
| `movie`           | all                                    | `(franchise_id, series_id, is_main, movie_type)`                            | shared name                                                                                             |
| `tv_show`         | all                                    | `(franchise_id, series_id, season_part lower-stripped, is_main, airing_type, region)` | shared name                                                                                   |
| `cartoon`         | all                                    | `(franchise_id, series_id, season_part lower-stripped, is_main, airing_type)` | shared name                                                                                           |
| `manga`           | all                                    | `(franchise_id, series_id, is_main, region)`                                | shared name                                                                                             |
| `book`            | all                                    | `(franchise_id, series_id, is_main, region, type, version)`                 | shared name                                                                                             |
| `comic`           | all                                    | `(franchise_id, series_id)`                                                 | shared name **or** same non-null `comicvine_id` (two unfilled rows sharing NULL is not a match)         |
| `game`            | all                                    | `(franchise_id, series_id, game_type, is_main)` - a DLC shares its base game's name stem, and a remake or remaster its original's name | shared name |
| `h_comic`         | all                                    | `(franchise_id, series_id, region, series_number)` | shared name |
| `h_game`          | all                                    | `(franchise_id, series_id, game_type, is_main, series_number)` | shared name |
| `hentai`          | all                                    | `(franchise_id, series_id, series_number)` - the numbered entries of a series share its name | shared name |
| `system_options`  | all options                            | `(category lower, value lower)`                                             | always — `uq_system_option_value_normalised` already refuses `Netflix` beside ` netflix`, so a group here differs only in whitespace `btrim` keeps (a tab, a full-width space) |
| `entities`        | persons, studios, publishers (scanned separately) | none                                                                        | any overlap between the two rows' `get_all_names()` sets, normalised (section 10). The fields are the model's `_name_fields`: all four of `name_en` / `name_cn` / `name_jp` / `name_alt`, for a person as for a studio, with `name_alt` split into its fragments |

The Control Center's **Media Entries and Series Without a Franchise** check (section 12,
"Every entry belongs to a franchise") is a separate list, which Find
Duplicates neither runs nor replaces. Results are returned as
`find_all_duplicates(db, viewer)` from `GET
/api/data-control/check/duplicates`. A gated type the caller's access mode
cannot see is left out whole: its report key is absent, a franchise type
stamped only for it counts for nothing - a franchise whose every type is
hidden is left out, one holding a visible type too is compared on that type
alone - and the character check does not read the casts in it.

### The duplicate warning on Add and Modify (`find_name_matches`)

A looser check than the key above, for the Add and Modify pages of all twelve
media types: every name of the form (each name column, each piece of an
`*_alt` list) against every name of the other media entries of its type,
equal after `loose_name_key` (section 10: width, case, spaces and punctuation
ignored). Nothing else is compared, and nothing is refused - the page asks
"Proceed Anyway" or "Cancel". On Modify the media entry itself is left out.
Only the media entries the caller may see are compared
(`apply_entry_visibility`), so a gated type answers nothing to a session that
cannot see it. Route: `POST /api/<type>/name-matches` ([api.md](api.md)).

A collection's, franchise's or series' Add and Modify ask the same of the
other groups of its tier (`find_group_name_matches`, `POST
/api/<tier>/name-matches`), only those the caller may see; a series match
names its franchise. The same route is the match check before a save
creates a group it names by typing: there a franchise match counts only when
it is of the new franchise's family, and a series match only under the
franchise the series goes under, and the page offers **Use existing** or
**Create new** ([frontend/admin-pages.md](frontend/admin-pages.md)).

A studio's, publisher's or person's Add is not asked: it is refused. A first
name a record of that kind already answers to (`normalize_name`, section 10)
is a 422 naming that record, nothing written, and the page links to it
through `POST /api/<kind>/name-matches`. A name typed into a media entry's
credit field is found or created instead (`resolve_*`), and a character is
never refused for its name.

---

## 9a. Single-entry groups (`alone_groups.py`)

The Control Center's **Single-Entry Groups** run lists groups holding exactly
one member, by `GET /api/data-control/check/alone-groups`:

- **a franchise** holding exactly one media entry (`media.franchise_id`), and
  only when that media entry is a Movie or an Anime Movie
  (`FRANCHISE_LONE_TYPES`) - a franchise that is one film is the case worth a
  look;
- **a series** holding exactly one media entry (`media.series_id`), of any of
  the twelve types;
- **a collection** holding exactly one franchise (`franchise.collection_id`).

Media entries are counted on the `media` supertable, so all twelve types
count; an anime movie has no series, so it counts for its franchise only. An
empty group is not alone.

A group is listed unless its recorded reviewed member - a franchise's or
series' `alone_reviewed_media_id`, a collection's
`alone_reviewed_franchise_id` - equals the id of its one member. Marking a
group reviewed (`POST
/api/data-control/check/alone-groups/{kind}/{system_id}/reviewed`, `kind`
`franchise`, `series` or `collection`) records the member it holds **now**,
so:

- a reviewed group stays off the list while that member is its only one;
- a second member takes it off the list (it is no longer alone);
- if the reviewed member leaves and another becomes the only one, the group
  is listed again, with nothing reset by hand;
- marking a group that does not hold exactly one member is refused (409,
  "This franchise no longer holds exactly one media entry.", or "... one
  franchise." for a collection).

The list leaves out a group the caller cannot see (a label the mode hides),
a franchise or series whose lone media entry is of a gated type the caller
cannot see, and a collection whose lone franchise the caller cannot see.

---

## 9b. Merging a duplicate media entry or group (`record_merge.py`)

Two media entries of one type, two collections, two franchises or two series
are merged on the admin Delete page: the record picked first is merged away
(the loser), the one picked as the target survives. The rules are the
entities' (character, person, studio, publisher - `merge_fill.py`), with no
name-clash refusal: media entry and group names may repeat.

**Who may merge what.** `manage.catalog`, and both records visible to the
caller (404 otherwise, as for a missing one). Never a record into itself
(400). A media entry only into one of the same type; a franchise only into
one of the same family (restricted = H-Comic, Hentai, H-Game; mainstream =
every other type, and an untyped franchise), and only when the two type lists
together hold nothing but franchise types, and only when no series of the
loser shares a name with a series of the survivor (any name, each Alt piece,
ignoring case - the rule that keeps series names unique within a franchise);
the refusal names each clashing pair, "Series 'X' (loser) and 'X' (survivor)
share a name; merge those series first." A series only into one of the same
franchise. A refusal (422) changes nothing.

**The survivor's own fields.** Every field the survivor leaves blank is
filled from the loser's, names included; a filled field is never
overwritten. A media entry's franchise and series are blanks like any other,
and the loser's series is taken only when it sits in the survivor's
franchise. A series' name is not filled when another series of its franchise
already holds it; an Alt list is filled with the pieces nobody else holds.
A media entry's cover comes with its focus when the survivor has
none, a downloaded one renamed onto the survivor's own key.

**What moves from a media entry.**

| Rows | When the survivor already has one |
| --- | --- |
| Credits, tags, sources, labels, source values | Same credit (role and record), tag, source or label: the survivor's kept |
| Cast rows | Same character and identity: one row, the survivor's, its blanks filled and the loser's seiyuu added |
| Relations, both sides | Same relation: the survivor's kept; one between the two records is dropped |
| Library images (not the cover) | Same slot (role and position): the survivor's kept, the loser's attachment removed |
| Quotes, memes, game copies, order steps | All move; an order may name one media entry at several steps |
| Needs Work mark, book units, game choice graph | Moves whole only when the survivor has none; otherwise the loser's is dropped |
| List rows, plan-next rows, highlight orders, order skips | Per account: only the loser's → moves; both → the survivor's row kept whole |
| Notes (remarks, resources, personal notes) | All move, after the survivor's own in each section |

A franchise's or series' cover entry and reviewed-alone entry, a franchise's
per-type cover choice and a DLC's base game that named the loser name the
survivor.

**What moves from a group.**

| Rows | When the survivor already has one |
| --- | --- |
| Children: a collection's franchises, a franchise's series and media entries, a series' media entries | All move |
| Labels | Same label: the survivor's kept |
| Related franchises or series, both sides | Same record: the survivor's kept, its remark wins; one between the two records is dropped |
| Memes, orders | All move; a moved order loses the default or most-recommended flag the survivor's orders already hold |
| Needs Work mark | Moves only when the survivor has none |
| Ratings and expectations, plan-next rows, order follows | Per account: only the loser's → moves; both → the survivor's row kept whole |
| Notes | All move, after the survivor's own in each section |

A collection whose cover franchise was the loser franchise names the
survivor. A franchise's types are the one field combined rather than filled:
the survivor's list in its order, then each of the loser's it lacks
(`Anime, Manga` + `Book, Anime` → `Anime, Manga, Book`); both are of one
family, so the list never mixes them.

**The loser** is recorded in Data History (`deleted_record`, under its own
type) and deleted in the same transaction. A media entry loser's images are
released as a deleted media entry's are (`image_release.py`): its remaining
attachments, its remaining book units' covers and its downloaded cover file
go, each image or file kept while anything else uses it - the survivor
included, so a library picture the survivor took stays. A download the
survivor took is renamed onto the survivor's key, not deleted.

The Confirm Merge row says what is lost: where an account rated or listed
both, and where both hold a one-per-record set (a Needs Work mark, a book's
units, a game's choice graph), the survivor's is kept and the loser's
dropped.

## 10. Name normalisation (`app/utils/name_normalize.py`)

`normalize_name(raw)` produces a comparison key **only** — the original
spelling is what gets stored:

1. Unicode NFKC (full-width Latin/digits → half-width),
2. remove **all** whitespace (interior included),
3. `casefold()`.

So `"Ｋｙｏｔｏ Animation "` and `"kyotoanimation"` collide. Used by person /
studio / option resolution when a credit is written, and by the entity
duplicate check.

`loose_name_key(raw)` folds further: NFKC, `casefold()`, and only letters and
digits kept, so `"Breaking-Bad!"` and `"breaking bad"` collide. A name of
punctuation alone folds to `""` and matches nothing. Used only by the Add and
Modify duplicate warning (section 9), which asks and never refuses.

`split_names(raw)` splits a comma-joined name column, drops empty fragments,
and de-duplicates on the normalised key, keeping the **first** spelling seen.

**Every `*_alt` name column is a comma-separated list of names**, on every
entity and every entry type: `name_alt = "S1, Studio One"` holds two names,
`S1` and `Studio One`, and the whole value is not a name at all. Every other
name column (`*_en`, `*_cn`, `*_jp`, `*_roman`) holds **one** name, commas
included. `names_of(row, fields)` is the one place this rule lives: an alt
field (`is_alt_field` - a column ending in `_alt`, or the bare `alt` key of a
names dict) contributes each fragment through `split_names`; any other field
contributes its stripped value. Every name match reads names through it:

| Match | Where | Compared as |
| --- | --- | --- |
| person / studio / publisher credit resolution (`_find_by_name`, `resolve_*`, `find_*`, and the name step of the MAL credit match below) | `app/services/domain/credits.py` | `normalize_name` |
| `POST /api/person`, `/api/studio`, `/api/publisher` refusing a known name, and their `POST /name-matches` - the lookup name is the body's first name, so a body carrying only `name_alt` is looked up by its first fragment | `app/routers/_entity_save.py` | `normalize_name` |
| the entity duplicate check (`find_duplicate_entities`) | `app/services/domain/checking.py` | `normalize_name` |
| every entry, franchise, series, collection and character duplicate finder (`get_all_names`, section 9) | `app/models/base.py` | stripped, lowercased |
| the Add and Modify duplicate warning (`find_name_matches`, section 9) | `app/services/domain/duplicates.py` | `loose_name_key` |
| franchise, series and collection lookup on save and on Pull (`find_by_names`, section 12) | `app/services/domain/hierarchy.py` | stripped, lowercased, exact |

A MAL cast row is compared with a held character the same way
(`_character_keys`, `app/services/domain/mal_cast.py`, splitting `name_alt`
with `split_names`). Free-text search is not a name match and does not split:
a substring search over an alt column already finds any one of its fragments.

### MAL credits

A studio or an author named by a MyAnimeList record (`map_tenrai_credits`,
[external-sources/README.md](external-sources/tenrai.md#mapping-for-titles-and-credits--map_tenrai_titles-map_tenrai_credits))
is matched to a row in this order (`find_studio_for_mal`,
`find_person_for_mal` in `app/services/domain/credits.py`):

1. **MAL id** — the one row whose `mal_id` is MAL's. It wins over a
   different row that merely holds MAL's name.
2. **Name**, through `_find_by_name` like every other credit, so a fragment of
   a `name_alt` list matches. A person is tried in western order first
   (`"Eiichiro Oda"`) and then as MAL writes it (`"Oda, Eiichiro"`).
3. Otherwise no match.

A name that matches several rows is ambiguous: the Add page's prefill then
offers MAL's name and the save reports the ambiguity as it does for a typed
name.

The four MAL autofills (anime and anime movie `studio`; manga and book
`author` and `illustrator`, from MAL's Story / Art roles) credit MAL's list
**only into a role the entry has no credits for** (`fill_mal_credits`), and
**never create a studio or a person** (`match_mal_item`):

- **Found by MAL id** — credited; MAL's spelling (a person's in western order)
  is added to its `name_alt` when it is none of its names.
- **Found by one name match** — credited, and given MAL's `mal_id` and
  `mal_link` (the linking rule below).
- **Nothing found, or several rows by name** (or two rows holding the MAL
  id) — nothing is created and that one credit is not written; the rest of
  the list still is. The name is held for **MAL names not matched**
  (`mal_unmatched_name`, `app/services/domain/mal_unmatched.py`), with the
  candidates when several matched. A held name keeps its media entry picked by
  Fill while the role stays empty.

A credited person is given the role on the media type, as `resolve_person`
does. A role that already has credits keeps them exactly; a credited row whose
name matches a MAL studio or author is only given MAL's id. Either way, a fetch
that finds a held studio or person drops its held row.

### MAL names not matched

The held names are reviewed from the Control Center
(`GET /api/data-control/check/mal-names-not-matched`), grouped **None found**
and **Several found**, each with MAL's name, id and link, the media entry and
the role; a gated type's rows are left out for a mode that cannot see it. Each
is settled one of two ways:

- **Link to existing** — the chosen studio or person gets MAL's `mal_id` and
  `mal_link`, MAL's spelling in its `name_alt` when it is none of its names,
  and (a person) the role on the media type. Refused (409) when it carries a
  different MAL id, or another row holds this one.
- **Create** — a new studio under MAL's name in `name_en`, or a person under
  the western-order name in the column `name_slot_for` picks (a CJK book
  author in `name_cn`, unless the book is a `輕小說`, which puts it in
  `name_jp`; see
  [credits-and-tags.md](systems/credits-and-tags.md#name-matching-apputilsname_normalizepy)),
  carrying MAL's `mal_id` and `mal_link`. Refused (409) when a row already
  holds the MAL id.

Either way the studio or person is added to the media entry's role unless it
is already credited there, beside whatever the role holds - credits already
there are never removed - and the held row goes. Nothing in the review is logged. The table is
local to the machine: not a sheet tab, so Backup and Pull never carry it, and
the next Fill holds again whatever is still unmatched.

Linking is fill-only: a row's `mal_id` is set only when it has none and no
other row already holds that id, and its `mal_link` only when it is blank. A
different `mal_id` is never overwritten. The autofills run only with a session,
so the pure-mapping callers credit nothing.

---

## 10a. Entity display names (`models/staff.py`, `models/character.py`, `lib/naming.js`)

Every media model resolves its display name through a fallback chain that is
**hard-coded per type**. The four Tier 3 entities do not: which name they show
is DATA, and `studio`, `person`, `publisher` and `character` are shaped
identically so that one rule covers all four.

`display_name_field` holds `en` / `cn` / `jp` / `alt` and names the winning
column. `display_name` returns that column's value when it is set and
non-blank; otherwise it falls back through **EN → CN → JP → Alt**, returning
`""` only if all four are empty, which the table's `ck_*_has_a_name` CHECK
prevents. So `display_name_field` is a preference, not a guarantee: pointing it
at an empty column silently falls back rather than blanking the row.

**A seiyuu's default is CN-first.** A `person` holding the `seiyuu` role in
any scope - whatever else they hold - falls back through **CN → JP → EN →
Alt** instead (`Person.is_seiyuu`), since a voice actor is known here by the
Chinese name, then the Japanese one. Only the unset or empty-choice fallback
changes: a chosen `display_name_field` still wins, and nothing is stored, so a
person gaining or losing the role reads the other order at once. The person
form's Default option says which applies ("Default (Chinese)" for a seiyuu),
and `displayPersonName` in `lib/naming.js` mirrors the rule for a draft. The
queries that load many people for display (`credits`, `casting`,
`casting_entries`, `casting_sync`, `membership`, the person list) preload
`roles` with `selectinload`, since `display_name` reads them.

**Characters and identities default to CN.** For `character` and
`character_identity` only, a NULL `display_name_field` (the forms' "Default")
does not stay NULL while `name_cn` is non-blank: it becomes `cn`. An explicit
`en` / `jp` / `alt` is never changed, and a row with no CN name keeps the
default. `prefer_cn_display_name` (`app/services/domain/character_display_names.py`)
applies it on every character and identity `POST` and `PUT` - the Add and
Modify forms - after the MAL fill; `PATCH` (the detail page's inline edits)
does not. Calculate All's `run_sync_character_display_names` applies it to
every row, which covers a Pull, a MAL import or a cast-editor create. So
"Default" cannot stick on a character that has a CN name; pick EN to show the
English one.

The rule exists twice, because the pickers and the entity pages resolve names
in the browser without a round trip: one `displayEntityName()` in
`frontend/src/lib/naming.js`, exported as `displayStudioName()` and
`displayPersonName()`, and `STUDIO_NAME_FIELDS` beside it, mirror it exactly.
**Change both or neither.** Every entity response also carries the
server-resolved `display_name`, which is what list and detail pages actually
render; the helper is for rows that arrive without one - a name still being
typed in a form has no `display_name` yet.

Two consequences worth knowing:

- `GET /api/studio/`, `/api/person/` and `/api/publisher/` sort on the
  resolved `display_name`, case-insensitively **in Python**, so the list order
  changes when an admin changes a display choice.
- The duplicate check and credit resolution do NOT use `display_name`. They
  compare **every** name a row has (`names_of()`, section 10), so two
  studios cannot hide a collision behind different display choices. For
  `person` and `publisher` an ambiguous name **raises** rather than picking a
  winner, since `resolve_person` is find-or-create and a wrong match would
  silently attach one person's credits to another. The Comic Vine and Open
  Library autofills credit through `fill_credits_by_name` instead, which skips
  an ambiguous name with a warning and credits the rest; a person it finds who
  held the role in no scope is given it and named in a warning.

---

## 10b. Entry and group names (`display_name.py`, `name_order.py`, `routers/_factory.py`)

### Every entry needs at least one name

Every entry, of every one of the twelve types, has at least one name. A name
is a string that is not blank once trimmed, in any one of the type's name
columns - the model's `_name_fields`, which differ per type:

| Types | Name columns |
| --- | --- |
| movie, TV show, cartoon, comic | EN, CN, Alt (`tv_name_*` for a TV show) |
| anime, anime movie, manga, book, game, hentai, h-game | EN, CN, Romaji, JP, Alt |
| h-comic | EN, CN, Alt, JP, KR |

Which column holds the name does not matter: an anime known only by its Alt
name, or a KR h-comic known only by its KR name, is named. The database has
no CHECK for it - every name column stays nullable - so the rule is enforced
at every way in:

- **The write routes.** `POST`, `PUT` and `PATCH` on every media type refuse
  a write whose *result* has no name with **422** and the detail
  `"<A/An> <Label> entry needs at least one name."` (`nameless_message`: "A
  Movie entry ...", "An Anime Movie entry ...", "An H-Comic entry ...") - the
  same shape the character, person, studio and publisher routes answer
  with. It is one check for all twelve types, `_check_names` in
  `app/routers/_factory.py`, which every type's router is built from. It
  judges the values the write would leave (`names_after_write` in
  `app/services/domain/display_name.py`): the body's value where the body
  carries a column, the stored one where it does not, nothing on a create.
  So a `PATCH` that does not touch the names of a named entry passes, one
  that clears one name while filling another passes, and one that blanks the
  only name is refused. It runs first, before the franchise family check and
  before anything is applied, so a refused write changes nothing - no column,
  and no franchise resolved or created for an entry that is not stored.
- **The Add and Modify pages.** Both refuse a form whose name fields are all
  blank, before anything is sent, with the server's words
  (`entryHasName` / `entryNameRefusal`, `frontend/src/lib/naming.js`): any
  one of the type's name columns counts, as on the server.
- **Pull.** An entry-tab row that would leave its entry with no name is
  skipped and reported, never stored - judged like the routes, on the row's
  cells and, for a name column the sheet does not carry, the stored entry's
  value (`_row_is_nameless` in
  `app/services/pipelines/pull.py`; see
  [google-sheets.md](external-sources/google-sheets.md)).
- **Every other write.** `sync_media_row` (`app/models/media_sync.py`), the
  flush hook that keeps `media.display_name` in step with the entry, raises a
  `ValueError` for an entry with no name, so a nameless entry fails the flush
  instead of being stored. This is the backstop for the paths that build an
  entry through the ORM directly - a pipeline, a script, a test - and it is
  what makes the routes' and Pull's own checks matter: they refuse with a
  message before the flush would fail with an error.
- **The forms.** Modify checks this same rule before sending
  (`entryHasName` in `frontend/src/lib/naming.js`, over the type's
  `NAMING_CONFIGS` columns) with the server's wording. The Add page keeps
  each tab's own, stricter required name (CN or EN on most types; EN, CN or
  Romaji on anime and anime movie; EN, CN or Alt on movie and TV show), so
  some names the server accepts cannot be added from the form. A 422 that
  comes back anyway is shown as the server sent it. See
  [frontend/admin-pages.md](frontend/admin-pages.md#every-entry-needs-a-name).

A database that already holds a nameless entry is refused by the migration
`n1a2meless3` before it upgrades: its pre-check lists every nameless entry by
type and public id, and each must be named (or deleted) first.

Because no entry is nameless, nothing supplies a placeholder name for one.
`media.display_name` is always the entry's own first name in its display
order (`compute_display_name`; see [Which name is shown, and which sorted
by](#which-name-is-shown-and-which-sorted-by)), and the SPA's
`getDisplayName` answers `""` for an entry type with no name - only an empty
form draft can produce it.

### Every collection, franchise and series needs at least one name

The same rule holds for the three groups. Each has five name columns - EN,
CN, Romaji, JP, Alt (`collection_name_*`, `franchise_name_*`,
`series_name_*`) - and at least one of them holds a name that is not blank
once trimmed. The database has no CHECK; the rule is enforced at every way
in:

- **The write routes.** `POST`, `PUT` and `PATCH` on `/api/collection`,
  `/api/franchise` and `/api/series` refuse a write whose *result* has no
  name with **422** `"A collection needs at least one name."` (`"A franchise
  ..."`, `"A series ..."`; `group_nameless_message`). Judged like the media
  entry check (`has_a_name_after_write`, over `names_after_write`): the
  body's value where it carries a column, the stored one where it does not,
  so a partial update may not clear the last name. It runs before anything
  is applied.
- **Pull.** A Collection, Franchise or Series row that would leave its group
  with no name is skipped and reported, exactly as an entry-tab row is
  (`_row_is_nameless`).
- **Groups made implicitly.** A franchise created from a media entry's names
  is created only when the media entry carries one of EN, CN, Romaji, JP or
  Alt; a series created from a typed name takes the media entry's names, or
  the typed name when those are not to hand (`hierarchy.py`).
- **Every other write.** A flush listener (`app/models/group_names.py`)
  raises a `ValueError` for a collection, franchise or series with no name,
  so a nameless group fails the flush whatever path built it - a merge, a
  pipeline, a script.

A database that already holds a nameless group is refused by the migration
`g1n2amesord3` before it upgrades: its pre-check lists every nameless group
by tier and public id, and each must be named (or deleted) first. Only an
empty form draft can reach the SPA's "Unknown Title" (franchise, collection)
and "Unknown Series" placeholders.

### Which name is shown, and which sorted by

A media entry, collection, franchise and series carry several names, and
show and sort by one each: the first filled name in a fixed order, the
type's missing names skipped. The two orders are defined once, in
`app/utils/name_order.py`, and copied to the browser in
`frontend/src/config/nameOrder.js` (`tests/unit/test_name_order.py` keeps the
two in step):

| Order | Languages | Used for |
| --- | --- | --- |
| Display order | CN, EN, Romaji, Alt, JP, KR | a detail page's title, the stored search name `media.display_name`, the collection, franchise and series pages, a series on a card or in a picker, the library's franchise column, every other place that names a media entry or a group |
| Sort order | EN, Romaji, CN, Alt, JP, KR | every title sort - each library's Title sort and tie-break, a series or franchise sort, the group lists the API returns, the Control Center's Single-Entry Groups, Music To Track and media entries and series without a franchise, an order's candidates and its release order's same-date tie-break, the Plan page's rewatch rows, the Future Releases and seasonal tie-breaks |

- **A Comic displays in the sort order**: EN first, since Western comics are
  known by their English titles. Its stored search name is EN first too.
- Movie, TV show, cartoon and comic have no Romaji or JP name; h-comic has no
  Romaji, and only h-comic has a KR name. A name the type lacks is skipped.
- A name is shown trimmed. An Alt name is a comma-separated list and is
  shown whole.
- Latin names lead the sort order, and titles collate as English
  (`compareTitles`), so a list sorts the same whatever the browser's
  language.
- Server side, `NameFallbackMixin.display_name` and `.sort_name`
  (`app/models/base.py`) read the model's `_name_fields` in these orders, the
  response schemas' `display_name` does the same over their own fields, and
  `sort_name_expression` is the SQL `ORDER BY` of `GET /api/collection/`,
  `/api/franchise/` and `/api/series/`. A list built from `media` rows,
  which carry only the display name, reads each type's detail rows for the
  sort names (`media_sort_names`); `title_sort_key` compares them ignoring
  case. In the browser, `getDisplayName` and
  `getSortName` (`frontend/src/lib/naming.js`) are the only readers.
- Placeholders: a nameless series reads "Unknown Series" on cards and in
  pickers; the library's franchise column reads "Unknown"; an order with no
  name reads "Untitled Order" and an order section "Untitled Section".

The migration `g1n2amesord3` recomputes every stored search name in the
display order; its downgrade recomputes them CN first, then each type's
declared column order.

---

## 10c. A season's IMDb rating (`app/utils/omdb_utils.py`)

A TV show or cartoon entry on the TV path - airing type `TV`, or a Special
TMDB's Find calls a show - is one season, and IMDb rates only the whole show
and each episode - it publishes no season rating. So the entry holds two:

- **`imdb_series_rating`** - the whole show's, as IMDb gives it. Every season
  of a show carries the same one. It belongs to the IMDb title the entry's
  `imdb_id` names, which is why it lives on the entry rather than on a
  franchise or series: those are this catalogue's own grouping, and an IMDb
  show lines up with a series in one place and a franchise in another.
- **`imdb_rating`** - the season's own (`season_rating`): the plain mean of
  its episodes' ratings, to one decimal. Unrated episodes (`N/A`) are left
  out. It is unweighted because OMDb's season listing carries no vote counts,
  and fetching them costs a request per episode.

A season with no rated episode has no rating, except in a show with one
season, where the season and the show are the same thing and it takes the
show's. It never otherwise borrows the show's rating: that is what would make
every season read alike. Fill writes each only where it is empty; Replace
overwrites both whenever OMDb returns a value, and the bulk Replace asks OMDb
for every linked entry within the daily quota, so a season still airing
follows its episodes. An `N/A` - no rated episode, or no show rating - never
blanks a value already stored. When OMDb has no listing for the season, the
show's answer still stands and the season is unrated by the rule above.

Episode ratings come from the viewers who rate single episodes, who tend to be
the show's fans, so a season's rating usually sits above the show's. Compare
seasons with seasons.

## 11. Remark as a note

`remark` is not a column on the owner tables, nor on the five entity tables
(studio, publisher, person, character, character_identity): an entry's, a
group's or an entity's remarks are the `note` rows with `section = "remark"`
for that owner.

**A remark is the catalogue's, and there may be any number of them.** 備註
is a catalogue-scope list section (`text_links`, like every other list): each
row is one remark with the links it rests on, written under `manage.catalog`
through the notes API and read by everyone who can see the owner, a
logged-out visitor included. A viewer's own notes on an owner go in 個人筆記
`personal_notes`, which is personal.

An entry's, a group's and an entity's own routes neither take nor return a
`remark`: a `remark` key in their create, update or patch body is ignored,
like any other key that is not a field. Three things write an entity's
remarks besides the notes page: **Sync from cast** adds the cast row's
remark to its original's list (never twice), Calculate's cast sync gives an
original with an empty list its best cast row's remark as the first row, and
a merge moves the loser's rows onto the survivor after the survivor's own -
see [systems/credits-and-tags.md](systems/credits-and-tags.md#remarks-on-an-entity).
A cast row's, a voice's, a company relation's, a person affiliation's and a
membership's `remark` are columns of those link rows, unrelated.

## 12. Hierarchy resolution (`hierarchy.py`)

One rule for every media type, not one per type. Input is
whatever a form or a sheet row carries in its `franchise_id` / `series_id`
cells.

**Franchise** (`resolve_franchise(db, franchise_id, names, media_type)`).
A media entry's Add and Modify name the franchise by id and refuse a save
that would leave none (422, "Franchise is required."), so only step 1 serves
them; steps 2 to 4 serve Pull, and a `PATCH` whose body names
`franchise_id` (a string that is not an id is read as a name; a blank one
is refused with the same 422):

1. A UUID (anything non-string and truthy) passes through.
2. A non-empty string names the franchise: looked up across all five
   franchise name columns, **among the franchises of the entry's own family**
   (below). The match is exact and case-insensitive (`find_by_names`) - a
   name is never a pattern, so `%` and `_` in it are literal - and
   `franchise_name_alt` matches when the name is any one of its
   comma-separated fragments (section 10). A name matching two or more
   franchises - typed, or found by the entry's own names (step 3) - is
   refused on a write route (422, "The name 'X' matches N franchises; pick
   one from the list."), so the form picks one by id; a Pull leaves the link
   empty and reports it in `empty_links`
   ([google-sheets.md](external-sources/google-sheets.md)).
3. A blank cell falls back to the entry's own titles (`en, cn, roman, jp,
   alt`, stripped, the entry's own alt list split into its names), looked up
   the same way.
4. Nothing found and at least one name available → a franchise is **created**
   with those names and a type from `FRANCHISE_TYPE_FOR`. Nothing found and no
   names → `None`.

| Media type                       | Auto-created `franchise_type` |
| -------------------------------- | ----------------------------- |
| anime                            | `Anime`                       |
| anime-movie                      | `Anime Movie`                 |
| movie                            | `Movie`                       |
| tv-show                          | `TV`                          |
| cartoon                          | `Cartoon`                     |
| manga                            | `Manga`                       |
| book                             | `Book`                        |
| comic                            | `Comic`                       |
| game                             | `Game`                        |
| h-comic                          | `H-Comic` (labelled `h-comic`) |
| h-game                           | `H-Game` (labelled `h-game`)  |
| hentai                           | `Hentai` (labelled `hentai`)  |

**Families** (`FRANCHISE_FAMILY_FOR_TYPE`, `app/utils/constants.py`). `H-Comic`,
`Hentai` and `H-Game` are the `restricted` family; every other franchise type,
and an untyped franchise, is `mainstream`. An entry's family is the family of
the type it would stamp. The lookup in steps 2 and 3 matches only franchises
whose type list names a type of that family and none of another family's
(`_segregation`), so a gated entry never attaches to a mainstream franchise
and a mainstream entry never lands under one whose gated label would hide it.
Within the restricted family the three types match one another: an h-comic
and its hentai adaptation resolve to the same franchise, and an h-game whose
name matches an existing `H-Comic` or `Hentai` franchise attaches to it
rather than creating an `H-Game` one - so one doujin franchise collects
fan-made h-comics, hentai and h-games. A series names its franchise by id
(below), so no lookup runs for it. Three rules close the other ways in:

- a franchise whose type list spans two families is refused (422) by the
  franchise endpoints (`check_franchise_type_family`);
- a franchise retyped into another family than an entry it holds is refused
  (422) the same way (`check_franchise_entries_family`);
- an entry of any type written with a `franchise_id` of another family is
  refused (422) by the router factory, on create, update and the tracker
  PATCH body (`check_entry_franchise_family`).

A franchise gets the content label of each gated type its type list names - a
`"H-Comic, Hentai, H-Game"` franchise carries `h-comic`, `hentai` and
`h-game` - on auto-create here, and on every franchise write
(`app/services/domain/gated_labels.py`).

Anime and manga franchises have a type each, matching the media types: an
anime stamps `Anime`, an anime movie `Anime Movie`, a manga `Manga`, and a
franchise holding both carries both (`"Anime, Manga"`). Every type in the table
is one the `FRANCHISE_TYPES` dropdown offers. Together `Anime` and `Manga` are
the **AniManga** group (`ANIMANGA_FRANCHISE_TYPES`,
`frontend/src/config/fieldOptions.js`), which is not a franchise
type: the aggregate views - the statistics page's AniManga franchise rating
card and the favourite AniManga franchises grid - count a franchise of either
type as one of theirs.

Which franchises an entry is offered in follows the same split (the Add and
Modify pickers, each type's `<Type>LineageFields` in `pages/add-tabs/`): an
anime sits in an `Anime` franchise or an untyped one; an anime movie in an
`Anime Movie` franchise or an untyped one; a manga in a `Manga` franchise or
an untyped one; a book in a `Book`, `Anime` or `Manga` franchise or an
untyped one; a movie, TV show, cartoon, comic or game in a franchise of its
own type (`Movie`, `TV`, `Cartoon`, `Comic`, `Game`) or an untyped one; an
h-comic, hentai or h-game in a franchise of the restricted family. A type
list matches when any one of its tokens does, so an `"Anime, Manga"`
franchise is offered to anime, manga and books alike. The Series picker is
narrowed the same way: with the franchise blank it offers only the series
under a franchise the type is offered, and picking one fills the franchise
with that series' parent; once a franchise is picked, only that franchise's
series; while a new franchise is typed, no existing series, since a new
franchise has none. A save that would create a franchise for an entry naming
an existing series is refused ("That series belongs to another franchise").
The franchise and series an entry already has are shown
on Modify even when the rule no longer offers them. This is the pickers'
rule, not the server's: a write naming another mainstream franchise by id is
accepted, and only the family rule above is enforced. The franchise hub lists anime on an `Anime`
franchise, anime movies on an `Anime` or `Anime Movie` one, manga on a `Manga`
one, and books on a `Book`, `Anime` or `Manga` one.

**A franchise's type is one or more of the twelve** (`FranchiseType`,
`app/utils/constants.py`): `Anime`, `Anime Movie`, `Movie`, `TV`,
`Cartoon`, `Manga`, `Book`, `Comic`, `Game`, `H-Comic`, `Hentai` and
`H-Game` - the types of the table above, one per media type. Every franchise create, `PUT` and `PATCH` is judged on the type
list it leaves (`check_franchise_types`, `hierarchy.py`, called from
`app/routers/franchise.py`): a token outside the twelve is refused (422),
and so is a franchise left with no type at all ("A franchise needs at least
one type.") or with types of two families. The Series tab's new-franchise
dialog starts with no type ticked and will not confirm until one is. A Pull
is the one way an untyped franchise comes in: a Franchise row with a blank
type cell restores untyped, and a row naming any type outside the twelve -
other than the retired `ACG`, below - is skipped and reported in
`unresolved_refs`. The Control Center's **Franchises Without a Type** check
lists every untyped franchise (below).

`ACG` is not a franchise type. An older sheet backup's Franchise tab may
still carry it, and Pull splits it (`split_acg_franchise_types`,
`app/services/domain/hierarchy.py`) by what each franchise holds: `Anime` for
a franchise with any anime or anime movie, `Manga` for one with any manga,
`Anime, Manga` for both, and `Anime` for neither. Token-wise inside the comma
list: the replacement takes the `ACG` token's place, other tokens keep their
order and the separators their spacing, and a type the value already names is
not listed twice - `"Game, ACG"` holding a manga becomes `"Game, Manga"`,
`"ACG, Manga"` holding both becomes `"Anime, Manga"`. A `type_covers` choice filed under `ACG` moves to the
type of the entry it names. A `Novel` token from a sheet older than the Book
type is read as `Book` the same way, token-wise and never listed twice, and a
`type_covers` choice under `Novel` moves to `Book` (`legacy_names.py`, see
[google-sheets.md](external-sources/google-sheets.md)); that one needs no entries to decide. The
`ACG` split decides by the entries, so Pull All runs
it once, after every tab; pulling the Franchise tab alone runs it against the
entries already in the database.

**Series** (`resolve_series(db, series_id, franchise_id)`): a media
entry's series sits within the media entry's franchise.

- A UUID names the series. It must exist and belong to that franchise:
  otherwise "Series not found." or "That series belongs to another
  franchise."
- A non-empty string names a series **within the franchise**, matched the
  same way across `series_name_en/cn/alt`, each fragment of
  `series_name_alt` a name of its own. One match is used; two or more are
  refused ("matches N series in the franchise"); none creates a series under
  the franchise, named the way a new franchise is: every name field - EN,
  CN, Roman, JP, Alt - from the media entry's own names, as its type has
  them (on a Pull row that carries none of them, the text alone as EN). It
  is refused when one of those names clashes with a sibling's (below). The
  typed text is not stored unless it is one of the media entry's names, so a
  later save or Pull typing the same text finds the new series only then;
  otherwise it matches nothing again and creates another series, named from
  that media entry - or, for the same media entry, is refused as a clash.
- A name with no franchise to look in is refused.

On the write routes a refusal is a 422 (`HierarchyError`, raised to the
router factory's `_resolve_parents`). On a Pull the series is left empty
and the reason reported in `empty_links`.

`resolve_<type>_parent_hierarchy(db, franchise_id, series_id, names)`
resolves the franchise and then the series within it;
`resolve_anime_movie_parent_hierarchy` is franchise-only (the table has no
`series_id`).

### Every series belongs to a franchise, under a name of its own

A series names its franchise by id, and no franchise is ever found or
created from a series' own names. The series routes - create, `PUT` and
`PATCH` - judge the series the write leaves (`_check_series_write`,
`app/routers/series.py`) before applying anything, and refuse it (422) when:

- it has no franchise ("A series needs a franchise.");
- its franchise is given by anything but an id ("A series names its
  franchise by the franchise's id."), or names none that exists;
- it shares a name with another series of the same franchise
  (`series_name_clash`, `hierarchy.py`): any of its EN, CN, Roman and JP
  names and the fragments of its Alt, compared ignoring case, against every
  name of every other series of that franchise ("Another series in this
  franchise is already named 'X'."). The same name in two franchises is
  allowed.

A series left without a franchise - by a franchise deleted with Cascade
Delete unticked, or by a Pull - is fixed by a save that names one. A Pull
restores a Series row whose franchise cell is blank, unknown or names two or
more franchises, without a franchise, creating none, and reports it in
`empty_links`; a Series row sharing a name with a sibling is skipped and
reported in `unresolved_refs`.

Revision `c1a2tstruct3` refuses to upgrade a database holding a franchise
typed outside the twelve, or two series of one franchise sharing a name,
and lists each by public id, so a database reaches these rules already
keeping them.

### Every entry belongs to a franchise

Every media entry belongs to a franchise. On the way in: a media entry's Add
(`POST`) and Modify (`PUT`) refuse a save that names no franchise, judged on
the result - the body's `franchise_id` where it carries one, the stored one
where it does not - with a 422 "Franchise is required." and nothing written
(`_check_franchise`, `app/routers/_factory.py`); the page refuses it first
with the same words, a franchise typed rather than picked being created, or
matched, before the save. Pull resolves one for every entry-tab row through
the resolver above, and since every media entry has a name (section 10b)
step 4 always has a name to create a franchise with when none is found. A
`PATCH` resolves the links only when its body names one, and leaves them as
they are otherwise.

An entry ends up without a franchise by deleting its franchise with
**Cascade Delete unticked** on the Delete page, or by being hidden from the
editor who ran Cascade Delete. The franchise route deletes only the
franchise row (`DELETE /api/franchise/{id}`) unless `cascade=true`, which
deletes the media entries and series the editor can see first, in the same
commit. Unticked, the entries are kept and `media.franchise_id`'s
`ON DELETE SET NULL` clears their link; an entry keeps its series, and the
series is left without a franchise the same way. That delete behaviour is
deliberate and stays: an admin who wants the entries kept gets exactly that.

What makes such a media entry or series findable again:

- the Delete page's franchise dialog, with Cascade Delete unticked, says how
  many media entries and series the delete will leave without a franchise
  and where they will show;
- the Control Center's **Media Entries and Series Without a Franchise**
  check (`GET /api/data-control/check/without-franchise`,
  `find_without_franchise` in `app/services/domain/structure_checks.py`)
  lists every media entry of every type, by type and then name, and every
  series, by name, whose `franchise_id` is NULL, each linked to its Modify
  page. Read-only, it writes no log row. A gated type's media entries are
  left out for a session whose access mode cannot see the type, and a
  series carrying a label the mode hides is left out the same way, so the
  list never names a record the session cannot see anywhere else. It is a
  check of its own, separate from Find Duplicates (section 9), which
  compares these media entries with each other but does not list them.

Saving such a media entry on Modify gives it a franchise again: the form
refuses a blank one ("Franchise is required."), so a franchise is picked, or
typed and created through the new-franchise dialog.

### Franchises without a type, and empty franchises and series

Two more Control Center checks list what the catalogue's structure leaves
loose. Each is read-only, writes no log row, links every row to its Modify
page, and leaves out a franchise or series carrying a label the session's
access mode hides (`apply_franchise_visibility` /
`apply_series_visibility`):

- **Franchises Without a Type** (`GET
  /api/data-control/check/franchises-without-type`,
  `find_franchises_without_type`): every franchise whose `franchise_type` is
  NULL or nothing but spaces and commas, by name. Only a Pull leaves one;
  saving it on Modify needs a type.
- **Empty Franchises and Series** (`GET /api/data-control/check/empty-groups`,
  `find_empty_groups`): every franchise and every series no media entry
  points at, by name. A media entry leaving a franchise or series leaves it
  in place, and nothing deletes one automatically - nor does this check.

---

## 13. Media relations (`media_relation.py`, `app/utils/relation_kinds.py`)

Relations are rows in `media_relation` — `from (type, id) —kind→ to (type, id)`
— read as "`from` is the {label} of `to`".

**Deleting an entry deletes its relations**, both the rows it is the `from` of
and the rows it is the `to` of. Each end is a foreign key onto
`media(system_id, media_type)` ON DELETE CASCADE, so this holds for every path
that deletes an entry, and no relation is ever left pointing at an entry that
is gone. A Pull that meets a sheet row naming an entry this database does not
hold skips and reports that row rather than failing the tab.

### Stored kinds

| Key             | Label (on `from`) | Inverse label (on `to`) | Family      | Symmetric | Transitive |
| --------------- | ----------------- | ----------------------- | ----------- | --------- | ---------- |
| `sequel`        | Sequel            | Prequel                 | timeline    |           |            |
| `alternative`   | Alternative       | Alternative             | equivalence | yes       | yes        |
| `corresponding` | Corresponding     | Corresponding           | equivalence | yes       | yes        |
| `renew`         | Renew             | Original                | equivalence |           |            |
| `directors_cut` | Director's Cut    | Original                | equivalence |           |            |
| `extended`      | Extended          | Original                | equivalence |           |            |
| `remake`        | Remake            | Original                | equivalence |           |            |
| `remaster`      | Remaster          | Original                | equivalence |           |            |
| `side_story`    | Side Story        | Parent Story            | branch      |           |            |
| `spin_off`      | Spin-off          | Main Story              | branch      |           |            |
| `setting`       | Setting           | Main Story              | branch      |           |            |
| `dlc`           | DLC               | Base Game               | branch      |           |            |
| `related`       | Related           | Related                 | branch      | yes       |            |
| `adaptation`    | Adaptation        | Source                  | derivation  |           |            |

### Normalisation on write (`normalize_relation`)

1. **`prequel` is input-only** (`INPUT_ONLY_KINDS = {"prequel": "sequel"}`).
   "B's prequel is A" is stored as `A —sequel→ B`: the kind becomes `sequel`
   and the endpoints swap.
2. **Symmetric kinds sort their endpoints** by `(type, str(id))` so
   `A-alt-B` and `B-alt-A` are one row and `uq_media_relation_pair` can see
   the duplicate.
3. Every other kind is stored exactly as given — which movie is the
   Director's Cut is the point.

`find_duplicate` is checked before insert so the API answers 409 rather than a
500 from the unique constraint.

### What a write refuses

- **One relation per pair.** Create refuses a pair already joined by a stored
  row, of any kind and either way round (409, "These two media entries are
  already related (…)"); the kind of the row there is changed instead. Only
  stored rows count: a pair a chain of Alternatives only implies takes one.
  PATCH never changes the pair, so it is not refused by this rule. Pairs
  stored with several rows before the rule, or by a Pull, are kept and stay
  editable; the check Relations Breaking the Pair Rules lists them. Nothing
  in the table enforces it - `uq_media_relation_pair` stays per kind.
- **DLC only between games.** A `dlc` row needs a Game or an H-Game at both
  ends, mixed or not (`kind_allowed_between`, `app/utils/relation_kinds.py`);
  anything else is 422, on create and on a PATCH to `dlc`. Every other kind
  takes any types at either end. DLC rows already stored off games are kept
  and listed by the same check.

### Reading an entry's relations (`relations_for_entry`)

Rows are read from both endpoints. The `label` describes the **far** entry, so
it inverts when the viewed entry is the row's `from` side: if `A —sequel→ B`,
A's page shows B labelled "Prequel", B's page shows A labelled "Sequel".

**Transitive peers.** For the transitive kinds, the page also shows entries
reachable through a chain, marked `derived: true`, `system_id: null`, with
`via` naming the neighbour the chain arrived through. Rules:

- Chains cross kinds, and **a chain is only as strong as its weakest link**:
  `A —alternative— B —corresponding— C` makes A and C *corresponding*, never
  *alternative*.
- `TRANSITIVE_KEYS` is ordered strongest first (`alternative`, then
  `corresponding`). The walk widens the allowed edge set one kind at a time and
  keeps whatever each pass finds first, so an entry first reached on pass *k*
  has kind *k* as its bottleneck. Breadth-first within a pass, so `via` is the
  shortest such chain.
- A stored row always wins over a derived duplicate for the same
  `(kind, endpoint)`.
- Derived rows are appended after stored rows; the canvas (`graph_for_scope`)
  draws stored rows only.

**Visibility.** For every viewer, the admin included, any edge whose far end or `via`
intermediate the viewer may not see is **removed**, not blanked.

### The sequel seed (`seed_sequel_relations`)

Relations are curated by hand, except for one seed Calculate All runs: the
sequel chains of a franchise typed Anime, TV or Cartoon that has no relations
yet.

- **Franchises**: `franchise_type` holds the token `Anime`, `TV` or `Cartoon`
  (a `Manga` franchise is not seeded).
- **Gate**: a franchise is skipped whole if any `media_relation` row names any
  of its media entries (any media type, via `media.franchise_id`) at either
  end. A seeded franchise therefore never seeds again, and a later season is
  linked by hand.
- **Media entries**: anime with `airing_type` `TV` or `ONA` and `ep_special`
  `NULL` - the `ep_previous` eligibility (section 3) - and TV Shows and
  Cartoons with `airing_type` `TV`; each with `season_part` set and not blank.
  A Cartoon with no airing type does not take part.
- **Groups**: by franchise, media type and `series_id`, media entries of a
  type with no series forming their own group; never chained across groups
  or across types. Fewer than two media entries writes nothing.
- **Order**: `season_part_sort_key`, the `ep_previous` sort key. A group with
  two equal keys is **skipped and counted**, not guessed at.
- **Rows**: per adjacent pair, `later —sequel→ earlier`, no remark, through
  `normalize_relation` / `find_duplicate`.

---

### A derived h-comic animation status

The one place a relation feeds a column's served value: a JP h-comic with
`adaptation` relations **from** hentai entries (`hentai -adaptation-> h-comic`)
serves `animation_status` `Animated` if any of those hentai has
`airing_status` `Airing` or `Finished Airing`, otherwise `Announced`, with
`animation_status_source = "derived"`. With none it serves the stored
hand-set value (`"manual"`), as does an h-comic with no region or a region
off the list (older data, Pull): only JP derives it. The reverse direction
and other kinds do not count. Derived at read time, one query per page
(`derived_animation_statuses`), and never written: the column keeps the
hand-set value, so removing the relation restores it. While derived, a write
of the derived or stored value changes nothing and any other value is 422
(`write_animation_status`).

---

## 14. Plan flags (`plan_next.py`, `plan_next_kinds.py`)

A `plan_next` row is one thing one user has queued (`kind = "next"`) or marked
to revisit (`kind = "rewatch"`): a media entry, a series or a franchise. The
row's existence is the flag; un-planning deletes it.

**The owner is three foreign keys, exactly one set** (`ck_plan_next_one_owner`):

| Column | Points at | On delete |
| --- | --- | --- |
| `media_id` | `media(system_id, media_type)` with `media_type`, through `fk_plan_next_media_type` - so an entry filed under `anime` cannot point at a manga | `CASCADE` |
| `franchise_id` | `franchise.system_id` | `CASCADE` |
| `series_id` | `series.system_id` | `CASCADE` |

`user_id` is a foreign key to `users.id`, also `CASCADE`. So a delete path needs
no cleanup call: the plan rows go with the media entry, franchise, series or
user ([systems/plan-next.md](systems/plan-next.md)). `scope` (`entry`,
`series`, `franchise`) and `target_id` are read-only properties derived from
whichever owner column is set; they are the API's wire format. `media_type` is
stored on every row, tier rows included, as the Plan page's tab: one franchise
can be queued under `anime` and again under `tv-show`. One row per user, owner,
media type and kind.

The entry schemas carry the entry-scope rows as **virtual** boolean fields
(`PLAN_FLAG_FIELDS`):

| Types | `next` field | `rewatch` field |
| --- | --- | --- |
| anime, anime-movie, movie, tv-show, cartoon, hentai | `watch_next` | `to_rewatch` |
| manga, book, comic, h-comic | `read_next` | `to_reread` |
| game, h-game | `play_next` | `to_replay` |

Anime and cartoon are rewatched by media entry or franchise, never by
series. `ALLOWED_SCOPES[kind][media_type]` is the full matrix of which
scopes each type may use per kind (`GET /api/plan-next/kinds` exposes it;
`frontend/src/config/planNextGroups.js` is a hand-kept copy). A game's or an
H-Game's `next` row may also carry a `platform_group` (`PC`, `Console`,
`Handheld Console`, `Switch`); any other row with one is refused.

- `pop_plan_flag` splits the flags out of a write payload; only flags actually
  present are acted on, so a PATCH that omits a flag leaves the row alone and
  one that sends `false` deletes it (`set_entry_flag`, for the acting user).
- `attach_plan_flag` puts the acting user's values back on the ORM instance
  before serialisation.
- `validate_plan_target` rejects a plan whose scope is not allowed for the
  type and kind, or whose target does not exist or is hidden from the viewer
  (one message for both).

---

## 15. Save derivations (`save_derivations.py`)

Every save of a media entry - `POST`, `PUT` and `PATCH` through the router
factory, the Seasonal page's bulk edits included - calls
`run_save_derivations(db, media_type, entry, previous_parents, status_sent)`
after the row, its parents and its list row are written and before the
commit. It derives from the rows and fetches nothing - the sources are the
single-entry Replace's, which the Add and Modify pages call after the save.
In order:

1. **Ids read from links** (`link_ids.read_ids_from_links`) - every id the
   type reads from a link (section 2): MAL, AniList, IMDb, Comic Vine, IGDB,
   Steam, Open Library, AniDB, DLsite, as the type has them.
2. **The type's post-processing** (section 8), ending in the status default
   and Completion agreement; a status the save sent wins over that row's
   count (`status_sent`).
3. **Built-in orders** (`built_in_orders.sync_built_in_orders_for_entry`) of
   the media entry's franchise, series and collection, and of the franchise
   and series it left on this save ([systems/orders.md](systems/orders.md)).
4. **Size groups** (section 7) of its franchise and series, and of those it
   left - Anime, Movie, TV Show, Cartoon and Comic only.
5. **Anime only**: the empty `ep_previous` of its franchise and series group
   (`derive_ep_previous_anime`, section 3), then the missing seasonal rows
   (`create_missing_seasonal`, section 6). Each runs in a savepoint: a
   failure is rolled back to it, logged, and never blocks the save.

Group saves rebuild built-in orders too: a franchise moved to another
collection rebuilds the collection it left, the one it joined, the franchise
and its series; a series moved to another franchise rebuilds itself and both
franchises; a collection whose "no built-in orders" changes rebuilds itself,
its franchises and their series.

---

## 16. Tag scopes (`options_extraction.py`)

**The rule**: a value written as a media entry's tag that is scoped at all
(it has `system_option_scope` rows) gains the entry's media type; an
unscoped value stays unscoped. **Purely additive** (Ruling R27): a scope is
never removed, and an unscoped value is already offered on every media type,
so its first scope row would narrow it to that one type - a TV show naming
Netflix as its original source would take Netflix out of the anime Main
Sources picker.

- **Whenever a tag is written**: `credits.replace_tags`, the one write path
  for tags, ends in `add_tag_scopes(db, media_id, option_ids)`, so a save,
  Fill, Replace, Autofill, Pull and a label's tag (`reconcile_label_tags`) all
  scope as they write.
- **Every type's Sync**: `sync_tag_scopes`, which is `extract_system_options`
  - every `media_tag` row walked by the same rule; tags whose field is not in
  `TAG_FIELDS` or whose option no longer exists are skipped. A run of several
  types' Syncs (Calculate All, Fill All, Replace All) defers it
  (`deferring_tag_scopes`) and runs it once, after the last type's.

---

## 17. Unused rules

Things that exist in the tree but are not wired. Verify with a grep before
relying on any of them - a symbol acquires a caller.

### Defined but never read

| Symbol                                   | Where                                   | Status                                                                                                                                                                        |
| ---------------------------------------- | --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `MONTH_MAP`                              | `app/utils/utils.py`                    | `"JAN" → "01"` map; no reference. Superseded by `release_date._MONTH_ABBREVIATIONS`.                                                                                          |
| `size_group_keys`                        | `plan_next_kinds.py`                    | No caller.                                                                                                                                                                    |
| `AiringStatus`, `ReadStatus` enums       | `constants.py`                          | `ReadStatus` feeds `COMPLETED_READ_STATUSES`; `AiringStatus` is only served by `/api/constants`. Business logic compares string literals.                                     |

---

## 18. Media sources (`app/services/domain/sources.py`, `app/utils/credit_roles.py`)

Where an entry can be watched, read, or looked up is split across a `media_source`
row (see [data-model.md](data-model.md#media_source)) and, for the small set
of links the app itself consumes, a handful of surviving columns. The split
follows one rule, applied to every link in the codebase:

> **A link the system acts on is a column. A link that is only ever displayed
> is a `media_source` row.**

`mal_link`, `imdb_link`, `comicvine_link` and `openlibrary_link` stay columns
because they are acted on: `derivation.py` extracts an id out of each one,
`autofill.py` fetches on that id, `checking.py` and `calculation.py` gate on
whether the link is present, and Comic Vine's conflict logic reads
`comicvine_id` directly. `official_link`, `twitter_link` and `anilist_link`
are `media_source` reference rows instead — nothing in `app/services/`
reads them back, only writes them (`autofill.py`) or displays them
(`SourcesCard`).

On the RBAC side, gating a `media_source` bucket does much heavier lifting on
the reading types than on the watching ones: a viewer without
`sources_restricted` sees a manga's Sources card with reference links and the
`other` bucket only, and **none of its restricted reading sources** (manga,
comic and game have no `main`-bucket access platforms — see
[entry-types.md](entry-types.md)), where the same viewer still sees 動畫瘋 and
Netflix on an anime. That
asymmetry is the intent of the restricted tier, not an oversight.

The entry cards draw every available `main` access row as its icon
(`components/cards/PlatformIcons.jsx`), matching on `bucket`, not on a name.
Regional variants that share an icon are drawn once: an h-comic available on
both `Toptoon TW` and `Toptoon KR` shows one Toptoon icon, linked to the first
of them that carries a url, with both names in its tooltip.
The icon itself is looked up by the vocabulary value's name in
`lib/sourceIcons.js`, so renaming a `Platform` value on the admin Options page
drops its icon until the map is updated — a missing icon, not lost data. The
one name code *branches* on is 動畫瘋's (above), and `getBahaRow` prefers the
row's `option_id` where a caller has it.

### An exclusive source is one of the main sources

On anime and anime movie, an `exclusive_source` tag needs a `main` **access**
row on the same Platform value, marked available (`available` true): the
platform a work is exclusive to is a platform it can be watched on. The tag
and the row draw from one vocabulary, so they are matched by `option_id` - an
Other or Restricted row typed "Netflix" is not the Netflix platform, and a
Netflix row whose availability is false or unknown does not back it.
`exclusive_source_problem` in `sources.py` is the check, and it reads the
state a write leaves behind, wherever either half is written:

- **The entry write** (`POST`, `PUT`, `PATCH`), when its body carries
  `sources` or `exclusive_source` - the registry's `write_check`. The entry
  payload may carry the tag beside the sources, so one save can swap the
  platform and its row together; the Add and Modify forms always send it
  that way, and show the problem under the Exclusive Source field and in a
  toast before they send anything.
- **`PUT /api/credits`**, when its body names `exclusive_source`, against the
  sources already stored.

A broken rule is a **422** naming the platform, and nothing in the request is
written. A write that touches neither half is not checked, so an entry stored
before the rule is not blocked from every other edit; Pull and Fill write tags
and sources directly and are not checked either.

The Sources card leads its access rows with the row the tag names, as
"Netflix (Exclusive)", and drops the tag's own chip; a tag with no matching
row keeps its chip.

---

## 18a. Requests and reports (`app/services/domain/requests.py`)

What a member files and how the inbox treats it. The whole subsystem is in
[systems/requests.md](systems/requests.md); these are the rules the backend
applies on its own.

### Only open requests count against the limit

`users.open_request_limit` caps how many **open** requests an account may hold
at once; NULL is no limit. Filing counts the author's `open` rows, and at or
over the limit answers **409** naming it. A request marked done or declined
frees its slot, so the limit throttles what is waiting, not what was ever
asked.

The super role is never limited: `effective_request_limit` answers none for it
whatever is stored, and `/users` refuses to store one (**422**).

### The limit follows the role

`default_request_limit(role)` is each role's starting limit - 15 for `user`,
none for every other role (`DEFAULT_REQUEST_LIMITS`). An account takes it when
`/users` creates it, and again whenever `/users` changes its role, unless the
same save sets `open_request_limit` explicitly.

### An open request is editable; a handled one is not

The author edits `description` and `remark` only, and only while the request
is `open` - a done or declined one answers **409**. A handler setting it back
to `open` clears who handled it and when, and makes it editable again.
Another account's request answers **404**, exactly as a missing one does.

### A target must exist, and its name is kept

A request may name one target: an entry, a grouping tier or an entity
(`REQUEST_TARGET_TABLES`). It must exist (**422** otherwise), but the filer's
access mode is not consulted. Its name is copied into `target_label` at
filing, so after the target is deleted the request still says what it was
about; the live name is shown while it exists.

---

## 18b. Deleting, and the stored image files (`image_usage.py`, `image_release.py`)

### A file is deleted only once nothing names it

A stored image file is in use while anything names it: a record's image
column (`media.cover_image_file`, `photo_file`, `logo_file`,
`book_unit.cover_image_file`, `quote.image_file`, `meme.image_file`), a cast
photo, or an attachment of the `image` row whose storage key names it, in
either spelling (`<owner_type>/<stem>.jpg`, `covers/<owner_type>/<stem>.jpg`).
Every path that deletes a file - a media entry, person, character, character
identity, studio or publisher delete,
Clean Orphans, Remove Uncast, the cover's Remove, a library delete, Delete
All Orphaned Files - asks `image_usage.file_in_use` first and keeps a file in
use. The records being deleted or cleared do not count as users of their own
files.

### A cover download never overwrites a shared file

A download for an owner writes `<owner_type>/<id>.jpg`, unless another record
uses that file; then it writes `<owner_type>/<id>-<suffix>.jpg` and points
only this owner at it (`image_manager.download_stem`). The suffixed file is
still the owner's own download: `cover_needs_download` re-fetches it when it
is missing, and deleting or clearing the owner deletes it.

### Deleting a media entry

Its cast rows and their voices go by `fk_casting_media`. Its image
attachments, and a book's units', are deleted, and each attached image goes
too - row and file, uploaded or downloaded - unless anything else uses it.
Its downloaded cover file goes unless anything else uses it. The same holds
whichever path deletes it: Delete, or Clean Orphans.

### What Data History records

`deleted_record` gets a row for a group (collection, franchise, series), a
media entry, or an entity (person, character, character identity, studio,
publisher) - deleted by its Delete, as a merge's loser, by Remove Uncast or by
Clean Orphans. A character removed by Remove Uncast is recorded; its
identities, which go with it, are not. Nothing else is recorded: an order, a
note, a meme, a quote, a plan-next row, an option, a resource, a relation or
a canvas Reset, a game choice block or link.

## 18c. Fixed choices (`app/services/domain/fixed_choices.py`)

### A value off its list is refused only where a save changes it

A fixed-choice field takes a value from a list fixed in code - every status,
rating, region, type and flag a form offers as a select, a game copy's
storefront and currencies, a franchise's types, a character's gender and
role, an order step's importance. The lists, and which field of which type
reads which, are [options.md](options.md#fixed-choice-fields-refused-on-change).

- **Add** checks every value it sends.
- **Modify**, the catalogue `PATCH` and the tracker's list save check a value
  only when it differs from the stored one: the record's own column, or for
  a personal value the caller's own list row. A list field (h-game's six)
  or `franchise_type` checks each value it adds and none it keeps.
- A value a save changes to that its list does not offer is **422**, naming
  the field, the value and the list. Nothing is coerced: an off-list order
  importance is refused, not turned into `Normal`.
- `anime.original_or_remake`, `anime_movies.release_type` and
  `h_comic.region` are required: a save may not blank them.

So a value no list offers any more, already stored - restored by a Pull, or
older data - never blocks a save that leaves it as it is, and the Add / Modify
selects show it as an extra option, `<value> (not on its list)`. The Sheets
parsers are lenient on their own terms (each restores or folds an unknown
cell as [external-sources/google-sheets.md](external-sources/google-sheets.md)
says), so stored off-list values are expected; the Control Center check
**Values Not on Their List** (`off_list_values.py`) finds them. A note's `kind` and `status`
follow the same rule on `PATCH`: one the patch leaves as stored is not checked
against its section's list again.

### A book's units fit its type

A book's `type` decides which unit kinds it holds (`BOOK_UNIT_KINDS_BY_TYPE`):
`輕小說` and `小說` volume only, `網路小說` arc only, `短篇集`, `指南/設定集` and
`其他` volume, story and chapter; no type, or one off its list, holds volumes.
Book's save check (`check_book_unit_kinds`, `book_unit_writer.py`, run before
anything is applied) refuses with 422 a unit the save sends with a kind off
`BOOK_UNIT_KINDS` or one the type does not hold. A unit whose kind the save
leaves as it is, under a type the save leaves as it is, is not checked; a type
change checks every unit the book keeps, so a type change that would leave
disallowed units is refused until those units are changed or removed in the
same save.

### A Pull reads an unknown content rating as unrestricted

A `Person`, `Studio` or `Publisher` row whose `content_rating` none of
`normal`, `borderline` and `unrestricted` reads as restores as
`unrestricted` - the narrowest reach, so a record whose rating cannot be read
is shown only where every rating is - and the row is named in the Pull's
details (`normalize_content_rating`, `unknown_content_rating`,
`app/utils/content_rating.py`). A blank cell is `normal`.

## 19. Removed by migrations

| Rule / column                                                    | Migration                                                       | Replaced by                                                                                          |
| ---------------------------------------------------------------- | --------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `prequel_id`, `sequel_id`, `alternative`, `derive_related` columns on every media table, and the prequel/sequel derivation from release order | `media_relation_drop_legacy.py`                                 | `media_relation` rows, hand-curated (section 13), plus a one-time sequel seed for uncurated Anime franchises that orders by season/part rather than release order. The derivation guessed wrong too often — it could not tell a sequel from a side story. |
| Order derivation (`derive_related_anime` assigning the per-entry `watch_order` column)   | (function removed; `derive_ep_previous_all_anime` is what is left) | `order_list` / `order_section` / `order_item`, curated by hand                 |
| `watch_next` / `read_next` boolean columns; `franchise.watch_next_group`  | `b872c435410b_add_plan_next_table.py`                           | `plan_next` rows with `kind="next"`; `watch_next_group` values were copied into `size_group_manual.anime` |
| `to_rewatch` (franchise, series, anime_movies, movies, tv_shows, cartoons) and `to_reread` (manga, novel, comic) columns | `9b0bcb763e8c_add_plan_next_kind_and_drop_rewatch_.py` | `plan_next` rows with `kind="rewatch"` (section 14)                                             |
| `director` (anime, anime_movies, movies), `writer` / `artist` / `publisher` (comic), `publisher_tw` (manga, novel, comic) text columns | `d1r2o3p4c5o6l_drop_legacy_credit_columns.py`                   | `media_credit` / `media_tag` link rows; Fill checks them through `*_LINK_FIELDS_TO_FILL` (section 5) |
| `publisher_tw` and `comic_publisher` tag fields, and the `Publisher / Distributor TW` and `Comic Publisher` `system_option` categories | `pb2m3i4g5r8_publisher_entity_migration.py` | `media_credit` rows with `role="publisher"` pointing at the `publisher` table, plus `publisher_scope` rows saying where each is offered. One-way: the revision's `downgrade` raises. Sheet headers unchanged |
| `remark` columns on `series` and `system_option` (and the other owner tables), and on `studio`, `publisher`, `person`, `character` and `character_identity` | `f1a2b3c4d5e6_add_remark_to_series.py`, `so1p2t3i4o5n_reshape_system_option.py`, `r1e2m3a4r5k6…`, `e1n2tremark3` | `note` rows with `section="remark"` (section 11)                                     |
| `"JUL 2001"` release-date format and integer `release_year` columns       | release-date migration                                          | truncated ISO strings (section 1); `normalize` still accepts the old shapes on read                |
