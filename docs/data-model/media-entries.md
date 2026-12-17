# Media entries

Last verified: 2026-12-16

Columns common to all twelve entry tables (listed once here). Each table also
carries a constant `media_type` discriminator, the child half of its composite
FK up to [the `media` supertable](../data-model.md#the-media-supertable).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, and the FK up to `media` |
| `media_type` | String | no | per table | Constant discriminator, pinned by `ck_<table>_media_type` |
| `field_marks` | JSONB | yes | NULL | The fields marked Does not exist, and only those: `{"mal_link": "does_not_exist"}`. `NULL` when none is. Read by the data completeness tier, which counts a marked field as filled; cleared field by field once the field holds a value. The tier logic is `app/services/domain/completeness.py`; rules: [R03](../business-logic/R03-data-completeness.md#does-not-exist-mark). Not part of the entry's API response - `/api/completeness` reads and writes it. |
| `created_at` / `updated_at` | DateTime | yes | now | Catalogue timestamps. The list row has its own pair. |

**Four columns are not on the entry tables.** `public_id`, `cover_image_file`,
`franchise_id` and `series_id` live on `media` and nowhere else - a value has
one home, so it cannot drift. Entries expose all four **as attributes**:
each is an `association_proxy` onto the entry's `media_row`, so response
schemas, the cover upload, the hierarchy resolver, the Fill pipeline and the
SPA read and write them as if they were the entry's own. `cover_image_focus`, the cover's
focal point, is a `media` column proxied onto the entry the same way.

A proxy is not a column of the entry's own table either, so
`apply_column_patch` would ignore it. The entry `PATCH` therefore writes
`franchise_id`, `series_id` and `cover_image_focus` itself before the column
patch runs (`app/routers/_factory.py`), and `cover_image_file` and
`public_id` stay unwritable through `PATCH`.

**An association proxy cannot be used
as a column expression**, so a query filters through the joined row -
`db.query(Anime).join(Anime.media_row).filter(Media.franchise_id == fid)` -
or, better, queries `media` directly, which answers for every type at once.
`app/routers/_factory.py` does this for `franchise_id` / `series_id` in
`MEDIA_OWNED_FIELDS`, and `media_entity_ref_filter` does it for `public_id`.

`public_id` is numbered per type: each type draws from its own
`<table>_public_id_seq`, declared against the metadata rather than on a column.

**The personal columns are not here either.** Status, rating and
progress live in [`user_media_list`](personal-data.md#user_media_list): they are one person's
facts, not the shared row's. Entries expose every one
of them **as attributes** - `attach_list_fields` sets them on the instance for
the acting user before the response schema reads them - so the API, the SPA
and the sheet use the same field names as for a catalogue column. An entry the
viewer has no list row for reads back as the type's default status and None
for the rest.

The same caveat as the association proxies applies: **a plain attribute cannot
be used as a column expression**, so a list page filtering by status goes
through an OUTER join onto `user_media_list` (`join_list` in
`app/services/domain/user_list.py`), not a column comparison.

Each entry also has its name columns and the virtual
fields in [Virtual fields](virtual-fields.md#virtual-fields-on-media-entries). Sources
(where to watch or read, and references) are
[`media_source`](credits-tags-sources.md#media_source) rows, credits
(studio, publisher, director, author...) and vocabulary tags (genre, label...)
are rows in `media_credit` / `media_tag` - **none of them is a column**.

## `anime`

TV anime, ONA/OVA/OAD/specials, and anime with `airing_type = "Movie"` that
are tracked as part of a season run. Not the same table as `anime_movies`.
Model: `Anime`. CHECKs: `ck_anime_release_date_jp_iso`,
`ck_anime_release_date_tw_iso`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `anime_name_en` / `_cn` / `_roman` / `_jp` / `_alt` | String | yes | | |
| `season_part` | String | yes | | "Season 2", "Part 1", "Season 2 Part 1"; filled from the names only as these (a name's "Cour 2" is stored "Part 2"). Parsed by `SEASON_PATTERN` / `PART_PATTERN`, which read a hand-typed "Cour 2" as Part 2; part of the duplicate key. |
| `airing_type` | String | yes | | ANIME_AIRING_TYPES |
| `airing_status` | String | yes | | AiringStatus |
| `is_main` | String | yes | | IS_MAIN (本傳/外傳/...) |
| `is_remake` | Boolean | no | `false` | Remake when true, Not remake when false; never worded "Original", which means an anime with no adaptation source. A column of its own beside `is_main`, which answers a different question. Never empty: a save sending `null` is a 422; a Sheets cell that is blank or unknown reads as `false`, and an older sheet's `original_or_remake` cell reads `Remake` as `true` and anything else as `false`. Part of the duplicate key. |
| `ep_previous` | Float | yes | | Episodes accumulated by prequels; **derived** by `derive_ep_previous_all_anime` after Fill/Replace. |
| `ep_total` | Float | yes | | |
| `ep_special` | String | yes | | Where a special sits among the episodes, as a label (`0`, `14.5`, `17.5A`) - a position, not a count. Canonical per `app/utils/ep_special.py`: a plain number is written in its shortest form (`17.0` -> `17`, `17.50` -> `17.5`), anything else kept as typed, trimmed, and a blank is NULL - on a create or full update, which also accepts a JSON number, and on a Sheets Pull, which reads an old numeric cell (`17.0`) the same way. Shown as written and compared by equality only (the duplicate key); nothing sorts it or does arithmetic on it. |
| `runtime_min` | Integer | yes | | Minutes per episode. Fill writes MAL's duration, 22 to 26 stored as 24 except on a `Movie` |
| `mal_rating` | Float | yes | | From Tenrai |
| `mal_rank` | String | yes | | From Tenrai |
| `anilist_rating` | Integer | yes | | AniList `averageScore`, keyed on `mal_id`. From AniList - see [external-sources/anilist.md](../external-sources/anilist.md) |
| `anilist_rank` | Integer | yes | | AniList all-time rated rank. Null is common - not every scored title has one |
| `anilist_popularity_rank` | Integer | yes | | AniList all-time popularity rank |
| `release_season` | String | yes | | `WIN`, `SPR`, `SUM` or `FAL` (RELEASE_SEASONS); no year - drives `seasonal`, with the year read from `release_date_jp` ([R06](../business-logic/R06-dates-and-seasons.md#an-animes-season-year)) |
| `release_date_jp` | String | yes | | Japanese airing; preferred (RELEASE_PRIORITY) and the one the season is read from |
| `release_date_tw` | String | yes | | Taiwanese airing. Fill writes MAL's date here too, except on an entry typed `Movie` |
| `broadcast_day` | String | yes | | WEEKDAYS |
| `broadcast_time` | Time | yes | | Postgres TIME, exchanged as `"HH:MM:SS"` |
| `mal_id` | Integer | yes | | Derived from `mal_link` by `apply_extract_mal_id_anime` |
| `mal_link` | String | yes | | |

Relationships: `franchise`, `series`. Virtual: `watch_next`,
`cum_ep_fin`, `cum_ep_total`, `display_name`, `names_dict`, credit/tag link
fields.

## `anime_movies`

Standalone anime films (sheet tab "Anime Movie"). Has **no** `series_id`.
Model: `AnimeMovies`. CHECKs: `ck_anime_movies_release_date_jp_iso`,
`ck_anime_movies_release_date_tw_iso`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `anime_movie_name_en` / `_cn` / `_roman` / `_jp` / `_alt` | String | yes | | |
| `release_status` | String | yes | | FILM_RELEASE_STATUSES (`Not Released` / `Released` / `Canceled`); `Not Released` on a new entry |
| `release_type` | String | no | `Cinema` | ANIME_MOVIE_RELEASE_TYPES (`Cinema` / `ONA` / `Other`; no CHECK - a required fixed choice, checked on change by the API). From MAL's type - `Movie` is `Cinema`, `ONA` is `ONA`, any other type `Other` - written by the Add form's MAL prefill, by Fill and by the single Replace, each only over a `Cinema`, since `Cinema` is the default; the bulk Replace never writes it ([external-sources/tenrai.md](../external-sources/tenrai.md#mapping-for-anime_movies--map_tenrai_to_anime_movie_data)). An ONA has one release date, held in both `release_date_jp` and `release_date_tw`: every create, update and patch keeps the two equal (`sync_ona_release_date` in `app/services/domain/anime_movie.py` - the date the write changed wins, otherwise JP) |
| `mal_rating` | Float | yes | | |
| `mal_rank` | String | yes | | |
| `anilist_rating` | Integer | yes | | From AniList, keyed on `mal_id` - see [external-sources/anilist.md](../external-sources/anilist.md) |
| `anilist_rank` | Integer | yes | | AniList all-time rated rank |
| `anilist_popularity_rank` | Integer | yes | | AniList all-time popularity rank |
| `length_min` | Integer | yes | | Runtime in minutes. Fill takes MAL's duration in whole minutes when blank |
| `release_date_jp` | String | yes | | Preferred release date (RELEASE_PRIORITY). An ONA's one date |
| `release_date_tw` | String | yes | | Equal to `release_date_jp` on an ONA |
| `mal_id` | Integer | yes | | |
| `mal_link` | String | yes | | |

Virtual: `watch_next`, `to_rewatch`, `display_name`, `names_dict`,
credit/tag link fields - `genre_main` / `genre_sub` / `label` among them, each
under its own key - including `distributor_tw`, the `publisher` credit under
anime's header, because the two tabs record the same fact.

## `movies`

Live-action and animated (non-anime) films. Model: `Movies`. CHECKs:
`ck_movies_release_date_usa_iso`, `ck_movies_release_date_tw_iso`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `movie_name_en` / `_cn` / `_alt` | String | yes | | Three names only |
| `release_status` | String | yes | | FILM_RELEASE_STATUSES (`Not Released` / `Released` / `Canceled`); `Not Released` on a new entry |
| `imdb_rating` | Float | yes | | From OMDb |
| `ratings_refreshed_at` | DateTime | yes | | When OMDb last answered for this movie (see below) |
| `movie_type` | String | yes | | MOVIE_TYPES (`Reality` / `Animation`) |
| `is_main` | String | yes | | IS_MAIN |
| `length_min` | Integer | yes | | |
| `release_date_usa` | String | yes | | |
| `release_date_tw` | String | yes | | Preferred for sorting (RELEASE_PRIORITY: tw, then usa) |
| `imdb_id` | String | yes | | Derived from `imdb_link` |
| `imdb_link` | String | yes | | |
| `type_slots` | JSONB | yes | | Which favourite 3×3 grid slot this row holds, as `{gridKey: 1..9}` - see [frontend/pages/statistics.md](../frontend/pages/statistics.md#statistics--statistics--completions--completions). One grid is keyed here, Movie - the favourite *movies*, which is a different grid from the favourite movie *franchises* that key "Movie" on `franchise`. |

Virtual: `watch_next`, `to_rewatch`, `display_name`, `director`,
`genre_main` / `genre_sub` / `label`, `original_source` (tag link fields; on a movie the
`original_source` field is labelled **Exclusive Source** everywhere it is shown, while
TV Show, Cartoon and H-Comic call it Original Source - the key, the sheet header and
the multi-value shape are the same on all four. `original_source` has no
`LEGACY_SHEET_COLUMN` entry for `movie`, so its response attribute is the
field key itself - see the response-attribute note under
[Virtual fields](virtual-fields.md#virtual-fields-on-media-entries)) and `sources`.

## `tv_shows`

Live-action / scripted TV. Model: `TVShows`. CHECK: `ck_tv_shows_release_date_iso`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `tv_name_en` / `_cn` / `_alt` | String | yes | | |
| `region` | String | yes | | TV_REGIONS |
| `season_part` | String | yes | | |
| `airing_type` | String | yes | `TV` | TV_SHOW_AIRING_TYPES (`TV`, `Special`) |
| `airing_status` | String | yes | | |
| `is_main` | String | yes | | |
| `ep_total` | Float | yes | | |
| `runtime_min` | Integer | yes | | Minutes per episode. Fill writes TMDB's: the season's most common episode runtime on the TV path; on a Special routed elsewhere, the film's or the episode's |
| `imdb_rating` | Float | yes | | On the TV path this season's own: the mean of its episodes' ratings (`season_rating` in `app/utils/omdb_utils.py`); on a Special TMDB calls a movie or an episode, that title's |
| `imdb_series_rating` | Float | yes | | The whole show's, every season of it alike; on a Special only when TMDB's Find calls it a show |
| `ratings_refreshed_at` | DateTime | yes | | When OMDb last answered for this entry (see below) |
| `release_date` | String | yes | | |
| `imdb_id` / `imdb_link` | String | yes | | |

Virtual: `watch_next`, `to_rewatch`, `display_name`,
`genre_main` / `genre_sub` / `label` (tag link fields under their own keys),
`source_official` (the response attribute for the `original_source` tag
field - `tv-show`'s sheet header, see the response-attribute
note under [Virtual fields](virtual-fields.md#virtual-fields-on-media-entries)).

## `cartoons`

Western animation. Model: `Cartoon`. CHECK: `ck_cartoons_release_date_iso`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `cartoon_name_en` / `_cn` / `_alt` | String | yes | | |
| `season_part` | String | yes | | |
| `airing_type` | String | yes | | CARTOON_AIRING_TYPES (`TV`, `Movie`, `Special`). Fill and Replace touch every airing type; a Special is routed by TMDB's Find |
| `airing_status` | String | yes | | |
| `is_main` | String | yes | | |
| `ep_total` | Float | yes | | |
| `runtime_min` | Integer | yes | | Minutes per episode - a film's runtime on a Movie cartoon. Fill writes TMDB's: the season's most common episode runtime on the TV path, the film's on the movie path, the episode's on the episode path |
| `imdb_rating` | Float | yes | | On the TV path this season's own (`season_rating` in `app/utils/omdb_utils.py`); on any other the title's - a film's, or an episode's |
| `imdb_series_rating` | Float | yes | | The whole show's on the TV path; empty on any other |
| `ratings_refreshed_at` | DateTime | yes | | When OMDb last answered for this entry (see below) |
| `release_date` | String | yes | | |
| `imdb_id` / `imdb_link` | String | yes | | |

Virtual: `watch_next`, `display_name`, `genre_main` / `genre_sub` / `label` (tag link
fields under their own keys), `source_official` (the response attribute for
the `original_source` tag field - `cartoon`'s sheet header too).

**`ratings_refreshed_at`** (on `movies`, `tv_shows` and `cartoons`) is the
time OMDb last answered for the entry, a naive Taipei timestamp like the
tables' `created_at` and `updated_at`. The movie, TV show and cartoon autofills
set it to `get_taipei_now()` whenever OMDb returned the entry's record - in
Fill and in Replace, and with `N/A` too, since the rating was asked for and
IMDb has none yet. On the TV path it is set only when the title and the
season listing both answered. NULL means never refreshed. It orders the
bulk Replace of the three types - oldest first, NULL before all - so a run
that the OMDb daily quota cuts short is resumed from the stalest ratings by
the next ([external-sources/tmdb-omdb.md](../external-sources/tmdb-omdb.md#bulk-replace-order)).
It is not shown in the UI and not accepted from a form. It travels in Backup
and Pull as a column of the Movies, TV Shows and Cartoons tabs, so a machine
that pulled keeps the same order instead of taking every entry for never
refreshed.
