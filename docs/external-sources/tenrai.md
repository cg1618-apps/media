# Tenrai (MyAnimeList)

Last verified: 2026-11-26

Tenrai v1 is a public read-only mirror of MyAnimeList. No key is needed.

| Item | Value |
|---|---|
| Endpoints | `GET /anime/{mal_id}/full` (`fetch_tenrai_anime_data`, used for anime, anime movies **and** hentai - it serves Rx titles like any other), `GET /manga/{mal_id}/full` (`fetch_tenrai_manga_novel_data`, used for manga, books **and** h-comics) and `GET /producers/{mal_id}/full` (`fetch_tenrai_producer_data`, used for studios) `GET /people/{mal_id}/full` (`fetch_tenrai_person_data`, used for seiyuu), `GET /characters/{mal_id}/full` (`fetch_tenrai_character_data`, used for characters), and `GET /anime/{mal_id}/characters` and `GET /manga/{mal_id}/characters` (`fetch_tenrai_cast(resource, mal_id)`, used by the MAL cast import - `anime` for anime, anime movies and hentai, `manga` for manga, books and h-comics). The last two fetchers share `_get_tenrai_data`, one throttled GET with the same status handling as the others. The response's `data` object is returned. All six fetchers share one `TenraiRateLimiter` budget, as do the picker searches and the two prefill lookups, `lookup_mal_anime` and `lookup_mal_manga`, which read the same `/anime` and `/manga` records in one attempt (see [MAL prefill](#mal-prefill)). |
| User-Agent | `Mozilla/5.0 (Windows NT 10.0; Win64; x64) MediaTracker/1.0` — MAL's CDN rejects the default `python-requests` agent. |
| Rate limiter | `TenraiRateLimiter`, two windows checked together: `DEFAULT_LIMITS = ((4, 1), (120, 60))` — 4 requests per second **and** 120 per minute. It loops until every window has room. |
| Pipeline pacing | On top of the limiter, `specs.py` sleeps `MAL_PAUSE = 1` second between entries in Fill and Replace. |
| MAL ID source | `mal_id` on the row; `extract_mal_id` / `extract_mal_id_manga_book` in `app/utils/utils.py` pull it out of `mal_link` with `myanimelist\.net/anime/(\d+)` and `myanimelist\.net/manga/(\d+)`. A studio's URL is `myanimelist.net/anime/producer/<id>/<slug>`, so it needs its own `MAL_PRODUCER_ID_PATTERN` = `myanimelist\.net/anime/producer/(\d+)`, read by `extract_mal_id_producer`. The two patterns cannot poach each other's links: the anime one needs digits straight after `/anime/` and finds the word `producer` instead, and the producer one needs the literal segment. A person's URL is `myanimelist.net/people/<id>/<slug>`, read by `extract_mal_id_person` with `MAL_PERSON_ID_PATTERN` = `myanimelist\.net/people/(\d+)`. A character's is `myanimelist.net/character/<id>/<slug>`, read by `extract_mal_id_character` with `MAL_CHARACTER_ID_PATTERN` = `myanimelist\.net/character/(\d+)`. |

## MAL prefill

