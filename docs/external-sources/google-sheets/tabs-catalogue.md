# Google Sheets: vocabulary, entry and entity tabs

Last verified: 2026-12-30

Every tab's place in the order is in [the tab list](tabs.md); this page says why a tab sits where it does and how its rows travel.

## Options, aliases and source values

**`System Option Alias`** follows `System Option Usage`, because `option_id` is a
real FK into `system_option` and the parent tab must restore first. It gets the
same derived-identity treatment as its two siblings.

- Its natural key compares `value` ignoring case and surrounding spaces, as
  `uq_system_option_alias_normalised` does, so a sheet's `nintendo switch`
  updates the local `Nintendo Switch` rather than inserting beside it and
  rolling the tab back on the index.
- A **block** - an alias with no option - is a row with a blank `option_id`;
  the natural key compares the blank as `IS NULL`, so it updates the local
  block of the same value (`uq_system_option_alias_blocked`).
- Every row also carries a `media_types` cell, a JSON list of the media types
  the alias is limited to (`[]` for every type), written by the tab's extra
  column `_alias_types_cell`. It backs `system_option_alias_type`, a table with
  no tab of its own because its `alias_id` is minted per database: Pull pops
  the cell, writes the row, and then makes the row's types exactly the cell's
  (`replace_alias_types`). A sheet written before the column existed leaves a
  row's types as they are.

