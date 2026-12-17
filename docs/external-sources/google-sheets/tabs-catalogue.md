# Google Sheets: vocabulary, entry and entity tabs

Last verified: 2026-12-16

`Media Source` sits after `Note` (both endpoints — the entry, and, when set,
the option — must already exist), and `Media Content Label` after it (both
*its* endpoints — the entry, and the label on the `Content Label` tab — must
already exist too), then `Franchise Content Label`, `Collection Content
Label` and `Series Content Label`, whose owner columns (`franchise_id`,
`collection_id`, `series_id`) are real FKs and whose `label_id` is translated
the same way — all five of them before `Seasonal`.

`System Option Alias` follows `System Option Usage`, because `option_id` is a
real FK into `system_option` and the parent tab must restore first — the same
position, and the same derived-identity treatment, its two siblings have.
Its natural key compares `value` ignoring case and surrounding spaces, as
`uq_system_option_alias_normalised` does, so a sheet's `nintendo switch`
updates the local `Nintendo Switch` rather than inserting beside it and
rolling the tab back on the index. A **block** - an alias with no option -
is a row with a blank `option_id`; the natural key compares the blank as
`IS NULL`, so it updates the local block of the same value
(`uq_system_option_alias_blocked`). Every row also carries a `media_types`
cell, a JSON list of the media types the alias is limited to (`[]` for every
type), written by the tab's extra column `_alias_types_cell`. It backs
`system_option_alias_type`, a table with no tab of its own because its
`alias_id` is minted per database: Pull pops the cell, writes the row, and
then makes the row's types exactly the cell's (`replace_alias_types`). A
sheet written before the column existed leaves a row's types as they are.

`Source Value` sits after every entry tab, beside `Media Source`, because its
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

**An older sheet's h-game genres land in the gated vocabularies.** A sheet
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
`Game` follows `Comic` at the end of the media tabs, and `Game Copy` follows
`Game`. `game_copy.game_id` is a real FK onto `media.system_id` - a copy
belongs to a game or an h-game - so it is the `Media` tab that must land
first, and a copy naming an h-game restores from the same tab as any other. `Game Copy` is not a `media_type` tab: it carries no
credit or tag link columns, since a copy is a purchase record rather than an
entry. A sheet backed up before `sell_price`, `sell_currency` and
`hours_played` existed lacks those headers, and its rows restore with the
three empty.

