# Data model: credits, tags and sources

Last verified: 2026-12-16

## `media_credit`

One person, studio **or** publisher credited on one media entry. Model:
`MediaCredit` (`app/models/media_credit.py`). This is where every credit
lives; the entry tables carry no credit columns. The target axis is three
columns wide - `person_id`, `studio_id`, `publisher_id` - exactly one of which
is set.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `media_id` | UUID | no | | FK `media.system_id` ON DELETE CASCADE - see [Tables that hang off an entry or a group](../data-model.md#tables-that-hang-off-an-entry-or-a-group) |
| `role` | String | no | | One of CREDIT_ROLE_KEYS, indexed |
| `person_id` | UUID | yes | | FK `person.system_id` ON DELETE CASCADE |
| `studio_id` | UUID | yes | | FK `studio.system_id` ON DELETE CASCADE |
| `publisher_id` | UUID | yes | | FK `publisher.system_id` ON DELETE CASCADE, indexed |
| `position` | Integer | no | `0` (server default too) | Order of the names within one role on the media entry |
| `remark` | Text | yes | | |
| `created_at` | DateTime | yes | now | No `updated_at` |

Constraints: `ck_media_credit_one_target` CHECK `num_nonnulls(person_id,
studio_id, publisher_id) = 1` - exactly one target, so a row naming both a
studio and a publisher has no single meaning and is rejected;
`uq_media_credit_row` UNIQUE (`media_id`, `role`, `person_id`, `studio_id`,
`publisher_id`) NULLS NOT DISTINCT - NULLS NOT DISTINCT is load-bearing,
because two of the three target columns are NULL on every row and Postgres
would otherwise let the same person hold the same role on the same entry
twice; index `ix_media_credit_entry` (`media_id`).

## `media_tag`

One `system_option` value attached to one media entry. Keyed by **field**
rather than category because one category can back several fields.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `media_id` | UUID | no | | FK `media.system_id` ON DELETE CASCADE - see [Tables that hang off an entry or a group](../data-model.md#tables-that-hang-off-an-entry-or-a-group) |
| `field` | String | no | | One of TAG_FIELD_KEYS, indexed. The field fixes the category the option comes from (`TagField.category`) and so the vocabulary: an h-game's genre is `h_game_genre` on an `H Game Genre` value, a game's is `game_genre` on a `Game Genre` one, and no field serves both |
| `option_id` | UUID | no | | FK `system_option.system_id` ON DELETE CASCADE, indexed |
| `position` | Integer | no | `0` | |
| `created_at` | DateTime | yes | now | |
| `alias_id` | Integer | yes | | FK `system_option_alias.id` ON DELETE SET NULL, indexed. The alias that added the tag when a source value resolved to it; NULL is a tag no alias gave - set by hand, or written by Pull. `replace_tags` keeps it on every option a rewrite of the field keeps. Blocking a value removes only the tags its aliases gave ([systems/aliases.md](../systems/aliases.md#provenance)) |

Constraints: `uq_media_tag_row` UNIQUE (`media_id`, `field`, `option_id`);
index `ix_media_tag_entry` (`media_id`).

## `media_source`

Where one media entry can be watched, read, played or looked up, and a
game's or an h-game's guides and notes. Shaped like
`media_credit`: one row per named thing attached to an entry, through a real
`media_id` foreign key (see
[Tables that hang off an entry or a group](../data-model.md#tables-that-hang-off-an-entry-or-a-group)).
Model: `MediaSource` (`app/models/media_source.py`).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, indexed |
| `media_id` | UUID | no | | FK `media.system_id` ON DELETE CASCADE - see [Tables that hang off an entry or a group](../data-model.md#tables-that-hang-off-an-entry-or-a-group) |
| `kind` | String | no | | `access` (somewhere to watch/read), `reference` (somewhere to read *about* it — a wiki, a database) or `guide` (Guides and Notes — on a game or an h-game only, `GUIDE_SOURCE_TYPES` in `app/utils/source_fields.py`), indexed. A `main` row draws from the kind's own vocabulary (`category_for_kind`): `Platform` (`Serialization Platform` on manga and book), `Reference Source`. A `guide` row is never `main`: its name is free text, and `Guide Source` only suggests names |
| `bucket` | String | no | | `main` (vocabulary platform, via `option_id`), `other` (free-form, shown to every viewer), or `restricted` (free-form, gated by field group `sources_restricted`), indexed |
| `option_id` | UUID | yes | | FK `system_option.system_id` ON DELETE CASCADE, indexed. Set on `main` rows only |
| `name` | String | yes | | Free text. Set on `other` / `restricted` rows only |
| `available` | Boolean | yes | | Tristate — `True` available, `False` not, NULL unknown. Meaningful only on `main` `access` rows; NULL on every `reference` row and every free-form row |
| `url` | String | yes | | |
| `position` | Integer | no | `0` (server default too) | `main` rows render in the pointed-at option's `sort_order` instead and never carry a meaningful `position`; `other`/`restricted` rows render in insertion order via this column |
| `created_at` | DateTime | yes | now | |

Constraints: `ck_media_source_one_target` CHECK `num_nonnulls(option_id, name)
= 1`; `uq_media_source_row` UNIQUE (`media_id`, `kind`, `bucket`, `option_id`,
`name`) NULLS NOT DISTINCT — two free-form rows with the same name on one entry
collide instead of both being stored, since `option_id` is NULL on both and the
default NULL-is-distinct rule would let them through; index
`ix_media_source_entry` (`media_id`).

**Read/write.** `services.domain.sources.attach_sources` sets `entry.sources`
(a list of `SourceRef`, `app/schemas/sources.py`) on every list and detail
response; `replace_sources` rewrites an entry's whole set on
POST/PUT/PATCH via `MediaTypeSpec.nested_collections`, the same seam
`write_book_units` uses. A write carrying a `guide` row on any type but game
and h-game, or a `guide` row in the `main` bucket, is refused with a 422
before anything is written (`guide_sources_problem`). An entry's rows are removed by the `media_id`
cascade. Bucket filtering
by RBAC happens inside `attach_sources` itself, not in `field_gate.gate()`,
because it is partial — a viewer can hold `other` and not `restricted` — see
[authorization.md](../authorization.md).

**Which links are columns.** `mal_id`/`mal_link`, `imdb_id`/`imdb_link`,
`comicvine_id`/`comicvine_link`, `openlibrary_id`/`openlibrary_link` and the
game types' IGDB, Steam and DLsite links are real columns — the Fill pipeline
extracts an id out of them (`derivation.py`) and gates on their presence
(`checking.py`, `calculation.py`). The guiding rule: **a link the system acts
on is a column; a link that is only ever displayed is a `media_source` row.**
No entry table carries a per-type source column; every other source is a row
here, including in the Sheets round trip.

**Sheets.** Backed up and restored as its own tab, `Media Source`, after
`Note` (both endpoints — the entry and, when set, the option — must already
exist). `option_id` is not written to the sheet as a UUID: `system_option`
mints a different id per database, so the tab instead carries the option's
`category` and `value` strings (`option_category`/`option_value`, resolved
back through the local vocabulary on Pull), the same treatment credits and
tags get. `media_id` round-trips as a plain UUID because media entry ids are
identical across databases. `DERIVED_IDENTITY_KEYS["Media Source"]` is the five
columns of `uq_media_source_row` (including `option_id`, resolved to the
*local* id before the natural-key match runs) — without it, two `main` rows
on one entry for different platforms would both have `name = NULL` and
collide as duplicates on a second Pull. See
[google-sheets.md](../external-sources/google-sheets.md).

---
