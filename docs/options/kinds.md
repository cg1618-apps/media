# Options: relation, plan, order and permission vocabularies

Last verified: 2026-12-24

## Relation kinds (`app/utils/relation_kinds.py`)

The vocabulary of `media_relation.relation_type`, served at
`GET /api/media-relation/kinds`. Fourteen stored kinds; `prequel` is accepted on
write (`INPUT_ONLY_KINDS = {"prequel": "sequel"}`) and stored as a `sequel`
row with the endpoints swapped. How chains and inverses are read is in
[R15](../business-logic/R15-relations.md)
and [systems/relations.md](../systems/relations.md).

`RELATION_FAMILIES`: `timeline`, `equivalence`, `branch`, `derivation`.

`remake` (rebuilds the work) and `remaster` (reissues it) share `renew`'s inverse label, `Original`. Neither
is media-type-scoped - relation kinds never are - so both are offered on
every type.

`dlc` points a DLC at its base game (inverse label `Base Game`). `related` is
the loose link for two works that are connected when no other kind says how:
symmetric, because neither end is the origin, and not transitive, because it
claims no sameness.

| Key | Label | Inverse label | Family | Symmetric | Transitive |
|---|---|---|---|:-:|:-:|
| `sequel` | Sequel | Prequel | `timeline` | | |
| `alternative` | Alternative | Alternative | `equivalence` | yes | yes |
| `corresponding` | Corresponding | Corresponding | `equivalence` | yes | yes |
| `renew` | Renew | Original | `equivalence` | | |
| `directors_cut` | Director's Cut | Original | `equivalence` | | |
| `extended` | Extended | Original | `equivalence` | | |
| `remake` | Remake | Original | `equivalence` | | |
| `remaster` | Remaster | Original | `equivalence` | | |
| `side_story` | Side Story | Parent Story | `branch` | | |
| `spin_off` | Spin-off | Main Story | `branch` | | |
| `setting` | Setting | Main Story | `branch` | | |
| `dlc` | DLC | Base Game | `branch` | | |
| `related` | Related | Related | `branch` | yes | |
| `adaptation` | Adaptation | Source | `derivation` | | |

## Plan-next vocabulary (`app/utils/plan_next_kinds.py`)

