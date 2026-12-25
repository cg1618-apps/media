# API: constants, options and aliases

Last verified: 2026-12-25

## Constants — `/api/constants`

Read-only. Serves the Tier 1 closed enums from `app/utils/constants.py` (and
`ITEM_IMPORTANCE` from `order.py`), so the frontend keeps no copy of its own.
`docs/options.md` documents what each value means; this endpoint serves them.

| Method | Path             | Auth   | Description                                                                 |
| ------ | ---------------- | ------ | --------------------------------------------------------------------------- |
| `GET`  | `/`              | Public | Every Tier 1 enum as `{snake_case_field_name: [values...]}`.                 |
| `GET`  | `/external-apis` | `manage.options` | Which external API writes which field, and whether it fills or replaces it.  |

Keys served: `watching_status`, `reading_status`, `airing_status`,
`film_release_status`, `anime_movie_release_type`,
`anime_airing_type`, `cartoon_airing_type`, `tv_show_airing_type`, `franchise_type`,
`franchise_expectation`, `my_rating`, `gender`, `person_gender`, `content_rating` (`["normal", "borderline", "unrestricted"]`, narrowest first), `content_rating_label` (`["Normal", "Borderline (15+)", "Unrestricted (18+)"]`, in `content_rating`'s order), `character_role`, `is_main`, `game_is_main`, `movie_type`, `tv_region`,
`manga_region`, `book_region`, `book_type`, `comic_type`,
`playing_status`, `game_type`, `completion_level`, `game_completion_flag`,
`game_achievement_flag`, `game_release_status`, `game_storefront`,
`game_ownership`, `game_copy_format`, `game_acquisition`,
`manga_serialization_status`, `book_serialization_status`,
`h_comic_serialization_status`, `day_of_week`,
`music_status`, `music_type_status`, `order_importance`, `h_comic_region`,
`h_comic_originality`, `h_comic_animation_status`, `h_comic_usefulness`,
`hentai_source_material`, `h_game_playstyle`, `h_game_language_availability`,
`h_game_audio_availability`, `h_game_h_presentation`, `h_game_art_style`,
`h_game_h_art_style`, `h_game_platform`,
`person_role`, `media_type`, `option_categories`, `tag_categories`,
`common_option_categories`, `request_kind`, `request_status`.

**Viewer-scoped on the gated types**
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#what-a-narrow-session-is-not-told)):

- A key that serves gated types only (`TYPE_ONLY_VOCABULARIES`) is served while at least one of its types is seeable: `h_comic_originality` serves h-comic and hentai, `h_comic_usefulness` h-comic, h-game and hentai, `hentai_source_material` hentai alone, the seven `h_game_*` keys h-game alone, the other two `h_comic_*` keys h-comic alone.
- `franchise_type` includes `H-Comic`, `H-Game` or `Hentai`, and `media_type` includes `h-comic`, `h-game` or `hentai`, only for a session that can see that type.
- For anyone else the type's person roles (`club`) are left out, and the categories serving gated types only (the H Genre categories, once no type they serve is seeable, and `H Game Genre` and `H Game Theme` with h-game) are left out of `option_categories` and `tag_categories`.

**For the admin forms:**

- `person_role` is derived from `CREDIT_ROLES` in `app/utils/credit_roles.py`.
- `media_type` is the hyphenated `MEDIA_TABLES` keys the option scope picker offers, which are also what a `person_role` scope holds (`GET /api/person/role-scopes` says which of these keys each role may use).
- `option_categories` is `OPTION_CATEGORIES`, the Tier 2 category **names** a tag field reads (never their values, which stay on `GET /api/options`). The Options form needs the declared names because it otherwise derives its category list from the options already stored, and so could not offer a category with no values yet — the state every new tag field starts in.
- `tag_categories` is the subset of those categories the Add / Modify / Delete pages group under their Tags sub-tab. The split is navigation only.
- `common_option_categories` (`COMMON_OPTION_CATEGORIES`) is the suggestion-only subset - every category the note registry suggests from, `Guide Source`, `Needs Work Note` and `Country` - grouped under their Common Options sub-tab. A common option category also decides its values' scope on `POST` and `PUT /api/options` (`COMMON_OPTION_SCOPES`).

`franchise_type` and `anime_airing_type` are served from the `FRANCHISE_TYPES` /
`ANIME_AIRING_TYPES` tuples rather than the `FranchiseType` / `AnimeAiringType`
Python `Enum` classes, because the frontend dropdown has diverged from those
enums — see [options.md](../options.md#known-discrepancies).

### `GET /api/constants/external-apis`

Behind `manage.options` (`require_manage_options`), unlike the enum list
above — the key the Note pages ask, held by the `admin` and `super` roles: it
is an inventory of the integrations
rather than a vocabulary a form needs, and it names the environment variable
behind each service. Read-only in the strong sense — every rule it reports is a
property of the code in `app/services/domain/autofill.py`, so there is nothing
here an admin could edit that would change what a Fill run does. Rendered by
the **External APIs** admin page (`/external-apis`).

Served from `EXTERNAL_APIS` in `app/services/integrations/catalog.py`. Body:

| Key | What it holds |
|---|---|
| `services` | One row per API — `key`, `label`, `base_url`, `auth` (the env var), `rate_limit` (with OMDb's daily quota, Comic Vine's hourly budget and Steam's storefront window, and what each does when spent), `docs_anchor`, and `feeds`, the media keys it supplies. |
| `media` | One row per `PIPELINES` key the viewer may see - a gated type the session cannot see has no row ([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#what-a-narrow-session-is-not-told)): `keyed_by` (the column the lookup runs on), `combination` (`single` / `merged` / `as-needed` / `either-or`), `requests_per_entry`, `note`, and a `sources` list of `{source, label, writes}`. Each write is `{field, target, rule, note}`. |
| `rules`, `targets`, `combinations` | The vocabularies the three fields above draw on, each with a description, so the page needs no second copy. |
| `when_asked` | `{key, description}` rows, one per action that asks a source: a save, Autofill & update, Fill, Replace and Download missing covers. |
| `key_missing_behaviour` | One sentence: a missing key is never fatal, and the source is reported as unavailable. |

**`services`**

- Viewer-scoped like `media`: a gated type the session cannot see is dropped from every service's `feeds`, and a service that feeds hidden types only (DLsite) has no row.

A write's `rule` is the answer to "filled or replaced":

- `fill-only` — written only into an empty column, by Fill and Replace alike
- `overwrite` — rewritten by Replace, written only when empty by Fill
- `conditional` — fill-only behind a further gate
- `if-absent` — a credit or source row added only when none exists
- `if-empty` — an image downloaded only when there is none
- `alias-tag` — a tag resolved through the alias layer, written by Fill and Replace alike only to an entry whose tag fields are all empty
- `never` — mapped but deliberately not stored

Only `overwrite` can change something already there, and ten
fields carry it: the ratings and ranks `mal_rating`, `mal_rank`,
`imdb_rating`, `imdb_series_rating`, `anilist_rating`, `anilist_rank` and
`anilist_popularity_rank`; the game `metacritic_score`; and the two
personal-progress columns `hours_played` and `achievements_earned` (which
carry extra guards on top — see [external-sources/steam.md](../external-sources/steam.md)).

Each `media` row also carries `in_fill_all`, `has_bulk_replace`, `fill_only`
and `budget_limited`. Those four are **read off `PIPELINES` at request time**,
never declared in the catalog, so flipping a flag on a spec changes the page
without anyone editing this inventory.

---

## Options — `/api/options`

Tier 2 open vocabularies (`system_option` / `system_option_scope` /
`system_option_usage` / `system_option_alias`).

| Method   | Path           | Auth   | Description                                                                     |
| -------- | -------------- | ------ | ---------------------------------------------------------------------------------- |
| `GET`    | `/`            | Public | List all system options across all categories. `?scope=` filters to values with no scope rows or a matching one. `?limit=&offset=` paginate. |
| `GET`    | `/{category}`  | Public | List options for a specific category (e.g. `"Genre Main"`, `"Comic Imprint"`). Same `?scope=` filter. |
| `GET` | `/entity-records` | `manage.options` | System Options' Entities table: one row per record kind, in page order - `[{record, table, role, scopes, count}]`. |
| `POST`   | `/`            | `manage.catalog` | Add a new option. Body: `SystemOptionCreate` (`{category, value, sort_order, remark, scopes: [...], usages: [...], aliases: [{source, value, media_types}, ...]}`). 400 (`This option already exists.`) if the category already holds the value, ignoring case and surrounding spaces (`uq_system_option_value_normalised`). A value in a common option category (`COMMON_OPTION_SCOPES`, [options/kinds.md](../options/kinds.md#common-option-scopes)) takes its category's scope and the body's `scopes` are ignored. |
| `PUT` | `/{option_id}` | `manage.catalog` | Update an existing option by UUID `system_id`. Body: `SystemOptionCreate`. |
| `POST` | `/{option_id}/move` | `manage.catalog` | Move a tag value to another category with its media entries. Body: `{category, preview}`. |
| `DELETE` | `/{option_id}` | `manage.catalog` | Delete an option by UUID. Cascades its `system_option_scope`, `system_option_alias`, `media_tag` and `character_tag` rows. Not recorded in Data History.                  |

**`GET /entity-records`**

- System Options' Entities table: one row per record kind, in page order - `[{record, table, role, scopes, count}]`: Studio, Publisher, each person role (`table: "person"`, `role` its key, `count` distinct people), Character.
- `record` is the `CREDIT_ROLES` label, `scopes` the media types it is credited or cast in (a person role's legal scopes); a hidden gated type is left out of `scopes`, and a role that exists only for one (`club`) has no row.
- No record's name.
- The same tally as `/api/person/role-counts` and the studio, publisher and character lists, counted as the viewer may see them (`app/services/domain/credit_counts.py`), behind the page's own key, because the admin reaches `/options` holding none of the entity view keys.
- Declared before `/{category}`.

**`PUT /{option_id}`**

- Body: `SystemOptionCreate`; replaces the option's scope, usage **and alias** rows wholesale — a body omitting a list deletes it.
- Alias rows are diffed rather than re-inserted: a row whose `(source, value ignoring case)` is still in the body keeps its id - and the provenance of every tag it gave - and takes the body's spelling and types (`sync_option_aliases`).
- A value in a common option category keeps the scope rows it has and the body's `scopes` are ignored; one moved into such a category from another takes the category's scope.
- 400 (`This exact option already exists.`) when another value of the category is the same, ignoring case and surrounding spaces; the option's own value may be respelled (`Action` → `ACTION`).

- 422 when `category` differs from a movable tag value's own: that is `/move`'s.

**`POST /{option_id}/move`** ([the rules](../systems/credits-and-tags/moving-values.md))

- `preview: true` writes nothing and answers the same shape: `{option, merged, stays, entries, entries_staying, aliases_lost: [{source, value, media_types}]}`. `option` is the one holding the value in the target afterwards; on a preview that merges with nothing, the one being moved.
- 404 on a missing or hidden value. 422 on a category outside the value's group, on NSFW, 輕微色情 and 擦邊肉番 into or out of Label, and when nothing of the target's types has the value.

**Hidden values.** An option is a shared record
([authorization/shared-and-gated.md](../authorization/shared-and-gated.md#shared-records)): both reads leave out a
value every `media_tag` row of which is on a label-hidden entry, and a value
scoped only to gated types the viewer cannot see. A value used nowhere and
scoped to no gated type stays. A `?scope=` naming a gated type the viewer
cannot see answers `[]`, and a visible value's `scopes` omit such types. `PUT`
and `DELETE` on a hidden value answer 404, and `PUT` keeps the scope rows the
editor cannot see.

**Response model:** `SystemOptionResponse` (`{system_id, category, value, sort_order, remark, scopes: [str, ...], usages: [str, ...], aliases: [{source, value, media_types: [str, ...]}, ...], family, move_targets: [str, ...]}`). An alias's `media_types` are the types it is limited to, `[]` for every type; a block has no option and is not among any option's aliases (`GET /api/aliases/blocked` lists them). `family` is read-only and derived, never stored: on a `Game Platform` console it names the console's family (`Nintendo` on `Switch`), and it is null on a family and on every other category - see [Game Platform: families and consoles](../options/game-platforms.md#game-platform-families-and-consoles). A body sending it back is ignored. `move_targets`, derived too, is the categories `/move` takes for the value, `[]` when it does not move.

**Validation.** An unknown value in any of the three lists is a 422 naming
what was expected, and all three drop duplicates (aliases on the
`(source, value)` pair).

- `scopes` must be `MEDIA_TYPE_KEYS`.
- `usages` must be `OPTION_USAGES`, and a non-empty list is refused unless `category` is in `USAGE_CATEGORIES` (`Platform` alone).
- Each alias `source` must be `ALIAS_ROW_SOURCES` (`app/utils/source_fields.py` — `all`, `igdb`, `mal`, `tmdb`) and each alias `media_types` entry a `MEDIA_TYPE_KEYS` key (kept once each, in key order).
- A non-empty `aliases` list is rejected unless `category` is in `ALIAS_CATEGORIES`, the categories a source value resolves into; the category itself saves fine, only its alias rows are refused. `H Game Genre`, `H Game Theme` and every category not in the table below are refused.
- An alias covering a type its value is blocked on (every type, when it names none) is a 422 naming the value and the types: a value cannot be blocked and mapped on one type ([systems/aliases/review.md](../systems/aliases/review.md#block)).
- Alias values are trimmed, and two of one source that differ only in case are a 422 naming both (`Aliases 'RPG' and 'rpg' for igdb differ only in case`).

The category narrows an alias's source and types (`ALIAS_CATEGORY_SOURCES`,
`alias_media_types`). Anything else is a 422 naming the category, what it takes
and what was sent (`Genre Main aliases take the sources all, mal, tmdb; not
igdb.`):

| Category | Sources | Types |
| --- | --- | --- |
| `Genre Main`, `Genre Sub` | `all`, `mal`, `tmdb` | any but `game` |
| `Label` | all four | any ungated type |
| `Game Genre`, `Game Theme`, `Game Mode`, `Game Platform` | `igdb` | `game`; none is the editor's choice |

There is no per-alias endpoint: a single row is removed by `PUT`ting the option
without it.

---

## Alias Review — `/api/aliases`

`app/routers/aliases.py`: the Alias Review page (`/alias-review`), its nav
badge and the Blocked values section of the alias editor. Every route asks
**`manage.options`** (super and the admin). The rules are
[systems/aliases.md](../systems/aliases.md); the work is
`app/services/domain/alias_review.py`.

| Method | Path | Auth | Description |
| ------ | ---- | ---- | ----------- |
| `GET` | `/pending` | `manage.options` | Every pending source value, one group per `(source, kind, value ignoring case)`. |
| `GET` | `/pending/count` | `manage.options` | `{count}` - the number of pending groups, for the nav badge. |
| `GET` | `/blocked` | `manage.options` | Every block: `[{id, source, value, media_types}]`, by source then value. |
| `POST` | `/map` | `manage.options` | Body `{source, kind, value, option_ids: [uuid, ...], media_types: [...], preview}`. Aliases the value to each option, limited to `media_types` (`[]` = every type); adds the tagged entries' types to an option's scope where it names others; tags every recorded entry the alias reaches, beside what it holds. |
| `POST` | `/new-option` | `manage.options` | Body `{source, kind, value, category, option_value, media_types, preview}`. Creates `option_value` in `category`, scoped to the types of the recorded entries it will tag, then does what `/map` does. |
| `POST` | `/block` | `manage.options` | Body `{source, value, media_types, preview}`, at least one type. Removes every tag the value's aliases gave to entries of those types, takes the types off each mapped alias of the value (deleting one left covering nothing), and adds them to the value's block row. |
| `POST` | `/unblock` | `manage.options` | Body `{source, value, media_types}`. Takes the types off the value's block, deleting the row when none is left. Answers `{source, value, media_types}` - the types still blocked. |

**`GET /pending`**

- Every pending source value, one group per `(source, kind, value ignoring case)`: `[{source, kind, value, entry_count, last_seen_at, media_types, blocked_types, entries: [{media_id, media_type, display_name, nav_path}]}]`.
- `value` is the most common recorded spelling; `entries` and `media_types` are the entries and types the value is pending on; `blocked_types` the types it is blocked on.
- Ordered by source, kind, most entries first.
- Gated types never appear.

**Preview.** `/map`, `/new-option` and `/block` with `"preview": true` write
nothing and answer what the action would do; without it they do it and answer
the same shape: `ReviewResult` (`{source, value, kind, media_types, options:
[{option_id, category, value}], new_option_scopes, scope_additions:
[{option_id, category, value, media_types}], alias_changes: [{alias_id,
category, option_value, from_types, to_types, deleted}], entries, tags_added,
tags_removed}`). `kind` is null on a block, which is per value, not per kind.

`source` is any of `ALIAS_ROW_SOURCES`, `all` included. A `/map` or
`/new-option` with `all` tags the media entries that recorded the value under
any source, except one whose own source has an alias row or a block of the
value covering its type; a `/block` or `/unblock` with `all` writes the
value's All block.

**Refusals** are 422 with the reason as `detail`: an unknown source, kind or
media type (gated types are not among them); a blank value; no option or a
missing one; an option category the kind may not land in (a `mode` only in
Game Mode, a `platform` only in Game Platform, a `genre` or `theme` in the
other alias categories); a source or media type the option's category does
not take, as the option form refuses it (`Game Genre aliases take the sources
igdb; not mal.`); a category that carries no aliases; a `/new-option`
value the category already holds, ignoring case; a `/map` or `/new-option`
covering a type the value is blocked on; a `/block` with no type; an
`/unblock` of a value that is not blocked.
