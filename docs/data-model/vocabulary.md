# Vocabulary and configuration

Last verified: 2026-12-16

## `system_option`

One value in an open vocabulary (Tier 2). Only values **no code branches on**
live here. Model: `SystemOption` (`app/models/system.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `category` | String | no | | e.g. `Genre Main`, `Platform` (OPTION_CATEGORIES), indexed |
| `value` | String | no | | |
| `sort_order` | Integer | no | `0` (server default too) | |
| `remark` | Text | yes | | |
| `created_at` / `updated_at` | DateTime | yes | now | |

Index: `uq_system_option_value_normalised` UNIQUE (`category`,
`lower(btrim(value))`) - one value per category, ignoring case and surrounding
spaces, so `Netflix` and ` netflix` cannot both be values of one category. The
options routes check it first and answer a clash with a 400 (`This option
already exists.`); `SystemOption.value_matches` is the comparison every lookup
uses.

## `system_option_scope`

Which media types a value is offered in. A value with **no** scope rows is
offered everywhere. Scopes are admin-managed data; a tag write only widens a
value that is already scoped ([options/system-options.md](../options/system-options.md#tier-2-system-options)).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `option_id` | UUID | no | | FK `system_option` ON DELETE CASCADE, indexed |
| `scope` | String | no | | One of MEDIA_TYPE_KEYS |

Constraint: `uq_system_option_scope` UNIQUE (`option_id`, `scope`).

## `system_option_usage`

Which picker a `Platform` value is offered in — parallel to
`system_option_scope`, which answers "in which media types" this answers "for
what". A value with **no** usage rows serves every usage. Only `Platform`
values carry usage rows (`USAGE_CATEGORIES` in `app/utils/source_fields.py`);
the API refuses them on any other category. Model: `SystemOptionUsage`
(`app/models/system.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `option_id` | UUID | no | | FK `system_option` ON DELETE CASCADE, indexed |
| `usage` | String | no | | `watch` or `origin` |

Constraint: `uq_system_option_usage` UNIQUE (`option_id`, `usage`).

Exists because the `Platform` category serves two different questions with
one vocabulary: the `media_source` access rows ("where can I watch this")
*and* the `original_source` / `exclusive_source` tag fields ("where did this
first air / is it exclusive to"). Some values answer only one — Fox, ABC and
The CW are places a show first aired, never places to go and watch it now, and
that origin-only set keeps growing (NBC, CBS, AMC, FX for TV;
Nickelodeon, Adult Swim, Cartoon Network for cartoons). A value with `usage =
"origin"` is filtered out of every watch-source picker; a value with
`usage = "watch"` (or no rows at all) is offered normally. Backed up and
restored through the `System Option Usage` tab, like its
`system_option_scope` sibling, so a row set on one machine reaches the other.
See [google-sheets.md](../external-sources/google-sheets.md).

## `system_option_alias`

What an external source calls a vocabulary value - or that it calls
something the vocabulary deliberately does not take. The third sibling of
`system_option_scope` ("in which media types") and `system_option_usage`
("for what"): this one answers "what does MAL call it". Model:
`SystemOptionAlias` (`app/models/system.py`). The rules are
[systems/aliases.md](../systems/aliases.md).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `option_id` | UUID | yes | | FK `system_option` ON DELETE CASCADE, indexed. Set: a **mapped** alias, the source's value resolves to this option. NULL: a **block**, the value resolves to nothing on the row's types |
| `source` | String | no | | One of `ALIAS_ROW_SOURCES`: `all`, `igdb`, `mal`, `tmdb`. `all` names no source: the row is read for a value of every source, after that source's own rows. Which sources a row may name depends on its option's category (`ALIAS_CATEGORY_SOURCES`, [systems/aliases.md](../systems/aliases.md#sources-and-media-types-by-category)) |
| `value` | String | no | | The source's string, e.g. `Role-playing (RPG)` or `Fantasy`; stored trimmed |

Indexes: `uq_system_option_alias_normalised` UNIQUE (`option_id`, `source`,
`lower(btrim(value))`) - one mapped row per option, source and value, `all`
counting as a source of its own, so one option may carry `Action` for `all`
and for `mal`;
`uq_system_option_alias_blocked` UNIQUE (`source`, `lower(btrim(value))`)
WHERE `option_id IS NULL` - one block per source and value, since NULLs never
collide in the first index; `ix_system_option_alias_lookup` (`source`,
`lower(btrim(value))`). So one option cannot carry `RPG` and `rpg ` for one
source, and every lookup compares the same expression - through
`SystemOptionAlias.value_matches(value)` - so IGDB's `  Action ` finds a
stored `action`.

Exists because vocabulary values are stored in **Chinese** - that is what the
pickers show - while an external API speaks English. The English is a wire
format, resolved through this table on the way in by
`resolve_source_value(db, source, kind, value, media_type)`
(`app/services/domain/aliases.py`): of the value's rows covering the entry's
type, the source's own are the whole answer when there is any, and the `all`
rows are read only when there is none; of those, a block wins, otherwise
every mapped row whose option's category the value's kind may land in and
the type has a field for. A value may be blocked
on one type and mapped on another, never both on one type - every write that
could make it so is a 422.

**Unlike its two siblings, absence is not permissive.** A value with no scope
rows is offered everywhere; a source value with no alias row simply cannot be
resolved - it is pending review. Aliases ride on `SystemOptionCreate` /
`SystemOptionResponse` as `{source, value, media_types}` (the update path
diffs them by source and value, so a kept row keeps its id), blocks are
listed by `GET /api/aliases/blocked`, and both are backed up through the
`System Option Alias` tab, a block with a blank `option_id`.

## `system_option_alias_type`

The media types one alias row is limited to. Mirrors `system_option_scope`:
a row with none covers every type. Model: `SystemOptionAliasType`
(`app/models/system.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `alias_id` | Integer | no | | FK `system_option_alias.id` ON DELETE CASCADE, indexed |
| `media_type` | String | no | | One of `MEDIA_TYPE_KEYS` (hyphenated) |

Constraint: `uq_system_option_alias_type` UNIQUE (`alias_id`, `media_type`).
Travels as the `media_types` JSON-list cell of the `System Option Alias` tab,
not as a tab of its own: `alias_id` is minted per database.

## `source_value`

One genre, theme, mode or platform an external source returned for one
non-gated entry, recorded whether or not it resolves. A value no alias
resolves for the entry's type is **pending**, and the Alias Review page is a
view over these rows. Model: `SourceValue` (`app/models/system.py`); written
by `record_source_values` (`app/services/domain/aliases.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `media_id` | UUID | no | | FK `media.system_id` ON DELETE CASCADE, indexed |
| `media_type` | String | no | | The entry's own type, hyphenated; never a gated type |
| `source` | String | no | | One of `ALIAS_SOURCES`: `mal`, `tmdb`, `igdb` |
| `kind` | String | no | | One of `SOURCE_VALUE_KINDS`: `genre`, `theme`, `mode`, `platform` |
| `value` | String | no | | As the source spelled it the first time, trimmed |
| `first_seen_at` | DateTime | no | now (Taipei) | The fetch that first returned it |
| `last_seen_at` | DateTime | no | now (Taipei) | The latest fetch that returned it |

Indexes: `uq_source_value_normalised` UNIQUE (`media_id`, `source`, `kind`,
`lower(btrim(value))`); `ix_source_value_lookup` (`source`,
`lower(btrim(value))`). A later fetch bumps `last_seen_at`; a value it no
longer returns is kept. Fill deletes every row of a media entry once none of
its values is pending - each mapped or blocked for its type
(`clear_settled_source_values`, [systems/aliases.md](../systems/aliases.md#settled-values-are-cleared)) -
so the rows that stay are those of media entries with a value still waiting
on review, and of media entries fetched since the last Fill. Backed up and
restored through the `Source Value` tab, matched by its natural key.

## `system_configs`

Persistent key/value settings. Model: `SystemConfigs`. Holds announcements,
the per-media-type **form defaults** (`config_key =
"form_defaults:<media_type>"`, value = JSON blob; `app/routers/form_defaults.py`),
the **random picker defaults** (`config_key = "random_picker_defaults:<mode>"`,
value = JSON blob; `app/routers/random_picker_defaults.py`)
and the **exchange rates** the Statistics page converts game spend with
(`config_key = "fx_rates"`, value = `{base, as_of, rates}` as JSON;
`app/routers/fx_rates.py`). None has a table of its own.

The rates are one key rather than one per currency so that `as_of` cannot
drift out of sync with the numbers it describes. This table is a backed-up
sheet tab, which is what lets a rate entered on one machine reach the other.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `id` | Integer | no | autoincrement | PK |
| `config_key` | String | no | | UNIQUE, indexed |
| `config_value` | String | no | | |

## `seasonal`

One user's view of one airing season: their rating and their four counters,
rebuilt by `run_sync_anime` (`app/services/domain/seasonal.py`) from **that
user's** `user_media_list` rows. Model: `Seasonal`. Every `/api/seasonal` route that reads or writes these rows requires an account.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `user_id` | UUID | no | | PK part 1. FK `users.id` `ON DELETE CASCADE` (`fk_seasonal_user`) |
| `seasonal` | String | no | | PK part 2 - the season string (`anime.release_season`). Indexed on its own, and **not** unique on its own: two accounts hold the same season independently |
| `my_rating` | String | yes | | |
| `entry_planned` | Integer | no | `0` | |
| `entry_completed` | Integer | no | `0` | |
| `entry_watching` | Integer | no | `0` | |
| `entry_dropped` | Integer | no | `0` | |

Primary key `pk_seasonal` on `(user_id, seasonal)`: two users hold "WIN 2026"
independently. No timestamps.

## `external_api_usage`

The requests this database has made, per Taipei day, to an external source
with a daily quota. OMDb is the only source counted. Model: `ExternalApiUsage`
(`app/models/external_api_usage.py`); written only by
`app/services/integrations/api_usage.py`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `source` | String | no | | PK part 1 - the source's name, `OMDb` |
| `day` | Date | no | | PK part 2 - the Taipei day (`get_taipei_now().date()`) |
| `count` | Integer | no | `0` (server default) | Requests claimed that day, retries included |
| `spent` | Boolean | no | `false` (server default) | The source itself said the day's quota is spent (OMDb's `401` with `Request limit reached!`) |

Primary key `external_api_usage_pkey` on `(source, day)`. A request is claimed
before it is made, by one `INSERT … ON CONFLICT … DO UPDATE` that adds one only
while the day is neither `spent` nor at the limit (`OMDB_DAILY_LIMIT`, 1000),
and the claim commits in a transaction of its own, so an entry the runner rolls
back never un-counts a request OMDb already counted. A new day starts a new row;
old rows are kept and nothing reads them. The full rule is
[external-sources/tmdb-omdb.md](../external-sources/tmdb-omdb.md#omdbs-daily-quota).

**Not backed up.** The table is per-machine state: it is not a sheet tab, so
Backup never writes it and Pull never restores it, and each database counts
only its own requests. The box and the development machines may share one OMDb
key, so the count is a lower bound on what the key has spent; OMDb's own
`Request limit reached!` answer is the real stop.

## `mal_unmatched_name`

A studio, author or illustrator a MAL fetch named that matched no studio or
person, or several by name, held for the MAL names not matched review instead
of being created ([D2](../business-logic/D2-will-create-reviewable-results.md#mal-names-not-matched)).
Model: `MalUnmatchedName` (`app/models/mal_unmatched_name.py`); written only by
`app/services/domain/mal_unmatched.py`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | `uuid4` | PK |
| `media_id` | UUID | no | | FK `media.system_id`, `ON DELETE CASCADE`; indexed |
| `role` | String | no | | The credit role fetched for: `studio`, `author` or `illustrator` |
| `kind` | String | no | | `none` (nothing matched) or `several` (several rows matched); check `ck_mal_unmatched_name_kind` |
| `mal_id` | Integer | yes | | MAL's id for the studio or person |
| `mal_name` | String | no | | MAL's spelling, as MAL writes it (`Oda, Eiichiro` for a person) |
| `mal_link` | String | yes | | MAL's page for the studio or person |
| `candidate_ids` | JSONB | yes | | `several` only: the matching rows' `system_id`s, as strings |
| `created_at` | DateTime | no | `get_taipei_now` | |

Unique `uq_mal_unmatched_name` on `(media_id, role, mal_name)`: holding a name
again updates its row. **Not backed up**: local to the machine like
`external_api_usage`, not a sheet tab; the next Fill holds again whatever is
still unmatched.

---