The vocabulary of `plan_next.kind` / `plan_next.scope` and the size buckets
stored in `franchise.size_group_*` / `series.size_group_*`. Served at
`GET /api/plan-next/kinds` (which the frontend does not call, see
[Frontend copies](../options.md#frontend-copies-of-backend-vocabulary)). Thresholds and
derivation are in
[R12](../business-logic/R12-personal-tracking.md#size-groups-how-big-a-franchise-series-or-media-entry-is)
(`app/services/domain/size_group.py`);
the page is in [systems/plan-next.md](../systems/plan-next.md).

`KINDS`: `next`, `rewatch`. `SCOPES`: `entry`, `series`, `franchise`.

`ALLOWED_SCOPES`, keyed by kind then media type:

| Media type | `next` | `rewatch` |
|---|---|---|
| `anime` | entry, series, franchise | entry, franchise |
| `anime-movie` | entry | entry |
| `movie` | entry, series, franchise | entry, series, franchise |
| `tv-show` | entry, series, franchise | entry, series, franchise |
| `cartoon` | entry, series, franchise | entry, franchise |
| `manga` | entry | entry |
| `book` | entry | entry, series, franchise |
| `comic` | entry, series | entry, series |
| `game` | entry | entry, series, franchise |
| `h-comic` | entry | entry |
| `hentai` | entry | entry |
| `h-game` | entry, series, franchise | entry, series, franchise |

`PLAN_FLAG_FIELDS` (the virtual API fields that front `plan_next` at entry
scope): `watch_next` and `to_rewatch` on anime, anime-movie, movie, tv-show,
cartoon and hentai; `read_next` and `to_reread` on manga, book, comic and
h-comic; `play_next` and `to_replay` on game and h-game.

Naming a field here is only half the wiring: the response schema must declare it
too, because pydantic drops an undeclared field **silently**. `GameBase`
therefore declares `play_next` and `to_replay` outright, the same failure mode
the link-field tripwire (`tests/unit/test_link_fields_schema.py`) guards against.

`SIZE_GROUPS` (key and label, from `SIZE_THRESHOLDS` and `_LABELS`):

| Media type | Keys |
|---|---|
| `anime` | `12ep` "12 EP", `24ep` "24 EP", `30ep_plus` "30+ EP" |
| `tv-show`, `cartoon` | `1season` "1 Season", `2season` "2 Seasons", `3season_plus` "3+ Seasons" |
| `movie` | `standalone` "Standalone", `2_3movies` "2-3 Movies", `4movies_plus` "4+ Movies" |
| `comic` | `1_3` "1-3 Issues", `4_10` "4-10 Issues", `11_plus` "11+ Issues" |

`anime-movie`, `manga`, `book`, `game` and the gated types have no bucket vocabulary. Games
are deliberately unbucketed for now: length is hours, not a count of
episodes or issues, and no threshold has been agreed.

`PLATFORM_GROUPS` - `PC`, `Console`, `Handheld Console`, `Switch` - is the
vocabulary of `plan_next.platform_group`, taken by a game's or an h-game's
`next` row only (`PLATFORM_GROUP_MEDIA_TYPES`).

The Plan page's anime tab adds two groups after the size buckets, **Movie**
(`movie`) and **Other** (`other`), read off the media entry's own airing type
and episode total at display time (`ANIME_AIRING_GROUPS` in `frontend/src/config/planNextGroups.js`).
They are not size buckets: they are not in `SIZE_GROUPS`, Calculate never
derives them and the size override cannot set them.

## Common option scopes

A common option category owns its values' scope, so neither the Add nor the
Modify form draws a **Scopes** picker for one. `COMMON_OPTION_SCOPES`
(`app/utils/credit_roles.py`) gives each category the media types its field is
read on - for a note category, the owners of the note sections that name it;
for `Guide Source`, the types that carry guide rows:

| Category | Scope a new value is given |
|---|---|
| `Song Type`, `Song Source` | `anime` |
| `Easter Egg Group` | the types that keep 彩蛋: every entry type but h-comic, hentai and h-game, plus `series` and `franchise` |
| `Resource Group` | every owner type of 資源 Resources: every entry type, `series`, `franchise`, `collection` and the five entities |
| the nine game guide categories, `Guide Source` | `game`, `h-game` |
| `Needs Work Note`, `Country` | none (offered everywhere): the first is read on every type, the second belongs to a studio or a publisher, not a media type |

`POST /api/options` applies it whatever the body's `scopes` say, so the API
rather than the form keeps a new `Song Type` from being offered on every
type. `PUT` leaves a common option's scope rows as they are, including a
row a seed gave it that the category would not (the game guide values
seeded unscoped stay unscoped; a note field only asks for its category on
the owner types its sections apply to, so the two read the same).

## Option categories

`OPTION_CATEGORIES`, served as `/api/constants` `option_categories`, is:

| Part | Categories |
|---|---|
| tag fields | every `TAG_FIELDS` category ([the list](credits-and-tags.md#credit-roles-and-tag-fields-apputilscredit_rolespy)) |
| `CHARACTER_OPTION_CATEGORIES` | `Character Appearance`, `Character Trait` |
| `FILTER_ONLY_CATEGORIES` | `Reference Source` - a Tier 2 category with no `TagField` behind it: it backs `media_source` `kind='reference'` `main` rows directly, resolved by `option_id` the same way `main`-bucket access rows are, never through `media_tag` |
| `NOTE_OPTION_CATEGORIES` (`app/utils/note_sections.py`) | `Easter Egg Group`, `Gameplay System Type`, `Gear Type`, `Weapon Type`, `Accessory Type`, `Item Type`, `Consumable Group`, `Material Type`, `Collectible Type`, `Character Group`, `Enemy Tier`, `Side Quest Type`, `Geography Group`, `Song Type`, `Song Source`, `Guide Resource Group`, `Resource Group` |
| `NOTE_TAG_CATEGORIES` | `H-Comic Highlight Label` |
| `GUIDE_CATEGORY`, `NEEDS_WORK_NOTE_CATEGORY`, `COUNTRY_CATEGORY` | `Guide Source`, `Needs Work Note`, `Country` |

- `NOTE_OPTION_CATEGORIES` is derived from the note sections that name them (a
  field's `option_category`, a section's `kind_category` and
  `link_text_category`) rather than listed, so a section that names a new
  category offers it with no second edit.
- The category picker on the Add and Modify pages is this list unioned with the
  categories present in the stored options. Without it a declared category
  holding no values yet could not be picked at all, so the first value of a new
  tag field had nowhere to go.
- That picker is closed (`OptionCategorySelect`, no typing a name in), so
  declaring one here is the only way an admin brings a new category into
  existence through the UI. A Pull still writes whatever categories the sheet
  holds.
- Delete's picker unions nothing: it lists the categories that have rows,
  because an empty one has nothing to delete.

`LEGACY_SHEET_COLUMN` maps a `(media_type, key)` to the Google Sheets header
it is written under when that is not the key (e.g. `("anime", "composer")` ->
`music`, `("anime", "publisher")` -> `distributor_tw`, `("manga",
"publisher")` -> `publisher_tw`).

## Order built-ins (`app/services/domain/order.py`)

| Name | Values |
|---|---|
| `ITEM_IMPORTANCE` | `Essential`, `Recommended`, `Normal`, `Optional` (served as `/api/constants` `order_importance`) |
| `DEFAULT_IMPORTANCE` | `Normal`; the Sheets parser's `normalize_importance` coerces anything unrecognised (NULL, a bad cell) to it. The API does not: an importance is a fixed choice, and a save changing it to a value off `ITEM_IMPORTANCE` is a 422 |
| `MEDIA_TYPE_MODELS` / `VALID_ORDER_MEDIA_TYPES` | all twelve hyphenated media types, games and the three gated types included, so one order can mix watching, reading and playing. Hand-written, not derived from `MEDIA_TABLES`: a new type is not an order step until it is added here |
| `_STATUS_FIELDS` | `watching_status` for anime, anime-movie, movie, tv-show, cartoon, hentai; `reading_status` for manga, book, comic, h-comic; `playing_status` for game, h-game |
| `_TOTAL_FIELDS` | `ep_total` (anime, tv-show, cartoon), `ch_total` (manga, book), `issue_total` (comic); the other types have none |

Generated release orders have no `order_item` rows, so every step of
one is `Normal`. See [systems/orders.md](../systems/orders.md).

## RBAC permissions and field groups

`app/services/rbac/permissions.py` declares the permission vocabulary; only
grants (`role_permission` rows) are stored. A name is always `<family>.<key>`;
every name and what it allows is in
[authorization/permissions.md](../authorization/permissions.md).

| Constant | Value |
|---|---|
| `PERMISSION_FAMILIES` | `admin`, `manage`, `media_type`, `self`, `view` — the role axis. Field groups and content labels are the access-mode axis, decided in code by the mode order, and are not permissions |
| `media_type.<key>` | one per hyphenated media type key, e.g. `media_type.tv-show` |

`app/services/rbac/field_groups.py` (`FIELD_GROUPS`):

| Key | Label | Gates |
|---|---|---|
| `sources_restricted` | Restricted Sources | `media_source` rows with `bucket='restricted'`, every media type. Its lowest mode is `normal` (`FIELD_GROUP_LOWEST_MODE` in `app/services/rbac/seed_modes.py`), so the `safe` access mode — what a logged-out visitor resolves — does not show it |

It is the only group. The `other` bucket, personal notes and credits are not
field groups: every viewer gets the other sources and the credits, and a
personal note is read only by its author.

See [authorization.md](../authorization.md) for roles, enforcement and content
labels.

## Media type and owner keys (`app/utils/media_resolver.py`)

`MEDIA_TYPE_KEYS` (hyphenated, stored in `media`, `media_relation`,
`plan_next`, `character_casting`, `system_option_scope`; served as
`/api/constants` `media_type`): `anime`, `anime-movie`, `movie`, `tv-show`,
`cartoon`, `manga`, `book`, `comic`, `game`, `h-comic`, `h-game`, `hentai`. `OWNER_TYPE_KEYS` adds the grouping
tiers `series`, `franchise`, `collection` for note and meme owners.
`REQUEST_TARGET_TABLES` adds the five entities `studio`, `publisher`,
`person`, `character`, `identity` (`ENTITY_TABLES`) to those, for
`user_request.target_type` only.
