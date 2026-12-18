# Options and Vocabularies

Last verified: 2026-12-16

Every dropdown, status, kind and category in the app, and where each list
lives. Lists sit in one of three tiers, chosen by a single
question: **does code branch on the exact value?** If yes, the list is a Python
constant (Tier 1) and an admin cannot rename it. If no, it is a row in
`system_option` (Tier 2) that an admin edits freely. If the "value" is really a
person or a studio with a name, a rating and a photo, it is an entity table
(Tier 3). A final section lists fixed numbers and field lists that are not
vocabularies but are equally hard-coded. Column types and nullability are in
[data-model.md](data-model.md); the rules that consume these values are in
[business-logic/](business-logic/README.md). Values below are quoted verbatim from
code.

## Pages

| Page | Holds |
|---|---|
| [Options: constants and book units](options/constants.md) | `app/utils/constants.py`, book unit kinds |
| [Options: note sections](options/note-sections.md) | the keys and kinds in `note_sections.py` |
| [Options: credit roles and tag fields](options/credits-and-tags.md) | `credit_roles.py` |
| [Options: relation, plan, order and permission vocabularies](options/kinds.md) | the smaller closed enums and common scopes |
| [Options: system options](options/system-options.md) | Tier 2 categories and their values |
| [Options: option rules](options/option-rules.md) | scopes, usage, aliases, hidden values and writes of Tier 2 |
| [Options: game platforms](options/game-platforms.md) | platform families and consoles |

## The three tiers

| Tier | Lives in | Who changes it | Read by the frontend via | Examples |
|---|---|---|---|---|
| 1 | Python constants and registries under `app/utils/`, `app/services/domain/`, `app/services/rbac/` | a code change | `GET /api/constants`, `GET /api/media-relation/kinds`, `GET /api/plan-next/kinds`, `/api/auth/me` (permissions) | `"Not Yet Aired"`, `"完結"`, `sequel`, `12ep`, `field_group.sources_restricted` |
| 2 | `system_option` + `system_option_scope` tables | an admin, through the Options tab of Add / Modify | `GET /api/options[/{category}]?scope=` | `Genre Main` = `Action`, `Platform` = `Disney+` |
| 3 | `person`, `person_role`, `studio`, `publisher`, `publisher_scope`, linked through `media_credit` | an admin, through `/api/person`, `/api/studio` and `/api/publisher` | the credits endpoints | a director with JP/EN names and a rating |