**`System Option Usage`** has its own tab, so a `usage` row set through the
Options page round-trips exactly like its `system_option_scope` sibling
([data-model/vocabulary.md](../../data-model/vocabulary.md#system_option_usage),
[options/system-options.md](../../options/system-options.md#tier-2-system-options)).

**`Source Value`** sits after every entry tab, beside `Media Source`, because its
`media_id` is a real FK into `media`. It records what MAL, TMDB and IGDB
returned for each entry ([systems/aliases.md](../../systems/aliases.md)): the
entry id travels unchanged, while the integer `id` is minted per database, so
Pull drops it (`DERIVED_IDENTITY_MINTED_PK`) and matches a row by
(`media_id`, `source`, `kind`, `value` ignoring case) - the
`uq_source_value_normalised` key, normalised in `_NORMALISED_KEY_COLUMNS`. An
area Pull of an entry type restores it as a child of the area.

**Which alias gave a tag does not travel.** Tags travel as values in the
entry tabs' tag cells, and Pull writes them through `replace_tags`, which
keeps `media_tag.alias_id` on every option the local field already held and
writes the rest with none - so on a database built by Pull alone they read as
set by hand, and a later block removes none of them.

## An older sheet's h-game genres

They land in the gated vocabularies. A sheet
backed up while h-game still drew its genre and theme from game's `Game
Genre` and `Game Theme` differs from a current one in two places, and Pull
reads both into the present shape:

- Its `H-Game` tab carries the genre and theme under `game_genre` and
  `game_theme`. Pull reads those columns into `h_game_genre` and
  `h_game_theme` - so the values resolve in `H Game Genre` and `H Game
  Theme`, created there on a miss like any tag value - whenever the tab has
  no column under the current key; when it has both, the current one wins.
  The two older headers are not reported as unexpected. Backup writes only
  the current ones. Declared in `OLDER_SHEET_HEADERS`
  (`app/utils/credit_roles.py`) and read in `execute_pull_specific`'s tag
  loop.
- Its `System Option Scope` tab scopes the `Game Genre` and `Game Theme`
  values h-game used to `h-game` as well as `game`. Pull skips those
  `h-game` rows (`RETIRED_OPTION_SCOPES` in
  `app/services/pipelines/pull.py`), quietly and counted in `rows_skipped`,
  because game's vocabularies serve game alone and restoring them would
  offer game's genres on h-game beside its own. Every other row of the tab
  restores as usual - the same value's `game` scope, its aliases on `System
  Option Alias`, and an `h-game` scope on any category that still serves
  h-game. A `Game Genre` or `Game Theme` value the sheet scoped to `h-game`
  alone therefore restores with no scope row, which offers it on game; the
  value itself is still restored, since the `System Options` tab cannot tell
  which of its rows only h-game used.

What such a sheet does not carry is the `H Game Genre` and `H Game Theme`
values themselves, so a Pull of it into an empty database creates them from
the `H-Game` tab's cells, unscoped - which for a category only h-game reads
offers them on h-game alone - and with the sort order a new value gets.

## Games and the choice graph

**`Game Copy`** follows `Game`. `game_copy.game_id` is a real FK onto
`media.system_id` - a copy belongs to a game or an h-game - so it is the
`Media` tab that must land first, and a copy naming an h-game restores from the
same tab as any other. It is not a `media_type` tab: it carries no credit or
tag link columns, since a copy is a purchase record rather than an entry. A
sheet backed up before `sell_price`, `sell_currency` and `hours_played` existed
lacks those headers, and its rows restore with the three empty.

**The choice graph's four tabs** follow `Game Copy`, for the same reason: each
table's `game_id` is a real FK onto `media.system_id`. Among them:
`Game Choice Group`, then `Game Choice Node` (an item may name a group), then
`Game Choice Edge` (both ends are FKs onto items), then `Game Choice Mark` (it
names one item).

- **Groups, items and connections** travel with their uuid - they are written
  by hand on one machine, and a save's `fields.choice_node` names an item by
  that uuid, so the `Note` tab further down needs nothing translated.
- **The edge tab's columns** are `system_id, game_id, from_node_id, to_node_id,
  sort_index, created_at, updated_at`. One carrying `kind`, `title` or `option`
  was backed up while an edge could be a branch, which is an item of the node
  tab; Pull refuses that tab whole (`_refuse_stale_shape` in `pull.py`, reason
  `stale_shape`) rather than restore half a graph.
- **An old node row** without `type` reads as a block, and a block of the old
  kind `choice` or `scene` as a `part`.
- **An old mark tab** naming `edge_id` marked a branch, which is the item
  carrying the same uuid, so it is read as `node_id`; `RENAMED_HEADERS` lists
  `edge_id` for the tab, so it is not reported as stale.
- **Marks are personal** and written on each machine, so the same person's mark
  carries a different `system_id` here and there. Pull files every mark under
  the installation owner, as it does a copy, and matches it on
  `(user_id, node_id)` (`DERIVED_IDENTITY_KEYS`, the pair
  `uq_game_choice_mark_node` names): a mark whose uuid is unknown here updates
  the local mark on the same item rather than being inserted beside it.

The parsers are the `parse_game_choice_*_from_sheet` functions in
`app/utils/formatter.py`.

**`Game Note Section`** follows the graph's tabs: the sections a game defines
for itself ([custom-sections.md](../../systems/notes/custom-sections.md)). It
travels with its uuid, which a note's `section` names, so it lands before
`Note`. `fields` is one JSON cell.

## Gated types

`H-Comic`, `Hentai` and `H-Game` follow `Game Note Section`, in that order, all
before `User Media List`. Their credit and tag columns have no legacy header,
so each travels under its own key:

| Tab | Credit and tag columns |
|---|---|
| `H-Comic` | `illustrator`, `author`, `club`, `original_source`, `h_genre_plot`, `h_genre_appearance`, `h_genre_relation` |
| `Hentai` | `studio`, `director`, `author`, `h_genre_plot`, `h_genre_appearance`, `h_genre_relation` |
| `H-Game` | `studio`, `h_game_genre`, `h_game_theme`, `h_genre_plot`, `h_genre_appearance`, `h_genre_relation` |

- **Hentai's** `ep_total` is an ordinary column of its tab; the viewer's
  `ep_fin` and `time_fin` travel on `User Media List`, as cartoon's do.
- **H-Game's** six list fields (`dialogue_audio`, `sound_effect`,
  `h_presentation`, `art_style`, `h_art_style`, `platform`) travel as JSON
  text. The parser also reads a comma-separated cell for a list, keeps only
  values inside the field's vocabulary (logging the rest, never failing the
  tab) and orders them as the vocabulary does; a single-choice cell outside its
  vocabulary restores as blank. A header that still reads `audio_availability`
  restores into `dialogue_audio`.

## Memberships and related records

Each row is one side of a relation with that side's `remark`, so a relation
restores as the two rows it was backed up as.

| Tab | Follows | Ends | Natural key |
|---|---|---|---|
| `Person Membership` | `Person Role` | two people, each translated | `(member_id, club_id)` |
| `Company Relation` | `Studio` and `Publisher` | a studio or a publisher each, translated through its own tab | all four id columns |
| `Person Affiliation` | `Company Relation` | a person and a studio, each translated | `(person_id, studio_id)` |
| `Franchise Relation` | `Franchise` | stored as written | `(franchise_id, related_franchise_id)` |
| `Series Relation` | `Series` | stored as written | `(series_id, related_series_id)` |

A person's, studio's or publisher's uuid is minted per database, so it is
**translated** through its parent tab by natural key before the row is stored
(`DERIVED_IDENTITY_PARENTS` maps one tab to several `(column, parent tab)`
pairs). A franchise's or series' uuid travels with its tab, so it needs none.

## People, companies, groups and characters

`Person` and `Character` fold `gender`, and an old sheet's `my_rating` (filed
under the [installation owner](../google-sheets.md#the-installation-owner)), onto their closed
vocabularies on the way in rather than refusing the row: `male` / `female`
(trimmed, any case) become `男` / `女`, a rating is trimmed and upper-cased,
and anything still outside the vocabulary restores as blank — on `Person`
that includes the character-only genders (`中性/無性`, `雙性混和`, `其他`),
since a person's vocabulary is `男` / `女`
(`app/utils/entity_vocab.py`), so no sheet can bring free text back.

`Person`, `Studio` and `Publisher` carry `content_rating`, restored onto the
three ratings (`normalize_content_rating`, `app/utils/content_rating.py`): a
blank cell - or a sheet with no such column - is `normal`, and a value none
of `normal`, `borderline` and `unrestricted` reads as is `unrestricted`, the
narrowest reach, so a record whose rating cannot be read is shown only where
every rating is. Each such row is named in the run's details
(`unknown_content_ratings`): `Person: row 12 (Name) - content rating 'adult'
is not normal, borderline or unrestricted; restored as unrestricted`.

**Link and id columns** restore as they are, except where a sheet older than the
column leaves the local value alone instead of clearing it:

| Columns | On | A sheet with no such column |
|---|---|---|
| `photo_fallback_entry_id`, a plain entry uuid like `cover_entry_id`; a cell that is not a uuid restores as blank | `Person`, `Character` | — |
| `mal_id`, `mal_link` | `Person`, `Character` | — |
| `imdb_id`, `imdb_link`, `twitter_link`, `ig_link`, `pixiv_link` | `Person` | — |
| `anilist_link`, the entity's AniList page | `Studio`, `Person`, `Character` | local value kept (`formatter._anilist_link_from_sheet`) |
| `igdb_id`, `igdb_link` | `Studio`, `Publisher` | local values kept (`formatter._igdb_company_from_sheet`) |
| `alone_reviewed_media_id` (the Control Center's Single-Entry Groups); a cell that is not a uuid restores as blank | `Franchise`, `Series` | local value kept (`formatter._alone_reviewed_from_sheet`) |
| `alone_reviewed_franchise_id`, the same | `Collection` | local value kept |
| `first_mention`, `first_appearance`, `first_encounter`, free text | `Character`, `Character Identity` | local values kept (`formatter._firsts_from_sheet`) |
| `role` (`CHARACTER_ROLES`); a value outside the list restores as blank | `Character` | — |

The Person parser names every column the tab writes
(`tests/api/test_person_tmdb.py` walks the model to prove it), so none is
dropped on a Pull.

`Character` ends with two cells no column backs, `appearance` and `trait`:
the character's tags (`character_tag`), each a JSON list in stored order,
written by Backup after the plain columns (`SheetTab.character_tags`). Pull
reads them once the character row exists and replaces each list through
`replace_character_tags`, which resolves a value onto the existing option of
its category (`Character Appearance`, `Character Trait`) by normalized name
and creates one that is missing. A present but empty cell clears the list; a
sheet without the header leaves the list as it is, and neither header is
reported as unexpected. `System Options` restores before `Character`, so the
cells land on the restored vocabulary.

`Character Identity` sits immediately after `Character` and before the media
tabs: `character_id` is a real FK, and `Character Casting`'s `identity_id` must
find its identity when it restores. It carries every column of
`character_identity` (`public_id`, names, `display_name_field`, `gender`,
`first_mention`, `first_appearance`, `first_encounter`, `photo_file`,
`photo_focus`, `position`, timestamps), and
`character_id` round-trips as a plain uuid
(`formatter.parse_character_identity_from_sheet`). `public_id` restores
unchanged, so the identity page's URL is the same on both machines, and Pull
then moves `character_identity_public_id_seq` past the restored ids
(`resync_public_id_sequence`), as on every entity tab.
`gender` is restored as the sheet has it, so an empty cell stays "the same as
the character's". An empty table is legitimate here, as `Character` is.

**`Character Casting`** sits after every media tab, because a casting reaches its
entry by the FK-less `(media_type, entry_id)` pair.

- `identity_id` is a plain uuid, blank for the main identity; a sheet written
  before the column existed restores every row as a main-identity row (NULL).
- `credited_name`, the name the character goes by in that entry, is plain text;
  a blank cell, or a sheet with no such header, restores as NULL - no override.
- It carries no seiyuu column: those are the next tab.

**`Character Casting Voice`** comes immediately after it, because each voice
cites its casting by `casting_id`: one row per voice, with `casting_id`, the
casting's `media_type` and `entry_id`, `person_id`, `position` and `remark`
(`formatter.parse_character_casting_voice_from_sheet`). `casting_id` and
`entry_id` round-trip as plain uuids. `person_id` is translated through the
Person tab: a person Pull matched by name keeps this database's uuid, so the
sheet's uuid names nobody here, and left untranslated it fails the tab's commit.

## Sources

**`Media Source`** sits after `Note`: both its endpoints — the entry, and, when
set, the option — must already exist.

**Entry tables carry no source columns.** There is no `source_baha`,
`baha_link`, `source_netflix`, `source_other`, `official_link`,
`twitter_link` or `anilist_link` on `anime`, `anime_movies`, `manga`,
`book`, `movies`, `tv_shows`, `cartoons` or `comic`, and `formatter.py`
round-trips none of them on any media tab. `media_source` rows (the
`Media Source` tab) are the only mechanism for this data, on every read and
write path.

**A sheet with no `Media Source` tab restores no sources at all** — there is
nothing for them to fall back on. Per
[switching-environments.md](../../switching-environments.md), Backup and Pull All
carry the *whole* database state each way with no merge, so a machine holding
such a sheet must run Backup from the machine with the newer data before the
other machine runs Pull All.

## Publisher scopes

**`publisher_scope` has its own tab, `Publisher Scope`,** sitting between
`Publisher` and the media tabs exactly as `Person Role` sits after `Person`, and
carrying the same three columns minus the role (`id`, `publisher_id`, `scope`).
Credits alone would not carry every scope: Pull applies each entry's
`publisher` credits through `replace_credits`, which re-adds the credit's scope
additively, but a scope with **no credit behind it** - the `anime` scope
hand-seeded onto `bilibili` and `Crunchyroll` (see
[options/system-options.md](../../options/system-options.md#tier-2-system-options)), or one an admin sets on the
Publisher Modify tab ahead of the first credit - exists only on this tab. Zero
scope rows means a publisher is offered nowhere.

Two consequences of restoring by `(publisher_id, scope)` rather than by the
sheet's integer `id`: a second Pull of the same sheet adds nothing (no
`uq_publisher_scope` collision), and, like every other tab, Pull only upserts —
a scope **removed** on the other machine is not deleted here, so unscope it on
both or delete the row from the admin page.

The `publisher` credit writes under `distributor_tw` on the Anime and Anime
Movie tabs, `publisher_tw` on Manga and Book, and `publisher` on Comic and Game
(`LEGACY_SHEET_COLUMN` in `app/utils/credit_roles.py`).

## Content labels

`Media Content Label` sits after `Media Source`, then `Franchise Content Label`,
`Collection Content Label` and `Series Content Label`, all before `Seasonal`:
each one's endpoints — the entry or group, a real FK, and the label on the
`Content Label` tab — must already exist.

`content_label` and the four assignment tables (`media_content_label` and the
three group tables) have tabs because they are the only tables whose absence
from the sheet fails **open**: a Pull without them restores every entry
unlabelled — visible to every viewer — and nothing in the run reports a
problem. All five tables mint their `system_id`
per database (each machine's `ensure_labels` inserts its own label rows), so
all of them are derived-identity tabs, and the `label_id` a sheet carries is
translated through the `Content Label` tab before it is stored. A labelling
whose label cannot be resolved is skipped and named in `unresolved_refs` rather
than failing the tab.

| Tab | Identified by | One missing row reveals |
|---|---|---|
| `Content Label` | its unique `key` | — |
| `Media Content Label` | `(media_id, label_id)` | the entry |
| `Franchise Content Label` | `(franchise_id, label_id)` | a franchise, its series and its entries |
| `Collection Content Label` | `(collection_id, label_id)` | a collection **and every franchise, series and entry under it** - it fails open the widest |
| `Series Content Label` | `(series_id, label_id)` | a series and its entries |

**The labels themselves are code** (`app/services/rbac/labels.py`), so the
`Content Label` tab travels for its uuids, which are what the four assignment
tabs cite, and not to carry a vocabulary. A row whose `key` the code does not
name is skipped and named in the run's `unresolved_refs` — never inserted.
The tab carries `system_id` and `key` only; an older sheet's `label`,
`description`, `sort_order` and stamp columns are ignored without being
reported (`RETIRED_HEADERS`), because the code defines those.

## Not on the sheet

Deliberately: `role` and `role_permission`
(`ensure_rbac_seed` recreates the five roles on any machine, but a role
narrowed by hand is per-machine), `data_control_logs` and
`deleted_record`. `users` **is** in the sheet, minus its
`hashed_password` ([the Users tab](tabs.md#users)).
