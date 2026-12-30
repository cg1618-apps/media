# Data model: games

Last verified: 2026-12-30

## `games`

One **purchasable**, not one work: a base game, a DLC, an expansion or a
bundle. That is how a collection is actually acquired - a DLC is bought,
played and finished separately from its base game - so a DLC is a row in this
same table carrying a `base_game_id`, not a row in a second table. Model:
`Game` (`app/models/game.py`). Note the plural table name, `games`, unlike
`manga` / `book` / `comic`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `game_name_en` / `_cn` / `_roman` / `_jp` / `_alt` | String | yes | | `display_name` in the display order, CN -> EN -> Roman -> Alt -> JP |
| `game_type` | String | yes | | GAME_TYPES (Base Game / DLC / Expansion / Bundle) |
| `is_main` | String | yes | | GAME_IS_MAIN (Main / Remake / Remaster) - the game types' own vocabulary, not the shared IS_MAIN the other types' `is_main` reads. A plain label, independent of `game_type` and of the `remake` / `remaster` relation kinds. Part of the duplicate key, because a remake usually shares its original's name |
| `base_game_id` | UUID | yes | | Self-FK `games.system_id` ON DELETE **SET NULL** - deleting a base game must not delete the DLC rows bought separately. Deliberately nullable even for a DLC: a DLC is often entered before its base game exists, and a link filled in later beats a write that fails on entry order. |
| `completion_level` | String | yes | | COMPLETION_LEVELS (Main Story / Main + Extras / Post-game / Completionist). [Completion](#completion) |
| `all_endings` | String | yes | | GAME_COMPLETION_FLAGS (Yes / No / Inapplicable). [Completion](#completion) |
| `all_achievements` | String | yes | | GAME_ACHIEVEMENT_FLAGS (Fully / Yes / No / Inapplicable). **Stored, never derived** from the counts below. [Completion](#completion) |
| `all_collected` | String | yes | | GAME_COMPLETION_FLAGS: every in-game collectible found. [Completion](#completion) |
| `steam_progress_sync` | Boolean | yes | | Not a completion axis: it is about the source, not the game. `NULL`/`true` = Steam is the authority for `hours_played` and `achievements_earned`; `false` blocks Steam from writing either, for a game owned on Steam but played elsewhere. Prices and the Metacritic score ignore it |
| `achievements_earned` / `achievements_total` | Integer | yes | | Counts. `achievements_earned` is [Steam progress](#what-fills-them); `achievements_total` is fill-only |
| `release_status` | String | yes | | GAME_RELEASE_STATUSES (Unreleased / Early Access / Released / Ongoing / Discontinued / Cancelled) |
| `release_date` | String | yes | | Truncated ISO-8601, CHECK `ck_games_release_date_iso` |
| `current_patch` | String | yes | | What is installed, not what changed in it: "1.6.1", "Update 7" |
| `hours_played` | Float | yes | | [Steam progress](#what-fills-them): minutes ÷ 60 from `GetOwnedGames` |
| `hltb_main` / `hltb_main_extra` / `hltb_completionist` | Float | yes | | HowLongToBeat's three time-to-beat tiers (Main Story, Main + Extras, Completionist), in hours. Typed by hand on Add and Modify; no source fills them, and Fill and Replace never touch them. See [2026-12-10-howlongtobeat-is-typed-by-hand.md](../notes/decisions/2026-12-10-howlongtobeat-is-typed-by-hand.md) |
| `price_original_us` / `_jp` / `_tw` | Numeric(10,2) | yes | | The game's **list price** (MSRP) per region - Steam's undiscounted `initial` price, Steam-fillable and fill-only. What I paid is per-copy, on `game_copy`. No sale price is stored: it is stale as soon as the sale ends, and the list price alone serves every statistic. |
| `metacritic_score` | Integer | yes | | Metacritic's critic metascore, out of 100. Steam overwrites it on Replace, and writes it only when empty on Fill |
| `metacritic_user_score` | Float | yes | | Metacritic's user score, out of 10. A second column rather than a second reading of the first: the two scales differ, and neither is `my_rating` |
| `igdb_id` / `igdb_link` | Integer / String | yes | | The external pair Fill fetches on ([where the id comes from](#what-fills-them)) |
| `steam_appid` / `steam_link` | Integer / String | yes | | Written by **IGDB**, not by Steam ([where the pair comes from](#what-fills-them)) |
| `type_slots` | JSONB | yes | | Which favourite 3×3 grid slot this row holds, as `{gridKey: 1..9}` - see [frontend/pages/statistics.md](../frontend/pages/statistics.md#statistics--statistics--completions--completions). One grid is keyed here, Game - the favourite *games*, distinct from the favourite game *franchises*. |
| `note_section_marks` | JSONB | yes | NULL | The note sections marked Not needed, and only those: `{"lore": "not_needed"}`. `NULL` when none is. The detail page leaves a marked section out for every viewer; written by the media entry's save as `not_needed_sections` ([systems/notes/groups.md](../systems/notes/groups.md#not-needed-sections)). Backup and Pull carry it as a column of the Game tab |

### Completion

The axes are independent of each other and of `playing_status`; nothing is
derived from anything.

- On `all_endings`, `all_achievements` and `all_collected`, `NULL` is the state
  outside the vocabulary, "not recorded yet". `Inapplicable` is the game having
  no endings, no achievement list or no collectibles at all, which is an answer
  rather than an absence of one.
- `all_achievements` reads `Fully` for every achievement including the hidden
  ones and `Yes` for every one except them. It has its own vocabulary because
  the hidden ones are a question the other axes do not have, and it is not
  derived because a game often publishes no achievement list to count against.

### What fills them

- **Steam progress** (`hours_played`, `achievements_earned`): overwritten by
  Replace, written only when empty by Fill, and guarded by
  `steam_progress_sync` and a zero/unknown check
  ([external-sources/steam.md](../external-sources/steam.md)).
- **`igdb_id`** is what Fill runs on, typed in or set by the IGDB picker. A save
  recovers it only from an `api.igdb.com` link; from a public
  `www.igdb.com/games/<slug>` link Fill and Replace look it up by the slug
  ([external-sources/igdb.md](../external-sources/igdb.md#the-id-from-a-public-link)).
- **`steam_appid` / `steam_link`** are adopted from IGDB's `external_games` as a
  pair, only when the entry has neither, so a hand-typed `steam_link` is never
  paired with IGDB's appid for a different edition. `steam_appid` is also read
  out of a hand-typed `steam_link` (`store.steampowered.com/app/<id>`,
  [D1](../business-logic/D1-logic-that-does-work.md#ids-read-from-links)).
  Steam itself only ever *reads* `steam_appid`.

### Constraints and virtual fields

CHECKs beyond the date one: `ck_games_base_no_parent`
(`game_type <> 'Base Game' OR base_game_id IS NULL`) and
`ck_games_not_self_parent` (`base_game_id <> system_id`).

Virtual: `play_next`, `to_replay`, `display_name`, `copies`,
`ownership` (see `game_copy`), and the `studio` / `publisher` / `director` /
`composer` / `game_genre` / `game_theme` / `game_mode` / `combat_mode` /
`exclusive_platform` / `game_platform` / `label` link fields.

## `game_copy`

One purchase - or wish, or subscription entitlement - of one game or h-game.
Model: `GameCopy` (`app/models/game_copy.py`).

Deliberately **not** a `media_source` row. "Where can I watch this" and "which
storefront do I own this on" look alike at one field, but a copy carries six
more (ownership, format, acquisition, price paid, currency, date) and at that
size it is a purchase record, not a source. Putting it on `media_source` would
mean six columns meaning nothing for the types that hold no copies.

`game_id` is a real foreign key rather than the polymorphic `(media_type,
entry_id)` pair the other child tables use. It points at `media.system_id`,
which every entry shares with its detail row, so one FK covers game and h-game
purchases - and their DLCs, which are rows of the same tables - alike. The
column keeps the name `game_id` because the `Game Copy` sheet tab is headed by
it. `Game.copies` and `HGame.copies` are the two relationships over it, each
joined on its own table's `system_id`.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK |
| `game_id` | UUID | **no** | | FK `media.system_id` ON DELETE CASCADE (`game_copy_game_id_fkey`), indexed (`ix_game_copy_game`). A game's or an h-game's id |
| `user_id` | UUID | **no** | | FK `users.id` ON DELETE CASCADE, indexed (`ix_game_copy_user`). Whose purchase this is. A copy is a purchase record, not a fact about the game, so two people own two rows for the same edition. |
| `storefront` | String | yes | | GAME_STOREFRONTS (Steam / Nintendo eShop / PlayStation Store / Xbox Store / GOG / Epic Games Store / Physical Store / Other) |
| `ownership` | String | yes | | GAME_OWNERSHIP_KINDS (Owned / Wishlist / Subscription / Not Owned). Whether I have it, not how I got it: a copy claimed for nothing is `Owned` with `acquisition` `Free` |
| `copy_format` | String | yes | | GAME_COPY_FORMATS (Digital / Physical / Key Card). A key card is a boxed copy holding only a download code |
| `acquisition` | String | yes | | GAME_ACQUISITION_KINDS (Bought / Gifted / Free / Bundled / Subscription) |
| `price_paid` | Numeric(10,2) | yes | | What **I** paid |
| `price_currency` | String | yes | | PRICE_CURRENCIES, a fixed choice checked on change |
| `acquired_date` | String | yes | | Truncated ISO-8601, CHECK `ck_game_copy_acquired_date_iso` |
| `sell_price` | Numeric(10,2) | yes | | What the copy sold for. A record only: no statistic reads it |
| `sell_currency` | String | yes | | The same vocabulary as `price_currency` |
| `hours_played` | Float | yes | | Decimal hours on this copy (`12.5`). A record only: it does not roll up into `games.hours_played` |
| `remark` | String | yes | | A plain column here, not a `note` row |
| `position` | Integer | **no** | `0` (server default too) | Order within the game |
| `created_at` | DateTime | yes | now | No `updated_at` |

Nothing makes a copy unique beyond its `system_id`: one account may hold
several copies of a game on one storefront and format - a gift copy beside its
own, two Digital-on-Steam rows - and two accounts each hold their own rows for
the same edition. Pull matches a Game Copy row by its `system_id` only.

On the read side, `attach_own_copies` narrows a game's or an h-game's
`copies` (`COPY_OWNER_TYPES`) to the acting user's rows before the response is
built. It populates the loaded value rather than assigning to `Game.copies`,
whose `delete-orphan` cascade would delete every row the filter dropped.

A game's **ownership is derived from these rows and stored nowhere**:
`derive_game_ownership` (`app/services/domain/game_copies.py`) returns the
first of Owned -> Subscription -> Wishlist -> Not Owned that any copy
carries, and `None` when there are no copies. The rows are written by
`write_game_copies` - for the entry routes' `copies` and for the caller's own
`PUT /api/me/copies/{media_id}` alike - on the `write_book_units` contract,
over the saver's own rows only:
a row with a `system_id` is updated, one without is inserted, one the payload
omits is deleted; `copies=None` means "not supplied", `copies=[]` means
"clear them".

## `game_note_section`

One note section a game defines for itself. Model `GameNoteSection`
(`app/models/game_note_section.py`);
[systems/notes/custom-sections.md](../systems/notes/custom-sections.md).

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, indexed. A row's `note.section` is `custom:<system_id>`, with no foreign key |
| `game_id` | UUID | **no** | | FK `media.system_id` ON DELETE CASCADE, indexed |
| `title` | String | **no** | | CHECK `ck_game_note_section_title` (`btrim(title) <> ''`) |
| `fields` | JSONB | **no** | `[]` | Ordered `{key, label, type, options, personal, group, removed}` |
| `sort_index` | Integer | **no** | `0` | |
| `created_at` / `updated_at` | DateTime | yes | now | |

## `game_choice_group`, `game_choice_node`, `game_choice_edge`, `game_choice_mark`

A game's choice graph: its **items** - blocks (the parts of its story),
choices and conditions - the **connections** between them, the named
**groups** some items sit in, and each person's own marks on an item.
Models: `GameChoiceGroup`, `GameChoiceNode`, `GameChoiceEdge`,
`GameChoiceMark` (`app/models/game_choice.py`); the rules, API and page are
[systems/game-choices.md](../systems/game-choices.md).

All four hang off `media.system_id` as `game_copy` does, so one set of
tables covers game and h-game. The graph (groups, items and connections) is
**one shared copy per game**, written by catalogue admins; the marks are
**personal**, one set per user. No positions are stored: the page lays the
graph out from the rows.

### `game_choice_group`

One named group - a side quest, say - drawn on its own tab. An item in no
group is in the main story.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, indexed. Sent as `id` |
| `game_id` | UUID | **no** | | FK `media.system_id` ON DELETE CASCADE, indexed (`ix_game_choice_group_game`) |
| `name` | String | **no** | | CHECK `ck_game_choice_group_name` (`btrim(name) <> ''`). Stored trimmed |
| `sort_index` | Integer | **no** | `0` (server default too) | Order of the tabs |
| `created_at` / `updated_at` | DateTime | yes | now | |

### `game_choice_node`

One item: a block, a choice or a condition.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, indexed. Sent as `id` by the API. What a save's `fields.choice_node` names |
| `game_id` | UUID | **no** | | FK `media.system_id` ON DELETE CASCADE, indexed (`ix_game_choice_node_game`). A game's or an h-game's id |
| `group_id` | UUID | yes | | FK `game_choice_group.system_id` ON DELETE CASCADE, indexed (`ix_game_choice_node_group`). NULL: the main story. Never changes once set |
| `type` | String | **no** | `block` (server default too) | `block`, `choice` or `condition` - CHECK `ck_game_choice_node_type` (`NODE_TYPES`) |
| `kind` | String | yes | | A block's `start`, `part` or `ending` (`NODE_KINDS`); NULL on a choice or a condition - CHECK `ck_game_choice_node_kind` |
| `title` | String | **no** | | CHECK `ck_game_choice_node_title` (`btrim(title) <> ''`). Stored trimmed |
| `content` | Text | yes | | The item's shared description. Blank is stored as NULL |
| `sort_index` | Integer | **no** | `0` (server default too) | Order within a layer of the drawn graph |
| `created_at` / `updated_at` | DateTime | yes | now | |

`ck_game_choice_node_kind`: `(type = 'block' AND kind IN ('start', 'part',
'ending')) OR (type <> 'block' AND kind IS NULL)`.

### `game_choice_edge`

One connection: an arrow from one item to another, carrying nothing else.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, indexed. Sent as `id` |
| `game_id` | UUID | **no** | | FK `media.system_id` ON DELETE CASCADE, indexed (`ix_game_choice_edge_game`). Denormalised so a whole graph is one query per table; the router refuses a connection whose items belong to another game or another group, since a CHECK cannot see across rows |
| `from_node_id` | UUID | **no** | | FK `game_choice_node.system_id` ON DELETE CASCADE. The item it leaves |
| `to_node_id` | UUID | **no** | | FK `game_choice_node.system_id` ON DELETE CASCADE, indexed (`ix_game_choice_edge_to`). The item it leads to |
| `sort_index` | Integer | **no** | `0` (server default too) | Order of the connections out of one item |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: CHECK `ck_game_choice_edge_no_self` (`to_node_id <>
from_node_id`) - an item never connects to itself; unique
`uq_game_choice_edge_ends` (`from_node_id`, `to_node_id`) - two items
connect at most once, and the constraint's index serves lookups by
`from_node_id`.

### `game_choice_mark`

One person's mark on one item: whether they have done it, and a note of
their own.

| Column | Type | Null | Default | Description |
|---|---|:-:|---|---|
| `system_id` | UUID | no | uuid4 | PK, indexed |
| `user_id` | UUID | **no** | | FK `users.id` ON DELETE CASCADE. Whose mark this is |
| `game_id` | UUID | **no** | | FK `media.system_id` ON DELETE CASCADE. Denormalised, as on the connection; with `user_id` it is `ix_game_choice_mark_game_user`, so one viewer's marks on one graph are one query |
| `node_id` | UUID | **no** | | FK `game_choice_node.system_id` ON DELETE CASCADE. The item marked |
| `done` | Boolean | **no** | `false` (server default too) | |
| `note` | Text | yes | | Personal note. Blank is stored as NULL |
| `created_at` / `updated_at` | DateTime | yes | now | |

Constraints: unique `uq_game_choice_mark_node` (`user_id`, `node_id`) - one
mark per person per item. A mark that is neither done nor carries a note is
deleted rather than stored.

**Deletes.** Deleting a game takes all four tables' rows; deleting a group
takes its items; deleting an item takes every connection into or out of it and
every mark on it, all by foreign key. `fields.choice_node` on a `note` is the
one place the graph is named without a foreign key, so the router strips it
from every note naming a deleted item. What is rejoined around a deleted item:
[systems/game-choices.md](../systems/game-choices.md#rewiring-an-item---appservicesdomaingame_choicepy).