The admin `/options` page shows these as four tiers of its own: **Internal
Keys** (Tier 1 here, plus the Tier 3 entities), then Tier 2 split the way the
Add / Modify sub-tabs split it - **System Options**, **Tags**
(`TAG_CATEGORIES`) and **Common Options** (`COMMON_OPTION_CATEGORIES`). See
[frontend/admin-pages/vocabulary.md](frontend/admin-pages/vocabulary.md#options-systemoptionsjsx).

The reason Tier 1 is code: `"Not Yet Aired"` makes Fill skip `mal_rating`,
`"完結"` gates the book volume checks, `Completed (解說)` must count as
completed everywhere `Completed` does. If an admin could rename any of these,
the logic would break silently and no migration would notice. Tier 2 values
are only ever read by humans, so renaming one is a content edit and nothing
more. Content labels are not options at all: they decide **who may see** an
entry rather than describe one, and the code branches on each — every label
names the lowest access mode that shows it — so they are defined in code
(`app/services/rbac/labels.py`), the Tier 1 rule, with `content_label` rows
kept only as what the assignment tables cite; see
[authorization.md](authorization.md).

---

## Tier 1: closed enums in code

### Fixed-choice fields: refused on change

A fixed-choice field holds one value - or, on h-game's six list columns, a
list of values, and on `franchise_type` comma-joined type tokens - from a
list fixed in code. `FIXED_CHOICES` in `app/services/domain/fixed_choices.py`
is the one registry of them: per media type (`ENTRY_CHOICES`, keyed by the
write payload's key, the personal list values included) and per record
(`RECORD_CHOICES`: `game-copy`, `book-unit`, `franchise`, `character`,
`character-identity`, `order-item`, `order-follow`), which field reads which
list. A field reads the list its own type's form offers: `watching_status`
on a film (movie, anime movie) reads the watching statuses less `Watch When
Airs`, on the four airing types less `Watch When Released`;
`serialization_status` reads `BOOK_SERIALIZATION_STATUSES` on manga and
book, `MANGA_SERIALIZATION_STATUSES` on comic and
`H_COMIC_SERIALIZATION_STATUSES` on h-comic; `is_main` reads
`GAME_IS_MAIN` on game and h-game and `IS_MAIN` elsewhere.

Which saves check which fields, and what each is compared with:
[R08](business-logic/R08-fixed-choices-and-options.md#fixed-choice-fields-checked-against-their-list).
A list field or `franchise_type` checks each value it adds and none it keeps.
A value off its list that the save changes to is a **422 naming the field,
the value and the list**: `Airing status 'Airng' is not on its list (Not Yet
Aired, Airing, Finished Airing, Canceled).` Two fields are required and may
not be blanked: `anime_movies.release_type` and `h_comic.region`.

Each Add / Modify select offers its list and,
for a stored value the list lacks, one extra option marked
`<value> (not on its list)` (`OffListOption`,
`frontend/src/components/ui/OffListOption.jsx`). The Control Center check
**Values Not on Their List** lists every such stored value
([below](#the-values-not-on-their-list-check)).

Tags (genres, labels, the game tag fields) are not fixed choices: their
values are system options. Suggestion-style categories (Song Type, Character
Group, ...) stay free text. Book unit kinds follow the same rule through
their own check ([book unit kinds](options/constants.md#book-unit-kinds-apputilsconstantspy)).
The frontend's copy of the registry is under
[Frontend copies](#frontend-copies-of-backend-vocabulary).

#### The Values Not on Their List check

`GET /api/data-control/check/values-not-on-list`
(`app/services/domain/off_list_values.py`) is report only. One row per
stored value no list offers, naming the media entry or record, the field,
the value and the list, across: media entries, every account's list rows,
game copies, book units (against their book type's kinds), franchises (each
`franchise_type` token), characters and identities, order steps and
follows, Plan rows (`kind`, and a `scope` its kind and media type do not
take), notes (a kind or status of a section with a fixed list) and note
marks (a personal value with options). Tags are left out. A record tied to a
media entry the session cannot see, or a franchise its mode hides, is left
out. It is not a Calculate All step.

## Tier 3: people, studios and publishers

Categories that named a person, a studio or a publisher are entity rows, not vocabulary
strings, because a director needs multilingual names, a rating, a photo and
a remark. See [systems/credits-and-tags.md](systems/credits-and-tags.md) for
the full system and [data-model/people.md](data-model/people.md)
for the `person`, `person_role`, `studio`, `publisher`, `publisher_scope` and
`media_credit` tables.

System Options lists the entity records under its Internal Keys tier as the
server serves them (`GET /api/options/entity-records`, built from
`CREDIT_ROLES` in `app/utils/credit_roles.py`): studio, publisher, every
person role and `character`, each with its scopes and count.

A rating of a person, studio, publisher or character is the viewer's own
`user_rating` row, on `MY_RATINGS` and enforced on every write; `gender` is
enforced against `GENDERS` on `character` and against `PERSON_GENDERS` on
`person`
([values](options/constants.md#apputilsconstantspy)).

---

## Fixed constants

Numbers and field lists that are hard-coded but are not dropdown vocabularies.

**Fields Fill considers "missing"** (`app/utils/utils.py`; used by the
`has_missing_values_<type>` checks in `app/services/domain/checking.py`; what Fill
picks: [D4](business-logic/D4-autofill-fill-and-replace.md#what-fill-and-replace-pick-per-type)).
Column fields and link fields are listed separately because credits and tags
are not columns.

| Constant | Fields |
|---|---|
| `ANIME_FIELDS_TO_FILL` | `airing_type`, `airing_status`, `release_date_jp`, `release_season`, `mal_rating`, `mal_rank`, `ep_total`, `runtime_min`, `cover_image_file` (the official site and Twitter are `media_source` reference rows, not fields) |
| `ANIME_MOVIE_FIELDS_TO_FILL` | `release_status`, `release_date_jp`, `length_min`, `mal_rating`, `mal_rank`, `cover_image_file` |
| `MOVIE_FIELDS_TO_FILL` | `length_min`, `release_status`, `release_date_usa`, `imdb_rating`, `cover_image_file` |
| `MOVIE_LINK_FIELDS_TO_FILL` | `("credit", "director")` |
| `TV_SHOW_FIELDS_TO_FILL` | `airing_status`, `release_date`, `imdb_rating`, `imdb_series_rating`, `ep_total`, `runtime_min`, `cover_image_file` |
| `CARTOON_TV_FIELDS_TO_FILL` | `airing_status`, `release_date`, `imdb_rating`, `imdb_series_rating`, `ep_total`, `runtime_min`, `cover_image_file` |
| `CARTOON_MOVIE_FIELDS_TO_FILL` | `airing_status`, `release_date`, `imdb_rating`, `runtime_min`, `cover_image_file` |
| `SPECIAL_FIELDS_TO_FILL` | `release_date`, `imdb_rating`, `cover_image_file` |
| `MANGA_FIELDS_TO_FILL` | `serialization_status`, `release_date`, `end_date`, `mal_rating`, `mal_rank`, `cover_image_file` |
| `BOOK_FIELDS_TO_FILL` | `serialization_status`, `release_date_jp`, `end_date`, `mal_rating`, `mal_rank`, `cover_image_file` |
| `BOOK_OPENLIBRARY_FIELDS_TO_FILL` | `release_date_jp`, `release_date_tw`, `cover_image_file` |
| `BOOK_OPENLIBRARY_LINK_FIELDS_TO_FILL` | `("credit", "author")` |
| `COMIC_FIELDS_TO_FILL` | `release_date`, `issue_total`, `cover_image_file` |
| `COMIC_LINK_FIELDS_TO_FILL` | `("credit", "author")`, `("credit", "illustrator")`, `("credit", "publisher")` |
| `GAME_FIELDS_TO_FILL` | `igdb_link`, `release_date`, `cover_image_file` |
| `H_COMIC_FIELDS_TO_FILL` | `serialization_status`, `release_date`, `end_date`, `cover_image_file` |
| `HENTAI_FIELDS_TO_FILL` | `airing_status`, `release_date`, `ep_total`, `cover_image_file` |
| `H_GAME_DLSITE_FIELDS_TO_FILL` | `release_date`, `cover_image_file` |
| `H_GAME_DLSITE_LINK_FIELDS_TO_FILL` | `("credit", "studio")` |
| `STUDIO_FIELDS_TO_FILL` | `mal_link`, `founded_date`, `name_jp`, `website_url`, `logo_file` |
| `PERSON_FIELDS_TO_FILL` | `mal_link`, `name_en`, `name_jp`, `photo_file` |
| `PERSON_TMDB_FIELDS_TO_FILL` | `name_en`, `photo_file`, `gender` |
| `CHARACTER_FIELDS_TO_FILL` | `mal_link`, `name_en`, `name_jp`, `photo_file` |

`MONTH_MAP` (`JAN` -> `01` ... `DEC` -> `12`) is also in `utils.py` but is
unused.

**Release-date column priority** (`RELEASE_PRIORITY`, `app/utils/release_date.py`;
first column with a value represents the entry):

| Media type | Columns, in order |
|---|---|
| `anime` | `release_date_jp`, `release_date_tw` |
| `anime-movie` | `release_date_jp`, `release_date_tw` |
| `movie` | `release_date_tw`, `release_date_usa` |
| `book` | `release_date_jp`, `release_date_tw` |
| all others | `release_date` |

**Size thresholds** (`SIZE_THRESHOLDS` / `SIZE_MEASURE`, `plan_next_kinds.py`;
upper bound inclusive, `None` = everything above):

| Media type | Measure | Bands |
|---|---|---|
| `anime` | `sum_ep_total` | 12 -> `12ep`, just below 30 (`_BELOW_30`) -> `24ep`, None -> `30ep_plus` |
| `tv-show`, `cartoon` | `count` | 1 -> `1season`, 2 -> `2season`, None -> `3season_plus` |
| `movie` | `count` | 1 -> `standalone`, 3 -> `2_3movies`, None -> `4movies_plus` |
| `comic` | `sum_issue_total` | 3 -> `1_3`, 10 -> `4_10`, None -> `11_plus` |

**Weekdays.** [`WEEKDAYS`](options/constants.md#apputilsconstantspy) (Monday-first) is the dropdown list;
`frontend/src/config/weekdays.js` also exports `SCHEDULE_DAYS` (Sunday-first,
so the index matches `Date.prototype.getDay()`) for the dashboard schedule.

**Expectation sort weight.** `{ Highest: 0, High: 1, Medium: 2, Low: 3 }`
exists only in the frontend, with no Python equivalent; where it is defined
is under [Known discrepancies](#known-discrepancies).

**External API rate limits** (sliding-window limiters in
`app/services/integrations/`; details in [external-sources/README.md](external-sources/README.md)):

| Service | Limiter | Limit |
|---|---|---|
| Tenrai (MAL) | `TenraiRateLimiter.DEFAULT_LIMITS = ((4, 1), (120, 60))` | 4 requests / 1 s **and** 120 requests / 60 s |
| TMDB | `TMDbRateLimiter(max_requests=40, time_window=10)` | 40 / 10 s |
| OMDb | no limiter: `OMDB_DAILY_LIMIT = 1000` in `omdb.py`, counted per Taipei day in the database (`external_api_usage`, `api_usage.claim_request`) - see [external-sources/tmdb-omdb.md](external-sources/tmdb-omdb.md#omdbs-daily-quota) | 1000 / day |
| Comic Vine | `ComicVineRateLimiter(max_requests=200, time_window=3600)` | 200 / hour |
| AniList | `AniListRateLimiter.DEFAULT_LIMIT = 30` per `WINDOW_SECONDS = 60` | 30 / 60 s, until the server's `X-RateLimit-Limit` header states another limit |
| IGDB | `IGDBRateLimiter.DEFAULT_LIMITS = ((4, 1),)` | 4 / 1 s |
| Steam store | `SteamStoreRateLimiter.DEFAULT_LIMITS = ((200, 300),)` | 200 / 5 min |
| Open Library | `OpenLibraryRateLimiter(max_requests=100, time_window=60)` | 100 / 60 s |

**Pipeline pauses** (`app/services/pipelines/specs.py`): `MAL_PAUSE = 1` and
`COMICVINE_PAUSE = 1` seconds, used as `fill_sleep` / `replace_sleep` between
entries in bulk Fill and Replace for the Tenrai-backed types (anime,
anime-movie, manga, book) and comic.

---

## Frontend copies of backend vocabulary

| Frontend file | What it copies | Kept in sync how |
|---|---|---|
| `frontend/src/config/fieldOptions.js` | every `/api/constants` list (`WATCHING_STATUSES`, `FRANCHISE_TYPES`, `PERSON_ROLES`, `MEDIA_TYPES`, ...) plus `CONSTANTS_FALLBACK` | a pre-fetch **fallback only**. `frontend/src/config/useConstants.js` fetches `/api/constants` once and `applyConstants()` overwrites each array's contents in place, so every Add/Modify `<select>` shows API values after the first paint. `App.jsx` calls the hook at the root to force that re-render. |
| `frontend/src/config/weekdays.js` | `WEEKDAYS` | same in-place overwrite via `day_of_week` |
| `frontend/src/config/planNextGroups.js` | `SIZE_GROUPS`, `ALLOWED_SCOPES`, `KINDS`, `PLATFORM_GROUPS` and `PLATFORM_GROUP_MEDIA_TYPES` (as `PLATFORM_GROUP_TYPES`) from `plan_next_kinds.py` | **hand-maintained**; `GET /api/plan-next/kinds` is not called. `planNext.test.js` guards `ALLOWED_SCOPES`, `KINDS`, the five types' `SIZE_GROUPS` keys and `PLATFORM_GROUP_TYPES` against drift. It also adds [three frontend-only groupings](#frontend-only-vocabularies) |
| `frontend/src/utils/planNext.js` | `COMIC_BANDS` (a copy of the comic `SIZE_THRESHOLDS`) and `animeBand` (the anime bands) | hand-maintained |
| `frontend/src/config/statusGroups.js` | `COMPLETED_STATUSES`, and the filter buckets and picker groups of the statuses | hand-maintained; [both groupings](#frontend-only-vocabularies) exist only in the frontend |
| `frontend/src/components/tracker/OrderEditor.jsx` | `ITEM_IMPORTANCE` | hand-maintained mirror |
| `frontend/src/config/fixedChoices.json` | the fixed-choice registry (`FIXED_CHOICES`), written by `python -m app.services.domain.fixed_choices` | read by `OffListOption` to know which fields are fixed choices; pinned to the Python registry by `tests/unit/test_fixed_choices.py` and to every form's select by `frontend/src/config/fixedChoices.test.js`, so a list changed on one side alone fails a test |
| `frontend/src/lib/bookUnits.js` | `BOOK_UNIT_KINDS_BY_TYPE` | pinned by `frontend/src/config/bookUnitKinds.test.js` |

Relation kinds and note sections are **not** copied: the frontend fetches
`/api/media-relation/kinds` and the note registry over HTTP.

### Frontend-only vocabularies

These have no backend list.

**`fieldOptions.js`**

- `PROGRESS_DISPLAY_OPTIONS` - two entries, `""` (label "— Default (VOL JP/KR)
  —") and `vol_tw` (label "VOL TW (Taiwan Volumes)"): `book.type` drives
  structure, so the only genuine choice left is JP/KR volumes vs TW volumes. A
  book holding any other stored value (`ch`, `vol_original`, `arc_ch`) has it
  appended back by `withLegacyProgressDisplay()` as a selectable "(legacy)"
  entry rather than silently reverting to the default.
- `RELEASE_SEASONS` (`WIN`, `SPR`, `SUM`, `FAL`), `RELEASE_MONTHS`,
  `SEASON_NUMS` (1-10), `PART_NUMS` (1-7), `TRISTATE` (`"true"`, `"false"`).

**`statusGroups.js`**

- Filter buckets (`WATCHING_STATUS_GROUP` / `READING_STATUS_GROUP` /
  `PLAYING_STATUS_GROUP`): `Might Watch`/`Might Read`/`Might Play`, `Planned`,
  `Watching`/`Reading`/`Playing`, `Stopped` (Paused and Temp Dropped),
  `Completed`, `Dropped`.
- Picker groups (`STATUS_PICKER_GROUP` / `groupStatusOptions()`): `Not
  Released`, `On-Going`, `Done`. A **display aid only**, drawn as headings in
  every Add/Modify and detail-page status select
  (`components/ui/StatusOptions.jsx`); nothing filters, sorts or counts by
  them. A status the map does not know still renders, ungrouped, at the end.

**`planNextGroups.js`** (`planNextGroups(mediaType)` returns a tab's whole
list)

- Manga by `serialization_status`: `完結`, `連載中`, `腰斬`, `停更`, ungrouped
  label `其他`.
- Book by `type`: `網路小說` first, then `輕小說`, `小說`, `短篇集`,
  `指南/設定集`, `其他`; an empty type falls into `其他`.
- Anime's `movie` "Movie" and `other` "Other", after its size buckets
  ([what they are](options/kinds.md#plan-next-vocabulary-apputilsplan_next_kindspy)).

---

## Known discrepancies

Carried over on purpose; do not "fix" one side without reconciling both.

- **Franchise type.** `FRANCHISE_TYPES` (served, shown in the dropdown) and
  the `FranchiseType` Enum hold the same twelve values in different orders, so
  a franchise auto-creation stamps is always one the dropdown offers. Anime franchises are `Anime` and manga franchises
  `Manga`; there is no `ACG` franchise type, and Pull splits one restored from
  an old sheet into `Anime` and/or `Manga` by what the franchise holds
  (`acg_replacement`, `app/services/domain/hierarchy.py`;
  [D6](business-logic/D6-google-sheet.md#pull-all-google-sheet--database-every-tab)). The AniManga group - `Anime` and
  `Manga` counted as one by the statistics and the favourite AniManga
  franchises grid - is frontend-only: `ANIMANGA_FRANCHISE_TYPES` in
  `frontend/src/config/fieldOptions.js`, not served.
- **Anime airing type.** `AnimeAiringType` Enum lacks the trailing `Other`
  that `ANIME_AIRING_TYPES` (served) carries.
- **`MUSIC_STATUSES` and `MUSIC_TYPE_STATUSES`** are defined once in
  `constants.py` (the registry imports them) and once more each in
  `frontend/src/config/fieldOptions.js`, as the pre-fetch fallback
  `/api/constants` overwrites on load.
- **Option categories are free text.** `SystemOptionCreate.category` accepts
  any string and the Options page lists whatever the table holds, so a typo
  creates a category rather than being rejected. `OPTION_CATEGORIES` is what
  the dropdowns read, not what the page shows.
- **The expectation sort weight** is defined five times in the frontend:
  `EXPECTATION_WEIGHT` in `frontend/src/lib/groupSort.js` (unknown -> 4, the
  collection, franchise and series libraries), `pages/plan/PlanWatchNext.jsx`,
  `pages/public/SeasonalDetail.jsx` and `pages/public/SeasonalOverall.jsx`
  (unknown -> 99), and `EXPECTATION_PRIORITY` in
  `pages/public/FutureReleases.jsx` (unknown -> 9).
