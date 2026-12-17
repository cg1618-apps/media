# One tab — `execute_pull_specific`

Last verified: 2026-12-16

Returns a status dict to the Pull All or area Pull that called it; no route calls it directly.

1. **Unknown tab** → `{"status": "error", "message": "Unknown tab: ..."}` (nothing logged). Only Pull All and an area Pull call this, each with tabs from the registry.
2. **Read** `get_all_raw_rows(tab_name)`. A `SheetsUnavailableError` (any read failure) logs `Pull {tab}` / `Failed` and returns `{"status": "error", "reason": "sheet_unavailable"}`. An outage is never mistaken for an empty tab.
3. **Empty tab** (fewer than 2 rows) → logs `Success` and returns `processed: 0`.
   **A stale shape** - a `Game Choice Edge` tab carrying `kind`, `title` or `option` (`_refuse_stale_shape`) - logs `Failed` with the refusal and returns `{"status": "error", "reason": "stale_shape"}`, so Pull All stops there.
   **Area filter**: an area Pull passes `select_rows`, which narrows the tab to the rows it keeps, and `kept`, which receives each kept row so the tabs after it can be filtered by it ([An area](pull.md#an-area--execute_pull_area)).
   **Parents first**: a tab in `SELF_REFERENCES` (`Game` and `H-Game` on `base_game_id`, `Note` on `parent_id`) is reordered by `parents_first` so a row comes after any row of the same tab it cites. Those foreign keys are checked at once, not at commit, and Pull flushes as it goes, so a DLC the sheet lists above its base game would otherwise fail the whole tab. Rows with nothing to wait for keep the sheet's order. `Resources` is not reordered: its `parent_id` is deferred, and it reports skipped rows by sheet row number.
4. For every non-blank data row:
   - `parse_row_to_dict(headers, row)` then the tab's parser from `TAB_PARSERS`.
   - **Header filter**: keep only keys that were in the sheet's header row. Parsers emit their full key set, so without this a sheet predating a migration would null the new column on every Pull. A blank cell under a present header is kept and still means "clear this value".
   - **Image focal points** travel with their images: `cover_image_focus` on the `Media` tab (the entry parsers name it too, beside `cover_image_file`), `photo_focus` on `Person`, `Character` and `Character Casting`, `logo_focus` on `Studio` and `Publisher`. Backup writes them with no code of its own — they are table columns. Pull checks each cell against the API's rule (`coerce_image_focus`: `"X% Y%"` with whole numbers 0-100, optionally followed by a zoom or `fit`) and restores a blank or malformed cell as NULL — centred — rather than refusing the row, the way `gender` and `my_rating` fold an unknown value. See [data-model/images.md](../../data-model/images.md#image-focal-points).
   - **Link columns read from the row**: for entry tabs, each credit role and tag field header (`sheet_column_for(media_type, key)`) the sheet carries is read straight from the raw row into `pending_credits` / `pending_tags`, whatever the tab's parser emits, and dropped from the payload - they are not columns on the model. A cell whose trimmed text starts with `[` and parses as a JSON list is read as one (`named_items_from_cell`): a credit's `{"name", "remark"}` objects give its names and remarks, and `replace_credits(..., remarks=...)` stores each remark on its credit. Any other cell is an older sheet's comma-joined names, split by `split_names`, and its credits are written without remarks. A header the sheet lacks leaves those links as they are; a present but empty cell (or `[]`) clears them.
   - **An entry row needs a name.** On the twelve entry tabs, a row that would leave the entry with no name - every name cell blank after trimming, in the type's `_name_fields`, EN, CN and Alt on movie, TV show, cartoon and comic, those plus Romaji and JP on the other AniManga and game types, and KR in place of Romaji on h-comic - is skipped and reported, never stored (`_row_is_nameless`). Every entry needs at least one name ([R5](../../business-logic/R05-names-shown.md#names-required)), and Pull is not lenient about it: the row is neither inserted, which the flush would refuse and so roll back the whole tab, nor allowed to blank the names of the entry already stored under its `system_id` - that entry keeps the names it has. The row is judged the way the write routes judge a write (`names_after_write`): its own cell for each name column the sheet carries, and the stored entry's value for one it does not. Backup writes every name column, so on a tab it wrote the cells decide alone; a narrow tab that carries no name column only updates the entry stored under the row's `system_id`, whose names stay, and is skipped only when no entry is stored under that id - it would be a new entry with no name. It runs before parent resolution below, so no franchise is created for a row that is not stored. The line reads `<tab>: row <n> (<system_id>) has no name; row skipped`, counts in `rows_skipped`, logs the tab `Partial`, and makes Pull All answer `warning`. The Collection, Franchise and Series tabs follow the same rule over their five name columns (EN, CN, Romaji, JP, Alt): a row that would leave its group with no name is skipped and reported with the same line ([R5](../../business-logic/R05-names-shown.md#names-required)).
   - **Parent resolution** (names in the sheet → UUIDs). One rule for
     every group cell, the write routes' own
     ([R1](../../business-logic/R01-catalogue-structure.md#pull-franchise-series-and-collection-found-by-name)),
     and nothing done silently: a group created because a name matched none
     is reported in `created_entities`, and a link left empty is reported
     in `empty_links`.

     | Cell | How |
     |---|---|
     | an entry tab's `franchise_id` (all twelve, `Anime` included) | `resolve_franchise` - a name matches only a franchise of the media entry's own family; a blank cell falls back to the media entry's own names. None matching → a franchise is created, typed for the media type (`Anime` for an anime, `Anime Movie` for an anime movie, `H-Comic` - labelled `h-comic` - for an h-comic, and so on) and reported (`<tab>: franchise 'X' created (Type)`). Two or more matching → left empty and reported |
     | an entry tab's `series_id` | `resolve_series` within the franchise just resolved (on a tab without a franchise cell, the stored media entry's). A name matching none → a series is created under the franchise, named from the row's own names as a new franchise is (the text alone when the row carries none), and reported (`<tab>: series 'Name' created for 'text'`); two or more, a series id of another franchise, or no franchise → left empty and reported. `Anime Movie` has no series |
     | the `Series` tab's `franchise_id` | a uuid passes through; a name matching exactly one franchise is used; blank, unknown or matching two or more → the series restores **without a franchise**, reported, and none is created |
     | any other tab's string `franchise_id` | exactly one franchise by en/cn/jp/alt name; none or several → **row skipped and reported** |
     | string `collection_id` | exactly one `Collection` by any of its five names; none or several → set to `None`, row kept and reported (collection is optional) |
     | any other tab's string `series_id` | exactly one `Series` by en/cn/alt name; none or several → **row skipped and reported** |

     Every lookup goes through `find_all_by_names` (`hierarchy.py`): exact and case-insensitive, with an `*_alt` column matching on any one of its comma-separated fragments - never on its whole value.

     Two checks guard what a row stores. A `Franchise` row whose type names anything outside the twelve franchise types (`check_franchise_types`; the retired `ACG` is allowed and split after the entries) is skipped and reported; a blank type restores untyped, listed by the Control Center's Franchises Without a Type check. A `Series` row sharing a name with another series of its franchise (`series_name_clash`) is skipped and reported.

   - **Every skipped row is reported.** A row Pull cannot store is skipped rather than allowed to fail the tab's single commit, and named in the tab's `unresolved_refs`: an entry row with no name, an unknown user, role or entry, a franchise or series name on a non-entry tab that matches none or several, a franchise typed outside the twelve, a series sharing a name in its franchise, a cited uuid no parent tab translates (`DERIVED_IDENTITY_PARENTS`), and a `Media Source` option `(category, value)` this database lacks. A tab that skipped any logs its row `Partial`, with the lines in `error_message`.
   - **Primary key field**: the tab's model's own primary-key column (`_primary_key_column`) - `id` for the autoincrement integer tabs (`System Configs`, `Person Role`, `Publisher Scope`, `System Option Scope`, `System Option Usage`, `System Option Alias`, `Source Value`) and for `Users` (`users.id` is a uuid, but it is spelled `id`), `system_id` for everything else - except `Seasonal`, whose key is `(user_id, seasonal)` and whose rows are matched on `seasonal`. On a tab whose integer id is minted per database (`DERIVED_IDENTITY_MINTED_PK`) the sheet's id is dropped and the row is matched by natural key, so a match keeps its local id and a new row takes the next one from the sequence.
   - **A uuid unknown here** is matched by natural key on the tabs `DERIVED_IDENTITY_KEYS` names, keeping the local uuid. `System Options` matches `(category, value)` ignoring case and surrounding spaces, as `uq_system_option_value_normalised` does, so a sheet's ` netflix` updates the local `Netflix`. `Person`, `Studio` and `Publisher` match on their four names, which are not unique, so the match pairs one sheet row with one local row (`_match_name_twin`): the first local row of the same names, lowest public id first, that the sheet does not carry under its own uuid and that no earlier sheet row has taken. Two namesakes therefore stay two on either side; a sheet namesake left with no local row to pair with is inserted under its own uuid. A child tab translating a cited uuid through these tabs pairs them the same way (`_name_uuid_map`). `Game Copy` is matched by its `system_id` only: one account may hold several copies of a game on one storefront and format, so a copy under an unknown uuid is a copy of its own and is inserted.
   - **Id-less matching**: when the PK cell is blank the row is matched to an existing local row by a natural key so a re-import updates instead of duplicating:

     | Tab | Matched on |
     |---|---|
     | `Franchise` | `franchise_name_en` or `franchise_name_cn` |
     | `Collection` | `collection_name_en` or `collection_name_cn` |
     | `System Configs` | `config_key` (UNIQUE — a blind insert would roll back the whole tab) |
     | `Order List` | `list_name` + `franchise_id` + `collection_id` |
     | `Meme` | whichever owner column is set + `text` |
     | `Note` | whichever owner column is set + `section` + `content` (content may be `None`) |
     | `Quote` | `media_id` + `text` |
     | `Series` | `series_name_en` or `series_name_cn` |
     | `Anime`, `Anime Movie`, `Movies`, `TV Shows`, `Cartoons`, `Manga` | the type's `*_name_en` or `*_name_cn` |
     | everything else (incl. `Book`, `Comic`, `Order Item`) | no natural key — an id-less row always inserts |

     If matched, the local PK is used; otherwise the PK key is dropped so the database mints one.
   - **Singleton notes**: a `Note` row in a `singleton` section is retargeted at the existing row in that section for the same owner, whoever wrote it, keeping the local `system_id`. No registry section is a singleton at present; `remark` is a list, so every remark row in the sheet lands as a row of its own.
   - **Music status notes** (`music_status`): the same, per owner **and list** - a row is retargeted at the anime's existing `music_status` row with the same `kind` (`ix_note_one_music_status_per_kind` allows one per list), keeping the local `system_id`. Each database minted those rows separately, so this is what folds the two machines' copies together instead of failing the tab at commit. `ost` rows are songs and are never folded.
   - **Old-shape music rows**: an `ost` row carrying a type comes from a backup taken while the OST was one row per anime (an OST song has no type); it is read as that anime's `music_status` row for `ost`, its status kept when it is one of `MUSIC_STATUSES` (Need, Pending, No Full Version, Done) and `Not Done` otherwise, and folded as above. Note links that arrive as URL strings, on any section, are read as titled links with no title, and a `fields` blob on a section that is not `structured` is dropped.
   - **Old-shape note rows**: a row of 操作 Controls, 職業 Classes, 地理 Geography, 各集評論, 主線劇情, 支線劇情, 角色劇情 or 小知識 in the old shape is reshaped into the current one - see [systems/notes.md](../../systems/notes.md), Google Sheets, "Old-shape note rows". A row already in the new shape pulls unchanged.
   - **Note twins under another uuid**: a `Note` row whose `system_id` is unknown locally is retargeted at a local row with the same owner, section and content (`parent_id`, `locator`, `kind`, `status`, `title`, `content`, `links`, `entries`, `fields`), keeping the local `system_id` (`_match_note_twin` in `pull.py`). It exists because the OP and ED rows were minted by a migration once per database, so the same row has a different uuid on every machine and would otherwise arrive as a second copy. Two guards keep genuinely separate identical rows apart: a local row whose own id is in the sheet is never a candidate, and each local row is claimed by at most one sheet row.
   - **The Note and Meme tabs carry owner columns**, not an
     `owner_type` / `owner_id` pair: `media_id`, `collection_id`,
     `franchise_id` and `series_id`, and on Note also `studio_id`,
     `publisher_id`, `person_id`, `character_id` and `identity_id`, exactly
     one set per row and a CHECK enforcing it. All three of `Note`, `Quote` and `Meme` carry `author_id`.
     Consequences for a round trip:
     - **A sheet carrying the old pair still Pulls.** `parse_note_from_sheet` and
       `parse_meme_from_sheet` read the old pair as `_legacy_owner_type` /
       `_legacy_owner_id`, and `_resolve_owner_columns` in `pull.py` turns it
       into the right column against `media` and the three tier tables. A row
       whose owner resolves to nothing is **skipped and reported** in
       `unresolved_refs` rather than written, because the CHECK would reject it.
     - **The author travels as `username`, not as `author_id`.** Backup
       drops the uuid and writes the author's name, the way `Plan Next`,
       `Seasonal` and `Order Follow` drop `user_id`: `users.id` is minted
       per database — `admin` above all, which `app/main.py`'s lifespan mints
       on every machine — so the uuid would name nobody on the other one. Pull
       resolves the name back to the local account. A blank cell is an
       unattributed row - Backup writes one for a row whose author's account
       was deleted - and restores unattributed (`author_id` null), except a
       personal note, which belongs to somebody by definition. A name nobody
       here holds, a blank cell on a personal note, or a sheet written before
       the column existed (which carries `author_id` and no `username` header,
       and is tried by uuid) files the row under the **installation owner**
       rather than skipping it: a line whose author is uncertain is still the
       line, and without the fallback the tab's commit fails with a
       `ForeignKeyViolation` that rolls back every row in it. With no owner
       either, the row is skipped and counted as
       [no installation owner](../google-sheets.md#the-installation-owner), so the rest of the
       tab still commits.

   - **Sequences, right after the tab commits.** Rows restore with the
     sheet's own keys, and PostgreSQL does not advance a sequence when an
     INSERT supplies the value, so each sequence is moved to `MAX + 1`
     (`is_called = false`, and 1 for an empty table) - otherwise the next
     row that lets the sequence choose fails on a key the restore already
     used, one collision at a time.
     - `resync_id_sequence`: every **integer primary-key column** of the
       tab's model is asked about with `pg_get_serial_sequence`, and the
       sequence it names, if any, is resynced. The set is derived, never
       listed: a UUID key (`system_id`, which most tables and
       `system_option` have) and an integer key with no sequence are
       skipped, and a new table with a serial key is covered the day it gets
       a tab. Today that is `system_configs`, `person_role`,
       `publisher_scope`, `system_option_scope`, `system_option_usage` and
       `system_option_alias`; `tests/api/test_pull_id_sequences.py` fails if
       any tab's sequence-backed integer key is not resynced.
     - `resync_public_id_sequence`: the same for the `public_id` sequence of
       every entity tab, named by the column's declared `Sequence` (a media
       type's by `PUBLIC_ID_SEQUENCE`); `media` itself owns none.

   - **After the tab commits**, two passes, each over the whole table and each
     committed. A restore writes rows straight to the tables, so neither the
     region rule nor the label would otherwise hold for it.
     - When the tab is one of `H_COMIC_INVARIANT_TABS` (`H-Comic`,
       `User Media List`, `User Highlight Group Order`),
       `enforce_h_comic_invariants`: each h-comic's unused region columns are
       cleared, every reader's unused counter is cleared, and every account's
       highlight group order on a JP h-comic is deleted.
     - When the tab is one of `GATED_LABEL_INVARIANT_TABS` - every gated
       type's entry tab (`H-Comic`, `H-Game`, `Hentai`), `Franchise`, `Content Label`,
       `Media Content Label`, `Franchise Content Label`,
       `Collection Content Label` and `Series Content Label` -
       `enforce_gated_label_invariants` (`app/services/domain/gated_labels.py`):
       first `ensure_labels` rewrites every label row's name, description and
       display order to the code's, then `remove_misplaced_gated_labels`
       deletes every gated label stored on an entry of another type (the
       `nsfw` beside it stays), then every gated type's label is re-attached
       to every entry of the type and every franchise of its franchise type
       (`h-comic` on every h-comic and every `H-Comic` franchise, `h-game` on
       every h-game and every `H-Game` franchise, `hentai` on every hentai and
       every `Hentai` franchise), then `add_missing_nsfw` attaches `nsfw`
       beside every label that brings it (`brings_nsfw`) on every entry,
       collection, franchise and series that lacks it. A hand-edited sheet
       that dropped a label cannot make a gated entry public.
       The set is derived from `REQUIRED_LABEL_FOR_TYPE`, so a new gated type's
       tab joins it by being registered. Last, `reconcile_label_tags`.
     - Otherwise, when the tab is one of `LABEL_TAG_RECONCILE_TABS` - the
       entry tab of every type with the Label field, and `Media Content
       Label` - `reconcile_label_tags` (`app/services/domain/label_tags.py`)
       alone: every such entry's NSFW, 輕微色情 and 擦邊肉番 tags are made to
       match its `nsfw`, `ecchi` and `erotica` labels, **the label winning** -
       a missing tag is added and a tag with no label behind it is removed,
       because the label decides visibility and the sheet's tag column is a
       copy of it.
     - When the tab is `Franchise` and the call's `split_acg_types` is True
       (the default), `split_acg_franchise_types`
       (`app/services/domain/hierarchy.py`): a franchise an older sheet still
       types `ACG` is retyped `Anime`, `Manga` or `Anime, Manga` by the entries
       this database holds for it, and a `type_covers` choice under `ACG`
       moves to the chosen entry's type ([R1](../../business-logic/R01-catalogue-structure.md#franchise-type-field)).
