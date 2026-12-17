# Grouping tiers

Last verified: 2026-12-16

## `collection`

Optional umbrella above Franchise: several distinct franchises sharing an IP
or creator ("Marvel" over MCU / X-Men / Spider-Man; "Type-Moon" over Fate /
Tsukihime). Deliberately inert - no derivation, no duplicate detection, no
stats. Model: `Collection` (`app/models/collection.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `public_id` | Integer | no | `collection_public_id_seq` | The short id in the detail-page URL - see **Public id** under [Conventions](../data-model.md#conventions-shared-by-every-table) |
| `collection_name_en` | String | yes | | |
| `collection_name_cn` | String | yes | | Leads `display_name` (the display order) |
| `collection_name_roman` | String | yes | | |
| `collection_name_jp` | String | yes | | |
| `collection_name_alt` | String | yes | | |
| `cover_franchise_id` | UUID | yes | | FK `franchise.system_id` ON DELETE SET NULL. The cover is chosen by pointing at one member franchise; the image is resolved through that franchise's cover logic. Declared with `use_alter` (constraint `fk_collection_cover_franchise_id`) to break the collection ↔ franchise FK cycle. |
| `no_built_in_orders` | Boolean | yes | `False` | Suppresses the generated Release Order for umbrellas like 迪士尼 that group unrelated standalone works. |
| `alone_reviewed_franchise_id` | UUID | yes | | The `franchise.system_id` of the lone franchise that was reviewed and kept on the Control Center's Single-Entry Groups. The collection is listed again whenever its one franchise is any other id. No FK, like franchise's `alone_reviewed_media_id`: a stale id matches nothing. Travels on the Collection sheet tab ([google-sheets.md](../external-sources/google-sheets.md)). |
| `created_at` / `updated_at` | DateTime | yes | now | |

Relationships: `franchises` (Franchise.collection_id), `cover_franchise`.
Virtual: `display_name`, `content_labels` (its own rows in
[`collection_content_label`](content-labels.md#collection_content_label)), and the viewer's own `my_rating` and
`collection_expectation` (from [`user_rating`](personal-data.md#user_rating)).

## `franchise`

Top-level grouping. Every media entry belongs to one (auto-created when
missing). Model: `Franchise` (`app/models/franchise.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `public_id` | Integer | no | `franchise_public_id_seq` | The short id in the detail-page URL - see **Public id** under [Conventions](../data-model.md#conventions-shared-by-every-table) |
| `franchise_type` | String | yes | | One of FRANCHISE_TYPES / `FranchiseType` (the two lists differ - see [options.md](../options.md#known-discrepancies)). May hold a comma-separated list; duplicate detection compares on each token. Every type in the list must belong to one family (`FRANCHISE_FAMILY_FOR_TYPE`: `H-Comic`, `Hentai` and `H-Game` are the `restricted` family, everything else is mainstream; the family is code, never stored) - a mixed list is refused (422) by the franchise endpoints. See [entry-types.md](../entry-types.md#franchise-families-franchise_family_for_type-apputilsconstantspy). |
| `franchise_name_en` / `_cn` / `_roman` / `_jp` / `_alt` | String | yes | | Name variants; CN leads `display_name` (the display order). |
| `collection_id` | UUID | yes | | FK `collection.system_id` ON DELETE SET NULL, indexed. Declared here (not at the end) so it lands as sheet column J. |
| `cover_entry_id` | UUID | yes | | Any entry UUID of any type; no FK (six tables). |
| `type_covers` | JSONB | yes | | Per-franchise-type cover choice (dict), keyed by the franchise type (`Anime`, `Manga`, `Book`, ...). |
| `type_slots` | JSONB | yes | | Which favourite 3×3 grid slot this row holds, as `{gridKey: 1..9}` - see [frontend/pages/statistics.md](../frontend/pages/statistics.md#statistics--statistics--completions--completions). Six grids are keyed here (ACG, Novel, Movie, TV, Cartoon, Game); `ACG` is the favourite AniManga franchises grid's key, which holds `Anime` and `Manga` franchises, and `Novel` is the favourite book franchises grid's key, which holds `Book` franchises - each key keeps its stored spelling. |
| `note_section_marks` | JSONB | yes | NULL | The note sections marked Not needed, and only those: `{"lore": "not_needed"}`. `NULL` when none is. The detail page leaves a marked section out for every viewer; written by the media entry's save as `not_needed_sections` - see [systems/notes/groups.md](../systems/notes/groups.md#not-needed-sections). Backup and Pull carry it as a column of the Game tab |
| `size_group_derived` | JSONB | yes | | Size bucket per media type, e.g. `{"anime": "24ep", "tv-show": "2season"}`. Written by Calculate, rewritten freely. |
| `size_group_manual` | JSONB | yes | | Same shape, written by the admin, never touched by Calculate. Manual key wins (`app/services/domain/size_group.py`). |
| `created_at` / `updated_at` | DateTime | yes | now | |
| `alone_reviewed_media_id` | UUID | yes | | The `media.system_id` of the lone media entry that was reviewed and kept on the Control Center's Single-Entry Groups. The franchise is listed again whenever its one media entry is any other id. No FK, like `cover_entry_id`: a stale id matches nothing (see [notes/decisions/2026-10-04-single-entry-groups-remember-the-reviewed-entry.md](../notes/decisions/2026-10-04-single-entry-groups-remember-the-reviewed-entry.md)). |

Relationships: `series`, `collection`, `animes`. Virtual:
`display_name`, `content_labels` (its own rows in
[`franchise_content_label`](content-labels.md#franchise_content_label)), and the viewer's own `my_rating` and `franchise_expectation`
(from [`user_rating`](personal-data.md#user_rating)).

## `franchise_relation`

One side of a relation between two franchises - the [`company_relation`](companies.md#company_relation)
design on franchises, which relate to franchises only. Model: `FranchiseRelation` (`app/models/franchise.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `franchise_id` | UUID | no | | FK `franchise.system_id` ON DELETE CASCADE, indexed - the franchise whose page lists the relation |
| `related_franchise_id` | UUID | no | | FK `franchise.system_id` ON DELETE CASCADE, indexed - the franchise listed there |
| `remark` | Text | yes | | What `franchise_id`'s page says beside `related_franchise_id`; null when that side gives none |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: `uq_franchise_relation` UNIQUE (`franchise_id`,
`related_franchise_id`) and `ck_franchise_relation_not_self`. A relation is
the pair (A, B) and (B, A); `FRANCHISE_RELATIONS` in
`app/services/domain/peer_relation.py` is the only writer and keeps the pair
whole, with the same rules as studios. Not `media_relation`: that links
entries with a typed kind, this links whole franchises with free words per
side. A relation never makes a hidden franchise visible
([authorization.md](../authorization.md)).

## `series`

Intermediate grouping between a franchise and its entries. Mirrors
Franchise's shape without a type or a collection; a series is **never
auto-created** (a franchise is just the top of the tree, a series is a
deliberate grouping). Model: `Series` (`app/models/franchise.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `public_id` | Integer | no | `series_public_id_seq` | The short id in the detail-page URL - see **Public id** under [Conventions](../data-model.md#conventions-shared-by-every-table) |
| `franchise_id` | UUID | yes | | FK `franchise.system_id` ON DELETE SET NULL |
| `series_name_en` / `_cn` / `_roman` / `_jp` / `_alt` | String | yes | | The hierarchy resolver looks a series up by `en`, `cn` and `alt` only (`SERIES_NAME_COLUMNS`). |
| `cover_entry_id` | UUID | yes | | Any entry UUID, any type; no FK. |
| `type_slots` | JSONB | yes | | Which favourite 3×3 grid slot this row holds, as `{gridKey: 1..9}` - see [frontend/pages/statistics.md](../frontend/pages/statistics.md#statistics--statistics--completions--completions). One grid is keyed here, Comic. There is no `type_covers` beside it: a series has no types, so `cover_entry_id` says everything a per-type map would. |
| `size_group_derived` / `size_group_manual` | JSONB | yes | | As on franchise. |
| `created_at` / `updated_at` | DateTime | yes | now | |
| `alone_reviewed_media_id` | UUID | yes | | As on franchise: the reviewed lone entry of a single-entry series. No FK. |

Relationships: `franchise`, `animes`. Virtual: `display_name`,
`names_dict`, `content_labels` (its own rows in
[`series_content_label`](content-labels.md#series_content_label)), and the viewer's own `my_rating` and `series_expectation` (from
[`user_rating`](personal-data.md#user_rating)).

## `series_relation`

One side of a relation between two series - the
[`franchise_relation`](#franchise_relation) design one tier down: a series
relates to series only. Model: `SeriesRelation` (`app/models/franchise.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `series_id` | UUID | no | | FK `series.system_id` ON DELETE CASCADE, indexed - the series whose page lists the relation |
| `related_series_id` | UUID | no | | FK `series.system_id` ON DELETE CASCADE, indexed - the series listed there |
| `remark` | Text | yes | | What `series_id`'s page says beside `related_series_id`; null when that side gives none |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: `uq_series_relation` UNIQUE (`series_id`, `related_series_id`)
and `ck_series_relation_not_self`. A relation is the pair (A, B) and (B, A);
`SERIES_RELATIONS` in `app/services/domain/peer_relation.py` is the only
writer and keeps the pair whole, with the same rules as franchises. Not
`media_relation`: that links entries with a typed kind, this links whole
series with free words per side. A relation never makes a hidden series
visible ([authorization.md](../authorization.md)).

---