A MAL pick on the anime, anime movie, manga or book tab then asks
`GET /api/<type>/mal-prefill/{mal_id}` for the rest of the record
(`app/services/domain/mal_prefill.py`; the field list per type is in
[api.md](../api.md#mal-prefill)), and the SPA fills only the fields the admin has not
filled - blank, or still at the form's starting value.
The record comes from `lookup_mal_anime` (`GET /anime/{id}/full`, anime and
anime movie) or `lookup_mal_manga` (`GET /manga/{id}/full`, manga and book):
the picker searches' rules rather than the Fill fetchers' — one attempt with
`SEARCH_TIMEOUT`, through the shared `TenraiRateLimiter`, `None` for a 404
(the route's 404) and `ExternalSearchError` for anything else (its 502). Not
cached.

Its values are the type's mapper output filtered to exactly what that type's
autofill writes — anime movie's `airing_type` and `ep_total`, which its
autofill never writes, are left out, and the manga and book totals only come
when the status maps to `完結` — plus `map_tenrai_titles` and the credits
below. The cover and the Official/Twitter links are not in it.

## Mapping for titles and credits — `map_tenrai_titles`, `map_tenrai_credits`

Read by the MAL prefill and, for the credits, by the four MAL autofills.

| Tenrai field | Becomes | Rule |
|---|---|---|
| `title_english` | `<type>_name_en` (prefill only) | stripped; blank is `None`. The romaji `title` is the picker's, written by the pick itself. |
| `title_japanese` | `<type>_name_jp` (prefill only) | stripped; blank is `None`. |
| `title_synonyms[]` | `<type>_name_alt` (prefill only) | each stripped; a blank, a repeat, or one equal to `title`, `title_english` or `title_japanese` is dropped; the rest comma-joined; none left is `None`. |
| `studios[]` (anime) | `studio` credits on anime and anime movie | `map_tenrai_studios`: `{mal_id, name, url}` each; a nameless one is dropped. |
| `authors[]` (manga) | `author` / `illustrator` credits on manga and book | `map_tenrai_authors`: `role` `Story` → `author`, `Art` → `illustrator`, `Story & Art` → both; any other role, or no name, is dropped. `name` is `_western_order` (`"Oda, Eiichiro"` → `"Eiichiro Oda"`), `name_mal` keeps MAL's order. |

How a MAL studio or author is matched to a row, and when it is credited, is in
[business-rules.md](../business-rules.md#mal-credits).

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
entry columns — those columns were dropped by migration `dc1o2l3s4d5`. See
"What autofill actually writes" below for where the values actually land.

## Mapping for `anime_movies` — `map_tenrai_to_anime_movie_data`

Same rules, except there is no `release_date_tw`, `runtime_min` or `release_season`, and the status goes to `release_status` in the film vocabulary: `Airing` and `Finished Airing` are `Released`, `Not Yet Aired` is `Not Released`. The mapper also returns `ep_total`, but `autofill_anime_movie_from_mal` never writes it. On an ONA, the filled `release_date_jp` is carried to `release_date_tw` as well. It also maps MAL's `type` to `release_type` (`Movie` → `Cinema`, `ONA` → `ONA`, anything else → nothing). Only the Add form's MAL prefill writes that, where it replaces the untouched `Cinema` default. The autofill of a saved entry leaves `release_type` alone, because a stored `Cinema` may be the default or a choice and nothing records which.

## Mapping for `hentai` — `map_tenrai_to_anime_data`, four fields and two links

Hentai reads anime's record through anime's mapper, and `autofill_hentai_from_mal` writes these and nothing else:

| Tenrai field | Column | Rule |
|---|---|---|
| `status` | `release_status` (anime movie) / `airing_status` (others) | anime's mapping, then the film vocabulary on an anime movie; fill-only |
| `aired` | `release_date` | anime's mapping's `release_date_jp` (precision from MAL's own aired string); fill-only |
| `episodes` | `ep_total` | anime's mapping; fill-only |
| `images` | `cover_image_file` | anime's URL choice; downloaded to `static/covers/hentai/` only when the entry has no cover |
| `external` | `media_source` reference rows `Official site` and `Twitter` | anime's `_write_tenrai_reference_rows`; a row is added only when the entry has none for that value |

Names, studio, scores, ranks and AniList are not written. Because nothing is overwritten, a hentai Replace completes what is blank and changes nothing else.

AniDB runs after this, for whichever of the four columns and the Official site row are still blank - see [AniDB](anidb.md). MAL's value wins wherever both have one.

## Mapping for `manga` / `book` — `map_tenrai_to_manga_data`, `map_tenrai_to_book_data`

| Tenrai field | Column | Rule |
|---|---|---|
| `status` | `serialization_status` | `Finished`→`完結`, `Publishing`→`連載中`, `On Hiatus`→`停更`, `Discontinued`→`腰斬`. Book additionally maps `Not yet published`→`未出`; for manga that status becomes `None`. |
| `published.prop.from` / `.to` | `release_date` / `end_date` (book: `release_date_jp` / `end_date` - MAL's date is the original's) | `_iso_from_prop`: year, year-month, or full date depending on what MAL knows. |
| `score`, `rank` | `mal_rating`, `mal_rank` | as above. |
| `volumes` | manga `vol_total`; book `vol_total_original` (float) | as-is. |
| `chapters` | `ch_total` (float for book) | as-is. |
| `images` | `cover_image_url` | same webp → jpg fallback. |

## Mapping for `h_comic` — `map_tenrai_to_manga_data`, the columns it has

H-comic reads manga's record through manga's mapper, and `autofill_h_comic_from_mal` writes what `h_comic` has columns for:

| Tenrai field | Column | Rule |
|---|---|---|
| `status` | `serialization_status` | manga's mapping; fill-only |
| `published.prop.from` / `.to` | `release_date` / `end_date` | manga's mapping; fill-only |
| `chapters` | `ch_total` | fill-only, **KR only** and only once `serialization_status` is `完結` |
| `images` | `cover_image_file` | manga's URL choice; downloaded to `static/covers/h-comic/` only when the entry has no cover |

Scores, ranks, volumes, names and AniList are not written - `h_comic` has no rating columns, and MAL reports no page count, so a JP entry's `page_total` stays hand-set. Because nothing is overwritten, an h-comic Replace completes what is blank and changes nothing else.

Tenrai is the h-comic's **first** source, not its only one: [E-Hentai](e-hentai.md) runs after it in the same fill, and supplies the cover and the illustrator credit where MAL left them empty. MAL lists few doujinshi, so for most `同人` entries the cover is E-Hentai's.

## What autofill actually writes (fill-only vs overwrite)

`autofill_anime_from_mal`, `autofill_anime_movie_from_mal`, `autofill_manga_from_mal`, `autofill_book_from_mal`, and `autofill_h_comic_from_mal` and `autofill_hentai_from_mal` for what they write:

| Column(s) | Rule |
|---|---|
| `airing_type`, `airing_status`, `release_season`, `release_date` / `release_date_jp`, `release_date_tw` and `runtime_min` (anime only), `ep_total` (anime only), `serialization_status`, `release_date`, `end_date` | **Fill-only** — written only when the column is `None`. |
| `release_status` (anime movie) | **Fill-only**, with `Not Released` - the status a new anime movie starts at - counting as unfilled, so MAL can move a film forward to `Released` but never back. |
| Official site / Twitter (anime, anime movie only) | Not columns any more. `_write_tenrai_reference_rows` calls `upsert_main_source(db, media_type, entry.system_id, "reference", value, url)` for each of the two, which is itself fill-only at the row level: it adds a `media_source` `kind='reference', bucket='main'` row only when no such row exists yet for that vocabulary value, and never overwrites or removes one that does (even one with no `url`). |
| `vol_total` / `vol_total_original`, `ch_total` | Fill-only, and **only when `serialization_status == "完結"`** — a running series' totals stay blank. |
| `mal_rating`, `mal_rank` | **Overwritten** when `force_replace_ratings=True` (the default, and what every pipeline passes) and the fetched value is truthy; otherwise fill-only. |
| `cover_image_file` | Downloaded only when the column is empty and the mapper found a URL; see [Cover images](cover-images.md). |
| `studio` credits (anime, anime movie); `author` and `illustrator` credits (manga, book) | **Fill-only per role**, and only with a session (`db`): a role with no credits gets MAL's, found or created by `fill_mal_credits`; a role that has credits is kept as it is, and a credited row MAL names by name with no `mal_id` is given MAL's. See [business-rules.md](../business-rules.md#mal-credits). |

## Mapping for `studio` — `map_tenrai_to_studio_data`

MAL calls a studio a "producer". The record is a different shape from a title's: a logo, a founding timestamp and a link list, and no score or rank.

| Tenrai field | Column | Rule |
|---|---|---|
| `images.jpg.image_url` | `logo_file` | Downloaded to disk by `download_cover_image(url, "studio", str(system_id))`, same as a cover. Producers have no `webp` block, so there is no fallback chain. |
| `url` | `mal_link` | as-is. |
| `established` | `founded_date` | `_established_date` keeps the leading `YYYY-MM-DD` of the timestamp. Producers carry no `prop` block, so unlike an anime's `aired` there is no way to tell a real day from MAL's padding — a studio MAL knows only the year for is stored as that year's January 1st. |
| `titles[type="Japanese"]` | `name_jp` | `_producer_title`. The `Default` title is not written (it is what the studio is already named here) and the `Synonym` is dropped — it is usually the acronym expanded. |
| `external[]` | `website_url` | `_producer_website`: the first `http(s)` link whose host is not in `SOCIAL_HOSTS` (twitter/x, youtube, instagram, tiktok, facebook). Unlike an anime's `official_link` there is no "Official" name to match on — a studio's site is listed under its own domain. |

Deliberately dropped: `about` (`remark` is the admin's own note, not MAL's blurb), and `favorites` / `count` (no columns).

`autofill_studio_from_mal` is **fill-only for every column**, including `logo_file` — a producer carries nothing that drifts, so there is no force-replace variant and no Replace pipeline. It also swallows and logs every failure, because it runs inside the studio write request: a flaky Tenrai must never turn a save into a 500. On `PUT` it runs only while a column it writes is blank (`has_missing_values_studio`, the Fill's own check), so saving a complete studio costs no request. It runs on `POST` (create branch only), on `PUT`, on the studio page's **Autofill & update** (`POST /api/studio/{system_id}/autofill`, a 422 without a MAL link) and in the Studio Fill.

## Mapping for `person` (MAL) — `map_tenrai_to_person_data`

MAL's "people" record, which MAL serves for every kind of person it lists — seiyuu, directors, authors alike. Any person with a `mal_id` is filled from it, whatever their role — by the Person (MAL) Fill (`PIPELINES["person-mal"]`), by `POST` / `PUT /api/person` and by the person page's **Autofill & update** (`POST /api/person/{system_id}/autofill`, a 422 only when the person has neither a MAL nor an IMDb link). It always runs **before** the TMDB person fill ([below](tmdb-omdb.md#mapping-for-person-tmdb--map_tmdb_to_person_data)), so where both have a value, MAL's is the one written.

| Tenrai field | Column | Rule |
|---|---|---|
| `images.jpg.image_url` | `photo_file` | Downloaded by `download_cover_image(url, "staff", str(system_id))`, the owner type person photos are stored under. MAL's generic placeholder — any URL containing `questionmark` — is dropped, so a person MAL has no photo for keeps the SPA's own placeholder. |
| `url` | `mal_link` | as-is. |
| `name` | `name_en` | `_western_order`: MAL writes a person family name first, `"Hanazawa, Kana"`, and one `", "` between exactly two non-empty parts is turned round to `"Kana Hanazawa"`. Anything else — a one-word stage name, a name with two commas — is kept as MAL wrote it. |
| `family_name`, `given_name` | `name_jp` | Joined with no space, family first (`花澤` + `香菜` → `花澤香菜`); whichever exists when only one does. |
| `alternate_names[]` | `name_alt` | Joined with `", "`; nothing when the list is empty. |

Deliberately dropped: `birthday`, `website_url` and `about` — the person table has no columns for them.

`autofill_person_from_mal(person, db)` is **fill-only for every column**: each name, the link and the photo are written only when empty. The four names are written **together or not at all**: `uq_person_name` is unique over the four name columns (NULLS NOT DISTINCT), so before assigning them the autofill asks, with `IS NOT DISTINCT FROM`, whether another person already holds the filled tuple. If one does, the names are skipped with a warning and the photo and link still land — a query first rather than a caught `IntegrityError`, which would cost the whole save. Like the studio autofill it swallows and logs every failure, and on `PUT` it runs only while a column it writes is blank (`has_missing_values_person`).

## Mapping for `character` — `map_tenrai_to_character_data`

MAL's character record, fetched for a character with a `mal_id` by `POST` / `PUT /api/character` (`PATCH` re-derives `mal_id` from `mal_link` but does not fetch), and by the Character Fill (`POST /api/data-control/fill/character`, in Fill All) for every character with a `mal_id` and a blank fillable column. An identity has no MAL link, so it is never fetched for.

| Tenrai field | Column | Rule |
|---|---|---|
| `images.jpg.image_url` | `photo_file` | `_mal_photo`: MAL's `questionmark` placeholder is dropped. Downloaded by `download_cover_image(url, "character", str(system_id))` when `cover_needs_download` says so - no photo, or the character's own download whose file is missing. An upload is never replaced. |
| `url` | `mal_link` | as-is. |
| `name` | `name_en` | `_western_order`, as for a person: `"Elric, Edward"` → `"Edward Elric"`. |
| `name_kanji` | `name_jp` | every space removed, full-width ones included: MAL's `安曇 美姫` is stored as `安曇美姫`. |
| `nicknames[]` | `name_alt` | Joined with `", "`; nothing when the list is empty. |

Deliberately dropped: `about` — the character table has no column for it.

`autofill_character_from_mal(character)` is **fill-only for every column**. Unlike the person autofill there is no name-collision check: character names are not unique (Decision G). On save it runs inside the character write request, after the payload is copied and the row flushed (the portrait is stored under the `system_id`), so it swallows and logs every failure. On `PUT` it runs only while a column it writes is blank (`has_missing_values_character`), so saving a complete character costs no request. The character page's **Autofill & update** (`POST /api/character/{system_id}/autofill`, a 422 without a MAL link) runs the same fill without a save.

## Mapping for a cast — `map_tenrai_cast`

The MAL cast import (`POST /api/casting/mal`, `app/services/domain/mal_cast.py`) reads `/anime|manga/{mal_id}/characters`, a list of `{character, role, voice_actors}` items, and turns each into one row. An item with no character id is dropped, and with `main_only` so is every row whose role is not `Main` - before matching, so nothing is created for it.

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
