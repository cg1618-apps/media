# Tenrai (MyAnimeList)

Last verified: 2026-12-12

Tenrai v1 is a public read-only mirror of MyAnimeList. No key is needed.

| Item | Value |
|---|---|
| Endpoints | `GET /anime/{mal_id}/full` (`fetch_tenrai_anime_data`, used for anime, anime movies **and** hentai - it serves Rx titles like any other), `GET /manga/{mal_id}/full` (`fetch_tenrai_manga_novel_data`, used for manga, books **and** h-comics) and `GET /producers/{mal_id}/full` (`fetch_tenrai_producer_data`, used for studios) `GET /people/{mal_id}/full` (`fetch_tenrai_person_data`, used for seiyuu), `GET /characters/{mal_id}/full` (`fetch_tenrai_character_data`, used for characters), and `GET /anime/{mal_id}/characters` and `GET /manga/{mal_id}/characters` (`fetch_tenrai_cast(resource, mal_id)`, used by the MAL cast import - `anime` for anime, anime movies and hentai, `manga` for manga, books and h-comics). Every fetcher goes through `_get_tenrai_data`, one throttled GET returning the response's `data`, and tells three outcomes apart: a 404 raises `RecordNotFound` (MAL has no such record; not retried), a 5xx is `None` (Tenrai is unavailable; not retried), and a 429 or a network error is retried with backoff and raises tenacity's `RetryError` once the five attempts are spent. The cast fetcher reads a 404 as `None` - no cast either way. Every Tenrai autofill reads a record through `_fetch_mal`, which reports a fetch that came back with nothing as a failure (`fetch_failed`): `MAL: fetch failed (no such record)` for a 404, `MAL: fetch failed (unavailable)` for a server error or spent retries - see [README](README.md#a-failed-fetch). All six fetchers share one `TenraiRateLimiter` budget, as do the picker searches and the two prefill lookups, `lookup_mal_anime` and `lookup_mal_manga`, which read the same `/anime` and `/manga` records in one attempt (see [MAL prefill](#mal-prefill)). |
| User-Agent | `Mozilla/5.0 (Windows NT 10.0; Win64; x64) MediaTracker/1.0` — MAL's CDN rejects the default `python-requests` agent. |
| Rate limiter | `TenraiRateLimiter`, two windows checked together: `DEFAULT_LIMITS = ((4, 1), (120, 60))` — 4 requests per second **and** 120 per minute. It loops until every window has room. |
| Pipeline pacing | On top of the limiter, `specs.py` sleeps `MAL_PAUSE = 1` second between entries in Fill and Replace. |
| MAL ID source | `mal_id` on the row; `extract_mal_id` / `extract_mal_id_manga_book` in `app/utils/utils.py` pull it out of `mal_link` with `myanimelist\.net/anime/(\d+)` and `myanimelist\.net/manga/(\d+)`. A studio's URL is `myanimelist.net/anime/producer/<id>/<slug>`, so it needs its own `MAL_PRODUCER_ID_PATTERN` = `myanimelist\.net/anime/producer/(\d+)`, read by `extract_mal_id_producer`. The two patterns cannot poach each other's links: the anime one needs digits straight after `/anime/` and finds the word `producer` instead, and the producer one needs the literal segment. A person's URL is `myanimelist.net/people/<id>/<slug>`, read by `extract_mal_id_person` with `MAL_PERSON_ID_PATTERN` = `myanimelist\.net/people/(\d+)`. A character's is `myanimelist.net/character/<id>/<slug>`, read by `extract_mal_id_character` with `MAL_CHARACTER_ID_PATTERN` = `myanimelist\.net/character/(\d+)`. |

## MAL prefill

A MAL pick on the anime, anime movie, manga, book, hentai or h-comic tab then asks
`GET /api/<type>/mal-prefill/{mal_id}` for the rest of the record
(`app/services/domain/mal_prefill.py`; the field list per type is in
[api/search.md](../api/search.md#mal-prefill)), and the SPA fills only the fields the admin has not
filled - blank, or still at the form's starting value.
The record comes from `lookup_mal_anime` (`GET /anime/{id}/full`, anime,
anime movie and hentai) or `lookup_mal_manga` (`GET /manga/{id}/full`, manga,
book and h-comic):
the picker searches' rules rather than the Fill fetchers' — one attempt with
`SEARCH_TIMEOUT`, through the shared `TenraiRateLimiter`, `None` for a 404
(the route's 404) and `ExternalSearchError` for anything else (its 502). Not
cached.

Its values are the type's mapper output filtered to exactly what that type's
autofill writes — anime movie's `airing_type` and `ep_total`, which its
autofill never writes, are left out, and the manga and book totals only come
when the status maps to `完結`, and an h-comic's `ch_total` never comes,
since its autofill fills it on KR alone and the Add form has no region yet —
plus `map_tenrai_titles` and, on the four ungated types, the credits below.
An anime movie's carry `length_min` and `release_type` (`Cinema`, `ONA` or
`Other`), which the form takes only over its untouched `Cinema`
default. The cover and the Official/Twitter links are not in it.

## Mapping for titles and credits — `map_tenrai_titles`, `map_tenrai_credits`

Read by the MAL prefill and, for the credits, by the four MAL autofills that
credit (not hentai or h-comic).

| Tenrai field | Becomes | Rule |
|---|---|---|
| `title_english` | `<type>_name_en` (prefill only) | stripped; blank is `None`. The romaji `title` is the picker's, written by the pick itself. |
| `title_japanese` | `<type>_name_jp` (prefill only) | stripped; blank is `None`. |
| `title_synonyms[]` | `<type>_name_alt` (prefill only) | each stripped; a blank, a repeat, or one equal to `title`, `title_english` or `title_japanese` is dropped; the rest comma-joined; none left is `None`. |
| `studios[]` (anime) | `studio` credits on anime and anime movie | `map_tenrai_studios`: `{mal_id, name, url}` each; a nameless one is dropped. |
| `authors[]` (manga) | `author` / `illustrator` credits on manga and book | `map_tenrai_authors`: `role` `Story` → `author`, `Art` → `illustrator`, `Story & Art` → both; any other role, or no name, is dropped. `name` is `_western_order` (`"Oda, Eiichiro"` → `"Eiichiro Oda"`), `name_mal` keeps MAL's order. |

How a MAL studio or author is matched to a row, and when it is credited, is in
[R11](../business-logic/R11-people-characters-credits.md#credits-each-entry-type-takes-and-how-credited-names-are-matched).

## Genres and themes — `map_tenrai_source_values`

Read by the anime, anime movie, manga and book autofills (`_record_mal_values`)
and handed to the alias layer ([systems/aliases.md](../systems/aliases.md)).
Hentai and h-comic read none of them: they are gated types, whose vocabularies
are hand-entered.

| Tenrai field | Recorded as | Rule |
|---|---|---|
| `genres[].name` | `source_value` kind `genre`, source `mal` | each trimmed; a blank or nameless item is dropped |
| `explicit_genres[].name` | `source_value` kind `genre`, source `mal` | as `genres`: MAL lists Ecchi and its kin apart, but they are genres to the vocabulary |
| `themes[].name` | `source_value` kind `theme`, source `mal` | as `genres` |
| `demographics[]` | nothing | who a work is marketed to (Shounen, Seinen), not what it is |

Each value is recorded against the entry and resolved through the aliases for
the entry's type; what it resolves to is tagged - into Genre Main, Genre Sub
or Label, wherever its alias points - only when all three are empty, under
Fill and every Replace alike (the bulk Replace, the Autofill button, the Add
page's save, Save & Replace). A value
no alias resolves is pending on the Alias Review page; none is stored raw.
Fill also selects a MAL-linked anime, anime movie, manga or book whose MAL
values were never recorded, so the first Fill records every one of them.

## Mapping for `anime` — `map_tenrai_to_anime_data`

| Tenrai field | Column | Rule |
|---|---|---|
| `type` | `airing_type` | Kept if in `ALLOWED_AIRING_TYPES = {"TV", "Movie", "ONA", "OVA", "Special"}`, otherwise `"Other"` (so MAL's `OAD` becomes `"Other"`). |
| `status` | `airing_status` | contains "finished" → `"Finished Airing"`; "currently" → `"Airing"`; "not yet" → `"Not Yet Aired"`; else `None`. |
| `season` | `release_season` | `SEASON_MAP`: winter→`WIN`, spring→`SPR`, summer→`SUM`, fall→`FAL`. |
| `aired.prop.from` + `aired.string` | `release_date_jp` | `_aired_release_date`: `aired.string` decides the precision (`"Jul 6, 2026 …"` → `2026-07-06`; `"Jul 2026 …"` → `2026-07`; `"2026 …"` → `2026`) and `prop.from` supplies the numbers. `aired.from` alone is padded to 1 January and is deliberately not trusted. |
| `aired` (as above) + `type` | `release_date_tw` | the JP date again, or `None` when MAL's type is `Movie` (`anime_release_date_tw`). The autofill decides by the **entry's** `airing_type` instead, once that is filled, so an entry typed `Movie` gets JP only. |
| `duration` | `runtime_min` | `parse_mal_duration_minutes`: whole minutes from `"24 min per ep"`, `"1 hr 46 min"`, `"1 min 31 sec per ep"`, rounded half up and never below 1; `"Unknown"` is `None`. A value from 22 to 26 inclusive (`TV_EPISODE_BAND`) is stored as 24 (`TV_EPISODE_MINUTES`): MAL lists the same half-hour slot anywhere in that range. Outside it, as MAL gives it, and always as MAL gives it on an anime whose `airing_type` is `Movie` - the entry's own type on Fill (`anime_runtime_min`), MAL's on the Add form's prefill. |
| `score` | `mal_rating` | as-is (float). |
| `rank` | `mal_rank` | stringified. |
| `episodes` | `ep_total` | as-is. |
| `external[]` | `official_link`* | First link whose **`name` contains `"official"`** (case-insensitive). A non-Twitter URL without "official" in its name is ignored. |
| `external[]` | `twitter_link`* | First link whose `url` contains `twitter.com` or `x.com`. |
| `images` | `cover_image_url` | `webp.large_image_url`, else `jpg.large_image_url`, else `jpg.image_url`. |

\* `official_link`/`twitter_link` are keys in the mapper's returned dict, not
entry columns. See "What autofill actually writes" below for where the values
land.

## Mapping for `anime_movies` — `map_tenrai_to_anime_movie_data`

Same rules, except there is no `release_date_tw`, `runtime_min` or `release_season`, and the status goes to `release_status` in the film vocabulary: `Airing` and `Finished Airing` are `Released`, `Not Yet Aired` is `Not Released`. The mapper also returns `ep_total`, but `autofill_anime_movie_from_mal` never writes it. On an ONA, the filled `release_date_jp` is carried to `release_date_tw` as well.

| Tenrai field | Column | Rule |
|---|---|---|
| `duration` | `length_min` | `parse_mal_duration_minutes`, whole minutes with no TV band (`"1 hr 46 min"` → 106); fill-only. |
| `type` | `release_type` | `Movie` → `Cinema`, `ONA` → `ONA`, any other type → `Other`; no type → nothing. Written only while the stored value is `Cinema` - the default, so it counts as empty - by Fill and by the single Replace (Autofill, the Add save, Save & Replace); the bulk Replace never writes it, so a `Cinema` chosen on purpose survives it. A change to `ONA` carries the JP date to TW (`sync_ona_release_date`). The Add form's MAL prefill writes it too, over the untouched `Cinema` default. |

## Mapping for `hentai` — `map_tenrai_to_anime_data`, four fields and two links

Hentai reads anime's record through anime's mapper, and `autofill_hentai_from_mal` writes these and nothing else:

| Tenrai field | Column | Rule |
|---|---|---|
| `status` | `airing_status` (hentai); `release_status` on an anime movie and `airing_status` on an anime come from the same mapping | anime's mapping; `autofill_hentai_from_mal` writes only `airing_status`; fill-only |
| `aired` | `release_date` | anime's mapping's `release_date_jp` (precision from MAL's own aired string); fill-only, completing an agreeing date short of a day |
| `episodes` | `ep_total` | anime's mapping; fill-only |
| `images` | `cover_image_file` | anime's URL choice; downloaded to `static/covers/hentai/` only when the entry has no cover |
| `external` | `media_source` reference rows `Official site` and `Twitter` | anime's `_write_tenrai_reference_rows`; a row is added only when the entry has none for that value |

Names, studio, scores, ranks and AniList are not written. Because nothing is overwritten, a hentai Replace completes what is blank and changes nothing else.

Tenrai is the hentai's only source. Its `anidb_link` is typed by hand and its `anidb_id` extracted from it, but nothing fetches from AniDB.

## Mapping for `manga` / `book` — `map_tenrai_to_manga_data`, `map_tenrai_to_book_data`

| Tenrai field | Column | Rule |
|---|---|---|
| `status` | `serialization_status` | `Finished`→`完結`, `Publishing`→`連載中`, `On Hiatus`→`停更`, `Discontinued`→`腰斬`, `Not yet published`→`未出`. |
| `published.prop.from` / `.to` | `release_date` / `end_date` (book: `release_date_jp` / `end_date` - MAL's date is the original's) | `_iso_from_prop`: year, year-month, or full date depending on what MAL knows. |
| `score`, `rank` | `mal_rating`, `mal_rank` | as above. |
| `volumes` | manga `vol_total`; book `vol_total_original` (float) | as-is. |
| `chapters` | `ch_total` (float for book) | as-is. |
| `external[]` | `twitter_link`* | the first link whose `url` contains `twitter.com` or `x.com` - the Twitter reference row; no Official site is taken. |
| `images` | `cover_image_url` | same webp → jpg fallback. |

## Mapping for `h_comic` — `map_tenrai_to_manga_data`, the columns it has

H-comic reads manga's record through manga's mapper, and `autofill_h_comic_from_mal` writes what `h_comic` has columns for:

| Tenrai field | Column | Rule |
|---|---|---|
| `status` | `serialization_status` | manga's mapping, `未出` included (h-comic's vocabulary has it); fill-only |
| `published.prop.from` / `.to` | `release_date` / `end_date` | manga's mapping; fill-only, completing an agreeing date short of a day |
| `chapters` | `ch_total` | fill-only, **KR only** and only once `serialization_status` is `完結` |
| `images` | `cover_image_file` | manga's URL choice; downloaded to `static/covers/h-comic/` only when the entry has no cover |

Scores, ranks, volumes, names, the Twitter link and AniList are not written - `h_comic` has no rating columns, and MAL reports no page count, so a JP entry's `page_total` stays hand-set. Because nothing is overwritten, an h-comic Replace completes what is blank and changes nothing else.

Tenrai is the h-comic's only source. MAL lists few doujinshi, so most `同人` entries keep a cover set by hand.

## What autofill actually writes (fill-only vs overwrite)

`autofill_anime_from_mal`, `autofill_anime_movie_from_mal`, `autofill_manga_from_mal`, `autofill_book_from_mal`, and `autofill_h_comic_from_mal` and `autofill_hentai_from_mal` for what they write:

| Column(s) | Rule |
|---|---|
| `airing_type`, `airing_status`, `release_season`, `release_date` / `release_date_jp`, `release_date_tw` and `runtime_min` (anime only), `ep_total` (anime only), `serialization_status`, `release_date`, `end_date` | **Fill-only** — written only when the column is `None`. A date short of a day (`2020`, `2020-05`) is also completed by MAL's date when the two agree on the year and any stored month; a disagreeing or less precise date is never written ([the date rule](../business-logic/D4-autofill-fill-and-replace.md#fill-per-type)). |
| `release_status` (anime movie) | **Fill-only**, with `Not Released` - the status a new anime movie starts at - counting as unfilled, so MAL can move a film forward to `Released` but never back. |
| `length_min` (anime movie) | **Fill-only**. |
| `release_type` (anime movie) | Written while the stored value is `Cinema`, by Fill and the single Replace, never by the bulk Replace - see the anime movie mapping above. |
| Official site / Twitter (anime, anime movie, hentai); Twitter alone (manga, book) | Not columns. `_write_tenrai_reference_rows` calls `upsert_main_source(db, media_type, entry.system_id, "reference", value, url)` for each of the two, which is itself fill-only at the row level: it adds a `media_source` `kind='reference', bucket='main'` row only when no such row exists yet for that vocabulary value, and never overwrites or removes one that does (even one with no `url`). |
| `vol_total` / `vol_total_original`, `ch_total` | Fill-only, and **only when `serialization_status == "完結"`** — a running series' totals stay blank. |
| `mal_rating`, `mal_rank` | **Overwritten** when `force_replace_ratings=True` and the fetched value is truthy - what Replace passes (the bulk Replace, the Autofill button, the Add save and Save & Replace). Fill passes `False`, so a Fill writes them only when empty. |
| `cover_image_file` | Downloaded only when the column is empty and the mapper found a URL; see [Cover images](cover-images.md). |
| `studio` credits (anime, anime movie); `author` and `illustrator` credits (manga, book) | **Fill-only per role**, and only with a session (`db`): a role with no credits gets MAL's, found by MAL id or one name match (`fill_mal_credits`) - nothing is created, and a name matching none or several rows is held for MAL names not matched; a role that has credits is kept as it is, and a credited row MAL names by name with no `mal_id` is given MAL's. See [R11](../business-logic/R11-people-characters-credits.md#credits-each-entry-type-takes-and-how-credited-names-are-matched). |

## Mapping for `studio` — `map_tenrai_to_studio_data`

MAL calls a studio a "producer". The record is a different shape from a title's: a logo, a founding timestamp and a link list, and no score or rank.

| Tenrai field | Column | Rule |
|---|---|---|
| `images.jpg.image_url` | `logo_file` | Downloaded to disk by `download_cover_image(url, "studio", str(system_id))`, same as a cover. Producers have no `webp` block, so there is no fallback chain. |
| `url` | `mal_link` | as-is. |
| `established` | `founded_date` | `_established_date` keeps the leading `YYYY-MM-DD` of the timestamp. Producers carry no `prop` block, and MAL pads a year it knows alone to January 1st, so a `YYYY-01-01` is stored as `YYYY`; any other date as given. A studio really founded on a January 1st reads the same way - nothing tells the two apart. |
| `titles[type="Japanese"]` | `name_jp` | `_producer_title`. The `Default` title is not written (it is what the studio is already named here) and the `Synonym` is dropped — it is usually the acronym expanded. |
| `external[]` | `website_url` | `_producer_website`: the first `http(s)` link whose host is not in `SOCIAL_HOSTS` (twitter/x, youtube, instagram, tiktok, facebook). Unlike an anime's `official_link` there is no "Official" name to match on — a studio's site is listed under its own domain. |

Deliberately dropped: `about` (`remark` is the admin's own note, not MAL's blurb), and `favorites` / `count` (no columns).

`autofill_studio_from_mal` is **fill-only for every column**, including `logo_file` — a producer carries nothing that drifts, so there is no force-replace variant and no Replace pipeline. It swallows every failure and records it for the fetch report; the **Autofill & update** answer carries it in `autofill_warnings`. No save runs it: it runs on the studio page's **Autofill & update** (`POST /api/studio/{system_id}/autofill`), which the Add page also calls after its save, and in the Studio Fill.

## Mapping for `person` (MAL) — `map_tenrai_to_person_data`

MAL's "people" record, which MAL serves for every kind of person it lists — seiyuu, directors, authors alike. Any person with a `mal_id` is filled from it, whatever their role — by the Person (MAL) Fill (`PIPELINES["person-mal"]`), and by `POST /api/person/{system_id}/autofill` (a 422 only when the person has neither a MAL nor an IMDb link), which the person page's **Autofill & update**, the Add page after its save and the Modify tab's **Save & Replace** call. No save fetches. It always runs **before** the TMDB person fill ([below](tmdb-omdb.md#person-tmdb---map_tmdb_to_person_data)), so where both have a value, MAL's is the one written.

| Tenrai field | Column | Rule |
|---|---|---|
| `images.jpg.image_url` | `photo_file` | Downloaded by `download_cover_image(url, "staff", str(system_id))`, the owner type person photos are stored under. MAL's generic placeholder — any URL containing `questionmark` — is dropped, so a person MAL has no photo for keeps the SPA's own placeholder. |
| `url` | `mal_link` | as-is. |
| `name` | `name_en` | `_western_order`: MAL writes a person family name first, `"Hanazawa, Kana"`, and one `", "` between exactly two non-empty parts is turned round to `"Kana Hanazawa"`. Anything else — a one-word stage name, a name with two commas — is kept as MAL wrote it. |
| `family_name`, `given_name` | `name_jp` | Joined with no space, family first (`花澤` + `香菜` → `花澤香菜`); whichever exists when only one does. |
| `alternate_names[]` | `name_alt` | Joined with `", "`; nothing when the list is empty. |

Deliberately dropped: `birthday`, `website_url` and `about` — the person table has no columns for them.

`autofill_person_from_mal(person, db)` is **fill-only for every column**: each name, the link and the photo are written only when empty (`_fill_person_names` for the names). Names are not unique, so a name is written even when it leaves the person's four names equal to another person's; Find Duplicates lists the pair. Like the studio autofill it swallows every failure and records it for the fetch report, which the autofill route answers in `autofill_warnings`.

## Mapping for `character` — `map_tenrai_to_character_data`

MAL's character record, fetched for a character with a `mal_id` by `POST /api/character/{system_id}/autofill` (the character page's **Autofill & update**, the Add page after its save and the Modify tab's **Save & Replace**; `POST`, `PUT` and `PATCH` re-derive `mal_id` from `mal_link` but do not fetch), and by the Character Fill (`POST /api/data-control/fill/character`, in Fill All) for every character with a `mal_id` and a blank fillable column. An identity has no MAL link, so it is never fetched for.

| Tenrai field | Column | Rule |
|---|---|---|
| `images.jpg.image_url` | `photo_file` | `_mal_photo`: MAL's `questionmark` placeholder is dropped. Downloaded by `download_cover_image(url, "character", str(system_id))` when `cover_needs_download` says so - no photo, or the character's own download whose file is missing. An upload is never replaced. |
| `url` | `mal_link` | as-is. |
| `name` | `name_en` | `_western_order`, as for a person: `"Elric, Edward"` → `"Edward Elric"`. |
| `name_kanji` | `name_jp` | every space removed, full-width ones included: MAL's `安曇 美姫` is stored as `安曇美姫`. |
| `nicknames[]` | `name_alt` | Joined with `", "`; nothing when the list is empty. |

Deliberately dropped: `about` — the character table has no column for it.

`autofill_character_from_mal(character)` is **fill-only for every column**. Unlike the person autofill there is no name-collision check: character names are not unique ([systems/credits-and-tags/characters.md](../systems/credits-and-tags/characters.md#character-and-character_casting)). It runs on a saved row (the portrait is stored under the `system_id`) and swallows every failure, recording it for the fetch report; the autofill route (a 422 without a MAL link) answers the failures in `autofill_warnings`.

## Mapping for a cast — `map_tenrai_cast`

The MAL cast import (`POST /api/casting/mal`, `app/services/domain/mal_cast.py`) refuses a game with a 422 - a game is a voiced type, but MAL has no game records - and otherwise reads `/anime|manga/{mal_id}/characters`, a list of `{character, role, voice_actors}` items, and turns each into one row. An item with no character id is dropped, and with `main_only` so is every row whose role is not `Main` - before matching, so nothing is created for it.

| Tenrai field | Becomes | Rule |
|---|---|---|
| `character.mal_id` | the character match key | matched against `character.mal_id` among characters the caller can see; failing that, by name among the request's `character_ids` that have no `mal_id`, which then take it; an unmatched one is created with `name_en`, `mal_id` and `mal_link` |
| `character.url` | `character.mal_link` of a created character, or of a name-matched one whose `mal_link` is blank | as-is |
| `character.name` | `character.name_en` of a created character (`name_en` in the row); the row's `name_mal` keeps it as MAL wrote it | `_western_order`; both orders are compared when matching a held character by name |
| `character.images.jpg.image_url` | `character.photo_file` of a created character | `_mal_photo`; downloaded after the response (see [credits-and-tags.md](../systems/credits-and-tags.md)) |
| `role` | the casting's `role` | `Main` kept; everything else, MAL's `Supporting` included, becomes `Other` (`_mal_cast_role`). Which side characters are Core, Important Supporting or Supporting is set by hand |
| `voice_actors[]` where `language` is `Japanese` | the casting's voices | each `person.mal_id` matched against `person.mal_id`, then `person.name` (western order) through `resolve_person`; other languages are dropped. A manga, book or h-comic row carries no voices. |

The cast itself is not written by the import: it returns rows for the editor, which the ordinary cast `PUT` saves.

MAL imports characters only. A MAL character is one character, not one per identity, so an identity is never matched, created or filled from MAL: every imported row has `identity_id = NULL`, and a character already cast under its main identity is skipped as already held.