The choice graph's four tabs follow `Game Copy`, for the same reason: each
table's `game_id` is a real FK onto `media.system_id`. `Game Choice Group`
comes first, `Game Choice Node` after it (an item may name a group),
`Game Choice Edge` next (both ends are FKs onto items), and `Game Choice Mark`
last (it names one item). Groups, items and connections travel with their
uuid - they are written by hand on one machine, and a save's
`fields.choice_node` names an item by that uuid, so the `Note` tab further
down needs nothing translated. The edge tab's columns are `system_id,
game_id, from_node_id, to_node_id, sort_index, created_at, updated_at`.
`parse_game_choice_node_from_sheet` reads a row without `type` as a block,
and a block of the old kind `choice` or `scene` as a `part`. An edge tab
carrying `kind`, `title` or `option` was backed up while an edge could be a
branch, which is an item of the node tab; Pull refuses that tab whole
(`_refuse_stale_shape` in `pull.py`, reason `stale_shape`) rather than
restore half a graph. A mark tab naming `edge_id` marked a branch, which is
the item carrying the same uuid, so `parse_game_choice_mark_from_sheet`
reads it as `node_id`, and `RENAMED_HEADERS` lists `edge_id` for the tab so
`unexpected_headers` does not report it as stale. Marks are personal and are
written on each machine, so the same person's mark carries a different
`system_id` here and there: Pull files every mark under the installation
owner, as it does a copy, and `Game Choice Mark` is in
`DERIVED_IDENTITY_KEYS` with the natural key `(user_id, node_id)`, the pair
`uq_game_choice_mark_node` names. A mark whose uuid is unknown here is
therefore matched to the local mark on the same item rather than inserted
beside it. Parsers: `parse_game_choice_group_from_sheet`,
`parse_game_choice_node_from_sheet`, `parse_game_choice_edge_from_sheet`,
`parse_game_choice_mark_from_sheet` in `app/utils/formatter.py`.

`H-Comic` follows `Game Choice Mark`, and `Hentai` follows `H-Comic`, both still
before `User Media List`. Hentai's credit and tag columns (`studio`,
`director`, `author`, `h_genre_plot`, `h_genre_appearance`, `h_genre_relation`) travel
under their own keys the same way. Its `ep_total` is an ordinary column of the
`Hentai` tab, and the viewer's `ep_fin` and `time_fin` travel on
`User Media List`, as cartoon's do. Its credit and
tag columns (`illustrator`, `author`, `club`, `original_source`,
`h_genre_plot`, `h_genre_appearance`, `h_genre_relation`) have no legacy
header, so each travels under its own key. `H-Game` follows `H-Comic`, the same way: its credit and
tag columns (`studio`, `h_game_genre`, `h_game_theme`, `h_genre_plot`,
`h_genre_appearance`, `h_genre_relation`) travel under their own keys, and its
six list fields (`dialogue_audio`, `sound_effect`, `h_presentation`,
`art_style`, `h_art_style`, `platform`) as JSON
text. A tab whose header still reads `audio_availability` - one last backed up
before the column took its present name - restores into `dialogue_audio`. The parser also reads a comma-separated cell for a list, keeps only
values inside the field's vocabulary (logging the rest, never failing the tab)
and orders them as the vocabulary does; a single-choice cell outside its
vocabulary restores as blank. `Person Membership` follows `Person Role`: both of its
ends cite a person by uuid, and since a person's uuid is minted per database,
each end is translated through the Person tab by natural key before the row is
stored (`DERIVED_IDENTITY_PARENTS` maps one tab to several `(column, parent
tab)` pairs); its own natural key is `(member_id, club_id)`. `Company Relation` follows `Studio` and `Publisher` the same way: each end
is a studio or a publisher, translated through its own tab, and its natural
key is all four id columns. `Person Affiliation` cites a person and a studio, each
translated through its own tab, with the natural key `(person_id,
studio_id)`. Each row is one side of a relation with that
side's `remark`, so a relation restores as the two rows it was backed up as. `Franchise Relation`
follows `Franchise` with the same shape, but a franchise's uuid travels with
its tab, so both ends are stored as written; its natural key is
`(franchise_id, related_franchise_id)`. `Series Relation` follows `Series` the same way: a series'
uuid travels with its tab too, and its natural key is `(series_id,
related_series_id)`.

`Person` and `Character` fold `gender`, and an old sheet's `my_rating` (filed
under the installation owner, above), onto their closed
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

`Person` and `Character` both carry `photo_fallback_entry_id`, a plain
entry uuid like `cover_entry_id`; a cell that is not a uuid restores as blank.
`Person` carries its link columns too — `mal_id`, `mal_link`, `anilist_link`, `imdb_id`,
`imdb_link`, `twitter_link`, `ig_link` and `pixiv_link` — restored as they are, and the Person parser names every
column the tab writes (`tests/api/test_person_tmdb.py` walks the model to
prove it), so none is dropped on a Pull.
`Studio`, `Person` and `Character` each carry `anilist_link`, the entity's
AniList page, restored as it is - except that a sheet with no such column, a
backup from before it existed, leaves the local value as it is rather than
clearing it (`formatter._anilist_link_from_sheet`).
`Studio` and `Publisher` carry `igdb_id` and `igdb_link` the same way: a
sheet with neither column leaves the local values as they are
(`formatter._igdb_company_from_sheet`).
`Franchise` and `Series` carry `alone_reviewed_media_id`, and `Collection`
`alone_reviewed_franchise_id`, the same way (the Control Center's
Single-Entry Groups): Backup writes the column, and a sheet with no such
column - a backup from before it existed - leaves the local value as it is
rather than clearing it; a cell that is not a uuid restores as blank
(`formatter._alone_reviewed_from_sheet`).
`Character` also carries `role` (`CHARACTER_ROLES`); a value outside the list
restores as blank. It carries `mal_id`, `mal_link` and `anilist_link` too,
restored as they are, as on `Person`, and the three free-text firsts, `first_mention`,
`first_appearance` and `first_encounter`. Each first restores only when the
sheet has its column: a backup from before they existed leaves the local
values as they are rather than clearing them, as `alone_reviewed_media_id`
does (`formatter._firsts_from_sheet`, shared with `Character Identity`).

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

`Character Casting` sits after every media tab, because a casting reaches its
entry by the FK-less `(media_type, entry_id)` pair, and carries no seiyuu
column. It carries `identity_id`, a plain uuid, blank for the main identity; a sheet written before the column existed has no such header, and Pull restores every row of it as a main-identity row (`identity_id` NULL). It carries `credited_name` too, the name the character goes by in that entry, as plain text; a blank cell, or a sheet with no such header, restores as NULL - no override. A casting's seiyuu are the `Character Casting Voice` tab, restored
immediately after it because each voice cites its casting by `casting_id`:
one row per voice, with `casting_id`, the casting's `media_type` and
`entry_id`, `person_id`, `position` and `remark`
(`formatter.parse_character_casting_voice_from_sheet`). `casting_id` and
`entry_id` round-trip as plain uuids. `person_id` is translated through the
Person tab, as `Person Role` and `Person Membership` cite a person: a person
Pull matched by name keeps this database's uuid, so the sheet's uuid for them
names nobody here, and left untranslated it fails the tab's commit.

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

`System Option Usage` has its own tab, so a `usage` row set through the Options
page round-trips exactly like its `system_option_scope` sibling. See
[data-model/vocabulary.md](../../data-model/vocabulary.md#system_option_usage) and
[options/system-options.md](../../options/system-options.md#tier-2-system-options).

`content_label` and the four assignment tables (`media_content_label` and the
three group tables) have tabs because they are the only tables whose absence
from the sheet fails **open**: a Pull without them restores every entry
unlabelled — visible to every viewer — and nothing in the run reports a
problem. All five tables mint their `system_id`
per database (each machine's `ensure_labels` inserts its own label rows), so
all of them are derived-identity tabs: `Content Label` is identified by its unique `key`,
`Media Content Label` by `(media_id, label_id)`, `Franchise Content Label`
by `(franchise_id, label_id)`, `Collection Content Label` by
`(collection_id, label_id)` and `Series Content Label` by
`(series_id, label_id)`, and the `label_id` a sheet carries is translated
through the `Content Label` tab before it is stored — the same treatment
`System Option Scope` gets. `Collection Content Label` fails open the widest:
one missing row reveals a collection **and every franchise, series and entry
under it**; a missing `Franchise Content Label` row reveals a franchise, its
series and its entries, and a missing `Series Content Label` row a series and
its entries. A labelling whose label cannot be resolved is skipped and
named in `unresolved_refs` rather than failing the tab.

**The labels themselves are code** (`app/services/rbac/labels.py`), so the
`Content Label` tab travels for its uuids, which are what the four assignment
tabs cite, and not to carry a vocabulary. A row whose `key` the code does not
name is skipped and named in the run's `unresolved_refs` — never inserted.
The tab carries `system_id` and `key` only; an older sheet's `label`,
`description`, `sort_order` and stamp columns are ignored without being
reported (`RETIRED_HEADERS`), because the code defines those.

Still outside the sheet, deliberately: `role` and `role_permission`
(`ensure_rbac_seed` recreates the five roles on any machine, but a role
narrowed by hand is per-machine), `data_control_logs` and
`deleted_record`. `users` **is** in the sheet, minus its
`hashed_password` - see the Users note above.

---
